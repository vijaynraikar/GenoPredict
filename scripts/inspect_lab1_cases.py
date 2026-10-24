"""Analyze the 193 cases of PAT-2026-0001 and PAT-2026-0002."""
import sqlite3
from pathlib import Path
import json

DB_PATH = Path("trained_models/genomeai_lis.db")
conn = sqlite3.connect(DB_PATH)
c = conn.cursor()

cases = c.execute("""
    SELECT c.case_id, c.patient_id, p.full_name, c.vcf_filename, c.analysis_status, 
           c.total_variants, c.created_at, c.file_storage_path, c.raw_results_json
    FROM vcf_cases c
    LEFT JOIN patients p ON c.patient_id = p.patient_id
    WHERE c.patient_id IN ('PAT-2026-0001', 'PAT-2026-0002')
    ORDER BY c.id ASC
""").fetchall()

print(f"Total cases for PAT-2026-0001 & PAT-2026-0002: {len(cases)}")

filenames = {}
statuses = {}
for cs in cases:
    cid, pid, pname, fn, status, tot_v, created, path, raw = cs
    filenames[fn] = filenames.get(fn, 0) + 1
    statuses[status] = statuses.get(status, 0) + 1

print("\nFilename counts:")
for fn, cnt in sorted(filenames.items(), key=lambda x: x[1], reverse=True):
    print(f"  {fn:<40}: {cnt}")

print("\nStatus counts:")
for st, cnt in statuses.items():
    print(f"  {st:<20}: {cnt}")

print("\nSample of 10 cases:")
for cs in cases[:10]:
    cid, pid, pname, fn, status, tot_v, created, path, raw = cs
    var_cnt = 0
    if raw:
        try:
            var_cnt = len(json.loads(raw))
        except:
            pass
    print(f"  {cid} | {pid} ({pname}) | {fn} | status={status} | vars={tot_v} (json_len={var_cnt}) | {created}")
