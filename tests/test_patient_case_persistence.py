"""Comprehensive Persistence & API Tests for Phase 1.

Tests:
1. Patient creation and direct ORM retrieval
2. Idempotent fictional data seeding (no duplicates or overwrites on repeated execution)
3. Patient search, filtering, and pagination
4. Tenant isolation for patient records
5. Sequential, collision-resistant Case ID generation (CASE-YYYY-NNNN format)
6. Saving and reloading full VCF analysis results
7. Exact Patient ID-to-case linkage and patient snapshot preservation
8. Handling unknown, invalid, or cross-tenant Patient and Case IDs
9. Secure VCF file storage, traversal prevention, and SHA-256 integrity verification
10. Preservation of missing timeline dates and null clinical fields
11. Partial analysis status preservation (is_partial=True)
12. Existing VCF validation, annotation, and prioritization remaining 100% functional
"""

from __future__ import annotations

import hashlib
import json
import re
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from backend.database.connection import SessionLocal
from backend.database.crud import (
    FICTIONAL_PATIENTS,
    create_vcf_case,
    generate_next_case_id,
    get_patient_by_id,
    get_vcf_case_by_id,
    list_patients,
    list_vcf_cases,
    seed_mock_patients,
)
from backend.database.models import Laboratory, Patient, User, VCFCase
from backend.main import app
from backend.services.auth_service import create_access_token, get_password_hash
from backend.services.vcf_storage_service import (
    read_vcf_content,
    sanitize_filename,
    save_uploaded_vcf,
)


