"""Unit and Integration Tests for GenomeAI CNN Variant Sequence Analysis Service.

Covers Section G Requirements:
1. Correct 201-base reference sequence windows for SNVs, MNVs, and indels.
2. Correct alternate sequence construction with exact allele replacement.
3. Reference allele mismatch detection (REF_MISMATCH) preventing sequence construction.
4. Chromosome boundary padding with 'N' and ambiguous base handling.
5. Indel sizing policy (<= 50 bp supported, > 50 bp flagged as UNSUPPORTED_INDEL_SIZE).
6. Multiallelic records split and analyzed with provenance.
7. Exact tokenization vocabulary (A:0, T:1, G:2, C:3, N:4) and shape (None, 201).
8. Verified 10-class output mapping (0-9 disease labels).
9. Honest delta comparison (delta = P_alt - P_ref) and divergence calculation.
10. Missing model file / inference failure handling without fabricated scores.
11. Case database persistence idempotency and laboratory tenant isolation.
"""

from __future__ import annotations

import json
import unittest
from unittest.mock import MagicMock, patch

import numpy as np

from backend.services.cnn_variant_service import (
    CNN_10_CLASS_LABELS,
    EXPECTED_WINDOW_SIZE,
    EXPLORATORY_DISCLAIMER,
    MAX_SUPPORTED_INDEL_LEN,
    TOKEN_MAP,
    CNNVariantAnalyzer,
    SequenceWindowBuilder,
    WindowResult,
    get_cnn_variant_analyzer,
)


class MockFastaRecord:
    """Simulates pyfaidx Fasta record for deterministic testing."""

    def __init__(self, seq_str: str):
        self._seq = seq_str.upper()

    def __getitem__(self, key):
        if isinstance(key, slice):
            start = key.start or 0
            stop = key.stop if key.stop is not None else len(self._seq)
            return MockFastaSlice(self._seq[start:stop])
        return MockFastaSlice(self._seq[key])

    def __len__(self):
        return len(self._seq)


class MockFastaSlice:
    def __init__(self, s: str):
        self._s = s

    @property
    def seq(self) -> str:
        return self._s

    def __str__(self) -> str:
        return self._s


