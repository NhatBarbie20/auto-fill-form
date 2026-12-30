import sqlite3
import json
import os
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List, Optional

# Base Directory & Database Path
BASE_DIR = Path(__file__).resolve().parent.parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / "mediai.db"

RECORDINGS_DIR = BASE_DIR / "outputs" / "recordings"
RECORDINGS_DIR.mkdir(parents=True, exist_ok=True)


def get_db_connection() -> sqlite3.Connection:
    """Tạo kết nối tới SQLite với hàng dạng Dictionary và chế độ WAL (Write-Ahead Logging)."""
    conn = sqlite3.connect(str(DB_PATH), timeout=30.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


def init_db():
    """Khởi tạo schema 4 bảng cốt lõi và nạp dữ liệu hạt giống ban đầu (Seed Data)."""
    with get_db_connection() as conn:
        cursor = conn.cursor()

        # 1. Bảng patients (Hồ sơ Bệnh nhân EMR)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS patients (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                gender TEXT NOT NULL,
                dob TEXT,
                age INTEGER,
                phone TEXT,
                cccd TEXT,
                email TEXT,
                blood_type TEXT,
                insurance_code TEXT,
                job TEXT,
                ethnic TEXT DEFAULT 'Kinh',
                country TEXT DEFAULT 'Việt Nam',
                city TEXT,
                ward TEXT,
                address TEXT,
                rel_name TEXT,
                rel_phone TEXT,
                rel_relation TEXT,
                rel_dob TEXT,
                rel_gender TEXT,
                rel_address TEXT,
                allergies TEXT DEFAULT 'Không có',
                chronic_diseases TEXT,
                vitals_latest TEXT,
                status TEXT DEFAULT 'waiting',
                profile_status TEXT DEFAULT 'complete',
                encounters_count INTEGER DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
        """)

        # 2. Bảng encounters (Ca khám, Form 19 trang, Ghi âm & Thoại EMR)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS encounters (
                id TEXT PRIMARY KEY,
                patient_id TEXT NOT NULL,
                patient_name TEXT,
                is_walk_in INTEGER DEFAULT 0,
                doctor_name TEXT DEFAULT 'BS. Nguyễn Minh Tuấn',
                department TEXT DEFAULT 'Trung tâm Quản lý và Điều trị Đau Vinmec',
                visit_date TEXT NOT NULL,
                reason TEXT,
                symptoms TEXT,
                diagnosis TEXT,
                icd10 TEXT,
                vitals TEXT,
                medications TEXT,
                fee TEXT DEFAULT '',
                audio_path TEXT,
                audio_duration TEXT DEFAULT '00:00',
                transcript_turns TEXT DEFAULT '[]',
                form_data TEXT DEFAULT '{}',
                form_id TEXT DEFAULT '30_benh_an_dau',
                status TEXT DEFAULT 'draft',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                signed_at TEXT,
                FOREIGN KEY (patient_id) REFERENCES patients(id) ON DELETE CASCADE
            );
        """)

        # 3. Bảng queue_items (Hàng đợi khám trong ngày)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS queue_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                queue_order INTEGER NOT NULL,
                patient_id TEXT NOT NULL,
                encounter_id TEXT,
                reason TEXT,
                fee TEXT DEFAULT '',
                type TEXT DEFAULT 'general',
                status TEXT DEFAULT 'waiting',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (patient_id) REFERENCES patients(id) ON DELETE CASCADE,
                FOREIGN KEY (encounter_id) REFERENCES encounters(id) ON DELETE SET NULL
            );
        """)

        # 4. Bảng appointments (Lịch hẹn khám & Tái khám)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS appointments (
                id TEXT PRIMARY KEY,
                patient_id TEXT NOT NULL,
                doctor_name TEXT DEFAULT 'BS. Nguyễn Minh Tuấn',
                specialty TEXT DEFAULT 'respiratory',
                appt_date TEXT NOT NULL,
                appt_time TEXT NOT NULL,
                reason TEXT,
                fee TEXT DEFAULT '',
                status TEXT DEFAULT 'confirmed',
                notes TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (patient_id) REFERENCES patients(id) ON DELETE CASCADE
            );
        """)

        # 5. Bảng users (Tài khoản Bác sĩ)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                salt TEXT NOT NULL,
                full_name TEXT NOT NULL,
                short_name TEXT NOT NULL,
                department TEXT NOT NULL,
                room TEXT DEFAULT 'Phòng khám',
                created_at TEXT NOT NULL
            );
        """)

        conn.commit()

        # Migrations cho database đã tồn tại
        enc_cols = [c[1] for c in cursor.execute("PRAGMA table_info(encounters);").fetchall()]
        if "patient_name" not in enc_cols:
            cursor.execute("ALTER TABLE encounters ADD COLUMN patient_name TEXT;")
        if "is_walk_in" not in enc_cols:
            cursor.execute("ALTER TABLE encounters ADD COLUMN is_walk_in INTEGER DEFAULT 0;")
        if "form_id" not in enc_cols:
            cursor.execute("ALTER TABLE encounters ADD COLUMN form_id TEXT DEFAULT '30_benh_an_dau';")

        pat_cols = [c[1] for c in cursor.execute("PRAGMA table_info(patients);").fetchall()]
        if "profile_status" not in pat_cols:
            cursor.execute("ALTER TABLE patients ADD COLUMN profile_status TEXT DEFAULT 'complete';")

        # Tự động backfill họ tên cho các ca khám cũ nếu chưa có
        cursor.execute("""
            UPDATE encounters
            SET patient_name = (SELECT name FROM patients WHERE patients.id = encounters.patient_id)
            WHERE patient_name IS NULL OR TRIM(patient_name) = '';
        """)

        # Tự động ghi nhận các ca khám đã ký số vào hàng đợi nếu chưa có lượt
        cursor.execute("""
            INSERT INTO queue_items (queue_order, patient_id, encounter_id, reason, fee, type, status, created_at, updated_at)
            SELECT 
                (SELECT COALESCE(MAX(queue_order), 0) FROM queue_items) + ROW_NUMBER() OVER (ORDER BY e.visit_date ASC),
                e.patient_id, e.id, e.diagnosis, e.fee, 
                CASE WHEN e.is_walk_in = 1 THEN 'walk_in' ELSE 'general' END,
                'completed', e.created_at, COALESCE(e.signed_at, e.updated_at)
            FROM encounters e
            WHERE e.id NOT IN (SELECT encounter_id FROM queue_items WHERE encounter_id IS NOT NULL);
        """)

        conn.commit()

        # Đồng bộ chính xác encounters_count cho tất cả bệnh nhân
        cursor.execute("""
            UPDATE patients
            SET encounters_count = COALESCE(
                (SELECT COUNT(*) FROM encounters e WHERE e.patient_id = patients.id),
                0
            );
        """)
        conn.commit()

        # Kiểm tra và nạp Seed Data nếu bảng patients đang trống
        cursor.execute("SELECT COUNT(*) FROM patients;")
        count = cursor.fetchone()[0]
        if count == 0:
            _seed_initial_data(conn)


def _seed_initial_data(conn: sqlite3.Connection):
    """Nạp dữ liệu mẫu ban đầu chuẩn Vinmec để trải nghiệm trơn tru ngay lần chạy đầu."""
    cursor = conn.cursor()
    now_iso = datetime.now().isoformat()

    # 1. Seed Patients
    seed_patients = [
        (
            "BN-2026-089", "Lê Văn A", "Nam", "1978-05-14", 48, "0912.345.678", "001078012345", "vana.le@email.com",
            "O+", "DN-4-01-23-4567890", "Kỹ sư xây dựng", "Kinh", "Việt Nam", "Hà Nội", "Phường Dịch Vọng Hậu, Q. Cầu Giấy",
            "Số 18, ngõ 86 đường Trần Thái Tông", "Nguyễn Thị Bích", "0988.234.567", "Vợ/Chồng", "1980-08-20", "Nữ",
            "Số 18, ngõ 86 đường Trần Thái Tông, Hà Nội", "Penicillin, Aspirin", "Tăng huyết áp vô căn (1 năm)",
            json.dumps({"bp": "130/85", "hr": "88 bpm", "spo2": "98 %", "temp": "36.8 °C", "height": "172", "weight": "68", "bmi": "23.0 (Bình thường)"}),
            "waiting", 2, now_iso, now_iso
        ),
        (
            "BN-2026-090", "Trần Thị Mai", "Nữ", "1990-11-03", 36, "0988.112.233", "079190009876", "maitran.90@email.com",
            "A+", "GD-4-79-22-1234567", "Giáo viên", "Kinh", "Việt Nam", "TP. Hồ Chí Minh", "Phường Bến Nghé, Quận 1",
            "Số 45 Lê Lợi, Phường Bến Nghé", "Trần Văn Bình", "0903.456.789", "Bố/Mẹ", "1962-02-15", "Nam",
            "Số 45 Lê Lợi, Quận 1, TP.HCM", "Không có", "Đau nửa đầu Migraine",
            json.dumps({"bp": "115/75", "hr": "76 bpm", "spo2": "99 %", "temp": "36.5 °C", "height": "160", "weight": "52", "bmi": "20.3 (Bình thường)"}),
            "waiting", 1, now_iso, now_iso
        ),
        (
            "BN-2026-091", "Nguyễn Hoàng Long", "Nam", "1974-09-22", 52, "0903.998.877", "048074005566", "long.nguyen@email.com",
            "B+", "HT-2-48-21-9876543", "Kinh doanh tự do", "Kinh", "Việt Nam", "Đà Nẵng", "Phường Hải Châu 1, Q. Hải Châu",
            "120 Bạch Đằng, Hải Châu", "Lê Thị Thu", "0918.776.655", "Vợ/Chồng", "1976-12-10", "Nữ",
            "120 Bạch Đằng, Hải Châu, Đà Nẵng", "Aspirin", "Đái tháo đường Type 2 • Đau thắt lưng",
            json.dumps({"bp": "135/88", "hr": "82 bpm", "spo2": "98 %", "temp": "36.7 °C", "height": "168", "weight": "74", "bmi": "26.2 (Béo phì)"}),
            "waiting", 3, now_iso, now_iso
        )
    ]

    cursor.executemany("""
        INSERT INTO patients (
            id, name, gender, dob, age, phone, cccd, email, blood_type, insurance_code, job, ethnic, country, city, ward,
            address, rel_name, rel_phone, rel_relation, rel_dob, rel_gender, rel_address, allergies, chronic_diseases,
            vitals_latest, status, encounters_count, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, seed_patients)

    # 2. Seed Encounters with Rich 19-Page Form Data
    try:
        from test_pdf_preview.mock_data import (
            PRESET_ACUTE_NEURALGIA,
            PRESET_LUMBAR_RADICULOPATHY,
            PRESET_TRIGEMINAL_NEURALGIA,
            PRESET_CRPS_BUDAPEST
        )
        import copy
        p1 = copy.deepcopy(PRESET_ACUTE_NEURALGIA)
        p1.update({
            "patient_name": "Lê Văn A", "inp_patient_name": "Lê Văn A",
            "pid": "BN-2026-089", "inp_pid": "BN-2026-089", "age": 48, "inp_age": 48, "gender": "Nam", "inp_gender": "Nam",
            "main_syndrome": "Viêm đường hô hấp cấp, tức ngực sau xương ức",
            "preliminary_diagnosis": "J20 - Viêm phế quản cấp tính", "icd10": "J20", "inp_icd10": "J20",
            "vas_score": 4, "inp_vas_now": 4, "vas_now": 4, "physician_name": "BS. Nguyễn Minh Tuấn"
        })
        p2 = copy.deepcopy(PRESET_LUMBAR_RADICULOPATHY)
        p2.update({
            "patient_name": "Lê Văn A", "inp_patient_name": "Lê Văn A",
            "pid": "BN-2026-089", "inp_pid": "BN-2026-089", "age": 48, "inp_age": 48, "gender": "Nam", "inp_gender": "Nam",
            "main_syndrome": "Đau mỏi thắt lưng nhẹ, kiểm tra sức khỏe tổng quát",
            "preliminary_diagnosis": "Z00.0 - Khám kiểm tra sức khỏe tổng quát", "icd10": "Z00.0", "inp_icd10": "Z00.0",
            "vas_score": 2, "inp_vas_now": 2, "vas_now": 2, "physician_name": "BS. Trần Thu Hà"
        })
        p3 = copy.deepcopy(PRESET_TRIGEMINAL_NEURALGIA)
        p3.update({
            "patient_name": "Trần Thị Mai", "inp_patient_name": "Trần Thị Mai",
            "pid": "BN-2026-090", "inp_pid": "BN-2026-090", "age": 35, "inp_age": 35, "gender": "Nữ", "inp_gender": "Nữ",
            "main_syndrome": "Đau đầu căng thẳng hai bên thái dương, mất ngủ nhẹ",
            "preliminary_diagnosis": "G44.2 - Đau đầu do căng thẳng (Tension headache)", "icd10": "G44.2", "inp_icd10": "G44.2",
            "vas_score": 6, "inp_vas_now": 6, "vas_now": 6, "physician_name": "BS. Trần Thu Hà"
        })
        p4 = copy.deepcopy(PRESET_CRPS_BUDAPEST)
        p4.update({
            "patient_name": "Nguyễn Hoàng Long", "inp_patient_name": "Nguyễn Hoàng Long",
            "pid": "BN-2026-091", "inp_pid": "BN-2026-091", "age": 52, "inp_age": 52, "gender": "Nam", "inp_gender": "Nam",
            "main_syndrome": "Tê bì nóng rát bàn chân, đau thần kinh ngoại biên do tiểu đường",
            "preliminary_diagnosis": "E11 - Đái tháo đường Type 2 không phụ thuộc Insulin", "icd10": "E11", "inp_icd10": "E11",
            "vas_score": 5, "inp_vas_now": 5, "vas_now": 5, "physician_name": "BS. Lê Quang Hùng"
        })
        fd_p1 = json.dumps(p1, ensure_ascii=False)
        fd_p2 = json.dumps(p2, ensure_ascii=False)
        fd_p3 = json.dumps(p3, ensure_ascii=False)
        fd_p4 = json.dumps(p4, ensure_ascii=False)
    except Exception:
        fd_p1 = json.dumps({"inp_patient_name": "Lê Văn A", "inp_pid": "BN-2026-089", "inp_age": 48, "inp_gender": "Nam", "inp_preliminary_diagnosis": "Viêm phế quản cấp tính"})
        fd_p2 = json.dumps({"inp_patient_name": "Lê Văn A", "inp_pid": "BN-2026-089", "inp_preliminary_diagnosis": "Khám sức khỏe tổng quát"})
        fd_p3 = json.dumps({"inp_patient_name": "Trần Thị Mai", "inp_pid": "BN-2026-090", "inp_preliminary_diagnosis": "Đau đầu do căng thẳng"})
        fd_p4 = json.dumps({"inp_patient_name": "Nguyễn Hoàng Long", "inp_pid": "BN-2026-091", "inp_preliminary_diagnosis": "Đái tháo đường Type 2"})

    seed_encounters = [
        (
            "EMR-2026-068", "BN-2026-089", "BS. Nguyễn Minh Tuấn (CK Nội Hô Hấp)",
            "Trung tâm Quản lý và Điều trị Đau Vinmec", "2026-05-14 09:15:00",
            "Ho có đờm, rát họng kéo dài sau cảm lạnh",
            "Ho từng cơn nhiều về đêm, đờm trắng trong, rát sau xương ức",
            "J20 - Viêm phế quản cấp tính", "J20",
            json.dumps({"bp": "125/80 mmHg", "hr": "84 bpm", "spo2": "98%", "temp": "37.1 °C"}),
            "Augmentin 1g (14 viên) • Acemuc 200mg (20 gói) • Paracetamol 500mg (10 viên)",
            "", "outputs/recordings/EMR-2026-068.wav", "03:45",
            json.dumps([
                {"id": "turn_1", "start": 0.0, "end": 4.2, "speaker_id": "Speaker 1", "text": "Chào anh, hôm nay anh cảm thấy trong người thế nào?"},
                {"id": "turn_2", "start": 4.5, "end": 9.8, "speaker_id": "Speaker 2", "text": "Chào bác sĩ, tôi bị ho nhiều đờm rát cổ họng ba hôm nay rồi."}
            ]),
            fd_p1,
            "signed", "2026-05-14 09:15:00", "2026-05-14 09:45:00", "2026-05-14 09:45:00"
        ),
        (
            "EMR-2026-012", "BN-2026-089", "BS. Trần Thu Hà (CK Nội Tổng Quát)",
            "Trung tâm Khám Sức Khỏe Tổng Quát", "2026-01-10 14:30:00",
            "Khám sức khỏe định kỳ đầu năm",
            "Không có triệu chứng bất thường, thể trạng ổn định",
            "Z00.0 - Khám kiểm tra sức khỏe tổng quát", "Z00.0",
            json.dumps({"bp": "120/80 mmHg", "hr": "78 bpm", "spo2": "99%", "temp": "36.6 °C"}),
            "Multivitamin tổng hợp (30 viên)",
            "", None, "02:30",
            json.dumps([]),
            fd_p2,
            "signed", "2026-01-10 14:30:00", "2026-01-10 15:00:00", "2026-01-10 15:00:00"
        ),
        (
            "EMR-2026-074", "BN-2026-090", "BS. Trần Thu Hà (CK Nội Thần Kinh)",
            "Khoa Thần Kinh Vinmec", "2026-06-02 10:00:00",
            "Đau đầu căng thẳng, mất ngủ nhẹ",
            "Đau âm ỉ hai bên thái dương, ngủ chập chờn, mỏi vai gáy",
            "G44.2 - Đau đầu do căng thẳng (Tension headache)", "G44.2",
            json.dumps({"bp": "110/70 mmHg", "hr": "74 bpm", "spo2": "99%", "temp": "36.5 °C"}),
            "Magnesium B6 (20 viên) • Ginkgo Biloba 120mg (30 viên)",
            "", None, "04:10",
            json.dumps([]),
            fd_p3,
            "signed", "2026-06-02 10:00:00", "2026-06-02 10:30:00", "2026-06-02 10:30:00"
        ),
        (
            "EMR-2026-079", "BN-2026-091", "BS. Lê Quang Hùng (CK Nội Tiết)",
            "Khoa Nội Tiết Vinmec", "2026-08-19 10:15:00",
            "Tái khám định kỳ tiểu đường Type 2",
            "Đường huyết đói 6.8 mmol/L, HbA1c 6.9%, không tê bì chân tay",
            "E11 - Đái tháo đường Type 2 không phụ thuộc Insulin", "E11",
            json.dumps({"bp": "130/82 mmHg", "hr": "80 bpm", "spo2": "98%", "temp": "36.7 °C"}),
            "Metformin 850mg (60 viên) • Gliclazide MR 60mg (30 viên)",
            "", None, "05:00",
            json.dumps([]),
            fd_p4,
            "signed", "2026-08-19 10:15:00", "2026-08-19 10:45:00", "2026-08-19 10:45:00"
        )
    ]

    cursor.executemany("""
        INSERT INTO encounters (
            id, patient_id, doctor_name, department, visit_date, reason, symptoms, diagnosis, icd10,
            vitals, medications, fee, audio_path, audio_duration, transcript_turns, form_data, status,
            created_at, updated_at, signed_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, seed_encounters)

    # 3. Seed Queue Items
    seed_queue = [
        (1, "BN-2026-089", None, "Tức ngực, ho dai dẳng", "", "acute", "waiting", now_iso, now_iso),
        (2, "BN-2026-090", None, "Đau đầu, chóng mặt từng cơn", "", "acute", "waiting", now_iso, now_iso),
        (3, "BN-2026-091", None, "Khám định kỳ tiểu đường Type 2", "", "chronic", "waiting", now_iso, now_iso)
    ]
    cursor.executemany("""
        INSERT INTO queue_items (queue_order, patient_id, encounter_id, reason, fee, type, status, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, seed_queue)

    # 4. Seed Appointments
    seed_appointments = [
        ("APPT-2026-001", "BN-2026-089", "BS. Nguyễn Minh Tuấn", "respiratory", "2026-08-22", "09:00", "Tái khám theo dõi hô hấp", "", "confirmed", "Tái khám sau đợt uống thuốc", now_iso, now_iso),
        ("APPT-2026-002", "BN-2026-090", "BS. Trần Thu Hà", "neuro", "2026-08-22", "10:30", "Kiểm tra triệu chứng đau đầu", "", "confirmed", "Đo lại điện não nếu cần", now_iso, now_iso),
        ("APPT-2026-003", "BN-2026-091", "BS. Lê Quang Hùng", "endocrine", "2026-08-23", "08:30", "Xét nghiệm máu & HbA1c định kỳ", "", "pending", "Bệnh nhân cần nhịn ăn sáng", now_iso, now_iso)
    ]
    cursor.executemany("""
        INSERT INTO appointments (id, patient_id, doctor_name, specialty, appt_date, appt_time, reason, fee, status, notes, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, seed_appointments)

    conn.commit()


# ==============================================================================
# REPOSITORY CRUD FUNCTIONS
# ==============================================================================

def get_all_patients(
    search: Optional[str] = None,
    gender: Optional[str] = None,
    allergy: Optional[str] = None,
    profile_status: Optional[str] = "complete"
) -> List[Dict[str, Any]]:
    with get_db_connection() as conn:
        query = """
            SELECT p.*,
                   COALESCE((SELECT COUNT(*) FROM encounters e WHERE e.patient_id = p.id), 0) AS encounters_count
            FROM patients p
            WHERE 1=1
        """
        params = []
        if profile_status and profile_status != "all":
            query += " AND p.profile_status = ?"
            params.append(profile_status)
        if search:
            s = f"%{search.strip().lower()}%"
            query += " AND (LOWER(p.name) LIKE ? OR LOWER(p.id) LIKE ? OR p.phone LIKE ? OR p.cccd LIKE ?)"
            params.extend([s, s, s, s])
        if gender and gender != "all":
            query += " AND p.gender = ?"
            params.append(gender)
        if allergy == "allergy":
            query += " AND p.allergies != 'Không có' AND p.allergies IS NOT NULL"
        elif allergy == "no_allergy":
            query += " AND (p.allergies = 'Không có' OR p.allergies IS NULL)"

        query += " ORDER BY p.id ASC;"
        rows = conn.execute(query, params).fetchall()
        result = []
        for r in rows:
            d = dict(r)
            if d.get("vitals_latest"):
                try:
                    d["vitals"] = json.loads(d["vitals_latest"])
                except Exception:
                    d["vitals"] = {}
            result.append(d)
        return result


def get_patient_by_id(patient_id: str) -> Optional[Dict[str, Any]]:
    with get_db_connection() as conn:
        row = conn.execute("""
            SELECT p.*,
                   COALESCE((SELECT COUNT(*) FROM encounters e WHERE e.patient_id = p.id), 0) AS encounters_count
            FROM patients p
            WHERE p.id = ?;
        """, (patient_id,)).fetchone()
        if not row:
            return None
        d = dict(row)
        if d.get("vitals_latest"):
            try:
                d["vitals"] = json.loads(d["vitals_latest"])
            except Exception:
                d["vitals"] = {}
        return d


def upsert_patient(patient_data: Dict[str, Any]) -> Dict[str, Any]:
    with get_db_connection() as conn:
        now_iso = datetime.now().isoformat()
        p_id = patient_data.get("id") or patient_data.get("code")
        if not p_id:
            # Tạo mã tự động duy nhất không bị trùng lặp
            rows = conn.execute("SELECT id FROM patients WHERE id LIKE 'BN-2026-%';").fetchall()
            max_num = 90
            for r in rows:
                try:
                    val = int(r[0].replace("BN-2026-", ""))
                    if val > max_num:
                        max_num = val
                except Exception:
                    pass
            p_id = f"BN-2026-{max_num + 1:03d}"

        vitals = patient_data.get("vitals") or patient_data.get("vitals_latest") or {}
        vitals_json = json.dumps(vitals) if isinstance(vitals, dict) else str(vitals)

        existing = conn.execute("SELECT id FROM patients WHERE id = ?;", (p_id,)).fetchone()
        if existing:
            conn.execute("""
                UPDATE patients SET
                    name = COALESCE(?, name),
                    gender = COALESCE(?, gender),
                    dob = COALESCE(?, dob),
                    age = COALESCE(?, age),
                    phone = COALESCE(?, phone),
                    cccd = COALESCE(?, cccd),
                    email = COALESCE(?, email),
                    blood_type = COALESCE(?, blood_type),
                    insurance_code = COALESCE(?, insurance_code),
                    job = COALESCE(?, job),
                    ethnic = COALESCE(?, ethnic),
                    country = COALESCE(?, country),
                    city = COALESCE(?, city),
                    ward = COALESCE(?, ward),
                    address = COALESCE(?, address),
                    rel_name = COALESCE(?, rel_name),
                    rel_phone = COALESCE(?, rel_phone),
                    rel_relation = COALESCE(?, rel_relation),
                    rel_dob = COALESCE(?, rel_dob),
                    rel_gender = COALESCE(?, rel_gender),
                    rel_address = COALESCE(?, rel_address),
                    allergies = COALESCE(?, allergies),
                    chronic_diseases = COALESCE(?, chronic_diseases),
                    vitals_latest = COALESCE(?, vitals_latest),
                    status = COALESCE(?, status),
                    profile_status = COALESCE(?, profile_status),
                    updated_at = ?
                WHERE id = ?;
            """, (
                patient_data.get("name"), patient_data.get("gender"), patient_data.get("dob"),
                patient_data.get("age"), patient_data.get("phone"), patient_data.get("cccd"),
                patient_data.get("email"), patient_data.get("blood") or patient_data.get("blood_type"),
                patient_data.get("bhyt") or patient_data.get("insurance_code"), patient_data.get("job"),
                patient_data.get("ethnic"), patient_data.get("country"), patient_data.get("city"),
                patient_data.get("ward"), patient_data.get("address"), patient_data.get("relName") or patient_data.get("rel_name"),
                patient_data.get("relPhone") or patient_data.get("rel_phone"), patient_data.get("relRelation") or patient_data.get("rel_relation"),
                patient_data.get("relDob") or patient_data.get("rel_dob"), patient_data.get("relGender") or patient_data.get("rel_gender"),
                patient_data.get("relAddress") or patient_data.get("rel_address"), patient_data.get("allergy") or patient_data.get("allergies"),
                patient_data.get("chronic_diseases"), vitals_json, patient_data.get("status"),
                patient_data.get("profile_status"), now_iso, p_id
            ))
        else:
            conn.execute("""
                INSERT INTO patients (
                    id, name, gender, dob, age, phone, cccd, email, blood_type, insurance_code, job,
                    ethnic, country, city, ward, address, rel_name, rel_phone, rel_relation, rel_dob,
                    rel_gender, rel_address, allergies, chronic_diseases, vitals_latest, status, profile_status,
                    encounters_count, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?);
            """, (
                p_id, patient_data.get("name", "Bệnh Nhân Mới"), patient_data.get("gender", "Nam"),
                patient_data.get("dob", "1980-01-01"), patient_data.get("age", 40),
                patient_data.get("phone", ""), patient_data.get("cccd", ""), patient_data.get("email", ""),
                patient_data.get("blood") or patient_data.get("blood_type", "O+"),
                patient_data.get("bhyt") or patient_data.get("insurance_code", ""),
                patient_data.get("job", ""), patient_data.get("ethnic", "Kinh"),
                patient_data.get("country", "Việt Nam"), patient_data.get("city", "Hà Nội"),
                patient_data.get("ward", ""), patient_data.get("address", ""),
                patient_data.get("relName") or patient_data.get("rel_name", ""),
                patient_data.get("relPhone") or patient_data.get("rel_phone", ""),
                patient_data.get("relRelation") or patient_data.get("rel_relation", ""),
                patient_data.get("relDob") or patient_data.get("rel_dob", ""),
                patient_data.get("relGender") or patient_data.get("rel_gender", ""),
                patient_data.get("relAddress") or patient_data.get("rel_address", ""),
                patient_data.get("allergy") or patient_data.get("allergies", "Không có"),
                patient_data.get("chronic_diseases", ""), vitals_json,
                patient_data.get("status", "waiting"), patient_data.get("profile_status", "complete"), now_iso, now_iso
            ))
        conn.commit()
        return get_patient_by_id(p_id)


# --- QUEUE REPOSITORY ---
def get_queue_items(today_only: bool = True) -> List[Dict[str, Any]]:
    today_str = datetime.now().strftime("%Y-%m-%d")
    with get_db_connection() as conn:
        where_clause = ""
        params = []
        if today_only:
            where_clause = "WHERE q.status IN ('waiting', 'in_progress') OR (q.status = 'completed' AND substr(q.updated_at, 1, 10) = ?)"
            params.append(today_str)

        sql = f"""
            SELECT q.*, p.name as patient_name, p.age as patient_age, p.gender as patient_gender,
                   p.phone as patient_phone, p.allergies as patient_allergy, p.city as patient_city,
                   p.vitals_latest as patient_vitals,
                   p.profile_status as patient_profile_status,
                   p.insurance_code as patient_insurance_code,
                   COALESCE(e.is_walk_in, CASE WHEN q.type = 'walk_in' THEN 1 ELSE 0 END) as is_walk_in
            FROM queue_items q
            LEFT JOIN patients p ON q.patient_id = p.id
            LEFT JOIN encounters e ON q.encounter_id = e.id
            {where_clause}
            ORDER BY 
                CASE 
                    WHEN q.status = 'in_progress' THEN 1
                    WHEN q.status = 'waiting' THEN 2
                    ELSE 3
                END ASC,
                CASE 
                    WHEN q.status = 'waiting' THEN q.queue_order
                    ELSE 999999
                END ASC,
                q.updated_at DESC;
        """
        rows = conn.execute(sql, params).fetchall()
        result = []
        for r in rows:
            d = dict(r)
            if d.get("patient_vitals"):
                try:
                    d["vitals"] = json.loads(d["patient_vitals"])
                except Exception:
                    d["vitals"] = {}
            result.append(d)
        return result


def add_to_queue(patient_id: str, reason: str = "Khám sức khỏe", fee: str = "", q_type: str = "general") -> Dict[str, Any]:
    with get_db_connection() as conn:
        now_iso = datetime.now().isoformat()
        row = conn.execute("SELECT COALESCE(MAX(queue_order), 0) + 1 FROM queue_items;").fetchone()
        next_order = row[0]

        cursor = conn.execute("""
            INSERT INTO queue_items (queue_order, patient_id, reason, fee, type, status, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, 'waiting', ?, ?);
        """, (next_order, patient_id, reason, fee, q_type, now_iso, now_iso))
        item_id = cursor.lastrowid
        conn.commit()
        return {"id": item_id, "queue_order": next_order, "patient_id": patient_id, "status": "waiting"}


def update_queue_status(queue_id: int, status: str, encounter_id: Optional[str] = None):
    with get_db_connection() as conn:
        now_iso = datetime.now().isoformat()
        conn.execute("""
            UPDATE queue_items SET status = ?, encounter_id = COALESCE(?, encounter_id), updated_at = ?
            WHERE id = ?;
        """, (status, encounter_id, now_iso, queue_id))
        conn.commit()


def remove_from_queue(queue_id: int):
    with get_db_connection() as conn:
        conn.execute("DELETE FROM queue_items WHERE id = ?;", (queue_id,))
        conn.commit()


# --- ENCOUNTERS REPOSITORY ---
def get_all_encounters(patient_id: Optional[str] = None, icd10: Optional[str] = None, status: Optional[str] = None) -> List[Dict[str, Any]]:
    with get_db_connection() as conn:
        query = """
            SELECT e.id, e.patient_id, e.doctor_name, e.department, e.visit_date, e.reason, e.symptoms,
                   e.diagnosis, e.icd10, e.vitals, e.medications, e.fee, e.audio_path, e.audio_duration,
                   e.transcript_turns, e.form_data, COALESCE(e.form_id, '30_benh_an_dau') as form_id,
                   e.status, e.created_at, e.updated_at, e.signed_at,
                   e.is_walk_in,
                   COALESCE(NULLIF(TRIM(e.patient_name), ''), p.name, 'Bệnh Nhân') as patient_name,
                   p.gender as patient_gender, p.age as patient_age,
                   p.phone as patient_phone, p.allergies as patient_allergy, p.blood_type as patient_blood,
                   p.insurance_code as patient_bhyt, p.address as patient_address, p.city as patient_city,
                   p.profile_status as patient_profile_status
            FROM encounters e
            LEFT JOIN patients p ON e.patient_id = p.id
            WHERE 1=1
        """
        params = []
        if patient_id:
            query += " AND e.patient_id = ?"
            params.append(patient_id)
        if icd10 and icd10 != "all":
            query += " AND e.icd10 LIKE ?"
            params.append(f"%{icd10}%")
        if status and status != "all":
            query += " AND e.status = ?"
            params.append(status)

        query += " ORDER BY e.visit_date DESC;"
        rows = conn.execute(query, params).fetchall()
        result = []
        for r in rows:
            d = dict(r)
            if d.get("vitals"):
                try:
                    d["vitals_parsed"] = json.loads(d["vitals"])
                except Exception:
                    d["vitals_parsed"] = {}
            if d.get("transcript_turns"):
                try:
                    d["turns_parsed"] = json.loads(d["transcript_turns"])
                except Exception:
                    d["turns_parsed"] = []
            if d.get("form_data"):
                try:
                    d["form_data_parsed"] = json.loads(d["form_data"])
                except Exception:
                    d["form_data_parsed"] = {}
            result.append(d)
        return result


def get_encounter_by_id(encounter_id: str) -> Optional[Dict[str, Any]]:
    with get_db_connection() as conn:
        row = conn.execute("""
            SELECT e.id, e.patient_id, e.doctor_name, e.department, e.visit_date, e.reason, e.symptoms,
                   e.diagnosis, e.icd10, e.vitals, e.medications, e.fee, e.audio_path, e.audio_duration,
                   e.transcript_turns, e.form_data, COALESCE(e.form_id, '30_benh_an_dau') as form_id,
                   e.status, e.created_at, e.updated_at, e.signed_at,
                   e.is_walk_in,
                   COALESCE(NULLIF(TRIM(e.patient_name), ''), p.name, 'Bệnh Nhân') as patient_name,
                   p.gender as patient_gender, p.age as patient_age,
                   p.phone as patient_phone, p.allergies as patient_allergy, p.blood_type as patient_blood,
                   p.insurance_code as patient_bhyt, p.address as patient_address, p.city as patient_city,
                   p.profile_status as patient_profile_status
            FROM encounters e
            LEFT JOIN patients p ON e.patient_id = p.id
            WHERE e.id = ?;
        """, (encounter_id,)).fetchone()
        if not row:
            return None
        d = dict(row)
        if d.get("vitals"):
            try:
                d["vitals_parsed"] = json.loads(d["vitals"])
            except Exception:
                d["vitals_parsed"] = {}
        if d.get("transcript_turns"):
            try:
                d["turns_parsed"] = json.loads(d["transcript_turns"])
            except Exception:
                d["turns_parsed"] = []
        if d.get("form_data"):
            try:
                d["form_data_parsed"] = json.loads(d["form_data"])
            except Exception:
                d["form_data_parsed"] = {}
        return d


def search_matching_patients(name: str = "", phone: Optional[str] = None) -> List[Dict[str, Any]]:
    """Tìm kiếm gợi ý bệnh nhân cũ trùng tên hoặc số điện thoại để hỗ trợ ca Khám Ngay."""
    with get_db_connection() as conn:
        name_clean = name.strip().lower() if name else ""
        phone_clean = phone.strip() if phone else ""
        if not name_clean and not phone_clean:
            return []

        query = """
            SELECT id, name, gender, age, dob, phone, cccd, insurance_code,
                   allergies, chronic_diseases, vitals_latest, profile_status
            FROM patients
            WHERE profile_status = 'complete'
        """
        params = []
        conditions = []
        if name_clean:
            conditions.append("LOWER(name) LIKE ?")
            params.append(f"%{name_clean}%")
        if phone_clean:
            conditions.append("phone LIKE ?")
            params.append(f"%{phone_clean}%")

        query += " AND (" + " OR ".join(conditions) + ") ORDER BY encounters_count DESC, id ASC LIMIT 5;"
        rows = conn.execute(query, params).fetchall()
        result = []
        for r in rows:
            d = dict(r)
            if d.get("vitals_latest"):
                try:
                    d["vitals"] = json.loads(d["vitals_latest"])
                except Exception:
                    d["vitals"] = {}
            result.append(d)
        return result


def _extract_patient_name_from_form(form_data: Optional[Dict[str, Any]]) -> Optional[str]:
    if not isinstance(form_data, dict):
        return None
    hc = form_data.get("hanhChinh") if isinstance(form_data.get("hanhChinh"), dict) else {}
    return (
        form_data.get("inp_patient_name")
        or form_data.get("patient_name")
        or hc.get("hoVaTen")
        or form_data.get("hanhChinh.hoVaTen")
    )


def save_or_update_draft_encounter(
    encounter_id: str,
    patient_id: Optional[str] = None,
    patient_name: Optional[str] = None,
    form_data: Optional[Dict[str, Any]] = None,
    transcript_turns: Optional[List[Dict[str, Any]]] = None,
    audio_path: Optional[str] = None,
    audio_duration: Optional[str] = None,
    doctor_name: str = "BS. Nguyễn Minh Tuấn",
    diagnosis: Optional[str] = None,
    icd10: Optional[str] = None,
    form_id: Optional[str] = None
) -> Dict[str, Any]:
    with get_db_connection() as conn:
        now_iso = datetime.now().isoformat()

        # Ca đã ký số: chỉ nhận thêm lời thoại và ghi âm đến muộn, không đụng tới nội dung bác sĩ đã ký
        signed = conn.execute("SELECT 1 FROM encounters WHERE id = ? AND status = 'signed';", (encounter_id,)).fetchone()
        if signed:
            conn.execute("""
                UPDATE encounters SET
                    transcript_turns = COALESCE(?, transcript_turns),
                    audio_path = COALESCE(?, audio_path),
                    audio_duration = COALESCE(?, audio_duration)
                WHERE id = ?;
            """, (
                json.dumps(transcript_turns, ensure_ascii=False) if transcript_turns else None,
                audio_path, audio_duration, encounter_id
            ))
            conn.commit()
            return get_encounter_by_id(encounter_id)

        # Trích xuất tên bệnh nhân thực tế (hỗ trợ cả form 19 trang lẫn form TT32)
        p_name = patient_name or _extract_patient_name_from_form(form_data)

        # Xử lý patient_id: nếu chưa có, kiểm tra form hoặc tự sinh mã tạm
        target_pid = patient_id or (form_data.get("inp_pid") if form_data else None) or (form_data.get("pid") if form_data else None)
        if not target_pid or target_pid.strip() == "":
            row = conn.execute("SELECT COUNT(*) FROM patients;").fetchone()
            target_pid = f"BN-2026-{row[0] + 95:03d}"

        # Đảm bảo hồ sơ bệnh nhân tồn tại
        pat_check = conn.execute("SELECT id, name FROM patients WHERE id = ?;", (target_pid,)).fetchone()
        if not pat_check:
            actual_name = p_name or "Bệnh Nhân Vãng Lai"
            conn.execute("""
                INSERT INTO patients (id, name, gender, dob, age, profile_status, created_at, updated_at)
                VALUES (?, ?, 'Nam', '1985-01-01', 40, 'walk_in_pending', ?, ?);
            """, (target_pid, actual_name, now_iso, now_iso))
        elif p_name and pat_check[1] and pat_check[1] != "Bệnh Nhân Vãng Lai" and p_name.strip().lower() != pat_check[1].strip().lower():
            # Tên ca khám khác hoàn toàn tên bệnh nhân cũ -> cấp mã mới cho draft
            row = conn.execute("SELECT COUNT(*) FROM patients;").fetchone()
            new_num = row[0] + 95
            target_pid = f"BN-2026-{new_num:03d}"
            while conn.execute("SELECT id FROM patients WHERE id = ?;", (target_pid,)).fetchone():
                new_num += 1
                target_pid = f"BN-2026-{new_num:03d}"
            conn.execute("""
                INSERT INTO patients (id, name, gender, dob, age, profile_status, created_at, updated_at)
                VALUES (?, ?, 'Nam', '1985-01-01', 40, 'walk_in_pending', ?, ?);
            """, (target_pid, p_name, now_iso, now_iso))
        elif p_name and pat_check[1] == "Bệnh Nhân Vãng Lai":
            # Cập nhật tên nếu trước đó là tạm
            conn.execute("UPDATE patients SET name = ?, updated_at = ? WHERE id = ?;", (p_name, now_iso, target_pid))

        existing = conn.execute("SELECT id FROM encounters WHERE id = ?;", (encounter_id,)).fetchone()
        form_json = json.dumps(form_data, ensure_ascii=False) if form_data else "{}"
        turns_json = json.dumps(transcript_turns, ensure_ascii=False) if transcript_turns else "[]"

        if existing:
            conn.execute("""
                UPDATE encounters SET
                    patient_id = ?,
                    patient_name = COALESCE(?, patient_name),
                    form_data = CASE WHEN ? != '{}' THEN ? ELSE form_data END,
                    form_id = COALESCE(?, form_id),
                    transcript_turns = CASE WHEN ? != '[]' THEN ? ELSE transcript_turns END,
                    audio_path = COALESCE(?, audio_path),
                    audio_duration = COALESCE(?, audio_duration),
                    diagnosis = COALESCE(?, diagnosis),
                    icd10 = COALESCE(?, icd10),
                    updated_at = ?
                WHERE id = ?;
            """, (
                target_pid, p_name,
                form_json, form_json, form_id, turns_json, turns_json,
                audio_path, audio_duration, diagnosis, icd10, now_iso, encounter_id
            ))
        else:
            conn.execute("""
                INSERT INTO encounters (
                    id, patient_id, patient_name, is_walk_in, doctor_name, visit_date, diagnosis, icd10,
                    audio_path, audio_duration, transcript_turns, form_data, form_id, status,
                    created_at, updated_at
                ) VALUES (?, ?, ?, 1, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'draft', ?, ?);
            """, (
                encounter_id, target_pid, p_name or "Bệnh Nhân Vãng Lai", doctor_name, now_iso, diagnosis or "Đang thăm khám",
                icd10 or "Z00", audio_path, audio_duration or "00:00", turns_json, form_json,
                form_id or "30_benh_an_dau", now_iso, now_iso
            ))
        conn.commit()
        return get_encounter_by_id(encounter_id)


def finalize_encounter(
    encounter_id: str,
    doctor_name: str,
    diagnosis: str,
    icd10: str,
    form_data: Dict[str, Any],
    vitals: Optional[Dict[str, Any]] = None,
    medications: Optional[str] = None,
    fee: str = "",
    audio_path: Optional[str] = None,
    audio_duration: Optional[str] = None,
    patient_id: Optional[str] = None,
    patient_name: Optional[str] = None,
    is_new_patient: bool = False,
    form_id: Optional[str] = None
) -> Dict[str, Any]:
    with get_db_connection() as conn:
        now_iso = datetime.now().isoformat()
        
        # 1. Trích xuất họ tên bệnh nhân thực tế từ tham số hoặc form_data
        p_name = patient_name or _extract_patient_name_from_form(form_data)
        p_name = p_name.strip() if p_name else ""
        if not p_name:
            p_name = f"Bệnh Nhân Vãng Lai ({datetime.now().strftime('%d/%m %H:%M')})"

        # 2. Xử lý lưu hồ sơ bệnh nhân: Mới hoàn toàn hay Ghép vào BN cũ
        target_pid = patient_id
        if not target_pid and not is_new_patient:
            draft_row = conn.execute("SELECT patient_id FROM encounters WHERE id = ?;", (encounter_id,)).fetchone()
            if draft_row and draft_row[0]:
                target_pid = draft_row[0]
        is_walk_in = 0

        # Nếu bác sĩ chọn tạo bệnh nhân mới HOẶC chưa có patient_id
        should_create_new = is_new_patient or not target_pid or target_pid == "NEW_PATIENT" or target_pid.strip() == ""
        if not should_create_new:
            # Kiểm tra xem mã này có thật trong CSDL chưa
            pat_row = conn.execute("SELECT id, name FROM patients WHERE id = ?;", (target_pid,)).fetchone()
            if not pat_row:
                should_create_new = True
            elif p_name and pat_row[1] and pat_row[1] != "Bệnh Nhân Vãng Lai" and p_name.strip().lower() != pat_row[1].strip().lower():
                # Tên ca khám khác tên bệnh nhân trong CSDL của target_pid -> tạo hồ sơ bệnh nhân mới
                should_create_new = True

        if should_create_new:
            # Tự động cấp mã bệnh nhân mới duy nhất
            row = conn.execute("SELECT COUNT(*) FROM patients;").fetchone()
            new_num = row[0] + 95
            target_pid = f"BN-2026-{new_num:03d}"
            while conn.execute("SELECT id FROM patients WHERE id = ?;", (target_pid,)).fetchone():
                new_num += 1
                target_pid = f"BN-2026-{new_num:03d}"

            is_walk_in = 1
            gender = (form_data.get("inp_gender") or form_data.get("gender") or "Nam") if form_data else "Nam"
            dob = (form_data.get("inp_dob") or form_data.get("dob") or "1985-01-01") if form_data else "1985-01-01"
            try:
                age = int(form_data.get("inp_age") or form_data.get("age") or 40) if form_data else 40
            except Exception:
                age = 40
            phone = (form_data.get("inp_phone") or form_data.get("phone") or form_data.get("inp_mobile_phone") or "") if form_data else ""
            cccd = (form_data.get("inp_cccd") or "") if form_data else ""
            address = (form_data.get("inp_address") or form_data.get("address") or "") if form_data else ""
            allergies = (form_data.get("inp_allergies") or form_data.get("allergies") or "Không có") if form_data else "Không có"
            chronic = (form_data.get("inp_chronic_diseases") or "") if form_data else ""
            vitals_json = json.dumps(vitals, ensure_ascii=False) if vitals else "{}"

            conn.execute("""
                INSERT INTO patients (
                    id, name, gender, dob, age, phone, cccd, address, allergies,
                    chronic_diseases, vitals_latest, status, profile_status,
                    encounters_count, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'completed', 'walk_in_pending', 1, ?, ?);
            """, (target_pid, p_name, gender, dob, age, phone, cccd, address, allergies, chronic, vitals_json, now_iso, now_iso))
        else:
            # Ghép vào bệnh nhân cũ: Cập nhật số lần khám và sinh hiệu
            vitals_json = json.dumps(vitals, ensure_ascii=False) if vitals else "{}"
            conn.execute("""
                UPDATE patients SET
                    vitals_latest = CASE WHEN ? != '{}' THEN ? ELSE vitals_latest END,
                    encounters_count = encounters_count + 1,
                    status = 'completed',
                    updated_at = ?
                WHERE id = ?;
            """, (vitals_json, vitals_json, now_iso, target_pid))

        # 3. Xử lý đường dẫn file ghi âm (Copy vào outputs/recordings nếu là upload)
        final_audio_path = audio_path
        if audio_path and os.path.exists(audio_path):
            os.makedirs(RECORDINGS_DIR, exist_ok=True)
            dest_audio = os.path.join(RECORDINGS_DIR, f"{encounter_id}.wav").replace("\\", "/")
            if os.path.abspath(audio_path) != os.path.abspath(dest_audio):
                try:
                    import shutil
                    shutil.copyfile(audio_path, dest_audio)
                    final_audio_path = dest_audio
                except Exception as e:
                    pass

        # 4. Lưu / Khóa sổ ca khám trong bảng encounters
        form_json = json.dumps(form_data, ensure_ascii=False)
        vitals_json = json.dumps(vitals, ensure_ascii=False) if vitals else "{}"
        
        enc_exists = conn.execute("SELECT id FROM encounters WHERE id = ?;", (encounter_id,)).fetchone()
        if enc_exists:
            conn.execute("""
                UPDATE encounters SET
                    patient_id = ?,
                    patient_name = ?,
                    is_walk_in = ?,
                    doctor_name = ?,
                    diagnosis = ?,
                    icd10 = ?,
                    form_data = ?,
                    form_id = COALESCE(?, form_id),
                    vitals = ?,
                    medications = ?,
                    fee = ?,
                    audio_path = COALESCE(?, audio_path),
                    audio_duration = COALESCE(?, audio_duration),
                    status = 'signed',
                    signed_at = ?,
                    updated_at = ?
                WHERE id = ?;
            """, (
                target_pid, p_name, is_walk_in, doctor_name, diagnosis, icd10, form_json, form_id, vitals_json,
                medications, fee, final_audio_path, audio_duration, now_iso, now_iso, encounter_id
            ))
        else:
            conn.execute("""
                INSERT INTO encounters (
                    id, patient_id, patient_name, is_walk_in, doctor_name, visit_date, diagnosis,
                    icd10, form_data, form_id, vitals, medications, fee, audio_path, audio_duration, status,
                    signed_at, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'signed', ?, ?, ?);
            """, (
                encounter_id, target_pid, p_name, is_walk_in, doctor_name, now_iso, diagnosis,
                icd10, form_json, form_id or "30_benh_an_dau", vitals_json, medications, fee, final_audio_path, audio_duration,
                now_iso, now_iso, now_iso
            ))

        # 5. Cập nhật trạng thái hoàn tất hàng đợi (hoặc tự động thêm mục đã khám cho ca Khám Ngay / Vãng Lai)
        cursor_q = conn.execute("""
            UPDATE queue_items SET status = 'completed', encounter_id = ?, updated_at = ?
            WHERE patient_id = ? AND (status = 'waiting' OR status = 'in_progress');
        """, (encounter_id, now_iso, target_pid))

        if cursor_q.rowcount == 0:
            row_order = conn.execute("SELECT COALESCE(MAX(queue_order), 0) + 1 FROM queue_items;").fetchone()
            next_order = row_order[0]
            conn.execute("""
                INSERT INTO queue_items (
                    queue_order, patient_id, encounter_id, reason, fee, type, status, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, 'walk_in', 'completed', ?, ?);
            """, (
                next_order, target_pid, encounter_id, diagnosis or "Khám ngay (Vãng lai)", fee or "", now_iso, now_iso
            ))

        conn.execute("""
            UPDATE patients
            SET encounters_count = COALESCE((SELECT COUNT(*) FROM encounters e WHERE e.patient_id = patients.id), 0),
                updated_at = ?
            WHERE id = ?;
        """, (now_iso, target_pid))
        conn.commit()
        return get_encounter_by_id(encounter_id)


def update_encounter_form_data(
    encounter_id: str,
    form_data: Dict[str, Any],
    diagnosis: Optional[str] = None,
    icd10: Optional[str] = None,
    vitals: Optional[Dict[str, Any]] = None,
    medications: Optional[str] = None,
    form_id: Optional[str] = None
) -> Dict[str, Any]:
    """Cập nhật dữ liệu form_data và thông tin lâm sàng của ca khám đã lưu trong EMR."""
    with get_db_connection() as conn:
        now_iso = datetime.now().isoformat()
        enc = conn.execute("SELECT id, patient_id, diagnosis, icd10, vitals, medications, form_data FROM encounters WHERE id = ?;", (encounter_id,)).fetchone()
        if not enc:
            raise ValueError(f"Không tìm thấy ca khám: {encounter_id}")

        # Trang tổng hợp K-SOAP được sinh ở backend, giao diện chỉnh sửa form không gửi lại khóa này → giữ nguyên bản đã lưu
        if isinstance(form_data, dict) and "ksoap_summary" not in form_data:
            try:
                old_summary = (json.loads(enc[6] or "{}") or {}).get("ksoap_summary")
            except Exception:
                old_summary = None
            if old_summary:
                form_data = {**form_data, "ksoap_summary": old_summary}

        target_pid = enc[1]
        form_json = json.dumps(form_data, ensure_ascii=False) if form_data is not None else "{}"

        final_diag = diagnosis or (form_data.get("inp_preliminary_diagnosis") if form_data else None) or enc[2]
        final_icd = icd10 or (form_data.get("inp_icd10") if form_data else None) or enc[3]
        final_meds = medications or (form_data.get("inp_medications") if form_data else None) or enc[5]
        vitals_json = json.dumps(vitals, ensure_ascii=False) if vitals else enc[4]

        conn.execute("""
            UPDATE encounters SET
                form_data = ?,
                form_id = COALESCE(?, form_id),
                diagnosis = COALESCE(?, diagnosis),
                icd10 = COALESCE(?, icd10),
                vitals = COALESCE(?, vitals),
                medications = COALESCE(?, medications),
                updated_at = ?
            WHERE id = ?;
        """, (form_json, form_id, final_diag, final_icd, vitals_json, final_meds, now_iso, encounter_id))

        if vitals and target_pid:
            conn.execute("""
                UPDATE patients SET
                    vitals_latest = ?,
                    updated_at = ?
                WHERE id = ?;
            """, (vitals_json, now_iso, target_pid))

        conn.commit()
        return get_encounter_by_id(encounter_id)


def relink_encounter(encounter_id: str, target_patient_id: str) -> Dict[str, Any]:
    """Hỗ trợ đổi/ghép ca khám sang một bệnh nhân khác (Post-Exam Reconcile)."""
    with get_db_connection() as conn:
        now_iso = datetime.now().isoformat()
        enc = conn.execute("SELECT patient_id FROM encounters WHERE id = ?;", (encounter_id,)).fetchone()
        if not enc:
            raise ValueError(f"Không tìm thấy ca khám: {encounter_id}")
        old_pid = enc[0]
        
        pat = conn.execute("SELECT name FROM patients WHERE id = ?;", (target_patient_id,)).fetchone()
        if not pat:
            raise ValueError(f"Không tìm thấy bệnh nhân đích: {target_patient_id}")
        new_name = pat[0]

        # Cập nhật ca khám
        conn.execute("""
            UPDATE encounters SET patient_id = ?, patient_name = ?, updated_at = ?
            WHERE id = ?;
        """, (target_patient_id, new_name, now_iso, encounter_id))

        # Điều chỉnh số lượng ca khám của 2 bệnh nhân theo thực tế
        conn.execute("""
            UPDATE patients
            SET encounters_count = COALESCE((SELECT COUNT(*) FROM encounters e WHERE e.patient_id = patients.id), 0),
                updated_at = ?
            WHERE id IN (?, ?);
        """, (now_iso, old_pid, target_patient_id))
        conn.commit()
        return get_encounter_by_id(encounter_id)


# --- APPOINTMENTS REPOSITORY ---
def get_all_appointments(date: Optional[str] = None, status: Optional[str] = None, specialty: Optional[str] = None) -> List[Dict[str, Any]]:
    with get_db_connection() as conn:
        query = """
            SELECT a.*, p.name as patient_name, p.gender as patient_gender, p.age as patient_age,
                   p.phone as patient_phone, p.city as patient_city
            FROM appointments a
            JOIN patients p ON a.patient_id = p.id
            WHERE 1=1
        """
        params = []
        if date and date != "all":
            query += " AND a.appt_date = ?"
            params.append(date)
        if status and status != "all":
            query += " AND a.status = ?"
            params.append(status)
        if specialty and specialty != "all":
            query += " AND a.specialty = ?"
            params.append(specialty)

        query += " ORDER BY a.appt_date ASC, a.appt_time ASC;"
        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]


def create_appointment(data: Dict[str, Any]) -> Dict[str, Any]:
    with get_db_connection() as conn:
        now_iso = datetime.now().isoformat()
        row = conn.execute("SELECT COUNT(*) FROM appointments;").fetchone()
        appt_id = f"APPT-2026-{row[0] + 1:03d}"

        conn.execute("""
            INSERT INTO appointments (
                id, patient_id, doctor_name, specialty, appt_date, appt_time,
                reason, fee, status, notes, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """, (
            appt_id, data["patient_id"], data.get("doctor_name", "BS. Nguyễn Minh Tuấn"),
            data.get("specialty", "respiratory"), data.get("appt_date", "2026-08-22"),
            data.get("appt_time", "09:00"), data.get("reason", "Khám định kỳ"),
            data.get("fee", ""), data.get("status", "confirmed"),
            data.get("notes", ""), now_iso, now_iso
        ))
        conn.commit()
        return {"id": appt_id, **data}


def update_appointment(appt_id: str, data: Dict[str, Any]):
    with get_db_connection() as conn:
        now_iso = datetime.now().isoformat()
        conn.execute("""
            UPDATE appointments SET
                appt_date = COALESCE(?, appt_date),
                appt_time = COALESCE(?, appt_time),
                status = COALESCE(?, status),
                notes = COALESCE(?, notes),
                updated_at = ?
            WHERE id = ?;
        """, (data.get("appt_date"), data.get("appt_time"), data.get("status"), data.get("notes"), now_iso, appt_id))
        conn.commit()


def sync_all_patient_encounter_counts():
    """Đồng bộ chính xác số lượng ca khám thực tế vào cột encounters_count của bảng patients."""
    with get_db_connection() as conn:
        conn.execute("""
            UPDATE patients
            SET encounters_count = COALESCE(
                (SELECT COUNT(*) FROM encounters e WHERE e.patient_id = patients.id),
                0
            );
        """)
        conn.commit()

