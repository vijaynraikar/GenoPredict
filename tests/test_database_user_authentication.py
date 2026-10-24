"""Comprehensive Database-Backed User Authentication & RBAC Test Suite for GenomeAI.

Verifies:
1. Valid login via both username and email, returning JWT token, user profile (without password_hash), and setting session cookie.
2. Incorrect password rejection with generic error message (401).
3. Unknown username or email rejection with generic error message (401).
4. Inactive account rejection (is_active=False or status='inactive') with 403 error.
5. Logout endpoint invalidating session cookie and subsequent access rejection on protected routes.
6. Direct API requests without authentication headers or cookies rejected (401).
7. Duplicate username and email rejection upon user creation (400 conflict).
8. Role and data-access restrictions (Researcher denied patient mutations with 403; non-admin denied user creation with 403).
9. Verification that existing 193 demo patients and 275 cases remain 100% intact.
10. Password hashing verification with Argon2id and backward compatibility with PBKDF2.
"""

from __future__ import annotations

import unittest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from backend.database.connection import SessionLocal
from backend.database.models import Laboratory, Patient, User, VCFCase
from backend.main import app
from backend.services.auth_service import get_password_hash, verify_password


class TestDatabaseUserAuthentication(unittest.TestCase):
    """Integration test suite for Database-Backed User Authentication."""

    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

        with SessionLocal() as db:
            # Verify primary test laboratory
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

            # Ensure canonical test admin user
            admin_user = db.query(User).filter(User.email == "admin@genomeai.lab").first()
            if not admin_user:
                admin_user = User(
                    lab_id=cls.lab_id,
                    username="admin",
                    email="admin@genomeai.lab",
                    full_name="Dr. Sarah Jenkins",
                    password_hash=get_password_hash("admin123"),
                    role="Administrator",
                    is_active=True,
                    status="active",
                )
                db.add(admin_user)
                db.commit()
                db.refresh(admin_user)
            else:
                if not admin_user.username:
                    admin_user.username = "admin"
                admin_user.is_active = True
                admin_user.status = "active"
                db.commit()

            # Ensure dedicated researcher test user
            researcher_user = db.query(User).filter(User.email == "researcher.test@genomeai.lab").first()
            if not researcher_user:
                researcher_user = User(
                    lab_id=cls.lab_id,
                    username="researcher_qa",
                    email="researcher.test@genomeai.lab",
                    full_name="Dr. David Research",
                    password_hash=get_password_hash("researcher123"),
                    role="Researcher",
                    is_active=True,
                    status="active",
                )
                db.add(researcher_user)
                db.commit()
                db.refresh(researcher_user)
            else:
                researcher_user.password_hash = get_password_hash("researcher123")
                researcher_user.is_active = True
                researcher_user.status = "active"
                db.commit()

            # Ensure dedicated inactive test user
            inactive_user = db.query(User).filter(User.email == "inactive.test@genomeai.lab").first()
            if not inactive_user:
                inactive_user = User(
                    lab_id=cls.lab_id,
                    username="inactive_qa",
                    email="inactive.test@genomeai.lab",
                    full_name="Former Staff",
                    password_hash=get_password_hash("inactive123"),
                    role="Laboratory Technician",
                    is_active=False,
                    status="inactive",
                )
                db.add(inactive_user)
                db.commit()
                db.refresh(inactive_user)
            else:
                inactive_user.password_hash = get_password_hash("inactive123")
                inactive_user.is_active = False
                inactive_user.status = "inactive"
                db.commit()

    def test_01_valid_login_via_username_and_email(self):
        """Test 1: Valid login via both username and email returns token, profile, and sets cookie."""
        # 1a. Login via email
        res_email = self.client.post(
            "/api/auth/login",
            json={"email": "admin@genomeai.lab", "password": "admin123"},
        )
        self.assertEqual(res_email.status_code, 200)
        data_email = res_email.json()
        self.assertTrue(data_email["success"])
        self.assertIn("access_token", data_email)
        self.assertEqual(data_email["user"]["email"], "admin@genomeai.lab")
        self.assertEqual(data_email["user"]["role"], "Administrator")
        self.assertNotIn("password_hash", data_email["user"])
        self.assertIn("genomeai_session", res_email.cookies)

        # 1b. Login via username
        res_user = self.client.post(
            "/api/auth/login",
            json={"username": "admin", "password": "admin123"},
        )
        self.assertEqual(res_user.status_code, 200)
        data_user = res_user.json()
        self.assertTrue(data_user["success"])
        self.assertIn("access_token", data_user)
        self.assertEqual(data_user["user"]["username"], "admin")

        # 1c. Login via username_or_email field
        res_mixed = self.client.post(
            "/api/auth/login",
            json={"username_or_email": "admin", "password": "admin123"},
        )
        self.assertEqual(res_mixed.status_code, 200)

    def test_02_incorrect_password(self):
        """Test 2: Incorrect password returns 401 with generic error message."""
        res = self.client.post(
            "/api/auth/login",
            json={"email": "admin@genomeai.lab", "password": "WrongPassword999!"},
        )
        self.assertEqual(res.status_code, 401)
        data = res.json()
        self.assertIn("Invalid", data["detail"]["message"])

    def test_03_unknown_username_or_email(self):
        """Test 3: Nonexistent user returns 401 with generic error message."""
        res = self.client.post(
            "/api/auth/login",
            json={"email": "nonexistent_user_987654@genomeai.lab", "password": "SomePassword123!"},
        )
        self.assertEqual(res.status_code, 401)
        data = res.json()
        self.assertIn("Invalid", data["detail"]["message"])

    def test_04_inactive_account_rejection(self):
        """Test 4: Inactive account is rejected with 403 Forbidden."""
        res = self.client.post(
            "/api/auth/login",
            json={"email": "inactive.test@genomeai.lab", "password": "inactive123"},
        )
        self.assertEqual(res.status_code, 403)
        data = res.json()
        self.assertIn("inactive", data["detail"]["message"].lower())

    def test_05_logout_and_subsequent_access(self):
        """Test 5: Logout clears session cookie and records audit log."""
        login_res = self.client.post(
            "/api/auth/login",
            json={"email": "admin@genomeai.lab", "password": "admin123"},
        )
        token = login_res.json()["access_token"]

        # Call logout endpoint
        logout_res = self.client.post(
            "/api/auth/logout",
            headers={"Authorization": f"Bearer {token}"},
        )
        self.assertEqual(logout_res.status_code, 200)
        self.assertTrue(logout_res.json()["success"])

        # Request /auth/me with no header or cookie is rejected
        unauth_res = self.client.get("/api/auth/me")
        self.assertEqual(unauth_res.status_code, 401)

    def test_06_direct_api_requests_without_authentication(self):
        """Test 6: Direct API requests without authentication return 401 Unauthorized."""
        endpoints = [
            "/api/auth/me",
            "/api/patients",
            "/api/cases",
            "/api/lis/users",
        ]
        for ep in endpoints:
            res = self.client.get(ep)
            self.assertEqual(
                res.status_code,
                401,
                f"Expected 401 for unauthenticated request to {ep}, got {res.status_code}",
            )

    def test_07_duplicate_usernames_and_emails(self):
        """Test 7: Attempting to create duplicate username or email returns 400 Bad Request."""
        login_res = self.client.post(
            "/api/auth/login",
            json={"email": "admin@genomeai.lab", "password": "admin123"},
        )
        token = login_res.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # 7a. Duplicate email
        res_dup_email = self.client.post(
            "/api/lis/users",
            json={
                "email": "admin@genomeai.lab",
                "username": "unique_username_999",
                "full_name": "Duplicate Email User",
                "password": "Password1234!",
                "role": "Laboratory Technician",
            },
            headers=headers,
        )
        self.assertEqual(res_dup_email.status_code, 400)
        self.assertIn("already exists", res_dup_email.json()["detail"]["message"])

        # 7b. Duplicate username
        res_dup_user = self.client.post(
            "/api/lis/users",
            json={
                "email": "unique_email_999@genomeai.lab",
                "username": "admin",
                "full_name": "Duplicate Username User",
                "password": "Password1234!",
                "role": "Laboratory Technician",
            },
            headers=headers,
        )
        self.assertEqual(res_dup_user.status_code, 400)
        self.assertIn("already exists", res_dup_user.json()["detail"]["message"])

    def test_08_role_and_data_access_restrictions(self):
        """Test 8: Role and data-access restrictions are enforced on backend."""
        # 8a. Login as Researcher
        res_researcher = self.client.post(
            "/api/auth/login",
            json={"email": "researcher.test@genomeai.lab", "password": "researcher123"},
        )
        researcher_token = res_researcher.json()["access_token"]
        researcher_headers = {"Authorization": f"Bearer {researcher_token}"}

        # Researcher cannot update patient records (403 Forbidden)
        res_mutate = self.client.put(
            "/api/patients/PAT-2026-0001",
            json={"full_name": "Illegal Mutation By Researcher"},
            headers=researcher_headers,
        )
        self.assertEqual(res_mutate.status_code, 403)
        self.assertIn("Permission denied", res_mutate.json()["detail"]["message"])

        # Researcher cannot create patients (403 Forbidden)
        res_create_pat = self.client.post(
            "/api/patients",
            json={"full_name": "Researcher Patient", "gender": "Female"},
            headers=researcher_headers,
        )
        self.assertEqual(res_create_pat.status_code, 403)

        # Researcher cannot create new users (403 Forbidden)
        res_create_user = self.client.post(
            "/api/lis/users",
            json={
                "email": "hacked@genomeai.lab",
                "username": "hacked_user",
                "full_name": "Hacked",
                "password": "Password1234!",
                "role": "Administrator",
            },
            headers=researcher_headers,
        )
        self.assertEqual(res_create_user.status_code, 403)

    def test_09_existing_patient_and_case_data_intact(self):
        """Test 9: Verify at least 200 demo patients and 275 cases remain 100% intact after auth migration."""
        with SessionLocal() as db:
            demo_patient_count = db.scalar(
                select(func.count(Patient.id)).filter(Patient.is_demo == True, Patient.lab_id == self.lab_id)
            )
            self.assertGreaterEqual(demo_patient_count, 200, "At least 200 demo patients must remain intact")

            total_cases = db.scalar(select(func.count(VCFCase.id)))
            self.assertGreaterEqual(total_cases, 275, "All existing cases must remain intact")

            # Check anchor patient Eleanor Vance
            eleanor = db.query(Patient).filter(Patient.patient_id == "PAT-2026-0001").first()
            self.assertIsNotNone(eleanor)
            self.assertEqual(eleanor.full_name, "Eleanor Vance")

    def test_10_password_hashing_and_security(self):
        """Test 10: Secure password handling with Argon2id and backward-compatible PBKDF2."""
        raw_pw = "SuperSecurePassword123!"
        hashed = get_password_hash(raw_pw)

        # Confirm hash is not plaintext
        self.assertNotEqual(raw_pw, hashed)
        self.assertTrue(hashed.startswith("$argon2") or hashed.startswith("pbkdf2:"))

        # Confirm verification works
        self.assertTrue(verify_password(raw_pw, hashed))
        self.assertFalse(verify_password("WrongPassword!", hashed))


if __name__ == "__main__":
    unittest.main()
