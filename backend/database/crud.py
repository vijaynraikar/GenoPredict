"""SQLAlchemy CRUD Operations & Transaction Management for GenomeAI LIS.

Replaces legacy raw sqlite3 calls with type-safe PostgreSQL / SQLAlchemy ORM operations.
"""

from __future__ import annotations

import json
import logging
import os
import re
import threading
from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import delete, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

_patient_id_lock = threading.Lock()
PATIENT_ID_PATTERN = re.compile(r"^PAT-(\d{4})-(\d{4})$")

try:
    from backend.database.connection import SessionLocal
    from backend.database.models import (
        AnalysisHistory,
        AuditLog,
        CaseVariant,
        DNAAnalysis,
        EvidenceCache,
        GenomicFile,
        Laboratory,
        Patient,
        Report,
        User,
        VCFCase,
    )
    from backend.services.auth_service import get_password_hash
except ImportError:
    from connection import SessionLocal
    from models import (
        AnalysisHistory,
        AuditLog,
        CaseVariant,
        DNAAnalysis,
        EvidenceCache,
        GenomicFile,
        Laboratory,
        Patient,
        Report,
        User,
        VCFCase,
    )
    from services.auth_service import get_password_hash

logger = logging.getLogger("genomeai.crud")


def current_iso_time():
    return datetime.now(timezone.utc).isoformat()


# ============================================================
# Fictional Mock Patients Data
# ============================================================

