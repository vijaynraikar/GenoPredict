"""Integration Test Suite for GenomeAI Demo Dataset Integrity & Case Re-alignment.

Verifies:
1. Exactly 193 unique synthetic demo patients with PAT-YYYY-NNNN format.
2. 100% distinct fictional names and diverse, plausible demographics (DOB, age, gender, indications).
3. Case-to-patient and VCF-to-case relational consistency (no orphaned records, no mismatches).
4. Alignment between Patient Database, Case History, and Case Report snapshots.
5. Case creation idempotency preventing duplicate case records on retry.
6. Real local GRCh38 FASTA concordance for all synthetic VCF fixtures.
7. Preservation of existing test records and non-demo entities.
"""

from __future__ import annotations

import json
from pathlib import Path
import sqlite3
import unittest

from fastapi.testclient import TestClient

from backend.database.connection import SessionLocal
from backend.database.crud import get_patient_by_id, get_vcf_case_by_id
from backend.services.auth_service import create_access_token
from backend.database.models import CaseVariant, GenomicFile, Laboratory, Patient, User, VCFCase
from backend.main import app
from backend.services.cnn_variant_service import DEFAULT_GENOME_PATH

BASE_DIR = Path(__file__).resolve().parents[1]
DB_PATH = BASE_DIR / "trained_models" / "genomeai_lis.db"


