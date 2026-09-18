import sqlite3
import sys
from datetime import datetime

sys.stdout.reconfigure(encoding='utf-8')

def run_fix():
    conn = sqlite3.connect('data/mediai.db')
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    now_iso = datetime.now().isoformat()

    print("=== 1. Chuẩn bị dọn dẹp liên kết ca khám ===")
    
    def get_next_pid():
        row = cursor.execute("SELECT COUNT(*) FROM patients;").fetchone()
        num = row[0] + 95
        new_id = f"BN-2026-{num:03d}"
        while cursor.execute("SELECT id FROM patients WHERE id = ?;", (new_id,)).fetchone():
            num += 1
            new_id = f"BN-2026-{num:03d}"
        return new_id

    # 1. Tạo bệnh nhân riêng cho 'Test2' nếu chưa có
    test2_pat = cursor.execute("SELECT id FROM patients WHERE name = 'Test2'").fetchone()
    if not test2_pat:
        test2_id = get_next_pid()
        cursor.execute("""
            INSERT INTO patients (id, name, gender, dob, age, profile_status, created_at, updated_at)
            VALUES (?, 'Test2', 'Nam', '1990-01-01', 36, 'walk_in_pending', ?, ?);
        """, (test2_id, now_iso, now_iso))
    else:
        test2_id = test2_pat[0]

    # Chuyển 3 ca Test2 sang test2_id
    cursor.execute("""
        UPDATE encounters 
        SET patient_id = ?, updated_at = ?
        WHERE id IN ('EXAM-1789034120933', 'EXAM-1789034245046', 'EXAM-1789034377828');
    """, (test2_id, now_iso))
    print(f"Đã chuyển 3 ca Test2 sang bệnh nhân {test2_id}")

    # 2. Tạo bệnh nhân riêng cho 'Nguyễn Thị Tuyết' nếu chưa có
    tuyet_pat = cursor.execute("SELECT id FROM patients WHERE name LIKE '%Nguyễn thị tuyết%' OR name LIKE '%Nguyễn Thị Tuyết%'").fetchone()
    if not tuyet_pat:
        tuyet_id = get_next_pid()
        cursor.execute("""
            INSERT INTO patients (id, name, gender, dob, age, profile_status, created_at, updated_at)
            VALUES (?, 'Nguyễn Thị Tuyết', 'Nữ', '1988-05-10', 38, 'walk_in_pending', ?, ?);
        """, (tuyet_id, now_iso, now_iso))
    else:
        tuyet_id = tuyet_pat[0]

    # Chuyển ca Nguyễn Thị Tuyết sang tuyet_id
    cursor.execute("""
        UPDATE encounters 
        SET patient_id = ?, updated_at = ?
        WHERE id = 'EMR-8106-78106';
    """, (tuyet_id, now_iso))
    print(f"Đã chuyển ca EMR-8106-78106 sang bệnh nhân {tuyet_id}")

    # 3. Ghép ca EXAM-1789029424577 ('LÔI ĐÌNH NHẤT') về đúng BN-2026-095
    cursor.execute("""
        UPDATE encounters
        SET patient_id = 'BN-2026-095', updated_at = ?
        WHERE id = 'EXAM-1789029424577';
    """, (now_iso,))
    print("Đã ghép ca EXAM-1789029424577 về BN-2026-095 (Lôi Đình Nhất)")

    # 4. Xóa bản ghi rác trùng lặp BN-2026-114 nếu không có ca khám nào
    b114_encs = cursor.execute("SELECT COUNT(*) FROM encounters WHERE patient_id = 'BN-2026-114'").fetchone()[0]
    if b114_encs == 0:
        cursor.execute("DELETE FROM patients WHERE id = 'BN-2026-114';")
        print("Đã dọn dẹp bản ghi rỗng BN-2026-114")

    # 5. Đồng bộ chính xác toàn bộ cột encounters_count trong bảng patients
    cursor.execute("""
        UPDATE patients
        SET encounters_count = COALESCE(
            (SELECT COUNT(*) FROM encounters e WHERE e.patient_id = patients.id),
            0
        );
    """)
    conn.commit()
    print("=== Đã cập nhật xong encounters_count cho toàn bộ bệnh nhân ===")

    # Kiểm tra kết quả
    nhat_pat = cursor.execute("SELECT id, name, encounters_count FROM patients WHERE id = 'BN-2026-095'").fetchone()
    print("Bệnh nhân Lôi Đình Nhất:", dict(nhat_pat))
    nhat_encs = cursor.execute("SELECT id, patient_name, status, visit_date FROM encounters WHERE patient_id = 'BN-2026-095' ORDER BY visit_date ASC").fetchall()
    print(f"Số ca khám của BN-2026-095 trong bảng encounters: {len(nhat_encs)}")
    for e in nhat_encs:
        print("  -", dict(e))

    conn.close()

if __name__ == '__main__':
    run_fix()