FICTIONAL_PATIENTS = [
    {
        "patient_id": "PAT-2026-0001",
        "full_name": "Eleanor Vance",
        "dob": "1984-06-15",
        "age": 42,
        "gender": "Female",
        "clinical_indication": "Hereditary Breast and Ovarian Cancer (HBOC) panel evaluation",
        "symptoms": [
            "Palpable 1.8cm mass right upper outer quadrant",
            "Localized breast tenderness",
        ],
        "family_history": {
            "maternal": "Mother diagnosed with stage II ovarian adenocarcinoma at age 49; maternal aunt diagnosed with ductal carcinoma in situ at age 41",
            "paternal": "No early-onset malignancies reported; paternal grandfather died of stroke at 78",
        },
        "timeline": [
            {"stage": "Sample Collection", "date": "2026-10-01", "note": "Venous peripheral blood (10 mL K2-EDTA tube)", "status": "completed"},
            {"stage": "Accessioning", "date": "2026-10-02", "note": "Sample accessioned and barcoded; specimen integrity verified", "status": "completed"},
            {"stage": "DNA Extraction", "date": "2026-10-03", "note": "Magnetic bead-based automated extraction; yield 48.2 ug, A260/A280 = 1.86", "status": "completed"},
            {"stage": "NGS Library Preparation", "date": "2026-10-05", "note": "Targeted hybrid capture panel (xGen Hereditary Oncology); mean library size 380 bp", "status": "completed"},
            {"stage": "Sequencing", "date": "2026-10-07", "note": "Illumina NovaSeq 6000 paired-end 150 bp; mean target coverage depth 145x", "status": "completed"},
            {"stage": "VCF Generation", "date": "2026-10-08", "note": "BWA-MEM GRCh38 alignment, duplicate marking, GATK HaplotypeCaller variant calling", "status": "completed"},
        ],
        "sample_id": "SAM-BRCA-8821",
        "accession_number": "ACC-2026-0104",
        "default_vcf_name": "demo_hereditary_cancer.vcf",
    },
    {
        "patient_id": "PAT-2026-0002",
        "full_name": "Marcus Thorne",
        "dob": "1990-03-22",
        "age": 36,
        "gender": "Male",
        "clinical_indication": "Familial Hypercholesterolemia (FH) cascade screening",
        "symptoms": [
            "Refractory hypercholesterolemia (baseline LDL-C 265 mg/dL)",
            "Bilateral Achilles tendon xanthomas",
            "Corneal arcus before age 40",
        ],
        "family_history": {
            "paternal": "Father suffered fatal myocardial infarction at age 42; paternal uncle received coronary artery bypass grafting at age 45",
            "maternal": "No premature cardiovascular disease reported",
        },
        "timeline": [
            {"stage": "Sample Collection", "date": "2026-09-28", "note": "Fasting peripheral venous blood", "status": "completed"},
            {"stage": "Accessioning", "date": "2026-09-29", "note": "Accessioning completed; no hemolysis observed", "status": "completed"},
            {"stage": "DNA Extraction", "date": "2026-10-01", "note": "Spin column extraction; yield 32.4 ug, A260/A280 = 1.82", "status": "completed"},
            {"stage": "NGS Library Preparation", "date": None, "note": "Targeted lipid metabolism gene panel library prep", "status": "completed"},
            {"stage": "Sequencing", "date": "2026-10-04", "note": "Targeted sequencing 180x mean coverage", "status": "completed"},
            {"stage": "VCF Generation", "date": "2026-10-06", "note": "Alignment to GRCh38.p14 and variant calling", "status": "completed"},
        ],
        "sample_id": "SAM-LIPID-4019",
        "accession_number": "ACC-2026-0112",
        "default_vcf_name": "demo_familial_hypercholesterolemia.vcf",
    },
    {
        "patient_id": "PAT-2026-0003",
        "full_name": "Claire Beauchamp",
        "dob": "1977-11-09",
        "age": 49,
        "gender": "Female",
        "clinical_indication": "Lynch Syndrome / Mismatch Repair Deficiency diagnostic testing",
        "symptoms": [
            "Transverse colon adenocarcinoma (pT3N1bM0) diagnosed at age 48",
            "Loss of MSH2 and MSH6 nuclear expression on tumor IHC",
        ],
        "family_history": {
            "maternal": "Mother died of endometrial adenocarcinoma at age 51",
            "paternal": "Healthy at age 76",
        },
        "timeline": [
            {"stage": "Sample Collection", "date": "2026-10-04", "note": "Matched peripheral EDTA blood and FFPE normal control", "status": "completed"},
            {"stage": "Accessioning", "date": "2026-10-05", "note": "Specimen pair accessioned", "status": "completed"},
            {"stage": "DNA Extraction", "date": "2026-10-06", "note": "High-molecular weight genomic DNA extraction from peripheral blood", "status": "completed"},
            {"stage": "NGS Sequencing", "date": "2026-10-09", "note": "Comprehensive Hereditary Cancer 84-gene panel sequencing", "status": "completed"},
            {"stage": "VCF Generation", "date": "2026-10-10", "note": "Germline VCF variant call set generated against GRCh38", "status": "completed"},
        ],
        "sample_id": "SAM-LYNCH-1192",
        "accession_number": "ACC-2026-0128",
        "default_vcf_name": "demo_lynch_syndrome.vcf",
    },
    {
        "patient_id": "PAT-2026-0004",
        "full_name": "David Chen",
        "dob": "2002-08-14",
        "age": 24,
        "gender": "Male",
        "clinical_indication": "Hypertrophic Cardiomyopathy (HCM) screening",
        "symptoms": [
            "Exertional dyspnea and lightheadedness during sprint training",
            "Unexplained presyncope",
            "Echocardiogram: asymmetric septal hypertrophy (IVS 21 mm)",
        ],
        "family_history": {
            "paternal": "Paternal first cousin experienced aborted sudden cardiac arrest at age 19 while playing soccer",
            "maternal": "No cardiovascular pathology",
        },
        "timeline": [
            {"stage": "Sample Collection", "date": "2026-10-08", "note": "Peripheral blood sample collection", "status": "completed"},
            {"stage": "Accessioning", "date": "2026-10-09", "note": "Specimen accessioned", "status": "completed"},
            {"stage": "DNA Extraction", "date": "2026-10-10", "note": "Automated DNA purification", "status": "completed"},
            {"stage": "Sequencing", "date": "2026-10-12", "note": "Cardiomyopathy gene panel sequencing (MYH7, MYBPC3, TNNT2, TNNI3, TPM1)", "status": "completed"},
            {"stage": "VCF Generation", "date": "2026-10-13", "note": "VCF generated using DeepVariant pipeline", "status": "completed"},
        ],
        "sample_id": "SAM-CARDIO-5531",
        "accession_number": "ACC-2026-0145",
        "default_vcf_name": "demo_cardio_myopathy.vcf",
    },
    {
        "patient_id": "PAT-2026-0005",
        "full_name": "Sophia Rodriguez",
        "dob": "1997-04-03",
        "age": 29,
        "gender": "Female",
        "clinical_indication": "Cystic Fibrosis Carrier and Expanded Preconception Genetic Screen",
        "symptoms": [
            "Asymptomatic partner carrier screening; reproductive partner confirmed heterozygous for CFTR deltaF508",
        ],
        "family_history": {
            "maternal": "No cystic fibrosis or chronic respiratory illnesses",
            "paternal": "Healthy",
        },
        "timeline": [
            {"stage": "Sample Collection", "date": "2026-10-05", "note": "Saliva specimen collected using Oragene OG-500 kit", "status": "completed"},
            {"stage": "Accessioning", "date": "2026-10-07", "note": "Saliva tube barcode registered", "status": "completed"},
            {"stage": "DNA Extraction", "date": "2026-10-08", "note": "Saliva DNA extraction protocol; yield 24.5 ug", "status": "completed"},
            {"stage": "Targeted Assay", "date": "2026-10-11", "note": "Full CFTR gene exon sequencing and copy number variation screening", "status": "completed"},
            {"stage": "VCF Generation", "date": "2026-10-12", "note": "Single-sample VCF generated", "status": "completed"},
        ],
        "sample_id": "SAM-CFTR-7729",
        "accession_number": "ACC-2026-0158",
        "default_vcf_name": "demo_cystic_fibrosis.vcf",
    },
    {
        "patient_id": "PAT-2026-0006",
        "full_name": "Baby Liam O'Connor",
        "dob": "2026-07-18",
        "age": 0,
        "gender": "Male",
        "clinical_indication": "Neonatal Hyperphenylalaninemia / Phenylketonuria (PKU) diagnostic confirmation",
        "symptoms": [
            "Elevated blood phenylalanine on newborn dried blood spot (12.4 mg/dL)",
            "Alert infant on dietary phenylalanine restriction",
        ],
        "family_history": {
            "maternal": "No metabolic disorders reported",
            "paternal": "No consanguinity noted",
        },
        "timeline": [
            {"stage": "Heel Prick Blood Spot", "date": "2026-07-21", "note": "Confirmatory venous EDTA draw collected at neonatal clinic", "status": "completed"},
            {"stage": "Accessioning", "date": "2026-07-22", "note": "Stat metabolic priority assigned", "status": "completed"},
            {"stage": "DNA Extraction", "date": None, "note": "Micro-volume DNA extraction from whole blood", "status": "completed"},
            {"stage": "Sequencing", "date": "2026-07-25", "note": "PAH targeted exonic sequencing and promoter analysis", "status": "completed"},
            {"stage": "VCF Generation", "date": None, "note": "Targeted VCF generated", "status": "completed"},
        ],
        "sample_id": "SAM-PKU-0914",
        "accession_number": "ACC-2026-0170",
        "default_vcf_name": "demo_metabolic_pku.vcf",
    },
    {
        "patient_id": "PAT-2026-0007",
        "full_name": "Amina Al-Mansoor",
        "dob": "1974-01-30",
        "age": 52,
        "gender": "Female",
        "clinical_indication": "Hereditary Paraganglioma-Pheochromocytoma syndrome panel",
        "symptoms": [
            "Bilateral carotid body paragangliomas detected on neck MRI",
            "Episodic diaphoresis, palpitation, and paroxysmal hypertension",
        ],
        "family_history": {
            "paternal": "Father had neck mass excision at age 58",
            "maternal": "Hypertension at age 65",
        },
        "timeline": [
            {"stage": "Sample Collection", "date": "2026-09-15", "note": "Peripheral blood EDTA collection", "status": "completed"},
            {"stage": "Accessioning", "date": "2026-09-16", "note": "Accessioned for endocrine genomics panel", "status": "completed"},
            {"stage": "DNA Extraction", "date": "2026-09-18", "note": "Automated DNA extraction", "status": "completed"},
            {"stage": "Sequencing", "date": "2026-09-22", "note": "SDHA, SDHB, SDHC, SDHD panel sequencing", "status": "completed"},
            {"stage": "VCF Generation", "date": "2026-09-24", "note": "VCF generated against GRCh38", "status": "completed"},
        ],
        "sample_id": "SAM-PARA-3382",
        "accession_number": "ACC-2026-0189",
        "default_vcf_name": None,
    },
    {
        "patient_id": "PAT-2026-0008",
        "full_name": "Julian Ward",
        "dob": "1965-09-12",
        "age": 61,
        "gender": "Male",
        "clinical_indication": "Amyotrophic Lateral Sclerosis (ALS) / Frontotemporal Dementia (FTD) Panel",
        "symptoms": [
            "Progressive asymmetric lower extremity motor weakness over 9 months",
            "Fasciculations in gastrocnemius muscles",
            "Preserved sensory nerve conduction",
        ],
        "family_history": {
            "maternal": "Maternal uncle diagnosed with cognitive decline at age 62",
            "paternal": "No neurological disease",
        },
        "timeline": [
            {"stage": "Sample Collection", "date": "2026-10-10", "note": "Venous blood drawn at neuromuscular clinic", "status": "completed"},
            {"stage": "Accessioning", "date": "2026-10-11", "note": "Accessioned for neurogenetics", "status": "completed"},
            {"stage": "DNA Extraction", "date": "2026-10-12", "note": "Genomic DNA extracted; A260/A280 = 1.88", "status": "completed"},
            {"stage": "Sequencing", "date": "2026-10-14", "note": "SOD1, TARDBP, FUS NGS panel", "status": "completed"},
            {"stage": "VCF Generation", "date": "2026-10-15", "note": "VCF generation completed", "status": "completed"},
        ],
        "sample_id": "SAM-NEURO-6120",
        "accession_number": "ACC-2026-0199",
        "default_vcf_name": "demo_neurological_als.vcf",
    },
    {
        "patient_id": "PAT-2026-0009",
        "full_name": "Gabriel Rossi",
        "dob": "2012-05-18",
        "age": 14,
        "gender": "Male",
        "clinical_indication": "Neuromuscular Disorder / Duchenne Muscular Dystrophy (DMD) Panel",
        "symptoms": [
            "Progressive proximal muscle weakness",
            "Gowers' sign positive on examination",
            "Calf pseudohypertrophy",
            "Markedly elevated serum creatine kinase (CK 8,400 U/L)",
        ],
        "family_history": {
            "maternal": "Maternal uncle wheelchair-bound by age 11; maternal grandmother confirmed heterozygous carrier",
            "paternal": "No neuromuscular disorders reported",
        },
        "timeline": [
            {"stage": "Sample Collection", "date": "2026-10-12", "note": "Venous peripheral blood EDTA collection at neuromuscular clinic", "status": "completed"},
            {"stage": "Accessioning", "date": "2026-10-13", "note": "Specimen accessioned and barcoded for targeted dystrophin panel", "status": "completed"},
            {"stage": "DNA Extraction", "date": "2026-10-14", "note": "Automated DNA purification; yield 42.1 ug, A260/A280 = 1.85", "status": "completed"},
            {"stage": "Sequencing", "date": "2026-10-16", "note": "Targeted NGS sequencing covering DMD, RYR1, CAPN3 exons", "status": "completed"},
            {"stage": "VCF Generation", "date": "2026-10-18", "note": "GRCh38 aligned single-sample VCF generated", "status": "completed"},
        ],
        "sample_id": "SAM-NEUROMUSC-5012",
        "accession_number": "ACC-2026-0201",
        "default_vcf_name": "demo_neuromuscular_dmd.vcf",
    },
    {
        "patient_id": "PAT-2026-0010",
        "full_name": "Sarah Lin",
        "dob": "1995-03-24",
        "age": 31,
        "gender": "Female",
        "clinical_indication": "Negative Control / Healthy Population Genomic Screening",
        "symptoms": [
            "Asymptomatic adult subject undergoing baseline negative-control sequencing validation",
        ],
        "family_history": {
            "maternal": "No early-onset hereditary disease or malignancies",
            "paternal": "Healthy; no significant medical history",
        },
        "timeline": [
            {"stage": "Sample Collection", "date": "2026-10-14", "note": "Peripheral blood EDTA collection for control panel", "status": "completed"},
            {"stage": "Accessioning", "date": "2026-10-15", "note": "Accessioned as validation reference specimen", "status": "completed"},
            {"stage": "DNA Extraction", "date": "2026-10-16", "note": "Standard genomic DNA extraction; yield 38.6 ug", "status": "completed"},
            {"stage": "Sequencing", "date": "2026-10-18", "note": "Whole-exome sequencing 150x coverage", "status": "completed"},
            {"stage": "VCF Generation", "date": "2026-10-19", "note": "GRCh38 variant calling completed", "status": "completed"},
        ],
        "sample_id": "SAM-CTRL-1001",
        "accession_number": "ACC-2026-0210",
        "default_vcf_name": "demo_control_negative.vcf",
    },
]


