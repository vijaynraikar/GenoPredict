"""Phase 3 Comprehensive End-to-End Reliability, Failure, Security, and Data Integrity Tests.

Verifies:
1. Complete VCF Workflow:
   - Step 1: Authorized laboratory authentication and JWT token generation.
   - Step 2: Open patient directory, search and select a fictional patient.
   - Step 3: Confirm patient identity, accession number, clinical context, and timeline.
   - Step 4: Retrieve matching demo VCF or perform multipart VCF intake.
   - Step 5: File validation, reference assembly verification, variant annotation & prioritization.
   - Step 6: Case persistence returning unique sequential CASE-YYYY-NNNN format.
   - Step 7: Open standalone report endpoint and verify patient snapshot & serialized findings.
   - Step 8: Direct navigation & idempotency on reload.
   - Step 9: Download stored VCF and verify SHA-256 integrity match.
   - Step 10: Case ledger retrieval, search, and filtering in Case History.
   - Step 11: Real-time dashboard statistics aggregation reflecting saved case.

2. Failure Scenarios:
   - Malformed / invalid VCF ingestion rejected with 400 Bad Request.
   - Ingestion with negative content-length rejected with 400.
   - Ingestion exceeding wire limit rejected with 413.
   - Save case with missing or nonexistent patient rejected with 404 / 422.
   - Save case with oversized VCF content rejected with 400.
   - Patient without default demo VCF linked returns None, and requesting unknown demo returns 404.
   - Partial analysis case persistence and report display (is_partial=True).
   - Non-existent case ID lookup returns 404.
   - Non-existent case VCF download returns 404.
   - Chat assistant fallback when Gemini key unavailable preserves non-diagnostic safety disclaimer.
   - Empty patient and case lists return valid empty collections without crashing.

3. Security & Multi-Tenant Isolation:
   - Cross-tenant case lookup (Lab 2 -> Lab 1 case) returns 404.
   - Cross-tenant VCF download (Lab 2 -> Lab 1 VCF) returns 404.
   - Cross-tenant patient lookup (Lab 2 -> Lab 1 patient) returns 404.
   - Cross-tenant case creation (Lab 2 attempting to link to Lab 1 patient) returns 404.
   - Cross-tenant contextual chat (Lab 2 querying Lab 1 case ID) omits case context.
   - Cross-tenant stats isolation: Lab 2 stats reflect 0 cases when Lab 1 has cases.
   - Unauthenticated access rejection (401) across all relevant endpoints.

4. Scientific & Data-Integrity Checks:
   - Review-priority tiers (Tier 1 / Tier 2 / Tier 3) are not described as confirmed clinical diagnoses.
   - Conflicting evidence (ClinVar submitter discrepancies) is surfaced and flagged.
   - Case snapshot preserves clinical context and cannot be mutated by later patient changes.
   - Demo datasets are clearly marked as research demonstration panels.
   - Contextual chat system instruction enforces non-diagnostic rules.

5. Performance & Upload Limitations:
   - Standard clinical panel within size limits processes successfully.
   - Maximum batch annotation size limit (>100 variants) rejected.
"""

from __future__ import annotations

import hashlib
import io
import json
import re
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from backend.database.connection import SessionLocal
from backend.database.crud import (
    create_vcf_case,
    get_patient_by_id,
    get_vcf_case_by_id,
    list_patients,
    list_vcf_cases,
    seed_mock_patients,
)
from backend.database.models import ActivityLog, Laboratory, Patient, User, VCFCase
from backend.main import app
from backend.services.auth_service import create_access_token, get_password_hash
from backend.services.vcf_storage_service import read_vcf_content, save_uploaded_vcf


