import logging
from typing import Optional
from fastapi import APIRouter, HTTPException, Request, Response, Depends
from pydantic import BaseModel, Field

from src.services.auth_service import (
    register_doctor,
    authenticate_doctor,
    create_session_token,
    verify_session_token,
    get_user_by_id,
    COOKIE_NAME,
    SESSION_EXPIRY_DAYS
)

logger = logging.getLogger("auto_fill_form.auth_router")

router = APIRouter(prefix="/api/v1/auth", tags=["Doctor Authentication"])


class RegisterRequest(BaseModel):
    full_name: str = Field(..., description="Họ và tên Bác sĩ")
    department: str = Field(..., description="Khoa phòng làm việc")
    username: str = Field(..., description="Tên đăng nhập hoặc Email")
    password: str = Field(..., min_length=3, description="Mật khẩu tối thiểu 3 ký tự")
    room: Optional[str] = Field("Phòng khám", description="Phòng khám làm việc (tùy chọn)")


class LoginRequest(BaseModel):
    username: str = Field(..., description="Tên đăng nhập hoặc Email")
    password: str = Field(..., min_length=1, description="Mật khẩu")
    remember: Optional[bool] = Field(True, description="Ghi nhớ phiên đăng nhập")


def get_current_user_from_request(request: Request) -> Optional[dict]:
    """Helper trích xuất tài khoản bác sĩ từ Cookie hoặc Authorization Header."""
    # 1. Thử lấy từ Cookie
    token = request.cookies.get(COOKIE_NAME)
    
    # 2. Thử lấy từ Header Authorization: Bearer <token>
    if not token:
        auth_header = request.headers.get("Authorization")
        if auth_header and auth_header.startswith("Bearer "):
            token = auth_header.split(" ", 1)[1].strip()

    if not token:
        return None

    payload = verify_session_token(token)
    if not payload or "uid" not in payload:
        return None

    user = get_user_by_id(payload["uid"])
    return user


@router.post("/register", summary="Đăng ký tài khoản Bác sĩ mới")
async def api_register(req: RegisterRequest, response: Response):
    """
    Đăng ký tài khoản Bác sĩ mới:
    - Nhận Họ tên Bác sĩ, Khoa, Username, Mật khẩu (>= 3 ký tự).
    - Tự động đăng nhập luôn (set HttpOnly Session Cookie).
    """
    try:
        user = register_doctor(
            full_name=req.full_name,
            department=req.department,
            username=req.username,
            password=req.password,
            room=req.room or "Phòng khám"
        )
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        logger.error(f"Lỗi đăng ký Bác sĩ: {e}")
        raise HTTPException(status_code=500, detail="Lỗi hệ thống khi tạo tài khoản. Vui lòng thử lại.")

    # Cấp session token & set HttpOnly cookie
    token = create_session_token(user["id"], user["username"], days=SESSION_EXPIRY_DAYS)
    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        max_age=SESSION_EXPIRY_DAYS * 24 * 3600,
        httponly=True,
        samesite="lax",
        secure=False  # Đặt False để hoạt động mượt mà trên localhost HTTP
    )

    logger.info(f"Đã đăng ký Bác sĩ mới thành công: {user['full_name']} ({user['username']})")
    return {
        "status": "success",
        "message": f"Chào mừng {user['full_name']} đến với MediAI!",
        "user": user,
        "token": token
    }


@router.post("/login", summary="Đăng nhập Bác sĩ")
async def api_login(req: LoginRequest, response: Response):
    """
    Xác thực Bác sĩ bằng Username/Email và Mật khẩu.
    Thiết lập Session Cookie tự động.
    """
    user = authenticate_doctor(req.username, req.password)
    if not user:
        raise HTTPException(status_code=401, detail="Tài khoản hoặc mật khẩu không chính xác. Vui lòng thử lại.")

    days = 14 if req.remember else 1
    token = create_session_token(user["id"], user["username"], days=days)
    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        max_age=days * 24 * 3600,
        httponly=True,
        samesite="lax",
        secure=False
    )

    logger.info(f"Bác sĩ đăng nhập thành công: {user['full_name']} ({user['username']})")
    return {
        "status": "success",
        "message": f"Chào mừng {user['full_name']}!",
        "user": user,
        "token": token
    }


@router.post("/logout", summary="Đăng xuất Bác sĩ")
async def api_logout(response: Response):
    """Đăng xuất, xóa bỏ HttpOnly Session Cookie."""
    response.delete_cookie(key=COOKIE_NAME)
    return {
        "status": "success",
        "message": "Đã đăng xuất phiên làm việc thành công."
    }


@router.get("/me", summary="Lấy thông tin Bác sĩ hiện tại")
async def api_me(request: Request):
    """Trả về thông tin Bác sĩ đang đăng nhập."""
    user = get_current_user_from_request(request)
    if not user:
        raise HTTPException(status_code=401, detail="Chưa đăng nhập hoặc phiên làm việc đã hết hạn.")
    return {
        "status": "success",
        "user": user
    }
