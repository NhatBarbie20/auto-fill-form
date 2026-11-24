import os
import re
from pathlib import Path
from fastapi import APIRouter, Request
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from src.routers.auth_router import get_current_user_from_request

router = APIRouter(tags=["Web Views"])

# Setup Jinja2 Templates directory
BASE_DIR = Path(__file__).resolve().parent.parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


def is_mobile_request(request: Request) -> bool:
    """Kiểm tra xem yêu cầu truy cập đến từ trình duyệt di động hay không."""
    ua = request.headers.get("user-agent", "").lower()
    return bool(re.search(r"(android|iphone|ipad|ipod|mobile|blackberry|iemobile|opera mini)", ua))


@router.get("/login", summary="Màn hình Đăng nhập & Đăng ký Bác sĩ")
async def login_view(request: Request):
    """
    Hiển thị giao diện Đăng nhập / Đăng ký.
    Nếu người dùng đã có phiên đăng nhập hợp lệ, tự động chuyển vào Bàn khám.
    """
    user = get_current_user_from_request(request)
    next_url = request.query_params.get("next")
    
    if user:
        if next_url and next_url.startswith(("/", "/doctor", "/m", "/meeting")):
            return RedirectResponse(url=next_url, status_code=302)
        target = "/m" if is_mobile_request(request) else "/doctor"
        return RedirectResponse(url=target, status_code=302)

    return templates.TemplateResponse(
        request=request,
        name="login.html",
        context={
            "page_title": "Đăng Nhập Bác Sĩ — MediAI Assist",
            "next_url": next_url or ""
        }
    )


@router.get("/", summary="Trang chủ Điều hướng thông minh")
async def root_view(request: Request):
    """
    Trang chủ MediAI:
    - Nếu chưa đăng nhập: Chuyển hướng về /login.
    - Nếu đã đăng nhập: Tự động đưa vào Bàn khám Mobile (/m) hoặc Desktop (/doctor) tùy thiết bị.
    """
    user = get_current_user_from_request(request)
    if not user:
        return RedirectResponse(url="/login", status_code=302)

    target = "/m" if is_mobile_request(request) else "/doctor"
    return RedirectResponse(url=target, status_code=302)


@router.get("/doctor", summary="Bàn Khám Bác Sĩ (Desktop)")
async def doctor_portal_view(request: Request):
    """Render giao diện chính Bàn Khám Bác Sĩ & Bệnh Án 19 Trang (Bảo vệ bằng Auth Guard)."""
    user = get_current_user_from_request(request)
    if not user:
        return RedirectResponse(url="/login?next=/doctor", status_code=302)

    return templates.TemplateResponse(
        request=request,
        name="doctor/index.html",
        context={
            "page_title": "Bàn Khám Bác Sĩ — MediAI Assist",
            "active_tab": "doctor",
            "current_user": user
        }
    )


@router.get("/mobile-preview", summary="Xem trước giao diện Mobile Responsive độc lập")
async def mobile_preview_view():
    """Phục vụ file preview_mobile.html độc lập."""
    preview_file = BASE_DIR.parent / "preview_mobile.html"
    return FileResponse(path=str(preview_file), media_type="text/html")


@router.get("/m", summary="Bàn Khám Bác Sĩ — Giao diện Di động (Mobile)")
@router.get("/mobile", summary="Bàn Khám Bác Sĩ — Giao diện Di động (Mobile)")
async def mobile_portal_view(request: Request):
    """Render giao diện Bàn Khám Bác Sĩ tối giản chuyên biệt cho điện thoại di động (Auth Guard)."""
    user = get_current_user_from_request(request)
    if not user:
        return RedirectResponse(url="/login?next=/m", status_code=302)

    return templates.TemplateResponse(
        request=request,
        name="mobile/index.html",
        context={
            "page_title": "Bàn Khám Mobile — MediAI",
            "active_tab": "queue",
            "current_user": user
        }
    )


@router.get("/meeting", summary="Tóm Tắt Cuộc Họp (ASR - DIAR - Summary)")
async def meeting_summary_view(request: Request):
    """Giao diện tối giản: ASR + Diarization trực tiếp & Tóm tắt cuộc họp."""
    user = get_current_user_from_request(request)
    return templates.TemplateResponse(
        request=request,
        name="meeting/index.html",
        context={
            "page_title": "Tóm tắt cuộc họp",
            "current_user": user
        }
    )
