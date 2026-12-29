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
    get_encounter_by_id,
    save_or_update_draft_encounter,
    RECORDINGS_DIR
)

logger = logging.getLogger("auto_fill_form.doctor_stream")

router = APIRouter(tags=["Doctor Live Stream"])

asr_service = ASRService()
llm_service = PainRecordLLMService()


# Khoảng cách tối thiểu giữa hai lần gọi LLM bóc tách khi có câu mới. Tính theo thời gian chứ không
# theo số câu, vì VAD cắt câu ngắn sẽ làm số câu tăng nhanh và gọi LLM quá thường xuyên.
EXTRACT_INTERVAL_S = 20.0

# Giữ trạng thái ca khám sau khi mất kết nối để Client nối tiếp (resume=1)
LIVE_STATE_TTL_S = 3600.0


class LiveExamState:
    """Trạng thái một ca khám trực tiếp, tồn tại qua nhiều lần kết nối WebSocket."""

    def __init__(self) -> None:
        self.transcript: List[Dict[str, Any]] = []
        self.form_data: Dict[str, Any] = {}
        self.audio_offset = 0.0
        self.last_extracted = 0
        self.last_run: Optional[float] = None
        self.is_extracting = False
        self.last_seq = 0
        self.writer: Optional[sf.SoundFile] = None
        self.ws: Optional[WebSocket] = None
        self.lock = asyncio.Lock()
        self.touched = time.time()

    def close_writer(self) -> None:
        if self.writer is not None:
            try:
                self.writer.close()
            except Exception as exc:
                logger.warning(f"[Doctor Live WS] Lỗi đóng file ghi âm: {exc}")
            self.writer = None


_live_states: Dict[str, LiveExamState] = {}