def seed_mock_patients(db: Session, lab_id: Optional[int] = None) -> int:
    """Seeds fictional patient records into the database idempotently.

    Never duplicates existing records and updates default_vcf_name where missing or misaligned.
    """
    if lab_id is None:
        first_lab = db.query(Laboratory).first()
        if not first_lab:
            return 0
        lab_id = first_lab.lab_id

    seeded_count = 0
    for p in FICTIONAL_PATIENTS:
        existing = db.query(Patient).filter(Patient.patient_id == p["patient_id"]).first()
        if existing:
            # Update default_vcf_name if unaligned
            if p.get("default_vcf_name") and existing.default_vcf_name != p["default_vcf_name"]:
                existing.default_vcf_name = p["default_vcf_name"]
                db.commit()
            continue

        new_patient = Patient(
            patient_id=p["patient_id"],
            lab_id=lab_id,
            full_name=p["full_name"],
            dob=p.get("dob"),
            age=p.get("age"),
            gender=p.get("gender"),
            clinical_indication=p["clinical_indication"],
            symptoms_json=json.dumps(p.get("symptoms", [])),
            family_history_json=json.dumps(p.get("family_history", {})),
            timeline_json=json.dumps(p.get("timeline", [])),
            sample_id=p.get("sample_id"),
            accession_number=p.get("accession_number"),
            default_vcf_name=p.get("default_vcf_name"),
            is_demo=True,
            created_at=datetime.now(timezone.utc),
        )
        db.add(new_patient)
        seeded_count += 1

    if seeded_count > 0:
        db.commit()
        logger.info(f"✓ Seeded {seeded_count} persistent fictional patient records for lab_id={lab_id}.")
    return seeded_count


# ============================================================
# Seed Initial Data (Default Lab, Users, and Mock Patients)
# ============================================================


def seed_initial_data(db: Session) -> None:
    """Seeds default LIS Laboratory, Admin User, and Mock Patients if database is empty."""
    try:
        lab_count = db.scalar(select(func.count(Laboratory.lab_id)))
        if lab_count == 0:
            logger.info(
                "Database is empty. Seeding default Central Genomics Institute laboratory & admin users..."
            )
            default_lab = Laboratory(
                lab_code="LAB-CENTRAL-01",
                laboratory_name="Central Genomics Institute",
                registration_number="REG-2026-CENTRAL",
                institution="National Bioinformatics Center",
                email="admin@genomeai.lab",
                city="Boston",
                country="United States",
            )
            db.add(default_lab)
            db.flush()

            users = [
                User(
                    lab_id=default_lab.lab_id,
                    username="admin",
                    email="admin@genomeai.lab",
                    full_name="Dr. Sarah Jenkins",
                    password_hash=get_password_hash("admin123"),
                    role="Administrator",
                    department="Genomic Medicine",
                    is_active=True,
                ),
                User(
                    lab_id=default_lab.lab_id,
                    username="tech",
                    email="tech@genomeai.lab",
                    full_name="Alex Vance",
                    password_hash=get_password_hash("tech123"),
                    role="Laboratory Technician",
                    department="Molecular Sequencing",
                    is_active=True,
                ),
                User(
                    lab_id=default_lab.lab_id,
                    username="manager",
                    email="manager@genomeai.lab",
                    full_name="Elena Rostova",
                    password_hash=get_password_hash("manager123"),
                    role="Laboratory Manager",
                    department="Quality Operations",
                    is_active=True,
                ),
            ]
            db.add_all(users)
            db.commit()
            logger.info("✓ Initial laboratory and default user accounts seeded successfully.")

        # Seed mock patient records ONLY if explicitly opted in via DEMO_MODE env var
        demo_mode = os.getenv("DEMO_MODE", "false").strip().lower() in ("true", "1", "yes")
        if demo_mode:
            first_lab = db.query(Laboratory).first()
            if first_lab:
                logger.info("[OPT-IN DEMO MODE] Explicitly seeding fictional demo patients...")
                seed_mock_patients(db, first_lab.lab_id)
        else:
            logger.info("Production mode: Fabricated demo patients are disabled by default.")

    except Exception as err:
        db.rollback()
        logger.error(f"Error seeding initial database data: {err}")


