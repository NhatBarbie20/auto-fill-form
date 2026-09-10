import os
from pathlib import Path
from fastapi import APIRouter, Request
from fastapi.templating import Jinja2Templates

router = APIRouter(tags=["Web Views"])

# Setup Jinja2 Templates directory
BASE_DIR = Path(__file__).resolve().parent.parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

from fastapi.responses import FileResponse

@router.get("/", summary="Trang chủ Doctor Portal")
@router.get("/doctor", summary="Bàn Khám Bác Sĩ")
async def doctor_portal_view(request: Request):
    """Render giao diện chính Bàn Khám Bác Sĩ & Bệnh Án 19 Trang."""
    return templates.TemplateResponse(
        request=request,
        name="doctor/index.html",
        context={
            "page_title": "Bàn Khám Bác Sĩ — MediAI Assist",
            "active_tab": "doctor"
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
    """Render giao diện Bàn Khám Bác Sĩ tối giản chuyên biệt cho điện thoại di động."""
    return templates.TemplateResponse(
        request=request,
        name="mobile/index.html",
        context={
            "page_title": "Bàn Khám Mobile — MediAI",
            "active_tab": "queue"
        }
    )