def _get_live_state(encounter_id: str, audio_path: Path, resume: bool) -> LiveExamState:
    """Lấy trạng thái cũ khi nối tiếp ca khám (từ bộ nhớ, hoặc từ bản nháp nếu server đã khởi động lại)."""
    now = time.time()
    for key, old in list(_live_states.items()):
        if old.ws is None and now - old.touched > LIVE_STATE_TTL_S:
            _live_states.pop(key, None)

    if resume and encounter_id in _live_states:
        return _live_states[encounter_id]

    state = LiveExamState()
    if resume:
        draft = get_encounter_by_id(encounter_id) or {}
        state.transcript = list(draft.get("turns_parsed") or [])
        state.form_data = dict(draft.get("form_data_parsed") or {})
        state.last_extracted = len(state.transcript)
        if audio_path.exists():
            try:
                state.audio_offset = float(sf.info(str(audio_path)).duration)
            except Exception as exc:
                logger.warning(f"[Doctor Live WS] Không đọc được file ghi âm cũ: {exc}")
    _live_states[encounter_id] = state
    return state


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
    form_id: Optional[str] = Query("30_benh_an_dau"),
    resume: bool = Query(False)
):
    """
    WebSocket Live Micro thời gian thực dành cho Bàn Khám Bác Sĩ.
    - Gắn liền với patient_id và encounter_id.
    - Nhận audio WAV 16kHz của từng câu dứt điểm từ Client VAD.
    - Tự động ghi nối file âm thanh thực tế vào outputs/recordings/{encounter_id}.wav.
    - ASR chuyển đổi thành văn bản tiếng Việt tức thì (<200ms).
    - Lưu vào lịch sử tích lũy toàn ca khám (session_transcript) & Autosave draft vào SQLite.
    - Tự động kích hoạt bóc tách lâm sàng (LLM) và đồng bộ trường form.
    - resume=1: nối tiếp ca khám đang có (mất kết nối hoặc ghi tiếp), giữ lời thoại và file ghi âm cũ.
    """
    await websocket.accept()
    session_id = uuid.uuid4().hex[:8]
    
    # Xác định ID ca khám cố định và form_id chuẩn
    from src.services.form_registry_service import form_registry_service
    active_pat_id = patient_id or "BN-2026-089"
    active_enc_id = encounter_id or f"EMR-{active_pat_id.replace('BN-', '')}-{int(time.time()) % 10000:04d}"
    active_form_id = form_registry_service.resolve_form_id(form_id, fallback="30_benh_an_dau")

    logger.info(f"[Doctor Live WS] Client connected, session_id={session_id}, patient_id={active_pat_id}, encounter_id={active_enc_id}, form_id={active_form_id}")

    audio_file_path = RECORDINGS_DIR / f"{active_enc_id}.wav"
    state = _get_live_state(active_enc_id, audio_file_path, resume)
    previous_ws, state.ws = state.ws, websocket
    if previous_ws is not None:
        # Kết nối cũ của cùng ca khám chưa kịp đóng: kết nối mới tiếp quản
        try:
            await previous_ws.close()
        except Exception:
            pass
    resumed_turns = list(state.transcript)

    def _write_audio(samples: np.ndarray) -> None:
        """Ghi nối vào file WAV của ca khám. Chỉ tạo file khi có âm thanh thật."""
        if state.writer is None:
            RECORDINGS_DIR.mkdir(parents=True, exist_ok=True)
            if state.audio_offset > 0 and audio_file_path.exists():
                state.writer = sf.SoundFile(str(audio_file_path), mode="r+")
                state.writer.seek(0, sf.SEEK_END)
            else:
                state.writer = sf.SoundFile(
                    str(audio_file_path), mode="w", samplerate=16000, channels=1, subtype="PCM_16"
                )
        state.writer.write(samples)
        state.writer.flush()

    def _sync_asr_decode(sr_val: int, audio_samples: np.ndarray) -> str:
        """Thực hiện giải mã ASR trong Worker Thread sử dụng mô hình kích hoạt trong Settings."""
        return ASRService.decode_waveform(audio_samples, sr=sr_val, strict=True).strip()

    def _save_draft_snapshot():
        """Lưu bản nháp ca khám vào SQLite (bao gồm cả tiến độ audio, câu thoại, form)."""
        if state.audio_offset <= 0 and not state.transcript:
            return  # Chưa thu được gì: không tạo ca khám rỗng
        save_or_update_draft_encounter(
            encounter_id=active_enc_id,
            patient_id=active_pat_id,
            form_data=state.form_data,
            transcript_turns=state.transcript,
            audio_path=str(audio_file_path) if audio_file_path.exists() else None,
            audio_duration=format_seconds_to_time(state.audio_offset),
            form_id=active_form_id
        )

    async def safe_send_json(data: dict, target: Optional[WebSocket] = None) -> bool:
        """Gửi JSON tới kết nối hiện tại của ca khám (hoặc target); trả về False nếu Client đã ngắt."""
        ws = target or state.ws
        if ws is None or ws.client_state != WebSocketState.CONNECTED:
            return False
        try:
            await ws.send_json(data)
            return True
        except (WebSocketDisconnect, ClientDisconnected, RuntimeError):
            return False

    async def execute_form_extraction(trigger_reason: str):
        if not state.transcript or state.is_extracting:
            return

        # Câu nói đến trong lúc LLM đang chạy sẽ thuộc lần bóc tách kế tiếp
        turn_count = len(state.transcript)
        new_count = turn_count - state.last_extracted
        if new_count <= 0 and trigger_reason != "final_flush":
            return

        state.is_extracting = True
        logger.info(f"[Doctor Live WS] Triggering extraction ({trigger_reason}) with {len(state.transcript)} cumulative turns...")

        try:
            await safe_send_json({
                "event": "extraction_started",
                "total_turns": len(state.transcript),
                "reason": trigger_reason
            })

            # Xây dựng toàn bộ đoạn thoại tích lũy từ câu 1 đến hiện tại
            transcript_lines = [f"[{t['start']}s - {t['end']}s] {t.get('text', '')}" for t in state.transcript]
            full_transcript_text = "\n".join(transcript_lines)

            # Gọi LLM bóc tách theo form_id đã chọn (Non-blocking I/O)
            res = await llm_service.extract_and_chat(
                user_message=full_transcript_text,
                current_form_data=state.form_data,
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
                src_id, src_snip = find_best_source_turn(val, state.transcript)
                up["source_turn_id"] = src_id or f"turn_{len(state.transcript)}"
                up["source_snippet"] = src_snip or ""

                # Kiểm tra thay đổi so với form hiện tại
                old_val = _get_nested_field(state.form_data, f_id)
                if old_val != val:
                    _set_nested_field(state.form_data, f_id, val)
                    delta_updates.append(up)

            state.last_extracted = turn_count

            # Autosave bản nháp vào SQLite
            _save_draft_snapshot()

            sent = await safe_send_json({
                "event": "form_extracted",
                "encounter_id": active_enc_id,
                "updates": delta_updates,
                "all_updates": raw_updates,
                "validation_warnings": res.get("validation_warnings", []),
                "validation_stats": res.get("validation_stats", {}),
                "total_turns": len(state.transcript),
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
            state.is_extracting = False
            state.last_run = time.time()  # Cả khi lỗi, để không gọi lại liên tục

    async def heartbeat_loop():
        """Task nền chạy ngầm: Tự động bóc tách nếu có câu mới và đã qua EXTRACT_INTERVAL_S từ lần gọi gần nhất."""
        while True:
            try:
                await asyncio.sleep(1.0)
                if websocket.client_state != WebSocketState.CONNECTED:
                    break

                if not state.is_extracting and state.transcript:
                    new_turns = len(state.transcript) - state.last_extracted
                    if new_turns >= 1 and state.last_run is not None:
                        elapsed = time.time() - state.last_run
                        if elapsed >= EXTRACT_INTERVAL_S:
                            asyncio.create_task(execute_form_extraction(f"{new_turns} câu mới sau {int(elapsed)}s"))
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.debug(f"[Heartbeat Loop] {e}")

    async def process_audio(audio_bytes: bytes):
        """Ghi âm, nhận dạng một câu thoại và gửi kết quả về Client."""
        try:
            with io.BytesIO(audio_bytes) as bio:
                samples, sr = sf.read(bio, dtype="float32")
            if samples.ndim > 1:
                samples = np.mean(samples, axis=1)

            duration = len(samples) / sr
            turn_st = state.audio_offset
            turn_en = turn_st + duration
            _write_audio(samples)
            # Luôn cộng dồn để mốc thời gian khớp với file ghi âm, kể cả khi không nhận ra chữ
            state.audio_offset = turn_en
        except Exception as ex:
            logger.warning(f"[Doctor Live WS] Audio processing error: {ex}")
            await safe_send_json({"event": "asr_error", "message": "Không xử lý được một đoạn âm thanh."})
            return

        try:
            text = await asyncio.to_thread(_sync_asr_decode, sr, samples)
        except Exception as ex:
            logger.warning(f"[Doctor Live WS] ASR error: {ex}")
            await safe_send_json({"event": "asr_error", "message": "Không nhận dạng được giọng nói. Hãy kiểm tra mô hình trong phần cài đặt."})
            return
        if not text:
            return

        turn = {
            "id": f"turn_{len(state.transcript) + 1}",
            "start": round(turn_st, 2),
            "end": round(turn_en, 2),
            "text": text,
            "duration": round(duration, 2)
        }
        state.transcript.append(turn)
        print(f"[{turn['start']}s -> {turn['end']}s] Turn #{len(state.transcript)}: \"{text}\"")

        if state.last_run is None:
            state.last_run = time.time()

        # Gửi câu thoại về ngay lập tức để hiển thị trên màn hình
        await safe_send_json({"event": "turn_finalized", "turn": turn})

    heartbeat_task = asyncio.create_task(heartbeat_loop())

    try:
        # Thông báo ban đầu cho Client biết encounter_id đang phục vụ
        await safe_send_json({
            "event": "session_ready",
            "session_id": session_id,
            "patient_id": active_pat_id,
            "encounter_id": active_enc_id,
            "turns": resumed_turns
        }, websocket)

        audio_seq = 0
        while True:
            msg = await websocket.receive()

            # 1. Nhận gói âm thanh WAV nhị phân của một câu thoại hoàn chỉnh
            if "bytes" in msg and msg["bytes"]:
                audio_bytes = msg["bytes"]
                seq, audio_seq = audio_seq, 0
                async with state.lock:
                    # Client gửi lại đoạn đã xử lý trước khi mất kết nối: chỉ cần xác nhận
                    if not seq or seq > state.last_seq:
                        await process_audio(audio_bytes)
                        if seq:
                            state.last_seq = seq
                if seq:
                    await safe_send_json({"event": "audio_ack", "seq": seq}, websocket)

            # 2. Nhận các gói tin điều khiển văn bản (JSON Actions)
            elif "text" in msg and msg["text"]:
                try:
                    payload = json.loads(msg["text"])
                    action = payload.get("action")

                    if action == "audio":
                        audio_seq = int(payload.get("seq") or 0)

                    elif action == "final_flush":
                        while state.is_extracting:
                            await asyncio.sleep(0.1)
                        await execute_form_extraction("final_flush (Dừng mic)")

                        # Đóng file âm thanh
                        if state.ws is websocket:
                            state.close_writer()

                        _save_draft_snapshot()

                        duration_str = format_seconds_to_time(state.audio_offset)
                        await safe_send_json({
                            "event": "exam_completed",
                            "encounter_id": active_enc_id,
                            "audio_duration": duration_str,
                            "audio_url": f"/api/v1/encounters/{active_enc_id}/audio" if audio_file_path.exists() else None,
                            "total_turns": len(state.transcript)
                        }, websocket)

                    elif action == "ping":
                        await safe_send_json({"event": "pong"}, websocket)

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

        # Đóng file ghi âm và lưu snapshot cuối cùng (trừ khi kết nối mới đã tiếp quản ca khám)
        if state.ws is websocket:
            state.ws = None
            state.touched = time.time()
            state.close_writer()
            try:
                _save_draft_snapshot()
            except Exception as exc:
                logger.error(f"[Doctor Live WS] Không lưu được bản nháp: {exc}")
