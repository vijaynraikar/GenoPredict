"""Audit and Explicit Migration Utility for Patient IDs in GenomeAI.

Standard Patient ID Format: PAT-YYYY-NNNN
Example: PAT-2026-0001, PAT-2026-0002

Requirements:
- Check all existing patient records and identify any IDs that do not follow the required format.
- Handle these safely without breaking existing case relationships.
- Do not reset the database, delete records, or modify existing IDs without an explicit migration plan.
- Default mode is read-only audit (--audit / --dry-run).
- Applying changes requires explicit flag (--apply) with atomic transaction and backup.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
import sys
from typing import Dict, List, Tuple

# Add repository root to path
REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.database.connection import SessionLocal, is_sqlite, DB_DIR
from backend.database.models import ActivityLog, CaseVariant, GenomicFile, Patient, VCFCase

PATIENT_ID_REGEX = re.compile(r"^PAT-(\d{4})-(\d{4})$")


def audit_patient_records(db) -> Tuple[List[Dict], List[Dict]]:
    """Audits all patient records in the database, separating standard from non-standard IDs."""
    patients = db.query(Patient).order_by(Patient.id.asc()).all()

    standard = []
    non_standard = []

    for p in patients:
        cases_count = db.query(VCFCase).filter(VCFCase.patient_id == p.patient_id).count()
        files_count = db.query(GenomicFile).filter(GenomicFile.patient_id == p.patient_id).count()
        variants_count = db.query(CaseVariant).filter(CaseVariant.patient_id == p.patient_id).count()
        logs_count = db.query(ActivityLog).filter(ActivityLog.patient_id == p.patient_id).count()

        record = {
            "id": p.id,
            "patient_id": p.patient_id,
            "full_name": p.full_name,
            "lab_id": p.lab_id,
            "created_at": p.created_at.isoformat() if p.created_at else None,
            "cases_count": cases_count,
            "files_count": files_count,
            "variants_count": variants_count,
            "logs_count": logs_count,
        }

        if PATIENT_ID_REGEX.match(p.patient_id):
            standard.append(record)
        else:
            non_standard.append(record)

    return standard, non_standard


def generate_migration_plan(db, non_standard_patients: List[Dict]) -> List[Dict]:
    """Builds a deterministic, collision-free migration plan for non-standard patient IDs.
    
    Generates target IDs following PAT-YYYY-NNNN based on patient creation year and sequential ordering.
    """
    plan = []
    existing_ids = {p.patient_id for p in db.query(Patient.patient_id).all()}

    # Calculate max sequence for each year
    max_seq_by_year: Dict[int, int] = {}
    for pid in existing_ids:
        m = PATIENT_ID_REGEX.match(pid)
        if m:
            yr = int(m.group(1))
            seq = int(m.group(2))
            if seq > max_seq_by_year.get(yr, 0):
                max_seq_by_year[yr] = seq

    current_year = datetime.now(timezone.utc).year

    for item in non_standard_patients:
        orig_id = item["patient_id"]
        # Determine year from created_at or default to current year
        yr = current_year
        if item.get("created_at"):
            try:
                dt = datetime.fromisoformat(item["created_at"])
                yr = dt.year
            except Exception:
                yr = current_year

        # Increment next sequence for this year
        next_seq = max_seq_by_year.get(yr, 0) + 1
        target_id = f"PAT-{yr}-{next_seq:04d}"
        while target_id in existing_ids:
            next_seq += 1
            target_id = f"PAT-{yr}-{next_seq:04d}"

        existing_ids.add(target_id)
        max_seq_by_year[yr] = next_seq

        plan.append({
            "db_id": item["id"],
            "original_patient_id": orig_id,
            "proposed_patient_id": target_id,
            "full_name": item["full_name"],
            "lab_id": item["lab_id"],
            "cases_to_update": item["cases_count"],
            "files_to_update": item["files_count"],
            "variants_to_update": item["variants_count"],
            "logs_to_update": item["logs_count"],
        })

    return plan


def apply_migration(db, plan: List[Dict]) -> None:
    """Executes the migration plan atomically with cascade updates across all related tables."""
    print("\nExecuting atomic database migration...")
    
    # Backup SQLite DB if applicable
    if is_sqlite:
        sqlite_file = DB_DIR / "genomeai_lis.db"
        if sqlite_file.exists():
            backup_path = DB_DIR / f"genomeai_lis_pre_migration_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
            shutil.copy2(sqlite_file, backup_path)
            print(f"[BACKUP] SQLite database safely backed up to: {backup_path}")

    # Process each patient in plan
    try:
        # SQLite foreign key handling
        if is_sqlite:
            db.execute("PRAGMA foreign_keys = OFF;")

        for step in plan:
            orig = step["original_patient_id"]
            new_id = step["proposed_patient_id"]
            db_id = step["db_id"]

            print(f"  • Migrating: {orig} -> {new_id} ({step['full_name']})")

            # 1. Update Patient record
            p = db.query(Patient).filter(Patient.id == db_id).first()
            if p:
                p.patient_id = new_id

            # 2. Update VCF cases
            db.query(VCFCase).filter(VCFCase.patient_id == orig).update(
                {VCFCase.patient_id: new_id}, synchronize_session=False
            )

            # 3. Update Genomic files
            db.query(GenomicFile).filter(GenomicFile.patient_id == orig).update(
                {GenomicFile.patient_id: new_id}, synchronize_session=False
            )

            # 4. Update Case variants
            db.query(CaseVariant).filter(CaseVariant.patient_id == orig).update(
                {CaseVariant.patient_id: new_id}, synchronize_session=False
            )

            # 5. Update Activity logs
            db.query(ActivityLog).filter(ActivityLog.patient_id == orig).update(
                {ActivityLog.patient_id: new_id}, synchronize_session=False
            )
            db.query(ActivityLog).filter(
                ActivityLog.entity_type == "PATIENT", ActivityLog.entity_id == orig
            ).update({ActivityLog.entity_id: new_id}, synchronize_session=False)

        if is_sqlite:
            db.execute("PRAGMA foreign_keys = ON;")

        db.commit()
        print(f"\n[SUCCESS] Successfully migrated {len(plan)} patient records and all relational dependencies.")
    except Exception as err:
        db.rollback()
        print(f"\n[ERROR] Migration failed and was rolled back: {err}")
        raise


def print_audit_report(standard: List[Dict], non_standard: List[Dict], plan: List[Dict]):
    print("=" * 80)
    print("       GENOMEAI PATIENT ID STANDARDIZATION & RELATIONSHIP AUDIT")
    print("=" * 80)
    print(f"Total Patient Records: {len(standard) + len(non_standard)}")
    print(f"  - Standard Format (PAT-YYYY-NNNN): {len(standard)}")
    print(f"  - Non-Standard Format:             {len(non_standard)}")
    print("-" * 80)

    print("\n1. Standard Patient Records:")
    if standard:
        print(f"   {'Patient ID':<16} {'Full Name':<25} {'Cases':<6} {'Files':<6} {'Variants':<9} {'Created At'}")
        print("   " + "-" * 75)
        for s in standard:
            print(f"   {s['patient_id']:<16} {s['full_name'][:24]:<25} {s['cases_count']:<6} {s['files_count']:<6} {s['variants_count']:<9} {s['created_at'] or '—'}")
    else:
        print("   (None found)")

    print("\n2. Non-Standard Patient Records (Requiring Standardization Plan):")
    if non_standard:
        print(f"   {'Current ID':<18} {'Full Name':<23} {'Cases':<6} {'Files':<6} {'Variants':<9} {'Status'}")
        print("   " + "-" * 75)
        for ns in non_standard:
            print(f"   {ns['patient_id']:<18} {ns['full_name'][:22]:<23} {ns['cases_count']:<6} {ns['files_count']:<6} {ns['variants_count']:<9} Non-standard")
    else:
        print("   (All patient records already follow the standardized format)")

    if plan:
        print("\n3. Proposed Explicit Migration Plan (Safe Atomic Cascade):")
        print(f"   {'Current ID':<18} -> {'Target Standard ID':<18} {'Cases':<6} {'Files':<6} {'Full Name'}")
        print("   " + "-" * 75)
        for p in plan:
            print(f"   {p['original_patient_id']:<18} -> {p['proposed_patient_id']:<18} {p['cases_to_update']:<6} {p['files_to_update']:<6} {p['full_name']}")

    print("\n" + "=" * 80)
    print("MIGRATION POLICY NOTICE:")
    print("  Per GenomeAI system integrity policy, existing IDs are never modified or regenerated")
    print("  without an explicit migration plan. By default, this tool operates in read-only audit mode.")
    print("  To execute the migration plan with relational cascades, run with --apply flag.")
    print("=" * 80)


def main():
    parser = argparse.ArgumentParser(description="Audit and migrate GenomeAI Patient IDs to PAT-YYYY-NNNN format.")
    parser.add_argument("--audit", action="store_true", default=True, help="Run in read-only audit mode (default)")
    parser.add_argument("--dry-run", action="store_true", help="Synonym for read-only audit")
    parser.add_argument("--apply", action="store_true", help="Explicitly apply the migration plan to the database")
    parser.add_argument("--export-plan", type=str, default=None, help="Export the migration plan to a JSON file")

    args = parser.parse_args()

    db = SessionLocal()
    try:
        standard, non_standard = audit_patient_records(db)
        plan = generate_migration_plan(db, non_standard)

        print_audit_report(standard, non_standard, plan)

        if args.export_plan:
            plan_path = Path(args.export_plan)
            plan_path.parent.mkdir(parents=True, exist_ok=True)
            with open(plan_path, "w", encoding="utf-8") as f:
                json.dump({"audit_timestamp": datetime.now(timezone.utc).isoformat(), "standard_count": len(standard), "non_standard_count": len(non_standard), "plan": plan}, f, indent=2)
            print(f"\n[OK] Migration plan exported to: {plan_path}")

        if args.apply:
            if not non_standard:
                print("\nNo non-standard records found. Database is already fully standardized.")
                return
            confirm = input("\nAre you sure you want to apply this migration plan to the database? (type 'yes' to proceed): ")
            if confirm.strip().lower() == "yes":
                apply_migration(db, plan)
            else:
                print("Migration aborted by operator.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
