"""Integration & Authorization Tests for Variant Workspace API (Phase 2.3).

Tests:
1.  Authenticated success for batch annotation & prioritization
2.  Support for 'records' payload key alias (interoperability with /validate and /upload)
3.  Rejection of unauthenticated requests (missing and invalid Bearer tokens)
4.  Laboratory tenancy resolution and multi-tenant isolation
5.  Rejection of malformed JSON payloads and invalid schema types
6.  Rejection of empty variant batches
7.  Rejection of oversized variant batches (> 100 variants)
8.  Per-variant fault isolation: one malformed/failed record does not invalidate valid variants
9.  Strict preservation of input ordering and variant identifiers
10. Graceful handling of external ClinVar timeouts without false benign inferences
11. Unresolved ClinVar allele match safeguard (suppression of wrong consequence & REVIEW_UNCERTAIN)
"""

from __future__ import annotations

import asyncio
import unittest
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from backend.database.connection import SessionLocal
from backend.database.models import Laboratory, User
from backend.main import app
from backend.services.auth_service import create_access_token, get_password_hash


class TestVariantAnnotationAPI(unittest.TestCase):
    """Integration test suite for POST /api/variants/annotate endpoint."""

    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

        # Ensure default test user exists
        with SessionLocal() as db:
            user = db.query(User).filter(User.email == "admin@genomeai.lab").first()
            if not user:
                lab = db.query(Laboratory).first()
                if not lab:
                    lab = Laboratory(
                        lab_code="LAB-CENTRAL-01",
                        laboratory_name="Central Genomics Institute",
                        registration_number="REG-2026-CENTRAL",
                        email="admin@genomeai.lab",
                    )
                    db.add(lab)
                    db.commit()
                    db.refresh(lab)
                user = User(
                    email="admin@genomeai.lab",
                    password_hash=get_password_hash("admin123"),
                    full_name="Admin Director",
                    role="Director",
                    lab_id=lab.lab_id,
                )
                db.add(user)
                db.commit()

            # Ensure a distinct second tenant laboratory & user exist for tenancy isolation testing
            second_lab = db.query(Laboratory).filter(Laboratory.lab_code == "LAB-TENANT-B").first()
            if not second_lab:
                second_lab = Laboratory(
                    lab_code="LAB-TENANT-B",
                    laboratory_name="Metropolitan Diagnostic Center",
                    registration_number="REG-2026-METRO-B",
                    email="director@metrodiag.org",
                )
                db.add(second_lab)
                db.commit()
                db.refresh(second_lab)

            second_user = db.query(User).filter(User.email == "director@metrodiag.org").first()
            if not second_user:
                second_user = User(
                    email="director@metrodiag.org",
                    password_hash=get_password_hash("metro123"),
                    full_name="Metro Director",
                    role="Director",
                    lab_id=second_lab.lab_id,
                )
                db.add(second_user)
                db.commit()

        cls.token_lab_a = create_access_token({"email": "admin@genomeai.lab"})
        cls.headers_lab_a = {"Authorization": f"Bearer {cls.token_lab_a}"}

        cls.token_lab_b = create_access_token({"email": "director@metrodiag.org"})
        cls.headers_lab_b = {"Authorization": f"Bearer {cls.token_lab_b}"}

    # -------------------------------------------------------------------------
    # 1. Authenticated Success
    # -------------------------------------------------------------------------
    def test_annotate_authenticated_success(self):
        payload = {
            "assembly": "GRCh38",
            "variants": [
                {
                    "variant_id": "VAR-001",
                    "chrom": "17",
                    "pos": 43044295,
                    "ref": "T",
                    "alt": "C",
                    "id": "rs80357906",
                    "qual": 99.0,
                    "filter": "PASS",
                    "reference_status": "MATCH",
                    "info": {"GENE": "BRCA1", "CLNSIG": "Pathogenic"},
                },
                {
                    "variant_id": "VAR-002",
                    "chrom": "1",
                    "pos": 115256529,
                    "ref": "T",
                    "alt": "C",
                    "id": "rs375924",
                    "qual": 90.0,
                    "filter": "PASS",
                    "reference_status": "MATCH",
                    "info": {"GENE": "NRAS"},
                },
            ],
        }

        mock_cv_1 = {
            "clinvar_id": "17667",
            "title": "NM_007294.4(BRCA1):c.5266T>C (p.Tyr1756His)",
            "clinical_significance": "Pathogenic",
            "review_status": "criteria provided, multiple submitters, no conflicts",
            "molecular_consequence": "missense_variant",
            "clinvar_accession": "VCV000017667.1",
            "supporting_submissions": 5,
            "associated_diseases": ["Hereditary breast and ovarian cancer syndrome"],
            "ref": "T",
            "alt": "C",
            "verified": True,
        }
        mock_cv_2 = {
            "clinvar_id": "375924",
            "title": "NM_002524.5(NRAS):c.100T>C (p.Gly34Gly)",
            "clinical_significance": "Benign",
            "review_status": "criteria provided, multiple submitters, no conflicts",
            "molecular_consequence": "synonymous_variant",
            "clinvar_accession": "VCV000375924.1",
            "supporting_submissions": 2,
            "associated_diseases": [],
            "ref": "T",
            "alt": "C",
            "verified": True,
        }

        async def mock_clinvar(rsid=None, variation_id=None, gene_symbol=None):
            if rsid == "rs80357906" or gene_symbol == "BRCA1":
                return mock_cv_1
            return mock_cv_2

        async def mock_ncbi_gene(gene_symbol=None, gene_id=None):
            return {
                "gene_name": f"{gene_symbol} Protein",
                "ncbi_gene_id": "100",
                "verified": True,
            }

        with patch("backend.cache.evidence_cache.EvidenceCache.get", return_value=None), \
             patch("backend.services.variant_annotation_service.fetch_clinvar_evidence", side_effect=mock_clinvar), \
             patch("backend.services.variant_annotation_service.fetch_ncbi_gene_evidence", side_effect=mock_ncbi_gene):

            response = self.client.post("/api/variants/annotate", json=payload, headers=self.headers_lab_a)

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["success"])
        self.assertEqual(data["total_variants"], 2)
        self.assertEqual(len(data["results"]), 2)

        # Check First Variant (Pathogenic -> REVIEW_HIGH)
        res1 = data["results"][0]
        self.assertEqual(res1["variant_id"], "VAR-001")
        self.assertEqual(res1["input_index"], 0)
        self.assertIn("annotation", res1)
        self.assertIn("prioritization", res1)
        self.assertEqual(res1["prioritization"]["priority_category"], "REVIEW_HIGH")
        self.assertTrue(res1["prioritization"]["requires_manual_review"])
        self.assertTrue(res1["requires_manual_review"])
        self.assertEqual(res1["reference_status"], "MATCH")
        self.assertIsInstance(res1["sources"], list)
        self.assertIsInstance(res1["conflicts"], list)
        self.assertIsInstance(res1["warnings"], list)
        self.assertIsInstance(res1["limitations"], list)

        # Check Second Variant (Benign -> REVIEW_STANDARD)
        res2 = data["results"][1]
        self.assertEqual(res2["variant_id"], "VAR-002")
        self.assertEqual(res2["input_index"], 1)
        self.assertEqual(res2["prioritization"]["priority_category"], "REVIEW_STANDARD")
        self.assertTrue(res2["requires_manual_review"])

        # Check Tenancy & User Context
        self.assertIn("user_context", data)
        self.assertIn("laboratory", data["user_context"])
        self.assertIn("Central Genomics Institute", data["user_context"]["laboratory"])

    # -------------------------------------------------------------------------
    # 2. Interoperability with 'records' Key Alias
    # -------------------------------------------------------------------------
    def test_annotate_accepts_records_alias(self):
        payload = {
            "records": [
                {
                    "variant_id": "REC-001",
                    "chrom": "13",
                    "pos": 32906729,
                    "ref": "C",
                    "alt": "T",
                    "filter": "PASS",
                    "info": {"GENE": "BRCA2"},
                }
            ]
        }

        with patch("backend.services.variant_annotation_service.fetch_clinvar_evidence", new_callable=AsyncMock) as mock_cv, \
             patch("backend.services.variant_annotation_service.fetch_ncbi_gene_evidence", new_callable=AsyncMock) as mock_gene:
            mock_cv.return_value = None
            mock_gene.return_value = None

            response = self.client.post("/api/variants/annotate", json=payload, headers=self.headers_lab_a)

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["success"])
        self.assertEqual(data["total_variants"], 1)
        self.assertEqual(data["results"][0]["variant_id"], "REC-001")

    # -------------------------------------------------------------------------
    # 3. Unauthenticated Access Rejection
    # -------------------------------------------------------------------------
    def test_annotate_unauthenticated_rejected(self):
        payload = {"variants": [{"chrom": "17", "pos": 43044295, "ref": "T", "alt": "C"}]}

        # Missing Authorization Header
        res_no_auth = self.client.post("/api/variants/annotate", json=payload)
        self.assertEqual(res_no_auth.status_code, 401)
        self.assertIn("Authentication required", res_no_auth.json()["detail"]["message"])

        # Invalid/Corrupted Bearer Token
        res_bad_token = self.client.post(
            "/api/variants/annotate",
            json=payload,
            headers={"Authorization": "Bearer INVALID_EXPIRED_OR_FORGED_JWT_TOKEN"},
        )
        self.assertEqual(res_bad_token.status_code, 401)

    # -------------------------------------------------------------------------
    # 4. Multi-Tenant Laboratory Isolation
    # -------------------------------------------------------------------------
    def test_annotate_tenancy_isolation(self):
        payload = {"variants": [{"chrom": "17", "pos": 43044295, "ref": "T", "alt": "C"}]}

        with patch("backend.services.variant_annotation_service.fetch_clinvar_evidence", new_callable=AsyncMock), \
             patch("backend.services.variant_annotation_service.fetch_ncbi_gene_evidence", new_callable=AsyncMock):

            # Query under Tenant A
            with patch("backend.services.variant_annotation_service.fetch_clinvar_evidence", new_callable=AsyncMock) as m_cv, \
                 patch("backend.services.variant_annotation_service.fetch_ncbi_gene_evidence", new_callable=AsyncMock) as m_g:
                m_cv.return_value = None
                m_g.return_value = None
                res_a = self.client.post("/api/variants/annotate", json=payload, headers=self.headers_lab_a)
                self.assertEqual(res_a.status_code, 200)
                data_a = res_a.json()
                self.assertEqual(data_a["user_context"]["laboratory"], "Central Genomics Institute")

            # Query under Tenant B
            with patch("backend.services.variant_annotation_service.fetch_clinvar_evidence", new_callable=AsyncMock) as m_cv, \
                 patch("backend.services.variant_annotation_service.fetch_ncbi_gene_evidence", new_callable=AsyncMock) as m_g:
                m_cv.return_value = None
                m_g.return_value = None
                res_b = self.client.post("/api/variants/annotate", json=payload, headers=self.headers_lab_b)
                self.assertEqual(res_b.status_code, 200)
                data_b = res_b.json()
                self.assertEqual(data_b["user_context"]["laboratory"], "Metropolitan Diagnostic Center")
                self.assertNotEqual(data_a["user_context"]["lab_id"], data_b["user_context"]["lab_id"])

    # -------------------------------------------------------------------------
    # 5. Malformed JSON & Schema Type Validation
    # -------------------------------------------------------------------------
    def test_annotate_rejects_malformed_json_and_input(self):
        # Malformed raw JSON payload
        res_raw = self.client.post(
            "/api/variants/annotate",
            content=b"{BAD_JSON_RAW_CONTENT",
            headers={"Authorization": f"Bearer {self.token_lab_a}", "Content-Type": "application/json"},
        )
        self.assertEqual(res_raw.status_code, 400)
        self.assertEqual(res_raw.json()["detail"]["code"], "MALFORMED_JSON")

        # Top-level JSON is an array rather than a dict
        res_arr = self.client.post(
            "/api/variants/annotate",
            json=[{"chrom": "1", "pos": 100}],
            headers=self.headers_lab_a,
        )
        self.assertEqual(res_arr.status_code, 400)
        self.assertEqual(res_arr.json()["detail"]["code"], "MALFORMED_INPUT")

        # Missing both 'variants' and 'records'
        res_missing = self.client.post(
            "/api/variants/annotate",
            json={"assembly": "GRCh38"},
            headers=self.headers_lab_a,
        )
        self.assertEqual(res_missing.status_code, 400)
        self.assertEqual(res_missing.json()["detail"]["code"], "MISSING_VARIANTS")

        # 'variants' is a string rather than a list
        res_str = self.client.post(
            "/api/variants/annotate",
            json={"variants": "chr17:43044295:T>C"},
            headers=self.headers_lab_a,
        )
        self.assertEqual(res_str.status_code, 400)
        self.assertEqual(res_str.json()["detail"]["code"], "INVALID_VARIANTS_TYPE")

    # -------------------------------------------------------------------------
    # 6. Empty Batch Rejection
    # -------------------------------------------------------------------------
    def test_annotate_rejects_empty_batch(self):
        payload = {"variants": []}
        res = self.client.post("/api/variants/annotate", json=payload, headers=self.headers_lab_a)
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.json()["detail"]["code"], "EMPTY_BATCH")

    # -------------------------------------------------------------------------
    # 7. Oversized Batch Rejection (> 100 Variants)
    # -------------------------------------------------------------------------
    def test_annotate_rejects_oversized_batch(self):
        # Create batch of 101 records
        variants_101 = [
            {"variant_id": f"V-{i}", "chrom": "1", "pos": i * 100, "ref": "A", "alt": "T"}
            for i in range(1, 102)
        ]
        payload = {"variants": variants_101}
        res = self.client.post("/api/variants/annotate", json=payload, headers=self.headers_lab_a)
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.json()["detail"]["code"], "BATCH_SIZE_EXCEEDED")
        self.assertEqual(res.json()["detail"]["max_batch_size"], 100)

    # -------------------------------------------------------------------------
    # 7b. Request-Body Payload Resource Limit (> 2 MB)
    # -------------------------------------------------------------------------
    def test_annotate_rejects_payload_too_large(self):
        # 1. Declared Content-Length exceeds 2 MB
        res_header = self.client.post(
            "/api/variants/annotate",
            content=b'{"variants": []}',
            headers={
                "Authorization": f"Bearer {self.token_lab_a}",
                "Content-Type": "application/json",
                "Content-Length": str(3 * 1024 * 1024),
            },
        )
        self.assertEqual(res_header.status_code, 413)
        self.assertEqual(res_header.json()["detail"]["code"], "PAYLOAD_TOO_LARGE")

        # 2. Actual stream payload exceeds 2 MB (without declared oversized Content-Length)
        large_padding = " " * (2 * 1024 * 1024 + 1024)
        large_json = f'{{"variants": [{{"chrom": "1", "pos": 100, "ref": "A", "alt": "T"}}], "pad": "{large_padding}"}}'.encode("utf-8")
        res_body = self.client.post(
            "/api/variants/annotate",
            content=large_json,
            headers={
                "Authorization": f"Bearer {self.token_lab_a}",
                "Content-Type": "application/json",
            },
        )
        self.assertEqual(res_body.status_code, 413)
        self.assertEqual(res_body.json()["detail"]["code"], "PAYLOAD_TOO_LARGE")

    # -------------------------------------------------------------------------
    # 8. Per-Variant Fault Isolation
    # -------------------------------------------------------------------------
    def test_annotate_per_variant_safe_failure(self):
        """Validates that malformed or non-dictionary entries do not invalidate valid variants."""
        payload = {
            "variants": [
                # 1. Valid variant
                {
                    "variant_id": "VALID-01",
                    "chrom": "17",
                    "pos": 43044295,
                    "ref": "T",
                    "alt": "C",
                    "filter": "PASS",
                },
                # 2. Malformed variant (invalid chromosome & negative coordinate)
                {
                    "variant_id": "BAD-02",
                    "chrom": "INVALID_CHR_99",
                    "pos": -50,
                    "ref": "A",
                    "alt": "T",
                },
                # 3. Non-dictionary element
                "INVALID_STRING_ENTRY",
            ]
        }

        with patch("backend.services.variant_annotation_service.fetch_clinvar_evidence", new_callable=AsyncMock) as mock_cv, \
             patch("backend.services.variant_annotation_service.fetch_ncbi_gene_evidence", new_callable=AsyncMock) as mock_gene:
            mock_cv.return_value = None
            mock_gene.return_value = None

            response = self.client.post("/api/variants/annotate", json=payload, headers=self.headers_lab_a)

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["success"])
        self.assertEqual(data["total_variants"], 3)
        self.assertEqual(len(data["results"]), 3)

        # Index 0: Valid variant processed successfully
        self.assertEqual(data["results"][0]["variant_id"], "VALID-01")
        self.assertIn(data["results"][0]["annotation"]["annotation_status"], ("UNANNOTATED", "PARTIAL", "ANNOTATED"))
        self.assertTrue(data["results"][0]["requires_manual_review"])

        # Index 1: Malformed variant returned as UNSUPPORTED and REVIEW_UNANNOTATED
        self.assertEqual(data["results"][1]["variant_id"], "BAD-02")
        self.assertEqual(data["results"][1]["annotation"]["annotation_status"], "UNSUPPORTED")
        self.assertEqual(data["results"][1]["prioritization"]["priority_category"], "REVIEW_UNANNOTATED")
        self.assertTrue(data["results"][1]["requires_manual_review"])

        # Index 2: Non-dictionary entry handled safely
        self.assertEqual(data["results"][2]["annotation"]["annotation_status"], "UNSUPPORTED")
        self.assertEqual(data["results"][2]["prioritization"]["priority_category"], "REVIEW_UNANNOTATED")
        self.assertTrue(data["results"][2]["requires_manual_review"])

    # -------------------------------------------------------------------------
    # 8b. Exception Sanitization (No Leaking of Raw Exception Strings)
    # -------------------------------------------------------------------------
    def test_annotate_sanitizes_internal_exceptions(self):
        """Ensures raw internal exceptions or sensitive server paths are not leaked in API responses."""
        payload = {
            "variants": [
                {
                    "variant_id": "ERR-VAR",
                    "chrom": "1",
                    "pos": 100,
                    "ref": "A",
                    "alt": "T",
                }
            ]
        }
        with patch(
            "backend.services.variant_annotation_service.VariantAnnotationService.annotate_variant",
            side_effect=RuntimeError("CRITICAL_DATABASE_PASSWORD_LEAK /var/secret/keys.env"),
        ):
            response = self.client.post("/api/variants/annotate", json=payload, headers=self.headers_lab_a)

        self.assertEqual(response.status_code, 200)
        res = response.json()["results"][0]
        response_text = str(res)
        self.assertNotIn("CRITICAL_DATABASE_PASSWORD_LEAK", response_text)
        self.assertNotIn("/var/secret/keys.env", response_text)
        self.assertEqual(res["annotation"]["annotation_status"], "FAILED")

    # -------------------------------------------------------------------------
    # 9. Strict Input Order & Identity Preservation
    # -------------------------------------------------------------------------
    def test_annotate_preserves_strict_input_ordering_and_identity(self):
        ids = ["VAR-ALPHA", "VAR-BETA", "VAR-GAMMA", "VAR-DELTA", "VAR-EPSILON"]
        variants = [
            {"variant_id": var_id, "chrom": "1", "pos": 1000 + i * 100, "ref": "A", "alt": "G"}
            for i, var_id in enumerate(ids)
        ]

        with patch("backend.services.variant_annotation_service.fetch_clinvar_evidence", new_callable=AsyncMock) as m_cv, \
             patch("backend.services.variant_annotation_service.fetch_ncbi_gene_evidence", new_callable=AsyncMock) as m_g:
            m_cv.return_value = None
            m_g.return_value = None

            response = self.client.post("/api/variants/annotate", json={"variants": variants}, headers=self.headers_lab_a)

        self.assertEqual(response.status_code, 200)
        results = response.json()["results"]
        self.assertEqual(len(results), 5)
        for i, expected_id in enumerate(ids):
            self.assertEqual(results[i]["variant_id"], expected_id)
            self.assertEqual(results[i]["input_index"], i)

    # -------------------------------------------------------------------------
    # 10. External API Timeout Handling (No False Benign)
    # -------------------------------------------------------------------------
    def test_annotate_partial_annotation_and_clinvar_timeout(self):
        payload = {
            "variants": [
                {
                    "variant_id": "TIMEOUT-VAR",
                    "chrom": "11",
                    "pos": 5227002,
                    "ref": "T",
                    "alt": "A",
                    "info": {"GENE": "HBB"},
                }
            ]
        }

        # Simulate timeout in external ClinVar query
        async def mock_timeout(*args, **kwargs):
            raise asyncio.TimeoutError("ClinVar query timed out after 5.0s.")

        with patch("backend.cache.evidence_cache.EvidenceCache.get", return_value=None), \
             patch("backend.services.variant_annotation_service.fetch_clinvar_evidence", side_effect=mock_timeout), \
             patch("backend.services.variant_annotation_service.fetch_ncbi_gene_evidence", new_callable=AsyncMock) as m_g:
            m_g.return_value = None

            response = self.client.post("/api/variants/annotate", json=payload, headers=self.headers_lab_a)

        self.assertEqual(response.status_code, 200)
        res = response.json()["results"][0]
        # Must not be classified as Benign (REVIEW_STANDARD)
        self.assertNotEqual(res["prioritization"]["priority_category"], "REVIEW_STANDARD")
        self.assertTrue(res["requires_manual_review"])
        self.assertTrue(any("timed out" in w.lower() for w in res["warnings"]))

    # -------------------------------------------------------------------------
    # 11. Unresolved Allele Match Safeguard
    # -------------------------------------------------------------------------
    def test_annotate_allele_verification_safeguard(self):
        """ClinVar candidate record with different alternate allele must not attach wrong consequence."""
        payload = {
            "variants": [
                {
                    "variant_id": "MISMATCH-ALLELE",
                    "chrom": "17",
                    "pos": 43045629,
                    "ref": "C",
                    "alt": "G",  # Query alternate allele is G
                    "id": "rs80357906",
                }
            ]
        }

        # ClinVar candidate describes C>T instead of C>G
        mock_cv_wrong_allele = {
            "clinvar_id": "17667",
            "title": "NM_007294.4(BRCA1):c.5266dupC (C>T)",
            "clinical_significance": "Pathogenic",
            "review_status": "criteria provided, multiple submitters, no conflicts",
            "molecular_consequence": "nonsense",
            "ref": "C",
            "alt": "T",  # Mismatched allele
            "verified": True,
        }

        with patch("backend.services.variant_annotation_service.fetch_clinvar_evidence", new_callable=AsyncMock) as mock_cv, \
             patch("backend.services.variant_annotation_service.fetch_ncbi_gene_evidence", new_callable=AsyncMock) as mock_gene:
            mock_cv.return_value = mock_cv_wrong_allele
            mock_gene.return_value = None

            response = self.client.post("/api/variants/annotate", json=payload, headers=self.headers_lab_a)

        self.assertEqual(response.status_code, 200)
        res = response.json()["results"][0]
        # Consequence and Pathogenic significance must NOT be attached from wrong allele
        self.assertEqual(res["prioritization"]["priority_category"], "REVIEW_UNCERTAIN")
        self.assertIn("Unresolved Allele Match", res["prioritization"]["priority_label"])
        self.assertTrue(res["requires_manual_review"])

    # -------------------------------------------------------------------------
    # 12. ClinVar Conflict Nuances (Requirement 4)
    # -------------------------------------------------------------------------
    def test_conflicting_submitter_assertions_preserved(self):
        """Genuine conflicting interpretations from submitters must be flagged and assigned REVIEW_CONFLICTING."""
        payload = {
            "variants": [
                {
                    "variant_id": "VAR-CONFLICT",
                    "chrom": "1",
                    "pos": 115256529,
                    "ref": "T",
                    "alt": "C",
                    "id": "rs375924",
                    "reference_status": "MATCH",
                    "filter": "PASS",
                    "info": {"GENE": "NRAS"},
                }
            ]
        }
        mock_cv = {
            "clinvar_id": "99901",
            "title": "NM_002524.5(NRAS):c.100T>C",
            "clinical_significance": "Conflicting interpretations of pathogenicity",
            "review_status": "criteria provided, conflicting interpretations",
            "ref": "T",
            "alt": "C",
            "verified": True,
        }
        with patch("backend.cache.evidence_cache.EvidenceCache.get", return_value=None), \
             patch("backend.services.variant_annotation_service.fetch_clinvar_evidence", new_callable=AsyncMock) as m_cv, \
             patch("backend.services.variant_annotation_service.fetch_ncbi_gene_evidence", new_callable=AsyncMock) as m_g:
            m_cv.return_value = mock_cv
            m_g.return_value = {"gene_name": "NRAS", "ncbi_gene_id": "4893", "verified": True}

            response = self.client.post("/api/variants/annotate", json=payload, headers=self.headers_lab_a)

        self.assertEqual(response.status_code, 200)
        res = response.json()["results"][0]
        self.assertEqual(res["prioritization"]["priority_category"], "REVIEW_UNCERTAIN")
        self.assertIn("Conflicting Evidence", res["prioritization"]["priority_label"])
        self.assertEqual(res["evidence_completeness"], "CONFLICTING")
        self.assertTrue(len(res["conflicts"]) > 0)
        self.assertTrue(any("conflict" in c.lower() for c in res["conflicts"]))

    def test_multiple_submitters_no_conflicts_not_flagged_as_conflict(self):
        """Status 'multiple submitters, no conflicts' must not create a false conflict."""
        payload = {
            "variants": [
                {
                    "variant_id": "VAR-NOCONFLICT",
                    "chrom": "17",
                    "pos": 43044295,
                    "ref": "T",
                    "alt": "C",
                    "id": "rs80357906",
                    "reference_status": "MATCH",
                    "filter": "PASS",
                    "info": {"GENE": "BRCA1"},
                }
            ]
        }
        mock_cv = {
            "clinvar_id": "17667",
            "title": "NM_007294.4(BRCA1):c.5266T>C",
            "clinical_significance": "Pathogenic",
            "review_status": "criteria provided, multiple submitters, no conflicts",
            "ref": "T",
            "alt": "C",
            "verified": True,
        }
        with patch("backend.cache.evidence_cache.EvidenceCache.get", return_value=None), \
             patch("backend.services.variant_annotation_service.fetch_clinvar_evidence", new_callable=AsyncMock) as m_cv, \
             patch("backend.services.variant_annotation_service.fetch_ncbi_gene_evidence", new_callable=AsyncMock) as m_g:
            m_cv.return_value = mock_cv
            m_g.return_value = {"gene_name": "BRCA1", "ncbi_gene_id": "672", "verified": True}

            response = self.client.post("/api/variants/annotate", json=payload, headers=self.headers_lab_a)

        self.assertEqual(response.status_code, 200)
        res = response.json()["results"][0]
        self.assertEqual(res["prioritization"]["priority_category"], "REVIEW_HIGH")
        self.assertEqual(res["conflicts"], [])
        self.assertEqual(res["annotation"]["clinvar"]["review_stars"], 2)

    def test_no_conflicts_phrase_in_review_does_not_suppress_real_conflict(self):
        """If ClinVar has a conflicting clinical significance, 'no conflicts' in review status must NOT suppress it."""
        payload = {
            "variants": [
                {
                    "variant_id": "VAR-SUPPRESSION-CHECK",
                    "chrom": "17",
                    "pos": 43044295,
                    "ref": "T",
                    "alt": "C",
                    "id": "rs80357906",
                    "reference_status": "MATCH",
                    "filter": "PASS",
                    "info": {"GENE": "BRCA1"},
                }
            ]
        }
        mock_cv = {
            "clinvar_id": "17667",
            "title": "NM_007294.4(BRCA1):c.5266T>C",
            "clinical_significance": "Conflicting classifications of pathogenicity",
            "review_status": "criteria provided, multiple submitters, no conflicts",
            "ref": "T",
            "alt": "C",
            "verified": True,
        }
        with patch("backend.cache.evidence_cache.EvidenceCache.get", return_value=None), \
             patch("backend.services.variant_annotation_service.fetch_clinvar_evidence", new_callable=AsyncMock) as m_cv, \
             patch("backend.services.variant_annotation_service.fetch_ncbi_gene_evidence", new_callable=AsyncMock) as m_g:
            m_cv.return_value = mock_cv
            m_g.return_value = {"gene_name": "BRCA1", "ncbi_gene_id": "672", "verified": True}

            response = self.client.post("/api/variants/annotate", json=payload, headers=self.headers_lab_a)

        self.assertEqual(response.status_code, 200)
        res = response.json()["results"][0]
        self.assertEqual(res["prioritization"]["priority_category"], "REVIEW_UNCERTAIN")
        self.assertIn("Conflicting Evidence", res["prioritization"]["priority_label"])
        self.assertEqual(res["evidence_completeness"], "CONFLICTING")
        self.assertTrue(len(res["conflicts"]) > 0)
        self.assertTrue(any("conflict" in c.lower() for c in res["conflicts"]))

    # -------------------------------------------------------------------------
    # 13. Evidence Completeness & Schema Parity (Requirement 3)
    # -------------------------------------------------------------------------
    def test_response_schema_preserves_all_evidence_fields(self):
        """Preserves review_stars, allele identity, source provenance, conflicts, warnings, and completeness."""
        payload = {
            "assembly": "GRCh38",
            "variants": [
                {
                    "variant_id": "VAR-SCHEMA-01",
                    "chrom": "17",
                    "pos": 43044295,
                    "ref": "T",
                    "alt": "C",
                    "id": "rs80357906",
                    "reference_status": "MATCH",
                    "filter": "PASS",
                    "qual": 99.5,
                    "info": {"GENE": "BRCA1"},
                }
            ]
        }
        mock_cv = {
            "clinvar_id": "17667",
            "title": "NM_007294.4(BRCA1):c.5266T>C",
            "clinical_significance": "Pathogenic",
            "review_status": "reviewed by expert panel",
            "molecular_consequence": "missense_variant",
            "ref": "T",
            "alt": "C",
            "verified": True,
        }
        with patch("backend.cache.evidence_cache.EvidenceCache.get", return_value=None), \
             patch("backend.services.variant_annotation_service.fetch_clinvar_evidence", new_callable=AsyncMock) as m_cv, \
             patch("backend.services.variant_annotation_service.fetch_ncbi_gene_evidence", new_callable=AsyncMock) as m_g:
            m_cv.return_value = mock_cv
            m_g.return_value = {"gene_name": "BRCA1", "ncbi_gene_id": "672", "verified": True}

            response = self.client.post("/api/variants/annotate", json=payload, headers=self.headers_lab_a)

        self.assertEqual(response.status_code, 200)
        data = response.json()
        res = data["results"][0]

        # Top-level item fields
        self.assertEqual(res["variant_id"], "VAR-SCHEMA-01")
        self.assertEqual(res["reference_status"], "MATCH")
        self.assertEqual(res["evidence_completeness"], "COMPLETE")
        self.assertIsInstance(res["sources"], list)
        self.assertIsInstance(res["conflicts"], list)
        self.assertIsInstance(res["warnings"], list)
        self.assertIsInstance(res["quality_warnings"], list)
        self.assertIsInstance(res["limitations"], list)
        self.assertTrue(res["requires_manual_review"])

        # Annotation schema preservation
        ann = res["annotation"]
        self.assertEqual(ann["chrom"], "17")
        self.assertEqual(ann["pos"], 43044295)
        self.assertEqual(ann["ref"], "T")
        self.assertEqual(ann["alt"], "C")
        self.assertEqual(ann["assembly"], "GRCh38")
        self.assertIsNotNone(ann["clinvar"])
        self.assertEqual(ann["clinvar"]["review_stars"], 3)  # expert panel = 3 stars
        self.assertEqual(ann["clinvar"]["clinical_significance"], "Pathogenic")

        # Prioritization schema preservation
        prio = res["prioritization"]
        self.assertEqual(prio["priority_category"], "REVIEW_HIGH")
        self.assertEqual(prio["evidence_completeness"], "COMPLETE")
        self.assertTrue(len(prio["supporting_evidence"]) > 0)
        self.assertEqual(prio["rule_version"], "2.2.0")

    # -------------------------------------------------------------------------
    # Phase 2.4 Regression Tests: Batch Evaluation Counts & Cache Reference Concordance
    # -------------------------------------------------------------------------
    def test_batch_annotation_counts_all_evaluated_records_with_breakdown(self):
        """Verifies that an eight-record dataset reports 8 evaluated variants with 3 complete and 5 partial."""
        # 8 variant inputs: 3 will resolve complete (with ClinVar + Gene), 5 partial
        variants = [
            # 3 Complete variants
            {"variant_id": f"COMPLETE_{i+1}", "chrom": "17", "pos": 43044295 + i * 10, "ref": "T", "alt": "C", "id": f"rs_c_{i}", "reference_status": "MATCH", "filter": "PASS", "info": {"GENE": f"GENE_C_{i}"}}
            for i in range(3)
        ] + [
            # 5 Partial variants (e.g. only Gene tag, ClinVar not found)
            {"variant_id": f"PARTIAL_{j+1}", "chrom": "13", "pos": 32906729 + j * 10, "ref": "A", "alt": "G", "id": f"rs_p_{j}", "reference_status": "MATCH", "filter": "PASS", "info": {"GENE": f"GENE_P_{j}"}}
            for j in range(5)
        ]

        async def mock_clinvar_selective(*, rsid=None, variation_id=None, gene_symbol=None, **kwargs):
            if rsid and "c" in str(rsid):
                return {
                    "clinvar_id": "17667",
                    "title": "NM_007294.4(BRCA1):c.5266T>C",
                    "clinical_significance": "Pathogenic",
                    "review_status": "criteria provided",
                    "molecular_consequence": "missense",
                    "ref": "T",
                    "alt": "C",
                    "verified": True,
                }
            return None

        async def mock_gene_selective(gene_symbol=None, **kwargs):
            return {"gene_name": gene_symbol, "ncbi_gene_id": "100", "verified": True}

        with patch("backend.cache.evidence_cache.EvidenceCache.get", return_value=None), \
             patch("backend.services.variant_annotation_service.fetch_clinvar_evidence", side_effect=mock_clinvar_selective), \
             patch("backend.services.variant_annotation_service.fetch_ncbi_gene_evidence", side_effect=mock_gene_selective):

            response = self.client.post(
                "/api/variants/annotate",
                json={"assembly": "GRCh38", "variants": variants},
                headers=self.headers_lab_a,
            )

        self.assertEqual(response.status_code, 200)
        data = response.json()

        # Crucial: Evaluated variant count must be 8 (total results), NOT merely the 3 complete
        self.assertEqual(len(data["results"]), 8)
        self.assertEqual(data["total_variants"], 8)
        self.assertEqual(data["annotated_count"], 3)
        self.assertEqual(data["partial_count"], 5)
        self.assertEqual(data["unannotated_count"], 0)

    def test_api_intake_unavailable_reference_not_overridden_by_cache(self):
        """Verifies that when evidence cache holds MATCH, a current UNAVAILABLE intake status is retained end-to-end."""
        key = "chr17:43044295:t>c:grch38"
        cached_entry = {
            "variant_id": "chr17:43044295:T>C",
            "assembly": "GRCh38",
            "chrom": "17",
            "pos": 43044295,
            "ref": "T",
            "alt": "C",
            "reference_status": "MATCH",
            "annotation_status": "ANNOTATED",
            "clinical_significance": "Pathogenic",
            "gene": {"symbol": "BRCA1", "name": "BRCA1 DNA repair associated"},
            "clinvar": {
                "variation_id": "17667",
                "accession": "RCV000017667",
                "clinical_significance": "Pathogenic",
                "review_stars": 3,
                "review_status": "reviewed by expert panel",
                "status": "RECORD_FOUND",
            },
            "sources": [{"name": "NCBI ClinVar API", "status": "RECORD_FOUND"}],
            "conflicts": [],
            "warnings": [],
        }

        payload = {
            "assembly": "GRCh38",
            "variants": [
                {
                    "variant_id": "VAR-UNAVAIL-01",
                    "chrom": "17",
                    "pos": 43044295,
                    "ref": "T",
                    "alt": "C",
                    "id": "rs80357906",
                    "reference_status": "UNAVAILABLE",
                    "filter": "PASS",
                }
            ]
        }

        with patch("backend.cache.evidence_cache.EvidenceCache.get", return_value=cached_entry):
            response = self.client.post("/api/variants/annotate", json=payload, headers=self.headers_lab_a)

        self.assertEqual(response.status_code, 200)
        data = response.json()
        item = data["results"][0]

        # Top-level and annotation reference status must be UNAVAILABLE, not cached MATCH
        self.assertEqual(item["reference_status"], "UNAVAILABLE")
        self.assertEqual(item["annotation"]["reference_status"], "UNAVAILABLE")

        # Prioritization must withhold COMPLETE completeness and record limitation
        self.assertEqual(item["evidence_completeness"], "PARTIAL")
        self.assertEqual(item["prioritization"]["evidence_completeness"], "PARTIAL")
        self.assertTrue(
            any("Reference genome concordance status is 'UNAVAILABLE'" in lim for lim in item["limitations"])
        )


if __name__ == "__main__":
    unittest.main()
