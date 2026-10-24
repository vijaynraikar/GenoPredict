import sqlite3

conn = sqlite3.connect('trained_models/genomeai_lis.db')
conn.row_factory = sqlite3.Row
cursor = conn.cursor()

suhani = cursor.execute("SELECT * FROM users WHERE email LIKE '%suhani%'").fetchone()
lab_id = suhani['lab_id']

rows = cursor.execute("""
SELECT id, activity_id, lab_id, user_id, actor_name, actor_email, action_type, entity_type, entity_id, patient_id, case_id, status, is_synthetic, source_type, created_at, metadata_json
FROM activity_logs
WHERE lab_id = ? AND is_synthetic = 0
ORDER BY created_at DESC, id DESC
""", (lab_id,)).fetchall()

print(f"Total non-synthetic records for lab {lab_id}: {len(rows)}")
for idx, r in enumerate(rows, 1):
    print(f"[{idx:2d}] id={r['id']}, act_id={r['activity_id']}, uid={r['user_id']}, name={r['actor_name']!r}, email={r['actor_email']!r}, action={r['action_type']!r}, entity_id={r['entity_id']!r}, patient_id={r['patient_id']!r}, case_id={r['case_id']!r}, status={r['status']!r}, created_at={r['created_at']}")
