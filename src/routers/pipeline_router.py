import os
import re
import json
import shutil
import uuid
import tempfile
import logging
from pathlib import Path
from typing import Dict, Any, Optional, List, Tuple
from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from src.services.asr_service import ASRService
from src.services.pain_record_llm import PainRecordLLMService
from src.services.docx_export_service import DocxExportService

logger = logging.getLogger("auto_fill_form.pipeline")

router = APIRouter(prefix="/api/v1/pipeline", tags=["Pipeline Modular API"])

asr_service = ASRService()
llm_service = PainRecordLLMService()
docx_service = DocxExportService()

_UPLOAD_DIR = "outputs/uploads"


class RoleAssignRequest(BaseModel):
    raw_turns: List[Dict[str, Any]] = Field(..., description="Danh sách các lượt thoại thô từ ASR")
    custom_provider: Optional[str] = Field(None, description="Nhà cung cấp LLM (openrouter/google/thinklabs/groq/openai; ưu tiên theo thứ tự này)")
    custom_key: Optional[str] = Field(None, description="API Key tùy chỉnh")


class FormExtractRequest(BaseModel):
    labeled_turns: List[Dict[str, Any]] = Field(..., description="Danh sách các lượt thoại đã phân vai")
    patient_id: Optional[str] = Field(None, description="Mã bệnh nhân")
    form_id: Optional[str] = Field("30_benh_an_dau", description="ID mẫu biểu mẫu (01_noi_khoa .. 30_benh_an_dau)")
    custom_provider: Optional[str] = Field(None, description="Nhà cung cấp LLM (openrouter/google/thinklabs/groq/openai; ưu tiên theo thứ tự này)")
    custom_key: Optional[str] = Field(None, description="API Key")
    current_form_data: Optional[Dict[str, Any]] = Field(default_factory=dict)


class ExportWordRequest(BaseModel):
    patient_id: Optional[str] = None
    doctor: Optional[str] = "BS. Nguyễn Minh Tuấn"
    filled_form: Dict[str, Any]
    raw_turns: Optional[List[Dict[str, Any]]] = Field(default_factory=list)


def clean_and_index_turns(turns: list[dict]) -> list[dict]:
    """
    Chuẩn hóa và gán mã định danh ID cho từng câu thoại riêng biệt (không gộp dồn).
    Giữ nguyên từng câu nói tự nhiên để hiển thị đầy đủ trên giao diện.
    """
    if not turns:
        return []
    
    turns.sort(key=lambda x: (x.get("start", 0.0), x.get("end", 0.0)))
    cleaned = []
    
    for idx, t in enumerate(turns):
        text = t.get("text", "").strip()
        if not text:
            continue
        spk = t.get("speaker_id", "Speaker 1")
        # Format speaker
        if "speaker 1" in spk.lower() or "speaker a" in spk.lower() or "speaker_0" in spk.lower():
            spk_norm = "Speaker 1"
        elif "speaker 2" in spk.lower() or "speaker b" in spk.lower() or "speaker_1" in spk.lower():
            spk_norm = "Speaker 2"
        elif "speaker 3" in spk.lower() or "speaker c" in spk.lower() or "speaker_2" in spk.lower():
            spk_norm = "Speaker 3"
        elif "speaker 4" in spk.lower() or "speaker d" in spk.lower() or "speaker_3" in spk.lower():
            spk_norm = "Speaker 4"
        else:
            spk_norm = spk

        cleaned.append({
            "id": f"turn_{idx + 1}",
            "speaker_id": spk_norm,
            "start": round(float(t.get("start", 0.0)), 2),
            "end": round(float(t.get("end", 0.0)), 2),
            "text": text
        })
    return cleaned