# ============================================================
# User & Auth CRUD
# ============================================================


def get_user_by_email(email: str, db: Optional[Session] = None) -> Optional[Dict[str, Any]]:
    """Fetch user account by email address."""
    close_session = False
    if db is None:
        db = SessionLocal()
        close_session = True

    try:
        user = db.scalar(select(User).where(func.lower(User.email) == email.lower().strip()))
        if not user:
            return None
        return {
            "id": user.user_id,
            "user_id": user.user_id,
            "lab_id": user.lab_id,
            "email": user.email,
            "full_name": user.full_name,
            "password_hash": user.password_hash,
            "role": user.role,
            "department": user.department,
            "status": user.status,
            "created_at": user.created_at.isoformat() if user.created_at else "",
        }
    finally:
        if close_session:
            db.close()


def create_user_record(
    lab_id: int,
    email: str,
    full_name: str,
    password_hash: str,
    role: str,
    db: Optional[Session] = None,
) -> Dict[str, Any]:
    """Create new LIS user account inside a laboratory."""
    close_session = False
    if db is None:
        db = SessionLocal()
        close_session = True

    try:
        user = User(
            lab_id=lab_id,
            email=email.lower().strip(),
            full_name=full_name,
            password_hash=password_hash,
            role=role,
        )
        db.add(user)
        db.commit()
        db.refresh(user)

        return {
            "id": user.user_id,
            "user_id": user.user_id,
            "lab_id": user.lab_id,
            "email": user.email,
            "full_name": user.full_name,
            "role": user.role,
            "created_at": user.created_at.isoformat() if user.created_at else "",
        }
    except Exception as err:
        db.rollback()
        logger.error(f"Error creating user record: {err}")
        raise err
    finally:
        if close_session:
            db.close()


def get_users_by_lab(lab_id: int, db: Optional[Session] = None) -> List[Dict[str, Any]]:
    """Get all user accounts belonging to a specific laboratory."""
    close_session = False
    if db is None:
        db = SessionLocal()
        close_session = True

    try:
        users = db.scalars(select(User).where(User.lab_id == lab_id)).all()
        return [
            {
                "id": u.user_id,
                "user_id": u.user_id,
                "lab_id": u.lab_id,
                "email": u.email,
                "full_name": u.full_name,
                "role": u.role,
                "department": u.department,
                "created_at": u.created_at.isoformat() if u.created_at else "",
            }
            for u in users
        ]
    finally:
        if close_session:
            db.close()


def delete_user_by_id(user_id: int, lab_id: int, db: Optional[Session] = None) -> bool:
    """Delete a user account by ID."""
    close_session = False
    if db is None:
        db = SessionLocal()
        close_session = True

    try:
        user = db.scalar(select(User).where(User.user_id == user_id, User.lab_id == lab_id))
        if not user:
            return False
        db.delete(user)
        db.commit()
        return True
    except Exception:
        db.rollback()
        return False
    finally:
        if close_session:
            db.close()


# ============================================================
# Laboratory CRUD
# ============================================================


def create_laboratory(
    name: str, lab_code: str, institution: str = "", db: Optional[Session] = None
) -> Dict[str, Any]:
    """Create a new multi-tenant Laboratory."""
    close_session = False
    if db is None:
        db = SessionLocal()
        close_session = True

    try:
        lab = Laboratory(
            lab_code=lab_code,
            laboratory_name=name,
            institution=institution,
            email=f"info@{lab_code.lower()}.lab",
        )
        db.add(lab)
        db.commit()
        db.refresh(lab)
        return {
            "id": lab.lab_id,
            "lab_id": lab.lab_id,
            "lab_code": lab.lab_code,
            "name": lab.laboratory_name,
            "institution": lab.institution,
            "created_at": lab.created_at.isoformat() if lab.created_at else "",
        }
    except Exception as err:
        db.rollback()
        raise err
    finally:
        if close_session:
            db.close()


def get_laboratory_by_id(lab_id: int, db: Optional[Session] = None) -> Optional[Dict[str, Any]]:
    """Fetch laboratory details by lab ID."""
    close_session = False
    if db is None:
        db = SessionLocal()
        close_session = True

    try:
        lab = db.scalar(select(Laboratory).where(Laboratory.lab_id == lab_id))
        if not lab:
            return None
        return {
            "id": lab.lab_id,
            "lab_id": lab.lab_id,
            "lab_code": lab.lab_code,
            "name": lab.laboratory_name,
            "institution": lab.institution,
            "created_at": lab.created_at.isoformat() if lab.created_at else "",
        }
    finally:
        if close_session:
            db.close()


# ============================================================
# Analysis History CRUD
# ============================================================


def add_history_record(
    sequence: str,
    predicted_disease: str,
    confidence: float,
    confidence_level: str,
    model: str,
    all_predictions: list,
    sequence_length: int,
    inference_time_ms: Optional[float] = None,
    shap_explanation: Optional[str] = None,
    mutation_summary: Optional[str] = None,
    blast_data: Optional[dict] = None,
    db: Optional[Session] = None,
) -> int:
    """Adds a prediction record to PostgreSQL database history table."""
    close_session = False
    if db is None:
        db = SessionLocal()
        close_session = True

    try:
        ts = current_iso_time()
        # Do not truncate sequence, as it is required for PDF report generation later
        all_pred_str = json.dumps(all_predictions[:5]) if all_predictions else "[]"
        blast_str = json.dumps(blast_data) if blast_data else None

        rec = AnalysisHistory(
            timestamp=ts,
            sequence=str(sequence),
            predicted_disease=predicted_disease,
            confidence=float(confidence),
            confidence_level=confidence_level,
            model=model,
            all_predictions=all_pred_str,
            sequence_length=int(sequence_length),
            inference_time_ms=inference_time_ms,
            shap_explanation=shap_explanation,
            mutation_summary=mutation_summary,
            blast_data=blast_str,
        )
        db.add(rec)
        db.commit()
        db.refresh(rec)
        return rec.id
    except Exception as err:
        db.rollback()
        logger.error(f"Failed to add history record: {err}")
        return 0
    finally:
        if close_session:
            db.close()


