"""Comprehensive tests for GenomeAI Relational Storage Architecture.

Tests:
1. Patient to AnalysisCase relationship
2. Case to GenomicFile relationship
3. Case to CaseVariant normalized relational model
4. Storage service directory organization (data/uploads/vcf/<case_id>/)
5. AuditLog registration
6. Inspection endpoint and database integrity validation
"""

from __future__ import annotations

import json
from pathlib import Path
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.database.connection import SessionLocal
from backend.database.models import (
    AuditLog,
    Base,
    CaseVariant,
    GenomicFile,
    Patient,
    User,
    VCFCase,
)
from backend.database.crud import (
    create_vcf_case,
    generate_next_case_id,
    get_patient_by_id,
    get_vcf_case_by_id,
)
from backend.services.vcf_storage_service import (
    get_vcf_file_path,
    get_vcf_storage_dir,
    read_vcf_content,
    save_uploaded_vcf,
)


def test_existing_data_intact():
    """Verify that migration did not erase or corrupt existing production/demo records."""
    db = SessionLocal()
    try:
        patient_count = db.query(Patient).count()
        case_count = db.query(VCFCase).count()
        file_count = db.query(GenomicFile).count()
        variant_count = db.query(CaseVariant).count()
        audit_count = db.query(AuditLog).count()

        assert patient_count >= 11, f"Expected at least 11 patients, found {patient_count}"
        assert case_count >= 112, f"Expected at least 112 cases, found {case_count}"
        assert file_count >= 62, f"Expected at least 62 genomic files, found {file_count}"
        assert variant_count >= 124, f"Expected at least 124 variants, found {variant_count}"
        assert audit_count >= 1, f"Expected at least 1 audit entry, found {audit_count}"

        # Verify key patient records exist
        pat_eleanor = db.query(Patient).filter(Patient.patient_id == "PAT-2026-0001").first()
        assert pat_eleanor is not None
        assert "Eleanor" in pat_eleanor.full_name
        assert len(pat_eleanor.cases) > 0

        # Verify relational navigation from case to patient and files
        case_0001 = db.query(VCFCase).filter(VCFCase.case_id == "CASE-2026-0001").first()
        assert case_0001 is not None
        assert case_0001.patient.patient_id == "PAT-2026-0001"
        assert len(case_0001.files) == 1
        assert len(case_0001.variants) == 2
    finally:
        db.close()


def test_vcf_storage_service_case_directory_isolation(tmp_path, monkeypatch):
    """Verify that save_uploaded_vcf organizes uploads into data/uploads/vcf/<case_id>/."""
    monkeypatch.setenv("VCF_STORAGE_DIR", str(tmp_path))

    test_content = (
        b"##fileformat=VCFv4.2\n"
        b"#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\n"
        b"chr17\t43044295\t.\tG\tA\t100\tPASS\tGENE=BRCA1\n"
    )

    res = save_uploaded_vcf(
        content=test_content,
        original_filename="sample_test.vcf",
        case_id="CASE-2026-9999",
    )

    storage_path = res["storage_path"]
    assert storage_path.startswith("CASE-2026-9999/")
    assert "sample_test.vcf" in storage_path
    assert res["file_size_bytes"] == len(test_content)

    # Verify physical file existence in subdirectory
    physical_path = tmp_path / storage_path
    assert physical_path.exists()
    assert physical_path.is_file()

    # Verify retrieval via get_vcf_file_path
    resolved = get_vcf_file_path(storage_path)
    assert resolved is not None
    assert resolved.exists()
    assert resolved.read_bytes() == test_content


def test_create_vcf_case_atomic_relational_persistence():
    """Verify create_vcf_case automatically populates VCFCase, GenomicFile, CaseVariant, and AuditLog."""
    db = SessionLocal()
    try:
        user = db.query(User).first()
        patient = db.query(Patient).first()
        assert user is not None and patient is not None

        case_id = generate_next_case_id(db)

        variants_payload = [
            {
                "chromosome": "chr17",
                "position": 43044295,
                "ref": "G",
                "alt": "A",
                "gene": "BRCA1",
                "consequence": "missense_variant",
                "clinical_significance": "Pathogenic",
                "clinvar_id": "RCV000123456",
                "priority_tier": "Tier 1",
                "acmg_rules": ["PVS1", "PM2"],
                "evidence": ["ClinVar two-star submission"],
            }
        ]

        case_data = {
            "case_id": case_id,
            "patient_id": patient.patient_id,
            "vcf_filename": "test_upload_relational.vcf",
            "file_storage_path": f"{case_id}/test_upload_relational.vcf",
            "file_hash_sha256": "abcdef0123456789abcdef0123456789abcdef0123456789abcdef0123456789",
            "file_size_bytes": 1024,
            "reference_assembly": "GRCh38",
            "validation_status": "VALID",
            "analysis_status": "completed",
            "total_variants": 1,
            "summary_counts": {"high_priority": 1, "standard": 0, "uncertain": 0, "conflicts": 0},
            "results": variants_payload,
        }

        created = create_vcf_case(
            case_data=case_data,
            user_id=user.user_id,
            lab_id=user.lab_id,
            db=db,
        )

        assert created.case_id == case_id
        assert created.patient_id == patient.patient_id

        # Verify linked GenomicFile
        linked_file = db.query(GenomicFile).filter(GenomicFile.case_id == case_id).first()
        assert linked_file is not None
        assert linked_file.original_filename == "test_upload_relational.vcf"
        assert linked_file.patient_id == patient.patient_id
        assert linked_file.is_orphaned is False

        # Verify linked CaseVariant
        linked_variants = db.query(CaseVariant).filter(CaseVariant.case_id == case_id).all()
        assert len(linked_variants) == 1
        assert linked_variants[0].gene == "BRCA1"
        assert linked_variants[0].clinical_significance == "Pathogenic"
        assert linked_variants[0].patient_id == patient.patient_id
        assert linked_variants[0].file_id == linked_file.id

        # Verify AuditLog recorded
        audit = db.query(AuditLog).filter(
            AuditLog.entity_id == case_id,
            AuditLog.event_type == "CASE_CREATED",
        ).first()
        assert audit is not None
        assert audit.lab_id == user.lab_id

        # Clean up test records
        db.delete(linked_variants[0])
        db.delete(linked_file)
        db.delete(created)
        db.delete(audit)
        db.commit()

    finally:
        db.close()


def test_orphan_file_cataloging():
    """Verify that orphan files on disk have is_orphaned=True and no patient association."""
    db = SessionLocal()
    try:
        orphans = db.query(GenomicFile).filter(GenomicFile.is_orphaned.is_(True)).all()
        assert len(orphans) >= 23
        for o in orphans:
            assert o.case_id is None
            assert o.patient_id is None
            assert o.is_orphaned is True
    finally:
        db.close()
