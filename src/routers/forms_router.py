"""
Forms Router (`/api/v1/forms/*`):
Quản lý danh mục 30+ mẫu bệnh án, schema đã resolve, compiled System Prompt,
trích xuất LLM theo form, HTML A4 preview và xuất PDF Server-Side (0 phụ thuộc trình duyệt).
"""

import json
import os
import time
from pathlib import Path
from typing import Any, Dict, Optional

from fastapi import APIRouter, HTTPException, Query
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse
from pydantic import BaseModel, Field

from src.services.form_preview_service import FormPreviewService
from src.services.form_registry_service import form_registry_service
from src.services.moh_form_render_service import moh_form_render_service
from src.services.pain_record_llm import PainRecordLLMService
from src.services.pdf_export_service import PdfExportService
from src.services.prompt_builder import prompt_builder

router = APIRouter(prefix="/api/v1/forms", tags=["Multi-Form & Dynamic Prompt Engine"])

llm_service = PainRecordLLMService()
pain_preview_service = FormPreviewService()
pain_pdf_service = PdfExportService()


class FormExtractBody(BaseModel):
    message: str
    current_form_data: Optional[Dict[str, Any]] = None
    custom_provider: Optional[str] = None
    custom_key: Optional[str] = None


class FormPreviewBody(BaseModel):
    form_data: Optional[Dict[str, Any]] = Field(default_factory=dict)
    page: Optional[int] = Field(default=0)
    include_ksoap: Optional[bool] = Field(default=True)


class FormPdfBody(BaseModel):
    patient_id: Optional[str] = "BN-2026-089"
    form_data: Optional[Dict[str, Any]] = Field(default_factory=dict)
    engine: Optional[str] = Field(default="auto", description="Engine biểu mẫu Bộ Y tế: auto | pymupdf | latex. K-SOAP và Bệnh án Đau dùng LaTeX.")
    export_mode: Optional[str] = Field(
        default="form_and_summary",
        description="form_and_summary | form_only | summary_only",
    )


@router.get("/", summary="Danh sách toàn bộ mẫu biểu mẫu y tế (30+ mẫu)")
async def list_forms_catalog():
    registry = form_registry_service.get_registry()
    return {
        "version": registry.get("version", "2.0.0"),
        "circular": registry.get("circular", ""),
        "total": len(registry.get("templates", [])),
        "templates": registry.get("templates", []),
    }


@router.get("/pdf-engines", summary="Trạng thái các engine xuất PDF trên Server (Zero-Browser)")
async def get_pdf_engines_status():
    return moh_form_render_service.get_pdf_engine_status()


@router.get("/{form_id}/schema", summary="Lấy Schema đã resolve kèm sample của một biểu mẫu")
async def get_resolved_form_schema(form_id: str):
    try:
        canonical = form_registry_service.resolve_form_id(form_id, fallback="")
        if not canonical:
            raise KeyError(form_id)
        schema = form_registry_service.resolve_form_schema(canonical)
        sample = form_registry_service.get_sample_data(canonical)
        return {
            "schema": schema,
            "sample": sample,
        }
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy biểu mẫu: {form_id}")


@router.get("/{form_id}/compiled-prompt", summary="Xem System Prompt được build động cho biểu mẫu")
async def get_compiled_prompt(form_id: str):
    try:
        canonical = form_registry_service.resolve_form_id(form_id, fallback="")
        if not canonical:
            raise KeyError(form_id)
        return prompt_builder.inspect_compiled_prompt(canonical)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy biểu mẫu: {form_id}")


