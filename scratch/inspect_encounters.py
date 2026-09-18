import sqlite3
import json
import sys

conn = sqlite3.connect('data/mediai.db')
conn.row_factory = sqlite3.Row

cursor = conn.cursor()
rows = cursor.execute("SELECT id, patient_id, patient_name, visit_date, status, form_data FROM encounters").fetchall()

print(f"Total encounters: {len(rows)}")
for r in rows[:15]:
    try:
        fd = json.loads(r["form_data"] or "{}")
        keys_count = len(fd.keys())
        keys_sample = list(fd.keys())[:5]
        print(f"ID: {r['id']} | Patient: {r['patient_id']} | Status: {r['status']} | Form keys count: {keys_count} | Sample keys: {keys_sample}")
    except Exception as e:
        print(f"ID: {r['id']} | Error parsing JSON: {e}")
