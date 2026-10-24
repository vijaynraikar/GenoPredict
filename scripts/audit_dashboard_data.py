import sqlite3
import time

conn = sqlite3.connect('trained_models/genomeai_lis.db')
c = conn.cursor()

t0 = time.time()
c.execute("""
    SELECT 
        COUNT(*),
        SUM(CASE WHEN cv.gene IS NOT NULL AND cv.gene != '' THEN 1 ELSE 0 END) AS annotated,
        SUM(CASE WHEN cv.gene IS NULL OR cv.gene = '' THEN 1 ELSE 0 END) AS unannotated,
        SUM(CASE WHEN cv.clinical_significance IS NOT NULL AND cv.clinical_significance != '' THEN 1 ELSE 0 END) AS clinvar_annotated,
        SUM(CASE WHEN cv.annotation_json LIKE '%"reference_status": "MATCH"%' THEN 1 ELSE 0 END) AS ref_match,
        SUM(CASE WHEN cv.annotation_json LIKE '%"reference_status": "MISMATCH"%' THEN 1 ELSE 0 END) AS ref_mismatch
    FROM case_variants cv
    JOIN vcf_cases vc ON cv.case_id = vc.case_id
    WHERE vc.lab_id = 1
""")
res = c.fetchone()
dt = (time.time() - t0) * 1000
print(f"Query took {dt:.2f} ms")
print("Results (total, annotated, unannotated, clinvar, ref_match, ref_mismatch):", res)

conn.close()
