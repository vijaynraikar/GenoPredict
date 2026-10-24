import sqlite3
import json

conn = sqlite3.connect('trained_models/genomeai_lis.db')
conn.row_factory = sqlite3.Row
cursor = conn.cursor()

rows = cursor.execute("""
SELECT id, activity_id, lab_id, user_id, actor_name, actor_email, action_type, entity_type, entity_id, patient_id, case_id, status, is_synthetic, source_type, created_at, metadata_json, ip_address
FROM activity_logs
WHERE lab_id = 1 AND is_synthetic = 0
ORDER BY created_at ASC, id ASC
""").fetchall()

print(f"Total non-synthetic records for lab 1: {len(rows)}")
for idx, r in enumerate(rows, 1):
    meta = json.loads(r['metadata_json']) if r['metadata_json'] else {}
    print(f"\n--- Record #{idx} (DB id={r['id']}) ---")
    print(f"  Activity ID: {r['activity_id']}")
    print(f"  Timestamp:   {r['created_at']}")
    print(f"  Actor:       {r['actor_name']} <{r['actor_email']}> (user_id={r['user_id']})")
    print(f"  Action:      {r['action_type']} [{r['status']}]")
    print(f"  Entity:      type={r['entity_type']}, id={r['entity_id']}, patient={r['patient_id']}, case={r['case_id']}")
    print(f"  Metadata:    {meta}")
