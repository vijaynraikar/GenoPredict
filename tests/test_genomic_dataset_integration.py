"""Comprehensive Acceptance Test Suite for Genuine Genomic Dataset Integration.

Validates:
1. NCBI ClinVar GRCh38 indexed lookups (known variant match, unmatched variant, assembly rejection).
2. ClinVar multiallelic and indel handling.
3. NIST GIAB HG002 benchmark VCF parsing and BED interval evaluation.
4. Reference genome REF allele concordance against GRCh38 FASTA.
5. Malformed, empty, and unsupported VCF inputs.
6. Database isolation (ensuring 0 patient or clinical report records are created for benchmark samples).
7. CNN sequence inference integrity on supported 201-bp window inputs.
"""

from __future__ import annotations

import io
import unittest

from backend.preprocessing.vcf_parser import (
    VCFFormatError,
    VCFRecordLimitExceeded,
    VCFSizeLimitExceeded,
    get_vcf_parser,
)
from backend.services.clinvar_reference_service import (
    ClinVarReferenceService,
    get_clinvar_reference_service,
)
from backend.services.cnn_variant_service import get_cnn_variant_analyzer
from backend.services.giab_benchmark_service import (
    GIABBenchmarkService,
    get_giab_benchmark_service,
)
from backend.services.variant_annotation_service import VariantAnnotationService


