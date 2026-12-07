import os
import time
import asyncio
import logging
from pathlib import Path
import json
from typing import Dict, Any, List, Optional, Union
from fastapi import APIRouter, BackgroundTasks, HTTPException, Query
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel, Field, ConfigDict, field_validator

from src.services.db_manager import (
    get_all_encounters,
    get_encounter_by_id,
    save_or_update_draft_encounter,
    finalize_encounter,
    search_matching_patients,
    relink_encounter,
    update_encounter_form_data,
    RECORDINGS_DIR
)
from src.services.form_preview_service import FormPreviewService
from src.services.pdf_export_service import PdfExportService

from src.services.pdf_export_service import KSOAP_KEY
from src.services.pain_record_llm import PainRecordLLMService

logger = logging.getLogger("auto_fill_form.encounters")

preview_service = FormPreviewService()
pdf_service = PdfExportService()
llm_service = PainRecordLLMService()

router = APIRouter(prefix="/api/v1/encounters", tags=["Encounters & Clinical Records (EMR)"])

# ── Trang tổng hợp K-SOAP: sinh MỘT LẦN khi ca khám đã ký số ─────────────────────
_ksoap_locks: Dict[str, asyncio.Lock] = {}
_ksoap_last_failure: Dict[str, float] = {}
_KSOAP_RETRY_AFTER_S = 600  # Sinh lỗi thì 10 phút sau mới thử lại, tránh mỗi lần tải PDF lại chờ LLM


def _parse_encounter_form_data(enc: Dict[str, Any]) -> Dict[str, Any]:
    form_data = enc.get("form_data_parsed")
    if not form_data and isinstance(enc.get("form_data"), str):
        try:
            form_data = json.loads(enc.get("form_data") or "{}")
        except Exception:
            form_data = {}
    return form_data if isinstance(form_data, dict) else {}


async def ensure_ksoap_summary(encounter_id: str) -> None:
    """
    Sinh trang tổng hợp K-SOAP cho ca khám ĐÃ KÝ SỐ nếu chưa có, rồi lưu vào form_data["ksoap_summary"].
    Đã có rồi thì không sinh lại. Mọi lỗi đều được nuốt: thiếu trang tổng hợp không được làm hỏng ca khám / file PDF.
    """
    lock = _ksoap_locks.setdefault(encounter_id, asyncio.Lock())
    async with lock:
        try:
            enc = get_encounter_by_id(encounter_id)
            if not enc or enc.get("status") != "signed":
                return
            form_data = _parse_encounter_form_data(enc)
            if PdfExportService.extract_ksoap(form_data):
                return
            if time.time() - _ksoap_last_failure.get(encounter_id, 0) < _KSOAP_RETRY_AFTER_S:
                return

            from src.services.form_registry_service import form_registry_service

            form_id = form_registry_service.resolve_form_id(enc.get("form_id") or "30_benh_an_dau")
            form_title = ""
            try:
                form_title = form_registry_service.get_template(form_id).get("title_vi", "")
            except Exception:
                pass

            lines = []
            for t in enc.get("turns_parsed") or []:
                text = str(t.get("text", "")).strip()
                if text:
                    speaker = t.get("role_display") or t.get("speaker_id") or t.get("speaker") or "Người nói"
                    lines.append(f"{speaker}: {text}")

            summary = await llm_service.generate_ksoap_summary(
                "\n".join(lines),
                form_data,
                form_id=form_id,
                form_title=form_title,
            )
            if not summary:
                _ksoap_last_failure[encounter_id] = time.time()
                return

            # Đọc lại form_data mới nhất trước khi ghi để không đè mất chỉnh sửa diễn ra trong lúc chờ LLM
            latest = get_encounter_by_id(encounter_id)
            latest_form = _parse_encounter_form_data(latest) if latest else form_data
            latest_form[KSOAP_KEY] = summary
            update_encounter_form_data(encounter_id=encounter_id, form_data=latest_form)
            _ksoap_last_failure.pop(encounter_id, None)
        except Exception as exc:
            _ksoap_last_failure[encounter_id] = time.time()
            logger.warning(f"[K-SOAP] Không sinh được trang tổng hợp cho {encounter_id}: {exc}")