def get_history_records(
    limit: int = 50,
    offset: int = 0,
    search: Optional[str] = None,
    model_filter: Optional[str] = None,
    disease_filter: Optional[str] = None,
    db: Optional[Session] = None,
) -> Dict[str, Any]:
    """Retrieves paginated and filtered prediction records."""
    close_session = False
    if db is None:
        db = SessionLocal()
        close_session = True

    try:
        stmt = select(AnalysisHistory)

        if search and isinstance(search, str):
            s = f"%{search.lower()}%"
            stmt = stmt.where(
                or_(
                    func.lower(AnalysisHistory.predicted_disease).like(s),
                    func.lower(AnalysisHistory.sequence).like(s),
                )
            )

        if model_filter and isinstance(model_filter, str):
            stmt = stmt.where(func.lower(AnalysisHistory.model) == model_filter.lower())

        if disease_filter and isinstance(disease_filter, str):
            stmt = stmt.where(
                func.lower(AnalysisHistory.predicted_disease) == disease_filter.lower()
            )

        # Total count
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = db.scalar(count_stmt) or 0

        # Paginated fetch ordered descending by ID
        stmt = stmt.order_by(AnalysisHistory.id.desc()).limit(limit).offset(offset)
        rows = db.scalars(stmt).all()

        records = []
        for r in rows:
            try:
                preds = json.loads(r.all_predictions) if r.all_predictions else []
            except Exception:
                preds = []

            blast_obj = None
            try:
                if r.blast_data:
                    blast_obj = json.loads(r.blast_data)
            except Exception:
                blast_obj = None

            records.append(
                {
                    "id": r.id,
                    "timestamp": r.timestamp,
                    "sequence": r.sequence,
                    "predicted_disease": r.predicted_disease,
                    "confidence": r.confidence,
                    "confidence_level": r.confidence_level,
                    "model": r.model,
                    "all_predictions": preds,
                    "sequence_length": r.sequence_length,
                    "inference_time_ms": r.inference_time_ms,
                    "shap_explanation": r.shap_explanation,
                    "mutation_summary": r.mutation_summary,
                    "blast": blast_obj,
                }
            )

        return {
            "success": True,
            "total": total,
            "offset": offset,
            "limit": limit,
            "records": records,
            "items": records,
            "db_path": "PostgreSQL",
        }
    finally:
        if close_session:
            db.close()


def delete_history_record_by_id(record_id: int, db: Optional[Session] = None) -> bool:
    """Delete a single history record by ID."""
    close_session = False
    if db is None:
        db = SessionLocal()
        close_session = True

    try:
        rec = db.scalar(select(AnalysisHistory).where(AnalysisHistory.id == record_id))
        if not rec:
            return False
        db.delete(rec)
        db.commit()
        return True
    except Exception:
        db.rollback()
        return False
    finally:
        if close_session:
            db.close()


def clear_all_history_records(db: Optional[Session] = None) -> bool:
    """Deletes all history records."""
    close_session = False
    if db is None:
        db = SessionLocal()
        close_session = True

    try:
        db.execute(delete(AnalysisHistory))
        db.commit()
        return True
    except Exception:
        db.rollback()
        return False
    finally:
        if close_session:
            db.close()


def get_history_statistics(db: Optional[Session] = None) -> Dict[str, Any]:
    """Aggregate statistics across all prediction records for Admin Dashboard."""
    close_session = False
    if db is None:
        db = SessionLocal()
        close_session = True

    try:
        rows = db.scalars(select(AnalysisHistory)).all()

        if not rows:
            return {
                "total_predictions": 0,
                "average_confidence": 0,
                "most_predicted_disease": None,
                "model_usage": {},
                "predictions_per_day": {},
            }

        total = len(rows)
        avg_conf = round(sum(r.confidence for r in rows) / total, 2)

        disease_counts = Counter(r.predicted_disease for r in rows)
        most_common = disease_counts.most_common(1)

        model_usage = dict(Counter(r.model for r in rows))

        now = datetime.now(timezone.utc)
        thirty_days_ago = now - timedelta(days=30)
        daily = Counter()
        for r in rows:
            try:
                ts = datetime.fromisoformat(r.timestamp)
                if ts >= thirty_days_ago:
                    day_key = ts.strftime("%Y-%m-%d")
                    daily[day_key] += 1
            except (ValueError, TypeError):
                pass

        return {
            "total_predictions": total,
            "average_confidence": avg_conf,
            "most_predicted_disease": most_common[0][0] if most_common else None,
            "most_predicted_disease_count": most_common[0][1] if most_common else 0,
            "model_usage": model_usage,
            "predictions_per_day": dict(sorted(daily.items())),
        }
    finally:
        if close_session:
            db.close()


# ============================================================
# Evidence Cache CRUD
# ============================================================


def get_evidence_cache(cache_key: str, db: Optional[Session] = None) -> Optional[dict]:
    """Fetch cached ClinVar / NCBI evidence JSON."""
    if not cache_key:
        return None
    close_session = False
    if db is None:
        db = SessionLocal()
        close_session = True

    try:
        rec = db.scalar(
            select(EvidenceCache).where(
                func.lower(EvidenceCache.cache_key) == cache_key.lower().strip()
            )
        )
        if rec and rec.data_json:
            return json.loads(rec.data_json)
        return None
    except Exception as err:
        logger.warning(f"Evidence cache get error for '{cache_key}': {err}")
        return None
    finally:
        if close_session:
            db.close()


def set_evidence_cache(
    cache_key: str, category: str, data: dict, db: Optional[Session] = None
) -> None:
    """Store ClinVar / NCBI evidence JSON in persistent database cache."""
    if not cache_key or not data:
        return
    close_session = False
    if db is None:
        db = SessionLocal()
        close_session = True

    try:
        key_clean = cache_key.lower().strip()
        data_str = json.dumps(data)

        rec = db.scalar(select(EvidenceCache).where(EvidenceCache.cache_key == key_clean))
        if rec:
            rec.data_json = data_str
            rec.category = category
        else:
            rec = EvidenceCache(cache_key=key_clean, category=category, data_json=data_str)
            db.add(rec)
        db.commit()
    except Exception as err:
        db.rollback()
        logger.warning(f"Evidence cache set error for '{cache_key}': {err}")
    finally:
        if close_session:
            db.close()


# ============================================================
# Patient CRUD & Tenancy Operations
# ============================================================


def get_patient_by_id(
    patient_id: str, lab_id: Optional[int] = None, db: Optional[Session] = None
) -> Optional[Patient]:
    """Retrieves a single patient record by unique Patient ID with optional tenant isolation."""
    if not patient_id:
        return None
    close_session = False
    if db is None:
        db = SessionLocal()
        close_session = True

    try:
        clean_id = patient_id.strip()
        query = db.query(Patient).filter(Patient.patient_id.ilike(clean_id))
        if lab_id is not None:
            query = query.filter(Patient.lab_id == lab_id)
        return query.first()
    except Exception as err:
        logger.warning(f"Error querying patient '{patient_id}': {err}")
        return None
    finally:
        if close_session:
            db.close()


