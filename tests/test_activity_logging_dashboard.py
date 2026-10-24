"""Comprehensive Integration Tests for Real Activity Logging & Data-Driven Dashboard.

Validates:
1. User login (success and failure) and logout logging.
2. Patient lifecycle logging (create, update, lookup outcome without sensitive leak).
3. VCF file upload and validation logging (success and failure).
4. Analysis lifecycle logging (started, completed, failed).
5. Report generation/download and case review logging.
6. Dashboard metrics accuracy and empty states (distinguishing files vs analyses, excluding failed).
7. Access controls and tenancy isolation on /api/activity-logs.
8. Sensitive metadata sanitization (scrubbing tokens, passwords, raw DNA).
9. Retry deduplication and idempotency preservation.
"""

from __future__ import annotations

import io
import json
import re
import unittest
import uuid

from fastapi.testclient import TestClient

from backend.database.connection import SessionLocal
from backend.database.models import (
    ActivityLog,
    CaseVariant,
    GenomicFile,
    Laboratory,
    Patient,
    Report,
    User,
    VCFCase,
)
from backend.main import app
from backend.services.activity_logger import (
    ActionType,
    generate_activity_id,
    log_activity,
    query_activities,
    sanitize_metadata,
)
from backend.services.auth_service import create_access_token, get_password_hash