class DraftEncounterRequest(BaseModel):
    model_config = ConfigDict(coerce_numbers_to_str=True, extra="ignore")

    encounter_id: str
    patient_id: Optional[Union[str, int]] = None
    patient_name: Optional[str] = None
    doctor_name: Optional[str] = "BS. Nguyễn Minh Tuấn"
    diagnosis: Optional[str] = None
    icd10: Optional[str] = None
    form_data: Optional[Union[Dict[str, Any], str]] = None
    transcript_turns: Optional[List[Dict[str, Any]]] = None
    audio_path: Optional[str] = None
    audio_duration: Optional[str] = None
    form_id: Optional[str] = None

    @field_validator("patient_id", mode="before")
    @classmethod
    def coerce_patient_id(cls, v):
        return str(v) if v is not None else None

    @field_validator("form_data", mode="before")
    @classmethod
    def parse_form_data(cls, v):
        if isinstance(v, str):
            try:
                return json.loads(v)
            except Exception:
                return {}
        return v or {}


class FinalizeEncounterRequest(BaseModel):
    model_config = ConfigDict(coerce_numbers_to_str=True, extra="ignore")

    patient_id: Optional[Union[str, int]] = None
    patient_name: Optional[str] = None
    is_new_patient: Optional[bool] = False
    doctor_name: Optional[str] = "BS. Nguyễn Minh Tuấn"
    diagnosis: Optional[str] = "Đã hoàn tất ca khám y khoa"
    icd10: Optional[str] = "Z00"
    form_data: Optional[Union[Dict[str, Any], str]] = Field(default_factory=dict)
    vitals: Optional[Union[Dict[str, Any], str]] = None
    medications: Optional[str] = None
    fee: Optional[str] = "150.000 ₫"
    audio_path: Optional[str] = None
    audio_duration: Optional[str] = None
    form_id: Optional[str] = None

    @field_validator("patient_id", mode="before")
    @classmethod
    def coerce_patient_id(cls, v):
        return str(v) if v is not None else None

    @field_validator("form_data", "vitals", mode="before")
    @classmethod
    def parse_dict_field(cls, v):
        if isinstance(v, str):
            try:
                return json.loads(v)
            except Exception:
                return {}
        return v or {}


class RelinkEncounterRequest(BaseModel):
    target_patient_id: str = Field(..., description="Mã bệnh nhân đích cần ghép vào")


class UpdateEncounterRequest(BaseModel):
    model_config = ConfigDict(coerce_numbers_to_str=True, extra="ignore")

    form_data: Optional[Union[Dict[str, Any], str]] = Field(default_factory=dict)
    diagnosis: Optional[str] = None
    icd10: Optional[str] = None
    vitals: Optional[Union[Dict[str, Any], str]] = None
    medications: Optional[str] = None
    form_id: Optional[str] = None

    @field_validator("form_data", "vitals", mode="before")
    @classmethod
    def parse_dict_field(cls, v):
        if isinstance(v, str):
            try:
                return json.loads(v)
            except Exception:
                return {}
        return v or {}


@router.get("/match-patient", summary="Tìm kiếm gợi ý bệnh nhân cũ trùng tên/SĐT cho ca Khám Ngay")
async def match_patient(
    name: str = Query("", description="Tên bệnh nhân cần tìm"),
    phone: Optional[str] = Query(None, description="Số điện thoại")
):
    """Tìm nhanh bệnh nhân cũ trong hệ thống để gợi ý liên kết cho ca Khám Ngay."""
    return search_matching_patients(name=name, phone=phone)


@router.get("/", summary="Danh sách ca khám bệnh EMR")
async def list_encounters(
    patient_id: Optional[str] = Query(None, description="Lọc theo mã bệnh nhân"),
    icd10: Optional[str] = Query(None, description="Lọc theo nhóm bệnh / ICD-10"),
    status: Optional[str] = Query(None, description="Lọc theo trạng thái (signed/draft/all)")
):
    """Lấy danh sách các ca khám bệnh trong hệ thống."""
    return get_all_encounters(patient_id=patient_id, icd10=icd10, status=status)


@router.get("/{encounter_id}", summary="Chi tiết hồ sơ ca khám EMR & Form 19 trang")
async def get_encounter_detail(encounter_id: str):
    """Lấy chi tiết toàn bộ ca khám gồm Form 19 trang và các câu thoại."""
    enc = get_encounter_by_id(encounter_id)
    if not enc:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy ca khám: {encounter_id}")
    return enc