def list_patients(
    lab_id: Optional[int] = None,
    page: int = 1,
    limit: int = 50,
    search: Optional[str] = None,
    indication: Optional[str] = None,
    db: Optional[Session] = None,
) -> Tuple[List[Patient], int]:
    """Lists patients with pagination, search, and tenant isolation."""
    close_session = False
    if db is None:
        db = SessionLocal()
        close_session = True

    try:
        query = db.query(Patient)
        if lab_id is not None:
            query = query.filter(Patient.lab_id == lab_id)

        if search:
            search_pattern = f"%{search.strip()}%"
            query = query.filter(
                or_(
                    Patient.patient_id.ilike(search_pattern),
                    Patient.full_name.ilike(search_pattern),
                    Patient.sample_id.ilike(search_pattern),
                    Patient.clinical_indication.ilike(search_pattern),
                )
            )

        if indication:
            query = query.filter(Patient.clinical_indication.ilike(f"%{indication.strip()}%"))

        total = query.count()
        page = max(1, page)
        limit = min(max(1, limit), 500)
        offset = (page - 1) * limit

        patients = query.order_by(Patient.id.asc()).offset(offset).limit(limit).all()
        return patients, total
    except Exception as err:
        logger.warning(f"Error listing patients: {err}")
        return [], 0
    finally:
        if close_session:
            db.close()


def generate_next_patient_id(db: Session, year: Optional[int] = None) -> str:
    """Generates the next sequential, unique Patient ID in the format PAT-YYYY-NNNN.

    Database-backed, concurrency-resistant, independent of in-memory counters.
    Format:
      - Prefix: PAT-
      - Four-digit creation year (e.g. 2026)
      - Four-digit zero-padded sequential number (e.g. 0001, 0002)
    """
    if year is None:
        year = datetime.now(timezone.utc).year
    prefix = f"PAT-{year}-"

    is_sqlite = db.bind and db.bind.dialect.name == "sqlite"
    query = db.query(Patient.patient_id).filter(Patient.patient_id.like(f"{prefix}%"))
    if not is_sqlite:
        try:
            query = query.with_for_update()
        except Exception:
            pass

    existing_patients = query.all()

    max_seq = 0
    for (pid,) in existing_patients:
        if pid and pid.startswith(prefix):
            suffix = pid[len(prefix) :]
            try:
                val = int(suffix)
                if val > max_seq:
                    max_seq = val
            except ValueError:
                pass

    next_seq = max_seq + 1
    return f"{prefix}{next_seq:04d}"


def create_patient_record(
    patient_data: Dict[str, Any],
    lab_id: int,
    db: Optional[Session] = None,
    max_retries: int = 5,
    allow_legacy_id: bool = False,
) -> Patient:
    """Creates and persists a new Patient record in the central database.

    If patient_id is omitted or empty, automatically generates a unique sequential
    PAT-YYYY-NNNN formatted ID in the backend with concurrency locking and collision retries.
    """
    close_session = False
    if db is None:
        db = SessionLocal()
        close_session = True

    try:
        raw_id = patient_data.get("patient_id")
        year = datetime.now(timezone.utc).year

        # Helper to construct model attributes
        symptoms = patient_data.get("symptoms", [])
        if isinstance(symptoms, list):
            symptoms_str = json.dumps(symptoms)
        else:
            symptoms_str = str(symptoms) if symptoms else None

        fam_hist = patient_data.get("family_history")
        fam_hist_str = json.dumps(fam_hist) if isinstance(fam_hist, dict) else None

        # Determine patient_id
        if not raw_id or str(raw_id).strip().upper() in ("", "AUTO", "NONE", "NULL"):
            # Backend auto-generation with process-level locking and database collision-safe retries
            with _patient_id_lock:
                for attempt in range(max_retries):
                    candidate_id = generate_next_patient_id(db, year=year)
                    existing = db.query(Patient).filter(Patient.patient_id == candidate_id).first()
                    if existing:
                        continue

                    new_pat = Patient(
                        patient_id=candidate_id,
                        lab_id=lab_id,
                        full_name=patient_data.get("full_name", "").strip(),
                        dob=patient_data.get("dob"),
                        age=patient_data.get("age"),
                        gender=patient_data.get("gender", "Other"),
                        clinical_indication=patient_data.get("clinical_indication") or "Clinical evaluation",
                        symptoms_json=symptoms_str,
                        family_history_json=fam_hist_str,
                        sample_id=patient_data.get("sample_id"),
                        accession_number=patient_data.get("accession_number"),
                        default_vcf_name=patient_data.get("default_vcf_name"),
                        is_demo=bool(patient_data.get("is_demo", False)),
                        created_at=datetime.now(timezone.utc),
                    )
                    try:
                        db.add(new_pat)
                        db.commit()
                        db.refresh(new_pat)
                        return new_pat
                    except IntegrityError as ie:
                        db.rollback()
                        logger.warning(
                            f"Patient ID collision on '{candidate_id}', retrying ({attempt + 1}/{max_retries}): {ie}"
                        )
                raise RuntimeError(f"Failed to generate a unique Patient ID after {max_retries} attempts.")
        else:
            pat_id = str(raw_id).strip().upper()
            if not PATIENT_ID_PATTERN.match(pat_id) and not allow_legacy_id:
                raise ValueError(
                    f"Invalid Patient ID '{pat_id}'. Patient ID must follow the standardized format PAT-YYYY-NNNN (e.g. PAT-{year}-0001)."
                )

            existing = db.query(Patient).filter(Patient.patient_id == pat_id).first()
            if existing:
                raise ValueError(f"Patient with ID '{pat_id}' already exists.")

            new_pat = Patient(
                patient_id=pat_id,
                lab_id=lab_id,
                full_name=patient_data.get("full_name", "").strip(),
                dob=patient_data.get("dob"),
                age=patient_data.get("age"),
                gender=patient_data.get("gender", "Other"),
                clinical_indication=patient_data.get("clinical_indication") or "Clinical evaluation",
                symptoms_json=symptoms_str,
                family_history_json=fam_hist_str,
                sample_id=patient_data.get("sample_id"),
                accession_number=patient_data.get("accession_number"),
                default_vcf_name=patient_data.get("default_vcf_name"),
                is_demo=bool(patient_data.get("is_demo", False)),
                created_at=datetime.now(timezone.utc),
            )
            db.add(new_pat)
            db.commit()
            db.refresh(new_pat)
            return new_pat
    finally:
        if close_session:
            db.close()


# ============================================================
# VCF Case CRUD & Atomic Sequential ID Operations
# ============================================================


def generate_next_case_id(db: Session, year: Optional[int] = None) -> str:
    """Generates the next sequential, unique Case ID in the format CASE-YYYY-NNNN.

    Database-backed, concurrency-resistant, independent of in-memory counters.
    """
    if year is None:
        year = datetime.now(timezone.utc).year
    prefix = f"CASE-{year}-"

    # Query all existing case_ids matching this year
    is_sqlite = db.bind and db.bind.dialect.name == "sqlite"
    query = db.query(VCFCase.case_id).filter(VCFCase.case_id.like(f"{prefix}%"))
    if not is_sqlite:
        try:
            query = query.with_for_update()
        except Exception:
            pass

    existing_cases = query.all()

    max_seq = 0
    for (cid,) in existing_cases:
        if cid and cid.startswith(prefix):
            suffix = cid[len(prefix) :]
            try:
                val = int(suffix)
                if val > max_seq:
                    max_seq = val
            except ValueError:
                pass

    next_seq = max_seq + 1
    return f"{prefix}{next_seq:04d}"


