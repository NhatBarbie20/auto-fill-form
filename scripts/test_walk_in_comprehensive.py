import os
import sys
import tempfile
import wave
from fastapi.testclient import TestClient

# Add project root to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from main import app
from src.services.db_manager import get_encounter_by_id, get_patient_by_id, RECORDINGS_DIR

client = TestClient(app)

def create_dummy_wav(path: str, duration_sec: int = 1):
    with wave.open(path, "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(16000)
        wav_file.writeframes(b"\x00\x00" * 16000 * duration_sec)

def test_walk_in_flow():
    print("=== BẮT ĐẦU KIỂM THỬ TOÀN DIỆN CA KHÁM NGAY / VÃNG LAI ===")
    
    # 1. Test Match Patient API
    print("\n[TEST 1] Kiểm tra API tìm kiếm gợi ý bệnh nhân cũ match-patient...")
    res_match = client.get("/api/v1/encounters/match-patient?name=Lê")
    assert res_match.status_code == 200, f"Match failed: {res_match.text}"
    matches = res_match.json()
    print(f"  -> Tìm thấy {len(matches)} gợi ý với từ khóa 'Lê': {[m['name'] for m in matches]}")

    # 2. Tạo file WAV tạm mô phỏng audio upload
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp_audio:
        temp_audio_path = tmp_audio.name
    create_dummy_wav(temp_audio_path, duration_sec=2)
    print(f"\n[TEST 2] Đã tạo file ghi âm tạm: {temp_audio_path}")

    # 3. Ký số ca Khám Ngay với Bệnh nhân mới hoàn toàn (Phạm Quốc Bảo)
    enc_id = f"TEST-EMR-WALK-{os.getpid()}"
    print(f"\n[TEST 3] Thực hiện Ký số ca Khám Ngay {enc_id} cho bệnh nhân: Phạm Quốc Bảo...")
    finalize_payload = {
        "patient_id": "NEW_PATIENT",
        "patient_name": "Phạm Quốc Bảo",
        "is_new_patient": True,
        "doctor_name": "BS. Nguyễn Minh Tuấn",
        "diagnosis": "Đau lưng thắt lưng cấp tính M54.5",
        "icd10": "M54.5",
        "form_data": {
            "inp_patient_name": "Phạm Quốc Bảo",
            "inp_age": 35,
            "inp_gender": "Nam",
            "inp_phone": "0988776655",
            "inp_main_syndrome": "Đau vùng thắt lưng sau bê vác nặng"
        },
        "vitals": {
            "bp": "125/82 mmHg",
            "hr": "76 bpm",
            "spo2": "99 %",
            "temp": "36.6 °C"
        },
        "medications": "Paracetamol 500mg x 2 viên/ngày",
        "fee": "150.000 ₫",
        "audio_path": temp_audio_path,
        "audio_duration": "00:02"
    }

    res_fin = client.post(f"/api/v1/encounters/{enc_id}/finalize", json=finalize_payload)
    assert res_fin.status_code == 200, f"Finalize failed: {res_fin.text}"
    fin_data = res_fin.json()
    enc = fin_data["encounter"]
    print(f"  -> Ký số thành công! Ca khám: {enc['id']}")
    print(f"  -> Tên bệnh nhân hiển thị: {enc['patient_name']} (Mong đợi: 'Phạm Quốc Bảo')")
    assert enc["patient_name"] == "Phạm Quốc Bảo", f"Tên bệnh nhân sai: {enc['patient_name']}"
    assert enc["is_walk_in"] == 1, "is_walk_in phải là 1"
    assert enc["patient_id"] != "BN-2026-089", "LỖI: Bị rơi vào mã mặc định BN-2026-089!"
    print(f"  -> Mã bệnh nhân mới sinh: {enc['patient_id']}")

    # Kiểm tra hồ sơ bệnh nhân mới trong CSDL
    new_pid = enc["patient_id"]
    pat = get_patient_by_id(new_pid)
    assert pat is not None, f"Không tìm thấy bệnh nhân {new_pid} trong DB"
    print(f"  -> Trạng thái hồ sơ bệnh nhân: {pat['profile_status']} (Mong đợi: 'walk_in_pending')")
    assert pat["profile_status"] == "walk_in_pending"

    # 4. Kiểm tra copy file âm thanh vào outputs/recordings/{enc_id}.wav
    expected_saved_wav = os.path.join(RECORDINGS_DIR, f"{enc_id}.wav")
    print(f"\n[TEST 4] Kiểm tra lưu trữ file âm thanh: {expected_saved_wav}")
    assert os.path.exists(expected_saved_wav), f"Không tìm thấy file audio đã lưu: {expected_saved_wav}"
    print(f"  -> Kích thước file audio đã copy: {os.path.getsize(expected_saved_wav)} bytes")

    # Kiểm tra stream API âm thanh
    res_audio = client.get(f"/api/v1/encounters/{enc_id}/audio")
    assert res_audio.status_code == 200, f"Audio stream failed: {res_audio.status_code}"
    print(f"  -> API /audio phục vụ âm thanh thành công (Content-Type: {res_audio.headers.get('content-type')})")

    # 5. Kiểm tra tính năng Reconcile: Ghép ca khám sang một bệnh nhân khác
    print("\n[TEST 5] Kiểm tra tính năng Ghép ca khám (Relink Encounter)...")
    target_patient = "BN-2026-090"
    target_pat_obj = get_patient_by_id(target_patient)
    if target_pat_obj:
        target_name = target_pat_obj["name"]
        print(f"  -> Ghép ca {enc_id} vào bệnh nhân có sẵn: {target_name} ({target_patient})")
        res_relink = client.post(f"/api/v1/encounters/{enc_id}/relink", json={"target_patient_id": target_patient})
        assert res_relink.status_code == 200, f"Relink failed: {res_relink.text}"
        
        # Verify in DB
        updated_enc = get_encounter_by_id(enc_id)
        print(f"  -> Ca khám sau khi ghép: Mã BN = {updated_enc['patient_id']}, Tên BN = {updated_enc['patient_name']}")
        assert updated_enc["patient_id"] == target_patient
        assert updated_enc["patient_name"] == target_name
        print("  -> Ghép hồ sơ ca khám thành công!")
    else:
        print(f"  -> Bỏ qua relink do không có BN {target_patient}")

    # Cleanup temp audio
    try:
        if os.path.exists(temp_audio_path):
            os.remove(temp_audio_path)
        if os.path.exists(expected_saved_wav):
            os.remove(expected_saved_wav)
    except Exception:
        pass

    print("\n=== TẤT CẢ CÁC BƯỚC KIỂM THỬ ĐÃ THÀNH CÔNG VƯỢT TRỘI! ===")

if __name__ == "__main__":
    test_walk_in_flow()