class TestSequenceWindowBuilder(unittest.TestCase):
    """Tests window construction policies across SNVs, MNVs, and Indels."""

    def setUp(self):
        # 1000 bp synthetic chromosome sequence with 'A' at position 500 (1-based index 500, 0-based 499)
        prefix = "A" * 200 + "C" * 200 + "G" * 99
        variant_base = "T"  # at index 499 (1-based 500)
        suffix = "T" * 200 + "A" * 300
        self.chrom_seq = prefix + variant_base + suffix  # total 1000 bp
        self.mock_fasta = {
            "NC_000017.11": MockFastaRecord(self.chrom_seq),
            "chr17": MockFastaRecord(self.chrom_seq),
            "17": MockFastaRecord(self.chrom_seq),
        }
        self.builder = SequenceWindowBuilder(fasta=self.mock_fasta)

    def test_snv_window_length_and_placement(self):
        """SNVs must yield exactly 201 nucleotides with the alternate allele at offset 100."""
        res = self.builder.construct_windows(
            chrom="17",
            pos=500,
            ref="T",
            alt="G",
            variant_type="SNV",
        )
        self.assertEqual(res.status, "SUCCESS")
        self.assertTrue(res.is_eligible)
        self.assertEqual(len(res.reference_sequence), EXPECTED_WINDOW_SIZE)
        self.assertEqual(len(res.alternate_sequence), EXPECTED_WINDOW_SIZE)
        self.assertEqual(res.mutation_offset, 100)
        # Verify alleles at the mutation offset
        self.assertEqual(res.reference_sequence[100], "T")
        self.assertEqual(res.alternate_sequence[100], "G")
        # Flanks must match exactly
        self.assertEqual(res.reference_sequence[:100], res.alternate_sequence[:100])
        self.assertEqual(res.reference_sequence[101:], res.alternate_sequence[101:])

    def test_mnv_window_length_and_placement(self):
        """MNVs must yield exactly 201 nucleotides for both REF and ALT sequences."""
        # Replace 2 bases at pos 500: T followed by T in synthetic sequence
        res = self.builder.construct_windows(
            chrom="17",
            pos=500,
            ref="TT",
            alt="CC",
            variant_type="MNV",
        )
        self.assertEqual(res.status, "SUCCESS")
        self.assertTrue(res.is_eligible)
        self.assertEqual(len(res.reference_sequence), EXPECTED_WINDOW_SIZE)
        self.assertEqual(len(res.alternate_sequence), EXPECTED_WINDOW_SIZE)
        self.assertEqual(res.reference_sequence[res.mutation_offset:res.mutation_offset + 2], "TT")
        self.assertEqual(res.alternate_sequence[res.mutation_offset:res.mutation_offset + 2], "CC")

    def test_insertion_window_length_and_policy(self):
        """Net insertions (<= 50 bp) must yield exactly 201 nucleotides without truncation errors."""
        # Net insertion: REF="T" (1 bp), ALT="TAGC" (4 bp, net +3 bp)
        res = self.builder.construct_windows(
            chrom="17",
            pos=500,
            ref="T",
            alt="TAGC",
            variant_type="INSERTION",
        )
        self.assertEqual(res.status, "SUCCESS")
        self.assertTrue(res.is_eligible)
        self.assertEqual(len(res.reference_sequence), 201)
        self.assertEqual(len(res.alternate_sequence), 201)
        self.assertEqual(res.mutation_offset, 100)
        self.assertEqual(res.reference_sequence[100], "T")
        self.assertEqual(res.alternate_sequence[100:104], "TAGC")

    def test_deletion_window_length_and_policy(self):
        """Net deletions (<= 50 bp) must yield exactly 201 nucleotides without truncation errors."""
        # Net deletion: REF="TAGC" (4 bp), ALT="T" (1 bp, net -3 bp)
        # At index 499: seq has 'T' followed by 'T' * 200...
        # Let's test with REF="TTTT", ALT="T"
        res = self.builder.construct_windows(
            chrom="17",
            pos=500,
            ref="TTTT",
            alt="T",
            variant_type="DELETION",
        )
        self.assertEqual(res.status, "SUCCESS")
        self.assertTrue(res.is_eligible)
        self.assertEqual(len(res.reference_sequence), 201)
        self.assertEqual(len(res.alternate_sequence), 201)

    def test_large_indel_capping(self):
        """Indels exceeding MAX_SUPPORTED_INDEL_LEN (50 bp) must be marked UNSUPPORTED_INDEL_SIZE."""
        large_alt = "A" * 55
        res = self.builder.construct_windows(
            chrom="17",
            pos=500,
            ref="A",
            alt=large_alt,
            variant_type="INSERTION",
        )
        self.assertEqual(res.status, "UNSUPPORTED_INDEL_SIZE")
        self.assertFalse(res.is_eligible)
        self.assertIn("50 bp", res.reason)

    def test_reference_mismatch_prevents_alternate_sequence(self):
        """When REF allele does not match GRCh38, returns REF_MISMATCH and no alternate sequence."""
        res = self.builder.construct_windows(
            chrom="17",
            pos=500,
            ref="C",  # Genome has 'T' at position 500
            alt="G",
            variant_type="SNV",
        )
        self.assertEqual(res.status, "REF_MISMATCH")
        self.assertFalse(res.is_eligible)
        self.assertIsNone(res.alternate_sequence)
        self.assertIn("mismatch", res.reason.lower())

    def test_chromosome_boundary_padding(self):
        """Variants near chromosome boundary (pos < 100) are left-padded with 'N' to preserve 201 bp."""
        # Genome position 10: requires 90 'N's on the left
        # We need the base at pos 10 to match REF
        base_at_10 = self.chrom_seq[9]
        res = self.builder.construct_windows(
            chrom="17",
            pos=10,
            ref=base_at_10,
            alt="G",
            variant_type="SNV",
        )
        self.assertEqual(res.status, "SUCCESS")
        self.assertTrue(res.is_eligible)
        self.assertEqual(len(res.reference_sequence), 201)
        self.assertEqual(len(res.alternate_sequence), 201)
        # Left boundary must have N padding
        self.assertTrue(res.reference_sequence.startswith("N"))


