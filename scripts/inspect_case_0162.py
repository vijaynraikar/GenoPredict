import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import json
from backend.database.connection import SessionLocal
from backend.database.models import VCFCase, Patient, CaseVariant, GenomicFile

db = SessionLocal()
print("=== Case CASE-2026-0162 ===")
case = db.query(VCFCase).filter(VCFCase.case_id == "CASE-2026-0162").first()
if case:
    print(f"Case: id={case.id}, case_id={case.case_id}, patient_id={case.patient_id}, vcf={case.vcf_filename}")
    print(f"clinical_notes: {case.clinical_notes}")
    print(f"total_variants: {case.total_variants}")
    print(f"high_priority_count: {case.high_priority_count}")
    print(f"files count: {len(case.files)}")
    for gf in case.files:
        print(f"  GenomicFile: id={gf.file_id}, orig_name={gf.original_filename}, size={gf.file_size_bytes}, hash={gf.file_hash_sha256}, path={gf.file_storage_path}")
    print(f"Relational variants count: {len(case.variants)}")
    for v in case.variants:
        print(f"  Variant: id={v.id}, chrom={v.chromosome}, pos={v.position}, ref={v.ref}, alt={v.alt}, gene={v.gene}, clinsig={v.clinical_significance}, priority={v.priority_tier}, clinvar={v.clinvar_id}")
    if case.snapshot_json:
        print(f"snapshot_json length: {len(case.snapshot_json)}")
        try:
            sj = json.loads(case.snapshot_json)
            print(f"snapshot_json type: {type(sj)}")
            if isinstance(sj, dict):
                for k, val in sj.items():
                    print(f"  snapshot[{k}]: {str(val)[:150]}")
        except Exception as e:
            print("snapshot error:", e)
    if case.results_json:
        print(f"results_json length: {len(case.results_json)}")
        try:
            rj = json.loads(case.results_json)
            if isinstance(rj, list):
                print(f"results_json variant count: {len(rj)}")
                for item in rj:
                    print("  rj item:", {k: item.get(k) for k in ["gene", "chromosome", "chrom", "position", "pos", "ref", "alt", "variant_type", "clinical_significance"]})
                    if "cnn_analysis" in item:
                        ca = item["cnn_analysis"]
                        print("    cnn_analysis:", ca.get("status"), ca.get("reason"), ca.get("is_eligible"))
        except Exception as e:
            print("results_json error:", e)
else:
    print("Case CASE-2026-0162 NOT FOUND!")

print("\n=== Patient PAT-2026-0001 ===")
patient = db.query(Patient).filter(Patient.patient_id == "PAT-2026-0001").first()
if patient:
    print(f"Patient: id={patient.id}, patient_id={patient.patient_id}, name={patient.full_name}, dob={patient.dob}, age={patient.age}, gender={patient.gender}")
    print(f"clinical_indication: {patient.clinical_indication}")
    print(f"symptoms_json: {patient.symptoms_json}")
    print(f"family_history_json: {patient.family_history_json}")
    print(f"timeline_json: {patient.timeline_json}")
    print(f"default_vcf_name: {patient.default_vcf_name}")
else:
    print("Patient PAT-2026-0001 NOT FOUND!")

print("\n=== ALL Patients in DB ===")
for p in db.query(Patient).all():
    print(f"Patient {p.patient_id}: Name='{p.full_name}', DOB={p.dob}, Age={p.age}, Gender={p.gender}, Indication='{p.clinical_indication}'")

print("\n=== ALL Cases in DB ===")
for c in db.query(VCFCase).all():
    print(f"Case {c.case_id}: Patient={c.patient_id}, VCF={c.vcf_filename}, total_variants={c.total_variants}")

db.close()