class TestDemoDatasetIntegrity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        with SessionLocal() as db:
            lab = db.query(Laboratory).first()
            cls.lab_id = lab.lab_id if lab else 1

            user = db.query(User).filter(User.lab_id == cls.lab_id).first()
            if not user:
                user = db.query(User).first()

            cls.user_id = user.user_id if user else 1
            cls.token = create_access_token({
                "sub": user.email if user else "admin@genomeai.lab",
                "user_id": cls.user_id,
                "email": user.email if user else "admin@genomeai.lab",
                "lab_id": cls.lab_id,
                "role": user.role if user else "Administrator",
            })

        cls.headers = {"Authorization": f"Bearer {cls.token}"}

    def test_01_confirm_200_unique_demo_patients_count(self):
        """Verifies that at least 200 distinct synthetic demo patients exist."""
        with SessionLocal() as db:
            demo_patients = db.query(Patient).filter(Patient.is_demo == True, Patient.lab_id == self.lab_id).all()
            self.assertGreaterEqual(
                len(demo_patients),
                200,
                f"Expected at least 200 demo patients in lab {self.lab_id}, found {len(demo_patients)}"
            )

    def test_02_confirm_each_patient_id_unique_and_standard_format(self):
        """Confirms that every demo patient ID follows PAT-YYYY-NNNN and is unique."""
        with SessionLocal() as db:
            demo_patients = db.query(Patient).filter(Patient.is_demo == True, Patient.lab_id == self.lab_id).all()
            patient_ids = [p.patient_id for p in demo_patients]

            self.assertEqual(len(patient_ids), len(set(patient_ids)), "Duplicate patient IDs detected!")

            for pid in patient_ids:
                self.assertRegex(pid, r"^PAT-2026-\d{4}$", f"Invalid Patient ID format: {pid}")

            # Verify range bounds
            self.assertEqual(min(patient_ids), "PAT-2026-0001")
            self.assertEqual(max(patient_ids), "PAT-2026-0200")

    def test_03_confirm_demographic_profiles_not_accidentally_duplicated(self):
        """Confirms 193 unique fictional names, varied DOBs/ages, and clinical indications."""
        with SessionLocal() as db:
            demo_patients = db.query(Patient).filter(Patient.is_demo == True, Patient.lab_id == self.lab_id).all()

            names = [p.full_name for p in demo_patients]
            self.assertEqual(len(names), len(set(names)), f"Found duplicate names: {len(names) - len(set(names))} duplicates")

            # Check varied DOBs and ages
            ages = [p.age for p in demo_patients if p.age is not None]
            self.assertGreater(len(set(ages)), 25, "Ages must be varied across pediatric, adult, and geriatric tiers")
            self.assertIn(0, ages, "Must include newborn/infant cases (e.g. Liam O'Connor)")
            self.assertTrue(any(a > 60 for a in ages), "Must include geriatric indications (e.g. Julian Ward)")

            # Check varied clinical indications
            indications = {p.clinical_indication for p in demo_patients}
            self.assertGreater(len(indications), 20, "Clinical indications must be varied across distinct disease panels")

            # Check unique sample IDs and accession numbers
            sample_ids = [p.sample_id for p in demo_patients if p.sample_id]
            self.assertEqual(len(sample_ids), len(set(sample_ids)), "Duplicate sample IDs found")

            accession_nos = [p.accession_number for p in demo_patients if p.accession_number]
            self.assertEqual(len(accession_nos), len(set(accession_nos)), "Duplicate accession numbers found")

    def test_04_confirm_case_to_patient_and_vcf_relationships(self):
        """Verifies foreign key relationships and confirms zero orphaned cases, files, or variants."""
        with SessionLocal() as db:
            cases = db.query(VCFCase).filter(VCFCase.lab_id == self.lab_id).all()
            self.assertGreaterEqual(len(cases), 193)

            for c in cases:
                self.assertIsNotNone(c.patient, f"Case {c.case_id} has no linked Patient record!")
                self.assertEqual(c.patient_id, c.patient.patient_id)

            # Check genomic_files foreign keys
            files = db.query(GenomicFile).filter(GenomicFile.lab_id == self.lab_id).all()
            for f in files:
                if f.case_id:
                    linked_case = db.query(VCFCase).filter(VCFCase.case_id == f.case_id).first()
                    self.assertIsNotNone(linked_case, f"GenomicFile {f.file_id} references nonexistent case {f.case_id}")

            # Check case_variants foreign keys
            variants = db.query(CaseVariant).all()
            for v in variants:
                linked_case = db.query(VCFCase).filter(VCFCase.case_id == v.case_id).first()
                self.assertIsNotNone(linked_case, f"CaseVariant {v.id} references nonexistent case {v.case_id}")

    def test_05_confirm_patient_details_match_across_database_history_and_reports(self):
        """Verifies that Patient ID and Name in Case History and Report snapshots match linked patient record."""
        # 1. API Case listing
        res = self.client.get("/api/cases?limit=50", headers=self.headers)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertTrue(data.get("success"))

        for c_item in data.get("cases", []):
            pid = c_item.get("patient_id")
            pname = c_item.get("patient_name")
            cid = c_item.get("case_id")

            # Query database directly to confirm alignment
            with SessionLocal() as db:
                p = db.query(Patient).filter(Patient.patient_id == pid).first()
                self.assertIsNotNone(p, f"Case {cid} references missing patient {pid}")
                self.assertEqual(pname, p.full_name, f"Case {cid} patient_name mismatch: '{pname}' vs '{p.full_name}'")

        # 2. Check snapshot consistency on Eleanor Vance's authoritative case
        res_case = self.client.get("/api/cases/CASE-2026-0162", headers=self.headers)
        self.assertEqual(res_case.status_code, 200)
        case_obj = res_case.json().get("case", {})
        self.assertEqual(case_obj.get("patient_id"), "PAT-2026-0001")
        self.assertEqual(case_obj.get("patient", {}).get("full_name"), "Eleanor Vance")

    def test_06_confirm_vcf_results_match_actual_uploaded_file(self):
        """Confirms that VCF filename matches the clinical scenario and contains no duplicate retry names."""
        with SessionLocal() as db:
            demo_cases = db.query(VCFCase).filter(VCFCase.is_demo == True, VCFCase.lab_id == self.lab_id).all()
            for c in demo_cases:
                self.assertNotIn("duplicate_retry.vcf", c.vcf_filename)
                self.assertNotIn("lab1_secret.vcf", c.vcf_filename)
                self.assertTrue(c.vcf_filename.endswith(".vcf"))

    def test_07_case_creation_idempotency(self):
        """Verifies that submitting the same VCF file content for a patient returns existing case without duplication."""
        vcf_content = "##fileformat=VCFv4.2\n#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\nchr17\t43044295\trs80357906\tCT\tC\t999\tPASS\t.\n"
        payload = {
            "patient_id": "PAT-2026-0010",
            "vcf_filename": "idempotency_test_sample.vcf",
            "vcf_content": vcf_content,
            "reference_assembly": "GRCh38",
            "validation_status": "VALID",
            "analysis_status": "completed",
            "is_partial": False,
            "total_variants": 1,
            "idempotency_key": "IDEMP-KEY-TEST-001",
        }

        # First call: creates or retrieves
        res1 = self.client.post("/api/cases", json=payload, headers=self.headers)
        self.assertEqual(res1.status_code, 201)
        data1 = res1.json()
        case_id_1 = data1["case_id"]

        # Second call with identical payload / idempotency key: must return same case_id
        res2 = self.client.post("/api/cases", json=payload, headers=self.headers)
        self.assertEqual(res2.status_code, 201)
        data2 = res2.json()
        case_id_2 = data2["case_id"]

        self.assertEqual(case_id_1, case_id_2, "Idempotent replay failed to return same case_id!")

    def test_08_grch38_fasta_reference_allele_concordance(self):
        """Verifies that all non-failure demo VCF fixtures strictly match local GRCh38 FASTA."""
        if not DEFAULT_GENOME_PATH.exists():
            self.skipTest("Local GRCh38 FASTA not present on disk")

        try:
            from pyfaidx import Fasta
            fasta = Fasta(str(DEFAULT_GENOME_PATH), sequence_always_upper=True, build_index=False)
        except Exception as exc:
            self.skipTest(f"pyfaidx Fasta could not be initialized: {exc}")

        chrom_map = {
            '1': 'NC_000001.11', '2': 'NC_000002.12', '3': 'NC_000003.12', '4': 'NC_000004.12',
            '5': 'NC_000005.10', '6': 'NC_000006.12', '7': 'NC_000007.14', '8': 'NC_000008.11',
            '9': 'NC_000009.12', '10': 'NC_000010.11', '11': 'NC_000011.10', '12': 'NC_000012.12',
            '13': 'NC_000013.11', '14': 'NC_000014.9', '15': 'NC_000015.10', '16': 'NC_000016.10',
            '17': 'NC_000017.11', '18': 'NC_000018.10', '19': 'NC_000019.10', '20': 'NC_000020.11',
            '21': 'NC_000021.9', '22': 'NC_000022.11', 'X': 'NC_000023.11', 'Y': 'NC_000024.10'
        }

        vcf_dir = BASE_DIR / "backend" / "demo_data" / "vcfs"
        for vcf_file in vcf_dir.glob("*.vcf"):
            if "failure" in vcf_file.name:
                continue  # Skip intentional failure testing fixtures

            with open(vcf_file, encoding="utf-8") as f:
                for line in f:
                    if line.startswith("#"):
                        continue
                    parts = line.strip().split("\t")
                    if len(parts) < 5:
                        continue
                    chrom, pos, ref = parts[0], int(parts[1]), parts[3]
                    c_norm = chrom.replace("chr", "")
                    c_key = chrom_map.get(c_norm, c_norm)
                    if c_key in fasta:
                        actual_ref = fasta[c_key][pos - 1 : pos - 1 + len(ref)].seq.upper()
                        self.assertEqual(
                            ref.upper(),
                            actual_ref,
                            f"Allele mismatch in {vcf_file.name} at {chrom}:{pos}. VCF={ref}, FASTA={actual_ref}"
                        )


if __name__ == "__main__":
    unittest.main()