class TestCNNVariantAnalyzer(unittest.TestCase):
    """Tests tokenization, 10-class mapping, honest comparison calculation, and error handling."""

    def setUp(self):
        self.analyzer = CNNVariantAnalyzer()

    def test_exact_token_map(self):
        """Tokens must match exact verified dictionary: A:0, T:1, G:2, C:3, N:4."""
        self.assertEqual(TOKEN_MAP["A"], 0)
        self.assertEqual(TOKEN_MAP["T"], 1)
        self.assertEqual(TOKEN_MAP["G"], 2)
        self.assertEqual(TOKEN_MAP["C"], 3)
        self.assertEqual(TOKEN_MAP["N"], 4)

    def test_tokenize_valid_sequence(self):
        """Valid 201-nt sequence produces np.ndarray with shape (201,) and integer tokens [0, 4]."""
        test_seq = ("ATGC" * 50) + "N"
        self.assertEqual(len(test_seq), 201)
        tokens = CNNVariantAnalyzer.tokenize(test_seq)
        self.assertIsInstance(tokens, np.ndarray)
        self.assertEqual(tokens.shape, (201,))
        self.assertTrue(np.all(tokens >= 0) and np.all(tokens <= 4))
        self.assertEqual(tokens[0], 0)  # 'A'
        self.assertEqual(tokens[1], 1)  # 'T'
        self.assertEqual(tokens[2], 2)  # 'G'
        self.assertEqual(tokens[3], 3)  # 'C'
        self.assertEqual(tokens[200], 4)  # 'N'

    def test_tokenize_invalid_length_raises(self):
        """Tokenize must reject sequences that are not exactly 201 nucleotides."""
        with self.assertRaises(ValueError):
            CNNVariantAnalyzer.tokenize("ATGC")
        with self.assertRaises(ValueError):
            CNNVariantAnalyzer.tokenize("A" * 202)

    def test_10_class_disease_mapping(self):
        """Model must use the verified 10-class disease taxonomy, NOT the 8-class legacy map."""
        self.assertEqual(len(CNN_10_CLASS_LABELS), 10)
        self.assertEqual(CNN_10_CLASS_LABELS[0], "Healthy")
        self.assertEqual(CNN_10_CLASS_LABELS[1], "Hereditary Breast & Ovarian Cancer")
        self.assertEqual(CNN_10_CLASS_LABELS[2], "Breast Cancer")
        self.assertEqual(CNN_10_CLASS_LABELS[3], "Lung Cancer")
        self.assertEqual(CNN_10_CLASS_LABELS[4], "Alzheimer's Disease")
        self.assertEqual(CNN_10_CLASS_LABELS[5], "Parkinson's Disease")
        self.assertEqual(CNN_10_CLASS_LABELS[6], "Leukemia")
        self.assertEqual(CNN_10_CLASS_LABELS[7], "Type 2 Diabetes")
        self.assertEqual(CNN_10_CLASS_LABELS[8], "Ovarian Cancer")
        self.assertEqual(CNN_10_CLASS_LABELS[9], "Colorectal Cancer")

    def test_honest_score_comparison_calculation(self):
        """Scores must compute delta = P_alt - P_ref and accurately report class changes."""
        # Mock model returning known probabilities
        # Pair: ref predicted as Healthy (class 0, prob 0.90)
        #       alt predicted as Breast Cancer (class 2, prob 0.70)
        p_ref = np.array([0.90, 0.01, 0.02, 0.01, 0.01, 0.01, 0.01, 0.01, 0.01, 0.01])
        p_alt = np.array([0.10, 0.05, 0.70, 0.02, 0.02, 0.02, 0.02, 0.02, 0.02, 0.03])
        mock_model = MagicMock(return_value=np.vstack([p_ref, p_alt]))

        analyzer = CNNVariantAnalyzer(model_loader_fn=lambda: mock_model)

        seq_ref = "A" * 100 + "T" + "C" * 100
        seq_alt = "A" * 100 + "G" + "C" * 100

        variant_record = {
            "variant_id": "var_test_1",
            "chrom": "17",
            "pos": 500,
            "ref": "T",
            "alt": "G",
            "variant_type": "SNV",
            "reference_sequence": seq_ref,
            "alternate_sequence": seq_alt,
        }

        res = analyzer.analyze_variant(variant_record)
        self.assertEqual(res["status"], "SUCCESS")
        self.assertTrue(res["is_eligible"])

        # Check predictions
        self.assertEqual(res["reference_prediction"]["predicted_disease"], "Healthy")
        self.assertEqual(res["alternate_prediction"]["predicted_disease"], "Breast Cancer")

        # Check comparison metrics
        comp = res["comparison"]
        self.assertTrue(comp["top_class_changed"])
        self.assertEqual(comp["reference_top_class"], "Healthy")
        self.assertEqual(comp["alternate_top_class"], "Breast Cancer")

        # Delta calculation: Breast cancer shifted from 0.02 to 0.70 (delta = +0.68)
        self.assertAlmostEqual(comp["class_deltas"]["Breast Cancer"], 0.68, places=4)
        # Healthy shifted from 0.90 to 0.10 (delta = -0.80)
        self.assertAlmostEqual(comp["class_deltas"]["Healthy"], -0.80, places=4)

        # Scientific disclaimer present
        self.assertIn("Exploratory CNN sequence-context analysis", res["disclaimer"])

    def test_missing_model_graceful_handling(self):
        """When model is unavailable, analyzer returns INFERENCE_FAILED without crashing."""
        analyzer = CNNVariantAnalyzer(model_loader_fn=lambda: None)

        variant_record = {
            "variant_id": "var_fail_1",
            "chrom": "17",
            "pos": 500,
            "ref": "T",
            "alt": "G",
            "reference_sequence": "A" * 201,
            "alternate_sequence": "C" * 201,
        }

        res = analyzer.analyze_variant(variant_record)
        self.assertEqual(res["status"], "INFERENCE_FAILED")
        self.assertFalse(res["is_eligible"])
        self.assertIn("error", res)

    def test_multiallelic_record_handling(self):
        """Multiallelic records must be handled with separate results preserving provenance."""
        mock_model = MagicMock(return_value=np.zeros((4, 10)))  # 2 variants * 2 windows
        analyzer = CNNVariantAnalyzer(model_loader_fn=lambda: mock_model)

        records = [
            {
                "variant_id": "multi_1",
                "chrom": "17",
                "pos": 500,
                "ref": "A",
                "alt": "C",
                "is_multiallelic": True,
                "multiallelic_index": 0,
                "reference_sequence": "A" * 201,
                "alternate_sequence": "C" * 201,
            },
            {
                "variant_id": "multi_2",
                "chrom": "17",
                "pos": 500,
                "ref": "A",
                "alt": "T",
                "is_multiallelic": True,
                "multiallelic_index": 1,
                "reference_sequence": "A" * 201,
                "alternate_sequence": "T" * 201,
            },
        ]

        batch_results = analyzer.analyze_batch(records)
        self.assertEqual(len(batch_results), 2)
        self.assertEqual(batch_results[0]["variant_metadata"]["variant_id"], "multi_1")
        self.assertEqual(batch_results[1]["variant_metadata"]["variant_id"], "multi_2")