@router.post("/draft", summary="Lưu bản nháp ca khám (Autosave)")
async def save_draft(req: DraftEncounterRequest):
    """Tự động lưu tiến độ ca khám (câu thoại, trường form, âm thanh)."""
    res = save_or_update_draft_encounter(
        encounter_id=req.encounter_id,
        patient_id=req.patient_id,
        patient_name=req.patient_name,
        form_data=req.form_data,
        transcript_turns=req.transcript_turns,
        audio_path=req.audio_path,
        audio_duration=req.audio_duration,
        doctor_name=req.doctor_name,
        diagnosis=req.diagnosis,
        icd10=req.icd10,
        form_id=req.form_id
    )
    return {"status": "success", "encounter": res}


@router.post("/{encounter_id}/finalize", summary="Bác sĩ Ký số & Khóa sổ ca khám EMR")
async def finalize_exam(encounter_id: str, req: FinalizeEncounterRequest, background_tasks: BackgroundTasks):
    """Bác sĩ ký số hoàn tất ca khám, cập nhật hồ sơ bệnh nhân và giải phóng hàng đợi."""
    try:
        # Bản nháp đã lưu lời thoại → giữ lại K-SOAP cũ (nếu có) vì form_data từ giao diện không mang theo khóa này
        if isinstance(req.form_data, dict) and KSOAP_KEY not in req.form_data:
            existing = get_encounter_by_id(encounter_id)
            old_summary = _parse_encounter_form_data(existing).get(KSOAP_KEY) if existing else None
            if old_summary:
                req.form_data[KSOAP_KEY] = old_summary

        res = finalize_encounter(
            encounter_id=encounter_id,
            doctor_name=req.doctor_name or "BS. Nguyễn Minh Tuấn",
            diagnosis=req.diagnosis or "Đã hoàn tất ca khám y khoa",
            icd10=req.icd10 or "Z00",
            form_data=req.form_data,
            vitals=req.vitals,
            medications=req.medications,
            fee=req.fee or "150.000 ₫",
            audio_path=req.audio_path,
            audio_duration=req.audio_duration,
            patient_id=req.patient_id,
            patient_name=req.patient_name,
            is_new_patient=bool(req.is_new_patient),
            form_id=req.form_id
        )
        # Ca khám đã kết thúc → sinh trang tổng hợp K-SOAP một lần, chạy nền để không làm chậm thao tác ký số
        final_id = (res or {}).get("id") or encounter_id
        background_tasks.add_task(ensure_ksoap_summary, final_id)
        return {
            "status": "success",
            "message": f"Đã ký số và lưu vĩnh viễn ca khám {encounter_id} vào EMR.",
            "encounter": res
        }
    except ValueError as val_err:
        raise HTTPException(status_code=404, detail=str(val_err))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi khi ký số ca khám: {str(e)}")


