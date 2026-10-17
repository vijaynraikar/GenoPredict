"""Unit and regression tests for VariantPrioritizationService (Phase 2.2).

Deterministic test matrix verifying:
1.  Verified ClinVar Pathogenic -> REVIEW_HIGH
2.  Verified ClinVar Likely Pathogenic -> REVIEW_HIGH
3.  Curated Local Knowledge Pathogenic -> REVIEW_HIGH (explicit local provenance & PARTIAL completeness)
4.  Verified ClinVar Benign -> REVIEW_STANDARD
5.  Verified ClinVar Likely Benign -> REVIEW_STANDARD
6.  ClinVar VUS -> REVIEW_UNCERTAIN
7.  Conflicting ClinVar submissions -> REVIEW_UNCERTAIN (CONFLICTING completeness)
8.  Local vs Live ClinVar assertion discrepancy -> REVIEW_UNCERTAIN (CONFLICTING completeness)
9.  Unresolved allele match -> REVIEW_UNCERTAIN (suppressed consequence)
10. Known gene without ClinVar records -> REVIEW_UNCERTAIN (no false high priority, no false benign)
11. External API timeouts & retrieval failures -> REVIEW_UNANNOTATED (INSUFFICIENT completeness)
12. Low-quality sequencing call (QUAL < 30 or LowQual) -> demoted to REVIEW_UNCERTAIN
13. Reference genome discordance (MISMATCH) -> REVIEW_UNCERTAIN
14. Missing or ambiguous consequence -> REVIEW_UNCERTAIN with limitation
15. Multiallelic variant call -> specific alternate allele tracked in limitations
16. Invariant safeguard: requires_manual_review = True for 100% of results & pristine annotation preservation
17. Deterministic repeatability over repeated runs
18. Batch prioritization consistency
"""

from __future__ import annotations

import copy
import unittest

from backend.services.variant_prioritization_service import (
    VariantPrioritizationService,
    get_variant_prioritizer,
    prioritize_variant,
    prioritize_variants,
)