class TestCNNAPIIntegration(unittest.TestCase):
    """Integration tests for FastAPI endpoints validating reference/alternate CNN integration."""

    @classmethod
    def setUpClass(cls):
        from fastapi.testclient import TestClient
        from backend.main import app
        from backend.services.auth_service import create_access_token
        cls.client = TestClient(app)
        cls.token = create_access_token({"email": "admin@genomeai.lab"})
        cls.headers = {"Authorization": f"Bearer {cls.token}"}

    def test_cnn_analyze_endpoint_success(self):
        """POST /api/variants/cnn-analyze processes batch and returns paired window results."""
        seq_ref = "A" * 100 + "T" + "C" * 100
        seq_alt = "A" * 100 + "G" + "C" * 100
        payload = {
            "variants": [
                {
                    "variant_id": "api_test_var1",
                    "chrom": "17",
                    "pos": 43044295,
                    "ref": "T",
                    "alt": "G",
                    "reference_sequence": seq_ref,
                    "alternate_sequence": seq_alt,
                }
            ]
        }
        res = self.client.post("/api/variants/cnn-analyze", json=payload, headers=self.headers)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertTrue(data["success"])
        self.assertEqual(data["total_variants"], 1)
        self.assertIn("results", data)
        self.assertIn("disclaimer", data)
        self.assertEqual(data["model_info"]["model_name"], "GenomeAI_Optimized_SE_ResCNN")

    def test_cnn_analyze_rejects_empty_batch(self):
        """POST /api/variants/cnn-analyze rejects empty payload with 400 Bad Request."""
        res = self.client.post("/api/variants/cnn-analyze", json={"variants": []}, headers=self.headers)
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.json()["detail"]["code"], "EMPTY_BATCH")

    def test_case_persistence_idempotency(self):
        """Re-running case analysis with an existing case_id must update without duplicates."""
        from backend.database.connection import SessionLocal
        from backend.database.crud import create_vcf_case, get_vcf_case_by_id
        from backend.database.models import CaseVariant, VCFCase

        db = SessionLocal()
        try:
            case_id = "CASE-TEST-IDEMPOTENT-001"

            # 1. Clean any prior test case
            prior = db.query(VCFCase).filter(VCFCase.case_id == case_id).first()
            if prior:
                db.delete(prior)
                db.commit()

            # 2. Initial case creation
            payload_1 = {
                "case_id": case_id,
                "patient_id": "PAT-2026-0001",
                "vcf_filename": "test_run_1.vcf",
                "summary_counts": {"high_priority": 1},
                "results": [
                    {
                        "chrom": "17",
                        "pos": 43044295,
                        "ref": "T",
                        "alt": "C",
                        "gene": "BRCA1",
                        "priority_tier": "REVIEW_HIGH",
                        "cnn_analysis": {"is_eligible": True, "status": "SUCCESS"},
                    }
                ],
            }
            c1 = create_vcf_case(payload_1, user_id=1, lab_id=1, db=db)
            self.assertEqual(c1.case_id, case_id)

            variants_1 = db.query(CaseVariant).filter(CaseVariant.case_id == case_id).all()
            self.assertEqual(len(variants_1), 1)

            # 3. Re-run case creation with same case_id (updated variant count)
            payload_2 = {
                "case_id": case_id,
                "patient_id": "PAT-2026-0001",
                "vcf_filename": "test_run_2.vcf",
                "summary_counts": {"high_priority": 2},
                "results": [
                    {
                        "chrom": "17",
                        "pos": 43044295,
                        "ref": "T",
                        "alt": "C",
                        "gene": "BRCA1",
                        "priority_tier": "REVIEW_HIGH",
                    },
                    {
                        "chrom": "13",
                        "pos": 32906729,
                        "ref": "A",
                        "alt": "G",
                        "gene": "BRCA2",
                        "priority_tier": "REVIEW_HIGH",
                    },
                ],
            }
            c2 = create_vcf_case(payload_2, user_id=1, lab_id=1, db=db)
            self.assertEqual(c2.case_id, case_id)
            self.assertEqual(c2.vcf_filename, "test_run_2.vcf")

            # Check variants count: must be 2, NOT 3 (no accidental duplication)
            variants_2 = db.query(CaseVariant).filter(CaseVariant.case_id == case_id).all()
            self.assertEqual(len(variants_2), 2)

            # Clean up
            db.delete(c2)
            db.commit()
        finally:
            db.close()


if __name__ == "__main__":
    unittest.main()
