import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import json
import hashlib
from backend.database.connection import SessionLocal
from backend.database.models import VCFCase, Patient, CaseVariant, GenomicFile, ActivityLog
from backend.preprocessing.vcf_parser import VCFParser
from backend.services.variant_annotation_service import get_variant_annotator
from backend.services.variant_prioritization_service import get_variant_prioritizer

db = SessionLocal()

print("=" * 60)
print("1. INSPECTING DATABASE RECORD FOR CASE-2026-0169")
print("=" * 60)

case = db.query(VCFCase).filter(VCFCase.case_id == "CASE-2026-0169").first()
if not case:
    print("ERROR: Case CASE-2026-0169 NOT FOUND in database!")
    # Check all cases to see what exists
    print("Available cases in DB:")
    for c in db.query(VCFCase).all():
        print(f" - {c.case_id} (Patient: {c.patient_id}, VCF: {c.vcf_filename}, total_variants: {c.total_variants}, analysis_status: {c.analysis_status})")
else:
    print(f"Case ID: {case.case_id}")
    print(f"Database ID: {case.id}")
    print(f"Lab ID: {case.lab_id}")
    print(f"Patient ID: {case.patient_id}")
    print(f"VCF Filename: {case.vcf_filename}")
    print(f"File Storage Path: {case.file_storage_path}")
    print(f"File SHA-256: {case.file_hash_sha256}")
    print(f"File Size Bytes: {case.file_size_bytes}")
    print(f"Reference Assembly: {case.reference_assembly}")
    print(f"Validation Status: {case.validation_status}")
    print(f"Analysis Status: {case.analysis_status}")
    print(f"Is Partial: {case.is_partial}")
    print(f"Total Variants: {case.total_variants}")
    print(f"High Priority Count: {case.high_priority_count}")
    print(f"Standard Count: {case.standard_count}")
    print(f"Uncertain Count: {case.uncertain_count}")
    print(f"Conflict Count: {case.conflict_count}")
    print(f"Clinical Notes: {case.clinical_notes}")
    print(f"Summary Counts JSON: {case.summary_counts_json}")
    print(f"Results JSON: {case.results_json[:300] if case.results_json else 'None'}")
    print(f"Snapshot JSON: {case.snapshot_json[:300] if case.snapshot_json else 'None'}")
    print(f"Created At: {case.created_at}")
    print(f"Updated At: {case.updated_at}")

    # Inspect linked files
    print(f"\nLinked GenomicFiles count: {len(case.files)}")
    for gf in case.files:
        print(f" - File ID: {gf.file_id}, Orig: {gf.original_filename}, Format: {gf.file_format}, Status: {gf.validation_status}, Size: {gf.file_size_bytes}, Hash: {gf.file_hash_sha256}, Path: {gf.file_storage_path}")

    # Inspect relational variants
    print(f"\nLinked Relational Variants count: {len(case.variants)}")
    for v in case.variants:
        print(f" - ID: {v.id}, Case: {v.case_id}, Chrom: {v.chromosome}, Pos: {v.position}, Ref: {v.ref}, Alt: {v.alt}, Gene: {v.gene}, Clinsig: {v.clinical_significance}, Tier: {v.priority_tier}, ClinVar: {v.clinvar_id}")

    # Also check if any CaseVariant exists with case_id == 'CASE-2026-0169' or case.id
    vars_by_code = db.query(CaseVariant).filter(CaseVariant.case_id == case.case_id).all()
    vars_by_num = db.query(CaseVariant).filter(CaseVariant.case_id == str(case.id)).all()
    print(f"CaseVariant query by case_id string ('{case.case_id}'): {len(vars_by_code)}")
    print(f"CaseVariant query by case id int string ('{case.id}'): {len(vars_by_num)}")

    # Check Patient record
    print(f"\nLinked Patient ({case.patient_id}):")
    pat = case.patient or db.query(Patient).filter(Patient.patient_id == case.patient_id).first()
    if pat:
        print(f" Name: {pat.full_name}, Age: {pat.age}, Sex: {pat.gender}, DOB: {pat.dob}")
        print(f" Indication: {pat.clinical_indication}")
        print(f" Accession: {pat.accession_number}, Sample: {pat.sample_id}")
    else:
        print(" Patient NOT FOUND!")

    # Check Activity Logs for this case
    print(f"\nActivity Logs for {case.case_id}:")
    logs = db.query(ActivityLog).filter(
        (ActivityLog.case_id == case.case_id) | (ActivityLog.entity_id == case.case_id)
    ).all()
    print(f" Total logs found: {len(logs)}")
    for log in logs:
        print(f" - [{log.created_at}] Action: {log.action_type}, Status: {log.status}, Category: {log.error_category}, Details: {log.metadata_json}")