class TestVariantPrioritization(unittest.TestCase):
    """Test matrix for explainable, deterministic variant prioritization."""

    def setUp(self):
        self.service = VariantPrioritizationService(quality_threshold=30.0)

    # -------------------------------------------------------------------------
    # Test 1: Verified ClinVar Pathogenic -> REVIEW_HIGH
    # -------------------------------------------------------------------------
    def test_pathogenic_clinvar_high_priority(self):
        var = {
            "variant_id": "chr17-43045629-C-T",
            "chrom": "17",
            "pos": 43045629,
            "ref": "C",
            "alt": "T",
            "qual": 150.0,
            "filter": "PASS",
            "reference_status": "MATCH",
            "annotation_status": "ANNOTATED",
            "clinical_significance": "Pathogenic",
            "clinical_significance_source": "NCBI ClinVar API",
            "gene": {
                "symbol": "BRCA1",
                "name": "BRCA1 DNA repair associated",
                "ncbi_gene_id": "672",
            },
            "clinvar": {
                "clinical_significance": "Pathogenic",
                "review_status": "criteria provided, multiple submitters, no conflicts",
                "review_stars": 2,
                "variation_id": "17667",
                "accession": "VCV000017667.1",
                "supporting_submissions": 5,
                "associated_diseases": ["Hereditary breast and ovarian cancer syndrome"],
                "status": "RECORD_FOUND",
            },
            "consequence": {
                "molecular_consequence": "nonsense",
                "hgvs": "NM_007294.4:c.5266dupC",
            },
            "conflicts": [],
            "warnings": [],
            "sources": [
                {"name": "NCBI ClinVar API", "status": "RECORD_FOUND"},
                {"name": "NCBI Gene API", "status": "RECORD_FOUND"},
            ],
        }

        result = self.service.prioritize_variant(var)

        self.assertEqual(result["priority_category"], "REVIEW_HIGH")
        self.assertIn("Live ClinVar Pathogenic", result["priority_label"])
        self.assertEqual(result["evidence_completeness"], "COMPLETE")
        self.assertTrue(result["requires_manual_review"])
        self.assertTrue(any("Live ClinVar reports 'Pathogenic'" in r for r in result["priority_reasons"]))
        self.assertTrue(any(e["source"] == "NCBI ClinVar API" for e in result["supporting_evidence"]))
        self.assertEqual(len(result["conflicting_evidence"]), 0)

    # -------------------------------------------------------------------------
    # Test 2: Verified ClinVar Likely Pathogenic -> REVIEW_HIGH
    # -------------------------------------------------------------------------
    def test_likely_pathogenic_high_priority(self):
        var = {
            "variant_id": "chr13-32316461-T-G",
            "chrom": "13",
            "pos": 32316461,
            "ref": "T",
            "alt": "G",
            "qual": 85.0,
            "filter": "PASS",
            "reference_status": "MATCH",
            "annotation_status": "ANNOTATED",
            "clinical_significance": "Likely pathogenic",
            "clinical_significance_source": "NCBI ClinVar API",
            "gene": {"symbol": "BRCA2"},
            "clinvar": {
                "clinical_significance": "Likely pathogenic",
                "review_status": "criteria provided, single submitter",
                "review_stars": 1,
                "variation_id": "52140",
                "accession": "VCV000052140.1",
                "supporting_submissions": 1,
                "associated_diseases": ["Breast-ovarian cancer, familial 2"],
                "status": "RECORD_FOUND",
            },
            "conflicts": [],
            "warnings": [],
        }

        result = self.service.prioritize_variant(var)

        self.assertEqual(result["priority_category"], "REVIEW_HIGH")
        self.assertIn("Likely pathogenic", result["priority_label"])
        self.assertTrue(result["requires_manual_review"])

    # -------------------------------------------------------------------------
    # Test 3: Curated Local Knowledge Pathogenic -> REVIEW_HIGH (Separation)
    # -------------------------------------------------------------------------
    def test_local_knowledge_pathogenic_separation(self):
        var = {
            "variant_id": "chr17-7674220-C-T",
            "chrom": "17",
            "pos": 7674220,
            "ref": "C",
            "alt": "T",
            "qual": 90.0,
            "filter": "PASS",
            "reference_status": "MATCH",
            "annotation_status": "PARTIAL",
            "clinical_significance": "Pathogenic",
            "clinical_significance_source": "GenomeAI Local Knowledge",
            "gene": {"symbol": "TP53"},
            "clinvar": {
                "clinical_significance": None,
                "review_status": None,
                "review_stars": 0,
                "variation_id": None,
                "status": "NO_RECORD",
            },
            "local_knowledge": {
                "clinical_significance": "Pathogenic",
                "review_status": "criteria provided, single submitter",
                "review_stars": 1,
                "allele_id": 98765,
                "gene": "TP53",
                "disease": "Li-Fraumeni syndrome",
                "status": "MATCHED",
                "source": "GenomeAI Local Knowledge",
            },
            "conflicts": [],
            "warnings": ["No matching ClinVar variation record found for this locus/rsID."],
        }

        result = self.service.prioritize_variant(var)

        self.assertEqual(result["priority_category"], "REVIEW_HIGH")
        self.assertIn("GenomeAI Local Knowledge Pathogenic", result["priority_label"])
        self.assertEqual(result["evidence_completeness"], "PARTIAL")
        self.assertTrue(result["requires_manual_review"])
        self.assertTrue(any(e["source"] == "GenomeAI Local Knowledge" for e in result["supporting_evidence"]))
        self.assertTrue(any("internal curated training dataset" in l for l in result["limitations"]))

    # -------------------------------------------------------------------------
    # Test 4: Verified ClinVar Benign -> REVIEW_STANDARD
    # -------------------------------------------------------------------------
    def test_benign_clinvar_standard_priority(self):
        var = {
            "variant_id": "chr1-115256529-T-C",
            "chrom": "1",
            "pos": 115256529,
            "ref": "T",
            "alt": "C",
            "qual": 99.0,
            "filter": "PASS",
            "reference_status": "MATCH",
            "annotation_status": "ANNOTATED",
            "clinical_significance": "Benign",
            "clinical_significance_source": "NCBI ClinVar API",
            "gene": {"symbol": "NRAS"},
            "clinvar": {
                "clinical_significance": "Benign",
                "review_status": "criteria provided, multiple submitters, no conflicts",
                "review_stars": 2,
                "variation_id": "375924",
                "accession": "VCV000375924.1",
                "status": "RECORD_FOUND",
            },
            "conflicts": [],
            "warnings": [],
        }

        result = self.service.prioritize_variant(var)

        self.assertEqual(result["priority_category"], "REVIEW_STANDARD")
        self.assertIn("Standard Review Priority (Benign)", result["priority_label"])
        self.assertTrue(result["requires_manual_review"])
        self.assertTrue(any("Available evidence does not warrant earlier review" in r for r in result["priority_reasons"]))
        self.assertTrue(any("does NOT claim or guarantee that all disease associations" in l for l in result["limitations"]))

    # -------------------------------------------------------------------------
    # Test 5: Verified ClinVar Likely Benign -> REVIEW_STANDARD
    # -------------------------------------------------------------------------
    def test_likely_benign_standard_priority(self):
        var = {
            "variant_id": "chr7-55181378-C-T",
            "chrom": "7",
            "pos": 55181378,
            "ref": "C",
            "alt": "T",
            "qual": 70.0,
            "filter": "PASS",
            "reference_status": "MATCH",
            "annotation_status": "ANNOTATED",
            "clinical_significance": "Likely benign",
            "clinical_significance_source": "NCBI ClinVar API",
            "gene": {"symbol": "EGFR"},
            "clinvar": {
                "clinical_significance": "Likely benign",
                "review_status": "criteria provided, single submitter",
                "review_stars": 1,
                "variation_id": "41235",
                "status": "RECORD_FOUND",
            },
            "conflicts": [],
            "warnings": [],
        }

        result = self.service.prioritize_variant(var)

        self.assertEqual(result["priority_category"], "REVIEW_STANDARD")
        self.assertIn("Standard Review Priority", result["priority_label"])
        self.assertTrue(result["requires_manual_review"])

    # -------------------------------------------------------------------------
    # Test 6: ClinVar VUS -> REVIEW_UNCERTAIN
    # -------------------------------------------------------------------------
    def test_vus_uncertain_priority(self):
        var = {
            "variant_id": "chr17-43091435-G-A",
            "chrom": "17",
            "pos": 43091435,
            "ref": "G",
            "alt": "A",
            "qual": 100.0,
            "filter": "PASS",
            "reference_status": "MATCH",
            "annotation_status": "ANNOTATED",
            "clinical_significance": "Uncertain significance",
            "clinical_significance_source": "NCBI ClinVar API",
            "gene": {"symbol": "BRCA1"},
            "clinvar": {
                "clinical_significance": "Uncertain significance",
                "review_status": "criteria provided, single submitter",
                "review_stars": 1,
                "variation_id": "123456",
                "accession": "VCV000123456.1",
                "status": "RECORD_FOUND",
            },
            "conflicts": [],
            "warnings": [],
        }

        result = self.service.prioritize_variant(var)

        self.assertEqual(result["priority_category"], "REVIEW_UNCERTAIN")
        self.assertIn("Variant of Uncertain Significance", result["priority_label"])
        self.assertTrue(result["requires_manual_review"])
        self.assertTrue(any("insufficient to classify" in l.lower() for l in result["limitations"]))

    # -------------------------------------------------------------------------
    # Test 7: Conflicting ClinVar Submissions -> REVIEW_UNCERTAIN
    # -------------------------------------------------------------------------
    def test_conflicting_clinvar_submissions(self):
        var = {
            "variant_id": "chr11-108236125-A-G",
            "chrom": "11",
            "pos": 108236125,
            "ref": "A",
            "alt": "G",
            "qual": 80.0,
            "filter": "PASS",
            "reference_status": "MATCH",
            "annotation_status": "ANNOTATED",
            "clinical_significance": "Conflicting interpretations of pathogenicity",
            "clinical_significance_source": "NCBI ClinVar API",
            "gene": {"symbol": "ATM"},
            "clinvar": {
                "clinical_significance": "Conflicting interpretations of pathogenicity",
                "review_status": "criteria provided, conflicting interpretations",
                "review_stars": 1,
                "variation_id": "234567",
                "status": "RECORD_FOUND",
            },
            "conflicts": [
                "ClinVar reports conflicting classifications of pathogenicity among submitters.",
                "ClinVar reports conflicting interpretations for this variant.",
            ],
            "warnings": [],
        }

        result = self.service.prioritize_variant(var)

        self.assertEqual(result["priority_category"], "REVIEW_UNCERTAIN")
        self.assertEqual(result["evidence_completeness"], "CONFLICTING")
        self.assertIn("Conflicting Evidence", result["priority_label"])
        self.assertTrue(result["requires_manual_review"])
        self.assertGreaterEqual(len(result["conflicting_evidence"]), 1)
        self.assertTrue(any("Conflicting assertions cannot be resolved by automation" in l for l in result["limitations"]))

    # -------------------------------------------------------------------------
    # Test 8: Local vs Live ClinVar Discrepancy -> REVIEW_UNCERTAIN
    # -------------------------------------------------------------------------
    def test_local_vs_live_discrepancy(self):
        var = {
            "variant_id": "chr17-43045629-C-T",
            "chrom": "17",
            "pos": 43045629,
            "ref": "C",
            "alt": "T",
            "qual": 100.0,
            "filter": "PASS",
            "reference_status": "MATCH",
            "annotation_status": "ANNOTATED",
            "clinical_significance": "Benign",
            "clinical_significance_source": "NCBI ClinVar API",
            "gene": {"symbol": "BRCA1"},
            "clinvar": {
                "clinical_significance": "Benign",
                "review_status": "criteria provided, single submitter",
                "review_stars": 1,
                "variation_id": "17667",
                "status": "RECORD_FOUND",
            },
            "local_knowledge": {
                "clinical_significance": "Pathogenic",
                "allele_id": 32671,
                "status": "MATCHED",
            },
            "conflicts": [
                "Assertion discrepancy: Local curated dataset asserts 'Pathogenic', whereas ClinVar reports 'Benign'."
            ],
            "warnings": [],
        }

        result = self.service.prioritize_variant(var)

        self.assertEqual(result["priority_category"], "REVIEW_UNCERTAIN")
        self.assertEqual(result["evidence_completeness"], "CONFLICTING")
        self.assertIn("Conflicting Evidence", result["priority_label"])
        self.assertTrue(result["requires_manual_review"])
        self.assertTrue(any("Assertion discrepancy" in c for c in result["conflicting_evidence"]))

    # -------------------------------------------------------------------------
    # Test 9: Unresolved Allele Match -> REVIEW_UNCERTAIN
    # -------------------------------------------------------------------------
    def test_unresolved_wrong_allele_match(self):
        var = {
            "variant_id": "chr17-43045629-C-G",
            "chrom": "17",
            "pos": 43045629,
            "ref": "C",
            "alt": "G",  # Query alternate allele is G
            "qual": 90.0,
            "filter": "PASS",
            "reference_status": "MATCH",
            "annotation_status": "PARTIAL",
            "clinical_significance": None,  # Suppressed by annotator
            "gene": {"symbol": "BRCA1"},
            "clinvar": {
                "clinical_significance": None,
                "review_status": None,
                "review_stars": 0,
                "variation_id": None,
                "status": "UNRESOLVED_MATCH",
            },
            "conflicts": [
                "ClinVar candidate record 17667 does not match query allele (Allele mismatch: query variant is 'C>G', but ClinVar record specifies 'C>T')."
            ],
            "warnings": [
                "ClinVar record 17667 retrieved but could not be resolved to query allele: Allele mismatch: query variant is 'C>G', but ClinVar record specifies 'C>T'."
            ],
            "sources": [
                {"name": "NCBI ClinVar API", "status": "UNRESOLVED_MATCH"}
            ],
        }

        result = self.service.prioritize_variant(var)

        self.assertEqual(result["priority_category"], "REVIEW_UNCERTAIN")
        self.assertIn("Unresolved Allele Match", result["priority_label"])
        self.assertEqual(result["evidence_completeness"], "PARTIAL")
        self.assertTrue(result["requires_manual_review"])
        self.assertTrue(any("candidate records are strictly suppressed" in l for l in result["limitations"]))

    # -------------------------------------------------------------------------
    # Test 10: Known Gene without ClinVar Records -> REVIEW_UNCERTAIN
    # -------------------------------------------------------------------------
    def test_no_clinvar_record_known_gene(self):
        var = {
            "variant_id": "chr17-43050000-A-C",
            "chrom": "17",
            "pos": 43050000,
            "ref": "A",
            "alt": "C",
            "qual": 100.0,
            "filter": "PASS",
            "reference_status": "MATCH",
            "annotation_status": "PARTIAL",
            "clinical_significance": None,
            "gene": {"symbol": "BRCA1", "name": "BRCA1 DNA repair associated"},
            "consequence": {"molecular_consequence": "missense_variant", "hgvs": "c.123A>C"},
            "clinvar": {
                "status": "NO_RECORD",
                "clinical_significance": None,
            },
            "conflicts": [],
            "warnings": ["No matching ClinVar variation record found for this locus/rsID."],
        }

        result = self.service.prioritize_variant(var)

        # Must NOT be REVIEW_HIGH (gene alone doesn't grant priority)
        # Must NOT be REVIEW_STANDARD (missing evidence doesn't infer benign)
        self.assertEqual(result["priority_category"], "REVIEW_UNCERTAIN")
        self.assertIn("Uncharacterized Variant in BRCA1", result["priority_label"])
        self.assertEqual(result["evidence_completeness"], "PARTIAL")
        self.assertTrue(result["requires_manual_review"])
        self.assertTrue(any("does not indicate clinical actionability" in l for l in result["limitations"]))

    # -------------------------------------------------------------------------
    # Test 11: External API Timeouts & Failures -> REVIEW_UNANNOTATED
    # -------------------------------------------------------------------------
    def test_external_timeout_and_failure(self):
        var = {
            "variant_id": "chr1-12345678-A-G",
            "chrom": "1",
            "pos": 12345678,
            "ref": "A",
            "alt": "G",
            "qual": 90.0,
            "filter": "PASS",
            "reference_status": "MATCH",
            "annotation_status": "FAILED",
            "clinical_significance": None,
            "clinvar": None,
            "sources": [
                {"name": "NCBI ClinVar API", "status": "TIMEOUT", "details": "ClinVar query timed out after 5.0s."},
                {"name": "NCBI Gene API", "status": "ERROR", "details": "HTTP 503 Service Unavailable"},
            ],
            "conflicts": [],
            "warnings": ["ClinVar query timed out after 5.0s."],
        }

        result = self.service.prioritize_variant(var)

        self.assertEqual(result["priority_category"], "REVIEW_UNANNOTATED")
        self.assertIn("Annotation Retrieval Failure", result["priority_label"])
        self.assertEqual(result["evidence_completeness"], "INSUFFICIENT")
        self.assertTrue(result["requires_manual_review"])
        self.assertTrue(any("Missing external evidence cannot be assumed benign" in l for l in result["limitations"]))

    # -------------------------------------------------------------------------
    # Test 12: Low-Quality Variant Call -> Demoted to REVIEW_UNCERTAIN
    # -------------------------------------------------------------------------
    def test_lowqual_variant_caveat(self):
        # Case A: Low QUAL (< 30) with pathogenic claim
        var_low_qual = {
            "variant_id": "chr17-43045629-C-T",
            "chrom": "17",
            "pos": 43045629,
            "ref": "C",
            "alt": "T",
            "qual": 18.5,  # Below heuristic threshold of 30.0
            "filter": "PASS",
            "reference_status": "MATCH",
            "annotation_status": "ANNOTATED",
            "clinical_significance": "Pathogenic",
            "gene": {"symbol": "BRCA1"},
            "clinvar": {
                "clinical_significance": "Pathogenic",
                "variation_id": "17667",
                "status": "RECORD_FOUND",
            },
            "conflicts": [],
            "warnings": [],
        }

        res_a = self.service.prioritize_variant(var_low_qual)
        self.assertEqual(res_a["priority_category"], "REVIEW_UNCERTAIN")
        self.assertIn("Low-Quality Variant Call", res_a["priority_label"])
        self.assertTrue(res_a["requires_manual_review"])
        self.assertTrue(any("QUAL=18.5" in w for w in res_a["quality_warnings"]))
        self.assertTrue(any("workflow heuristic" in l for l in res_a["limitations"]))

        # Case B: Non-PASS FILTER with pathogenic claim
        var_non_pass = {
            "variant_id": "chr17-43045629-C-T",
            "chrom": "17",
            "pos": 43045629,
            "ref": "C",
            "alt": "T",
            "qual": 50.0,
            "filter": "LowQual",  # Non-PASS filter
            "reference_status": "MATCH",
            "annotation_status": "ANNOTATED",
            "clinical_significance": "Pathogenic",
            "gene": {"symbol": "BRCA1"},
            "clinvar": {
                "clinical_significance": "Pathogenic",
                "variation_id": "17667",
                "status": "RECORD_FOUND",
            },
            "conflicts": [],
            "warnings": [],
        }

        res_b = self.service.prioritize_variant(var_non_pass)
        self.assertEqual(res_b["priority_category"], "REVIEW_UNCERTAIN")
        self.assertIn("Low-Quality Variant Call", res_b["priority_label"])
        self.assertTrue(res_b["requires_manual_review"])
        self.assertTrue(any("FILTER='LowQual'" in w for w in res_b["quality_warnings"]))

    # -------------------------------------------------------------------------
    # Test 13: Reference Genome Discordance -> REVIEW_UNCERTAIN
    # -------------------------------------------------------------------------
    def test_reference_mismatch_uncertain(self):
        var = {
            "variant_id": "chr1-115256529-A-G",
            "chrom": "1",
            "pos": 115256529,
            "ref": "A",
            "alt": "G",
            "qual": 99.0,
            "filter": "PASS",
            "reference_status": "MISMATCH",  # FASTA reports T at this coordinate
            "annotation_status": "ANNOTATED",
            "clinical_significance": "Pathogenic",  # Even with pathogenic claim, mismatch blocks HIGH!
            "gene": {"symbol": "NRAS"},
            "clinvar": {
                "clinical_significance": "Pathogenic",
                "variation_id": "9999",
                "status": "RECORD_FOUND",
            },
            "conflicts": [],
            "warnings": ["Reference allele 'A' does not match reference genome FASTA."],
        }

        result = self.service.prioritize_variant(var)

        self.assertEqual(result["priority_category"], "REVIEW_UNCERTAIN")
        self.assertIn("Reference Genome Mismatch", result["priority_label"])
        self.assertTrue(result["requires_manual_review"])
        self.assertTrue(any("alignment error" in l for l in result["limitations"]))

    def test_reference_status_unavailable_or_unchecked(self):
        var = {
            "variant_id": "chr17-43045629-C-T",
            "chrom": "17",
            "pos": 43045629,
            "ref": "C",
            "alt": "T",
            "qual": 150.0,
            "filter": "PASS",
            "reference_status": "UNAVAILABLE",  # Unavailable/missing reference validation
            "annotation_status": "ANNOTATED",
            "clinical_significance": "Pathogenic",
            "gene": {"symbol": "BRCA1"},
            "clinvar": {
                "clinical_significance": "Pathogenic",
                "review_stars": 2,
                "variation_id": "17667",
                "status": "RECORD_FOUND",
            },
            "conflicts": [],
            "warnings": [],
        }

        result = self.service.prioritize_variant(var)

        self.assertEqual(result["priority_category"], "REVIEW_HIGH")
        # Completeness MUST be downgraded to PARTIAL because reference concordance was UNAVAILABLE
        self.assertEqual(result["evidence_completeness"], "PARTIAL")
        self.assertTrue(result["requires_manual_review"])
        self.assertTrue(any("Reference genome concordance status is 'UNAVAILABLE'" in l for l in result["limitations"]))
        self.assertTrue(any("Evidence completeness cannot be confirmed as COMPLETE" in l for l in result["limitations"]))

    # -------------------------------------------------------------------------
    # Test 14: Missing or Ambiguous Consequence -> REVIEW_UNCERTAIN
    # -------------------------------------------------------------------------
    def test_missing_or_ambiguous_consequence(self):
        var = {
            "variant_id": "chr17-7674220-C-A",
            "chrom": "17",
            "pos": 7674220,
            "ref": "C",
            "alt": "A",
            "qual": 100.0,
            "filter": "PASS",
            "reference_status": "MATCH",
            "annotation_status": "PARTIAL",
            "clinical_significance": None,
            "gene": {"symbol": "TP53"},
            "consequence": None,  # Consequence completely missing
            "clinvar": {"status": "NO_RECORD"},
            "conflicts": [],
            "warnings": [],
        }

        result = self.service.prioritize_variant(var)

        self.assertEqual(result["priority_category"], "REVIEW_UNCERTAIN")
        self.assertTrue(result["requires_manual_review"])
        self.assertTrue(any("uncharacterized or ambiguous" in r for r in result["priority_reasons"]))
        self.assertTrue(any("Consequence prediction is missing" in l for l in result["limitations"]))

    # -------------------------------------------------------------------------
    # Test 15: Multiallelic Variant Call Handling
    # -------------------------------------------------------------------------
    def test_multiallelic_variant_handling(self):
        var = {
            "variant_id": "chr1-115256529-T-G",
            "chrom": "1",
            "pos": 115256529,
            "ref": "T",
            "alt": "G",
            "qual": 85.0,
            "filter": "PASS",
            "reference_status": "MATCH",
            "is_multiallelic": True,
            "multiallelic_index": 1,
            "annotation_status": "ANNOTATED",
            "clinical_significance": "Benign",
            "gene": {"symbol": "NRAS"},
            "clinvar": {
                "clinical_significance": "Benign",
                "variation_id": "1234",
                "status": "RECORD_FOUND",
            },
            "conflicts": [],
            "warnings": [],
        }

        result = self.service.prioritize_variant(var)

        self.assertEqual(result["priority_category"], "REVIEW_STANDARD")
        self.assertTrue(result["requires_manual_review"])
        self.assertTrue(any("Variant call is multiallelic (index: 1)" in l for l in result["limitations"]))
        self.assertTrue(any("specific alternate allele 'G'" in l for l in result["limitations"]))

    # -------------------------------------------------------------------------
    # Test 16: Invariant Safeguards: Manual Review & Pristine Annotation
    # -------------------------------------------------------------------------
    def test_every_result_requires_manual_review_and_preserves_annotation(self):
        fixtures = [
            # High priority live ClinVar
            {
                "variant_id": "v1", "ref": "A", "alt": "G", "qual": 100.0, "filter": "PASS",
                "clinical_significance": "Pathogenic", "gene": {"symbol": "BRCA1"},
                "clinvar": {"clinical_significance": "Pathogenic", "status": "RECORD_FOUND", "variation_id": "100"},
            },
            # High priority local knowledge
            {
                "variant_id": "v2", "ref": "C", "alt": "T", "qual": 100.0, "filter": "PASS",
                "clinical_significance": "Pathogenic", "clinical_significance_source": "GenomeAI Local Knowledge",
                "local_knowledge": {"clinical_significance": "Pathogenic", "allele_id": 50},
            },
            # Standard priority benign
            {
                "variant_id": "v3", "ref": "T", "alt": "C", "qual": 90.0, "filter": "PASS",
                "clinical_significance": "Benign", "gene": {"symbol": "TP53"},
                "clinvar": {"clinical_significance": "Benign", "status": "RECORD_FOUND", "variation_id": "200"},
            },
            # Uncertain VUS
            {
                "variant_id": "v4", "ref": "G", "alt": "A", "qual": 80.0, "filter": "PASS",
                "clinical_significance": "Uncertain significance",
                "clinvar": {"clinical_significance": "Uncertain significance", "status": "RECORD_FOUND", "variation_id": "300"},
            },
            # Uncertain conflicting
            {
                "variant_id": "v5", "ref": "A", "alt": "T", "qual": 80.0, "filter": "PASS",
                "conflicts": ["ClinVar reports conflicting classifications"],
            },
            # Uncertain low quality
            {
                "variant_id": "v6", "ref": "C", "alt": "G", "qual": 15.0, "filter": "PASS",
                "clinical_significance": "Pathogenic",
            },
            # Uncertain mismatch
            {
                "variant_id": "v7", "ref": "T", "alt": "A", "qual": 80.0, "filter": "PASS",
                "reference_status": "MISMATCH",
            },
            # Uncertain unresolved match
            {
                "variant_id": "v8", "ref": "G", "alt": "C", "qual": 80.0, "filter": "PASS",
                "clinvar": {"status": "UNRESOLVED_MATCH"},
            },
            # Unannotated failure
            {
                "variant_id": "v9", "ref": "A", "alt": "C", "qual": 80.0, "filter": "PASS",
                "annotation_status": "FAILED",
            },
            # Unannotated no records
            {
                "variant_id": "v10", "ref": "C", "alt": "T", "qual": 80.0, "filter": "PASS",
                "annotation_status": "UNANNOTATED",
            },
            # Unsupported malformed
            {
                "variant_id": "v11", "ref": "", "alt": "T", "annotation_status": "UNSUPPORTED",
            },
        ]

        for idx, var in enumerate(fixtures):
            var_copy = copy.deepcopy(var)
            result = self.service.prioritize_variant(var)

            # Safeguard 1: requires_manual_review is unconditionally True
            self.assertIn("requires_manual_review", result, f"Fixture {idx} missing requires_manual_review")
            self.assertIs(result["requires_manual_review"], True, f"Fixture {idx} has requires_manual_review != True")

            # Safeguard 4: annotated_variant is preserved strictly intact
            self.assertIn("annotated_variant", result, f"Fixture {idx} missing annotated_variant")
            self.assertEqual(result["annotated_variant"], var_copy, f"Fixture {idx} mutated annotated_variant")

            # Mutate returned dictionary and ensure original is not affected (deep copy test)
            result["annotated_variant"]["TAMPER_KEY"] = "TAMPER_VALUE"
            self.assertNotIn("TAMPER_KEY", var, f"Fixture {idx} leaked mutation into input dictionary")

    # -------------------------------------------------------------------------
    # Test 17: Deterministic Repeatability
    # -------------------------------------------------------------------------
    def test_deterministic_repeatability(self):
        var = {
            "variant_id": "chr17-43045629-C-T",
            "chrom": "17",
            "pos": 43045629,
            "ref": "C",
            "alt": "T",
            "qual": 150.0,
            "filter": "PASS",
            "reference_status": "MATCH",
            "annotation_status": "ANNOTATED",
            "clinical_significance": "Pathogenic",
            "gene": {"symbol": "BRCA1"},
            "clinvar": {
                "clinical_significance": "Pathogenic",
                "review_stars": 2,
                "variation_id": "17667",
                "status": "RECORD_FOUND",
            },
            "conflicts": [],
            "warnings": [],
        }

        first_res = self.service.prioritize_variant(var)

        for _ in range(50):
            res = self.service.prioritize_variant(var)
            self.assertEqual(res["priority_category"], first_res["priority_category"])
            self.assertEqual(res["priority_label"], first_res["priority_label"])
            self.assertEqual(res["evidence_completeness"], first_res["evidence_completeness"])
            self.assertEqual(res["priority_reasons"], first_res["priority_reasons"])
            self.assertEqual(res["limitations"], first_res["limitations"])
            self.assertEqual(res["requires_manual_review"], first_res["requires_manual_review"])

    # -------------------------------------------------------------------------
    # Test 18: Batch Prioritization & Module Convenience Functions
    # -------------------------------------------------------------------------
    def test_batch_prioritization_and_module_helpers(self):
        v1 = {
            "variant_id": "v1", "ref": "A", "alt": "G", "qual": 100.0, "filter": "PASS",
            "clinical_significance": "Pathogenic", "clinvar": {"status": "RECORD_FOUND", "clinical_significance": "Pathogenic", "variation_id": "1"},
        }
        v2 = {
            "variant_id": "v2", "ref": "C", "alt": "T", "qual": 90.0, "filter": "PASS",
            "clinical_significance": "Benign", "clinvar": {"status": "RECORD_FOUND", "clinical_significance": "Benign", "variation_id": "2"},
        }

        # Test batch prioritize
        batch_results = prioritize_variants([v1, v2])
        self.assertEqual(len(batch_results), 2)
        self.assertEqual(batch_results[0]["priority_category"], "REVIEW_HIGH")
        self.assertEqual(batch_results[1]["priority_category"], "REVIEW_STANDARD")

        # Test single helper
        single_res = prioritize_variant(v1)
        self.assertEqual(single_res["priority_category"], "REVIEW_HIGH")

        # Test singleton getter
        inst = get_variant_prioritizer()
        self.assertIsInstance(inst, VariantPrioritizationService)


if __name__ == "__main__":
    unittest.main()
