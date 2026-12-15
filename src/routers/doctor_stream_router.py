import io
import os
import re
import time
import json
import uuid
import asyncio
import logging
from pathlib import Path
from typing import Dict, Any, List, Optional
import numpy as np
import soundfile as sf
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query
from starlette.websockets import WebSocketState
try:
    from uvicorn.protocols.utils import ClientDisconnected
except ImportError:
    ClientDisconnected = WebSocketDisconnect

from src.services.asr_service import ASRService
from src.services.pain_record_llm import PainRecordLLMService
from src.services.db_manager import (
    save_or_update_draft_encounter,
    RECORDINGS_DIR
)

logger = logging.getLogger("auto_fill_form.doctor_stream")

router = APIRouter(tags=["Doctor Live Stream"])

asr_service = ASRService()
llm_service = PainRecordLLMService()


def format_seconds_to_time(seconds: float) -> str:
    """Chuyển đổi số giây thành định dạng MM:SS."""
    if not seconds or seconds < 0:
        return "00:00"
    m = int(seconds // 60)
    s = int(seconds % 60)
    return f"{m:02d}:{s:02d}"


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


def _set_nested_field(target: Dict[str, Any], field_id: str, val: Any) -> None:
    """Đặt giá trị vào dict theo dot-path (cho mẫu TT32 nested) hoặc flat key (cho mẫu 30_benh_an_dau)."""
    if "." not in field_id:
        target[field_id] = val
        return
    parts = field_id.split(".")
    cur = target
    for p in parts[:-1]:
        if not isinstance(cur.get(p), dict):
            cur[p] = {}
        cur = cur[p]
    cur[parts[-1]] = val


def _get_nested_field(target: Dict[str, Any], field_id: str) -> Any:
    if "." not in field_id:
        return target.get(field_id)
    cur: Any = target
    for p in field_id.split("."):
        if isinstance(cur, dict) and p in cur:
            cur = cur[p]
        else:
            return None
    return cur


@router.websocket("/ws/doctor-live-exam")
async def doctor_live_exam_ws(
    websocket: WebSocket,
    patient_id: Optional[str] = Query("BN-2026-089"),
    encounter_id: Optional[str] = Query(None),
    form_id: Optional[str] = Query("30_benh_an_dau")
):
    """
    WebSocket Live Micro thời gian thực dành cho Bàn Khám Bác Sĩ.
    - Gắn liền với patient_id và encounter_id.
    - Nhận audio WAV 16kHz của từng câu dứt điểm từ Client VAD.
    - Tự động ghi nối file âm thanh thực tế vào outputs/recordings/{encounter_id}.wav.
    - ASR chuyển đổi thành văn bản tiếng Việt tức thì (<200ms).
    - Lưu vào lịch sử tích lũy toàn ca khám (session_transcript) & Autosave draft vào SQLite.
    - Tự động kích hoạt bóc tách lâm sàng (LLM) và đồng bộ trường form.
    """
    await websocket.accept()
    session_id = uuid.uuid4().hex[:8]
    
    # Xác định ID ca khám cố định và form_id chuẩn
    from src.services.form_registry_service import form_registry_service
    active_pat_id = patient_id or "BN-2026-089"
    active_enc_id = encounter_id or f"EMR-{active_pat_id.replace('BN-', '')}-{int(time.time()) % 10000:04d}"
    active_form_id = form_registry_service.resolve_form_id(form_id, fallback="30_benh_an_dau")

    logger.info(f"[Doctor Live WS] Client connected, session_id={session_id}, patient_id={active_pat_id}, encounter_id={active_enc_id}, form_id={active_form_id}")

    # Session State
    session_transcript: List[Dict[str, Any]] = []
    last_extracted_turn_count = 0
    last_pipeline_run_time: Optional[float] = None
    accumulated_form_data: Dict[str, Any] = {}
    audio_time_offset = 0.0
    is_extracting = False

    # Chuẩn bị file ghi âm WAV thực tế cho ca khám
    RECORDINGS_DIR.mkdir(parents=True, exist_ok=True)
    audio_file_path = RECORDINGS_DIR / f"{active_enc_id}.wav"
    sf_writer: Optional[sf.SoundFile] = None

    try:
        sf_writer = sf.SoundFile(
            str(audio_file_path),
            mode="w",
            samplerate=16000,
            channels=1,
            subtype="PCM_16"
        )
    except Exception as sf_err:
        logger.warning(f"[Doctor Live WS] Không thể khởi tạo SoundFile writer: {sf_err}")
        sf_writer = None

    def _sync_asr_decode(sr_val: int, audio_samples: np.ndarray) -> str:
        """Thực hiện giải mã ASR C++/ONNX trong Worker Thread sử dụng mô hình kích hoạt trong Settings."""
        return ASRService.decode_waveform(audio_samples, sr=sr_val).strip()

    def _save_draft_snapshot():
        """Lưu bản nháp ca khám vào SQLite (bao gồm cả tiến độ audio, câu thoại, form)."""
        duration_str = format_seconds_to_time(audio_time_offset)
        save_or_update_draft_encounter(
            encounter_id=active_enc_id,
            patient_id=active_pat_id,
            form_data=accumulated_form_data,
            transcript_turns=session_transcript,
            audio_path=str(audio_file_path) if audio_file_path.exists() else None,
            audio_duration=duration_str,
            form_id=active_form_id
        )

    async def safe_send_json(data: dict) -> bool:
        """Gửi gói tin JSON an toàn qua WebSocket; trả về False nếu Client đã ngắt kết nối."""
        if websocket.client_state != WebSocketState.CONNECTED:
            return False
        try:
            await websocket.send_json(data)
            return True
        except (WebSocketDisconnect, ClientDisconnected, RuntimeError):
            return False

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
            await safe_send_json({
                "event": "extraction_started",
                "total_turns": len(session_transcript),
                "reason": trigger_reason
            })

            # Xây dựng toàn bộ đoạn thoại tích lũy từ câu 1 đến hiện tại
            transcript_lines = [f"[{t['start']}s - {t['end']}s] {t.get('text', '')}" for t in session_transcript]
            full_transcript_text = "\n".join(transcript_lines)

            # Gọi LLM bóc tách theo form_id đã chọn (Non-blocking I/O)
            res = await llm_service.extract_and_chat(
                user_message=full_transcript_text,
                current_form_data=accumulated_form_data,
                reason=f"Live Mic ({trigger_reason})",
                form_id=active_form_id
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
                old_val = _get_nested_field(accumulated_form_data, f_id)
                if old_val != val:
                    _set_nested_field(accumulated_form_data, f_id, val)
                    delta_updates.append(up)

            last_extracted_turn_count = len(session_transcript)
            last_pipeline_run_time = time.time()

            # Autosave bản nháp vào SQLite
            _save_draft_snapshot()

            sent = await safe_send_json({
                "event": "form_extracted",
                "encounter_id": active_enc_id,
                "updates": delta_updates,
                "all_updates": raw_updates,
                "validation_warnings": res.get("validation_warnings", []),
                "validation_stats": res.get("validation_stats", {}),
                "total_turns": len(session_transcript),
                "message": res.get("message", "Đã cập nhật bệnh án")
            })
            if sent:
                logger.info(f"[Doctor Live WS] Extraction completed: {len(delta_updates)} delta fields updated & drafted.")
            else:
                logger.info(f"[Doctor Live WS] Extraction completed ({len(delta_updates)} delta fields drafted), client already disconnected.")

        except (WebSocketDisconnect, ClientDisconnected):
            logger.info(f"[Doctor Live WS] Client disconnected during extraction ({trigger_reason}). Draft preserved.")
        except Exception as exc:
            logger.error(f"[Doctor Live WS] Extraction error: {exc}", exc_info=True)
            await safe_send_json({
                "event": "extraction_error",
                "error": str(exc)
            })
        finally:
            is_extracting = False

    async def heartbeat_loop():
        """Task nền chạy ngầm: Tự động kích hoạt bóc tách sau 20s kể từ lần gọi gần nhất (nếu có câu mới) hoặc khi đủ 5 turns."""
        nonlocal is_extracting
        while True:
            try:
                await asyncio.sleep(1.0)
                if websocket.client_state != WebSocketState.CONNECTED:
                    break

                if not is_extracting and session_transcript:
                    new_turns = len(session_transcript) - last_extracted_turn_count
                    if new_turns >= 5:
                        asyncio.create_task(execute_form_extraction(f"5_turns_batch ({new_turns} turns mới)"))
                    elif new_turns >= 1 and last_pipeline_run_time is not None:
                        elapsed = time.time() - last_pipeline_run_time
                        if elapsed >= 20.0:
                            asyncio.create_task(execute_form_extraction(f"20s_timeout_batch ({new_turns} turns mới sau {int(elapsed)}s yên lặng)"))
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.debug(f"[Heartbeat Loop] {e}")

    heartbeat_task = asyncio.create_task(heartbeat_loop())

    try:
        # Thông báo ban đầu cho Client biết encounter_id đang phục vụ
        await safe_send_json({
            "event": "session_ready",
            "session_id": session_id,
            "patient_id": active_pat_id,
            "encounter_id": active_enc_id
        })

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

                    # 1.1 Ghi nối vào file âm thanh WAV của toàn ca khám
                    if sf_writer is not None:
                        sf_writer.write(samples)
                        sf_writer.flush()

                    # 1.2 ASR với Zipformer-30M chạy trong Worker Thread
                    text = await asyncio.to_thread(_sync_asr_decode, sr, samples)

                    if not text or not text.strip():
                        continue

                    turn = {
                        "id": f"turn_{len(session_transcript) + 1}",
                        "start": round(turn_st, 2),
                        "end": round(turn_en, 2),
                        "text": text,
                        "duration": round(duration, 2)
                    }
                    session_transcript.append(turn)
                    audio_time_offset += duration

                    print(f"[{round(turn_st, 2)}s -> {round(turn_en, 2)}s] Turn #{len(session_transcript)}: \"{text}\"")

                    if last_pipeline_run_time is None:
                        last_pipeline_run_time = time.time()

                    # Gửi câu thoại về ngay lập tức để hiển thị trên màn hình
                    await safe_send_json({
                        "event": "turn_finalized",
                        "turn": turn
                    })

                    # Kiểm tra nhanh: nếu new_turns >= 5 kích hoạt ngay lập tức
                    new_turns = len(session_transcript) - last_extracted_turn_count
                    if new_turns >= 5 and not is_extracting:
                        asyncio.create_task(execute_form_extraction(f"5_turns_batch ({new_turns} turns mới)"))

                except Exception as ex:
                    logger.warning(f"[Doctor Live WS] Audio processing error: {ex}")

            # 2. Nhận các gói tin điều khiển văn bản (JSON Actions)
            elif "text" in msg and msg["text"]:
                try:
                    payload = json.loads(msg["text"])
                    action = payload.get("action")

                    if action == "final_flush":
                        while is_extracting:
                            await asyncio.sleep(0.1)
                        await execute_form_extraction("final_flush (Dừng mic)")

                        # Đóng file âm thanh
                        if sf_writer is not None:
                            try:
                                sf_writer.close()
                                sf_writer = None
                            except Exception:
                                pass

                        _save_draft_snapshot()

                        duration_str = format_seconds_to_time(audio_time_offset)
                        await safe_send_json({
                            "event": "exam_completed",
                            "encounter_id": active_enc_id,
                            "audio_duration": duration_str,
                            "audio_url": f"/api/v1/encounters/{active_enc_id}/audio",
                            "total_turns": len(session_transcript)
                        })

                    elif action == "ping":
                        await safe_send_json({"event": "pong"})

                except Exception as ex:
                    logger.warning(f"[Doctor Live WS] JSON handling error: {ex}")

    except (WebSocketDisconnect, ClientDisconnected, RuntimeError):
        logger.info(f"[Doctor Live WS] Session {session_id} closed normally.")
    except Exception as e:
        logger.error(f"[Doctor Live WS] Unexpected session error: {e}", exc_info=True)
    finally:
        # Hủy heartbeat timer khi đóng kết nối
        if heartbeat_task and not heartbeat_task.done():
            heartbeat_task.cancel()

        # Đóng file ghi âm và lưu snapshot cuối cùng
        if sf_writer is not None:
            try:
                sf_writer.close()
                sf_writer = None
            except Exception:
                pass
        try:
            _save_draft_snapshot()
        except Exception:
            pass