print("\n" + "=" * 60)
print("2. VERIFYING VCF FILE EXISTENCE, CHECKSUM, AND RECORDS")
print("=" * 60)

candidate_paths = []
if case and case.file_storage_path:
    candidate_paths.append(("Case Storage Path", case.file_storage_path))

demo_vcf_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "backend", "demo_data", "vcfs", "demo_hereditary_cancer.vcf")
candidate_paths.append(("Default Demo Path", demo_vcf_path))

for label, p in candidate_paths:
    print(f"\nChecking [{label}]: {p}")
    if os.path.exists(p):
        with open(p, "rb") as f:
            content_bytes = f.read()
        sha = hashlib.sha256(content_bytes).hexdigest()
        size = len(content_bytes)
        text = content_bytes.decode("utf-8", errors="replace")
        lines = text.splitlines()
        header_lines = [l for l in lines if l.startswith("#")]
        variant_lines = [l for l in lines if not l.startswith("#") and l.strip()]

        print(f"  EXISTS! Size: {size} bytes, SHA-256: {sha}")
        print(f"  Total lines: {len(lines)}")
        print(f"  Header lines: {len(header_lines)}")
        print(f"  Non-header variant lines: {len(variant_lines)}")
        print("  Variant lines:")
        for idx, vl in enumerate(variant_lines, 1):
            print(f"   {idx}. {vl}")

        print("\n3. RUNNING VCF PARSER ON THIS FILE:")
        parser = VCFParser()
        parse_result = parser.parse_bytes(content_bytes, filename=os.path.basename(p))
        print(f"  Parser Total Records: {parse_result.total_records}")
        print(f"  Parser Valid Records Count: {parse_result.valid_records_count}")
        print(f"  Parser SNV Count: {parse_result.snv_count}")
        print(f"  Parser InDel Count: {parse_result.indel_count}")
        print(f"  Parser Errors Count: {len(parse_result.errors)}")
        print(f"  Parser Warnings Count: {len(parse_result.warnings)}")
        if parse_result.errors:
            print(f"  Parser Errors: {parse_result.errors}")
        if parse_result.warnings:
            print(f"  Parser Warnings: {parse_result.warnings}")
        for idx, pv in enumerate(parse_result.records, 1):
            print(f"   Parsed {idx}: {pv.get('chrom')}:{pv.get('pos')} {pv.get('ref')}> {pv.get('alt')} ID={pv.get('id')} FILTER={pv.get('filter')} Status={pv.get('validation_status')}")

        print("\n  RUNNING ANNOTATOR AND PRIORITIZER:")
        try:
            annotator = get_variant_annotator()
            prioritizer = get_variant_prioritizer()
            import asyncio

            async def annotate_all():
                annotated = []
                for pv in parse_result.records:
                    ann = await annotator.annotate_variant(pv)
                    prio = prioritizer.prioritize_variant(ann)
                    annotated.append((pv, ann, prio))
                return annotated

            results = asyncio.run(annotate_all())
            print(f"  Annotation & Prioritization Success! Count: {len(results)}")
            for idx, (pv, av, prio) in enumerate(results, 1):
                gene = (av.get('gene') or {}).get('symbol') or (av.get('local_knowledge') or {}).get('gene') or pv.get('info', {}).get('GENE')
                clinsig = (av.get('clinvar') or {}).get('clinical_significance') or (av.get('local_knowledge') or {}).get('clinical_significance') or pv.get('info', {}).get('CLNSIG')
                tier = prio.get('priority_category')
                reasons = prio.get('priority_reasons', [])
                print(f"   Variant {idx}: {pv.get('chrom')}:{pv.get('pos')} Gene={gene}, Clinsig={clinsig}, Tier={tier}, Reasons={reasons}")
        except Exception as e:
            print(f"  Pipeline error: {e}")
            import traceback
            traceback.print_exc()
    else:
        print(f"  DOES NOT EXIST at {p}")

db.close()
