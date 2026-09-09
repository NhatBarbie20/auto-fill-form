import os
import sys
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from main import app
from src.services.db_manager import get_db_connection

client = TestClient(app)

def test_queue_sorting_and_walkin():
    print("=== BẮT ĐẦU KIỂM THỬ SẮP XẾP HÀNG ĐỢI & BỆNH NHÂN VÃNG LAI ===")

    # 1. Kiểm tra API GET /api/v1/queue/
    print("\n[TEST 1] Kiểm tra thứ tự sắp xếp hàng đợi hiện tại...")
    res = client.get("/api/v1/queue/")
    assert res.status_code == 200, f"Queue fetch failed: {res.text}"
    data = res.json()
    items = data.get("items", [])
    assert len(items) > 0, "Hàng đợi rỗng!"

    # In ra thứ tự
    first_completed_idx = None
    last_waiting_idx = None
    for idx, it in enumerate(items):
        st = it.get("status")
        print(f"  #{idx+1} [Ticket #{it.get('queue_order'):02d}] {it.get('patient_name')} ({it.get('patient_id')}) -> Status: {st}, Type: {it.get('type')}, WalkIn: {it.get('is_walk_in')}")
        if st in ("waiting", "in_progress"):
            last_waiting_idx = idx
        elif st == "completed" and first_completed_idx is None:
            first_completed_idx = idx

    if last_waiting_idx is not None and first_completed_idx is not None:
        print(f"\n  -> Ca chờ cuối cùng ở vị trí index {last_waiting_idx}, Ca hoàn tất đầu tiên ở vị trí index {first_completed_idx}")
        assert last_waiting_idx < first_completed_idx, "LỖI: Ca đang chờ khám bị xếp dưới ca đã hoàn tất!"
        print("  -> XÁC NHẬN: 100% các ca chưa khám (waiting) nằm ở TRÊN ĐẦU, các ca đã khám (completed) nằm ở BÊN DƯỚI!")

    # 2. Kiểm tra bệnh nhân Đoàn Văn Nhớ đã có trong hàng đợi
    doan_matches = [i for i in items if "ĐOÀN VĂN NHỚ" in (i.get("patient_name") or "")]
    print(f"\n[TEST 2] Kiểm tra ca vãng lai 'ĐOÀN VĂN NHỚ' trong hàng đợi: {len(doan_matches)} lượt tìm thấy")
    assert len(doan_matches) > 0, "Không tìm thấy Đoàn Văn Nhớ trong queue!"
    assert doan_matches[0]["status"] == "completed"
    assert doan_matches[0]["is_walk_in"] == 1
    print("  -> Ca vãng lai 'ĐOÀN VĂN NHỚ' hiển thị chính xác với trạng thái 'completed' và cờ is_walk_in: 1!")

    # 3. Tạo một ca Khám Ngay mới cho bệnh nhân vãng lai 'Vũ Minh Khang'
    enc_id = "TEST-WALK-IN-QUEUE-01"
    print(f"\n[TEST 3] Khám Ngay & Ký số cho bệnh nhân vãng lai mới: 'Vũ Minh Khang' ({enc_id})...")
    fin_res = client.post(f"/api/v1/encounters/{enc_id}/finalize", json={
        "patient_id": "NEW_PATIENT",
        "patient_name": "Vũ Minh Khang",
        "is_new_patient": True,
        "doctor_name": "BS. Nguyễn Minh Tuấn",
        "diagnosis": "Đau khớp gối M17",
        "icd10": "M17",
        "form_data": {
            "inp_patient_name": "Vũ Minh Khang",
            "inp_age": 45,
            "inp_gender": "Nam"
        },
        "fee": "150.000 ₫"
    })
    assert fin_res.status_code == 200, f"Finalize failed: {fin_res.text}"
    fin_enc = fin_res.json()["encounter"]
    new_pid = fin_enc["patient_id"]
    print(f"  -> Ký số thành công! Cấp mã bệnh nhân: {new_pid}")

    # 4. Kiểm tra Hàng đợi sau khi Khám Ngay
    print("\n[TEST 4] Kiểm tra hàng đợi sau khi khám xong ca vãng lai...")
    res2 = client.get("/api/v1/queue/")
    items2 = res2.json().get("items", [])
    khang_matches = [i for i in items2 if i.get("patient_id") == new_pid or "Vũ Minh Khang" in (i.get("patient_name") or "")]
    assert len(khang_matches) > 0, "Bệnh nhân vãng lai vừa khám không xuất hiện trong hàng đợi!"
    khang_item = khang_matches[0]
    print(f"  -> Tìm thấy bệnh nhân vãng lai trong hàng đợi:")
    print(f"     Tên: {khang_item['patient_name']}")
    print(f"     Trạng thái: {khang_item['status']} (Mong đợi: completed)")
    print(f"     Loại khám: {khang_item['type']} (Mong đợi: walk_in)")
    print(f"     is_walk_in: {khang_item['is_walk_in']} (Mong đợi: 1)")
    assert khang_item["status"] == "completed"
    assert khang_item["type"] == "walk_in"

    # Kiểm tra thứ tự vẫn bảo toàn (waiting trước completed)
    waiting_items = [i for i in items2 if i.get("status") == "waiting"]
    completed_items = [i for i in items2 if i.get("status") == "completed"]
    assert items2.index(waiting_items[-1]) < items2.index(completed_items[0]), "Thứ tự sắp xếp bị sai sau khi thêm ca vãng lai!"
    print("  -> Thứ tự sắp xếp hoàn toàn chuẩn xác: Các ca chờ vẫn ở trên đầu, ca vãng lai vừa khám nằm ở nhóm dưới!")

    # Dọn dẹp dữ liệu test
    with get_db_connection() as conn:
        conn.execute("DELETE FROM queue_items WHERE encounter_id = ?", (enc_id,))
        conn.execute("DELETE FROM encounters WHERE id = ?", (enc_id,))
        conn.execute("DELETE FROM patients WHERE id = ?", (new_pid,))
        conn.commit()
    print("\n  -> Đã dọn dẹp dữ liệu kiểm thử sạch sẽ.")

    print("\n=== TOÀN BỘ KIỂM THỬ HÀNG ĐỢI ĐÃ ĐẠT 100%! ===")

if __name__ == "__main__":
    test_queue_sorting_and_walkin()
