"""Safe, Idempotent Data Migration & Reconciliation Script for GenomeAI.

Transforms flat VCF file storage and JSON-blob analysis results into a fully
normalized relational structure:
1. Verifies/creates pre-migration database backup.
2. Creates tables: genomic_files, case_variants, audit_logs.
3. Organizes physical VCF files under case-specific directories (data/uploads/vcf/<case_id>/).
4. Populates 'genomic_files' with verified SHA-256 hashes, sizes, formats, and case/patient FKs.
5. Populates 'case_variants' from existing 'results_json' blobs linked to cases and files.
6. Catalogs orphaned files and unlinked cases without data loss.
7. Logs an audit record for the migration event.
8. Produces an explicit reconciliation report.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import logging
import os
from pathlib import Path
import shutil
import sys
from typing import Any, Dict, List, Optional, Tuple

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger("genomeai.migration")

BASE_DIR = Path(__file__).resolve().parents[2]
DB_PATH = BASE_DIR / "trained_models" / "genomeai_lis.db"
UPLOAD_DIR = BASE_DIR / "data" / "uploads" / "vcf"

sys.path.insert(0, str(BASE_DIR))

from backend.database.connection import Base, SessionLocal, engine
from backend.database.models import AuditLog, CaseVariant, GenomicFile, Laboratory, Patient, User, VCFCase


def backup_database() -> Path:
    """Creates a timestamped copy of the SQLite database before running migration."""
    if not DB_PATH.exists():
        raise FileNotFoundError(f"Database file not found at {DB_PATH}")

    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = DB_PATH.parent / f"{DB_PATH.name}.backup_{ts}"
    shutil.copy2(DB_PATH, backup_path)
    logger.info(f"Database backup created: {backup_path.name} ({backup_path.stat().st_size} bytes)")
    return backup_path


def compute_file_sha256(file_path: Path) -> str:
    """Computes SHA-256 hash of a file on disk."""
    hasher = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def detect_file_format(filename: str) -> str:
    """Detects format from file extension."""
    lower = filename.lower()
    if lower.endswith(".vcf.gz") or lower.endswith(".gz"):
        return "VCF.GZ"
    if lower.endswith(".vcf"):
        return "VCF"
    return "UNKNOWN"


def migrate_data() -> Dict[str, Any]:
    """Executes the complete relational migration and reconciliation."""
    logger.info("Starting GenomeAI Relational Data Migration...")

    # Step 1: Backup
    backup_path = backup_database()

    # Step 2: Ensure schema tables exist
    Base.metadata.create_all(bind=engine)
    logger.info("Verified database schema tables (genomic_files, case_variants, audit_logs).")

    stats = {
        "backup_path": str(backup_path),
        "total_cases_inspected": 0,
        "cases_with_files": 0,
        "cases_without_files": 0,
        "files_organized": 0,
        "genomic_file_records_created": 0,
        "genomic_file_records_existing": 0,
        "variants_extracted": 0,
        "orphaned_files_identified": 0,
        "orphaned_files_registered": 0,
        "unlinked_cases": [],
        "orphaned_files_list": [],
        "errors": [],
    }

    session = SessionLocal()
    try:
        # Get fallback lab & user
        first_lab = session.query(Laboratory).first()
        default_lab_id = first_lab.lab_id if first_lab else 1
        first_user = session.query(User).first()
        default_user_id = first_user.user_id if first_user else None

        # Step 3: Inspect files on disk
        disk_files: Dict[str, Path] = {}
        if UPLOAD_DIR.exists():
            for p in UPLOAD_DIR.glob("*"):
                if p.is_file():
                    disk_files[p.name] = p

        # Step 4: Process VCF cases
        cases = session.query(VCFCase).all()
        stats["total_cases_inspected"] = len(cases)

        matched_disk_filenames = set()

        for case in cases:
            file_record: Optional[GenomicFile] = None

            if case.file_storage_path:
                stats["cases_with_files"] += 1
                orig_filename_on_disk = Path(case.file_storage_path).name

                if orig_filename_on_disk in disk_files:
                    matched_disk_filenames.add(orig_filename_on_disk)
                    source_file_path = disk_files[orig_filename_on_disk]

                    # Organize into case subdirectory: data/uploads/vcf/<case_id>/<filename>
                    case_dir = UPLOAD_DIR / case.case_id
                    case_dir.mkdir(parents=True, exist_ok=True)
                    target_file_path = case_dir / orig_filename_on_disk

                    # Copy if not already in case directory
                    if not target_file_path.exists():
                        shutil.copy2(source_file_path, target_file_path)
                        stats["files_organized"] += 1

                    # Compute & verify checksum
                    computed_hash = compute_file_sha256(target_file_path)
                    file_size = target_file_path.stat().st_size
                    file_format = detect_file_format(case.vcf_filename or orig_filename_on_disk)

                    # Check if GenomicFile record already exists (idempotency)
                    existing_gf = session.query(GenomicFile).filter(
                        GenomicFile.case_id == case.case_id
                    ).first()

                    if not existing_gf:
                        file_record = GenomicFile(
                            file_id=f"FILE-{case.case_id}",
                            case_id=case.case_id,
                            patient_id=case.patient_id,
                            lab_id=case.lab_id or default_lab_id,
                            user_id=case.user_id or default_user_id,
                            original_filename=case.vcf_filename or orig_filename_on_disk,
                            file_storage_path=f"{case.case_id}/{orig_filename_on_disk}",
                            file_format=file_format,
                            file_size_bytes=file_size,
                            file_hash_sha256=computed_hash,
                            reference_assembly=case.reference_assembly or "GRCh38",
                            validation_status=case.validation_status or "VALID",
                            is_orphaned=False,
                            created_at=case.created_at,
                        )
                        session.add(file_record)
                        session.flush()
                        stats["genomic_file_records_created"] += 1
                    else:
                        file_record = existing_gf
                        stats["genomic_file_records_existing"] += 1
                else:
                    stats["errors"].append(f"Referenced file '{case.file_storage_path}' for case '{case.case_id}' missing from disk.")
            else:
                stats["cases_without_files"] += 1
                stats["unlinked_cases"].append({
                    "case_id": case.case_id,
                    "patient_id": case.patient_id,
                    "filename": case.vcf_filename,
                    "status": case.analysis_status,
                })

            # Step 5: Process Variants from results_json
            if case.results_json:
                try:
                    variants_data = json.loads(case.results_json)
                    if isinstance(variants_data, list):
                        # Check existing variants count for case
                        existing_var_count = session.query(CaseVariant).filter(
                            CaseVariant.case_id == case.case_id
                        ).count()

                        if existing_var_count == 0:
                            for idx, v in enumerate(variants_data):
                                if isinstance(v, dict):
                                    chrom = v.get("chromosome") or v.get("chrom")
                                    pos = v.get("position") or v.get("pos")
                                    ref = v.get("ref")
                                    alt = v.get("alt")
                                    gene = v.get("gene")
                                    var_name = v.get("variant") or v.get("variant_name") or v.get("id")

                                    # Unique key
                                    if chrom and pos and ref and alt:
                                        var_key = f"{chrom}:{pos}:{ref}:{alt}"
                                    elif gene and var_name:
                                        var_key = f"{case.case_id}:{gene}:{var_name}"
                                    else:
                                        var_key = f"{case.case_id}:VAR-{idx+1}"

                                    acmg_rules = v.get("acmg_rules")
                                    acmg_json = json.dumps(acmg_rules) if isinstance(acmg_rules, list) else None

                                    variant_row = CaseVariant(
                                        variant_key=var_key,
                                        case_id=case.case_id,
                                        file_id=file_record.id if file_record else None,
                                        patient_id=case.patient_id,
                                        chromosome=str(chrom) if chrom else None,
                                        position=int(pos) if pos is not None and str(pos).isdigit() else None,
                                        ref=str(ref) if ref else None,
                                        alt=str(alt) if alt else None,
                                        gene=str(gene) if gene else None,
                                        variant_name=str(var_name) if var_name else None,
                                        consequence=v.get("consequence"),
                                        zygosity=v.get("zygosity"),
                                        clinical_significance=v.get("clinical_significance"),
                                        clinvar_id=v.get("clinvar_id"),
                                        clinvar_stars=v.get("clinvar_stars"),
                                        priority_tier=v.get("priority_tier"),
                                        conflicting_evidence=bool(v.get("conflicting_evidence") or v.get("conflicts", False)),
                                        acmg_rules_json=acmg_json,
                                        evidence_json=json.dumps(v.get("evidence", [])) if "evidence" in v else None,
                                        annotation_json=json.dumps(v),
                                        created_at=case.created_at,
                                    )
                                    session.add(variant_row)
                                    stats["variants_extracted"] += 1
                except Exception as exc:
                    stats["errors"].append(f"Error parsing variants for case '{case.case_id}': {exc}")

        # Step 6: Identify and Catalog Orphaned Files on disk
        orphaned_names = set(disk_files.keys()) - matched_disk_filenames
        stats["orphaned_files_identified"] = len(orphaned_names)

        for idx, orphan_name in enumerate(sorted(orphaned_names)):
            orphan_path = disk_files[orphan_name]
            hash_val = compute_file_sha256(orphan_path)
            size_val = orphan_path.stat().st_size
            stats["orphaned_files_list"].append({
                "filename": orphan_name,
                "size_bytes": size_val,
                "sha256": hash_val,
                "status": "UNRESOLVED_ORPHAN",
            })

            # Register orphan in database for tracking without assigning to any patient
            existing_orphan = session.query(GenomicFile).filter(
                GenomicFile.original_filename == orphan_name,
                GenomicFile.is_orphaned.is_(True),
            ).first()

            if not existing_orphan:
                orphan_rec = GenomicFile(
                    file_id=f"ORPHAN-{idx + 1:04d}-{hash_val[:8]}",
                    case_id=None,
                    patient_id=None,
                    lab_id=default_lab_id,
                    user_id=default_user_id,
                    original_filename=orphan_name,
                    file_storage_path=orphan_name,
                    file_format=detect_file_format(orphan_name),
                    file_size_bytes=size_val,
                    file_hash_sha256=hash_val,
                    reference_assembly="UNKNOWN",
                    validation_status="UNVERIFIED",
                    is_orphaned=True,
                    notes="Unlinked VCF on disk with no case association. Flagged for manual review.",
                )
                session.add(orphan_rec)
                stats["orphaned_files_registered"] += 1

        # Step 7: Record Audit Log
        audit_entry = AuditLog(
            event_type="DATABASE_RELATIONAL_MIGRATION",
            entity_type="SYSTEM",
            entity_id="MIGRATION-003",
            lab_id=default_lab_id,
            user_id=default_user_id,
            actor_email="system@genomeai.lab",
            action_details_json=json.dumps({
                "total_cases": stats["total_cases_inspected"],
                "cases_with_files": stats["cases_with_files"],
                "files_organized": stats["files_organized"],
                "records_created": stats["genomic_file_records_created"],
                "variants_extracted": stats["variants_extracted"],
                "orphaned_files": stats["orphaned_files_identified"],
            }),
            ip_address="127.0.0.1",
        )
        session.add(audit_entry)

        session.commit()
        logger.info("[SUCCESS] Relational data migration committed successfully.")

    except Exception as exc:
        session.rollback()
        logger.error(f"[FAILURE] Migration error: {exc}")
        stats["errors"].append(str(exc))
        raise exc
    finally:
        session.close()

    return stats


if __name__ == "__main__":
    report = migrate_data()
    print("\n================== MIGRATION RECONCILIATION REPORT ==================")
    print(f"Pre-Migration Database Backup: {report['backup_path']}")
    print(f"Total Cases Inspected:        {report['total_cases_inspected']}")
    print(f"Cases with Stored VCF:        {report['cases_with_files']}")
    print(f"Cases without Stored VCF:     {report['cases_without_files']}")
    print(f"Files Organized into Folders: {report['files_organized']}")
    print(f"GenomicFile Records Created:  {report['genomic_file_records_created']}")
    print(f"Existing GenomicFile Records: {report['genomic_file_records_existing']}")
    print(f"Variants Extracted to Table:  {report['variants_extracted']}")
    print(f"Orphaned Files on Disk:       {report['orphaned_files_identified']}")
    print(f"Orphaned Records Registered:  {report['orphaned_files_registered']}")
    if report["errors"]:
        print(f"Errors/Warnings Encountered:  {len(report['errors'])}")
        for e in report["errors"]:
            print(f"  - {e}")
    print("=====================================================================\n")
