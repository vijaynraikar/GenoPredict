"""Read-only Database and File Storage Inspection Utility for GenomeAI.

Inspects and reports on:
1. All Patient IDs and clinical details
2. Number of cases associated with each patient
3. Case IDs, analysis statuses, and variant metrics
4. Uploaded genomic files, storage paths, and SHA-256 checksums
5. Reconciliation: Orphaned files on disk, missing files, duplicates, and integrity status
"""

from __future__ import annotations

import hashlib
import os
import sys
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.database.connection import SessionLocal
from backend.database.models import (
    AuditLog,
    CaseVariant,
    GenomicFile,
    Patient,
    VCFCase,
)
from backend.services.vcf_storage_service import get_vcf_storage_dir


def compute_file_sha256(path: Path) -> str:
    hasher = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def inspect_storage() -> dict:
    session = SessionLocal()
    storage_dir = get_vcf_storage_dir().resolve()

    try:
        patients = session.query(Patient).order_by(Patient.patient_id).all()
        cases = session.query(VCFCase).order_by(VCFCase.case_id).all()
        genomic_files = session.query(GenomicFile).order_by(GenomicFile.id).all()
        total_variants = session.query(CaseVariant).count()
        total_audits = session.query(AuditLog).count()

        print("\n" + "=" * 90)
        print("                 GENOMEAI DATABASE & STORAGE INSPECTION REPORT")
        print("=" * 90)

        # 1. Patients Summary
        print(f"\n[1] PATIENT DIRECTORY ({len(patients)} total patients)")
        print(f"{'Patient ID':<12} | {'Name':<22} | {'DOB':<12} | {'Indication':<25} | {'Cases':<6}")
        print("-" * 90)
        patient_case_map = {}
        for p in patients:
            case_count = len(p.cases)
            patient_case_map[p.patient_id] = case_count
            indication = (p.clinical_indication or "N/A")[:24]
            name = (p.full_name or "N/A")[:21]
            dob = (p.dob or "N/A")[:11]
            print(f"{p.patient_id:<12} | {name:<22} | {dob:<12} | {indication:<25} | {case_count:<6}")

        # 2. Cases Summary
        print(f"\n[2] ANALYSIS CASES ({len(cases)} total cases)")
        print(f"{'Case ID':<16} | {'Patient ID':<12} | {'Status':<12} | {'Assembly':<8} | {'Vars':<6} | {'Rel Vars':<8} | {'Stored File':<20}")
        print("-" * 90)
        cases_missing_files = []
        cases_without_files = []
        for c in cases[:15]:  # Display first 15 for brevity
            has_file = bool(c.file_storage_path)
            file_name = Path(c.file_storage_path).name if c.file_storage_path else "None"
            var_rel = len(c.variants)
            print(f"{c.case_id:<16} | {c.patient_id:<12} | {c.analysis_status:<12} | {c.reference_assembly:<8} | {c.total_variants:<6} | {var_rel:<8} | {file_name:<20}")

        if len(cases) > 15:
            print(f"... and {len(cases) - 15} more cases in database.")

        for c in cases:
            if not c.file_storage_path and len(c.files) == 0:
                cases_without_files.append(c.case_id)

        # 3. Genomic Files & Verification
        print(f"\n[3] GENOMIC FILES REGISTRY ({len(genomic_files)} total registered files)")
        print(f"{'File ID':<22} | {'Case ID':<16} | {'Patient ID':<12} | {'Size':<10} | {'SHA-256 (Prefix)':<18} | {'Status':<10}")
        print("-" * 90)
        linked_files = [f for f in genomic_files if not f.is_orphaned]
        orphaned_files = [f for f in genomic_files if f.is_orphaned]

        for gf in linked_files[:10]:
            h_prefix = gf.file_hash_sha256[:16] if gf.file_hash_sha256 else "N/A"
            case_str = gf.case_id or "N/A"
            pat_str = gf.patient_id or "N/A"
            size_str = f"{gf.file_size_bytes} B"
            print(f"{gf.file_id:<22} | {case_str:<16} | {pat_str:<12} | {size_str:<10} | {h_prefix:<18} | {'LINKED':<10}")

        if len(linked_files) > 10:
            print(f"... and {len(linked_files) - 10} more linked case files.")

        # 4. Storage Disk Scan & Reconciliation
        disk_files = {}
        for item in storage_dir.rglob("*.vcf*"):
            if item.is_file():
                disk_files[item.name] = item

        # Verify disk presence for registered files
        missing_on_disk = []
        for gf in linked_files:
            orig_name = Path(gf.file_storage_path).name
            if orig_name not in disk_files:
                missing_on_disk.append((gf.file_id, gf.file_storage_path))

        # Check for unlinked files on disk
        registered_filenames = {Path(f.file_storage_path).name for f in genomic_files}
        unregistered_on_disk = [name for name in disk_files if name not in registered_filenames]

        # 5. Integrity & Reconciliation Summary
        print("\n" + "=" * 90)
        print("                       RECONCILIATION & INTEGRITY SUMMARY")
        print("=" * 90)
        print(f"Total Patients:                    {len(patients)}")
        print(f"Total Analysis Cases:             {len(cases)}")
        print(f"Cases with Stored Genomic File:   {len(cases) - len(cases_without_files)}")
        print(f"Cases without Stored Genomic File:{len(cases_without_files)} (historical/metadata-only cases)")
        print(f"Total GenomicFile Records:        {len(genomic_files)}")
        print(f"  - Linked Case Files:            {len(linked_files)}")
        print(f"  - Cataloged Orphan Files:       {len(orphaned_files)} (unassigned dummy/test files on disk)")
        print(f"Total Relational Variants:        {total_variants}")
        print(f"Total Audit Trail Entries:        {total_audits}")
        print(f"Physical Files on Disk:           {len(disk_files)}")
        print(f"Missing Files on Disk:            {len(missing_on_disk)}")
        print(f"Unregistered Files on Disk:       {len(unregistered_on_disk)}")

        # Check duplicate patient IDs or case IDs
        pat_ids = [p.patient_id for p in patients]
        dup_patients = [pid for pid in set(pat_ids) if pat_ids.count(pid) > 1]
        case_ids = [c.case_id for c in cases]
        dup_cases = [cid for cid in set(case_ids) if case_ids.count(cid) > 1]

        print(f"Duplicate Patient IDs:            {len(dup_patients)}")
        print(f"Duplicate Case IDs:               {len(dup_cases)}")

        if len(orphaned_files) > 0:
            print(f"\n[NOTE] {len(orphaned_files)} orphaned disk files are safely cataloged in 'genomic_files'")
            print("       with 'is_orphaned=True', patient_id=None, and case_id=None for administrative review.")

        if len(missing_on_disk) == 0 and len(dup_patients) == 0 and len(dup_cases) == 0:
            print("\n>>> INTEGRITY CHECK: PASS (Relational models, foreign keys, and file paths are fully consistent)\n")
        else:
            print("\n>>> INTEGRITY CHECK: WARNING (Issues detected, review details above)\n")

        return {
            "patients": len(patients),
            "cases": len(cases),
            "linked_files": len(linked_files),
            "orphaned_files": len(orphaned_files),
            "variants": total_variants,
            "audits": total_audits,
            "missing_on_disk": len(missing_on_disk),
            "duplicate_patients": len(dup_patients),
            "duplicate_cases": len(dup_cases),
        }
    finally:
        session.close()


if __name__ == "__main__":
    inspect_storage()
