import sys
import os
from pathlib import Path

# Add project root to sys.path
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

try:
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    if hasattr(sys.stderr, 'reconfigure'):
        sys.stderr.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

from src.services.db_manager import (
    init_db,
    get_all_patients,
    get_patient_by_id,
    upsert_patient,
    get_queue_items,
    add_to_queue,
    update_queue_status,
    get_all_encounters,
    get_encounter_by_id,
    save_or_update_draft_encounter,
    finalize_encounter,
    get_all_appointments,
    create_appointment,
    update_appointment
)

def test_full_database_lifecycle():
    print("\n" + "="*70)
    print("BAT DAU KIEM THU CO SO DU LIEU SQLITE & REPOSITORY")
    print("="*70)

    # 1. Test init_db
    init_db()
    patients = get_all_patients()
    assert len(patients) >= 3, f"Expected at least 3 patients, got {len(patients)}"
    print(f"✅ 1. init_db & seed patients: OK ({len(patients)} bệnh nhân)")

    # 2. Test upsert_patient (Create new)
    new_pat = upsert_patient({
        "name": "Trịnh Thu Thảo",
        "gender": "Nữ",
        "phone": "0977.888.999",
        "age": 30,
        "city": "Hải Phòng",
        "allergy": "Aspirin"
    })
    pat_id = new_pat["id"]
    assert new_pat["name"] == "Trịnh Thu Thảo"
    assert new_pat["allergies"] == "Aspirin"
    print(f"✅ 2. Tạo bệnh nhân mới: OK ({pat_id} - {new_pat['name']})")

    # 3. Test update patient profile
    updated_pat = upsert_patient({
        "id": pat_id,
        "name": "Trịnh Thu Thảo (Đã cập nhật)",
        "address": "Số 10 Lê Hồng Phong, Hải Phòng"
    })
    assert updated_pat["name"] == "Trịnh Thu Thảo (Đã cập nhật)"
    assert updated_pat["address"] == "Số 10 Lê Hồng Phong, Hải Phòng"
    print("✅ 3. Cập nhật hồ sơ bệnh nhân: OK")

    # 4. Test Queue Management
    q_item = add_to_queue(patient_id=pat_id, reason="Khám đau nhức cổ vai gáy", fee="200.000 ₫")
    q_id = q_item["id"]
    queue_list = get_queue_items()
    assert any(q["id"] == q_id for q in queue_list)
    print(f"✅ 4. Thêm vào hàng đợi khám: OK (Queue #{q_item['queue_order']})")

    # 5. Test Start Exam & Draft Encounter
    test_enc_id = f"EMR-{pat_id.replace('BN-', '')}-TEST"
    draft = save_or_update_draft_encounter(
        encounter_id=test_enc_id,
        patient_id=pat_id,
        form_data={"inp_patient_name": updated_pat["name"], "inp_vas_now": "7"},
        transcript_turns=[
            {"id": "turn_1", "start": 0.0, "end": 2.5, "text": "Tôi đau nhiều ở vai"}
        ],
        audio_duration="02:15"
    )
    assert draft["id"] == test_enc_id
    assert draft["status"] == "draft"
    print(f"✅ 5. Lưu bản nháp ca khám (Draft): OK ({test_enc_id})")

    # 6. Test Finalize & Sign Encounter
    update_queue_status(q_id, status="in_progress", encounter_id=test_enc_id)
    finalized = finalize_encounter(
        encounter_id=test_enc_id,
        doctor_name="BS. Nguyễn Minh Tuấn",
        diagnosis="M54.2 - Đau vùng cổ gáy",
        icd10="M54.2",
        form_data={"inp_patient_name": updated_pat["name"], "inp_vas_now": "7", "inp_preliminary_diagnosis": "Đau vùng cổ gáy"},
        vitals={"bp": "120/80", "hr": "76 bpm"},
        medications="Paracetamol 500mg (10 viên)",
        fee="200.000 ₫"
    )
    assert finalized["status"] == "signed"
    assert finalized["diagnosis"] == "M54.2 - Đau vùng cổ gáy"
    
    # Kiểm tra bệnh nhân và hàng đợi đã được cập nhật
    pat_after = get_patient_by_id(pat_id)
    assert pat_after["status"] == "completed"
    assert pat_after["encounters_count"] >= 1
    print("✅ 6. Bác sĩ Ký số & Khóa sổ ca khám: OK (EMR signed, Patient updated)")

    # 7. Test Appointments
    appt = create_appointment({
        "patient_id": pat_id,
        "appt_date": "2026-08-30",
        "appt_time": "14:00",
        "reason": "Tái khám sau điều trị cổ vai gáy",
        "specialty": "neuro"
    })
    appt_id = appt["id"]
    appts = get_all_appointments(date="2026-08-30")
    assert any(a["id"] == appt_id for a in appts)
    print(f"✅ 7. Đặt lịch hẹn tái khám: OK ({appt_id})")

    # 8. Test Update Appointment
    update_appointment(appt_id, {"status": "done", "notes": "Đã tái khám hoàn tất"})
    appts_done = get_all_appointments(status="done")
    assert any(a["id"] == appt_id for a in appts_done)
    print("✅ 8. Cập nhật lịch hẹn: OK")

    print("="*70)
    print("🎉 TOAN BO 8 TESTS CO SO DU LIEU DA CHAY HOAN HAO 100%!")
    print("="*70 + "\n")

if __name__ == "__main__":
    test_full_database_lifecycle()