@router.post("/{form_id}/extract", summary="Trích xuất hội thoại / văn bản lâm sàng cho biểu mẫu bất kỳ")
async def extract_for_form(form_id: str, req: FormExtractBody):
    canonical = form_registry_service.resolve_form_id(form_id, fallback="")
    if not canonical:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy biểu mẫu: {form_id}")

    if canonical == "30_benh_an_dau":
        is_mock = os.getenv("MOCK", "").strip().lower() in ("true", "1", "yes")
        mock_file_rel = os.getenv("MOCK_FILE_PATH", "src/mock/demo_mock_form.json")
        mock_file = Path(__file__).resolve().parent.parent.parent / mock_file_rel
        if is_mock and mock_file.exists():
            try:
                mock_data = json.loads(mock_file.read_text(encoding="utf-8"))
                mock_updates = mock_data.get("updates", [])
                return {
                    "success": True,
                    "form_id": canonical,
                    "updates": mock_updates,
                    "validation_warnings": [],
                    "validation_stats": {
                        "total_raw": len(mock_updates),
                        "accepted": len(mock_updates),
                        "coerced": 0,
                        "dropped": 0,
                        "cross_field_warnings": 0,
                    },
                    "message": mock_data.get("message", "✨ [Mock Demo] Đã tự động điền dữ liệu mẫu thành công."),
                    "provider": "Mock Demo Extraction",
                }
            except Exception:
                pass

    return await llm_service.extract_and_chat(
        user_message=req.message,
        current_form_data=req.current_form_data,
        custom_provider=req.custom_provider,
        custom_key=req.custom_key,
        reason=f"Multi-Form Extract ({canonical})",
        form_id=canonical,
    )


@router.post("/{form_id}/preview-html", response_class=HTMLResponse, summary="Render HTML A4 Preview cho biểu mẫu")
async def preview_form_html(form_id: str, req: FormPreviewBody):
    canonical = form_registry_service.resolve_form_id(form_id, fallback="")
    if not canonical:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy biểu mẫu: {form_id}")

    if canonical == "30_benh_an_dau":
        selected_page = None if not req.page or req.page == 0 else req.page
        html_content = pain_preview_service.render_html(
            filled_data=req.form_data or {},
            selected_page=selected_page,
        )
        return HTMLResponse(content=html_content)

    html_content = moh_form_render_service.render_html(
        canonical,
        req.form_data or {},
        include_ksoap=bool(req.include_ksoap if req.include_ksoap is not None else True),
    )
    return HTMLResponse(content=html_content)


@router.post("/{form_id}/export-pdf", summary="Xuất PDF Server-Side cho biểu mẫu bất kỳ (Zero-Browser)")
async def export_form_pdf(form_id: str, req: FormPdfBody):
    canonical = form_registry_service.resolve_form_id(form_id, fallback="")
    if not canonical:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy biểu mẫu: {form_id}")

    mode = (req.export_mode or "form_and_summary").strip().lower()
    if mode not in ("form_and_summary", "form_only", "summary_only"):
        raise HTTPException(status_code=400, detail=f"export_mode không hợp lệ: {req.export_mode}")

    safe_pid = (req.patient_id or "BN").replace("-", "_").replace("/", "_")
    prefix = "tom_tat_ksoap" if mode == "summary_only" else ("benh_an_va_ksoap" if mode == "form_and_summary" else "benh_an")
    filename = f"{prefix}_{canonical}_{safe_pid}_{int(time.time())}.pdf"

    try:
        if canonical == "30_benh_an_dau":
            pdf_path = await run_in_threadpool(
                pain_pdf_service.generate_pdf,
                filled_data=req.form_data or {},
                filename=filename,
                export_mode=mode,
            )
        else:
            pdf_path = await run_in_threadpool(
                moh_form_render_service.generate_pdf,
                form_id=canonical,
                data=req.form_data or {},
                filename=filename,
                engine=req.engine or "auto",
                export_mode=mode,
            )
        return FileResponse(path=pdf_path, filename=filename, media_type="application/pdf")
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Lỗi xuất PDF ({canonical}): {exc}")


@router.post("/{form_id}/export-latex", response_class=PlainTextResponse, summary="Xuất mã nguồn LaTeX (.tex) cho mẫu Bộ Y tế")
async def export_form_latex(form_id: str, req: FormPreviewBody):
    canonical = form_registry_service.resolve_form_id(form_id, fallback="")
    if not canonical:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy biểu mẫu: {form_id}")
    try:
        tex_src = moh_form_render_service.build_latex(canonical, req.form_data or {})
        return PlainTextResponse(content=tex_src, media_type="text/plain; charset=utf-8")
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))
