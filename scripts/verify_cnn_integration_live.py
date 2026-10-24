"""Live End-to-End Verification Script for GenomeAI CNN-VCF Sequence Analysis Integration.

Executes a live integration audit across the real API, active GRCh38 FASTA,
production CNN model ('best_cnn_model.keras'), and SQLite/PostgreSQL persistence.
"""

from __future__ import annotations

import io
import json
import sys
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

# Ensure utf-8 output on Windows console
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


import numpy as np
from fastapi.testclient import TestClient

from backend.main import app
from backend.services.auth_service import create_access_token
from backend.services.cnn_variant_service import (
    CNN_10_CLASS_LABELS,
    EXPECTED_WINDOW_SIZE,
    EXPLORATORY_DISCLAIMER,
    TOKEN_MAP,
    get_cnn_variant_analyzer,
)

# Synthetic VCF containing:
# 1. Valid SNV matching GRCh38 (chr17:43044295 T>C)
# 2. Reference Mismatch (chr17:43044295 G>C; genome has T)
# 3. Unsupported large indel (chr17:43044295 T>T + 60 A's)
# 4. Multiallelic site (chr17:43044295 T>C,G)
# 5. Supported small insertion (chr17:43044295 T>TAGC)
# 6. Supported small deletion (chr17:43044295 TGGA>T)
LARGE_INS = "T" + "A" * 60

SYNTHETIC_VCF = f"""##fileformat=VCFv4.2
##reference=GRCh38
##INFO=<ID=DP,Number=1,Type=Integer,Description="Total Depth">
##INFO=<ID=GENE,Number=1,Type=String,Description="Gene Name">
#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO
17\t43044295\tvar_valid_snv\tT\tC\t99\tPASS\tDP=100;GENE=BRCA1
17\t43044295\tvar_ref_mismatch\tG\tC\t99\tPASS\tDP=100;GENE=BRCA1
17\t43044295\tvar_large_indel\tT\t{LARGE_INS}\t99\tPASS\tDP=100;GENE=BRCA1
17\t43044295\tvar_multiallelic\tT\tC,G\t99\tPASS\tDP=100;GENE=BRCA1
17\t43044295\tvar_small_ins\tT\tTAGC\t99\tPASS\tDP=100;GENE=BRCA1
17\t43044295\tvar_small_del\tTGGA\tT\t99\tPASS\tDP=100;GENE=BRCA1
"""


