import sqlite3
import json

conn = sqlite3.connect('trained_models/genomeai_lis.db')
conn.row_factory = sqlite3.Row
cursor = conn.cursor()

suhani = cursor.execute("SELECT * FROM users WHERE email LIKE '%suhani%'").fetchone()
print("Suhani user:", dict(suhani))

lab_id = suhani['lab_id']
user_id = suhani['user_id']
role = suhani['role']

print(f"\nUsers in Lab {lab_id}:")
for u in cursor.execute("SELECT user_id, lab_id, username, full_name, email, role FROM users WHERE lab_id = ?", (lab_id,)).fetchall():
    print(dict(u))

# Now let's mimic query_activities when Suhani is logged in:
# Suhani is role=Administrator? Let's check role.
# In query_activities:
# if caller_role in ("Administrator", "Laboratory Manager"):
#    can see all lab logs
# elif not:
#    restricted to user_id
# and if include_synthetic=False:
#    ActivityLog.is_synthetic == False
print("\n--- NON-SYNTHETIC LOGS FOR SUHANI'S LAB (is_synthetic=0) ---")
sql = """
SELECT id, activity_id, lab_id, user_id, actor_name, actor_email, action_type, entity_type, entity_id, patient_id, case_id, status, is_synthetic, source_type, created_at, metadata_json
FROM activity_logs
WHERE lab_id = ? AND is_synthetic = 0
ORDER BY created_at DESC, id DESC
"""
rows = cursor.execute(sql, (lab_id,)).fetchall()
print(f"Total non-synthetic records for lab {lab_id}: {len(rows)}")

for idx, r in enumerate(rows, 1):
    print(f"[{idx}] id={r['id']}, act_id={r['activity_id']}, user_id={r['user_id']}, name='{r['actor_name']}', email='{r['actor_email']}', action='{r['action_type']}', entity_type='{r['entity_type']}', entity_id='{r['entity_id']}', patient_id='{r['patient_id']}', case_id='{r['case_id']}', status='{r['status']}', created_at='{r['created_at']}', meta={r['metadata_json']}")
