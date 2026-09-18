import sqlite3
import json

conn = sqlite3.connect('data/mediai.db')
conn.row_factory = sqlite3.Row
rows = conn.execute('SELECT id, patient_id, patient_name, status, form_data FROM encounters').fetchall()

print(f"Total encounters: {len(rows)}")
empty_count = 0
partial_count = 0 # < 20 keys
rich_count = 0 # >= 20 keys

for r in rows:
    raw = r['form_data']
    try:
        data = json.loads(raw) if raw else {}
    except:
        data = {}
    klen = len(data)
    if klen == 0:
        empty_count += 1
    elif klen < 20:
        partial_count += 1
    else:
        rich_count += 1

print(f"Empty form_data: {empty_count}")
print(f"Partial form_data (<20 keys): {partial_count}")
print(f"Rich form_data (>=20 keys): {rich_count}")

print("\n--- Listing all encounters ---")
for r in rows:
    raw = r['form_data']
    try:
        data = json.loads(raw) if raw else {}
    except:
        data = {}
    print(f"ID: {r['id']} | PID: {r['patient_id']} | Status: {r['status']} | Form keys: {len(data)}")
