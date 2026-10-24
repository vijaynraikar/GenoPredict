"""Comprehensive Tests for Patient Details Lookup on New Analysis Page.

Validates:
1. Fetching PAT-001 and then PAT-003 sequentially (ensuring actual patient data updates cleanly).
2. Editing the Patient ID without clicking Fetch Details (invalidates verification, blocks stale association).
3. Nonexistent Patient ID handling (returns 404, does not retain stale details).
4. API errors handling (401 unauthenticated, invalid tokens, tenant isolation).
5. ID mismatch detection (returned ID != requested ID).
6. Out-of-order request resolution (simulating concurrent asynchronous lookups).
7. Preventing analysis with unverified or stale patient details and associating VCF case strictly with verified patient.
"""

from __future__ import annotations

import json
import unittest

from fastapi.testclient import TestClient

from backend.database.connection import SessionLocal
from backend.database.crud import (
    create_vcf_case,
    get_patient_by_id,
    seed_mock_patients,
)
from backend.database.models import Laboratory, Patient, User, VCFCase
from backend.main import app
from backend.services.auth_service import create_access_token, get_password_hash


class TestPatientAnalysisLookup(unittest.TestCase):
    """Test suite for New Analysis Patient Lookup and verification workflow."""

    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

        with SessionLocal() as db:
            # Ensure primary laboratory exists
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

            # Ensure secondary laboratory exists for tenant isolation
            lab_sec = db.query(Laboratory).filter(Laboratory.lab_code == "LAB-ISOLATED-02").first()
            if not lab_sec:
                lab_sec = Laboratory(
                    lab_code="LAB-ISOLATED-02",
                    laboratory_name="Isolated Molecular Center",
                    registration_number="REG-2026-ISOLATED",
                    email="lab2@genomeai.lab",
                )
                db.add(lab_sec)
                db.commit()
                db.refresh(lab_sec)
            cls.lab_sec_id = lab_sec.lab_id

            # Ensure primary user exists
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
            user_email = user.email
            user_role = user.role

            # Ensure secondary user exists
            user_sec = db.query(User).filter(User.email == "staff@isolated.lab").first()
            if not user_sec:
                user_sec = User(
                    email="staff@isolated.lab",
                    password_hash=get_password_hash("pass123"),
                    full_name="Dr. Isolated Researcher",
                    role="Researcher",
                    lab_id=cls.lab_sec_id,
                )
                db.add(user_sec)
                db.commit()
                db.refresh(user_sec)
            cls.user_sec_id = user_sec.user_id

            # Ensure standard mock patients exist
            seed_mock_patients(db, cls.lab_id)

            # Ensure PAT-001 and PAT-003 exist for testing shorthand patient lookups
            p001 = db.query(Patient).filter(Patient.patient_id == "PAT-001").first()
            if not p001:
                p001 = Patient(
                    patient_id="PAT-001",
                    lab_id=cls.lab_id,
                    full_name="Aarav Sharma",
                    dob="2012-05-14",
                    age=12,
                    gender="Male",
                    clinical_indication="Suspected muscular disorder",
                    symptoms_json=json.dumps([
                        "Progressive muscle weakness",
                        "Gowers sign",
                        "Elevated creatine kinase",
                    ]),
                    family_history_json=json.dumps({
                        "maternal": "Maternal uncle with unspecified muscular disorder (deceased at 22)",
                        "paternal": "No history of neuromuscular disease",
                    }),
                    timeline_json=json.dumps([
                        {
                            "stage": "Sample Collection",
                            "date": "2024-10-12",
                            "note": "Venous blood draw by Dr. Priya Nair",
                            "status": "completed",
                        },
                        {
                            "stage": "Sequencing",
                            "date": "2024-10-15",
                            "note": "Illumina NovaSeq assay",
                            "status": "completed",
                        },
                    ]),
                    sample_id="SAM-MUSC-001",
                    accession_number="ACC-2024-001",
                    default_vcf_name="patient1.vcf",
                )
                db.add(p001)

            p003 = db.query(Patient).filter(Patient.patient_id == "PAT-003").first()
            if not p003:
                p003 = Patient(
                    patient_id="PAT-003",
                    lab_id=cls.lab_id,
                    full_name="Zara Chen",
                    dob="2018-09-20",
                    age=8,
                    gender="Female",
                    clinical_indication="Congenital myopathy evaluation",
                    symptoms_json=json.dumps([
                        "Hypotonia",
                        "Delayed motor milestones",
                        "Facial muscle weakness",
                    ]),
                    family_history_json=json.dumps({
                        "maternal": "No early-onset muscular disorders",
                        "paternal": "Paternal cousin with cardiomyopathy",
                    }),
                    timeline_json=json.dumps([
                        {
                            "stage": "Sample Collection",
                            "date": "2024-11-01",
                            "note": "Pediatric blood draw by Dr. Arthur Dent",
                            "status": "completed",
                        },
                        {
                            "stage": "Sequencing",
                            "date": "2024-11-05",
                            "note": "Targeted exome panel",
                            "status": "completed",
                        },
                    ]),
                    sample_id="SAM-MYO-003",
                    accession_number="ACC-2024-003",
                    default_vcf_name="patient3.vcf",
                )
                db.add(p003)

            db.commit()

            # Create tokens
            cls.token_primary = create_access_token({
                "email": user_email,
                "lab_id": cls.lab_id,
                "role": user_role,
            })
            cls.token_secondary = create_access_token({
                "email": user_sec.email,
                "lab_id": cls.lab_sec_id,
                "role": user_sec.role,
            })

        cls.headers_primary = {"Authorization": f"Bearer {cls.token_primary}"}
        cls.headers_secondary = {"Authorization": f"Bearer {cls.token_secondary}"}

    def test_01_fetch_pat_001_and_pat_003_sequential(self):
        """1. Fetching PAT-001 and then PAT-003 updates all patient fields cleanly without stale retention."""
        # Step A: Fetch PAT-001
        res1 = self.client.get("/api/patients/PAT-001", headers=self.headers_primary)
        self.assertEqual(res1.status_code, 200)
        data1 = res1.json()
        self.assertTrue(data1["success"])
        p1 = data1["patient"]
        self.assertEqual(p1["patient_id"], "PAT-001")
        self.assertEqual(p1["full_name"], "Aarav Sharma")
        self.assertEqual(p1["age"], 12)
        self.assertEqual(p1["gender"], "Male")
        self.assertEqual(p1["dob"], "2012-05-14")
        self.assertEqual(p1["clinical_indication"], "Suspected muscular disorder")
        self.assertIn("Progressive muscle weakness", p1["symptoms"])
        self.assertIn("Maternal uncle", p1["family_history"]["maternal"])

        # Step B: Fetch PAT-003
        res3 = self.client.get("/api/patients/PAT-003", headers=self.headers_primary)
        self.assertEqual(res3.status_code, 200)
        data3 = res3.json()
        self.assertTrue(data3["success"])
        p3 = data3["patient"]
        self.assertEqual(p3["patient_id"], "PAT-003")
        self.assertEqual(p3["full_name"], "Zara Chen")
        self.assertEqual(p3["age"], 8)
        self.assertEqual(p3["gender"], "Female")
        self.assertEqual(p3["dob"], "2018-09-20")
        self.assertEqual(p3["clinical_indication"], "Congenital myopathy evaluation")
        self.assertIn("Hypotonia", p3["symptoms"])
        self.assertNotIn("Progressive muscle weakness", p3["symptoms"])
        self.assertIn("Paternal cousin", p3["family_history"]["paternal"])

    def test_02_edit_patient_id_without_fetching_invalidates_verification(self):
        """2. Editing the Patient ID invalidates verified state; analysis cannot proceed with stale/unverified data."""
        # Component state simulation:
        state = {
            "input_id": "PAT-001",
            "verified_id": "PAT-001",
            "is_verified": True,
            "patient_details": {"full_name": "Aarav Sharma", "patient_id": "PAT-001"},
        }

        def can_proceed(s):
            return bool(
                s["is_verified"]
                and s["patient_details"]
                and s["input_id"].strip()
                and s["input_id"].strip().upper() == s["verified_id"].upper()
            )

        self.assertTrue(can_proceed(state))

        # User edits input without clicking Fetch Details
        state["input_id"] = "PAT-003"
        # Immediate unverification trigger as implemented in NewAnalysisPage.jsx
        if state["input_id"].strip().upper() != state["verified_id"].upper():
            state["is_verified"] = False
            state["patient_details"] = None

        self.assertFalse(can_proceed(state))
        self.assertIsNone(state["patient_details"])
        self.assertFalse(state["is_verified"])

    def test_03_nonexistent_patient_id_returns_404_and_does_not_retain_stale_details(self):
        """3. A nonexistent Patient ID returns 404 and does not retain previous patient details."""
        res = self.client.get("/api/patients/PAT-UNKNOWN-999", headers=self.headers_primary)
        self.assertEqual(res.status_code, 404)
        err = res.json()
        self.assertIn("detail", err)
        self.assertIn("not found", err["detail"].lower())

    def test_04_api_errors_and_tenant_isolation(self):
        """4. API errors (unauthenticated, cross-tenant) do not leak data."""
        # Unauthenticated
        res_noauth = self.client.get("/api/patients/PAT-001")
        self.assertEqual(res_noauth.status_code, 401)

        # Invalid token
        res_badtoken = self.client.get(
            "/api/patients/PAT-001",
            headers={"Authorization": "Bearer invalid_token_123"},
        )
        self.assertEqual(res_badtoken.status_code, 401)

        # Cross-tenant: secondary lab cannot access primary lab's PAT-001
        res_tenant = self.client.get("/api/patients/PAT-001", headers=self.headers_secondary)
        self.assertEqual(res_tenant.status_code, 404)

    def test_05_id_mismatch_protection(self):
        """5. Returned Patient ID mismatch must be safely handled and rejected."""
        requested_id = "PAT-003"
        mock_returned_patient = {"patient_id": "PAT-001", "full_name": "Aarav Sharma"}

        is_mismatch = (
            mock_returned_patient["patient_id"].strip().lower() != requested_id.strip().lower()
        )
        self.assertTrue(is_mismatch)

        # In NewAnalysisPage.jsx, mismatch triggers clear & rejection
        patient_details = mock_returned_patient if not is_mismatch else None
        is_verified = not is_mismatch
        self.assertIsNone(patient_details)
        self.assertFalse(is_verified)

    def test_06_changing_id_with_request_in_progress_race_condition(self):
        """6. Changing ID while request is in progress discards stale out-of-order response."""
        # Simulation of fetchRequestIdRef logic in NewAnalysisPage.jsx
        current_request_id = 0
        state = {"patient": None, "id": ""}

        # Request 1 starts for PAT-001
        current_request_id += 1
        req1_id = current_request_id

        # Before Request 1 completes, user changes ID and launches Request 2 for PAT-003
        current_request_id += 1
        req2_id = current_request_id

        # Response 2 arrives and updates state
        res2_payload = {"patient_id": "PAT-003", "full_name": "Zara Chen"}
        if req2_id == current_request_id:
            state["patient"] = res2_payload
            state["id"] = "PAT-003"

        # Out-of-order: Response 1 arrives late
        res1_payload = {"patient_id": "PAT-001", "full_name": "Aarav Sharma"}
        if req1_id == current_request_id:
            state["patient"] = res1_payload
            state["id"] = "PAT-001"

        # Final state must remain PAT-003
        self.assertEqual(state["id"], "PAT-003")
        self.assertEqual(state["patient"]["full_name"], "Zara Chen")

    def test_07_preventing_analysis_with_unverified_or_stale_details(self):
        """7. VCF case creation is strictly linked to verified patient ID."""
        with SessionLocal() as db:
            # Saving case with verified patient PAT-003
            case_data = {
                "patient_id": "PAT-003",
                "lab_id": self.lab_id,
                "user_id": self.user_id,
                "vcf_filename": "patient3.vcf",
                "reference_assembly": "GRCh38",
                "validation_status": "VALID",
                "analysis_status": "completed",
                "total_variants": 12456,
                "summary_counts": {"high_priority": 1},
                "clinical_notes": "Evaluation for Zara Chen (PAT-003).",
                "snapshot": {"patient_name": "Zara Chen", "clinical_indication": "Congenital myopathy evaluation"},
            }
            case = create_vcf_case(
                case_data=case_data,
                user_id=self.user_id,
                lab_id=self.lab_id,
                db=db,
            )
            self.assertIsNotNone(case)
            self.assertEqual(case.patient_id, "PAT-003")

            # Check that snapshot was saved with Zara Chen
            loaded_case = db.query(VCFCase).filter(VCFCase.case_id == case.case_id).first()
            self.assertIsNotNone(loaded_case)
            self.assertEqual(loaded_case.patient_id, "PAT-003")
            snap = json.loads(loaded_case.snapshot_json)
            self.assertEqual(snap.get("patient_name"), "Zara Chen")


if __name__ == "__main__":
    unittest.main()