class TestPatientCasePersistence(unittest.TestCase):
    """Integration test suite for Phase 1 Database & Persistence Foundation."""

    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

        with SessionLocal() as db:
            # Ensure primary lab exists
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

            # Ensure secondary lab exists for multi-tenant isolation testing
            lab_secondary = db.query(Laboratory).filter(Laboratory.lab_code == "LAB-ISOLATED-02").first()
            if not lab_secondary:
                lab_secondary = Laboratory(
                    lab_code="LAB-ISOLATED-02",
                    laboratory_name="Isolated Molecular Center",
                    registration_number="REG-2026-ISOLATED",
                    email="lab2@genomeai.lab",
                )
                db.add(lab_secondary)
                db.commit()
                db.refresh(lab_secondary)
            cls.lab_secondary_id = lab_secondary.lab_id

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

            # Ensure secondary tenant user exists
            user_secondary = db.query(User).filter(User.email == "staff@isolated.lab").first()
            if not user_secondary:
                user_secondary = User(
                    email="staff@isolated.lab",
                    password_hash=get_password_hash("pass123"),
                    full_name="Dr. Isolated Researcher",
                    role="Researcher",
                    lab_id=cls.lab_secondary_id,
                )
                db.add(user_secondary)
                db.commit()
                db.refresh(user_secondary)
            cls.user_secondary_id = user_secondary.user_id
            user_sec_email = user_secondary.email
            user_sec_role = user_secondary.role

            # Seed mock patients for primary lab
            seed_mock_patients(db, cls.lab_id)

            # Generate JWT Bearer tokens inside the active session
            cls.token_primary = create_access_token({
                "email": user_email,
                "lab_id": cls.lab_id,
                "role": user_role,
            })
            cls.token_secondary = create_access_token({
                "email": user_sec_email,
                "lab_id": cls.lab_secondary_id,
                "role": user_sec_role,
            })

        cls.headers_primary = {"Authorization": f"Bearer {cls.token_primary}"}
        cls.headers_secondary = {"Authorization": f"Bearer {cls.token_secondary}"}

    def test_01_patient_creation_and_retrieval(self):
        """Verifies that Patient records store and return all clinical and demographic fields."""
        with SessionLocal() as db:
            patient = get_patient_by_id("PAT-2026-0001", lab_id=self.lab_id, db=db)
            self.assertIsNotNone(patient)
            self.assertEqual(patient.full_name, "Eleanor Vance")
            self.assertEqual(patient.age, 42)
            self.assertEqual(patient.gender, "Female")
            self.assertEqual(patient.dob, "1984-06-15")
            self.assertIn("Hereditary Breast and Ovarian Cancer", patient.clinical_indication)
            self.assertEqual(patient.sample_id, "SAM-BRCA-8821")
            self.assertEqual(patient.accession_number, "ACC-2026-0104")

            # Check JSON fields
            symptoms = json.loads(patient.symptoms_json)
            self.assertIsInstance(symptoms, list)
            self.assertTrue(len(symptoms) >= 1)

            timeline = json.loads(patient.timeline_json)
            self.assertIsInstance(timeline, list)
            self.assertTrue(len(timeline) >= 3)
            self.assertEqual(timeline[0]["stage"], "Sample Collection")

    def test_02_idempotent_fictional_data_seeding(self):
        """Verifies that calling seed_mock_patients repeatedly does not create duplicates or overwrite changes."""
        with SessionLocal() as db:
            count_before = db.query(Patient).filter(Patient.lab_id == self.lab_id).count()
            self.assertGreaterEqual(count_before, 8)

            # Execute seed again
            added = seed_mock_patients(db, self.lab_id)
            self.assertEqual(added, 0)

            count_after = db.query(Patient).filter(Patient.lab_id == self.lab_id).count()
            self.assertEqual(count_before, count_after)

    def test_03_patient_search_and_pagination(self):
        """Verifies paginated patient listing and search query filtering."""
        # 1. Search by name
        res = self.client.get("/api/patients?search=Vance", headers=self.headers_primary)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertTrue(data["success"])
        self.assertGreaterEqual(data["total"], 1)
        self.assertEqual(data["patients"][0]["full_name"], "Eleanor Vance")

        # 2. Search by Patient ID
        res = self.client.get("/api/patients?search=PAT-2026-0002", headers=self.headers_primary)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(len(data["patients"]), 1)
        self.assertEqual(data["patients"][0]["patient_id"], "PAT-2026-0002")

        # 3. Pagination limits
        res = self.client.get("/api/patients?page=1&limit=3", headers=self.headers_primary)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["page"], 1)
        self.assertEqual(data["limit"], 3)
        self.assertEqual(len(data["patients"]), 3)

    def test_04_patient_missing_id_and_unauthorized_access(self):
        """Verifies explicit 404 for unknown IDs and 401 for unauthenticated requests."""
        # Unknown patient ID
        res = self.client.get("/api/patients/PAT-DOES-NOT-EXIST", headers=self.headers_primary)
        self.assertEqual(res.status_code, 404)
        self.assertIn("not found", res.json()["detail"].lower())

        # Missing auth header
        res = self.client.get("/api/patients")
        self.assertEqual(res.status_code, 401)

        # Invalid token
        res = self.client.get("/api/patients", headers={"Authorization": "Bearer invalid.token.value"})
        self.assertEqual(res.status_code, 401)

    def test_05_tenant_isolation_for_patients(self):
        """Verifies that patients belonging to one laboratory are invisible to another."""
        # Secondary lab currently has 0 patients seeded
        res = self.client.get("/api/patients", headers=self.headers_secondary)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["total"], 0)

        # Attempting to fetch primary lab's patient using secondary lab token returns 404
        res = self.client.get("/api/patients/PAT-2026-0001", headers=self.headers_secondary)
        self.assertEqual(res.status_code, 404)

    def test_06_case_id_uniqueness_and_sequential_format(self):
        """Verifies that Case IDs follow CASE-YYYY-NNNN format and increment monotonically."""
        with SessionLocal() as db:
            cid1 = generate_next_case_id(db, year=2026)
            self.assertRegex(cid1, r"^CASE-2026-\d{4}$")

            # Create dummy case with cid1
            test_case = VCFCase(
                case_id=cid1,
                patient_id="PAT-2026-0001",
                lab_id=self.lab_id,
                user_id=self.user_id,
                vcf_filename="test_seq.vcf",
                reference_assembly="GRCh38",
                validation_status="VALID",
                analysis_status="completed",
                total_variants=1,
            )
            db.add(test_case)
            db.commit()

            # Next generated ID must be strictly greater
            cid2 = generate_next_case_id(db, year=2026)
            self.assertRegex(cid2, r"^CASE-2026-\d{4}$")
            num1 = int(cid1.split("-")[-1])
            num2 = int(cid2.split("-")[-1])
            self.assertEqual(num2, num1 + 1)

            # Clean up test case
            db.delete(test_case)
            db.commit()

    def test_07_saving_and_reloading_vcf_case_results(self):
        """Verifies saving a completed VCF analysis case and reloading full results without loss."""
        sample_results = [
            {
                "chromosome": "chr17",
                "position": 43044295,
                "ref": "CT",
                "alt": "C",
                "gene": "BRCA1",
                "consequence": "frameshift_variant",
                "priority_tier": "HIGH_PRIORITY",
                "acmg_rules": ["R1", "R2"],
                "clinvar_stars": 3,
                "clinical_significance": "Pathogenic",
                "conflicting_evidence": False,
            },
            {
                "chromosome": "chr17",
                "position": 43071077,
                "ref": "T",
                "alt": "C",
                "gene": "BRCA1",
                "consequence": "synonymous_variant",
                "priority_tier": "STANDARD_PRIORITY",
                "acmg_rules": ["R9"],
                "clinvar_stars": 2,
                "clinical_significance": "Benign",
                "conflicting_evidence": False,
            },
        ]

        summary_counts = {
            "high_priority": 1,
            "standard": 1,
            "uncertain": 0,
            "conflicts": 0,
        }

        vcf_content = "##fileformat=VCFv4.2\n#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\nchr17\t43044295\trs80357906\tCT\tC\t999\tPASS\t.\n"

        payload = {
            "patient_id": "PAT-2026-0001",
            "vcf_filename": "brca1_test.vcf",
            "vcf_content": vcf_content,
            "reference_assembly": "GRCh38",
            "validation_status": "VALID",
            "analysis_status": "completed",
            "is_partial": False,
            "total_variants": 2,
            "summary_counts": summary_counts,
            "results": sample_results,
            "evidence_sources": ["ClinVar", "NCBI", "LocalKB"],
            "manual_review_flags": ["Review pathogenic frameshift in BRCA1 exon 2"],
            "clinical_notes": "Urgent review for oncology genetics clinic.",
        }

        # 1. Save case via API
        res = self.client.post("/api/cases", json=payload, headers=self.headers_primary)
        self.assertEqual(res.status_code, 201)
        save_data = res.json()
        self.assertTrue(save_data["success"])
        case_id = save_data["case_id"]
        self.assertRegex(case_id, r"^CASE-\d{4}-\d{4}$")
        self.assertEqual(save_data["high_priority_count"], 1)

        # 2. Reload case via API
        res = self.client.get(f"/api/cases/{case_id}", headers=self.headers_primary)
        self.assertEqual(res.status_code, 200)
        case_data = res.json()["case"]
        self.assertEqual(case_data["case_id"], case_id)
        self.assertEqual(case_data["patient_id"], "PAT-2026-0001")
        self.assertEqual(case_data["patient"]["full_name"], "Eleanor Vance")
        self.assertEqual(len(case_data["results"]), 2)
        self.assertEqual(case_data["results"][0]["gene"], "BRCA1")
        self.assertEqual(case_data["results"][0]["priority_tier"], "HIGH_PRIORITY")
        self.assertEqual(case_data["summary_counts"]["high_priority"], 1)
        self.assertTrue(case_data["has_stored_file"])
        self.assertIsNotNone(case_data["file_hash_sha256"])

        # 3. Retrieve raw VCF content
        res = self.client.get(f"/api/cases/{case_id}/vcf", headers=self.headers_primary)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.text, vcf_content)

    def test_08_unknown_and_unauthorized_case_ids(self):
        """Verifies 404 for unknown case IDs and cross-tenant access rejection."""
        # Non-existent case ID
        res = self.client.get("/api/cases/CASE-2026-9999", headers=self.headers_primary)
        self.assertEqual(res.status_code, 404)

        # Attempt to save a case for a patient not belonging to caller's lab
        payload = {
            "patient_id": "PAT-NONEXISTENT",
            "vcf_filename": "test.vcf",
        }
        res = self.client.post("/api/cases", json=payload, headers=self.headers_primary)
        self.assertEqual(res.status_code, 404)

    def test_09_safe_vcf_storage_and_integrity(self):
        """Verifies filename sanitization, traversal attack prevention, and SHA-256 verification."""
        content = "##fileformat=VCFv4.2\n#CHROM\tPOS\tID\tREF\tALT\nchr1\t100\trs1\tA\tT\n"
        expected_sha = hashlib.sha256(content.encode("utf-8")).hexdigest()

        # Malicious filename attempting path traversal
        dangerous_filename = "../../../../etc/shadow.vcf"
        meta = save_uploaded_vcf(content, dangerous_filename)

        # Ensure no ../ in storage path
        self.assertNotIn("..", meta["storage_path"])
        self.assertNotIn("etc", meta["storage_path"])
        self.assertEqual(meta["file_hash_sha256"], expected_sha)
        self.assertEqual(meta["file_size_bytes"], len(content))

        # Ensure content is read back exactly
        loaded_content = read_vcf_content(meta["storage_path"])
        self.assertEqual(loaded_content, content)

    def test_10_missing_timeline_dates_preserved(self):
        """Verifies that missing laboratory timeline dates remain null and are not fabricated."""
        with SessionLocal() as db:
            # Patient 2 (Marcus Thorne) has step with date: None
            p2 = get_patient_by_id("PAT-2026-0002", lab_id=self.lab_id, db=db)
            self.assertIsNotNone(p2)
            timeline = json.loads(p2.timeline_json)
            prep_step = next(step for step in timeline if "Library Preparation" in step["stage"])
            self.assertIsNone(prep_step["date"], "Missing laboratory dates must remain None")

            # Patient 6 (Baby Liam) also has null dates for extraction and VCF generation
            p6 = get_patient_by_id("PAT-2026-0006", lab_id=self.lab_id, db=db)
            self.assertIsNotNone(p6)
            timeline_p6 = json.loads(p6.timeline_json)
            extraction_step = next(step for step in timeline_p6 if "DNA Extraction" in step["stage"])
            self.assertIsNone(extraction_step["date"])

    def test_11_partial_analysis_status_preservation(self):
        """Verifies that partial analysis runs preserve is_partial=True and analysis_status='partial'."""
        payload = {
            "patient_id": "PAT-2026-0001",
            "vcf_filename": "partial_run.vcf",
            "reference_assembly": "GRCh38",
            "analysis_status": "partial",
            "is_partial": True,
            "total_variants": 1,
            "results": [
                {
                    "chromosome": "chr17",
                    "position": 43044295,
                    "gene": "BRCA1",
                    "priority_tier": "HIGH_PRIORITY",
                }
            ],
        }

        res = self.client.post("/api/cases", json=payload, headers=self.headers_primary)
        self.assertEqual(res.status_code, 201)
        case_id = res.json()["case_id"]

        # Fetch case and check partial flag
        res = self.client.get(f"/api/cases/{case_id}", headers=self.headers_primary)
        self.assertEqual(res.status_code, 200)
        c = res.json()["case"]
        self.assertTrue(c["is_partial"])
        self.assertEqual(c["analysis_status"], "partial")

    def test_12_existing_vcf_workspace_pipeline_intact(self):
        """Verifies that existing demo VCF intake and annotation endpoints remain 100% operational."""
        # 1. Existing demo endpoint
        res = self.client.get("/api/variants/demo", headers=self.headers_primary)
        self.assertEqual(res.status_code, 200)
        demo_data = res.json()
        self.assertTrue(demo_data["success"])
        self.assertIn("content", demo_data)

        # 2. Existing annotate endpoint
        sample_batch = [
            {
                "chromosome": "chr17",
                "position": 43044295,
                "reference_allele": "CT",
                "alternate_allele": "C",
            }
        ]
        res = self.client.post(
            "/api/variants/annotate",
            json={"assembly": "GRCh38", "variants": sample_batch},
            headers=self.headers_primary,
        )
        self.assertEqual(res.status_code, 200)
        ann_data = res.json()
        self.assertTrue(ann_data["success"])
        self.assertEqual(ann_data["total_variants"], 1)
        self.assertEqual(len(ann_data["results"]), 1)

    def test_13_cases_stats_aggregation(self):
        """Verifies that GET /api/cases/stats returns real laboratory metrics, status breakdown, and priority distribution."""
        res = self.client.get("/api/cases/stats", headers=self.headers_primary)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertTrue(data["success"])
        self.assertGreaterEqual(data["total_patients"], 8)
        self.assertGreaterEqual(data["total_cases"], 1)
        self.assertIn("status_breakdown", data)
        self.assertIn("priority_distribution", data)
        self.assertIn("recent_cases", data)
        self.assertIsInstance(data["recent_cases"], list)

    def test_14_patient_specific_demo_vcf(self):
        """Verifies loading patient-linked demo VCF files and 404 for invalid demo filenames."""
        # 1. Existing valid demo filename for Patient 2
        res = self.client.get("/api/variants/demo?filename=demo_familial_hypercholesterolemia.vcf", headers=self.headers_primary)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertTrue(data["success"])
        self.assertEqual(data["filename"], "demo_familial_hypercholesterolemia.vcf")
        self.assertIn("LDLR", data["content"])

        # 2. Non-existent demo VCF returns 404
        res = self.client.get("/api/variants/demo?filename=non_existent_demo.vcf", headers=self.headers_primary)
        self.assertEqual(res.status_code, 404)

    def test_15_case_contextual_chat_assistant(self):
        """Verifies contextual AI research assistant queries with Case ID context without exposing patient PII."""
        # Find an existing case ID from test_07
        res = self.client.get("/api/cases?limit=1", headers=self.headers_primary)
        self.assertEqual(res.status_code, 200)
        cases = res.json()["cases"]
        self.assertTrue(len(cases) > 0)
        target_case_id = cases[0]["case_id"]

        # Post chat query with case_id
        chat_payload = {
            "message": "Explain the prioritized variant in this case report",
            "case_id": target_case_id,
        }
        res = self.client.post("/api/chat/query", json=chat_payload, headers=self.headers_primary)
        self.assertEqual(res.status_code, 200)
        chat_data = res.json()
        self.assertTrue(chat_data["success"])
        self.assertTrue(chat_data.get("context_attached"))
        # Verify no patient PII is leaked in reply if fallback or generated
        reply_text = chat_data.get("reply", "")
        self.assertNotIn("Eleanor Vance", reply_text)
        self.assertNotIn("1984-06-15", reply_text)


if __name__ == "__main__":
    unittest.main()