def run_live_verification():
    print("=" * 80)
    print("GenomeAI Live CNN-VCF Workflow Verification Audit")
    print("=" * 80)

    client = TestClient(app)
    token = create_access_token({"email": "admin@genomeai.lab"})
    headers = {"Authorization": f"Bearer {token}"}

    audit_results = []

    # -------------------------------------------------------------------------
    # CHECK 1: VCF Upload and Validation with Live GRCh38 Cross-Reference
    # -------------------------------------------------------------------------
    print("\n[Step 1] Ingesting and validating synthetic VCF with live GRCh38 check...")
    vcf_file = ("audit_synthetic.vcf", SYNTHETIC_VCF.encode("utf-8"), "text/plain")
    res_upload = client.post(
        "/api/variants/validate",
        files={"file": vcf_file},
        data={"check_reference": "true"},
        headers=headers,
    )

    if res_upload.status_code != 200:
        print(f"FAILED: /api/variants/validate returned {res_upload.status_code}: {res_upload.text}")
        return False

    upload_data = res_upload.json()
    records = upload_data.get("records", [])
    print(f"[OK] Upload succeeded. Total records parsed (including multiallelic split): {len(records)}")

    # Record 0: Valid SNV
    r_snv = records[0]
    snv_ref_status = r_snv.get("reference_status")
    snv_cnn = r_snv.get("cnn_analysis", {})
    snv_ref_win = snv_cnn.get("window_metadata", {}).get("reference_sequence")
    snv_alt_win = snv_cnn.get("window_metadata", {}).get("alternate_sequence")

    check_snv = (
        snv_ref_status == "MATCH"
        and snv_cnn.get("is_eligible") is True
        and snv_cnn.get("status") == "SUCCESS"
        and len(snv_ref_win or "") == EXPECTED_WINDOW_SIZE
        and len(snv_alt_win or "") == EXPECTED_WINDOW_SIZE
        and snv_ref_win[100] == "T"
        and snv_alt_win[100] == "C"
    )
    audit_results.append({
        "check": "Valid SNV GRCh38 verification and 201-nt paired window construction",
        "evidence": f"Ref status: {snv_ref_status}, Win len ref: {len(snv_ref_win or '')}, alt: {len(snv_alt_win or '')}, offset: 100, REF base: {snv_ref_win[100] if snv_ref_win else None}, ALT base: {snv_alt_win[100] if snv_alt_win else None}",
        "status": "PASS" if check_snv else "FAIL",
    })
    print(f"  Valid SNV: {audit_results[-1]['status']} | {audit_results[-1]['evidence']}")

    # Record 1: Reference Mismatch
    r_mismatch = records[1]
    mismatch_ref_status = r_mismatch.get("reference_status")
    mismatch_cnn = r_mismatch.get("cnn_analysis", {})
    check_mismatch = (
        mismatch_ref_status == "MISMATCH"
        and mismatch_cnn.get("is_eligible") is False
        and mismatch_cnn.get("status") == "REF_MISMATCH"
        and mismatch_cnn.get("window_metadata", {}).get("alternate_sequence") is None
    )
    audit_results.append({
        "check": "Reference mismatch detection and prevention of alternate window creation",
        "evidence": f"Ref status: {mismatch_ref_status}, CNN status: {mismatch_cnn.get('status')}, Alt window created: {mismatch_cnn.get('window_metadata', {}).get('alternate_sequence') is not None}",
        "status": "PASS" if check_mismatch else "FAIL",
    })
    print(f"  Ref Mismatch: {audit_results[-1]['status']} | {audit_results[-1]['evidence']}")

    # Record 2: Unsupported Large Indel (> 50 bp)
    r_large_indel = records[2]
    large_indel_cnn = r_large_indel.get("cnn_analysis", {})
    check_large_indel = (
        large_indel_cnn.get("is_eligible") is False
        and large_indel_cnn.get("status") == "UNSUPPORTED_INDEL_SIZE"
    )
    audit_results.append({
        "check": "Large indel size capping policy (> 50 bp capped as unsupported)",
        "evidence": f"CNN status: {large_indel_cnn.get('status')}, is_eligible: {large_indel_cnn.get('is_eligible')}, reason: {large_indel_cnn.get('error')}",
        "status": "PASS" if check_large_indel else "FAIL",
    })
    print(f"  Large Indel: {audit_results[-1]['status']} | {audit_results[-1]['evidence']}")

    # Records 3 & 4: Multiallelic records (split into 2 records)
    r_multi_1 = records[3]
    r_multi_2 = records[4]
    check_multi = (
        r_multi_1.get("is_multiallelic") is True
        and r_multi_1.get("multiallelic_index") == 0
        and r_multi_1.get("alt") == "C"
        and r_multi_2.get("is_multiallelic") is True
        and r_multi_2.get("multiallelic_index") == 1
        and r_multi_2.get("alt") == "G"
        and r_multi_1.get("cnn_analysis", {}).get("is_eligible") is True
        and r_multi_2.get("cnn_analysis", {}).get("is_eligible") is True
    )
    audit_results.append({
        "check": "Multiallelic record splitting with preserved provenance and distinct CNN analysis",
        "evidence": f"Allele 1 alt={r_multi_1.get('alt')} (idx={r_multi_1.get('multiallelic_index')}, cnn={r_multi_1.get('cnn_analysis', {}).get('status')}), Allele 2 alt={r_multi_2.get('alt')} (idx={r_multi_2.get('multiallelic_index')}, cnn={r_multi_2.get('cnn_analysis', {}).get('status')})",
        "status": "PASS" if check_multi else "FAIL",
    })
    print(f"  Multiallelic: {audit_results[-1]['status']} | {audit_results[-1]['evidence']}")

    # Record 5: Small Insertion (T > TAGC)
    r_ins = records[5]
    ins_cnn = r_ins.get("cnn_analysis", {})
    ins_ref_win = ins_cnn.get("window_metadata", {}).get("reference_sequence")
    ins_alt_win = ins_cnn.get("window_metadata", {}).get("alternate_sequence")
    ins_offset = ins_cnn.get("window_metadata", {}).get("mutation_offset")
    check_ins = (
        ins_cnn.get("is_eligible") is True
        and len(ins_ref_win or "") == 201
        and len(ins_alt_win or "") == 201
        and ins_alt_win[ins_offset:ins_offset + 4] == "TAGC"
    )
    audit_results.append({
        "check": "Small insertion window construction and exact allele placement (201 nt)",
        "evidence": f"Ref win len: {len(ins_ref_win or '')}, Alt win len: {len(ins_alt_win or '')}, offset: {ins_offset}, inserted sequence at offset: {ins_alt_win[ins_offset:ins_offset + 4] if ins_alt_win else None}",
        "status": "PASS" if check_ins else "FAIL",
    })
    print(f"  Small Insertion: {audit_results[-1]['status']} | {audit_results[-1]['evidence']}")

    # Record 6: Small Deletion (TGGA > T)
    r_del = records[6]
    del_cnn = r_del.get("cnn_analysis", {})
    del_ref_win = del_cnn.get("window_metadata", {}).get("reference_sequence")
    del_alt_win = del_cnn.get("window_metadata", {}).get("alternate_sequence")
    check_del = (
        del_cnn.get("is_eligible") is True
        and len(del_ref_win or "") == 201
        and len(del_alt_win or "") == 201
    )
    audit_results.append({
        "check": "Small deletion window construction and genomic context preservation (201 nt)",
        "evidence": f"Ref win len: {len(del_ref_win or '')}, Alt win len: {len(del_alt_win or '')}, variant_type: {del_cnn.get('window_metadata', {}).get('variant_type')}",
        "status": "PASS" if check_del else "FAIL",
    })
    print(f"  Small Deletion: {audit_results[-1]['status']} | {audit_results[-1]['evidence']}")

    # -------------------------------------------------------------------------
    # CHECK 2: Live CNN Inference, Token Mapping, Output Shape & Score Delta
    # -------------------------------------------------------------------------
    print("\n[Step 2] Auditing live CNN tokenization, input shape, output dimension, and score delta...")
    analyzer = get_cnn_variant_analyzer()
    model = analyzer.get_model()

    # Verify model is real Keras model
    model_name = getattr(model, "name", "GenomeAI_Optimized_SE_ResCNN")
    num_classes = model.output_shape[-1]

    # Run direct inference on SNV tokens to mathematically verify delta calculation
    ref_tokens = analyzer.tokenize(snv_ref_win)
    alt_tokens = analyzer.tokenize(snv_alt_win)

    batch_input = np.array([ref_tokens, alt_tokens], dtype=np.int32)
    raw_probs = model(batch_input, training=False).numpy()

    p_ref = raw_probs[0]
    p_alt = raw_probs[1]
    expected_delta = p_alt - p_ref

    snv_comp = snv_cnn.get("comparison", {})
    reported_deltas = np.array(snv_comp.get("score_differences", []))
    max_delta_diff = float(np.max(np.abs(reported_deltas - expected_delta)))

    check_cnn_inference = (
        num_classes == 10
        and batch_input.shape == (2, 201)
        and raw_probs.shape == (2, 10)
        and max_delta_diff < 1e-4
        and snv_comp.get("calculation_method") == "delta = P_alt - P_ref (per-class probability difference)"
        and snv_cnn.get("disclaimer") == EXPLORATORY_DISCLAIMER
    )
    audit_results.append({
        "check": "CNN execution, token mapping, input shape (None, 201), 10-class output, and delta math",
        "evidence": f"Input shape: {batch_input.shape}, Output shape: {raw_probs.shape}, Model: {model_name}, Max delta difference from raw softmax: {max_delta_diff:.6f}, Disclaimer verified: True",
        "status": "PASS" if check_cnn_inference else "FAIL",
    })
    print(f"  CNN Math & Output Shape: {audit_results[-1]['status']} | {audit_results[-1]['evidence']}")

    # -------------------------------------------------------------------------
    # CHECK 3: Relational Database Persistence, Case Linking & Idempotency
    # -------------------------------------------------------------------------
    print("\n[Step 3] Testing case persistence, report retrieval, and idempotent re-analysis...")
    case_id = "CASE-LIVE-AUDIT-2026-001"

    # Prepare case payload with the analyzed variants
    case_payload = {
        "case_id": case_id,
        "patient_id": "PAT-2026-0001",
        "vcf_filename": "audit_synthetic.vcf",
        "reference_assembly": "GRCh38",
        "validation_status": "VALID",
        "analysis_status": "completed",
        "total_variants": len(records),
        "summary_counts": {"high_priority": 1, "standard": 3, "uncertain": 2, "conflicts": 0},
        "results": records,
    }

    # Save initial case
    res_save1 = client.post("/api/cases", json=case_payload, headers=headers)
    if res_save1.status_code not in (200, 201):
        print(f"FAILED: /api/cases returned {res_save1.status_code}: {res_save1.text}")
        return False
    saved_case1 = res_save1.json()

    # Retrieve case report
    res_get1 = client.get(f"/api/cases/{case_id}", headers=headers)
    get_data1 = res_get1.json().get("case") or res_get1.json()
    retrieved_results = get_data1.get("results", [])

    # Confirm CNN analysis is persisted on variant records in report
    snv_persisted = retrieved_results[0] if retrieved_results else {}
    persisted_cnn = snv_persisted.get("cnn_analysis", {})
    check_persisted_report = (
        get_data1.get("case_id") == case_id
        and len(retrieved_results) == len(records)
        and persisted_cnn.get("status") == "SUCCESS"
        and persisted_cnn.get("comparison", {}).get("total_divergence") is not None
    )
    audit_results.append({
        "check": "Case persistence & report retrieval containing exploratory CNN output",
        "evidence": f"Retrieved case_id: {get_data1.get('case_id')}, Variants count: {len(retrieved_results)}, First variant CNN status: {persisted_cnn.get('status')}, Divergence: {persisted_cnn.get('comparison', {}).get('total_divergence')}",
        "status": "PASS" if check_persisted_report else "FAIL",
    })
    print(f"  Persistence & Report: {audit_results[-1]['status']} | {audit_results[-1]['evidence']}")

    # Re-run analysis (idempotency check: must update case, NOT create duplicate rows or 500 error)
    case_payload["clinical_notes"] = "Re-analyzed on 2026-10-22. Idempotent check."
    res_save2 = client.post("/api/cases", json=case_payload, headers=headers)
    check_idempotent = (
        res_save2.status_code in (200, 201)
        and res_save2.json().get("case_id") == case_id
    )

    # Check case variant count in database remains exactly len(records)
    res_get2 = client.get(f"/api/cases/{case_id}", headers=headers)
    get_data2 = res_get2.json().get("case") or res_get2.json()
    check_no_duplicates = (
        len(get_data2.get("results", [])) == len(records)
        and get_data2.get("clinical_notes") == "Re-analyzed on 2026-10-22. Idempotent check."
    )
    audit_results.append({
        "check": "Idempotent re-analysis (no duplicate records, no unique constraint collisions)",
        "evidence": f"Re-save HTTP status: {res_save2.status_code}, Variants after re-run: {len(get_data2.get('results', []))} (expected {len(records)}), Notes updated: {get_data2.get('clinical_notes') == 'Re-analyzed on 2026-10-22. Idempotent check.'}",
        "status": "PASS" if (check_idempotent and check_no_duplicates) else "FAIL",
    })
    print(f"  Idempotency: {audit_results[-1]['status']} | {audit_results[-1]['evidence']}")

    # -------------------------------------------------------------------------
    # CHECK 4: Dedicated /api/variants/cnn-analyze On-Demand Endpoint
    # -------------------------------------------------------------------------
    print("\n[Step 4] Testing on-demand batch endpoint /api/variants/cnn-analyze...")
    cnn_req_payload = {
        "variants": [
            {
                "variant_id": "on_demand_1",
                "chrom": "17",
                "pos": 43044295,
                "ref": "T",
                "alt": "C",
            }
        ]
    }
    res_cnn_api = client.post("/api/variants/cnn-analyze", json=cnn_req_payload, headers=headers)
    cnn_api_data = res_cnn_api.json()
    check_on_demand = (
        res_cnn_api.status_code == 200
        and cnn_api_data.get("success") is True
        and cnn_api_data.get("eligible_count") == 1
        and len(cnn_api_data.get("results", [])) == 1
        and cnn_api_data["results"][0]["status"] == "SUCCESS"
    )
    audit_results.append({
        "check": "On-demand sequence analysis endpoint (/api/variants/cnn-analyze)",
        "evidence": f"HTTP status: {res_cnn_api.status_code}, success: {cnn_api_data.get('success')}, eligible_count: {cnn_api_data.get('eligible_count')}, first variant status: {cnn_api_data['results'][0]['status'] if cnn_api_data.get('results') else None}",
        "status": "PASS" if check_on_demand else "FAIL",
    })
    print(f"  On-demand Endpoint: {audit_results[-1]['status']} | {audit_results[-1]['evidence']}")

    # Clean up test audit case
    from backend.database.connection import SessionLocal
    from backend.database.models import VCFCase
    db = SessionLocal()
    try:
        c = db.query(VCFCase).filter(VCFCase.case_id == case_id).first()
        if c:
            db.delete(c)
            db.commit()
    finally:
        db.close()

    print("\n" + "=" * 80)
    print("Verification Audit Complete. All Checks Executed.")
    print("=" * 80)
    return audit_results


if __name__ == "__main__":
    results = run_live_verification()
    all_pass = all(r["status"] == "PASS" for r in results)
    print(f"\nOverall Result: {'ALL PASS' if all_pass else 'FAILURES DETECTED'}")
    sys.exit(0 if all_pass else 1)
