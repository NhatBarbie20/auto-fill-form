import os
import re
import hmac
import json
import base64
import hashlib
import secrets
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, Optional
from src.services.db_manager import get_db_connection

logger = logging.getLogger("auto_fill_form.auth")

SECRET_KEY = os.getenv("SECRET_KEY", "mediai-standalone-doctor-secret-key-2026")
COOKIE_NAME = "mediai_session"
SESSION_EXPIRY_DAYS = 7


def hash_password(password: str, salt: Optional[str] = None) -> tuple[str, str]:
    """Băm mật khẩu bằng SHA-256 kết hợp chuỗi salt bảo mật."""
    if not salt:
        salt = secrets.token_hex(16)
    hashed = hashlib.sha256((password + salt).encode("utf-8")).hexdigest()
    return hashed, salt


def verify_password(password: str, hashed: str, salt: str) -> bool:
    """Xác thực mật khẩu người dùng nhập vào."""
    computed_hash = hashlib.sha256((password + salt).encode("utf-8")).hexdigest()
    return hmac.compare_digest(computed_hash, hashed)


def generate_short_name(full_name: str) -> str:
    """
    Trích xuất tên ngắn gọn hiển thị trên Mobile Header hoặc Badge.
    Ví dụ:
      'BS. Trần Văn Hùng' -> 'BS. Hùng'
      'ThS.BS. Lê Thu Hằng' -> 'BS. Hằng'
      'Nguyễn Văn An' -> 'BS. An'
    """
    clean = re.sub(r"^(ThS\.BS\.|BS\.CKI\.|BS\.CKII\.|PGS\.TS\.|TS\.BS\.|BS\.|Bác sĩ)\s*", "", full_name.strip(), flags=re.IGNORECASE).strip()
    words = clean.split()
    last_word = words[-1] if words else "Bác Sĩ"
    return f"BS. {last_word}"


def normalize_doctor_name(full_name: str) -> str:
    """Chuẩn hóa họ tên bác sĩ, đảm bảo có tiền tố BS. nếu chưa có danh xưng."""
    name = full_name.strip()
    if not re.match(r"^(BS\.|ThS\.|TS\.|PGS\.|GS\.|Bác sĩ)", name, flags=re.IGNORECASE):
        name = f"BS. {name}"
    return name


def create_session_token(user_id: str, username: str, days: int = SESSION_EXPIRY_DAYS) -> str:
    """Tạo signed token phiên làm việc HMAC-SHA256 an toàn."""
    exp = int((datetime.now() + timedelta(days=days)).timestamp())
    payload = {"uid": user_id, "usr": username, "exp": exp}
    payload_json = json.dumps(payload, separators=(',', ':'))
    payload_b64 = base64.urlsafe_b64encode(payload_json.encode('utf-8')).decode('utf-8').rstrip('=')
    
    signature = hmac.new(
        SECRET_KEY.encode('utf-8'),
        payload_b64.encode('utf-8'),
        hashlib.sha256
    ).hexdigest()
    
    return f"{payload_b64}.{signature}"


def verify_session_token(token: str) -> Optional[Dict[str, Any]]:
    """Giải mã và xác thực tính toàn vẹn của session token."""
    if not token or "." not in token:
        return None
    try:
        payload_b64, signature = token.split(".", 1)
        expected_signature = hmac.new(
            SECRET_KEY.encode('utf-8'),
            payload_b64.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()

        if not hmac.compare_digest(signature, expected_signature):
            return None

        # Khôi phục padding base64
        padded = payload_b64 + "=" * (-len(payload_b64) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded.encode('utf-8')).decode('utf-8'))

        # Kiểm tra hạn sử dụng
        if payload.get("exp", 0) < int(datetime.now().timestamp()):
            return None

        return payload
    except Exception as e:
        logger.debug(f"Verify token failed: {e}")
        return None


def register_doctor(full_name: str, department: str, username: str, password: str, room: str = "Phòng khám") -> Dict[str, Any]:
    """Đăng ký tài khoản Bác sĩ mới (chỉ yêu cầu 4 trường cơ bản, mật khẩu tối thiểu 3 ký tự)."""
    full_name_clean = normalize_doctor_name(full_name)
    username_clean = username.strip().lower()
    department_clean = department.strip() if department else "Khoa Nội Tổng Quát"
    room_clean = room.strip() if room else "Phòng khám"

    if len(username_clean) < 2:
        raise ValueError("Tài khoản đăng nhập phải có ít nhất 2 ký tự.")
    if len(password) < 3:
        raise ValueError("Mật khẩu phải có ít nhất 3 ký tự.")
    if not full_name.strip():
        raise ValueError("Vui lòng nhập Họ và tên Bác sĩ.")

    short_name = generate_short_name(full_name_clean)
    password_hash, salt = hash_password(password)
    user_id = f"DOC-{secrets.token_hex(3).upper()}"
    now_iso = datetime.now().isoformat()

    with get_db_connection() as conn:
        # Kiểm tra trùng username
        existing = conn.execute("SELECT id FROM users WHERE username = ?;", (username_clean,)).fetchone()
        if existing:
            raise ValueError(f"Tài khoản '{username_clean}' đã tồn tại trong hệ thống. Vui lòng chọn tài khoản khác.")

        conn.execute("""
            INSERT INTO users (id, username, password_hash, salt, full_name, short_name, department, room, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
        """, (user_id, username_clean, password_hash, salt, full_name_clean, short_name, department_clean, room_clean, now_iso))
        conn.commit()

    return {
        "id": user_id,
        "username": username_clean,
        "full_name": full_name_clean,
        "short_name": short_name,
        "department": department_clean,
        "room": room_clean
    }


def authenticate_doctor(username: str, password: str) -> Optional[Dict[str, Any]]:
    """Xác thực tài khoản và mật khẩu Bác sĩ."""
    username_clean = username.strip().lower()
    with get_db_connection() as conn:
        row = conn.execute("""
            SELECT id, username, password_hash, salt, full_name, short_name, department, room
            FROM users
            WHERE username = ?;
        """, (username_clean,)).fetchone()

        if not row:
            return None

        d = dict(row)
        if not verify_password(password, d["password_hash"], d["salt"]):
            return None

        return {
            "id": d["id"],
            "username": d["username"],
            "full_name": d["full_name"],
            "short_name": d["short_name"],
            "department": d["department"],
            "room": d["room"]
        }


def get_user_by_id(user_id: str) -> Optional[Dict[str, Any]]:
    """Lấy thông tin Bác sĩ theo ID (dùng cho Session / Auth Guard)."""
    with get_db_connection() as conn:
        row = conn.execute("""
            SELECT id, username, full_name, short_name, department, room
            FROM users
            WHERE id = ?;
        """, (user_id,)).fetchone()
        if row:
            return dict(row)
        return None
