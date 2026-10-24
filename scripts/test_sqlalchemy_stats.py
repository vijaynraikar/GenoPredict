import sys
from sqlalchemy import create_engine, func, case, and_, or_
from sqlalchemy.orm import sessionmaker

from backend.database.models import CaseVariant, VCFCase, GenomicFile, Report, Patient

engine = create_engine('sqlite:///trained_models/genomeai_lis.db')
Session = sessionmaker(bind=engine)
db = Session()

lab_id = 1

cv_base = db.query(CaseVariant).join(VCFCase, CaseVariant.case_id == VCFCase.case_id)
if lab_id:
    cv_base = cv_base.filter(VCFCase.lab_id == lab_id)

variant_summary_raw = cv_base.with_entities(
    func.count(CaseVariant.id).label("total_parsed"),
    func.sum(case((and_(CaseVariant.gene.isnot(None), CaseVariant.gene != ""), 1), else_=0)).label("annotated"),
    func.sum(case((or_(CaseVariant.gene.is_(None), CaseVariant.gene == ""), 1), else_=0)).label("unannotated"),
    func.sum(case((and_(CaseVariant.clinical_significance.isnot(None), CaseVariant.clinical_significance != ""), 1), else_=0)).label("clinvar_annotated"),
    func.sum(case((CaseVariant.annotation_json.like('%"reference_status": "MATCH"%'), 1), else_=0)).label("ref_match"),
    func.sum(case((CaseVariant.annotation_json.like('%"reference_status": "MISMATCH"%'), 1), else_=0)).label("ref_mismatch"),
).first()

print("Parsed variant summary:", variant_summary_raw)
print("total:", variant_summary_raw.total_parsed)
print("annotated:", variant_summary_raw.annotated)
print("unannotated:", variant_summary_raw.unannotated)
print("clinvar:", variant_summary_raw.clinvar_annotated)
print("ref_match:", variant_summary_raw.ref_match)
print("ref_mismatch:", variant_summary_raw.ref_mismatch)

db.close()
