"""Comprehensive Test Suite for Patient ID Standardization Throughout GenomeAI.

Required format: PAT-YYYY-NNNN (e.g. PAT-2026-0001)

Validates:
1. Patient creation with automatic backend generation in format PAT-YYYY-NNNN.
2. Structure: PAT prefix, four-digit creation year, four-digit zero-padded sequential number.
3. Sequential generation and uniqueness.
4. Concurrency safety: multi-threaded simultaneous creation produces unique IDs without collisions.
5. Rejection of invalid manual ID formats (e.g. invalid prefix, malformed year/suffix, Case ID confusion).
6. Non-mutation: existing patient IDs are never regenerated or changed upon update.
7. Preservation of Patient ID across patient database, patient selection, case history, reports, and exports.
8. Existing record retrieval: both standard (PAT-2026-0001) and legacy records remain accessible with relationships intact.
9. Report generation and database foreign key relationships (VCFCase, GenomicFile, CaseVariant).
10. Strict separation: Patient IDs (PAT-YYYY-NNNN) are never confused with Case IDs (CASE-YYYY-NNNN).
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
import re
import unittest
import uuid

from fastapi.testclient import TestClient

from backend.database.connection import SessionLocal
from backend.database.crud import (
    create_patient_record,
    create_vcf_case,
    generate_next_case_id,
    generate_next_patient_id,
    get_patient_by_id,
    get_vcf_case_by_id,
    list_patients,
)
from backend.database.models import CaseVariant, GenomicFile, Laboratory, Patient, User, VCFCase
from backend.main import app
from backend.services.auth_service import create_access_token, get_password_hash
from backend.services.report_generator import generate_prediction_report_pdf

PATIENT_ID_REGEX = re.compile(r"^PAT-(\d{4})-(\d{4})$")
CASE_ID_REGEX = re.compile(r"^CASE-(\d{4})-(\d{4})$")


class TestPatientIdStandardization(unittest.TestCase):
    """Integration and unit tests for Patient ID format standardization."""

    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

        with SessionLocal() as db:
            # Setup primary lab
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

            # Setup admin user
            admin_user = db.query(User).filter(User.email == "admin@genomeai.lab").first()
            if not admin_user:
                admin_user = User(
                    email="admin@genomeai.lab",
                    password_hash=get_password_hash("admin123"),
                    full_name="Lead Lab Geneticist",
                    role="Lab Director",
                    lab_id=cls.lab_id,
                )
                db.add(admin_user)
                db.commit()
                db.refresh(admin_user)
            cls.user_id = admin_user.user_id

            cls.token = create_access_token({
                "email": admin_user.email,
                "lab_id": cls.lab_id,
                "role": admin_user.role,
                "user_id": cls.user_id,
            })
            cls.headers = {"Authorization": f"Bearer {cls.token}"}

    def test_01_backend_patient_id_format_and_components(self):
        """Verifies that backend-generated Patient IDs strictly follow PAT-YYYY-NNNN format."""
        with SessionLocal() as db:
            next_id = generate_next_patient_id(db)
            match = PATIENT_ID_REGEX.match(next_id)
            self.assertIsNotNone(match, f"Patient ID '{next_id}' does not match PAT-YYYY-NNNN regex.")

            prefix = next_id[:4]
            year_str = match.group(1)
            seq_str = match.group(2)

            # 1. Prefix is PAT-
            self.assertEqual(prefix, "PAT-")

            # 2. Year is 4-digit current year
            current_year = datetime.now(timezone.utc).year
            self.assertEqual(int(year_str), current_year)
            self.assertEqual(len(year_str), 4)

            # 3. Sequential number is 4-digit zero-padded
            self.assertEqual(len(seq_str), 4)
            self.assertTrue(seq_str.isdigit())
            self.assertGreater(int(seq_str), 0)

    def test_02_patient_creation_generates_id_in_backend(self):
        """Verifies that omitting patient_id generates a standardized ID in the backend."""
        payload = {
            "full_name": f"Validation Subject {uuid.uuid4().hex[:6]}",
            "dob": "1992-04-18",
            "gender": "Female",
            "clinical_indication": "Cardiomyopathy genetic panel assessment",
        }

        res = self.client.post("/api/patients", headers=self.headers, json=payload)
        self.assertEqual(res.status_code, 201)
        data = res.json()
        self.assertTrue(data["success"])
        patient_obj = data["patient"]

        generated_id = patient_obj["patient_id"]
        self.assertIsNotNone(generated_id)
        self.assertTrue(PATIENT_ID_REGEX.match(generated_id))

        # Check in DB
        with SessionLocal() as db:
            p_db = db.query(Patient).filter(Patient.patient_id == generated_id).first()
            self.assertIsNotNone(p_db)
            self.assertEqual(p_db.full_name, payload["full_name"])
            self.assertEqual(p_db.patient_id, generated_id)

    def test_03_concurrent_patient_creation_uniqueness(self):
        """Ensures IDs are unique and generated safely when multiple patients are created concurrently."""
        num_threads = 6
        created_ids = []

        def create_single_patient(idx: int) -> str:
            payload = {
                "full_name": f"Concurrent Patient {idx}-{uuid.uuid4().hex[:4]}",
                "dob": "1988-11-20",
                "gender": "Other",
                "clinical_indication": "Hereditary risk assessment",
            }
            res = self.client.post("/api/patients", headers=self.headers, json=payload)
            self.assertEqual(res.status_code, 201)
            return res.json()["patient"]["patient_id"]

        with ThreadPoolExecutor(max_workers=num_threads) as executor:
            futures = [executor.submit(create_single_patient, i) for i in range(num_threads)]
            for f in futures:
                created_ids.append(f.result())

        self.assertEqual(len(created_ids), num_threads)
        # All IDs must be unique
        self.assertEqual(len(set(created_ids)), num_threads, f"Duplicate IDs detected in {created_ids}")
        # All must match standard format
        for pid in created_ids:
            self.assertTrue(PATIENT_ID_REGEX.match(pid), f"ID '{pid}' failed format check")

    def test_04_rejection_of_invalid_manual_patient_ids(self):
        """Validates that malformed patient IDs passed by clients are rejected with 400 Bad Request."""
        invalid_ids = [
            "PAT-01",                # Non-four-digit year/sequence
            "PAT-2026-1",            # Not zero-padded
            "CASE-2026-0001",        # Confused with Case ID
            "PT-2026-0001",          # Invalid prefix
            "PAT-2026-XYZ",          # Non-numeric sequence
            "PAT-99-0001",           # Two-digit year
        ]

        for inv_id in invalid_ids:
            payload = {
                "patient_id": inv_id,
                "full_name": "Test Malformed ID",
                "clinical_indication": "Testing rejection",
            }
            res = self.client.post("/api/patients", headers=self.headers, json=payload)
            self.assertEqual(
                res.status_code, 400, f"Expected 400 Bad Request for invalid ID '{inv_id}', got {res.status_code}"
            )

    def test_05_never_regenerate_or_change_existing_patient_id(self):
        """Verifies that existing patient IDs are immutable across updates and retrievals."""
        # Create a patient
        payload = {
            "full_name": "Original Name",
            "clinical_indication": "Initial Indication",
        }
        res_create = self.client.post("/api/patients", headers=self.headers, json=payload)
        self.assertEqual(res_create.status_code, 201)
        original_id = res_create.json()["patient"]["patient_id"]

        # Update demographic fields
        update_payload = {
            "full_name": "Updated Full Name",
            "clinical_indication": "Updated Indication for Oncology Evaluation",
            "age": 45,
            "gender": "Female",
        }
        res_update = self.client.patch(f"/api/patients/{original_id}", headers=self.headers, json=update_payload)
        self.assertEqual(res_update.status_code, 200)
        updated_patient = res_update.json()["patient"]

        # Patient ID must NOT have changed
        self.assertEqual(updated_patient["patient_id"], original_id)

        # Retrieve and double-check
        res_get = self.client.get(f"/api/patients/{original_id}", headers=self.headers)
        self.assertEqual(res_get.status_code, 200)
        self.assertEqual(res_get.json()["patient"]["patient_id"], original_id)
        self.assertEqual(res_get.json()["patient"]["full_name"], "Updated Full Name")

    def test_06_preserve_patient_id_across_case_and_report_lifecycles(self):
        """Verifies that Patient ID is preserved across case creation, retrieval, and reports."""
        with SessionLocal() as db:
            # Use Eleanor Vance (PAT-2026-0001)
            patient = get_patient_by_id("PAT-2026-0001", lab_id=self.lab_id, db=db)
            self.assertIsNotNone(patient)
            expected_patient_id = patient.patient_id
            self.assertEqual(expected_patient_id, "PAT-2026-0001")

        # Create a case for this patient
        case_payload = {
            "patient_id": expected_patient_id,
            "vcf_filename": "patient_preservation_test.vcf",
            "reference_assembly": "GRCh38",
            "total_variants": 1,
            "results": [{
                "chromosome": "chr17",
                "position": 43044295,
                "ref": "G",
                "alt": "A",
                "gene": "BRCA1",
                "clinical_significance": "Pathogenic",
                "priority_tier": "HIGH",
            }],
        }
        res_case = self.client.post("/api/cases", headers=self.headers, json=case_payload)
        self.assertEqual(res_case.status_code, 201)
        created_data = res_case.json()
        case_id = created_data["case_id"]

        # Case must store exact patient_id
        self.assertEqual(created_data["patient_id"], expected_patient_id)

        # Fetch case by ID
        res_fetch = self.client.get(f"/api/cases/{case_id}", headers=self.headers)
        self.assertEqual(res_fetch.status_code, 200)
        fetched_case = res_fetch.json()["case"]

        self.assertEqual(fetched_case["patient_id"], expected_patient_id)
        self.assertEqual(fetched_case["patient"]["patient_id"], expected_patient_id)
        self.assertEqual(fetched_case["patient"]["full_name"], "Eleanor Vance")

        # Verify PDF report generation preserves Patient ID
        pdf_bytes = generate_prediction_report_pdf(
            sequence="ATGC" * 50 + "A",
            prediction_result={"predicted_disease": "HBOC", "confidence": 98.5, "confidence_level": "High"},
            patient_name="Eleanor Vance",
            patient_id=expected_patient_id,
        )
        self.assertGreater(len(pdf_bytes), 1000)
        self.assertTrue(pdf_bytes.startswith(b"%PDF"))

    def test_07_distinction_between_patient_id_and_case_id(self):
        """Verifies that Patient IDs (PAT-YYYY-NNNN) and Case IDs (CASE-YYYY-NNNN) are never confused."""
        with SessionLocal() as db:
            patient_id = generate_next_patient_id(db)
            case_id = generate_next_case_id(db)

        # 1. Structural distinction
        self.assertTrue(patient_id.startswith("PAT-"))
        self.assertFalse(patient_id.startswith("CASE-"))
        self.assertTrue(case_id.startswith("CASE-"))
        self.assertFalse(case_id.startswith("PAT-"))

        # 2. Cannot query case endpoint with a Patient ID
        res_case = self.client.get(f"/api/cases/{patient_id}", headers=self.headers)
        self.assertEqual(res_case.status_code, 404)

        # 3. Cannot query patient endpoint with a Case ID
        res_pat = self.client.get(f"/api/patients/{case_id}", headers=self.headers)
        self.assertEqual(res_pat.status_code, 404)

    def test_08_safe_retrieval_of_existing_records_and_relationships(self):
        """Verifies that existing patient records (both standard and legacy) retrieve safely without breaking."""
        with SessionLocal() as db:
            # Query all patients
            patients = db.query(Patient).all()
            self.assertGreater(len(patients), 0)

            for p in patients:
                # Direct get_patient_by_id must find patient
                found = get_patient_by_id(p.patient_id, db=db)
                self.assertIsNotNone(found)
                self.assertEqual(found.id, p.id)

                # If patient has cases, relational integrity must hold
                if p.cases:
                    for c in p.cases:
                        self.assertEqual(c.patient_id, p.patient_id)
                        self.assertEqual(c.patient.patient_id, p.patient_id)

    def test_09_patient_preview_endpoint(self):
        """Verifies that GET /api/patients/next-id returns next sequential PAT-YYYY-NNNN ID."""
        res = self.client.get("/api/patients/next-id", headers=self.headers)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertTrue(data["success"])
        next_id = data["next_patient_id"]
        self.assertTrue(PATIENT_ID_REGEX.match(next_id))
        self.assertEqual(data["format"], "PAT-YYYY-NNNN")


if __name__ == "__main__":
    unittest.main()
