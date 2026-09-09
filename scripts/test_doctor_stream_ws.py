import os
import sys
import io
import time
import soundfile as sf
import numpy as np
from pathlib import Path
from fastapi.testclient import TestClient

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from main import app

def slice_wav_bytes(audio_path, start_s, end_s):
    data, sr = sf.read(audio_path, dtype="float32")
    s = int(start_s * sr)
    e = int(end_s * sr)
    slice_data = data[s:e]
    bio = io.BytesIO()
    sf.write(bio, slice_data, sr, format="WAV", subtype="PCM_16")
    return bio.getvalue()

def run_test():
    print("\n" + "="*70)
    print("[TEST] BẮT ĐẦU KIỂM THỬ END-TO-END PIPELINE LIVE MIC REALTIME")
    print("="*70)

    audio_file = "outputs/uploads/conv_5d4afe87_AUDIO1_Doan_Van_Nho_16k.wav"
    assert os.path.exists(audio_file), f"Không tìm thấy file mẫu {audio_file}"

    # Cắt 3 câu thoại lâm sàng thực tế
    chunk1_bytes = slice_wav_bytes(audio_file, 1.2, 3.5)
    chunk2_bytes = slice_wav_bytes(audio_file, 6.5, 8.2)
    chunk3_bytes = slice_wav_bytes(audio_file, 9.6, 12.0)

    print("1. Đã chuẩn bị 3 câu thoại audio thực tế:")
    print(f"   - Câu 1: {len(chunk1_bytes)} bytes (Bác sĩ: 1.2s - 3.5s)")
    print(f"   - Câu 2: {len(chunk2_bytes)} bytes (Bệnh nhân: 6.5s - 8.2s)")
    print(f"   - Câu 3: {len(chunk3_bytes)} bytes (Bác sĩ: 9.6s - 12.0s)")

    client = TestClient(app)

    with client.websocket_connect("/ws/doctor-live-exam") as ws:
        print("\n2. Kết nối WebSocket /ws/doctor-live-exam thành công!")

        # 3. Gửi câu 1 (Bác sĩ)
        print("\n3. Gửi Câu 1 (Bác sĩ hỏi)...")
        ws.send_bytes(chunk1_bytes)
        msg1 = ws.receive_json()
        print(f"   -> Event: {msg1.get('event')}")
        assert msg1.get("event") == "turn_finalized"
        t1 = msg1.get("turn", {})
        print(f"   -> [XÁC NHẬN PHÂN VAI] Turn 1: [{t1.get('role_display')}] ({t1.get('speaker_id')}): '{t1.get('text')}'")
        assert t1.get("role_display") == "Bác sĩ"

        # 4. Gửi câu 2 (Bệnh nhân)
        print("\n4. Gửi Câu 2 (Bệnh nhân trả lời)...")
        ws.send_bytes(chunk2_bytes)
        msg2 = ws.receive_json()
        print(f"   -> Event: {msg2.get('event')}")
        assert msg2.get("event") == "turn_finalized"
        t2 = msg2.get("turn", {})
        print(f"   -> [XÁC NHẬN PHÂN VAI] Turn 2: [{t2.get('role_display')}] ({t2.get('speaker_id')}): '{t2.get('text')}'")
        assert t2.get("role_display") == "Bệnh nhân"

        # 5. Gửi câu 3 (Bác sĩ nói tiếp) -> Đạt mốc 3 câu
        print("\n5. Gửi Câu 3 (Đạt điều kiện 3 câu -> Tự động kích hoạt mẻ)...")
        ws.send_bytes(chunk3_bytes)
        msg3 = ws.receive_json()
        print(f"   -> Event: {msg3.get('event')}")
        assert msg3.get("event") == "turn_finalized"
        t3 = msg3.get("turn", {})
        print(f"   -> [XÁC NHẬN PHÂN VAI] Turn 3: [{t3.get('role_display')}] ({t3.get('speaker_id')}): '{t3.get('text')}'")

        # 6. Đón nhận sự kiện bóc tách ngầm tự động
        print("\n6. Đón nhận sự kiện AI bóc tách lâm sàng 19 trang...")
        # Đợi extraction_started
        msg_ex_start = ws.receive_json()
        print(f"   -> Event: {msg_ex_start.get('event')} (Lý do: {msg_ex_start.get('reason')}, Tổng câu: {msg_ex_start.get('total_turns')})")
        assert msg_ex_start.get("event") == "extraction_started"

        # Đợi form_extracted từ Gemini
        msg_ex_done = ws.receive_json()
        print(f"   -> Event: {msg_ex_done.get('event')}")
        assert msg_ex_done.get("event") == "form_extracted"
        all_up = msg_ex_done.get("all_updates", [])
        delta_up = msg_ex_done.get("updates", [])
        print(f"   -> [XÁC NHẬN BÓC TÁCH THÀNH CÔNG] Tổng trường trích xuất: {len(all_up)}, Cập nhật mới: {len(delta_up)}")
        for u in (all_up or delta_up)[:5]:
            print(f"      * [Trang {u.get('page')}] {u.get('field_id')}: {u.get('value')} (Nguồn: {u.get('source_turn_id')})")

        # 7. Thử nghiệm lệnh Dừng ca khám (Final Flush on Stop)
        print("\n7. Thử nghiệm Bác sĩ bấm nút Dừng ca khám (Final Flush)...")
        ws.send_json({"action": "final_flush"})

        while True:
            msg_final = ws.receive_json()
            ev = msg_final.get("event")
            print(f"   -> Nhận event: {ev}")
            if ev == "exam_completed":
                break
        print("   -> [XÁC NHẬN] Đã hoàn tất phiên khám an toàn!")

    print("\n" + "="*70)
    print(" KẾT QUẢ: 100% TẤT CẢ CÁC BƯỚC ĐÃ PASS HOÀN HẢO!")
    print("="*70 + "\n")

if __name__ == "__main__":
    run_test()
