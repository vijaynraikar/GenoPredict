import sqlite3
import json

conn = sqlite3.connect('trained_models/genomeai_lis.db')
c = conn.cursor()

print("--- USERS TABLE SCHEMA ---")
c.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='users'")
print(c.fetchone()[0])

print("\n--- ACTIVITY_LOGS TABLE SCHEMA ---")
c.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='activity_logs'")
print(c.fetchone()[0])

print("\n--- ALL USERS ---")
c.execute("SELECT user_id, email, full_name, role, lab_id, is_active FROM users")
for u in c.fetchall():
    print(u)

print("\n--- TOTAL ACTIVITY_LOGS COUNT ---")
c.execute("SELECT COUNT(*) FROM activity_logs")
print("Total rows:", c.fetchone()[0])

print("\n--- ROWS WITH is_synthetic = 0 ---")
c.execute("SELECT COUNT(*) FROM activity_logs WHERE is_synthetic = 0")
print("Non-synthetic count:", c.fetchone()[0])

print("\n--- QUERY WHAT IS RETURNED FOR LAB 1 (or Suhani) ---")
# Let's inspect rows where is_synthetic = 0
c.execute("""
    SELECT id, activity_id, lab_id, user_id, actor_name, actor_email, action_type, 
           entity_type, entity_id, patient_id, case_id, status, is_synthetic, 
           source_type, created_at, metadata_json, ip_address
    FROM activity_logs 
    WHERE is_synthetic = 0
    ORDER BY created_at DESC, id DESC
""")
rows = c.fetchall()
print(f"Total is_synthetic=0 rows: {len(rows)}")
for r in rows:
    print(f"ID: {r[0]} | ActID: {r[1]} | Lab: {r[2]} | UserID: {r[3]} | Actor: {r[4]} <{r[5]}> | Action: {r[6]} | Status: {r[11]} | EntityType: {r[7]} | EntityID: {r[8]} | Patient: {r[9]} | Case: {r[10]} | Source: {r[13]} | CreatedAt: {r[14]} | IP: {r[16]}")
    if r[15]:
        print(f"   Metadata: {r[15]}")