class TestActivityLoggingAndDashboard(unittest.TestCase):
    """Integration test suite for persistent activity logging and data-driven metrics."""

    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

        with SessionLocal() as db:
            # 1. Primary Test Laboratory
            lab1 = db.query(Laboratory).filter(Laboratory.lab_code == "LAB-ACT-PRIMARY").first()
            if not lab1:
                lab1 = Laboratory(
                    lab_code="LAB-ACT-PRIMARY",
                    laboratory_name="Primary Activity Test Lab",
                    registration_number="REG-ACT-01",
                    email="admin.act1@genomeai.lab",
                )
                db.add(lab1)
                db.commit()
                db.refresh(lab1)
            cls.lab1_id = lab1.lab_id

            # 2. Secondary Test Laboratory (for tenancy isolation)
            lab2 = db.query(Laboratory).filter(Laboratory.lab_code == "LAB-ACT-ISOLATED").first()
            if not lab2:
                lab2 = Laboratory(
                    lab_code="LAB-ACT-ISOLATED",
                    laboratory_name="Isolated Activity Test Lab",
                    registration_number="REG-ACT-02",
                    email="admin.act2@genomeai.lab",
                )
                db.add(lab2)
                db.commit()
                db.refresh(lab2)
            cls.lab2_id = lab2.lab_id

            # 3. Clean Tertiary Laboratory (for empty state verification)
            clean_code = f"LAB-EMPTY-{uuid.uuid4().hex[:6].upper()}"
            lab_empty = Laboratory(
                lab_code=clean_code,
                laboratory_name="Clean Fresh Test Lab",
                registration_number=f"REG-{clean_code}",
                email=f"{clean_code.lower()}@genomeai.lab",
            )
            db.add(lab_empty)
            db.commit()
            db.refresh(lab_empty)
            cls.lab_empty_id = lab_empty.lab_id

            # Lab 1 Users
            u_admin1 = db.query(User).filter(User.email == "admin.act1@genomeai.lab").first()
            if not u_admin1:
                u_admin1 = User(
                    email="admin.act1@genomeai.lab",
                    password_hash=get_password_hash("password123"),
                    full_name="Dr. Primary Admin",
                    role="Administrator",
                    lab_id=cls.lab1_id,
                )
                db.add(u_admin1)
                db.commit()
                db.refresh(u_admin1)
            cls.admin1_id = u_admin1.user_id

            u_tech1 = db.query(User).filter(User.email == "tech.act1@genomeai.lab").first()
            if not u_tech1:
                u_tech1 = User(
                    email="tech.act1@genomeai.lab",
                    password_hash=get_password_hash("password123"),
                    full_name="Tech Primary User",
                    role="Technician",
                    lab_id=cls.lab1_id,
                )
                db.add(u_tech1)
                db.commit()
                db.refresh(u_tech1)
            cls.tech1_id = u_tech1.user_id

            # Lab 2 User
            u_admin2 = db.query(User).filter(User.email == "admin.act2@genomeai.lab").first()
            if not u_admin2:
                u_admin2 = User(
                    email="admin.act2@genomeai.lab",
                    password_hash=get_password_hash("password123"),
                    full_name="Dr. Isolated Admin",
                    role="Administrator",
                    lab_id=cls.lab2_id,
                )
                db.add(u_admin2)
                db.commit()
                db.refresh(u_admin2)
            cls.admin2_id = u_admin2.user_id

            # Empty Lab User
            u_empty = User(
                email=f"user.{clean_code.lower()}@genomeai.lab",
                password_hash=get_password_hash("password123"),
                full_name="Empty Lab Admin",
                role="Administrator",
                lab_id=cls.lab_empty_id,
            )
            db.add(u_empty)
            db.commit()
            db.refresh(u_empty)
            cls.empty_user_id = u_empty.user_id

            # Generate Bearer tokens
            cls.token_admin1 = create_access_token({"email": u_admin1.email, "lab_id": cls.lab1_id, "role": "Administrator"})
            cls.token_tech1 = create_access_token({"email": u_tech1.email, "lab_id": cls.lab1_id, "role": "Technician"})
            cls.token_admin2 = create_access_token({"email": u_admin2.email, "lab_id": cls.lab2_id, "role": "Administrator"})
            cls.token_empty = create_access_token({"email": u_empty.email, "lab_id": cls.lab_empty_id, "role": "Administrator"})

    def test_01_user_login_and_logout_logging(self):
        """Valid and invalid logins as well as logouts must be reliably logged."""
        # A. Successful Login
        res_login = self.client.post("/api/auth/login", json={"email": "admin.act1@genomeai.lab", "password": "password123"})
        self.assertEqual(res_login.status_code, 200)

        with SessionLocal() as db:
            log_entry = (
                db.query(ActivityLog)
                .filter(
                    ActivityLog.action_type.in_([ActionType.LOGIN_SUCCESS, "USER_LOGIN"]),
                    ActivityLog.user_id == self.admin1_id,
                    ActivityLog.status == "SUCCESS",
                )
                .order_by(ActivityLog.created_at.desc())
                .first()
            )
            self.assertIsNotNone(log_entry)
            self.assertEqual(log_entry.actor_email, "admin.act1@genomeai.lab")

        # B. Failed Login (Wrong password)
        res_fail = self.client.post("/api/auth/login", json={"email": "admin.act1@genomeai.lab", "password": "wrong_password!"})
        self.assertEqual(res_fail.status_code, 401)

        with SessionLocal() as db:
            fail_log = (
                db.query(ActivityLog)
                .filter(
                    ActivityLog.action_type.in_([ActionType.LOGIN_FAILED, "LOGIN_FAILED", "USER_LOGIN"]),
                    ActivityLog.status == "FAILURE",
                    ActivityLog.error_category == "INVALID_CREDENTIALS",
                )
                .order_by(ActivityLog.created_at.desc())
                .first()
            )
            self.assertIsNotNone(fail_log)
            # Ensure password was not leaked
            self.assertNotIn("wrong_password", (fail_log.metadata_json or ""))

        # C. Logout Logging
        res_logout = self.client.post("/api/auth/logout", headers={"Authorization": f"Bearer {self.token_admin1}"})
        self.assertEqual(res_logout.status_code, 200)

        with SessionLocal() as db:
            logout_log = (
                db.query(ActivityLog)
                .filter(
                    ActivityLog.action_type.in_([ActionType.LOGOUT, "LOGOUT", "USER_LOGOUT"]),
                    ActivityLog.user_id == self.admin1_id,
                    ActivityLog.status == "SUCCESS",
                )
                .order_by(ActivityLog.created_at.desc())
                .first()
            )
            self.assertIsNotNone(logout_log)

    def test_02_patient_lifecycle_logging(self):
        """Creating, updating, and looking up patients must generate audit events without duplicating patient PII."""
        # 1. Create Patient (backend auto-generates standardized PAT-YYYY-NNNN ID)
        res_create = self.client.post(
            "/api/patients",
            headers={"Authorization": f"Bearer {self.token_admin1}"},
            json={
                "full_name": "Test Clinical Subject",
                "dob": "1990-05-15",
                "gender": "Female",
                "clinical_indication": "Suspected Hereditary Cardiomyopathy",
            },
        )
        self.assertIn(res_create.status_code, (200, 201))
        patient_code = res_create.json()["patient"]["patient_id"]
        self.assertTrue(re.match(r"^PAT-\d{4}-\d{4}$", patient_code))

        with SessionLocal() as db:
            create_log = (
                db.query(ActivityLog)
                .filter(
                    ActivityLog.action_type == ActionType.PATIENT_CREATED,
                    ActivityLog.patient_id == patient_code,
                )
                .first()
            )
            self.assertIsNotNone(create_log)
            self.assertEqual(create_log.status, "SUCCESS")
            self.assertEqual(create_log.lab_id, self.lab1_id)

        # 2. Update Patient
        res_update = self.client.patch(
            f"/api/patients/{patient_code}",
            headers={"Authorization": f"Bearer {self.token_admin1}"},
            json={
                "clinical_indication": "Updated Indication: Confirmed HCM Variant Screen",
            },
        )
        self.assertEqual(res_update.status_code, 200)

        with SessionLocal() as db:
            update_log = (
                db.query(ActivityLog)
                .filter(
                    ActivityLog.action_type == ActionType.PATIENT_UPDATED,
                    ActivityLog.patient_id == patient_code,
                )
                .first()
            )
            self.assertIsNotNone(update_log)
            self.assertEqual(update_log.status, "SUCCESS")

        # 3. Lookup Patient (Found)
        res_lookup = self.client.get(
            f"/api/patients/{patient_code}",
            headers={"Authorization": f"Bearer {self.token_admin1}"},
        )
        self.assertEqual(res_lookup.status_code, 200)

        with SessionLocal() as db:
            lookup_log = (
                db.query(ActivityLog)
                .filter(
                    ActivityLog.action_type == ActionType.PATIENT_LOOKUP,
                    ActivityLog.patient_id == patient_code,
                )
                .order_by(ActivityLog.created_at.desc())
                .first()
            )
            self.assertIsNotNone(lookup_log)
            meta = json.loads(lookup_log.metadata_json or "{}")
            self.assertEqual(meta.get("outcome"), "FOUND")
            # Metadata should not duplicate the entire patient demographic profile unnecessarily
            self.assertNotIn("Test Clinical Subject", lookup_log.metadata_json or "")

        # 4. Lookup Patient (Not Found)
        fake_id = f"PAT-NONEXIST-{uuid.uuid4().hex[:4]}"
        res_nf = self.client.get(
            f"/api/patients/{fake_id}",
            headers={"Authorization": f"Bearer {self.token_admin1}"},
        )
        self.assertEqual(res_nf.status_code, 404)

        with SessionLocal() as db:
            nf_log = (
                db.query(ActivityLog)
                .filter(
                    ActivityLog.action_type == ActionType.PATIENT_LOOKUP,
                    ActivityLog.patient_id == fake_id,
                )
                .first()
            )
            self.assertIsNotNone(nf_log)
            meta_nf = json.loads(nf_log.metadata_json or "{}")
            self.assertEqual(meta_nf.get("outcome"), "NOT_FOUND")

    def test_03_vcf_upload_and_validation_logging(self):
        """VCF uploads and format validations must log both success and failure with safe error details."""
        valid_vcf = (
            "##fileformat=VCFv4.2\n"
            "#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\n"
            "chr1\t123456\trs100\tA\tG\t100\tPASS\t.\n"
        ).encode("utf-8")

        # A. Successful Upload & Validation
        res_upload = self.client.post(
            "/api/variants/upload",
            headers={"Authorization": f"Bearer {self.token_admin1}"},
            files={"file": ("clinical_test.vcf", io.BytesIO(valid_vcf), "text/plain")},
        )
        self.assertEqual(res_upload.status_code, 200)

        with SessionLocal() as db:
            up_log = (
                db.query(ActivityLog)
                .filter(
                    ActivityLog.action_type == ActionType.VCF_UPLOAD_SUCCESS,
                    ActivityLog.lab_id == self.lab1_id,
                )
                .order_by(ActivityLog.created_at.desc())
                .first()
            )
            self.assertIsNotNone(up_log)
            self.assertEqual(up_log.status, "SUCCESS")

            val_log = (
                db.query(ActivityLog)
                .filter(
                    ActivityLog.action_type == ActionType.FILE_VALIDATION_SUCCESS,
                    ActivityLog.lab_id == self.lab1_id,
                )
                .order_by(ActivityLog.created_at.desc())
                .first()
            )
            self.assertIsNotNone(val_log)

        # B. Corrupt / Empty File Validation Failure
        invalid_vcf = b"NOT_A_VALID_VCF_HEADER_DATA"
        res_bad = self.client.post(
            "/api/variants/upload",
            headers={"Authorization": f"Bearer {self.token_admin1}"},
            files={"file": ("corrupt.vcf", io.BytesIO(invalid_vcf), "text/plain")},
        )
        self.assertEqual(res_bad.status_code, 400)

        with SessionLocal() as db:
            bad_log = (
                db.query(ActivityLog)
                .filter(
                    ActivityLog.action_type == ActionType.FILE_VALIDATION_FAILED,
                    ActivityLog.status == "FAILURE",
                )
                .order_by(ActivityLog.created_at.desc())
                .first()
            )
            self.assertIsNotNone(bad_log)
            self.assertIn(bad_log.error_category, ("MALFORMED_VCF", "VCF_FORMAT_ERROR"))

    def test_04_analysis_lifecycle_logging(self):
        """Completed analyses and failed analyses must be distinguished in activity logs."""
        patient_id = f"PAT-ANL-{uuid.uuid4().hex[:6].upper()}"

        with SessionLocal() as db:
            p = Patient(
                patient_id=patient_id,
                full_name="Analysis Subject",
                lab_id=self.lab1_id,
                clinical_indication="Cardiovascular Risk Assessment",
            )
            db.add(p)
            db.commit()

        # 1. Save Completed Analysis
        payload_completed = {
            "patient_id": patient_id,
            "vcf_filename": "sample_analysis.vcf",
            "vcf_content": (
                "##fileformat=VCFv4.2\n"
                "#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\n"
                "chr1\t1000\t.\tA\tT\t50\tPASS\t.\n"
            ),
            "analysis_status": "completed",
            "total_variants": 1,
            "high_priority_count": 1,
            "standard_count": 0,
            "uncertain_count": 0,
            "conflict_count": 0,
            "variants": [
                {
                    "gene": "LDLR",
                    "chrom": "chr1",
                    "pos": 1000,
                    "ref": "A",
                    "alt": "T",
                    "priority_tier": "High",
                }
            ],
        }
        res_comp = self.client.post(
            "/api/cases",
            headers={"Authorization": f"Bearer {self.token_admin1}"},
            json=payload_completed,
        )
        self.assertIn(res_comp.status_code, (200, 201))
        case_id_comp = res_comp.json()["case_id"]

        with SessionLocal() as db:
            anl_log = (
                db.query(ActivityLog)
                .filter(
                    ActivityLog.action_type == ActionType.ANALYSIS_COMPLETED,
                    ActivityLog.case_id == case_id_comp,
                )
                .first()
            )
            self.assertIsNotNone(anl_log)
            self.assertEqual(anl_log.status, "SUCCESS")

        # 2. Save Failed Analysis
        payload_failed = {
            "patient_id": patient_id,
            "vcf_filename": "failed_run.vcf",
            "analysis_status": "failed",
            "total_variants": 0,
            "error_category": "PIPELINE_ERROR",
        }
        res_fail = self.client.post(
            "/api/cases",
            headers={"Authorization": f"Bearer {self.token_admin1}"},
            json=payload_failed,
        )
        self.assertIn(res_fail.status_code, (200, 201))
        case_id_fail = res_fail.json()["case_id"]

        with SessionLocal() as db:
            fail_anl_log = (
                db.query(ActivityLog)
                .filter(
                    ActivityLog.action_type == ActionType.ANALYSIS_FAILED,
                    ActivityLog.case_id == case_id_fail,
                )
                .first()
            )
            self.assertIsNotNone(fail_anl_log)
            self.assertEqual(fail_anl_log.status, "FAILURE")

    def test_05_report_and_case_review_logging(self):
        """Case review and report generation/download events must be persisted."""
        # Find or create an existing case in lab1
        with SessionLocal() as db:
            case = db.query(VCFCase).filter(VCFCase.lab_id == self.lab1_id).first()
            if not case:
                case = VCFCase(
                    case_id=f"CASE-REV-{uuid.uuid4().hex[:6].upper()}",
                    patient_id=f"PAT-REV-{uuid.uuid4().hex[:4].upper()}",
                    vcf_filename="review_sample.vcf",
                    analysis_status="completed",
                    lab_id=self.lab1_id,
                    user_id=self.admin1_id,
                )
                db.add(case)
                db.commit()
                db.refresh(case)
            case_id = case.case_id

        # 1. Review Case
        res_review = self.client.patch(
            f"/api/cases/{case_id}/review",
            headers={"Authorization": f"Bearer {self.token_admin1}"},
            json={
                "clinical_notes": "Verified by clinical geneticist.",
                "report_version": "v1.0",
            },
        )
        self.assertEqual(res_review.status_code, 200)

        with SessionLocal() as db:
            rev_log = (
                db.query(ActivityLog)
                .filter(
                    ActivityLog.action_type == ActionType.CASE_REVIEWED,
                    ActivityLog.case_id == case_id,
                )
                .order_by(ActivityLog.created_at.desc())
                .first()
            )
            self.assertIsNotNone(rev_log)
            self.assertEqual(rev_log.status, "SUCCESS")

        # 2. Case Open / Access
        res_open = self.client.get(
            f"/api/cases/{case_id}",
            headers={"Authorization": f"Bearer {self.token_admin1}"},
        )
        self.assertEqual(res_open.status_code, 200)

        with SessionLocal() as db:
            open_log = (
                db.query(ActivityLog)
                .filter(
                    ActivityLog.action_type == ActionType.CASE_OPENED,
                    ActivityLog.case_id == case_id,
                )
                .order_by(ActivityLog.created_at.desc())
                .first()
            )
            self.assertIsNotNone(open_log)

        # 3. Report Download / Generation
        res_rep = self.client.post(
            f"/api/cases/{case_id}/report/download",
            headers={"Authorization": f"Bearer {self.token_admin1}"},
            json={"format": "PDF"},
        )
        self.assertEqual(res_rep.status_code, 200)

        with SessionLocal() as db:
            rep_gen_log = (
                db.query(ActivityLog)
                .filter(
                    ActivityLog.action_type == ActionType.REPORT_GENERATED,
                    ActivityLog.case_id == case_id,
                )
                .order_by(ActivityLog.created_at.desc())
                .first()
            )
            self.assertIsNotNone(rep_gen_log)

            rep_down_log = (
                db.query(ActivityLog)
                .filter(
                    ActivityLog.action_type == ActionType.REPORT_DOWNLOADED,
                    ActivityLog.case_id == case_id,
                )
                .order_by(ActivityLog.created_at.desc())
                .first()
            )
            self.assertIsNotNone(rep_down_log)

    def test_06_dashboard_metrics_accuracy_and_empty_state(self):
        """Dashboard metrics must be purely data-driven, showing 0 for fresh labs and strictly separating files from completed analyses."""
        # A. Clean Fresh Laboratory: All metrics and dynamic charts must be empty/0
        res_empty = self.client.get("/api/cases/stats", headers={"Authorization": f"Bearer {self.token_empty}"})
        self.assertEqual(res_empty.status_code, 200)
        data_empty = res_empty.json()

        self.assertEqual(data_empty["total_patients"], 0)
        self.assertEqual(data_empty["total_vcf"], 0)
        self.assertEqual(data_empty["analyses_completed"], 0)
        self.assertEqual(data_empty["reports_generated"], 0)
        self.assertEqual(data_empty["disease_distribution"], [])
        self.assertEqual(data_empty["gene_frequency"], [])

        # B. Now add 1 patient, 1 registered genomic file, 1 failed case, and 1 completed case
        fresh_patient_id = f"PAT-FRESH-{uuid.uuid4().hex[:4].upper()}"
        with SessionLocal() as db:
            p = Patient(
                patient_id=fresh_patient_id,
                full_name="Fresh Patient",
                lab_id=self.lab_empty_id,
                clinical_indication="Suspected Familial Hypercholesterolemia",
            )
            db.add(p)

            gf = GenomicFile(
                file_id=f"FILE-TEST-{uuid.uuid4().hex[:6].upper()}",
                original_filename="registered_file.vcf",
                file_storage_path="/data/uploads/vcf/test.vcf",
                file_hash_sha256=uuid.uuid4().hex * 2,
                file_size_bytes=1024,
                validation_status="VALID",
                lab_id=self.lab_empty_id,
                user_id=self.empty_user_id,
            )
            db.add(gf)

            # Failed Case
            c_failed = VCFCase(
                case_id=f"CASE-FAIL-{uuid.uuid4().hex[:4].upper()}",
                patient_id=fresh_patient_id,
                vcf_filename="failed.vcf",
                analysis_status="failed",
                lab_id=self.lab_empty_id,
                user_id=self.empty_user_id,
            )
            db.add(c_failed)

            # Completed Case
            c_comp = VCFCase(
                case_id=f"CASE-COMP-{uuid.uuid4().hex[:4].upper()}",
                patient_id=fresh_patient_id,
                vcf_filename="completed.vcf",
                analysis_status="completed",
                total_variants=1,
                high_priority_count=1,
                lab_id=self.lab_empty_id,
                user_id=self.empty_user_id,
            )
            db.add(c_comp)
            db.commit()

        # Re-query stats
        res_populated = self.client.get("/api/cases/stats", headers={"Authorization": f"Bearer {self.token_empty}"})
        self.assertEqual(res_populated.status_code, 200)
        data_pop = res_populated.json()

        self.assertEqual(data_pop["total_patients"], 1)
        self.assertEqual(data_pop["total_vcf"], 1)
        # CRITICAL: Failed case is NOT counted as completed
        self.assertEqual(data_pop["analyses_completed"], 1)
        self.assertEqual(data_pop["total_cases"], 2)  # 1 completed + 1 failed
        self.assertEqual(data_pop["reports_generated"], 0)
        # Dynamic disease distribution populated from completed case
        self.assertTrue(len(data_pop["disease_distribution"]) > 0)
        self.assertEqual(data_pop["disease_distribution"][0]["name"], "Cardiovascular")

    def test_07_rbac_and_tenancy_isolation_in_activity_logs(self):
        """Role-based access control and multi-tenant isolation on /api/activity-logs."""
        # 1. Admin queries logs -> Sees all activities in Lab 1
        res_admin = self.client.get("/api/activity-logs", headers={"Authorization": f"Bearer {self.token_admin1}"})
        self.assertEqual(res_admin.status_code, 200)
        admin_data = res_admin.json()
        self.assertTrue(admin_data["success"])
        # All returned activities must belong to Lab 1
        for act in admin_data["logs"]:
            self.assertEqual(act["lab_id"], self.lab1_id)

        # 2. Non-admin Technician queries logs -> Sees ONLY their own activities
        # First let technician perform a client action
        self.client.post(
            "/api/activity-logs/record",
            headers={"Authorization": f"Bearer {self.token_tech1}"},
            json={
                "action_type": ActionType.PATIENT_RECORD_ACCESSED,
                "entity_type": "PATIENT",
                "entity_id": "PAT-001",
            },
        )
        res_tech = self.client.get("/api/activity-logs", headers={"Authorization": f"Bearer {self.token_tech1}"})
        self.assertEqual(res_tech.status_code, 200)
        tech_data = res_tech.json()
        for act in tech_data["logs"]:
            self.assertEqual(act["user_id"], self.tech1_id)

        # 3. Lab 2 Admin queries logs -> Must NOT see any activity from Lab 1
        res_lab2 = self.client.get("/api/activity-logs", headers={"Authorization": f"Bearer {self.token_admin2}"})
        self.assertEqual(res_lab2.status_code, 200)
        lab2_data = res_lab2.json()
        for act in lab2_data["logs"]:
            self.assertEqual(act["lab_id"], self.lab2_id)
            self.assertNotEqual(act["lab_id"], self.lab1_id)

    def test_08_sensitive_metadata_sanitization(self):
        """Passwords, tokens, credentials, and raw DNA sequences must be stripped from activity logs."""
        raw_meta = {
            "normal_key": "clinical_summary_note",
            "password": "super_secret_password",
            "token": "eyJh...jwt_token_sample",
            "access_token": "secret_bearer_12345",
            "raw_sequence": "ATCGATCGATCGATCGATCGATCG",
            "nested": {
                "safe_info": 42,
                "api_key": "key_private_9999",
            },
            "long_text": "A" * 600,
        }

        cleaned = sanitize_metadata(raw_meta)

        self.assertIn("normal_key", cleaned)
        self.assertNotIn("password", cleaned)
        self.assertNotIn("token", cleaned)
        self.assertNotIn("access_token", cleaned)
        self.assertNotIn("raw_sequence", cleaned)
        self.assertIn("nested", cleaned)
        self.assertIn("safe_info", cleaned["nested"])
        self.assertNotIn("api_key", cleaned["nested"])
        self.assertTrue(len(cleaned["long_text"]) <= 300)
        self.assertIn("... [truncated]", cleaned["long_text"])

    def test_09_retry_deduplication_via_idempotency_key(self):
        """Idempotent retry submissions within the retry window must not create duplicate activity rows."""
        idemp_key = f"IDEMP-{uuid.uuid4().hex}"

        log1 = log_activity(
            action_type=ActionType.VCF_FILE_DOWNLOADED,
            user_id=self.admin1_id,
            lab_id=self.lab1_id,
            idempotency_key=idemp_key,
            metadata={"file": "test_genome.vcf"},
        )
        self.assertIsNotNone(log1)

        # Repeated call with same idempotency key
        log2 = log_activity(
            action_type=ActionType.VCF_FILE_DOWNLOADED,
            user_id=self.admin1_id,
            lab_id=self.lab1_id,
            idempotency_key=idemp_key,
            metadata={"file": "test_genome.vcf"},
        )
        self.assertIsNotNone(log2)

        # Both calls must resolve to the identical ActivityLog record
        self.assertEqual(log1.activity_id, log2.activity_id)

        with SessionLocal() as db:
            count = (
                db.query(ActivityLog)
                .filter(ActivityLog.metadata_json.contains(idemp_key))
                .count()
            )
            self.assertEqual(count, 1)

    def test_10_variant_analysis_summary_and_vcf_overview(self):
        """Dashboard /api/cases/stats must supply verified VCF overview and variant analysis summary metrics."""
        # 1. Fresh empty laboratory check with isolated clean lab
        clean_code = f"LAB-CLEAN-{uuid.uuid4().hex[:6].upper()}"
        with SessionLocal() as db:
            lab_clean = Laboratory(
                lab_code=clean_code,
                laboratory_name="Clean Fresh Test Lab",
                registration_number=f"REG-{clean_code}",
                email=f"{clean_code.lower()}@genomeai.lab",
            )
            db.add(lab_clean)
            db.commit()
            db.refresh(lab_clean)

            u_clean = User(
                email=f"admin.{clean_code.lower()}@genomeai.lab",
                password_hash="fakehash",
                full_name="Dr. Clean Admin",
                role="Administrator",
                lab_id=lab_clean.lab_id,
            )
            db.add(u_clean)
            db.commit()
            db.refresh(u_clean)

            from backend.services.auth_service import create_access_token
            token_clean = create_access_token({"sub": str(u_clean.user_id), "email": u_clean.email, "lab_id": lab_clean.lab_id, "role": "Administrator"})

        res_empty = self.client.get("/api/cases/stats", headers={"Authorization": f"Bearer {token_clean}"})
        self.assertEqual(res_empty.status_code, 200)
        d_empty = res_empty.json()

        self.assertEqual(d_empty.get("vcf_files_uploaded"), 0)
        self.assertEqual(d_empty.get("vcf_files_validated"), 0)
        self.assertEqual(d_empty.get("vcf_files_failed"), 0)
        self.assertEqual(d_empty.get("total_variants_parsed"), 0)
        v_sum_empty = d_empty.get("variant_analysis_summary")
        self.assertIsNotNone(v_sum_empty)
        self.assertEqual(v_sum_empty.get("total_parsed_variants"), 0)
        self.assertEqual(v_sum_empty.get("variants_validated_grch38"), 0)
        self.assertEqual(v_sum_empty.get("ref_mismatch_records"), 0)

        # 2. Add sample VCF file, VCF case, and CaseVariant to isolated lab_clean
        case_id = f"CASE-TST-{uuid.uuid4().hex[:6].upper()}"
        file_id = f"FILE-TST-{uuid.uuid4().hex[:6].upper()}"
        with SessionLocal() as db:
            gf = GenomicFile(
                file_id=file_id,
                case_id=case_id,
                original_filename="test_variant_overview.vcf",
                file_storage_path="/data/test.vcf",
                file_hash_sha256=uuid.uuid4().hex * 2,
                file_size_bytes=512,
                validation_status="VALID",
                reference_assembly="GRCh38",
                lab_id=lab_clean.lab_id,
                user_id=u_clean.user_id,
            )
            db.add(gf)

            c = VCFCase(
                case_id=case_id,
                patient_id=f"PAT-TST-{uuid.uuid4().hex[:4].upper()}",
                vcf_filename="test_variant_overview.vcf",
                validation_status="VALID",
                analysis_status="completed",
                total_variants=2,
                lab_id=lab_clean.lab_id,
                user_id=u_clean.user_id,
            )
            db.add(c)

            cv1 = CaseVariant(
                variant_key=f"chr17:43044295:CT>C",
                case_id=case_id,
                file_id=file_id,
                chromosome="chr17",
                position=43044295,
                ref="CT",
                alt="C",
                gene="BRCA1",
                clinical_significance="Pathogenic",
                priority_tier="HIGH_PRIORITY",
                annotation_json=json.dumps({"reference_status": "MATCH"}),
            )
            cv2 = CaseVariant(
                variant_key=f"chr19:11112833:G>A",
                case_id=case_id,
                file_id=file_id,
                chromosome="chr19",
                position=11112833,
                ref="G",
                alt="A",
                gene="LDLR",
                clinical_significance="Uncertain",
                priority_tier="REVIEW_UNCERTAIN",
                annotation_json=json.dumps({"reference_status": "MISMATCH"}),
            )
            db.add_all([cv1, cv2])
            db.commit()

        # Re-query stats for isolated lab_clean
        res_lab1 = self.client.get("/api/cases/stats", headers={"Authorization": f"Bearer {token_clean}"})
        self.assertEqual(res_lab1.status_code, 200)
        d_lab1 = res_lab1.json()

        self.assertTrue(d_lab1["success"])
        self.assertGreaterEqual(d_lab1["vcf_files_uploaded"], 1)
        self.assertGreaterEqual(d_lab1["vcf_files_validated"], 1)
        self.assertEqual(d_lab1["vcf_files_failed"], 0)
        self.assertGreaterEqual(d_lab1["total_variants_parsed"], 2)

        v_sum = d_lab1.get("variant_analysis_summary")
        self.assertIsNotNone(v_sum)
        self.assertGreaterEqual(v_sum["total_parsed_variants"], 2)
        self.assertGreaterEqual(v_sum["variants_validated_grch38"], 1)
        self.assertGreaterEqual(v_sum["ref_mismatch_records"], 1)
        self.assertGreaterEqual(v_sum["variants_with_annotations"], 2)

        chart_data = v_sum.get("chart_data", [])
        categories = [item["category"] for item in chart_data]
        self.assertIn("GRCh38 Concordant", categories)
        self.assertIn("REF-Mismatch", categories)
        self.assertIn("Gene Identified", categories)
        self.assertIn("ClinVar Annotated", categories)
        self.assertIn("Awaiting Annotation", categories)

        # Model Info specifications
        model_info = d_lab1.get("model_info")
        self.assertIsNotNone(model_info)
        self.assertEqual(model_info.get("input_length_bp"), 201)
        self.assertEqual(model_info.get("num_classes"), 10)
        self.assertEqual(len(model_info.get("classes")), 10)
        self.assertEqual(model_info.get("test_accuracy"), 84.79)
        self.assertEqual(model_info.get("weighted_f1"), 83.26)
        self.assertEqual(model_info.get("inference_time_ms"), 9.5)
        self.assertEqual(model_info.get("test_samples"), 2998)
        self.assertIn("Exploratory", model_info.get("disclaimer", ""))


if __name__ == "__main__":
    unittest.main()

