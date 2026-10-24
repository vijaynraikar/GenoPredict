"""Regression and Data Integrity Tests for GenomeAI Case Reports.

Validates:
1. Patient identity, date of birth, and biological sex are internally consistent
   with the authoritative patient record (Eleanor Vance, 42y Female, DOB 1984-06-15).
2. Test indication and clinical summary cannot be silently taken from different cases.
3. Contradictory or missing metadata (e.g. neuromuscular variant in HBOC panel, missing coordinates)
   triggers review_required=True and discrepancy_flags rather than silently fabricating values.
4. CNN results are linked to the active case and report exact failure reasons (MISSING_COORDINATES)
   without fabricating divergence scores or reference motifs.
5. Case switching and contextual chat do not leak unrelated patient data (e.g., Aarav Sharma / DMD
   into Eleanor Vance / HBOC).
"""

from __future__ import annotations

import unittest
from fastapi.testclient import TestClient

from backend.database.connection import SessionLocal
from backend.database.models import Laboratory, Patient, User, VCFCase
from backend.database.crud import seed_mock_patients, create_vcf_case
from backend.main import app
from backend.services.auth_service import create_access_token, get_password_hash


class TestReportDataIntegrity(unittest.TestCase):
    """Integrity and regression tests for clinical reports and case data flow."""

    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

        with SessionLocal() as db:
            lab = db.query(Laboratory).filter(Laboratory.lab_code == "LAB-CENTRAL-01").first()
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
            cls.lab_id = lab.lab_id

            user = db.query(User).filter(User.email == "admin@genomeai.lab").first()
            if not user:
                user = User(
                    email="admin@genomeai.lab",
                    password_hash=get_password_hash("admin123"),
                    full_name="Dr. Sarah Jenkins",
                    role="Administrator",
                    lab_id=cls.lab_id,
                )
                db.add(user)
                db.commit()
                db.refresh(user)
            cls.user_id = user.user_id

            seed_mock_patients(db, cls.lab_id)

            cls.token = create_access_token({
                "email": user.email,
                "lab_id": cls.lab_id,
                "role": user.role,
            })

        cls.headers = {"Authorization": f"Bearer {cls.token}"}

    def test_case_2026_0162_authoritative_patient_identity(self):
        """Verify that CASE-2026-0162 returns Eleanor Vance's authoritative patient metadata."""
        resp = self.client.get("/api/cases/CASE-2026-0162", headers=self.headers)
        self.assertEqual(resp.status_code, 200, f"Failed to retrieve CASE-2026-0162: {resp.text}")
        payload = resp.json()
        self.assertTrue(payload.get("success"), "API response must have success=True")
        case_data = payload.get("case", {})

        # Case-level metadata
        self.assertEqual(case_data.get("case_id"), "CASE-2026-0162")
        self.assertEqual(case_data.get("patient_id"), "PAT-2026-0001")
        self.assertEqual(case_data.get("clinical_indication"), "Hereditary Breast and Ovarian Cancer (HBOC) panel evaluation")

        # Patient authoritative demographic record
        patient = case_data.get("patient")
        self.assertIsNotNone(patient, "Patient object must be linked to case")
        self.assertEqual(patient.get("full_name"), "Eleanor Vance")
        self.assertEqual(patient.get("dob"), "1984-06-15")
        self.assertEqual(patient.get("age"), 42)
        self.assertEqual(patient.get("gender"), "Female")
        self.assertEqual(patient.get("clinical_indication"), "Hereditary Breast and Ovarian Cancer (HBOC) panel evaluation")

        # Verify parsed clinical details
        symptoms_str = str(patient.get("symptoms", "")).lower()
        self.assertIn("breast", symptoms_str)
        self.assertIn("mass", symptoms_str)
        self.assertIn("ovarian", str(patient.get("family_history", "")).lower())

        # CRITICAL: Verify that the 12-year-old male Aarav Sharma is NOT in this case's patient data
        self.assertNotEqual(patient.get("full_name"), "Aarav Sharma")
        self.assertNotEqual(patient.get("gender"), "Male")
        self.assertNotEqual(patient.get("age"), 12)

    def test_case_2026_0162_discrepancy_detection_triggers_review_state(self):
        """Verify that backend flags the contradiction between HBOC indication and DMD variant."""
        resp = self.client.get("/api/cases/CASE-2026-0162", headers=self.headers)
        self.assertEqual(resp.status_code, 200)
        case_data = resp.json().get("case", {})

        # The case has an HBOC indication, but results_json contains a DMD variant without coordinates
        self.assertTrue(
            case_data.get("review_required"),
            "review_required must be True when case data contains clinical/coordinate discrepancies"
        )
        flags = case_data.get("discrepancy_flags", [])
        self.assertIsInstance(flags, list)
        self.assertGreater(len(flags), 0, "discrepancy_flags must list identified contradictions")

        flags_text = " ".join(flags)
        # Should flag the indication mismatch and/or missing coordinates
        self.assertTrue(
            "indication" in flags_text.lower() or "dmd" in flags_text.lower() or "coordinates" in flags_text.lower(),
            f"Expected discrepancy explanation in flags: {flags}"
        )

    def test_case_2026_0162_cnn_eligibility_and_non_fabrication(self):
        """Verify that variants without coordinates report MISSING_COORDINATES with no fake scores."""
        resp = self.client.get("/api/cases/CASE-2026-0162", headers=self.headers)
        self.assertEqual(resp.status_code, 200)
        case_data = resp.json().get("case", {})

        variants = case_data.get("results") or case_data.get("relational_variants") or []
        self.assertGreater(len(variants), 0, "Case must have variants")

        dmd_var = next((v for v in variants if v.get("gene") == "DMD"), None)
        self.assertIsNotNone(dmd_var, "Expected DMD variant in stored case record")

        cnn = dmd_var.get("cnn_prediction") or dmd_var.get("cnn_analysis") or {}
        self.assertFalse(cnn.get("is_eligible"), "Variant lacking GRCh38 coordinates must not be eligible")
        self.assertEqual(cnn.get("status"), "MISSING_COORDINATES")
        self.assertIn("coordinates", cnn.get("reason", "").lower())

        # Assert no fabricated values
        self.assertIsNone(cnn.get("divergence_score"), "Divergence score must be None for ineligible variant")
        self.assertIsNone(cnn.get("motif_reference"), "Motif must be None for ineligible variant")
        self.assertIsNone(cnn.get("motif_alternate"), "Motif must be None for ineligible variant")

    def test_cross_case_isolation_no_data_leakage(self):
        """Verify that fetching different cases does not leak patient or indication data."""
        # 1. Fetch CASE-2026-0162 (Eleanor Vance)
        resp1 = self.client.get("/api/cases/CASE-2026-0162", headers=self.headers)
        self.assertEqual(resp1.status_code, 200)
        c1 = resp1.json().get("case", {})
        self.assertEqual(c1.get("patient", {}).get("full_name"), "Eleanor Vance")

        # 2. Check a different patient (PAT-2026-0003 - Claire Beauchamp)
        resp_pat = self.client.get("/api/patients/PAT-2026-0003", headers=self.headers)
        self.assertEqual(resp_pat.status_code, 200)
        p3 = resp_pat.json().get("patient", {})
        self.assertEqual(p3.get("full_name"), "Claire Beauchamp")
        self.assertNotEqual(p3.get("full_name"), "Eleanor Vance")

        # 3. Ensure Eleanor Vance's patient record was not contaminated by Claire Beauchamp
        resp_ev = self.client.get("/api/patients/PAT-2026-0001", headers=self.headers)
        self.assertEqual(resp_ev.status_code, 200)
        p1 = resp_ev.json().get("patient", {})
        self.assertEqual(p1.get("full_name"), "Eleanor Vance")
        self.assertEqual(p1.get("age"), 42)
        self.assertEqual(p1.get("gender"), "Female")
        self.assertNotEqual(p1.get("dob"), p3.get("dob"))
        self.assertNotEqual(p1.get("patient_id"), p3.get("patient_id"))

    def test_chat_assistant_respects_hboc_case_context(self):
        """Verify chat assistant recognizes the case's HBOC indication and provides clinical guidance."""
        payload = {
            "message": "What additional tests are recommended for this patient?",
            "case_id": "CASE-2026-0162",
        }
        resp = self.client.post("/api/chat/query", json=payload, headers=self.headers)
        self.assertEqual(resp.status_code, 200)
        reply = resp.json().get("reply", "")

        # Must recognize the HBOC indication or cancer context
        self.assertTrue(
            "hboc" in reply.lower() or "breast" in reply.lower() or "ovarian" in reply.lower() or "cancer" in reply.lower(),
            f"Expected HBOC or cancer indication recognition, got: {reply}"
        )
        # Must recommend formal clinical review (validation, counseling, or multidisciplinary review)
        self.assertTrue(
            "validation" in reply.lower() or "counseling" in reply.lower() or "sanger" in reply.lower() or "review" in reply.lower(),
            f"Expected clinical review recommendation, got: {reply}"
        )


if __name__ == "__main__":
    unittest.main()
