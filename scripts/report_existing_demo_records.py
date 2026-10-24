"""Audit and Report Existing Demo & Test Records in GenomeAI Database.

Identifies:
- Fictional patient records (PAT-2026-0001 through PAT-2026-0008, PAT-001, PAT-003, PAT-TEST-*)
- Fictional and test VCF case records
- Associated test genomic files and variants

This script is purely diagnostic and does NOT delete any records.
"""

from __future__ import annotations

import json
from pathlib import Path
import sqlite3
import sys

BASE_DIR = Path(__file__).resolve().parents[1]
DB_PATH = BASE_DIR / "trained_models" / "genomeai_lis.db"

FICTIONAL_PATIENT_IDS = {
    "PAT-2026-0001",
    "PAT-2026-0002",
    "PAT-2026-0003",
    "PAT-2026-0004",
    "PAT-2026-0005",
    "PAT-2026-0006",
    "PAT-2026-0007",
    "PAT-2026-0008",
    "PAT-001",
    "PAT-003",
    "PAT-TEST-NODEMO",
}

TEST_VCF_PATTERNS = {
    "partial_run.vcf",
    "duplicate_retry.vcf",
    "lab1_secret.vcf",
    "original_snapshot.vcf",
    "brca1_test.vcf",
    "demo_familial_hypercholesterolemia.vcf",
    "demo_hereditary_cancer.vcf",
    "patient1.vcf",
    "patient3.vcf",
}


def audit_existing_records():
    if not DB_PATH.exists():
        print(f"Database file not found at: {DB_PATH}")
        return

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    print("============================================================")
    print("      GENOMEAI EXISTING DATABASE & DEMO/TEST AUDIT REPORT   ")
    print("============================================================")
    print(f"Database: {DB_PATH}")

    # 1. Total counts
    tables = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
    print("\nCurrent Database Table Counts:")
    for t in tables:
        count = c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        print(f"  - {t:<20}: {count:>6} rows")

    # 2. Patients Audit
    all_patients = c.execute("SELECT patient_id, full_name, clinical_indication, created_at FROM patients").fetchall()
    demo_patients = []
    other_patients = []
    for p in all_patients:
        pid, name, ind, created = p
        if pid in FICTIONAL_PATIENT_IDS or pid.startswith("PAT-TEST"):
            demo_patients.append(p)
        else:
            other_patients.append(p)

    print(f"\nPatients Audit ({len(all_patients)} total):")
    print(f"  • Identified Demo/Test Patients : {len(demo_patients)}")
    for pid, name, ind, created in demo_patients:
        print(f"      [{pid}] {name} ({ind})")
    print(f"  • User/Production Patients     : {len(other_patients)}")
    for pid, name, ind, created in other_patients:
        print(f"      [{pid}] {name} ({ind})")

    # 3. Cases Audit
    all_cases = c.execute("SELECT case_id, patient_id, vcf_filename, analysis_status, created_at FROM vcf_cases").fetchall()
    demo_cases = []
    other_cases = []
    for cs in all_cases:
        cid, pid, fn, status, created = cs
        if pid in FICTIONAL_PATIENT_IDS or fn in TEST_VCF_PATTERNS or "test" in (fn or "").lower() or "demo" in (fn or "").lower():
            demo_cases.append(cs)
        else:
            other_cases.append(cs)

    print(f"\nCases Audit ({len(all_cases)} total):")
    print(f"  • Identified Demo/Test Cases   : {len(demo_cases)}")
    print(f"  • User/Production Cases        : {len(other_cases)}")

    # 4. Genomic Files Audit
    all_files = c.execute("SELECT file_id, case_id, original_filename, validation_status, is_orphaned FROM genomic_files").fetchall()
    demo_files = [f for f in all_files if f[2] in TEST_VCF_PATTERNS or "test" in (f[2] or "").lower() or "demo" in (f[2] or "").lower()]
    print(f"\nGenomic Files Audit ({len(all_files)} total):")
    print(f"  • Identified Demo/Test Files   : {len(demo_files)}")
    print(f"  • Other Genomic Files          : {len(all_files) - len(demo_files)}")

    print("\n[NOTE] As per requirements, existing records are preserved and NOT automatically deleted.")
    print("============================================================\n")


if __name__ == "__main__":
    audit_existing_records()
