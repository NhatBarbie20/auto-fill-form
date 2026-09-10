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
        msg_init = ws.receive_json()
        print(f"   -> Event ban đầu: {msg_init.get('event')} (Encounter: {msg_init.get('encounter_id')})")
        assert msg_init.get("event") == "session_ready"

        # 3. Gửi câu 1
        print("\n3. Gửi Câu 1...")
        ws.send_bytes(chunk1_bytes)
        msg1 = ws.receive_json()
        print(f"   -> Event: {msg1.get('event')}")
        assert msg1.get("event") == "turn_finalized"
        t1 = msg1.get("turn", {})
        print(f"   -> Turn 1: '{t1.get('text')}'")

        # 4. Gửi câu 2
        print("\n4. Gửi Câu 2...")
        ws.send_bytes(chunk2_bytes)
        msg2 = ws.receive_json()
        print(f"   -> Event: {msg2.get('event')}")
        assert msg2.get("event") == "turn_finalized"
        t2 = msg2.get("turn", {})
        print(f"   -> Turn 2: '{t2.get('text')}'")

        # 5. Gửi câu 3
        print("\n5. Gửi Câu 3...")
        ws.send_bytes(chunk3_bytes)
        msg3 = ws.receive_json()
        print(f"   -> Event: {msg3.get('event')}")
        assert msg3.get("event") == "turn_finalized"
        t3 = msg3.get("turn", {})
        print(f"   -> Turn 3: '{t3.get('text')}'")

        # 6. Thử nghiệm Dừng ca khám (Final Flush) và Graceful Extraction
        print("\n6. Thử nghiệm Bác sĩ bấm nút Dừng ca khám (Final Flush)...")
        ws.send_json({"action": "final_flush"})

        while True:
            msg_final = ws.receive_json()
            ev = msg_final.get("event")
            print(f"   -> Nhận event: {ev}")
            if ev == "form_extracted":
                all_up = msg_final.get("all_updates", [])
                delta_up = msg_final.get("updates", [])
                print(f"      [BÓC TÁCH THÀNH CÔNG] Tổng trường: {len(all_up)}, Cập nhật mới: {len(delta_up)}")
            elif ev == "exam_completed":
                print(f"      [HOÀN TẤT] File âm thanh: {msg_final.get('audio_url')}, Thời lượng: {msg_final.get('audio_duration')}")
                break
        print("   -> [XÁC NHẬN] Đã hoàn tất phiên khám an toàn!")

    print("\n" + "="*70)
    print(" KẾT QUẢ: 100% TẤT CẢ CÁC BƯỚC ĐÃ PASS HOÀN HẢO!")
    print("="*70 + "\n")

if __name__ == "__main__":
    run_test()