def find_best_source_turn(val_str: Any, turns: list[dict]) -> tuple[Optional[str], Optional[str]]:
    """
    Tìm câu thoại gốc chính xác nhất (source_turn_id) tạo ra giá trị của trường thông tin.
    Dùng cho tính năng Grounding (bấm vào ô form thì cuộn sáng câu hội thoại tương ứng).
    """
    if not turns or val_str is None:
        return None, None
    
    val_clean = str(val_str).strip().lower()
    if not val_clean or val_clean in ["true", "false", "none", "không", "có", ""]:
        return None, None

    # Tìm chính xác chuỗi con
    for t in turns:
        t_text = t.get("text", "")
        if len(val_clean) >= 4 and val_clean in t_text.lower():
            return t.get("id"), t_text

    # Tìm theo từ khóa có độ dài >= 3
    words = [w for w in re.split(r"[\s,;/\.\-\(\)]+", val_clean) if len(w) >= 3 and not w.isdigit()]
    if not words:
        # Nếu là số (VD: VAS 7, Tuổi 45) -> Tìm turn có chứa số này
        num_match = re.search(r"\b\d+\b", val_clean)
        if num_match:
            num = num_match.group(0)
            for t in turns:
                t_text = t.get("text", "")
                if re.search(r"\b" + num + r"\b", t_text):
                    return t.get("id"), t_text
        return None, None

    best_turn_id = None
    best_snippet = None
    max_match = 0
    for t in turns:
        t_text = t.get("text", "")
        match_count = sum(1 for w in words if w in t_text.lower())
        if match_count > max_match:
            max_match = match_count
            best_turn_id = t.get("id")
            best_snippet = t_text

    if max_match >= max(1, len(words) // 2):
        return best_turn_id, best_snippet
    return None, None


# ── STEP 1: ASR TRANSCRIPTION ────────────────────────────────────────────────
@router.post("/asr", summary="Step 1: Nhận diện giọng nói (ASR & Diarization)")
async def run_asr_pipeline(file: UploadFile = File(...)):
    """
    Nhận diện giọng nói tiếng Việt bằng Zipformer-30M và phân đoạn người nói bằng NeMo Sortformer.
    Trả về danh sách các câu thoại thô (raw_turns).
    """
    if not file.filename:
        raise HTTPException(status_code=400, detail="Vui lòng tải lên file âm thanh.")

    os.makedirs(_UPLOAD_DIR, exist_ok=True)
    filename = f"conv_{uuid.uuid4().hex[:8]}_{file.filename}"
    audio_path = os.path.join(_UPLOAD_DIR, filename).replace("\\", "/")

    with open(audio_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    from src.services.audio_utils import convert_audio_to_wav
    wav_path = convert_audio_to_wav(audio_path)

    import asyncio
    active_asr = ASRService.get_active_model()
    turns = []

    try:
        from src.services.diarization_service import DiarizationService
        diar = DiarizationService()
        segments = await asyncio.to_thread(diar.diarize, wav_path)
        turns = await asyncio.to_thread(asr_service.transcribe_segments, wav_path, segments, 16000, active_asr)
        if not turns:
            turns = await asyncio.to_thread(asr_service.transcribe_segments, wav_path, [], 16000, active_asr)
    except Exception as exc:
        logger.warning(f"[Pipeline ASR] Exception: {exc}")
        turns = await asyncio.to_thread(asr_service.transcribe_segments, wav_path, [], 16000, active_asr)


    # Chuẩn hóa danh sách các câu thoại (bảo toàn từng câu nói)
    indexed_turns = clean_and_index_turns(turns)
    full_transcript = "\n".join([f"{t['speaker_id']}: {t['text']}" for t in indexed_turns])
    print(f"\n[MediAI Pipeline] 🎙️ Bước 1/3 (ASR): Đã nhận diện thành công {len(indexed_turns)} câu thoại từ tệp âm thanh.", flush=True)

    return {
        "status": "success",
        "audio_path": audio_path,
        "asr_model": ASRService.get_active_model(),
        "raw_turns": indexed_turns,
        "transcript": full_transcript,
        "speakers_count": len(set(t.get("speaker_id", "Speaker 1") for t in indexed_turns))
    }


# ── STEP 2: ROLE ASSIGNMENT ──────────────────────────────────────────────────
@router.post("/role-assign", summary="Step 2: Phân vai Speaker (Role Assignment)")
async def run_role_assignment(req: RoleAssignRequest):
    """
    Phân loại vai trò người nói cho từng lượt thoại bằng LLM Semantic Reasoning.
    Tự động fallback sang Rule-based Clinical NLP khi offline.
    """
    if not req.raw_turns:
        raise HTTPException(status_code=400, detail="Danh sách lượt thoại thô không được để trống.")

    print(f"[MediAI Pipeline] 👥 Bước 2/3 (Role Assign): Bắt đầu phân vai cho {len(req.raw_turns)} câu thoại...", flush=True)
    res = await llm_service.assign_roles(
        raw_turns=req.raw_turns,
        custom_provider=req.custom_provider,
        custom_key=req.custom_key
    )
    print(f"[MediAI Pipeline] 👥 Bước 2/3 (Role Assign): Hoàn tất phân vai (Provider: {res.get('provider')}).", flush=True)
    return res


# ── STEP 3: 19-PAGE FORM EXTRACTION & GROUNDING ──────────────────────────────
@router.post("/extract-form", summary="Step 3: Bóc tách Bệnh Án Đau 19 Trang (LLM & Grounding)")
async def run_form_extraction(req: FormExtractRequest):
    """
    Bóc tách dữ liệu từ toàn bộ các lượt thoại đã phân vai điền vào 19 trang Bệnh Án Đau Vinmec.
    Kèm mốc câu thoại gốc (source_turn_id) để làm Grounding.
    """
    if not req.labeled_turns:
        raise HTTPException(status_code=400, detail="Danh sách lượt thoại không được để trống.")

    full_transcript_lines = []
    for t in req.labeled_turns:
        spk = t.get("speaker_id") or ("Speaker 1" if t.get("role") == "consultant" else "Speaker 2")
        t_id = t.get("id", "turn_1")
        full_transcript_lines.append(f"[{t_id}] {spk}: {t.get('text', '')}")

    full_transcript = "\n".join(full_transcript_lines)

    from src.services.form_registry_service import form_registry_service
    canonical_form_id = form_registry_service.resolve_form_id(req.form_id, fallback="30_benh_an_dau")

    # Check if MOCK mode is enabled via environment variable (chỉ áp dụng cho 30_benh_an_dau để không trả nhầm field cho form khác)
    is_mock = os.getenv("MOCK", "").strip().lower() in ("true", "1", "yes")
    mock_file_rel = os.getenv("MOCK_FILE_PATH", "src/mock/demo_mock_form.json")
    base_dir = Path(__file__).resolve().parent.parent.parent
    mock_file = base_dir / mock_file_rel

    if is_mock and canonical_form_id == "30_benh_an_dau" and mock_file.exists():
        try:
            with open(mock_file, "r", encoding="utf-8") as mf:
                mock_data = json.load(mf)
            updates = mock_data.get("updates", [])
            message = mock_data.get("message", "✨ [Mock Demo] Đã tự động điền dữ liệu mẫu thành công.")
            
            # Grounding: Gán source_turn_id cho từng trường nếu có thể khớp
            for u in updates:
                val = u.get("value") or ("Đã chọn" if u.get("checked") else "")
                if val:
                    turn_id, snippet = find_best_source_turn(str(val), req.labeled_turns)
                    u["source_turn_id"] = turn_id
                    u["source_snippet"] = snippet

            return {
                "status": "success",
                "updates": updates,
                "validation_warnings": [],
                "validation_stats": {
                    "total_raw": len(updates),
                    "accepted": len(updates),
                    "coerced": 0,
                    "dropped": 0,
                    "cross_field_warnings": 0,
                },
                "message": message,
                "provider": "Mock Demo Extraction"
            }
        except Exception as e:
            logger.warning(f"[Mock Mode] Lỗi đọc mock file {mock_file}: {e}")

    # Chạy AI LLM / Offline Clinical NLP bóc tách thật
    print(f"[MediAI Pipeline] 📋 Bước 3/3 (Extract Form [{canonical_form_id}]): Bắt đầu gửi {len(req.labeled_turns)} câu vào LLM...", flush=True)
    llm_result = await llm_service.extract_and_chat(
        user_message=full_transcript,
        current_form_data=req.current_form_data,
        custom_provider=req.custom_provider,
        custom_key=req.custom_key,
        reason="Upload File Audio (Bước 3/3)",
        form_id=canonical_form_id
    )

    updates = llm_result.get("updates", [])
    
    # Grounding: Gán source_turn_id cho từng trường
    for u in updates:
        val = u.get("value") or ("Đã chọn" if u.get("checked") else "")
        if val:
            turn_id, snippet = find_best_source_turn(str(val), req.labeled_turns)
            u["source_turn_id"] = turn_id
            u["source_snippet"] = snippet


    return {
        "status": "success",
        "success": True,
        "updates": updates,
        "fields": updates,
        "filled_form": {u.get("field_id"): (u.get("value") if u.get("type") != "checkbox" else u.get("checked")) for u in updates if u.get("field_id")},
        "validation_warnings": llm_result.get("validation_warnings", []),
        "validation_stats": llm_result.get("validation_stats", {}),
        "message": llm_result.get("message", "Đã trích xuất thông tin lâm sàng thành công."),
        "provider": llm_result.get("provider", "Rule-based Clinical NLP")
    }


# ── STEP 3b: TRANG TỔNG HỢP K-SOAP (Trang 2 của bản xem trước / PDF) ─────────
class KsoapSummaryRequest(BaseModel):
    labeled_turns: List[Dict[str, Any]] = Field(default_factory=list, description="Các lượt thoại của ca khám")
    form_data: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Các trường bệnh án đã điền")
    form_id: Optional[str] = Field("30_benh_an_dau", description="ID mẫu bệnh án hiện tại")


@router.post("/ksoap-summary", summary="Step 3b: Sinh trang tổng hợp K-SOAP (một lần cho mỗi ca)")
async def run_ksoap_summary(req: KsoapSummaryRequest):
    """Sinh trang tổng hợp K-SOAP (Keyword + SOAP, phân rõ quá khứ / hiện tại / tương lai) từ hội thoại và bệnh án."""
    from src.services.form_registry_service import form_registry_service

    canonical_form_id = form_registry_service.resolve_form_id(req.form_id or "30_benh_an_dau")
    form_title = ""
    try:
        tpl = form_registry_service.get_template(canonical_form_id)
        form_title = tpl.get("title_vi", "")
    except Exception:
        pass

    lines = []
    for t in req.labeled_turns:
        text = str(t.get("text", "")).strip()
        if text:
            lines.append(f"{t.get('role_display') or t.get('speaker_id') or 'Người nói'}: {text}")

    summary = await llm_service.generate_ksoap_summary(
        "\n".join(lines),
        req.form_data or {},
        form_id=canonical_form_id,
        form_title=form_title,
    )
    if not summary:
        return {"status": "unavailable", "summary": None, "message": "Chưa đủ dữ liệu để tạo tóm tắt."}
    return {"status": "success", "summary": summary, "form_id": canonical_form_id}


# ── STEP 4: EXPORT WORD DOCX ─────────────────────────────────────────────────
@router.post("/export-word", summary="Step 4: Xuất File Báo Cáo Word (.docx)")
async def run_export_word(req: ExportWordRequest):
    """Tạo file Word (.docx) chuyên nghiệp chuẩn Vinmec."""
    try:
        filepath = docx_service.export_medical_record(
            patient_id=req.patient_id or "BN-2026-089",
            doctor=req.doctor or "BS. Nguyễn Minh Tuấn",
            filled_form=req.filled_form
        )
        filename = os.path.basename(filepath)
        return {
            "status": "success",
            "filename": filename,
            "download_url": f"/outputs/docx/{filename}",
            "local_path": filepath,
            "message": "Đã tạo file Word (.docx) thành công."
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi xuất file Word: {str(e)}")


# ── STEP STREAM: REAL-TIME SSE STREAM ────────────────────────────────────────
@router.post("/asr-stream", summary="Nhận diện & Điền Form Luồng Thời Gian Thực (SSE Stream)")
async def run_pipeline_asr_stream(
    file: UploadFile = File(...),
    custom_provider: Optional[str] = Form(None),
    custom_key: Optional[str] = Form(None),
    current_form_data: Optional[str] = Form(None)
):
    """Phát luồng SSE thời gian thực từng chunk."""
    suffix = os.path.splitext(file.filename or "audio.wav")[1] or ".wav"
    os.makedirs(_UPLOAD_DIR, exist_ok=True)
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix, dir=_UPLOAD_DIR) as tmp:
        shutil.copyfileobj(file.file, tmp)
        tmp_path = tmp.name

    parsed_form_data = None
    if current_form_data:
        try:
            parsed_form_data = json.loads(current_form_data)
        except Exception:
            pass

    async def sse_event_generator():
        try:
            async for event in asr_service.stream_transcribe_and_extract(
                audio_path=tmp_path,
                llm_service=llm_service,
                current_form_data=parsed_form_data,
                custom_provider=custom_provider,
                custom_key=custom_key
            ):
                yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
        finally:
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except Exception:
                    pass

    return StreamingResponse(
        sse_event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )


# ── MEETING SUMMARY PIPELINE & LIVE ASR+DIAR WEBSOCKET ───────────────────────
import io
import asyncio
import httpx
import numpy as np
import soundfile as sf
from fastapi import WebSocket, WebSocketDisconnect
from starlette.websockets import WebSocketState


class MeetingSummaryRequest(BaseModel):
    turns: List[Dict[str, Any]] = Field(..., description="Danh sách lượt thoại từ ASR + Diarization")


class MeetingExportWordRequest(BaseModel):
    summary: Dict[str, Any]
    turns: Optional[List[Dict[str, Any]]] = Field(default_factory=list)


def _fallback_meeting_summary(turns: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Tạo bản tóm tắt dự phòng khi offline hoặc LLM không phản hồi."""
    if not turns:
        return {
            "title": "Bản tóm tắt cuộc họp",
            "overview": "Chưa có nội dung hội thoại.",
            "key_points": [],
            "decisions": [],
            "action_items": []
        }

    speakers = sorted(list(set(t.get("speaker_id", "Speaker 1") for t in turns)))
    key_points = []
    decisions = []
    action_items = []

    for t in turns:
        txt = (t.get("text") or "").strip()
        if not txt:
            continue
        tid = t.get("id", "turn_1")
        spk = t.get("speaker_id", "Speaker 1")
        low = txt.lower()

        if any(k in low for k in ["thống nhất", "quyết định", "chốt", "kết luận", "đồng ý"]):
            decisions.append(f"{spk}: {txt}")
        if any(k in low for k in ["sẽ làm", "phụ trách", "giao cho", "hoàn thành", "cần làm", "hạn", "tuần tới", "ngày mai"]):
            action_items.append({"owner": spk, "task": txt, "due": ""})
        if len(key_points) < 8 and len(txt) > 15:
            key_points.append({"text": f"[{spk}] {txt}", "source_turn_id": tid})

    if not key_points and turns:
        for t in turns[:5]:
            key_points.append({
                "text": f"[{t.get('speaker_id', 'Speaker 1')}] {t.get('text', '')}",
                "source_turn_id": t.get("id", "turn_1")
            })

    overview = f"Cuộc trao đổi gồm {len(turns)} lượt thoại giữa {len(speakers)} người nói ({', '.join(speakers)})."
    return {
        "title": "Bản tóm tắt cuộc họp",
        "overview": overview,
        "key_points": key_points,
        "decisions": decisions,
        "action_items": action_items
    }


async def generate_meeting_summary(turns: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Gọi LLM sẵn có trong hệ thống để trích xuất Bản Tóm Tắt Cuộc Họp từ hội thoại ASR+DIAR."""
    if not turns:
        return _fallback_meeting_summary([])

    lines = []
    for idx, t in enumerate(turns):
        tid = t.get("id") or f"turn_{idx + 1}"
        spk = t.get("role_display") or t.get("speaker_id") or "Speaker 1"
        st = t.get("start", 0.0)
        en = t.get("end", 0.0)
        txt = (t.get("text") or "").strip()
        if txt:
            lines.append(f"[{tid}] ({st}s-{en}s) {spk}: {txt}")

    transcript_str = "\n".join(lines)

    system_prompt = (
        "Bạn là thư ký AI chuyên tổng hợp và trích xuất biên bản tóm tắt cuộc họp / hội thảo / trao đổi chuyên môn. "
        "Hãy phân tích đoạn hội thoại đã được nhận diện giọng nói (ASR) và phân tách người nói (Diarization), "
        "sau đó trả về DUY NHẤT một JSON hợp lệ theo đúng cấu trúc:\n"
        "{\n"
        '  "title": "Tiêu đề ngắn gọn của cuộc họp",\n'
        '  "overview": "Tóm tắt tổng quan nội dung cuộc họp trong 2-3 câu",\n'
        '  "speaker_roles": {"Speaker 1": "Vai trò/Tên suy luận được (VD: Chủ trì / Người nói 1)", "Speaker 2": "..."},\n'
        '  "key_points": [\n'
        '    {"text": "Nội dung thảo luận chính...", "source_turn_id": "turn_1"}\n'
        '  ],\n'
        '  "decisions": [\n'
        '    "Quyết định hoặc kết luận đã thống nhất..."\n'
        '  ],\n'
        '  "action_items": [\n'
        '    {"owner": "Người phụ trách", "task": "Công việc cần thực hiện", "due": "Thời hạn (nếu có)"}\n'
        '  ]\n'
        "}"
    )

    # Chuỗi ưu tiên chung: OpenRouter -> Gemini -> Thinklabs -> Groq -> OpenAI
    candidates = llm_service.build_provider_chain()

    async with httpx.AsyncClient(timeout=45.0) as client:
        for prov, key in candidates:
            try:
                raw_json_str = None
                if prov.startswith("openrouter"):
                    res = await client.post(
                        "https://openrouter.ai/api/v1/chat/completions",
                        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json", "HTTP-Referer": "http://localhost:8005", "X-Title": "Auto Fill Form Meeting Summary"},
                        json={
                            "model": llm_service._resolve_openrouter_model(prov),
                            "messages": [
                                {"role": "system", "content": system_prompt},
                                {"role": "user", "content": transcript_str}
                            ],
                            "temperature": 0.1,
                            "response_format": {"type": "json_object"}
                        }
                    )
                    if res.status_code == 200:
                        raw_json_str = res.json()["choices"][0]["message"]["content"]
                elif prov == "google":
                    url = f"https://generativelanguage.googleapis.com/v1beta/models/{llm_service._gemini_model()}:generateContent?key={key}"
                    res = await client.post(
                        url,
                        headers={"Content-Type": "application/json"},
                        json={
                            "contents": [{"parts": [{"text": system_prompt + "\n\nHỘI THOẠI:\n" + transcript_str}]}],
                            "generationConfig": {"response_mime_type": "application/json", "temperature": 0.1}
                        }
                    )
                    if res.status_code == 200:
                        raw_json_str = res.json()["candidates"][0]["content"]["parts"][0]["text"]
                elif prov == "thinklabs":
                    base_url = os.getenv("THINKLABS_API_BASE_URL", "https://llm-gateway-ih2.thinklabs.com.vn/v1").rstrip("/")
                    model_name = os.getenv("THINKLABS_MODEL_NAME", "gemma-4-26b-a4b-it-4bit-MLX-VLM")
                    res = await client.post(
                        f"{base_url}/chat/completions",
                        headers={"Authorization": f"Bearer {key}"},
                        json={
                            "model": model_name,
                            "messages": [
                                {"role": "system", "content": system_prompt},
                                {"role": "user", "content": transcript_str}
                            ],
                            "temperature": 0.1,
                            "max_tokens": 2000
                        }
                    )
                    if res.status_code == 200:
                        raw_json_str = res.json()["choices"][0]["message"]["content"]
                elif prov == "groq":
                    res = await client.post(
                        "https://api.groq.com/openai/v1/chat/completions",
                        headers={"Authorization": f"Bearer {key}"},
                        json={
                            "model": "qwen/qwen-2.5-72b-instruct",
                            "messages": [
                                {"role": "system", "content": system_prompt},
                                {"role": "user", "content": transcript_str}
                            ],
                            "temperature": 0.1,
                            "response_format": {"type": "json_object"}
                        }
                    )
                    if res.status_code == 200:
                        raw_json_str = res.json()["choices"][0]["message"]["content"]
                elif prov == "openai":
                    res = await client.post(
                        "https://api.openai.com/v1/chat/completions",
                        headers={"Authorization": f"Bearer {key}"},
                        json={
                            "model": "gpt-4o-mini",
                            "messages": [
                                {"role": "system", "content": system_prompt},
                                {"role": "user", "content": transcript_str}
                            ],
                            "temperature": 0.1,
                            "response_format": {"type": "json_object"}
                        }
                    )
                    if res.status_code == 200:
                        raw_json_str = res.json()["choices"][0]["message"]["content"]

                if raw_json_str:
                    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_json_str.strip(), flags=re.IGNORECASE)
                    parsed = json.loads(cleaned)
                    if isinstance(parsed, dict):
                        spk_roles = parsed.get("speaker_roles") or {}
                        if isinstance(spk_roles, dict) and spk_roles:
                            for t in turns:
                                orig = t.get("speaker_id", "Speaker 1")
                                if orig in spk_roles and spk_roles[orig]:
                                    t["role_display"] = str(spk_roles[orig])
                        return {
                            "title": parsed.get("title") or "Bản tóm tắt cuộc họp",
                            "overview": parsed.get("overview") or "",
                            "speaker_roles": spk_roles,
                            "key_points": parsed.get("key_points") or [],
                            "decisions": parsed.get("decisions") or [],
                            "action_items": parsed.get("action_items") or []
                        }
            except Exception as e:
                logger.warning(f"[Meeting Summary] Provider {prov} warning: {e}")

    return _fallback_meeting_summary(turns)


@router.post("/meeting-summary", summary="Trích xuất & Tạo Bản Tóm Tắt Cuộc Họp")
async def run_meeting_summary(req: MeetingSummaryRequest):
    """Tạo bản tóm tắt cuộc họp từ danh sách các lượt thoại ASR + Diarization."""
    summary = await generate_meeting_summary(req.turns)
    return {
        "status": "success",
        "summary": summary,
        "turns": req.turns
    }


@router.post("/meeting-export-word", summary="Xuất File Word (.docx) Bản Tóm Tắt Cuộc Họp")
async def run_meeting_export_word(req: MeetingExportWordRequest):
    """Tạo file Word (.docx) cho Bản Tóm Tắt Cuộc Họp."""
    try:
        filepath = docx_service.export_meeting_summary(req.summary, req.turns)
        filename = os.path.basename(filepath)
        return {
            "status": "success",
            "filename": filename,
            "download_url": f"/outputs/docx/{filename}"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi xuất Word: {str(e)}")


@router.websocket("/ws/meeting-live")
async def meeting_live_ws(websocket: WebSocket):
    """
    WebSocket thu âm cuộc họp trực tiếp:
    - Chạy trực tiếp DIAR (StreamingSortformerSession - NeMo Sortformer) + ASR (ElevenLabs / Zipformer) cho từng câu.
    - Khi nhận tín hiệu stop ('stop' / 'final_flush'), tự động chạy trích xuất Bản Tóm Tắt Cuộc Họp.
    """
    await websocket.accept()
    from src.services.diarization_service import StreamingSortformerSession

    # Nạp mô hình có thể mất hàng chục giây: chạy ở thread riêng để không treo các phiên khác
    diar_session = await asyncio.to_thread(StreamingSortformerSession)
    session_turns: List[Dict[str, Any]] = []
    audio_offset = 0.0

    async def safe_send(payload: dict) -> bool:
        if websocket.client_state != WebSocketState.CONNECTED:
            return False
        try:
            await websocket.send_json(payload)
            return True
        except Exception:
            return False

    def _norm_spk_label(raw_spk: str) -> str:
        m = re.search(r"(\d+)", str(raw_spk or "0"))
        if m:
            return f"Speaker {int(m.group(1)) + 1}"
        return str(raw_spk or "Speaker 1")

    def _process_turn_sync(sr_val: int, samples_arr: np.ndarray, st_s: float, en_s: float) -> Tuple[str, str]:
        raw_spk = diar_session.identify_speaker_for_turn(samples_arr, st_s, en_s)
        spk_label = _norm_spk_label(raw_spk)
        text_val = ASRService.decode_waveform(samples_arr, sr=sr_val).strip()
        return spk_label, text_val

    try:
        while True:
            msg = await websocket.receive()

            if "bytes" in msg and msg["bytes"]:
                try:
                    with io.BytesIO(msg["bytes"]) as bio:
                        samples, sr = sf.read(bio, dtype="float32")
                    if samples.ndim > 1:
                        samples = np.mean(samples, axis=1)

                    dur = len(samples) / float(sr)
                    turn_st = round(audio_offset, 2)
                    turn_en = round(audio_offset + dur, 2)
                    audio_offset += dur

                    spk_label, text = await asyncio.to_thread(_process_turn_sync, sr, samples, turn_st, turn_en)
                    if not text:
                        continue

                    turn = {
                        "id": f"turn_{len(session_turns) + 1}",
                        "speaker_id": spk_label,
                        "start": turn_st,
                        "end": turn_en,
                        "text": text
                    }
                    session_turns.append(turn)
                    await safe_send({"event": "turn_finalized", "turn": turn})
                except Exception as ex:
                    logger.warning(f"[Meeting Live WS] Audio turn error: {ex}")

            elif "text" in msg and msg["text"]:
                try:
                    data = json.loads(msg["text"])
                    action = data.get("action")
                    if action in ("stop", "final_flush"):
                        await safe_send({"event": "summarizing"})
                        summary = await generate_meeting_summary(session_turns)
                        await safe_send({
                            "event": "summary_ready",
                            "summary": summary,
                            "turns": session_turns
                        })
                    elif action == "ping":
                        await safe_send({"event": "pong"})
                except Exception as ex:
                    logger.warning(f"[Meeting Live WS] Action error: {ex}")
    except WebSocketDisconnect:
        pass
    except Exception as e:
        logger.warning(f"[Meeting Live WS] Closed: {e}")
