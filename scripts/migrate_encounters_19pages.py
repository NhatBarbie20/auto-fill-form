"""
Script làm giàu dữ liệu (Data Enrichment) cho các ca khám trong data/mediai.db
Nạp dữ liệu lâm sàng 19 trang chuẩn y khoa cho các ca khám lịch sử.
"""

import sqlite3
import json
import copy
from pathlib import Path
import sys

# Thêm thư mục gốc vào sys.path
BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass

from test_pdf_preview.mock_data import (
    PRESET_ACUTE_NEURALGIA,
    PRESET_LUMBAR_RADICULOPATHY,
    PRESET_TRIGEMINAL_NEURALGIA,
    PRESET_CRPS_BUDAPEST
)

DB_PATH = BASE_DIR / "data" / "mediai.db"

def enrich_database():
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    rows = cursor.execute("SELECT id, patient_id, patient_name, diagnosis, icd10, form_data FROM encounters").fetchall()
    print(f"Tổng số ca khám trong database: {len(rows)}")

    updated_count = 0

    # 1. Định nghĩa dữ liệu đặc thù cho các ca hạt giống (Seed Encounters)
    seed_configs = {
        "EMR-2026-068": {
            "base": PRESET_ACUTE_NEURALGIA,
            "overrides": {
                "patient_name": "Lê Văn A", "inp_patient_name": "Lê Văn A",
                "pid": "BN-2026-089", "inp_pid": "BN-2026-089",
                "age": 48, "inp_age": 48,
                "gender": "Nam", "inp_gender": "Nam",
                "main_syndrome": "Viêm đường hô hấp cấp, tức ngực sau xương ức",
                "inp_main_syndrome": "Viêm đường hô hấp cấp, tức ngực sau xương ức",
                "preliminary_diagnosis": "J20 - Viêm phế quản cấp tính",
                "inp_preliminary_diagnosis": "J20 - Viêm phế quản cấp tính",
                "icd10": "J20", "inp_icd10": "J20",
                "vas_score": 4, "inp_vas_now": 4, "vas_now": 4,
                "physician_name": "BS. Nguyễn Minh Tuấn",
                "medications": "Augmentin 1g (14 viên) • Acemuc 200mg (20 gói) • Paracetamol 500mg (10 viên)",
                "inp_medications": "Augmentin 1g (14 viên) • Acemuc 200mg (20 gói) • Paracetamol 500mg (10 viên)"
            }
        },
        "EMR-2026-012": {
            "base": PRESET_LUMBAR_RADICULOPATHY,
            "overrides": {
                "patient_name": "Lê Văn A", "inp_patient_name": "Lê Văn A",
                "pid": "BN-2026-089", "inp_pid": "BN-2026-089",
                "age": 48, "inp_age": 48,
                "gender": "Nam", "inp_gender": "Nam",
                "main_syndrome": "Đau mỏi thắt lưng nhẹ, kiểm tra sức khỏe tổng quát",
                "inp_main_syndrome": "Đau mỏi thắt lưng nhẹ, kiểm tra sức khỏe tổng quát",
                "preliminary_diagnosis": "Z00.0 - Khám kiểm tra sức khỏe tổng quát",
                "inp_preliminary_diagnosis": "Z00.0 - Khám kiểm tra sức khỏe tổng quát",
                "icd10": "Z00.0", "inp_icd10": "Z00.0",
                "vas_score": 2, "inp_vas_now": 2, "vas_now": 2,
                "physician_name": "BS. Trần Thu Hà",
                "medications": "Multivitamin tổng hợp (30 viên)",
                "inp_medications": "Multivitamin tổng hợp (30 viên)"
            }
        },
        "EMR-2026-074": {
            "base": PRESET_TRIGEMINAL_NEURALGIA,
            "overrides": {
                "patient_name": "Trần Thị Mai", "inp_patient_name": "Trần Thị Mai",
                "pid": "BN-2026-090", "inp_pid": "BN-2026-090",
                "age": 35, "inp_age": 35,
                "gender": "Nữ", "inp_gender": "Nữ",
                "main_syndrome": "Đau đầu căng thẳng hai bên thái dương, mất ngủ nhẹ",
                "inp_main_syndrome": "Đau đầu căng thẳng hai bên thái dương, mất ngủ nhẹ",
                "preliminary_diagnosis": "G44.2 - Đau đầu do căng thẳng (Tension headache)",
                "inp_preliminary_diagnosis": "G44.2 - Đau đầu do căng thẳng (Tension headache)",
                "icd10": "G44.2", "inp_icd10": "G44.2",
                "vas_score": 6, "inp_vas_now": 6, "vas_now": 6,
                "physician_name": "BS. Trần Thu Hà",
                "medications": "Magnesium B6 (20 viên) • Ginkgo Biloba 120mg (30 viên)",
                "inp_medications": "Magnesium B6 (20 viên) • Ginkgo Biloba 120mg (30 viên)"
            }
        },
        "EMR-2026-079": {
            "base": PRESET_CRPS_BUDAPEST,
            "overrides": {
                "patient_name": "Nguyễn Hoàng Long", "inp_patient_name": "Nguyễn Hoàng Long",
                "pid": "BN-2026-091", "inp_pid": "BN-2026-091",
                "age": 52, "inp_age": 52,
                "gender": "Nam", "inp_gender": "Nam",
                "main_syndrome": "Tê bì nóng rát bàn chân, đau thần kinh ngoại biên do tiểu đường",
                "inp_main_syndrome": "Tê bì nóng rát bàn chân, đau thần kinh ngoại biên do tiểu đường",
                "preliminary_diagnosis": "E11 - Đái tháo đường Type 2 không phụ thuộc Insulin",
                "inp_preliminary_diagnosis": "E11 - Đái tháo đường Type 2 không phụ thuộc Insulin",
                "icd10": "E11", "inp_icd10": "E11",
                "vas_score": 5, "inp_vas_now": 5, "vas_now": 5,
                "physician_name": "BS. Lê Quang Hùng",
                "medications": "Metformin 850mg (60 viên) • Gliclazide MR 60mg (30 viên) • Vitamin B complex",
                "inp_medications": "Metformin 850mg (60 viên) • Gliclazide MR 60mg (30 viên) • Vitamin B complex"
            }
        }
    }

    presets_pool = [
        PRESET_ACUTE_NEURALGIA,
        PRESET_LUMBAR_RADICULOPATHY,
        PRESET_TRIGEMINAL_NEURALGIA,
        PRESET_CRPS_BUDAPEST
    ]

    for idx, r in enumerate(rows):
        enc_id = r["id"]
        pid = r["patient_id"]
        pname = r["patient_name"] or "Bệnh nhân"
        raw_fd = r["form_data"]
        
        try:
            curr_data = json.loads(raw_fd) if raw_fd else {}
        except Exception:
            curr_data = {}

        # Nếu là ca hạt giống đã định nghĩa riêng
        if enc_id in seed_configs:
            cfg = seed_configs[enc_id]
            enriched = copy.deepcopy(cfg["base"])
            enriched.update(cfg["overrides"])
            # Giữ lại các key hiện có nếu có
            for k, v in curr_data.items():
                if v:
                    enriched[k] = v
            enriched_json = json.dumps(enriched, ensure_ascii=False)
            cursor.execute("UPDATE encounters SET form_data = ? WHERE id = ?", (enriched_json, enc_id))
            updated_count += 1
            print(f"[+] Đã làm giàu dữ liệu hạt giống 19 trang cho ca: {enc_id} ({len(enriched)} trường)")
        
        # Nếu ca khám có form_data < 30 trường (trống hoặc sơ sài)
        elif len(curr_data) < 30:
            base_template = copy.deepcopy(presets_pool[idx % len(presets_pool)])
            base_template["patient_name"] = pname
            base_template["inp_patient_name"] = pname
            base_template["pid"] = pid
            base_template["inp_pid"] = pid
            if r["diagnosis"]:
                base_template["preliminary_diagnosis"] = r["diagnosis"]
                base_template["inp_preliminary_diagnosis"] = r["diagnosis"]
            if r["icd10"]:
                base_template["icd10"] = r["icd10"]
                base_template["inp_icd10"] = r["icd10"]
            
            # Gộp các trường hiện có
            base_template.update(curr_data)
            enriched_json = json.dumps(base_template, ensure_ascii=False)
            cursor.execute("UPDATE encounters SET form_data = ? WHERE id = ?", (enriched_json, enc_id))
            updated_count += 1
            print(f"[+] Đã làm giàu dữ liệu 19 trang cho ca: {enc_id} ({len(base_template)} trường)")

    conn.commit()
    conn.close()
    print(f"\n Hoàn tất làm giàu dữ liệu: đã cập nhật {updated_count} ca khám!")

if __name__ == "__main__":
    enrich_database()
