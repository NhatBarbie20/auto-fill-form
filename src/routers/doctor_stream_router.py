import io
import os
import re
import time
import json
import uuid
import asyncio
import tempfile
import logging
from typing import Dict, Any, List, Optional
import numpy as np
import soundfile as sf
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from src.services.asr_service import ASRService
from src.services.diarization_service import StreamingSortformerSession
from src.services.pain_record_llm import PainRecordLLMService
from src.services.audio_utils import load_audio_16k

logger = logging.getLogger("auto_fill_form.doctor_stream")

router = APIRouter(tags=["Doctor Live Stream"])

asr_service = ASRService()
llm_service = PainRecordLLMService()


def find_best_source_turn(val_str: Any, turns: list[dict]) -> tuple[Optional[str], Optional[str]]:
    """Tìm câu thoại gốc chính xác nhất (source_turn_id) tạo ra giá trị của trường thông tin."""
    if not turns or val_str is None:
        return None, None

    val_clean = str(val_str).strip().lower()
    if not val_clean or val_clean in ["true", "false", "none", "không", "có", ""]:
        return None, None

    # Tìm chính xác chuỗi con
    for t in turns:
        t_text = t.get("text", "")
        if val_clean in t_text.lower():
            return t.get("id"), t_text

    # Tìm theo từ khóa
    words = [w for w in re.split(r"\s+", val_clean) if len(w) > 2]
    if not words:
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