@router.post("/{encounter_id}/relink", summary="Ghép/chuyển ca khám sang bệnh nhân khác")
async def relink_exam(encounter_id: str, req: RelinkEncounterRequest):
    """Cho phép điều dưỡng hoặc bác sĩ ghép ca khám vào hồ sơ bệnh nhân cũ nếu lúc khám vội."""
    try:
        res = relink_encounter(encounter_id, req.target_patient_id)
        return {
            "status": "success",
            "message": f"Đã ghép ca khám {encounter_id} vào bệnh nhân {req.target_patient_id}.",
            "encounter": res
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi khi ghép ca khám: {str(e)}")


@router.put("/{encounter_id}", summary="Cập nhật form_data & thông tin ca khám EMR")
async def update_encounter_api(encounter_id: str, req: UpdateEncounterRequest):
    """Cập nhật dữ liệu nhập liệu (19 trang) và thông tin ca khám trong lịch sử."""
    try:
        res = update_encounter_form_data(
            encounter_id=encounter_id,
            form_data=req.form_data,
            diagnosis=req.diagnosis,
            icd10=req.icd10,
            vitals=req.vitals,
            medications=req.medications,
            form_id=req.form_id
        )
        return {
            "status": "success",
            "message": f"Đã cập nhật dữ liệu ca khám {encounter_id}.",
            "encounter": res
        }
    except ValueError as val_err:
        raise HTTPException(status_code=404, detail=str(val_err))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi khi cập nhật ca khám: {str(e)}")


@router.get("/{encounter_id}/audio", summary="Phát file âm thanh ghi âm ca khám thực tế")
async def stream_encounter_audio(encounter_id: str):
    """Phục vụ file âm thanh WAV ghi âm thực tế từ buổi khám bệnh."""
    enc = get_encounter_by_id(encounter_id)
    if not enc:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy ca khám: {encounter_id}")

    audio_path = enc.get("audio_path")
    if audio_path and os.path.exists(audio_path):
        return FileResponse(path=audio_path, media_type="audio/wav", filename=f"{encounter_id}.wav")

    # Kiểm tra theo tên file quy ước trong outputs/recordings/
    convention_path = RECORDINGS_DIR / f"{encounter_id}.wav"
    if convention_path.exists():
        return FileResponse(path=str(convention_path), media_type="audio/wav", filename=f"{encounter_id}.wav")

    raise HTTPException(status_code=404, detail="Chưa có file ghi âm cho ca khám này.")


@router.get("/{encounter_id}/preview-html", response_class=HTMLResponse, summary="Render A4 HTML Preview 19 Trang cho ca khám")
async def preview_encounter_html(encounter_id: str):
    """Render giao diện A4 Preview 19 Trang chuẩn Vinmec với dữ liệu đã lưu trong CSDL của ca khám."""
    enc = get_encounter_by_id(encounter_id)
    if not enc:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy ca khám: {encounter_id}")

    form_data = enc.get("form_data_parsed")
    if not form_data and isinstance(enc.get("form_data"), str):
        try:
            form_data = json.loads(enc.get("form_data") or "{}")
        except Exception:
            form_data = {}
    elif not form_data:
        form_data = {}

    form_id = enc.get("form_id") or "30_benh_an_dau"
    if form_id != "30_benh_an_dau":
        from src.services.moh_form_render_service import moh_form_render_service
        html_content = moh_form_render_service.render_html(form_id, form_data)
        return HTMLResponse(content=html_content)

    html_content = preview_service.render_html(filled_data=form_data)
    return HTMLResponse(content=html_content)


@router.get("/{encounter_id}/pdf", summary="Xuất và Tải File PDF của ca khám (Server-Side)")
async def download_encounter_pdf(
    encounter_id: str,
    mode: str = Query("form_and_summary", description="form_and_summary | form_only | summary_only"),
):
    """Sinh và trả về file PDF chuẩn y khoa cho ca khám từ CSDL (hỗ trợ form + K-SOAP, chỉ form, hoặc chỉ K-SOAP)."""
    enc = get_encounter_by_id(encounter_id)
    if not enc:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy ca khám: {encounter_id}")

    export_mode = (mode or "form_and_summary").strip().lower()
    if export_mode not in ("form_and_summary", "form_only", "summary_only"):
        export_mode = "form_and_summary"

    form_id = enc.get("form_id") or "30_benh_an_dau"

    # Ca đã ký số mà chưa có trang K-SOAP -> sinh nếu cần K-SOAP
    if export_mode != "form_only" and enc.get("status") == "signed" and not PdfExportService.extract_ksoap(_parse_encounter_form_data(enc)):
        await ensure_ksoap_summary(encounter_id)
        enc = get_encounter_by_id(encounter_id) or enc

    form_data = enc.get("form_data_parsed")
    if not form_data and isinstance(enc.get("form_data"), str):
        try:
            form_data = json.loads(enc.get("form_data") or "{}")
        except Exception:
            form_data = {}
    elif not form_data:
        form_data = {}

    clean_enc_id = encounter_id.replace(" ", "_").replace("/", "_")
    prefix = "tom_tat_ksoap" if export_mode == "summary_only" else ("benh_an_va_ksoap" if export_mode == "form_and_summary" else "benh_an")
    filename = f"{prefix}_{form_id}_{clean_enc_id}.pdf"

    try:
        if form_id != "30_benh_an_dau":
            from src.services.moh_form_render_service import moh_form_render_service
            pdf_path = await run_in_threadpool(
                moh_form_render_service.generate_pdf,
                form_id=form_id,
                data=form_data,
                filename=filename,
                export_mode=export_mode,
            )
        else:
            pdf_path = await run_in_threadpool(
                pdf_service.generate_pdf,
                filled_data=form_data,
                filename=filename,
                export_mode=export_mode,
            )
        return FileResponse(
            path=pdf_path,
            filename=filename,
            media_type="application/pdf"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi khi tạo file PDF: {str(e)}")