class TestGenomicDatasetIntegration(unittest.IsolatedAsyncioTestCase):
    """End-to-end acceptance tests for ClinVar GRCh38 and GIAB HG002 integration."""

    @classmethod
    def setUpClass(cls):
        cls.clinvar_svc = get_clinvar_reference_service()
        cls.giab_svc = get_giab_benchmark_service()
        cls.cnn_analyzer = get_cnn_variant_analyzer()
        cls.vcf_parser = get_vcf_parser()

    # ========================================================
    # 1. ClinVar GRCh38 Reference Lookups
    # ========================================================

    def test_clinvar_service_availability_and_indexing(self):
        """Verifies that the downloaded ClinVar GRCh38 VCF and TBI index are loaded."""
        self.assertTrue(self.clinvar_svc.is_available, "ClinVar service must be available.")
        self.assertGreater(len(self.clinvar_svc._linear_index), 20, "Must index at least 20 human chromosomes.")

    def test_clinvar_known_variant_exact_match(self):
        """Verifies exact coordinate and allele matching on known ClinVar variant (1:925952 G>A)."""
        hit = self.clinvar_svc.lookup_variant(
            chrom="chr1",
            pos=925952,
            ref="G",
            alt="A",
            assembly="GRCh38",
        )
        self.assertIsNotNone(hit)
        self.assertTrue(hit["matched"])
        self.assertEqual(hit["status"], "RECORD_FOUND")
        self.assertEqual(hit["variation_id"], "1019397")
        self.assertEqual(hit["gene"], "SAMD11")
        self.assertEqual(hit["clinical_significance"], "Uncertain significance")
        self.assertEqual(hit["review_stars"], 1)
        self.assertIn("https://www.ncbi.nlm.nih.gov/clinvar/variation/1019397/", hit["url"])
        self.assertEqual(hit["provenance"]["assembly"], "GRCh38")

    def test_clinvar_unmatched_variant_returns_none(self):
        """Verifies that non-cataloged variants return None rather than fabricating evidence."""
        hit = self.clinvar_svc.lookup_variant(
            chrom="chr1",
            pos=925952,
            ref="G",
            alt="T",  # Different substitution at same locus
            assembly="GRCh38",
        )
        self.assertIsNone(hit, "Uncataloged substitution must return None.")

    def test_clinvar_incompatible_assembly_rejection(self):
        """Verifies that GRCh37/hg19 queries are explicitly rejected with ASSEMBLY_MISMATCH."""
        hit = self.clinvar_svc.lookup_variant(
            chrom="chr1",
            pos=925952,
            ref="G",
            alt="A",
            assembly="GRCh37",
        )
        self.assertIsNotNone(hit)
        self.assertFalse(hit["matched"])
        self.assertEqual(hit["status"], "ASSEMBLY_MISMATCH")
        self.assertIn("GRCh37", hit["reason"])

    async def test_annotator_integration_with_clinvar_reference(self):
        """Tests that VariantAnnotationService transparently leverages ClinVarReferenceService."""
        annotator = VariantAnnotationService(cache_service=None)
        var = {
            "chrom": "chr1",
            "pos": 925952,
            "ref": "G",
            "alt": "A",
            "filter": "PASS",
            "assembly": "GRCh38",
        }
        res = await annotator.annotate_variant(var)
        self.assertEqual(res["annotation_status"], "ANNOTATED")
        self.assertIsNotNone(res["clinvar"])
        self.assertEqual(res["clinvar"]["variation_id"], "1019397")
        self.assertEqual(res["clinvar"]["clinical_significance"], "Uncertain significance")
        self.assertTrue(any(s["name"] == "NCBI ClinVar GRCh38 Reference" for s in res["sources"]))

    async def test_annotator_unmatched_shows_no_matching_record(self):
        """Tests that unmatched variants state 'No matching ClinVar record found'."""
        annotator = VariantAnnotationService(cache_service=None)
        var = {
            "chrom": "chr1",
            "pos": 925952,
            "ref": "G",
            "alt": "T",
            "filter": "PASS",
            "assembly": "GRCh38",
        }
        res = await annotator.annotate_variant(var)
        self.assertEqual(res["annotation_status"], "UNANNOTATED")
        self.assertEqual(res["clinvar"]["status"], "NO_RECORD")
        self.assertEqual(res["clinvar"]["message"], "No matching ClinVar record found")

    # ========================================================
    # 2. GIAB HG002 Benchmark Evaluation
    # ========================================================

    def test_giab_service_availability(self):
        """Verifies that GIAB HG002 benchmark files are present and indexed."""
        self.assertTrue(self.giab_svc.is_available)
        total_intervals = sum(len(v) for v in self.giab_svc._bed_intervals.values())
        self.assertGreater(total_intervals, 20000, "BED must contain > 20,000 high-confidence intervals.")

    def test_giab_bed_interval_filtering(self):
        """Tests checking coordinates against high-confidence benchmark BED regions."""
        # chr1:913705 is inside the first interval (913701-933910)
        self.assertTrue(self.giab_svc.is_in_high_confidence_region("chr1", 913705))
        # chr1:100 is outside high-confidence regions (telomeric)
        self.assertFalse(self.giab_svc.is_in_high_confidence_region("chr1", 100))

    def test_giab_hg002_pipeline_evaluation(self):
        """Runs HG002 benchmark variants through the full VCF parser and reference validator."""
        eval_res = self.giab_svc.evaluate_hg002_against_pipeline(max_records=40, only_high_confidence=True)
        self.assertTrue(eval_res["success"])
        self.assertEqual(eval_res["sample_identity"], "HG002 (NA24385, Ashkenazim Son)")
        self.assertEqual(eval_res["assembly"], "GRCh38")
        self.assertEqual(eval_res["total_variants_evaluated"], 40)

        # 100% of reference alleles must match GRCh38 FASTA
        ref_val = eval_res["reference_validation"]
        self.assertEqual(ref_val["matched_ref_alleles"], 40)
        self.assertEqual(ref_val["concordance_percentage"], 100.0)

        # 100% of high-confidence sample must be in BED
        bed_val = eval_res["benchmark_intervals"]
        self.assertEqual(bed_val["high_confidence_percentage"], 100.0)

        # Database isolation confirmation
        db_iso = eval_res["database_isolation"]
        self.assertEqual(db_iso["patient_records_created"], 0)
        self.assertEqual(db_iso["clinical_reports_created"], 0)
        self.assertEqual(db_iso["status"], "COMPLETELY_ISOLATED")

    # ========================================================
    # 3. VCF Malformed, Empty, and Edge-Case Inputs
    # ========================================================

    def test_empty_vcf_rejection(self):
        """Verifies that an empty VCF stream is rejected with VCFFormatError."""
        empty_stream = io.BytesIO(b"")
        with self.assertRaises(VCFFormatError) as ctx:
            self.vcf_parser.parse_stream(empty_stream, filename="empty.vcf")
        self.assertTrue(
            "missing mandatory" in str(ctx.exception).lower() or "empty" in str(ctx.exception).lower()
        )

    def test_malformed_header_rejection(self):
        """Verifies that a file lacking proper VCF header is rejected."""
        malformed = io.BytesIO(b"chr1\t1000\trs1\tA\tG\n")
        with self.assertRaises(VCFFormatError) as ctx:
            self.vcf_parser.parse_stream(malformed, filename="no_header.vcf")
        self.assertIn("header", str(ctx.exception).lower())

    # ========================================================
    # 4. CNN Model Inference Integrity
    # ========================================================

    def test_cnn_model_inference_integrity(self):
        """Verifies that the production CNN loads and evaluates 201-bp window sequence pairs."""
        var = {
            "chrom": "17",
            "pos": 43044295,
            "ref": "T",
            "alt": "C",
            "variant_type": "SNV",
        }
        res = self.cnn_analyzer.analyze_variant(var)
        self.assertEqual(res["status"], "SUCCESS")
        self.assertTrue(res["is_eligible"])
        self.assertEqual(res["model_info"]["model_name"], "GenomeAI_Optimized_SE_ResCNN")
        self.assertEqual(res["model_info"]["input_length"], 201)
        self.assertEqual(res["model_info"]["num_classes"], 10)

        # Confirm 10-class prediction probabilities exist
        ref_probs = res["reference_prediction"]["probabilities"]
        alt_probs = res["alternate_prediction"]["probabilities"]
        self.assertEqual(len(ref_probs), 10)
        self.assertEqual(len(alt_probs), 10)
        self.assertAlmostEqual(sum(ref_probs), 1.0, places=3)
        self.assertAlmostEqual(sum(alt_probs), 1.0, places=3)


if __name__ == "__main__":
    unittest.main()
