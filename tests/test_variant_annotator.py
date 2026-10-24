"""Unit and integration tests for VariantAnnotationService (Phase 2.1).

Tests cover:
- Variant normalization and malformed input handling
- Exact local knowledge match, no match, and allele mismatches
- Persistent Evidence Cache hits, misses, and transient error non-caching
- ClinVar verified records, review stars, accessions, submitters, and URLs
- ClinVar no record (ensuring no invented benign calls or evidence)
- ClinVar conflicting classifications detection
- Timeouts and external API failures handling
- LowQual variants preserving quality warnings
- No inference of genes without supporting source data
- Batch processing with concurrency limits
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from backend.services.variant_annotation_service import (
    VariantAnnotationService,
    calculate_clinvar_stars,
    generate_variant_cache_key,
    normalize_variant_input,
)


class MockEvidenceCache:
    """In-memory mock for EvidenceCache to test deterministic cache semantics."""

    def __init__(self):
        self._store = {}
        self.set_calls = []
        self.get_calls = []

    def get(self, cache_key: str):
        self.get_calls.append(cache_key)
        return self._store.get(cache_key.lower().strip())

    def set(self, cache_key: str, category: str, data: dict):
        self.set_calls.append((cache_key, category, data))
        self._store[cache_key.lower().strip()] = data

    def clear(self):
        self._store.clear()
        self.set_calls.clear()
        self.get_calls.clear()


class TestVariantAnnotator(unittest.IsolatedAsyncioTestCase):
    """Deterministic test suite for VariantAnnotationService."""

    def setUp(self):
        self.cache = MockEvidenceCache()
        self.annotator = VariantAnnotationService(
            max_concurrency=2,
            timeout_seconds=2.0,
            cache_service=self.cache,
        )

    def test_calculate_clinvar_stars(self):
        """Validates standard ClinGen/ClinVar review star mappings."""
        self.assertEqual(calculate_clinvar_stars("practice guideline"), 4)
        self.assertEqual(calculate_clinvar_stars("reviewed by expert panel"), 3)
        self.assertEqual(calculate_clinvar_stars("criteria provided, multiple submitters, no conflicts"), 2)
        self.assertEqual(calculate_clinvar_stars("criteria provided, single submitter"), 1)
        self.assertEqual(calculate_clinvar_stars("criteria provided, conflicting classifications"), 1)
        self.assertEqual(calculate_clinvar_stars("no assertion criteria provided"), 0)
        self.assertEqual(calculate_clinvar_stars(None), 0)

    def test_generate_variant_cache_key(self):
        """Verifies canonical assembly-aware cache key generation."""
        key = generate_variant_cache_key("chr17", 43044295, "t", "c", assembly="GRCh38")
        self.assertEqual(key, "variant:grch38:17:43044295:T:C")

        key2 = generate_variant_cache_key("17", "43044295", "T", "C", assembly="grch38")
        self.assertEqual(key, key2)

    def test_normalize_variant_input_valid(self):
        """Validates clean normalization of VCF variant dictionary."""
        raw = {
            "chrom": "chr17",
            "pos": 43044295,
            "ref": "t",
            "alt": "c",
            "id": "rs80357906",
            "qual": "99.0",
            "filter": "PASS",
            "info": {"GENE": "BRCA1"},
            "ref_genome_status": "MATCH",
        }
        norm, err = normalize_variant_input(raw)
        self.assertIsNone(err)
        self.assertIsNotNone(norm)
        self.assertEqual(norm["chrom"], "17")
        self.assertEqual(norm["pos"], 43044295)
        self.assertEqual(norm["ref"], "T")
        self.assertEqual(norm["alt"], "C")
        self.assertEqual(norm["id"], "rs80357906")
        self.assertEqual(norm["rsid"], "rs80357906")
        self.assertEqual(norm["qual"], 99.0)
        self.assertEqual(norm["assembly"], "GRCh38")
        self.assertEqual(norm["ref_genome_status"], "MATCH")

    def test_malformed_and_unsupported_variants(self):
        """Ensures malformed variants return UNSUPPORTED status without crashing."""
        bad_variants = [
            {"chrom": "chr99", "pos": 100, "ref": "A", "alt": "G"},  # Invalid chromosome
            {"chrom": "17", "pos": -5, "ref": "A", "alt": "G"},      # Negative position
            {"chrom": "17", "pos": "abc", "ref": "A", "alt": "G"},   # Non-numeric pos
            {"chrom": "17", "pos": 100, "ref": "Z", "alt": "G"},      # Invalid base
            {"chrom": "17", "pos": 100, "ref": "A", "alt": ""},       # Empty alt
        ]
        for bad_var in bad_variants:
            res = asyncio.run(self.annotator.annotate_variant(bad_var))
            self.assertEqual(res["annotation_status"], "UNSUPPORTED")
            self.assertGreater(len(res["warnings"]), 0)
            self.assertIsNone(res["gene"])
            self.assertIsNone(res["clinvar"])

    async def test_exact_local_match(self):
        """Verifies exact locus/allele match in local curated knowledge base without calling external APIs."""
        # chr17:7673802 C>T is TP53 in ai_training_dataset.csv
        var = {
            "chrom": "17",
            "pos": 7673802,
            "ref": "C",
            "alt": "T",
            "id": "rs28934578",
            "filter": "PASS",
        }

        with patch("backend.services.variant_annotation_service.fetch_clinvar_evidence", new_callable=AsyncMock) as mock_cv, \
             patch("backend.services.variant_annotation_service.fetch_ncbi_gene_evidence", new_callable=AsyncMock) as mock_gene:
            mock_cv.return_value = None  # Live ClinVar returns No Record
            mock_gene.return_value = {
                "official_symbol": "TP53",
                "gene_name": "tumor protein p53",
                "ncbi_gene_id": "7157",
                "verified": True,
            }
            res = await self.annotator.annotate_variant(var)

        self.assertEqual(res["annotation_status"], "ANNOTATED")
        self.assertEqual(res["gene"]["symbol"], "TP53")
        # Verify local evidence is NOT falsely presented as live ClinVar API evidence
        self.assertEqual(res["clinvar"]["status"], "NO_RECORD")
        self.assertIsNone(res["clinvar"]["clinical_significance"])
        self.assertEqual(res["clinical_significance"], "Pathogenic")
        self.assertEqual(res["clinical_significance_source"], "GenomeAI Local Knowledge")
        self.assertIsNotNone(res["local_knowledge"])
        self.assertEqual(res["local_knowledge"]["clinical_significance"], "Pathogenic")
        self.assertTrue(any(s["name"] == "GenomeAI Local Knowledge" and s["status"] == "SUCCESS" for s in res["sources"]))

    async def test_allele_mismatch_at_locus(self):
        """Verifies that an alternate allele mismatch at a known locus records a warning and does not misattribute pathogenicity."""
        # Locus chr17:7673802 has C>T (Pathogenic) in local database.
        # Here we query C>A (novel/unrelated substitution).
        var = {
            "chrom": "17",
            "pos": 7673802,
            "ref": "C",
            "alt": "A",
            "id": ".",
            "filter": "PASS",
        }

        with patch("backend.services.variant_annotation_service.fetch_clinvar_evidence", new_callable=AsyncMock) as mock_cv:
            mock_cv.return_value = None
            res = await self.annotator.annotate_variant(var)

        # Allele mismatch detected
        self.assertTrue(any("Allele mismatch" in w for w in res["warnings"]))
        # Does NOT falsely claim Pathogenic
        if res["clinvar"]:
            self.assertIsNone(res["clinvar"]["clinical_significance"])
        self.assertIsNone(res["clinical_significance"])

    async def test_cache_hit_returns_cached_data_immediately(self):
        """Verifies that a pre-cached annotation is returned immediately as a CACHE_HIT without external API requests."""
        key = generate_variant_cache_key("13", 32906729, "C", "T", "GRCh38")
        cached_payload = {
            "variant_id": "cached_var",
            "assembly": "GRCh38",
            "chrom": "13",
            "pos": 32906729,
            "ref": "C",
            "alt": "T",
            "id": "rs11571833",
            "annotation_status": "ANNOTATED",
            "gene": {"symbol": "BRCA2"},
            "clinvar": {"clinical_significance": "Pathogenic", "review_stars": 2},
            "sources": [{"name": "NCBI ClinVar API", "status": "SUCCESS"}],
            "warnings": [],
        }
        self.cache.set(key, "variant_annotation", cached_payload)

        var = {"chrom": "13", "pos": 32906729, "ref": "C", "alt": "T", "id": "rs11571833"}
        with patch("backend.services.variant_annotation_service.fetch_clinvar_evidence", new_callable=AsyncMock) as mock_cv:
            res = await self.annotator.annotate_variant(var)
            mock_cv.assert_not_called()

        self.assertEqual(res["annotation_status"], "ANNOTATED")
        self.assertEqual(res["gene"]["symbol"], "BRCA2")
        self.assertTrue(any(s["name"] == "Evidence Cache" and s["status"] == "CACHE_HIT" for s in res["sources"]))

    async def test_cache_miss_queries_external_and_persists_result(self):
        """Verifies that a cache miss calls ClinVar and stores the successful result into EvidenceCache."""
        var = {"chrom": "7", "pos": 117559590, "ref": "A", "alt": "G", "id": "rs113993960", "info": {"GENE": "CFTR"}}

        mock_clinvar_data = {
            "clinvar_id": "7105",
            "title": "NM_000492.3(CFTR):c.100A>G (p.Ile34Val)",
            "clinical_significance": "Pathogenic",
            "review_status": "criteria provided, multiple submitters, no conflicts",
            "molecular_consequence": "missense variant",
            "clinvar_accession": "RCV000007105",
            "supporting_submissions": 45,
            "associated_diseases": ["Cystic fibrosis"],
            "last_updated": "2026-01-15",
            "verified": True,
        }

        with patch("backend.services.variant_annotation_service.fetch_clinvar_evidence", new_callable=AsyncMock) as mock_cv, \
             patch("backend.services.variant_annotation_service.fetch_ncbi_gene_evidence", new_callable=AsyncMock) as mock_gene:
            mock_cv.return_value = mock_clinvar_data
            mock_gene.return_value = {
                "official_symbol": "CFTR",
                "gene_name": "CF transmembrane conductance regulator",
                "ncbi_gene_id": "1080",
                "cytogenetic_location": "7q31.2",
                "gene_coordinates": "chr7:117465784-117715971",
                "gene_summary": "Encodes CFTR ABC transporter.",
                "verified": True,
            }

            res = await self.annotator.annotate_variant(var)

        self.assertEqual(res["annotation_status"], "ANNOTATED")
        self.assertEqual(res["clinvar"]["clinical_significance"], "Pathogenic")
        self.assertEqual(res["clinvar"]["review_stars"], 2)
        self.assertEqual(res["clinvar"]["accession"], "RCV000007105")
        self.assertEqual(res["consequence"]["molecular_consequence"], "missense variant")
        self.assertEqual(res["gene"]["symbol"], "CFTR")
        self.assertEqual(res["gene"]["ncbi_gene_id"], "1080")

        # Verify that it was saved into cache
        expected_key = generate_variant_cache_key("7", 117559590, "A", "G", "GRCh38")
        self.assertIn(expected_key.lower(), self.cache._store)

    async def test_clinvar_no_record_never_fabricates_benign(self):
        """Ensures that missing ClinVar records result in None, explicitly avoiding false benign classifications."""
        var = {"chrom": "5", "pos": 112840000, "ref": "A", "alt": "C", "id": "."}

        with patch("backend.services.variant_annotation_service.fetch_clinvar_evidence", new_callable=AsyncMock) as mock_cv:
            mock_cv.return_value = None  # No ClinVar record
            res = await self.annotator.annotate_variant(var)

        self.assertEqual(res["clinvar"]["status"], "NO_RECORD")
        self.assertIsNone(res["clinvar"]["clinical_significance"])
        self.assertNotEqual(res["clinvar"]["clinical_significance"], "Benign")
        self.assertTrue(any("No matching ClinVar variation record found" in w for w in res["warnings"]))

    async def test_clinvar_conflicting_classifications(self):
        """Ensures conflicting ClinVar classifications are explicitly flagged in conflicts list."""
        var = {"chrom": "11", "pos": 5227002, "ref": "A", "alt": "T", "id": "rs334"}

        mock_cv_conflict = {
            "clinvar_id": "15049",
            "title": "NM_000518.4(HBB):c.20A>T (p.Glu7Val)",
            "clinical_significance": "Conflicting classifications of pathogenicity",
            "review_status": "criteria provided, conflicting classifications",
            "molecular_consequence": "missense variant",
            "clinvar_accession": "RCV000015049",
            "supporting_submissions": 12,
            "associated_diseases": ["Sickle cell disease"],
            "verified": True,
        }

        with patch("backend.services.variant_annotation_service.fetch_clinvar_evidence", new_callable=AsyncMock) as mock_cv:
            mock_cv.return_value = mock_cv_conflict
            res = await self.annotator.annotate_variant(var)

        self.assertEqual(res["clinvar"]["clinical_significance"], "Conflicting classifications of pathogenicity")
        self.assertEqual(res["clinvar"]["review_stars"], 1)
        self.assertTrue(any("conflicting" in c.lower() for c in res["conflicts"]))

    async def test_clinvar_timeout_not_cached(self):
        """Verifies that transient network timeouts are reported safely and NOT stored in cache."""
        var = {"chrom": "17", "pos": 43044295, "ref": "T", "alt": "C", "id": "rs80357906"}

        with patch("backend.services.variant_annotation_service.fetch_clinvar_evidence", new_callable=AsyncMock) as mock_cv:
            mock_cv.side_effect = asyncio.TimeoutError()
            res = await self.annotator.annotate_variant(var)

        self.assertEqual(res["annotation_status"], "FAILED")
        self.assertEqual(res["clinvar"], None)
        self.assertTrue(any("timed out" in w for w in res["warnings"]))
        # Must not be stored in cache
        self.assertEqual(len(self.cache._store), 0)

    async def test_clinvar_error_handling(self):
        """Verifies that external API exceptions do not crash execution and are not cached."""
        var = {"chrom": "10", "pos": 112950250, "ref": "A", "alt": "G", "id": "rs7903146"}

        with patch("backend.services.variant_annotation_service.fetch_clinvar_evidence", new_callable=AsyncMock) as mock_cv:
            mock_cv.side_effect = RuntimeError("NCBI E-utilities connection refused")
            res = await self.annotator.annotate_variant(var)

        self.assertEqual(res["annotation_status"], "FAILED")
        self.assertTrue(any("error" in w.lower() for w in res["warnings"]))
        self.assertEqual(len(self.cache._store), 0)

    async def test_lowqual_variant_preserves_quality_warning(self):
        """Verifies that LowQual filter variants retain an explicit quality warning in the result."""
        var = {
            "chrom": "5",
            "pos": 112840000,
            "ref": "A",
            "alt": "C",
            "id": ".",
            "filter": "LowQual",
            "qual": 25.0,
        }

        with patch("backend.services.variant_annotation_service.fetch_clinvar_evidence", new_callable=AsyncMock) as mock_cv:
            mock_cv.return_value = None
            res = await self.annotator.annotate_variant(var)

        self.assertIsNotNone(res["quality_warning"])
        self.assertIn("LowQual", res["quality_warning"])
        self.assertIn("25.0", res["quality_warning"])
        self.assertIn(res["quality_warning"], res["warnings"])

    async def test_no_infer_gene_from_unsupported_coordinates(self):
        """Ensures that if no source identifies a gene, the gene field remains None (not guessed)."""
        var = {"chrom": "1", "pos": 99999999, "ref": "A", "alt": "T", "id": "."}

        with patch("backend.services.variant_annotation_service.fetch_clinvar_evidence", new_callable=AsyncMock) as mock_cv:
            mock_cv.return_value = None
            res = await self.annotator.annotate_variant(var)

        self.assertIsNone(res["gene"])

    async def test_concurrency_and_batch_annotation(self):
        """Verifies that annotate_variants handles a batch of variants with bounded concurrency."""
        variants = [
            {"chrom": "17", "pos": 43044295, "ref": "T", "alt": "C", "id": f"rs{i}", "info": {"GENE": "BRCA1"}}
            for i in range(6)
        ]

        active_calls = 0
        max_seen = 0

        async def fake_clinvar(**kwargs):
            nonlocal active_calls, max_seen
            active_calls += 1
            max_seen = max(max_seen, active_calls)
            await asyncio.sleep(0.02)
            active_calls -= 1
            return {
                "clinvar_id": "123",
                "title": "NM_007294.4(BRCA1):c.100T>C (p.Val34Ala)",
                "clinical_significance": "Pathogenic",
                "review_status": "criteria provided, single submitter",
                "molecular_consequence": "missense variant",
                "verified": True,
            }

        with patch("backend.services.variant_annotation_service.fetch_clinvar_evidence", side_effect=fake_clinvar), \
             patch("backend.services.variant_annotation_service.fetch_ncbi_gene_evidence", new_callable=AsyncMock) as mock_gene:
            mock_gene.return_value = {"official_symbol": "BRCA1", "verified": True}
            results = await self.annotator.annotate_variants(variants)

        self.assertEqual(len(results), 6)
        for r in results:
            self.assertEqual(r["annotation_status"], "ANNOTATED")
        # Ensure max concurrent calls did not exceed max_concurrency (2)
        self.assertLessEqual(max_seen, 2)

    # ----------------------------------------------------
    # Phase 2.1 Integration Readiness Review Regression Tests
    # ----------------------------------------------------

    async def test_mismatched_hgvs_consequence_record(self):
        """Regression Test: Ensures consequence from a different alternate allele is NEVER attached."""
        # Query variant is chr11:5227002 A>G
        var = {"chrom": "11", "pos": 5227002, "ref": "A", "alt": "G", "id": "rs334"}

        # Candidate ClinVar record returned is for c.20A>T (Sickle Cell p.Glu7Val)
        mock_cv_wrong_allele = {
            "clinvar_id": "15049",
            "title": "NM_000518.4(HBB):c.20A>T (p.Glu7Val)",
            "clinical_significance": "Pathogenic",
            "review_status": "criteria provided, single submitter",
            "molecular_consequence": "missense variant",
            "clinvar_accession": "RCV000015049",
            "hgvs": "NC_000011.10:5227001:A:T",
            "verified": True,
        }

        with patch("backend.services.variant_annotation_service.fetch_clinvar_evidence", new_callable=AsyncMock) as mock_cv:
            mock_cv.return_value = mock_cv_wrong_allele
            res = await self.annotator.annotate_variant(var)

        # 1. Consequence from different allele MUST NOT be attached
        self.assertIsNone(res["consequence"])
        # 2. ClinVar marked as UNRESOLVED_MATCH
        self.assertEqual(res["clinvar"]["status"], "UNRESOLVED_MATCH")
        # 3. Clinical significance and review stars NOT attributed
        self.assertIsNone(res["clinvar"]["clinical_significance"])
        self.assertEqual(res["clinvar"]["review_stars"], 0)
        # 4. Warnings and conflicts explain the allele mismatch
        self.assertTrue(any("Allele mismatch" in w for w in res["warnings"]))
        self.assertTrue(any("does not match query allele" in c for c in res["conflicts"]))

    async def test_wrong_allele_clinvar_match(self):
        """Verifies that an indel/structural variant returned for a SNV is rejected as an unresolved match."""
        # Query variant is SNV chr7:117559590 A>G
        var = {"chrom": "7", "pos": 117559590, "ref": "A", "alt": "G", "id": "rs113993960"}

        # ClinVar returns CFTR DeltaF508 inframe deletion
        mock_cv_indel = {
            "clinvar_id": "7105",
            "title": "NM_000492.3(CFTR):c.1521_1523delCTT",
            "clinical_significance": "Pathogenic",
            "molecular_consequence": "inframe deletion",
            "verified": True,
        }

        with patch("backend.services.variant_annotation_service.fetch_clinvar_evidence", new_callable=AsyncMock) as mock_cv:
            mock_cv.return_value = mock_cv_indel
            res = await self.annotator.annotate_variant(var)

        self.assertIsNone(res["consequence"])
        self.assertEqual(res["clinvar"]["status"], "UNRESOLVED_MATCH")
        self.assertIsNone(res["clinvar"]["clinical_significance"])
        self.assertTrue(any("Variant type mismatch" in w for w in res["warnings"]))

    async def test_assembly_mismatch(self):
        """Verifies that assembly mismatches between variant query and ClinVar record are caught."""
        var = {
            "chrom": "17",
            "pos": 43044295,
            "ref": "T",
            "alt": "C",
            "id": "rs80357906",
            "assembly": "GRCh37",  # Variant requested on GRCh37
        }

        # ClinVar record specifies GRCh38
        mock_cv_grch38 = {
            "clinvar_id": "55407",
            "title": "NM_007294.4(BRCA1):c.5266dupC (GRCh38)",
            "assembly": "GRCh38",
            "clinical_significance": "Pathogenic",
            "verified": True,
        }

        with patch("backend.services.variant_annotation_service.fetch_clinvar_evidence", new_callable=AsyncMock) as mock_cv:
            mock_cv.return_value = mock_cv_grch38
            res = await self.annotator.annotate_variant(var, default_assembly="GRCh37")

        self.assertEqual(res["clinvar"]["status"], "UNRESOLVED_MATCH")
        self.assertIsNone(res["clinvar"]["clinical_significance"])
        self.assertTrue(any("Assembly mismatch" in w for w in res["warnings"]))

        # Also confirm cache key isolates different assemblies
        key_37 = generate_variant_cache_key("17", 43044295, "T", "C", assembly="GRCh37")
        key_38 = generate_variant_cache_key("17", 43044295, "T", "C", assembly="GRCh38")
        self.assertNotEqual(key_37, key_38)
        self.assertIn("grch37", key_37)
        self.assertIn("grch38", key_38)

    async def test_conflicting_cached_records_survive_serialization(self):
        """Verifies that conflicts, provenance, and assembly survive cache serialization and retrieval."""
        key = generate_variant_cache_key("11", 5227002, "A", "T", "GRCh38")
        cached_payload = {
            "variant_id": "chr11:5227002:A>T",
            "assembly": "GRCh38",
            "chrom": "11",
            "pos": 5227002,
            "ref": "A",
            "alt": "T",
            "id": "rs334",
            "annotation_status": "ANNOTATED",
            "conflicts": [
                "ClinVar reports conflicting classifications of pathogenicity among submitters.",
                "Assertion discrepancy: Local curated dataset asserts 'Pathogenic', whereas ClinVar reports 'Conflicting'.",
            ],
            "sources": [
                {"name": "NCBI ClinVar API", "status": "RECORD_FOUND", "retrieval_timestamp": "2026-01-01T00:00:00Z"},
                {"name": "GenomeAI Local Knowledge", "status": "SUCCESS", "retrieval_timestamp": "2026-01-01T00:00:00Z"},
            ],
            "warnings": ["Sample warning preserved."],
        }
        self.cache.set(key, "variant_annotation", cached_payload)

        var = {"chrom": "11", "pos": 5227002, "ref": "A", "alt": "T", "id": "rs334"}
        with patch("backend.services.variant_annotation_service.fetch_clinvar_evidence", new_callable=AsyncMock) as mock_cv:
            res = await self.annotator.annotate_variant(var)
            mock_cv.assert_not_called()

        # Conflicts survive retrieval
        self.assertEqual(len(res["conflicts"]), 2)
        self.assertEqual(res["conflicts"][0], "ClinVar reports conflicting classifications of pathogenicity among submitters.")
        self.assertEqual(res["conflicts"][1], "Assertion discrepancy: Local curated dataset asserts 'Pathogenic', whereas ClinVar reports 'Conflicting'.")
        # Provenance survives retrieval
        self.assertEqual(res["sources"][0]["name"], "Evidence Cache")
        self.assertEqual(res["sources"][0]["status"], "CACHE_HIT")
        self.assertTrue(any(s["name"] == "NCBI ClinVar API" for s in res["sources"]))
        self.assertTrue(any(s["name"] == "GenomeAI Local Knowledge" for s in res["sources"]))
        self.assertEqual(res["assembly"], "GRCh38")

    async def test_partial_source_failure(self):
        """Verifies that when ClinVar succeeds but NCBI Gene times out, partial results are preserved without crash or caching."""
        var = {"chrom": "7", "pos": 117559590, "ref": "A", "alt": "G", "id": "rs113993960", "info": {"GENE": "CFTR"}}

        mock_clinvar_data = {
            "clinvar_id": "7105",
            "title": "NM_000492.3(CFTR):c.100A>G (p.Ile34Val)",
            "clinical_significance": "Pathogenic",
            "review_status": "criteria provided, single submitter",
            "molecular_consequence": "missense variant",
            "clinvar_accession": "RCV000007105",
            "supporting_submissions": 5,
            "associated_diseases": ["Cystic fibrosis"],
            "last_updated": "2026-01-15",
            "verified": True,
        }

        with patch("backend.services.variant_annotation_service.fetch_clinvar_evidence", new_callable=AsyncMock) as mock_cv, \
             patch("backend.services.variant_annotation_service.fetch_ncbi_gene_evidence", new_callable=AsyncMock) as mock_gene:
            mock_cv.return_value = mock_clinvar_data
            mock_gene.side_effect = asyncio.TimeoutError()

            res = await self.annotator.annotate_variant(var)

        # Status is PARTIAL
        self.assertEqual(res["annotation_status"], "PARTIAL")
        self.assertEqual(res["clinvar"]["clinical_significance"], "Pathogenic")
        self.assertEqual(res["gene"]["symbol"], "CFTR")
        self.assertIsNone(res["gene"]["name"])  # Gene API timed out, name not resolved
        self.assertTrue(any("timed out" in w for w in res["warnings"]))
        self.assertTrue(any(s["name"] == "NCBI Gene API" and s["status"] == "TIMEOUT" for s in res["sources"]))
        # Crucial: Transient failure must NOT be stored in cache
        self.assertEqual(len(self.cache._store), 0)

    # -------------------------------------------------------------------------
    # Phase 2.4 Regression Tests: Cache Reference Status & Prioritization Flow
    # -------------------------------------------------------------------------
    async def test_cached_match_cannot_override_current_unavailable(self):
        """Verifies that a prior cached MATCH does not make a currently UNAVAILABLE variant appear reference-verified."""
        from backend.services.variant_prioritization_service import VariantPrioritizationService

        key = generate_variant_cache_key("17", 43044295, "T", "C", "GRCh38")
        cached_payload = {
            "variant_id": "chr17:43044295:T>C",
            "assembly": "GRCh38",
            "chrom": "17",
            "pos": 43044295,
            "ref": "T",
            "alt": "C",
            "id": "rs80357906",
            "reference_status": "MATCH",
            "annotation_status": "ANNOTATED",
            "clinical_significance": "Pathogenic",
            "clinical_significance_source": "NCBI ClinVar API",
            "gene": {"symbol": "BRCA1", "name": "BRCA1 DNA repair associated", "source": "NCBI Gene API"},
            "clinvar": {
                "variation_id": "17667",
                "accession": "RCV000017667",
                "clinical_significance": "Pathogenic",
                "review_status": "reviewed by expert panel",
                "review_stars": 3,
                "status": "RECORD_FOUND",
            },
            "consequence": {"molecular_consequence": "missense_variant"},
            "sources": [
                {"name": "NCBI ClinVar API", "status": "RECORD_FOUND", "retrieval_timestamp": "2026-01-01T00:00:00Z"},
            ],
            "conflicts": [],
            "warnings": [],
        }
        self.cache.set(key, "variant_annotation", cached_payload)

        # Current intake variant reports UNAVAILABLE reference genome
        intake_var = {
            "chrom": "17",
            "pos": 43044295,
            "ref": "T",
            "alt": "C",
            "id": "rs80357906",
            "ref_genome_status": "UNAVAILABLE",
            "qual": 99.0,
            "filter": "PASS",
        }

        with patch("backend.services.variant_annotation_service.fetch_clinvar_evidence", new_callable=AsyncMock) as mock_cv:
            res = await self.annotator.annotate_variant(intake_var)
            mock_cv.assert_not_called()

        # Cache hit occurred, but reference_status must reflect current intake (UNAVAILABLE)
        self.assertEqual(res["reference_status"], "UNAVAILABLE")
        self.assertEqual(res["sources"][0]["name"], "Evidence Cache")
        self.assertEqual(res["sources"][0]["status"], "CACHE_HIT")
        self.assertEqual(res["clinvar"]["variation_id"], "17667")

        # Downstream prioritization flow: reference-dependent completeness must NOT be COMPLETE
        prioritizer = VariantPrioritizationService()
        prio = prioritizer.prioritize_variant(res)

        self.assertEqual(prio["evidence_completeness"], "PARTIAL")
        self.assertNotEqual(prio["evidence_completeness"], "COMPLETE")
        self.assertTrue(
            any("Reference genome concordance status is 'UNAVAILABLE'" in lim for lim in prio["limitations"]),
            "Missing limitation explaining that reference concordance could not be validated."
        )
        # Clinical categorization remains Pathogenic triage, but completeness is withheld
        self.assertEqual(prio["priority_category"], "REVIEW_HIGH")

    async def test_cached_match_cannot_override_current_mismatch(self):
        """Verifies that a current confirmed MISMATCH overrides cached MATCH and triggers Rule R5."""
        from backend.services.variant_prioritization_service import VariantPrioritizationService

        key = generate_variant_cache_key("17", 43044295, "T", "C", "GRCh38")
        cached_payload = {
            "variant_id": "chr17:43044295:T>C",
            "assembly": "GRCh38",
            "chrom": "17",
            "pos": 43044295,
            "ref": "T",
            "alt": "C",
            "id": "rs80357906",
            "reference_status": "MATCH",
            "annotation_status": "ANNOTATED",
            "clinical_significance": "Pathogenic",
            "gene": {"symbol": "BRCA1"},
            "clinvar": {
                "variation_id": "17667",
                "clinical_significance": "Pathogenic",
                "status": "RECORD_FOUND",
            },
            "sources": [{"name": "NCBI ClinVar API", "status": "RECORD_FOUND"}],
            "conflicts": [],
            "warnings": [],
        }
        self.cache.set(key, "variant_annotation", cached_payload)

        # Current intake variant reports confirmed MISMATCH
        intake_var = {
            "chrom": "17",
            "pos": 43044295,
            "ref": "T",
            "alt": "C",
            "ref_genome_status": "MISMATCH",
            "filter": "PASS",
        }

        with patch("backend.services.variant_annotation_service.fetch_clinvar_evidence", new_callable=AsyncMock) as mock_cv:
            res = await self.annotator.annotate_variant(intake_var)
            mock_cv.assert_not_called()

        self.assertEqual(res["reference_status"], "MISMATCH")

        # Downstream prioritization flow: Rule R5 MUST demote to REVIEW_UNCERTAIN
        prioritizer = VariantPrioritizationService()
        prio = prioritizer.prioritize_variant(res)

        self.assertEqual(prio["priority_category"], "REVIEW_UNCERTAIN")
        self.assertEqual(prio["priority_label"], "Uncertain Review Priority (Reference Genome Mismatch)")
        self.assertEqual(prio["evidence_completeness"], "PARTIAL")
        self.assertTrue(any("does not match reference genome assembly" in r for r in prio["priority_reasons"]))

    async def test_cache_hit_preserves_clinvar_evidence_and_genuine_conflicts(self):
        """Verifies that evidence-cache hit preserves ClinVar metadata, stars, accessions, and conflicts."""
        from backend.services.variant_prioritization_service import VariantPrioritizationService

        key = generate_variant_cache_key("11", 5227002, "A", "T", "GRCh38")
        cached_payload = {
            "variant_id": "chr11:5227002:A>T",
            "assembly": "GRCh38",
            "chrom": "11",
            "pos": 5227002,
            "ref": "A",
            "alt": "T",
            "id": "rs334",
            "reference_status": "MATCH",
            "annotation_status": "ANNOTATED",
            "clinical_significance": "Pathogenic",
            "gene": {"symbol": "HBB"},
            "clinvar": {
                "variation_id": "15299",
                "accession": "RCV000015299",
                "clinical_significance": "Pathogenic",
                "review_stars": 3,
                "review_status": "reviewed by expert panel",
                "status": "RECORD_FOUND",
            },
            "conflicts": [
                "ClinVar reports conflicting classifications of pathogenicity among submitters.",
                "Discrepant assertions recorded across external submissions.",
            ],
            "sources": [
                {"name": "NCBI ClinVar API", "status": "RECORD_FOUND", "retrieval_timestamp": "2026-01-01T00:00:00Z"},
            ],
            "warnings": [],
        }
        self.cache.set(key, "variant_annotation", cached_payload)

        intake_var = {
            "chrom": "11",
            "pos": 5227002,
            "ref": "A",
            "alt": "T",
            "ref_genome_status": "MATCH",
        }

        res = await self.annotator.annotate_variant(intake_var)

        # Verification of preserved ClinVar evidence
        self.assertEqual(res["clinvar"]["variation_id"], "15299")
        self.assertEqual(res["clinvar"]["accession"], "RCV000015299")
        self.assertEqual(res["clinvar"]["review_stars"], 3)
        self.assertEqual(len(res["conflicts"]), 2)
        self.assertEqual(res["sources"][0]["name"], "Evidence Cache")
        self.assertEqual(res["sources"][0]["status"], "CACHE_HIT")

        # Prioritization Rule R4: Genuine conflicts remain protected and cannot be bypassed
        prioritizer = VariantPrioritizationService()
        prio = prioritizer.prioritize_variant(res)

        self.assertEqual(prio["priority_category"], "REVIEW_UNCERTAIN")
        self.assertEqual(prio["evidence_completeness"], "CONFLICTING")
        self.assertTrue(len(prio["conflicting_evidence"]) >= 2)


if __name__ == "__main__":
    unittest.main()
