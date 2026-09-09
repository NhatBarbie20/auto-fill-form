import os
from pathlib import Path
from fastapi import APIRouter, Request
from fastapi.templating import Jinja2Templates

router = APIRouter(tags=["Web Views"])

# Setup Jinja2 Templates directory
BASE_DIR = Path(__file__).resolve().parent.parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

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

