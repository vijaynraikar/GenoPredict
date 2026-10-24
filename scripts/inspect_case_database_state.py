"""Inspection script for analyzing the exact state of cases and patients."""
import sqlite3
from pathlib import Path
from collections import Counter

DB_PATH = Path("trained_models/genomeai_lis.db")
conn = sqlite3.connect(DB_PATH)
c = conn.cursor()

print("--- CASES COUNT BY LAB_ID ---")
for row in c.execute("SELECT lab_id, COUNT(*) FROM vcf_cases GROUP BY lab_id").fetchall():
    print(f"Lab ID {row[0]}: {row[1]} cases")

print("\n--- CASES COUNT BY PATIENT_ID (Top 25) ---")
for row in c.execute("SELECT patient_id, COUNT(*) FROM vcf_cases GROUP BY patient_id ORDER BY COUNT(*) DESC LIMIT 25").fetchall():
    print(f"Patient {row[0]}: {row[1]} cases")

print("\n--- CASES COUNT BY VCF_FILENAME (Top 25) ---")
for row in c.execute("SELECT vcf_filename, COUNT(*) FROM vcf_cases GROUP BY vcf_filename ORDER BY COUNT(*) DESC LIMIT 25").fetchall():
    print(f"Filename {row[0]}: {row[1]} cases")

print("\n--- TOTAL CASES WITH MATCHING VS ORPHANED PATIENT_ID ---")
matched = c.execute("SELECT COUNT(*) FROM vcf_cases c JOIN patients p ON c.patient_id = p.patient_id").fetchone()[0]
orphaned = c.execute("SELECT COUNT(*) FROM vcf_cases c LEFT JOIN patients p ON c.patient_id = p.patient_id WHERE p.patient_id IS NULL").fetchone()[0]
print(f"Matched to patients: {matched}, Orphaned (no patient record): {orphaned}")

print("\n--- CASES LAB 1 ONLY ---")
lab1_cases = c.execute("SELECT COUNT(*) FROM vcf_cases WHERE lab_id = 1").fetchone()[0]
print(f"Total cases with lab_id = 1: {lab1_cases}")

print("\n--- PATIENTS COUNT BY LAB_ID ---")
for row in c.execute("SELECT lab_id, COUNT(*) FROM patients GROUP BY lab_id").fetchall():
    print(f"Lab ID {row[0]}: {row[1]} patients")

print("\n--- IS_DEMO STATUS IN PATIENTS ---")
cols = [r[1] for r in c.execute("PRAGMA table_info(patients)").fetchall()]
print(f"Columns in patients: {cols}")
if "is_demo" in cols:
    for row in c.execute("SELECT is_demo, COUNT(*) FROM patients GROUP BY is_demo").fetchall():
        print(f"is_demo {row[0]}: {row[1]} patients")
