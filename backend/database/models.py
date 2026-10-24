"""SQLAlchemy ORM Models for GenomeAI LIS (PostgreSQL Compatible).

Database Models:
- Laboratory: Multi-tenant laboratory isolation
- User: Role-based user authentication & LIS authorization
- DNAAnalysis: Genomic disease predictions & AI inference records
- Report: Generated clinical PDF documents
- EvidenceCache: ClinVar, NCBI, and local genomic evidence cache
- AnalysisHistory: Prediction audit history log
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import relationship

try:
    from backend.database.connection import Base
except ImportError:
    from connection import Base


def current_utc_time():
    return datetime.now(timezone.utc)


class Laboratory(Base):
    __tablename__ = "laboratories"

    lab_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    lab_code = Column(String(50), unique=True, index=True, nullable=False)
    laboratory_name = Column(String(150), nullable=False)
    registration_number = Column(String(50), unique=True, index=True, nullable=True)
    institution = Column(String(150), nullable=True)
    email = Column(String(100), nullable=False)
    phone = Column(String(30), nullable=True)
    address = Column(Text, nullable=True)
    city = Column(String(50), nullable=True)
    country = Column(String(50), nullable=True)
    created_at = Column(DateTime(timezone=True), default=current_utc_time)

    # Relationships
    users = relationship("User", back_populates="laboratory", cascade="all, delete-orphan")
    dna_analyses = relationship(
        "DNAAnalysis", back_populates="laboratory", cascade="all, delete-orphan"
    )
    reports = relationship("Report", back_populates="laboratory", cascade="all, delete-orphan")
    patients = relationship("Patient", back_populates="laboratory", cascade="all, delete-orphan")
    vcf_cases = relationship("VCFCase", back_populates="laboratory", cascade="all, delete-orphan")


class User(Base):
    __tablename__ = "users"

    user_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    lab_id = Column(
        Integer, ForeignKey("laboratories.lab_id", ondelete="CASCADE"), nullable=False, index=True
    )
    username = Column(String(100), unique=True, index=True, nullable=True)
    full_name = Column(String(100), nullable=False)
    email = Column(String(100), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(
        String(50), nullable=False
    )  # Administrator, Laboratory Manager, Laboratory Technician, Researcher, Doctor, Student
    employee_id = Column(String(50), nullable=True)
    department = Column(String(100), nullable=True)
    phone = Column(String(30), nullable=True)
    last_login = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=current_utc_time)
    status = Column(String(20), default="active")
    is_active = Column(Boolean, default=True, nullable=False, index=True)

    # Relationships
    laboratory = relationship("Laboratory", back_populates="users")
    dna_analyses = relationship("DNAAnalysis", back_populates="user", cascade="all, delete-orphan")
    reports = relationship("Report", back_populates="user", cascade="all, delete-orphan")
    vcf_cases = relationship("VCFCase", back_populates="user", cascade="all, delete-orphan")


class DNAAnalysis(Base):
    __tablename__ = "dna_analyses"

    id = Column(Integer, primary_key=True, autoincrement=True)
    analysis_id = Column(String(50), unique=True, index=True, nullable=False)
    lab_id = Column(
        Integer, ForeignKey("laboratories.lab_id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id = Column(
        Integer, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True
    )
    sample_id = Column(String(50), index=True, nullable=False)
    patient_id = Column(String(50), index=True, nullable=True)
    dna_sequence = Column(Text, nullable=False)
    sequence_length = Column(Integer, nullable=False)
    predicted_disease = Column(String(100), index=True, nullable=False)
    confidence_score = Column(Float, nullable=False)
    confidence_level = Column(String(50), nullable=True)
    probability_distribution = Column(Text, nullable=False)
    all_predictions = Column(Text, nullable=True)
    shap_explanation = Column(Text, nullable=True)
    mutation_summary = Column(Text, nullable=True)
    blast_data = Column(Text, nullable=True)
    inference_time_ms = Column(Float, nullable=True)
    model_version = Column(String(50), default="GenomeAI CNN v2.0", index=True)
    analysis_status = Column(String(30), default="completed")
    analysis_timestamp = Column(DateTime(timezone=True), default=current_utc_time)

    # Relationships
    laboratory = relationship("Laboratory", back_populates="dna_analyses")
    user = relationship("User", back_populates="dna_analyses")
    report = relationship(
        "Report", back_populates="dna_analysis", uselist=False, cascade="all, delete-orphan"
    )


class Report(Base):
    __tablename__ = "reports"

    report_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    analysis_id = Column(
        String(50),
        ForeignKey("dna_analyses.analysis_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    lab_id = Column(
        Integer, ForeignKey("laboratories.lab_id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id = Column(
        Integer, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True
    )
    report_filename = Column(String(255), nullable=False)
    report_path = Column(String(255), nullable=False)
    generated_at = Column(DateTime(timezone=True), default=current_utc_time)

    # Relationships
    dna_analysis = relationship("DNAAnalysis", back_populates="report")
    laboratory = relationship("Laboratory", back_populates="reports")
    user = relationship("User", back_populates="reports")


class EvidenceCache(Base):
    __tablename__ = "evidence_cache"

    cache_key = Column(String(255), primary_key=True, index=True)
    category = Column(String(50), index=True, nullable=False)
    data_json = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=current_utc_time)
    updated_at = Column(
        DateTime(timezone=True), default=current_utc_time, onupdate=current_utc_time
    )


class AnalysisHistory(Base):
    __tablename__ = "history"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    timestamp = Column(String(100), nullable=False)
    sequence = Column(Text, nullable=False)
    predicted_disease = Column(String(100), index=True, nullable=False)
    confidence = Column(Float, nullable=False)
    confidence_level = Column(String(50), nullable=False)
    model = Column(String(50), index=True, nullable=False)
    all_predictions = Column(Text, nullable=False)
    sequence_length = Column(Integer, nullable=False)
    inference_time_ms = Column(Float, nullable=True)
    shap_explanation = Column(Text, nullable=True)
    mutation_summary = Column(Text, nullable=True)
    blast_data = Column(Text, nullable=True)


class Patient(Base):
    __tablename__ = "patients"

    id = Column(Integer, primary_key=True, autoincrement=True)
    patient_id = Column(String(50), unique=True, index=True, nullable=False)
    lab_id = Column(
        Integer, ForeignKey("laboratories.lab_id", ondelete="CASCADE"), nullable=False, index=True
    )
    full_name = Column(String(150), nullable=False)
    dob = Column(String(20), nullable=True)
    age = Column(Integer, nullable=True)
    gender = Column(String(30), nullable=True)
    clinical_indication = Column(Text, nullable=False)
    symptoms_json = Column(Text, nullable=True)
    family_history_json = Column(Text, nullable=True)
    timeline_json = Column(Text, nullable=True)
    sample_id = Column(String(50), nullable=True, index=True)
    accession_number = Column(String(50), nullable=True, index=True)
    default_vcf_name = Column(String(150), nullable=True)
    is_demo = Column(Boolean, default=False, nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), default=current_utc_time)
    updated_at = Column(
        DateTime(timezone=True), default=current_utc_time, onupdate=current_utc_time
    )

    # Relationships
    laboratory = relationship("Laboratory", back_populates="patients")
    cases = relationship("VCFCase", back_populates="patient", cascade="all, delete-orphan")
    files = relationship("GenomicFile", back_populates="patient")
    variants = relationship("CaseVariant", back_populates="patient")


class VCFCase(Base):
    __tablename__ = "vcf_cases"

    id = Column(Integer, primary_key=True, autoincrement=True)
    case_id = Column(String(50), unique=True, index=True, nullable=False)
    patient_id = Column(
        String(50), ForeignKey("patients.patient_id", ondelete="CASCADE"), nullable=False, index=True
    )
    lab_id = Column(
        Integer, ForeignKey("laboratories.lab_id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id = Column(
        Integer, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True
    )
    vcf_filename = Column(String(255), nullable=False)
    file_storage_path = Column(String(500), nullable=True)
    file_hash_sha256 = Column(String(64), nullable=True)
    file_size_bytes = Column(Integer, nullable=True)
    reference_assembly = Column(String(50), default="GRCh38", nullable=False)
    validation_status = Column(String(50), default="VALID", nullable=False)
    analysis_status = Column(String(50), default="completed", nullable=False)
    is_partial = Column(Boolean, default=False, nullable=False)
    total_variants = Column(Integer, default=0, nullable=False)
    high_priority_count = Column(Integer, default=0, nullable=False)
    standard_count = Column(Integer, default=0, nullable=False)
    uncertain_count = Column(Integer, default=0, nullable=False)
    conflict_count = Column(Integer, default=0, nullable=False)
    summary_counts_json = Column(Text, nullable=True)
    results_json = Column(Text, nullable=True)
    evidence_sources_json = Column(Text, nullable=True)
    manual_review_flags_json = Column(Text, nullable=True)
    clinical_notes = Column(Text, nullable=True)
    report_version = Column(String(50), default="1.0.0", nullable=False)
    snapshot_json = Column(Text, nullable=True)
    error_message = Column(Text, nullable=True)
    is_demo = Column(Boolean, default=False, nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), default=current_utc_time)
    updated_at = Column(
        DateTime(timezone=True), default=current_utc_time, onupdate=current_utc_time
    )

    # Relationships
    patient = relationship("Patient", back_populates="cases")
    laboratory = relationship("Laboratory", back_populates="vcf_cases")
    user = relationship("User", back_populates="vcf_cases")
    files = relationship("GenomicFile", back_populates="case", cascade="all, delete-orphan")
    variants = relationship("CaseVariant", back_populates="case", cascade="all, delete-orphan")


class GenomicFile(Base):
    __tablename__ = "genomic_files"

    id = Column(Integer, primary_key=True, autoincrement=True)
    file_id = Column(String(50), unique=True, index=True, nullable=False)
    case_id = Column(
        String(50), ForeignKey("vcf_cases.case_id", ondelete="CASCADE"), nullable=True, index=True
    )
    patient_id = Column(
        String(50), ForeignKey("patients.patient_id", ondelete="SET NULL"), nullable=True, index=True
    )
    lab_id = Column(
        Integer, ForeignKey("laboratories.lab_id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id = Column(
        Integer, ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True, index=True
    )
    original_filename = Column(String(255), nullable=False)
    file_storage_path = Column(String(500), nullable=False)
    file_format = Column(String(20), default="VCF", nullable=False)
    file_size_bytes = Column(Integer, nullable=False)
    file_hash_sha256 = Column(String(64), index=True, nullable=False)
    reference_assembly = Column(String(50), default="GRCh38", nullable=False)
    validation_status = Column(String(50), default="VALID", nullable=False)
    is_orphaned = Column(Boolean, default=False, nullable=False)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=current_utc_time)
    updated_at = Column(
        DateTime(timezone=True), default=current_utc_time, onupdate=current_utc_time
    )

    # Relationships
    case = relationship("VCFCase", back_populates="files")
    patient = relationship("Patient", back_populates="files")
    laboratory = relationship("Laboratory")
    user = relationship("User")
    variants = relationship("CaseVariant", back_populates="source_file", cascade="all, delete-orphan")


class CaseVariant(Base):
    __tablename__ = "case_variants"

    id = Column(Integer, primary_key=True, autoincrement=True)
    variant_key = Column(String(100), index=True, nullable=True)
    case_id = Column(
        String(50), ForeignKey("vcf_cases.case_id", ondelete="CASCADE"), nullable=False, index=True
    )
    file_id = Column(
        Integer, ForeignKey("genomic_files.id", ondelete="SET NULL"), nullable=True, index=True
    )
    patient_id = Column(
        String(50), ForeignKey("patients.patient_id", ondelete="SET NULL"), nullable=True, index=True
    )
    chromosome = Column(String(50), index=True, nullable=True)
    position = Column(Integer, index=True, nullable=True)
    ref = Column(String(255), nullable=True)
    alt = Column(String(255), nullable=True)
    gene = Column(String(100), index=True, nullable=True)
    variant_name = Column(String(255), nullable=True)
    consequence = Column(String(100), index=True, nullable=True)
    zygosity = Column(String(50), nullable=True)
    clinical_significance = Column(String(100), index=True, nullable=True)
    clinvar_id = Column(String(50), index=True, nullable=True)
    clinvar_stars = Column(Integer, nullable=True)
    priority_tier = Column(String(50), index=True, nullable=True)
    conflicting_evidence = Column(Boolean, default=False, nullable=False)
    acmg_rules_json = Column(Text, nullable=True)
    evidence_json = Column(Text, nullable=True)
    annotation_json = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=current_utc_time)

    # Relationships
    case = relationship("VCFCase", back_populates="variants")
    source_file = relationship("GenomicFile", back_populates="variants")
    patient = relationship("Patient", back_populates="variants")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    event_type = Column(String(100), index=True, nullable=False)
    entity_type = Column(String(50), index=True, nullable=False)
    entity_id = Column(String(100), index=True, nullable=True)
    lab_id = Column(
        Integer, ForeignKey("laboratories.lab_id", ondelete="SET NULL"), nullable=True, index=True
    )
    user_id = Column(
        Integer, ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True, index=True
    )
    actor_email = Column(String(100), nullable=True)
    action_details_json = Column(Text, nullable=True)
    ip_address = Column(String(50), nullable=True)
    created_at = Column(DateTime(timezone=True), default=current_utc_time, index=True)

    # Relationships
    laboratory = relationship("Laboratory")
    user = relationship("User")


class ActivityLog(Base):
    __tablename__ = "activity_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    activity_id = Column(String(64), unique=True, index=True, nullable=False)
    lab_id = Column(
        Integer, ForeignKey("laboratories.lab_id", ondelete="SET NULL"), nullable=True, index=True
    )
    user_id = Column(
        Integer, ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True, index=True
    )
    actor_email = Column(String(100), nullable=True, index=True)
    actor_name = Column(String(100), nullable=True)
    action_type = Column(String(100), index=True, nullable=False)
    entity_type = Column(String(50), index=True, nullable=True)
    entity_id = Column(String(100), index=True, nullable=True)
    patient_id = Column(String(50), index=True, nullable=True)
    case_id = Column(String(50), index=True, nullable=True)
    status = Column(String(30), nullable=False, default="SUCCESS", index=True)  # SUCCESS, FAILURE, STARTED
    error_category = Column(String(100), nullable=True)
    metadata_json = Column(Text, nullable=True)
    ip_address = Column(String(50), nullable=True)
    is_synthetic = Column(Boolean, nullable=False, default=False, index=True)
    source_type = Column(String(30), nullable=False, default="operational", index=True)
    created_at = Column(DateTime(timezone=True), default=current_utc_time, index=True)

    # Relationships
    laboratory = relationship("Laboratory")
    user = relationship("User")


# Compound indexes for fast audit logging & relational queries
Index("idx_history_disease_model", AnalysisHistory.predicted_disease, AnalysisHistory.model)
Index("idx_dna_analyses_lab_user", DNAAnalysis.lab_id, DNAAnalysis.user_id)
Index("idx_patients_lab_search", Patient.lab_id, Patient.full_name)
Index("idx_vcf_cases_lab_patient", VCFCase.lab_id, VCFCase.patient_id)
Index("idx_vcf_cases_created", VCFCase.created_at.desc())
Index("idx_genomic_files_lab_case", GenomicFile.lab_id, GenomicFile.case_id)
Index("idx_genomic_files_hash", GenomicFile.file_hash_sha256)
Index("idx_case_variants_case_gene", CaseVariant.case_id, CaseVariant.gene)
Index("idx_case_variants_pos", CaseVariant.chromosome, CaseVariant.position)
Index("idx_audit_logs_event_time", AuditLog.event_type, AuditLog.created_at.desc())
Index("idx_activity_logs_lab_time", ActivityLog.lab_id, ActivityLog.created_at.desc())
Index("idx_activity_logs_action_time", ActivityLog.action_type, ActivityLog.created_at.desc())
Index("idx_activity_logs_patient_case", ActivityLog.patient_id, ActivityLog.case_id)

# Semantic aliases aligning with logical architecture specification
AnalysisCase = VCFCase
UploadedFile = GenomicFile
Variant = CaseVariant
VariantAnnotation = CaseVariant
AnalysisResult = CaseVariant


