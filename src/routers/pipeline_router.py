import os
import re
import json
import shutil
import uuid
import tempfile
import logging
from pathlib import Path
from typing import Dict, Any, Optional, List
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
    custom_provider: Optional[str] = Field(None, description="Nhà cung cấp LLM (openrouter_gemini_2.5/openrouter_deepseek/openrouter_gemini_3.8/google/thinklabs/groq/openai)")
    custom_key: Optional[str] = Field(None, description="API Key tùy chỉnh")


class FormExtractRequest(BaseModel):
    labeled_turns: List[Dict[str, Any]] = Field(..., description="Danh sách các lượt thoại đã phân vai")
    patient_id: Optional[str] = Field(None, description="Mã bệnh nhân")
    custom_provider: Optional[str] = Field(None, description="Nhà cung cấp LLM (openrouter_gemini_2.5/openrouter_deepseek/openrouter_gemini_3.8/google/thinklabs/groq/openai)")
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

    try:
        from src.services.diarization_service import DiarizationService
        diar = DiarizationService()
        segments = diar.diarize(wav_path)
        turns = asr_service.transcribe_segments(wav_path, segments)
        if not turns:
            turns = asr_service.transcribe_segments(wav_path, [])
    except Exception as exc:
        logger.warning(f"[Pipeline ASR] Exception: {exc}")
        turns = asr_service.transcribe_segments(wav_path, [])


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

    # Check if MOCK mode is enabled via environment variable
    is_mock = os.getenv("MOCK", "").strip().lower() in ("true", "1", "yes")
    mock_file_rel = os.getenv("MOCK_FILE_PATH", "src/mock/demo_mock_form.json")
    base_dir = Path(__file__).resolve().parent.parent.parent
    mock_file = base_dir / mock_file_rel

    if is_mock and mock_file.exists():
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
                "message": message,
                "provider": "Mock Demo Extraction"
            }
        except Exception as e:
            logger.warning(f"[Mock Mode] Lỗi đọc mock file {mock_file}: {e}")

    # Chạy AI LLM / Offline Clinical NLP bóc tách thật
    print(f"[MediAI Pipeline] 📋 Bước 3/3 (Extract Form): Bắt đầu gửi {len(req.labeled_turns)} câu vào LLM...", flush=True)
    llm_result = await llm_service.extract_and_chat(
        user_message=full_transcript,
        current_form_data=req.current_form_data,
        custom_provider=req.custom_provider,
        custom_key=req.custom_key,
        reason="Upload File Audio (Bước 3/3)"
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
        "message": llm_result.get("message", "Đã trích xuất thông tin lâm sàng thành công."),
        "provider": llm_result.get("provider", "Rule-based Clinical NLP")
    }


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
