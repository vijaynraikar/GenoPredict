"""Inspection script for SQLite table schemas."""
import sqlite3

c = sqlite3.connect('trained_models/genomeai_lis.db').cursor()
for table in ['patients', 'vcf_cases', 'genomic_files', 'case_variants', 'reports', 'activity_logs']:
    sql = c.execute(f"SELECT sql FROM sqlite_master WHERE name='{table}'").fetchone()
    print(f"=== {table} ===\n{sql[0] if sql else 'NONE'}\n")