def create_vcf_case(
    case_data: Dict[str, Any],
    user_id: int,
    lab_id: int,
    db: Optional[Session] = None,
    max_retries: int = 5,
) -> VCFCase:
    """Creates and persists a VCFCase with collision-safe retry mechanism."""
    close_session = False
    if db is None:
        db = SessionLocal()
        close_session = True

    try:
        year = datetime.now(timezone.utc).year

        # 1. Check for existing case to allow idempotent re-analysis without duplicate records
        target_case_id = case_data.get("case_id")
        if target_case_id:
            existing_case = db.query(VCFCase).filter(VCFCase.case_id == target_case_id).first()
            if existing_case:
                summary_counts = case_data.get("summary_counts", {})
                results = case_data.get("results", [])

                existing_case.patient_id = case_data.get("patient_id", existing_case.patient_id)
                existing_case.lab_id = lab_id
                existing_case.user_id = user_id
                existing_case.vcf_filename = case_data.get("vcf_filename", existing_case.vcf_filename)
                existing_case.file_storage_path = case_data.get("file_storage_path", existing_case.file_storage_path)
                existing_case.file_hash_sha256 = case_data.get("file_hash_sha256", existing_case.file_hash_sha256)
                existing_case.file_size_bytes = case_data.get("file_size_bytes", existing_case.file_size_bytes)
                existing_case.reference_assembly = case_data.get("reference_assembly", existing_case.reference_assembly)
                existing_case.validation_status = case_data.get("validation_status", existing_case.validation_status)
                existing_case.analysis_status = case_data.get("analysis_status", "completed")
                existing_case.is_partial = bool(case_data.get("is_partial", False))
                existing_case.total_variants = case_data.get("total_variants", len(results))
                existing_case.high_priority_count = summary_counts.get("high_priority", case_data.get("high_priority_count", 0))
                existing_case.standard_count = summary_counts.get("standard", case_data.get("standard_count", 0))
                existing_case.uncertain_count = summary_counts.get("uncertain", case_data.get("uncertain_count", 0))
                existing_case.conflict_count = summary_counts.get("conflicts", case_data.get("conflict_count", 0))
                existing_case.summary_counts_json = json.dumps(summary_counts) if isinstance(summary_counts, dict) else summary_counts
                existing_case.results_json = json.dumps(results) if isinstance(results, list) else results
                existing_case.evidence_sources_json = json.dumps(case_data.get("evidence_sources", [])) if isinstance(case_data.get("evidence_sources"), list) else case_data.get("evidence_sources")
                existing_case.manual_review_flags_json = json.dumps(case_data.get("manual_review_flags", [])) if isinstance(case_data.get("manual_review_flags"), list) else case_data.get("manual_review_flags")
                existing_case.clinical_notes = case_data.get("clinical_notes", existing_case.clinical_notes)
                existing_case.report_version = case_data.get("report_version", existing_case.report_version)
                existing_case.snapshot_json = json.dumps(case_data.get("snapshot", {})) if isinstance(case_data.get("snapshot"), dict) else case_data.get("snapshot")
                existing_case.error_message = case_data.get("error_message")
                if "is_demo" in case_data:
                    existing_case.is_demo = bool(case_data["is_demo"])
                existing_case.updated_at = datetime.now(timezone.utc)

                # Ensure GenomicFile is linked/updated
                file_rec = db.query(GenomicFile).filter(GenomicFile.case_id == existing_case.case_id).first()
                if not file_rec and (existing_case.file_storage_path or (existing_case.vcf_filename and existing_case.vcf_filename != "unnamed.vcf")):
                    orig_filename = existing_case.vcf_filename or "sample.vcf"
                    file_rec = GenomicFile(
                        file_id=f"FILE-{existing_case.case_id}",
                        case_id=existing_case.case_id,
                        patient_id=existing_case.patient_id,
                        lab_id=lab_id,
                        user_id=user_id,
                        original_filename=orig_filename,
                        file_storage_path=existing_case.file_storage_path or f"{existing_case.case_id}/{orig_filename}",
                        file_format="VCF",
                        file_size_bytes=existing_case.file_size_bytes or 0,
                        file_hash_sha256=existing_case.file_hash_sha256 or "unknown",
                        reference_assembly=existing_case.reference_assembly or "GRCh38",
                        validation_status=existing_case.validation_status or "VALID",
                        is_orphaned=False,
                        created_at=existing_case.created_at,
                    )
                    db.add(file_rec)
                    db.flush()

                file_record_id = file_rec.id if file_rec else None

                # Clean prior variant rows to avoid duplication
                prior_variants = db.query(CaseVariant).filter(CaseVariant.case_id == existing_case.case_id).all()
                for pv in prior_variants:
                    db.delete(pv)
                db.flush()

                # Insert updated normalized variants
                if isinstance(results, list) and len(results) > 0:
                    for v in results:
                        if isinstance(v, dict):
                            chrom = v.get("chromosome") or v.get("chrom")
                            pos = v.get("position") or v.get("pos")
                            ref = v.get("ref")
                            alt = v.get("alt")
                            gene = v.get("gene")
                            var_name = v.get("variant_name") or v.get("name") or (f"{chrom}:{pos}_{ref}>{alt}" if chrom and pos else None)
                            acmg_data = v.get("acmg_rules") or v.get("acmg_criteria") or v.get("acmg_evidence")
                            acmg_json = json.dumps(acmg_data) if isinstance(acmg_data, (list, dict)) else (str(acmg_data) if acmg_data else None)

                            variant_row = CaseVariant(
                                case_id=existing_case.case_id,
                                file_id=file_record_id,
                                patient_id=existing_case.patient_id,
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
                                created_at=datetime.now(timezone.utc),
                            )
                            db.add(variant_row)

                audit_entry = AuditLog(
                    event_type="CASE_REANALYZED",
                    entity_type="VCF_CASE",
                    entity_id=existing_case.case_id,
                    lab_id=lab_id,
                    user_id=user_id,
                    action_details_json=json.dumps({
                        "patient_id": existing_case.patient_id,
                        "vcf_filename": existing_case.vcf_filename,
                        "total_variants": existing_case.total_variants,
                        "status": existing_case.analysis_status,
                    }),
                    ip_address="127.0.0.1",
                )
                db.add(audit_entry)

                db.commit()
                db.refresh(existing_case)
                return existing_case

        # 2. Case creation with collision-safe retry
        for attempt in range(max_retries):
            if attempt == 0 and case_data.get("case_id"):
                case_id = case_data["case_id"]
            else:
                case_id = generate_next_case_id(db, year=year)

            summary_counts = case_data.get("summary_counts", {})
            results = case_data.get("results", [])

            new_case = VCFCase(
                case_id=case_id,
                patient_id=case_data["patient_id"],
                lab_id=lab_id,
                user_id=user_id,
                vcf_filename=case_data.get("vcf_filename", "unnamed.vcf"),
                file_storage_path=case_data.get("file_storage_path"),
                file_hash_sha256=case_data.get("file_hash_sha256"),
                file_size_bytes=case_data.get("file_size_bytes"),
                reference_assembly=case_data.get("reference_assembly", "GRCh38"),
                validation_status=case_data.get("validation_status", "VALID"),
                analysis_status=case_data.get("analysis_status", "completed"),
                is_partial=bool(case_data.get("is_partial", False)),
                total_variants=case_data.get("total_variants", len(results)),
                high_priority_count=summary_counts.get("high_priority", case_data.get("high_priority_count", 0)),
                standard_count=summary_counts.get("standard", case_data.get("standard_count", 0)),
                uncertain_count=summary_counts.get("uncertain", case_data.get("uncertain_count", 0)),
                conflict_count=summary_counts.get("conflicts", case_data.get("conflict_count", 0)),
                summary_counts_json=json.dumps(summary_counts) if isinstance(summary_counts, dict) else summary_counts,
                results_json=json.dumps(results) if isinstance(results, list) else results,
                evidence_sources_json=json.dumps(case_data.get("evidence_sources", []))
                if isinstance(case_data.get("evidence_sources"), list)
                else case_data.get("evidence_sources"),
                manual_review_flags_json=json.dumps(case_data.get("manual_review_flags", []))
                if isinstance(case_data.get("manual_review_flags"), list)
                else case_data.get("manual_review_flags"),
                clinical_notes=case_data.get("clinical_notes"),
                report_version=case_data.get("report_version", "1.0.0"),
                snapshot_json=json.dumps(case_data.get("snapshot", {}))
                if isinstance(case_data.get("snapshot"), dict)
                else case_data.get("snapshot"),
                error_message=case_data.get("error_message"),
                is_demo=bool(case_data.get("is_demo", False)),
                created_at=datetime.now(timezone.utc),
            )

            try:
                db.add(new_case)
                db.flush()

                # Atomically record GenomicFile if file exists
                file_record_id = None
                if new_case.file_storage_path or (new_case.vcf_filename and new_case.vcf_filename != "unnamed.vcf"):
                    orig_filename = new_case.vcf_filename or "sample.vcf"
                    file_rec = GenomicFile(
                        file_id=f"FILE-{new_case.case_id}",
                        case_id=new_case.case_id,
                        patient_id=new_case.patient_id,
                        lab_id=lab_id,
                        user_id=user_id,
                        original_filename=orig_filename,
                        file_storage_path=new_case.file_storage_path or f"{new_case.case_id}/{orig_filename}",
                        file_format="VCF",
                        file_size_bytes=new_case.file_size_bytes or 0,
                        file_hash_sha256=new_case.file_hash_sha256 or "unknown",
                        reference_assembly=new_case.reference_assembly or "GRCh38",
                        validation_status=new_case.validation_status or "VALID",
                        is_orphaned=False,
                        created_at=new_case.created_at,
                    )
                    db.add(file_rec)
                    db.flush()
                    file_record_id = file_rec.id

                # Atomically record normalized variants into case_variants table
                if isinstance(results, list) and len(results) > 0:
                    for v in results:
                        if isinstance(v, dict):
                            chrom = v.get("chromosome") or v.get("chrom")
                            pos = v.get("position") or v.get("pos")
                            ref = v.get("ref")
                            alt = v.get("alt")
                            gene = v.get("gene")
                            var_name = v.get("variant_name") or v.get("name") or (f"{chrom}:{pos}_{ref}>{alt}" if chrom and pos else None)
                            acmg_data = v.get("acmg_rules") or v.get("acmg_criteria") or v.get("acmg_evidence")
                            acmg_json = json.dumps(acmg_data) if isinstance(acmg_data, (list, dict)) else (str(acmg_data) if acmg_data else None)

                            variant_row = CaseVariant(
                                case_id=new_case.case_id,
                                file_id=file_record_id,
                                patient_id=new_case.patient_id,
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
                                created_at=new_case.created_at,
                            )
                            db.add(variant_row)

                # Record audit trail
                audit_entry = AuditLog(
                    event_type="CASE_CREATED",
                    entity_type="VCF_CASE",
                    entity_id=new_case.case_id,
                    lab_id=lab_id,
                    user_id=user_id,
                    action_details_json=json.dumps({
                        "patient_id": new_case.patient_id,
                        "vcf_filename": new_case.vcf_filename,
                        "total_variants": new_case.total_variants,
                        "status": new_case.analysis_status,
                    }),
                    ip_address="127.0.0.1",
                )
                db.add(audit_entry)

                db.commit()
                db.refresh(new_case)
                return new_case
            except Exception as exc:
                db.rollback()
                if attempt == max_retries - 1:
                    raise exc
                logger.warning(
                    f"Case ID collision on '{case_id}' (attempt {attempt + 1}/{max_retries}): {exc}. Retrying..."
                )
    finally:
        if close_session:
            db.close()