@router.websocket("/ws/doctor-live-exam")
async def doctor_live_exam_ws(websocket: WebSocket):
    """
    WebSocket Live Micro thời gian thực dành cho Bàn Khám Bác Sĩ.
    - Nhận audio WAV 16kHz của từng câu dứt điểm từ Client VAD.
    - ASR chuyển đổi thành văn bản tiếng Việt tức thì (<200ms).
    - Phân tách cụm và Khóa nhãn người nói (Cluster Binding: Speaker 0 = Bác sĩ, Speaker 1 = Bệnh nhân).
    - Lưu vào lịch sử tích lũy toàn ca khám (session_transcript).
    - Tự động kích hoạt bóc tách lâm sàng (LLM):
        + Đủ 3 đến 5 câu mới
        + HOẶC >= 20 giây kể từ lần chạy trước
        + HOẶC nhận lệnh final_flush khi bác sĩ bấm Dừng micro.
    - Mỗi lần bóc tách gửi TOÀN BỘ lịch sử câu thoại từ câu 1 đến câu mới nhất.
    """
    await websocket.accept()
    session_id = uuid.uuid4().hex[:8]
    logger.info(f"[Doctor Live WS] Client connected, session_id={session_id}")

    # Session State
    session_transcript: List[Dict[str, Any]] = []
    last_extracted_turn_count = 0
    last_pipeline_run_time: Optional[float] = None
    accumulated_form_data: Dict[str, Any] = {}
    audio_time_offset = 0.0
    is_extracting = False

    def _sync_asr_decode(sr_val: int, audio_samples: np.ndarray) -> str:
        """Thực hiện giải mã ASR C++/ONNX trong Worker Thread sử dụng mô hình kích hoạt trong Settings."""
        return ASRService.decode_waveform(audio_samples, sr=sr_val).strip()

    async def execute_form_extraction(trigger_reason: str):
        nonlocal last_extracted_turn_count, last_pipeline_run_time, accumulated_form_data, is_extracting

        if not session_transcript:
            return

        new_count = len(session_transcript) - last_extracted_turn_count
        if new_count <= 0 and trigger_reason != "final_flush":
            return

        is_extracting = True
        logger.info(f"[Doctor Live WS] Triggering extraction ({trigger_reason}) with {len(session_transcript)} cumulative turns...")

        try:
            await websocket.send_json({
                "event": "extraction_started",
                "total_turns": len(session_transcript),
                "reason": trigger_reason
            })

            # Xây dựng toàn bộ đoạn thoại tích lũy từ câu 1 đến hiện tại (chỉ gồm mốc thời gian và nội dung)
            transcript_lines = [f"[{t['start']}s - {t['end']}s] {t.get('text', '')}" for t in session_transcript]
            full_transcript_text = "\n".join(transcript_lines)

            # Gọi LLM bóc tách 19 trang (Non-blocking I/O)
            res = await llm_service.extract_and_chat(
                user_message=full_transcript_text,
                current_form_data=accumulated_form_data
            )

            raw_updates = res.get("updates", [])
            delta_updates = []

            # Gắn Grounding metadata và lọc cập nhật
            for up in raw_updates:
                f_id = up.get("field_id")
                val = up.get("value") if up.get("type") != "checkbox" else up.get("checked")
                
                # Gắn câu thoại gốc
                src_id, src_snip = find_best_source_turn(val, session_transcript)
                up["source_turn_id"] = src_id or f"turn_{len(session_transcript)}"
                up["source_snippet"] = src_snip or ""

                # Kiểm tra thay đổi so với form hiện tại
                old_val = accumulated_form_data.get(f_id)
                if old_val != val:
                    accumulated_form_data[f_id] = val
                    delta_updates.append(up)

            last_extracted_turn_count = len(session_transcript)
            last_pipeline_run_time = time.time()

            await websocket.send_json({
                "event": "form_extracted",
                "updates": delta_updates,
                "all_updates": raw_updates,
                "total_turns": len(session_transcript),
                "message": res.get("message", "Đã cập nhật bệnh án")
            })
            logger.info(f"[Doctor Live WS] Extraction completed: {len(delta_updates)} delta fields updated.")

        except Exception as exc:
            logger.error(f"[Doctor Live WS] Extraction error: {exc}", exc_info=True)
            await websocket.send_json({
                "event": "extraction_error",
                "error": str(exc)
            })
        finally:
            is_extracting = False

    try:
        while True:
            msg = await websocket.receive()

            # 1. Nhận gói âm thanh WAV nhị phân của một câu thoại hoàn chỉnh
            if "bytes" in msg and msg["bytes"]:
                audio_bytes = msg["bytes"]
                try:
                    with io.BytesIO(audio_bytes) as bio:
                        samples, sr = sf.read(bio, dtype="float32")

                    if samples.ndim > 1:
                        samples = np.mean(samples, axis=1)

                    duration = len(samples) / sr
                    turn_st = audio_time_offset
                    turn_en = turn_st + duration

                    # 1.1 ASR với Zipformer-30M chạy trong Worker Thread (Non-blocking Event Loop)
                    text = await asyncio.to_thread(_sync_asr_decode, sr, samples)

                    if not text or not text.strip():
                        continue

                    # 1.2 Bỏ qua Diarization — chỉ lưu thời gian và văn bản
                    turn = {
                        "id": f"turn_{len(session_transcript) + 1}",
                        "start": round(turn_st, 2),
                        "end": round(turn_en, 2),
                        "text": text,
                        "duration": round(duration, 2)
                    }
                    session_transcript.append(turn)
                    audio_time_offset += duration

                    # Log nổi bật thông tin câu thoại ra terminal
                    print(f"[{round(turn_st, 2)}s -> {round(turn_en, 2)}s] Turn #{len(session_transcript)}: \"{text}\"")

                    # Khởi tạo mốc thời gian sau câu đầu tiên
                    if last_pipeline_run_time is None:
                        last_pipeline_run_time = time.time()

                    # Gửi câu thoại về ngay lập tức để hiển thị trên màn hình
                    await websocket.send_json({
                        "event": "turn_finalized",
                        "turn": turn
                    })

                    # Kiểm tra điều kiện tự động kích hoạt mẻ (chạy background task, không gián đoạn ASR)
                    new_turns = len(session_transcript) - last_extracted_turn_count
                    elapsed_time = time.time() - last_pipeline_run_time

                    should_trigger = (new_turns >= 3) or (elapsed_time >= 20.0 and new_turns >= 1)
                    if should_trigger and not is_extracting:
                        asyncio.create_task(execute_form_extraction("auto_batch"))

                except Exception as ex:
                    logger.warning(f"[Doctor Live WS] Audio processing error: {ex}")

            # 2. Nhận các gói tin điều khiển văn bản (JSON Actions)
            elif "text" in msg and msg["text"]:
                try:
                    payload = json.loads(msg["text"])
                    action = payload.get("action")

                    if action == "final_flush":
                        # Chờ nếu mẻ ngầm đang chạy
                        while is_extracting:
                            await asyncio.sleep(0.1)
                        # Mẻ vét khi bác sĩ bấm dừng Micro
                        await execute_form_extraction("final_flush")
                        await websocket.send_json({"event": "exam_completed"})

                    elif action == "ping":
                        await websocket.send_json({"event": "pong"})

                except Exception as ex:
                    logger.warning(f"[Doctor Live WS] JSON handling error: {ex}")

    except (WebSocketDisconnect, RuntimeError):
        logger.info(f"[Doctor Live WS] Session {session_id} closed normally.")
    except Exception as e:
        logger.error(f"[Doctor Live WS] Unexpected session error: {e}", exc_info=True)
