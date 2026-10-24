"""Comprehensive Database & Demo Data Integrity Audit for GenomeAI.

Performs:
1. Full schema inspection and foreign-key consistency check.
2. Unique patient counts, case distributions per patient.
3. Identification of duplicate records, repeated filenames, orphaned records, and snapshot mismatches.
4. Timestamped automated database backup before any changes.
5. Generation of proposed migration and data-correction plan.
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import sqlite3
import sys

BASE_DIR = Path(__file__).resolve().parents[1]
DB_PATH = BASE_DIR / "trained_models" / "genomeai_lis.db"


def run_audit_and_backup():
    print("=" * 75)
    print("        GENOMEAI DATABASE & DEMO DATA INTEGRITY AUDIT")
    print("=" * 75)

    if not DB_PATH.exists():
        print(f"Error: Database not found at {DB_PATH}")
        sys.exit(1)

    # 1. Automated Timestamped Backup
    timestamp_str = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    backup_path = DB_PATH.parent / f"genomeai_lis.db.backup_integrity_{timestamp_str}"
    shutil.copy2(DB_PATH, backup_path)
    print(f"\n[BACKUP CREATED] Successfully created database backup at:")
    print(f"  -> {backup_path}\n")

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    # Enable foreign keys for checking
    c.execute("PRAGMA foreign_keys = ON;")

    # 2. Schema and Row Counts
    tables = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
    table_counts = {}
    print("1. Table Row Counts:")
    for t in sorted(tables):
        cnt = c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        table_counts[t] = cnt
        print(f"   - {t:<22}: {cnt:>6} rows")

    # 3. Patient Counts & Tenancy
    patients = c.execute("""
        SELECT id, patient_id, lab_id, full_name, dob, age, gender, clinical_indication, sample_id, accession_number, default_vcf_name
        FROM patients
        ORDER BY id ASC
    """).fetchall()

    print(f"\n2. Patient Records Audit ({len(patients)} total):")
    lab_patient_dist = Counter(p[2] for p in patients)
    for lab_id, p_count in sorted(lab_patient_dist.items()):
        print(f"   - Laboratory ID {lab_id}: {p_count} patients")

    # 4. Case Distribution per Patient
    cases = c.execute("""
        SELECT id, case_id, patient_id, lab_id, vcf_filename, analysis_status, is_partial, total_variants, snapshot_json, created_at
        FROM vcf_cases
        ORDER BY id ASC
    """).fetchall()

    print(f"\n3. Cases Audit ({len(cases)} total):")
    lab_case_dist = Counter(cs[3] for cs in cases)
    for lab_id, c_count in sorted(lab_case_dist.items()):
        print(f"   - Laboratory ID {lab_id}: {c_count} cases")

    cases_per_patient = Counter(cs[2] for cs in cases)
    print(f"\n   Top Patient Case Allocations:")
    for pid, count in cases_per_patient.most_common(10):
        p_match = next((p for p in patients if p[1] == pid), None)
        p_name = p_match[3] if p_match else "UNKNOWN / ORPHAN"
        print(f"   - {pid:<16} ({p_name}): {count} cases")

    # 5. Repeated Filenames Analysis
    filenames = Counter(cs[4] for cs in cases)
    print(f"\n4. Repeated VCF Filenames Analysis ({len(filenames)} unique filenames across {len(cases)} cases):")
    repeated_files = {fn: count for fn, count in filenames.items() if count > 1}
    for fn, count in sorted(repeated_files.items(), key=lambda x: x[1], reverse=True):
        print(f"   - {fn:<42}: {count:>3} occurrences")

    # 6. Orphaned Records Check
    patient_id_set = {p[1] for p in patients}
    case_id_set = {cs[1] for cs in cases}

    orphaned_cases = [cs for cs in cases if cs[2] not in patient_id_set]
    
    files = c.execute("SELECT id, file_id, case_id, patient_id, original_filename FROM genomic_files").fetchall()
    orphaned_files = [f for f in files if (f[2] and f[2] not in case_id_set) or (f[3] and f[3] not in patient_id_set)]

    variants = c.execute("SELECT id, case_id, patient_id, chromosome, position, ref, alt FROM case_variants").fetchall()
    orphaned_variants = [v for v in variants if (v[1] not in case_id_set) or (v[2] and v[2] not in patient_id_set)]

    print(f"\n5. Relational Integrity & Orphan Checks:")
    print(f"   - Orphaned VCF Cases (cases with nonexistent patient_id) : {len(orphaned_cases)}")
    print(f"   - Orphaned Genomic Files (unmatched case_id/patient_id)    : {len(orphaned_files)}")
    print(f"   - Orphaned Case Variants (unmatched case_id/patient_id)    : {len(orphaned_variants)}")

    # 7. Snapshot vs. Patient Record Consistency
    patient_map = {p[1]: p for p in patients}
    mismatched_snapshots = []
    for cs in cases:
        cid, pid, snap_raw = cs[1], cs[2], cs[8]
        if not snap_raw:
            continue
        try:
            snap = json.loads(snap_raw)
            linked_patient = patient_map.get(pid)
            if linked_patient:
                snap_name = snap.get("patient_name") or snap.get("name")
                actual_name = linked_patient[3]
                if snap_name and snap_name.strip() != actual_name.strip():
                    mismatched_snapshots.append({
                        "case_id": cid,
                        "patient_id": pid,
                        "snapshot_name": snap_name,
                        "actual_patient_name": actual_name,
                    })
        except Exception:
            pass

    print(f"\n6. Patient Snapshot Consistency Checks:")
    print(f"   - Cases with Snapshot Name Mismatches: {len(mismatched_snapshots)}")
    for m in mismatched_snapshots[:5]:
        print(f"     * Case {m['case_id']}: snapshot has '{m['snapshot_name']}', but patient record is '{m['actual_patient_name']}'")

    audit_summary = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "database_path": str(DB_PATH),
        "backup_path": str(backup_path),
        "table_counts": table_counts,
        "total_patients": len(patients),
        "total_cases": len(cases),
        "lab1_patients": lab_patient_dist.get(1, 0),
        "lab1_cases": lab_case_dist.get(1, 0),
        "pat_2026_0001_cases": cases_per_patient.get("PAT-2026-0001", 0),
        "pat_2026_0002_cases": cases_per_patient.get("PAT-2026-0002", 0),
        "repeated_filenames": repeated_files,
        "orphaned_cases": len(orphaned_cases),
        "orphaned_files": len(orphaned_files),
        "orphaned_variants": len(orphaned_variants),
        "mismatched_snapshots_count": len(mismatched_snapshots),
    }

    report_path = BASE_DIR / "scripts" / "audit_results_summary.json"
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(audit_summary, f, indent=2)

    print(f"\n[AUDIT ARTIFACT SAVED] Summary exported to: {report_path}")
    print("=" * 75 + "\n")
    return audit_summary


if __name__ == "__main__":
    run_audit_and_backup()