def get_vcf_case_by_id(
    case_id: str, lab_id: Optional[int] = None, db: Optional[Session] = None
) -> Optional[VCFCase]:
    """Retrieves a single saved VCFCase by Case ID with tenant isolation."""
    if not case_id:
        return None
    close_session = False
    if db is None:
        db = SessionLocal()
        close_session = True

    try:
        query = db.query(VCFCase).filter(VCFCase.case_id == case_id)
        if lab_id is not None:
            query = query.filter(VCFCase.lab_id == lab_id)
        return query.first()
    except Exception as err:
        logger.warning(f"Error querying VCF case '{case_id}': {err}")
        return None
    finally:
        if close_session:
            db.close()


def list_vcf_cases(
    lab_id: Optional[int] = None,
    page: int = 1,
    limit: int = 50,
    patient_id: Optional[str] = None,
    status: Optional[str] = None,
    search: Optional[str] = None,
    db: Optional[Session] = None,
) -> Tuple[List[VCFCase], int]:
    """Lists saved VCF cases with pagination, search, and tenant isolation."""
    close_session = False
    if db is None:
        db = SessionLocal()
        close_session = True

    try:
        query = db.query(VCFCase)
        if lab_id is not None:
            query = query.filter(VCFCase.lab_id == lab_id)

        if patient_id:
            query = query.filter(VCFCase.patient_id == patient_id.strip())

        if status:
            query = query.filter(VCFCase.analysis_status == status.strip())

        if search:
            search_pattern = f"%{search.strip()}%"
            query = query.filter(
                or_(
                    VCFCase.case_id.ilike(search_pattern),
                    VCFCase.vcf_filename.ilike(search_pattern),
                    VCFCase.patient_id.ilike(search_pattern),
                )
            )

        total = query.count()
        page = max(1, page)
        limit = min(max(1, limit), 100)
        offset = (page - 1) * limit

        cases = query.order_by(VCFCase.created_at.desc()).offset(offset).limit(limit).all()
        return cases, total
    except Exception as err:
        logger.warning(f"Error listing VCF cases: {err}")
        return [], 0
    finally:
        if close_session:
            db.close()