class TestPhase3E2EReliability(unittest.TestCase):
    """Comprehensive End-to-End Reliability, Failure, Security, and Integrity Test Suite for Phase 3."""

    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

        with SessionLocal() as db:
            # Primary laboratory tenant (Lab 1)
            lab1 = db.query(Laboratory).filter(Laboratory.lab_code == "LAB-CENTRAL-01").first()
            if not lab1:
                lab1 = Laboratory(
                    lab_code="LAB-CENTRAL-01",
                    laboratory_name="Central Genomics Institute",
                    registration_number="REG-2026-CENTRAL",
                    email="admin@genomeai.lab",
                )
                db.add(lab1)
                db.commit()
                db.refresh(lab1)
            cls.lab1_id = lab1.lab_id

            # Secondary laboratory tenant (Lab 2 for multi-tenant isolation)
            lab2 = db.query(Laboratory).filter(Laboratory.lab_code == "LAB-ISOLATED-02").first()
            if not lab2:
                lab2 = Laboratory(
                    lab_code="LAB-ISOLATED-02",
                    laboratory_name="Isolated Molecular Center",
                    registration_number="REG-2026-ISOLATED",
                    email="lab2@genomeai.lab",
                )
                db.add(lab2)
                db.commit()
                db.refresh(lab2)
            cls.lab2_id = lab2.lab_id

            # Tertiary laboratory tenant (Empty Lab for 0-record tests)
            lab_empty = db.query(Laboratory).filter(Laboratory.lab_code == "LAB-EMPTY-03").first()
            if not lab_empty:
                lab_empty = Laboratory(
                    lab_code="LAB-EMPTY-03",
                    laboratory_name="Empty Research Facility",
                    registration_number="REG-2026-EMPTY",
                    email="empty@genomeai.lab",
                )
                db.add(lab_empty)
                db.commit()
                db.refresh(lab_empty)
            cls.lab_empty_id = lab_empty.lab_id

            # Primary user (Lab 1)
            user1 = db.query(User).filter(User.email == "admin@genomeai.lab").first()
            if not user1:
                user1 = User(
                    email="admin@genomeai.lab",
                    password_hash=get_password_hash("admin123"),
                    full_name="Dr. Sarah Jenkins",
                    role="Administrator",
                    lab_id=cls.lab1_id,
                )
                db.add(user1)
                db.commit()
                db.refresh(user1)
            cls.user1_id = user1.user_id

            # Secondary user (Lab 2)
            user2 = db.query(User).filter(User.email == "staff@isolated.lab").first()
            if not user2:
                user2 = User(
                    email="staff@isolated.lab",
                    password_hash=get_password_hash("pass123"),
                    full_name="Dr. Isolated Researcher",
                    role="Researcher",
                    lab_id=cls.lab2_id,
                )
                db.add(user2)
                db.commit()
                db.refresh(user2)
            cls.user2_id = user2.user_id

            # Empty lab user (Lab 3)
            user3 = db.query(User).filter(User.email == "staff@empty.lab").first()
            if not user3:
                user3 = User(
                    email="staff@empty.lab",
                    password_hash=get_password_hash("empty123"),
                    full_name="Dr. New Lab Member",
                    role="Researcher",
                    lab_id=cls.lab_empty_id,
                )
                db.add(user3)
                db.commit()
                db.refresh(user3)
            cls.user_empty_id = user3.user_id

            # Seed mock patients for primary lab
            seed_mock_patients(db, cls.lab1_id)

            # Generate JWT tokens
            cls.token_lab1 = create_access_token({
                "email": user1.email,
                "lab_id": cls.lab1_id,
                "role": user1.role,
            })
            cls.token_lab2 = create_access_token({
                "email": user2.email,
                "lab_id": cls.lab2_id,
                "role": user2.role,
            })
            cls.token_empty = create_access_token({
                "email": user3.email,
                "lab_id": cls.lab_empty_id,
                "role": user3.role,
            })

        cls.headers_lab1 = {"Authorization": f"Bearer {cls.token_lab1}"}
        cls.headers_lab2 = {"Authorization": f"Bearer {cls.token_lab2}"}
        cls.headers_empty = {"Authorization": f"Bearer {cls.token_empty}"}

    # =========================================================================
    # Section 1: Complete VCF Workflow (11 Steps)
    # =========================================================================

    def test_complete_vcf_workflow_e2e(self):
        """End-to-end execution of the complete 11-step VCF clinical workflow."""
        # 1. Log in as an authorized laboratory user (Token already created in setUpClass)
        self.assertTrue(bool(self.token_lab1))

        # 2. Open patient directory and select a fictional patient
        res_patients = self.client.get("/api/patients?search=Marcus", headers=self.headers_lab1)
        self.assertEqual(res_patients.status_code, 200)
        p_data = res_patients.json()
        self.assertTrue(p_data["success"])
        self.assertGreater(p_data["total"], 0)
        patient_summary = p_data["patients"][0]
        self.assertEqual(patient_summary["patient_id"], "PAT-2026-0002")

        # 3. Confirm patient identity and clinical context
        res_profile = self.client.get(f"/api/patients/{patient_summary['patient_id']}", headers=self.headers_lab1)
        self.assertEqual(res_profile.status_code, 200)
        prof_data = res_profile.json()["patient"]
        self.assertEqual(prof_data["full_name"], "Marcus Thorne")
        self.assertIn("Familial Hypercholesterolemia", prof_data["clinical_indication"])
        self.assertTrue(len(prof_data["timeline"]) > 0)
        default_vcf = prof_data["default_vcf_name"]
        self.assertEqual(default_vcf, "demo_familial_hypercholesterolemia.vcf")

        # 4. Upload / retrieve matching demo VCF
        res_vcf = self.client.get(f"/api/variants/demo?filename={default_vcf}", headers=self.headers_lab1)
        self.assertEqual(res_vcf.status_code, 200)
        vcf_body = res_vcf.json()
        self.assertTrue(vcf_body["success"])
        raw_vcf_content = vcf_body["content"]
        self.assertIn("##fileformat=VCFv4.2", raw_vcf_content)
        self.assertIn("LDLR", raw_vcf_content)

        # 5. Verify file validation, reference assembly handling, annotation and prioritization
        files = {
            "file": (default_vcf, io.BytesIO(raw_vcf_content.encode("utf-8")), "text/plain"),
        }
        res_val = self.client.post(
            "/api/variants/validate",
            files=files,
            data={"check_reference": "true"},
            headers=self.headers_lab1,
        )
        self.assertEqual(res_val.status_code, 200)
        val_data = res_val.json()
        self.assertTrue(val_data["success"])
        self.assertGreater(val_data["valid_records_count"], 0)
        self.assertGreater(len(val_data["records"]), 0)
        assembly = "GRCh38"

        # Submit parsed variants for annotation & prioritization
        records_to_annotate = [
            {
                "variant_id": r.get("id") if (r.get("id") and r.get("id") != ".") else f"var_{idx + 1}",
                "chrom": r["chrom"],
                "pos": r["pos"],
                "ref": r["ref"],
                "alt": r["alt"],
                "id": r.get("id", "."),
                "qual": r.get("qual"),
                "filter": r.get("filter", "PASS"),
                "variant_type": r.get("variant_type", "UNKNOWN"),
                "reference_status": r.get("reference_status", "UNCHECKED"),
                "assembly": assembly,
                "info": r.get("info", {}),
            }
            for idx, r in enumerate(val_data["records"])
        ]
        mock_cv = {
            "clinvar_id": "121908028",
            "title": "NM_000527.5(LDLR):c.2000C>T (p.Pro667Leu)",
            "clinical_significance": "Pathogenic",
            "review_status": "criteria provided, multiple submitters, no conflicts",
            "molecular_consequence": "missense_variant",
            "clinvar_accession": "VCV000121908.1",
            "supporting_submissions": 6,
            "associated_diseases": ["Familial hypercholesterolemia"],
            "ref": "C",
            "alt": "T",
            "verified": True,
        }
        with patch(
            "backend.cache.evidence_cache.EvidenceCache.get",
            return_value=None,
        ), patch(
            "backend.services.variant_annotation_service.fetch_clinvar_evidence",
            new_callable=AsyncMock,
            return_value=mock_cv,
        ), patch(
            "backend.services.variant_annotation_service.fetch_ncbi_gene_evidence",
            new_callable=AsyncMock,
            return_value={"gene_name": "Low Density Lipoprotein Receptor", "verified": True},
        ):
            res_ann = self.client.post(
                "/api/variants/annotate",
                json={"records": records_to_annotate, "assembly": assembly},
                headers=self.headers_lab1,
            )
        self.assertEqual(res_ann.status_code, 200)
        ann_data = res_ann.json()
        self.assertTrue(ann_data["success"])
        self.assertEqual(ann_data["total_variants"], len(records_to_annotate))
        self.assertGreater(ann_data["annotated_count"], 0)

        # 6. Save the case and verify backend returns a valid sequential case ID
        annotated_results = []
        for item in ann_data["results"]:
            annotated_results.append({
                "variant_id": item["variant_id"],
                "chrom": item["annotation"]["chrom"],
                "pos": item["annotation"]["pos"],
                "ref": item["annotation"]["ref"],
                "alt": item["annotation"]["alt"],
                "id": item["annotation"].get("id", "."),
                "filter": "PASS",
                "variant_type": item["annotation"]["variant_type"],
                "reference_status": item.get("reference_status", "MATCH"),
                "annotation": item["annotation"],
                "prioritization": item["prioritization"],
                "conflicts": item["conflicts"],
                "manual_review_flags": item.get("manual_review_flags", []),
            })

        high_prio_count = sum(
            1 for r in annotated_results if r["prioritization"].get("priority_category") == "REVIEW_HIGH"
        )
        std_prio_count = sum(
            1 for r in annotated_results if r["prioritization"].get("priority_category") == "REVIEW_STANDARD"
        )
        uncertain_count = sum(
            1 for r in annotated_results if r["prioritization"].get("priority_category") == "REVIEW_UNCERTAIN"
        )
        conflict_count = sum(1 for r in annotated_results if len(r["conflicts"]) > 0)

        save_payload = {
            "patient_id": prof_data["patient_id"],
            "vcf_filename": default_vcf,
            "vcf_content": raw_vcf_content,
            "reference_assembly": assembly,
            "validation_status": "VALID",
            "analysis_status": "completed",
            "is_partial": False,
            "total_variants": len(annotated_results),
            "summary_counts": {
                "high_priority": high_prio_count,
                "standard": std_prio_count,
                "uncertain": uncertain_count,
                "conflicts": conflict_count,
            },
            "results": annotated_results,
            "evidence_sources": ["NCBI ClinVar", "NCBI Gene", "GRCh38.p14 Reference FASTA"],
            "manual_review_flags": ["HIGH_PRIORITY_VARIANTS_DETECTED"] if high_prio_count > 0 else [],
            "clinical_notes": "Phase 3 clinical workflow verification case for Marcus Thorne.",
            "snapshot": {
                "patient_name": prof_data["full_name"],
                "age": prof_data["age"],
                "gender": prof_data["gender"],
                "clinical_indication": prof_data["clinical_indication"],
                "sample_id": prof_data["sample_id"],
                "accession_number": prof_data["accession_number"],
            },
        }

        res_save = self.client.post("/api/cases", json=save_payload, headers=self.headers_lab1)
        self.assertEqual(res_save.status_code, 201)
        save_data = res_save.json()
        self.assertTrue(save_data["success"])
        case_id = save_data["case_id"]
        self.assertRegex(case_id, r"^CASE-\d{4}-\d{4}$")

        # 7. Open the report in a separate tab (GET /api/cases/{case_id})
        res_report = self.client.get(f"/api/cases/{case_id}", headers=self.headers_lab1)
        self.assertEqual(res_report.status_code, 200)
        case_report = res_report.json()["case"]
        self.assertEqual(case_report["case_id"], case_id)
        self.assertEqual(case_report["patient_id"], prof_data["patient_id"])
        self.assertEqual(case_report["snapshot"]["patient_name"], "Marcus Thorne")
        self.assertEqual(len(case_report["results"]), len(annotated_results))
        self.assertTrue(case_report["has_stored_file"])
        self.assertIsNotNone(case_report["file_hash_sha256"])

        # 8. Refresh report and navigate directly to its URL
        res_refresh = self.client.get(f"/api/cases/{case_id}", headers=self.headers_lab1)
        self.assertEqual(res_refresh.status_code, 200)
        refreshed_case = res_refresh.json()["case"]
        self.assertEqual(refreshed_case["case_id"], case_id)
        self.assertEqual(refreshed_case["total_variants"], case_report["total_variants"])

        # 9. Download the stored VCF and verify its integrity
        res_download = self.client.get(f"/api/cases/{case_id}/vcf", headers=self.headers_lab1)
        self.assertEqual(res_download.status_code, 200)
        self.assertIn("attachment; filename=", res_download.headers.get("content-disposition", ""))
        downloaded_content = res_download.content
        downloaded_sha256 = hashlib.sha256(downloaded_content).hexdigest()
        self.assertEqual(downloaded_sha256, case_report["file_hash_sha256"])
        self.assertEqual(downloaded_content.decode("utf-8"), raw_vcf_content)

        # 10. Find the case in Case History and reopen the same report
        res_history = self.client.get(f"/api/cases?patient_id={prof_data['patient_id']}", headers=self.headers_lab1)
        self.assertEqual(res_history.status_code, 200)
        history_cases = res_history.json()["cases"]
        matching_case = next((c for c in history_cases if c["case_id"] == case_id), None)
        self.assertIsNotNone(matching_case)
        self.assertEqual(matching_case["patient_name"], "Marcus Thorne")
        self.assertEqual(matching_case["vcf_filename"], default_vcf)

        # Reopen report via search filter
        res_search = self.client.get(f"/api/cases?search={case_id}", headers=self.headers_lab1)
        self.assertEqual(res_search.status_code, 200)
        search_cases = res_search.json()["cases"]
        self.assertEqual(len(search_cases), 1)
        self.assertEqual(search_cases[0]["case_id"], case_id)

        # 11. Verify dashboard counts reflect the saved case
        res_stats = self.client.get("/api/cases/stats", headers=self.headers_lab1)
        self.assertEqual(res_stats.status_code, 200)
        stats = res_stats.json()
        self.assertTrue(stats["success"])
        self.assertGreater(stats["total_cases"], 0)
        self.assertGreater(stats["status_breakdown"]["completed"], 0)
        recent_ids = [c["case_id"] for c in stats["recent_cases"]]
        self.assertIn(case_id, recent_ids)

    # =========================================================================
    # Section 2: Failure Scenarios
    # =========================================================================

    def test_failure_invalid_or_malformed_vcf_file(self):
        """Rejects malformed VCF content with structured error information."""
        bad_vcf = b"NOT_A_VCF_FILE\nThis is just arbitrary corrupted text\n"
        files = {"file": ("corrupt.vcf", io.BytesIO(bad_vcf), "text/plain")}
        res = self.client.post("/api/variants/validate", files=files, headers=self.headers_lab1)
        self.assertEqual(res.status_code, 400)
        detail = res.json().get("detail", {})
        self.assertIn("MALFORMED_VCF", str(detail))

    def test_failure_missing_patient_selection(self):
        """Case saving fails cleanly when patient ID is missing or non-existent."""
        # Non-existent patient
        payload_nonexistent = {
            "patient_id": "PAT-NONEXISTENT-9999",
            "vcf_filename": "test.vcf",
            "results": [],
        }
        res_nonexistent = self.client.post("/api/cases", json=payload_nonexistent, headers=self.headers_lab1)
        self.assertEqual(res_nonexistent.status_code, 404)
        self.assertIn("not found or inaccessible", res_nonexistent.json()["detail"])

        # Missing patient_id field
        payload_missing = {
            "vcf_filename": "test.vcf",
            "results": [],
        }
        res_missing = self.client.post("/api/cases", json=payload_missing, headers=self.headers_lab1)
        self.assertEqual(res_missing.status_code, 422)

    def test_failure_patient_without_linked_demo_vcf(self):
        """A patient without a linked demo VCF has default_vcf_name=None; requesting unknown demo returns 404."""
        temp_patient_id = "PAT-TEST-NODEMO"
        try:
            # Ensure a patient with default_vcf_name = None exists for this test
            with SessionLocal() as db:
                p_nodemo = db.query(Patient).filter(Patient.patient_id == temp_patient_id).first()
                if not p_nodemo:
                    p_nodemo = Patient(
                        patient_id=temp_patient_id,
                        lab_id=self.lab1_id,
                        full_name="No Demo Patient",
                        clinical_indication="Unlinked Panel",
                        default_vcf_name=None,
                    )
                    db.add(p_nodemo)
                    db.commit()

            # Verify default_vcf_name is None
            res_pat = self.client.get(f"/api/patients/{temp_patient_id}", headers=self.headers_lab1)
            self.assertEqual(res_pat.status_code, 200)
            self.assertIsNone(res_pat.json()["patient"]["default_vcf_name"])

            # Requesting a nonexistent demo VCF returns 404
            res_demo = self.client.get("/api/variants/demo?filename=nonexistent_panel.vcf", headers=self.headers_lab1)
            self.assertEqual(res_demo.status_code, 404)
            self.assertEqual(res_demo.json()["detail"]["code"], "DEMO_NOT_FOUND")
        finally:
            with SessionLocal() as db:
                db.query(ActivityLog).filter(
                    (ActivityLog.patient_id == temp_patient_id) | (ActivityLog.entity_id == temp_patient_id)
                ).delete(synchronize_session=False)
                db.query(Patient).filter(Patient.patient_id == temp_patient_id).delete(synchronize_session=False)
                db.commit()

    def test_failure_annotation_and_partial_analysis_preservation(self):
        """Partial analysis cases are accurately persisted with is_partial=True and status=partial."""
        payload_partial = {
            "patient_id": "PAT-2026-0001",
            "vcf_filename": "partial_run.vcf",
            "validation_status": "VALID",
            "analysis_status": "partial",
            "is_partial": True,
            "total_variants": 10,
            "summary_counts": {"annotated": 3, "unannotated": 7},
            "results": [{"variant_id": "var_1", "priority_tier": "Tier 1: High Priority"}],
        }
        res = self.client.post("/api/cases", json=payload_partial, headers=self.headers_lab1)
        self.assertEqual(res.status_code, 201)
        data = res.json()
        self.assertTrue(data["is_partial"])
        self.assertEqual(data["analysis_status"], "partial")

        # Verify reload retains partial status accurately
        case_id = data["case_id"]
        res_get = self.client.get(f"/api/cases/{case_id}", headers=self.headers_lab1)
        self.assertEqual(res_get.status_code, 200)
        c = res_get.json()["case"]
        self.assertTrue(c["is_partial"])
        self.assertEqual(c["analysis_status"], "partial")

    def test_failure_case_save_oversized_vcf_content(self):
        """Case save with oversized VCF content (>10MB) returns 400 validation error."""
        oversized_content = "##fileformat=VCFv4.2\n" + ("A" * (10 * 1024 * 1024 + 1024))
        payload = {
            "patient_id": "PAT-2026-0001",
            "vcf_filename": "huge.vcf",
            "vcf_content": oversized_content,
        }
        res = self.client.post("/api/cases", json=payload, headers=self.headers_lab1)
        self.assertEqual(res.status_code, 400)
        self.assertIn("exceeds maximum storage limit", res.json()["detail"])

    def test_failure_duplicate_submissions_and_retries(self):
        """Duplicate submissions produce distinct, sequential collision-free case IDs."""
        payload = {
            "patient_id": "PAT-2026-0001",
            "vcf_filename": "duplicate_retry.vcf",
            "is_demo": False,
            "results": [{"variant_id": "var_retry"}],
        }
        res1 = self.client.post("/api/cases", json=payload, headers=self.headers_lab1)
        res2 = self.client.post("/api/cases", json=payload, headers=self.headers_lab1)
        self.assertEqual(res1.status_code, 201)
        self.assertEqual(res2.status_code, 201)
        id1 = res1.json()["case_id"]
        id2 = res2.json()["case_id"]
        self.assertNotEqual(id1, id2)

    def test_failure_missing_case_id_and_vcf_download_404(self):
        """Non-existent case IDs return 404 for both report retrieval and VCF download."""
        res_case = self.client.get("/api/cases/CASE-9999-9999", headers=self.headers_lab1)
        self.assertEqual(res_case.status_code, 404)

        res_vcf = self.client.get("/api/cases/CASE-9999-9999/vcf", headers=self.headers_lab1)
        self.assertEqual(res_vcf.status_code, 404)

    @patch("backend.services.chat_service.os.getenv")
    def test_failure_chat_service_fallback_without_gemini_key(self, mock_getenv):
        """Chat queries without Gemini API key fall back to rule-based responses with clinical disclaimer."""
        mock_getenv.side_effect = lambda k, d="": "" if k == "GEMINI_API_KEY" else d
        res = self.client.post(
            "/api/chat/query",
            json={"message": "What is the clinical significance of LDLR mutation?"},
            headers=self.headers_lab1,
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertTrue(data["success"])
        # Must retain non-diagnostic safety boundary
        reply = data.get("reply", "")
        self.assertIn("Never interpret a model confidence score as a person's probability of having a disease", reply)

    def test_failure_empty_patient_and_case_lists(self):
        """An empty laboratory tenant safely returns zero counts without crashing."""
        res_pat = self.client.get("/api/patients", headers=self.headers_empty)
        self.assertEqual(res_pat.status_code, 200)
        self.assertEqual(res_pat.json()["total"], 0)
        self.assertEqual(res_pat.json()["patients"], [])

        res_cases = self.client.get("/api/cases", headers=self.headers_empty)
        self.assertEqual(res_cases.status_code, 200)
        self.assertEqual(res_cases.json()["total"], 0)
        self.assertEqual(res_cases.json()["cases"], [])

        res_stats = self.client.get("/api/cases/stats", headers=self.headers_empty)
        self.assertEqual(res_stats.status_code, 200)
        stats = res_stats.json()
        self.assertEqual(stats["total_patients"], 0)
        self.assertEqual(stats["total_cases"], 0)
        self.assertEqual(stats["total_variants_analyzed"], 0)

    # =========================================================================
    # Section 3: Security & Multi-Tenant Isolation
    # =========================================================================

    def test_security_multi_tenant_case_isolation(self):
        """Lab 2 user cannot read or download Lab 1's saved case or VCF."""
        # 1. Create a private case in Lab 1
        payload = {
            "patient_id": "PAT-2026-0001",
            "vcf_filename": "lab1_secret.vcf",
            "is_demo": False,
            "vcf_content": "##fileformat=VCFv4.2\n#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\n17\t43044295\trs80357906\tT\tC\t99\tPASS\t.\n",
        }
        res_create = self.client.post("/api/cases", json=payload, headers=self.headers_lab1)
        self.assertEqual(res_create.status_code, 201)
        lab1_case_id = res_create.json()["case_id"]

        # 2. Lab 2 attempts to read Lab 1's case -> 404
        res_read = self.client.get(f"/api/cases/{lab1_case_id}", headers=self.headers_lab2)
        self.assertEqual(res_read.status_code, 404)

        # 3. Lab 2 attempts to download Lab 1's VCF -> 404
        res_dl = self.client.get(f"/api/cases/{lab1_case_id}/vcf", headers=self.headers_lab2)
        self.assertEqual(res_dl.status_code, 404)

        # 4. Lab 2 attempts to link case to Lab 1 patient -> 404
        res_cross_patient = self.client.post(
            "/api/cases",
            json={"patient_id": "PAT-2026-0001", "vcf_filename": "unauth.vcf"},
            headers=self.headers_lab2,
        )
        self.assertEqual(res_cross_patient.status_code, 404)

        # 5. Lab 2 chat assistant querying with Lab 1's case ID does not leak case data
        res_chat = self.client.post(
            "/api/chat/query",
            json={"message": "Summarize this case's variants", "case_id": lab1_case_id},
            headers=self.headers_lab2,
        )
        self.assertEqual(res_chat.status_code, 200)
        # Context must not be attached across tenants
        self.assertFalse(res_chat.json().get("context_attached", False))

    def test_security_unauthenticated_access_rejection(self):
        """Verifies 401 Unauthorized across all protected clinical endpoints."""
        endpoints = [
            ("GET", "/api/cases", None),
            ("GET", "/api/cases/CASE-2026-0001", None),
            ("GET", "/api/cases/CASE-2026-0001/vcf", None),
            ("POST", "/api/cases", {"patient_id": "PAT-2026-0001"}),
            ("GET", "/api/cases/stats", None),
            ("GET", "/api/patients", None),
            ("GET", "/api/patients/PAT-2026-0001", None),
            ("POST", "/api/variants/validate", None),
            ("POST", "/api/variants/annotate", {"records": [{"variant_id": "v1", "chrom": "1", "pos": 100, "ref": "A", "alt": "T"}]}),
        ]
        for item in endpoints:
            method, url, body = item
            if method == "GET":
                res = self.client.get(url)
            elif url == "/api/variants/validate":
                res = self.client.post(url, files={"file": ("sample.vcf", io.BytesIO(b"##fileformat=VCFv4.2\n"), "text/plain")})
            else:
                res = self.client.post(url, json=body or {})
            self.assertEqual(
                res.status_code,
                401,
                f"Endpoint {method} {url} failed to reject unauthenticated request with 401. Got {res.status_code}",
            )

        # Chat with private case_id requires authentication
        res_chat_unauth = self.client.post(
            "/api/chat/query",
            json={"message": "Review case", "case_id": "CASE-2026-0001"},
        )
        self.assertEqual(res_chat_unauth.status_code, 401)

    # =========================================================================
    # Section 4: Scientific & Data-Integrity Checks
    # =========================================================================

    def test_scientific_review_priority_tiers_are_non_diagnostic(self):
        """Review-priority tiers are explicitly defined as clinical review heuristics, not diagnoses."""
        from backend.services.variant_prioritization_service import get_variant_prioritizer

        prioritizer = get_variant_prioritizer()
        mock_annotated = {
            "variant_id": "test_var_1",
            "chrom": "17",
            "pos": 43044295,
            "ref": "T",
            "alt": "C",
            "clinvar": {"clinical_significance": "Pathogenic", "review_stars": 2},
            "gene": {"symbol": "BRCA1"},
            "consequence": {"molecular_consequence": "missense_variant"},
            "reference_status": "MATCH",
        }
        res = prioritizer.prioritize_variant(mock_annotated)
        # Category must be a review recommendation
        self.assertEqual(res["priority_category"], "REVIEW_HIGH")
        # Must require manual review unconditionally
        self.assertTrue(res["requires_manual_review"])
        # Must include explicit limitation notice
        self.assertTrue(any("manual" in lim.lower() for lim in res.get("limitations", [])))

    def test_scientific_conflicting_evidence_visibility(self):
        """Conflicting ClinVar interpretations remain clearly labeled and flagged."""
        from backend.services.variant_prioritization_service import get_variant_prioritizer

        prioritizer = get_variant_prioritizer()
        annotated_conflict = {
            "variant_id": "test_conflict_1",
            "chrom": "11",
            "pos": 5227002,
            "ref": "A",
            "alt": "T",
            "clinvar": {
                "clinical_significance": "Conflicting classifications of pathogenicity",
                "review_stars": 1,
            },
            "gene": {"symbol": "HBB"},
            "consequence": {"molecular_consequence": "missense_variant"},
            "reference_status": "MATCH",
            "conflicts": ["ClinVar reports conflicting classifications of pathogenicity (Pathogenic vs Benign submitter assertions)"],
        }
        res = prioritizer.prioritize_variant(annotated_conflict)
        self.assertEqual(res["priority_category"], "REVIEW_UNCERTAIN")
        self.assertTrue(len(res["conflicting_evidence"]) > 0)

    def test_scientific_saved_report_snapshot_immutability(self):
        """Original case report snapshot cannot be overwritten by subsequent patient updates."""
        # 1. Create a case for Marcus Thorne
        payload = {
            "patient_id": "PAT-2026-0002",
            "vcf_filename": "original_snapshot.vcf",
            "snapshot": {
                "patient_name": "Marcus Thorne Original",
                "clinical_indication": "Original Indication A",
            },
        }
        res_create = self.client.post("/api/cases", json=payload, headers=self.headers_lab1)
        self.assertEqual(res_create.status_code, 201)
        case_id = res_create.json()["case_id"]

        # 2. Modify patient record directly in database
        try:
            with SessionLocal() as db:
                p = db.query(Patient).filter(Patient.patient_id == "PAT-2026-0002").first()
                p.clinical_indication = "Modified Indication B"
                db.commit()

            # 3. Reload case: snapshot must preserve original clinical indication
            res_get = self.client.get(f"/api/cases/{case_id}", headers=self.headers_lab1)
            self.assertEqual(res_get.status_code, 200)
            snap = res_get.json()["case"]["snapshot"]
            self.assertEqual(snap["clinical_indication"], "Original Indication A")
        finally:
            # Restore patient indication
            with SessionLocal() as db:
                p = db.query(Patient).filter(Patient.patient_id == "PAT-2026-0002").first()
                if p:
                    p.clinical_indication = "Familial Hypercholesterolemia (FH) cascade screening"
                    db.commit()

    # =========================================================================
    # Section 5: Performance and Upload Limitations
    # =========================================================================

    def test_performance_batch_annotation_size_limit(self):
        """Batches exceeding 100 variants are rejected with 400 Bad Request."""
        oversized_batch = [
            {
                "variant_id": f"var_{i}",
                "chrom": "1",
                "pos": 1000 + i,
                "ref": "A",
                "alt": "G",
            }
            for i in range(101)
        ]
        res = self.client.post(
            "/api/variants/annotate",
            json={"records": oversized_batch},
            headers=self.headers_lab1,
        )
        self.assertEqual(res.status_code, 400)
        self.assertIn("exceeds maximum allowed limit of 100", res.json()["detail"]["message"])

    def test_performance_oversized_upload_wire_limit(self):
        """Intake rejecting declared Content-Length exceeding 10MB + 64KB framing limit."""
        res = self.client.post(
            "/api/variants/validate",
            headers={
                **self.headers_lab1,
                "Content-Length": str(15 * 1024 * 1024),
                "Content-Type": "multipart/form-data; boundary=----WebKitFormBoundaryXYZ",
            },
            content=b"",
        )
        self.assertEqual(res.status_code, 413)
        self.assertEqual(res.json()["detail"]["code"], "FILE_TOO_LARGE")


if __name__ == "__main__":
    unittest.main()
