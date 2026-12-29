"""
Client STT cho Thinklabs Voice API (Gipformer-65M triển khai trên server).

Cấu hình qua .env:
- VOICE_API_KEY      : bắt buộc, gửi trong header X-API-Key (chỉ dùng ở backend).
- VOICE_API_BASE_URL : tùy chọn, mặc định là địa chỉ HTTPS; trong mạng nội bộ có thể dùng http://10.0.1.70/voice.
"""
import io
import logging
import os
from typing import Any, List, Optional

import httpx
import numpy as np
import soundfile as sf

logger = logging.getLogger("auto_fill_form.voice_api")

DEFAULT_BASE_URL = "https://rhel-ai.ih1.thinklabs.com.vn/voice"
BATCH_SIZE = 32  # Server nhận tối đa 64 file/request
_MAX_ATTEMPTS = 2
_RETRY_STATUS = {502, 503, 504}

# Dùng chung một client để tái sử dụng kết nối TLS giữa các câu nói (httpx.Client an toàn đa luồng)
_client = httpx.Client(timeout=httpx.Timeout(connect=5.0, read=30.0, write=15.0, pool=10.0))


class VoiceAPIError(RuntimeError):
    """Voice API không trả về kết quả hợp lệ."""


def get_api_key() -> str:
    return (os.getenv("VOICE_API_KEY") or "").strip()


def get_base_url() -> str:
    return (os.getenv("VOICE_API_BASE_URL") or DEFAULT_BASE_URL).strip().rstrip("/")


def _to_wav_bytes(samples: np.ndarray, sr: int) -> bytes:
    bio = io.BytesIO()
    sf.write(bio, samples, sr, format="WAV", subtype="PCM_16")
    return bio.getvalue()


def _post(path: str, files: Any, read_timeout: Optional[float] = None) -> Any:
    api_key = get_api_key()
    if not api_key:
        raise VoiceAPIError("Chưa cấu hình VOICE_API_KEY trong .env")

    kwargs = {}
    if read_timeout is not None:
        kwargs["timeout"] = httpx.Timeout(connect=5.0, read=read_timeout, write=60.0, pool=10.0)

    error = ""
    for _ in range(_MAX_ATTEMPTS):
        try:
            resp = _client.post(f"{get_base_url()}{path}", headers={"X-API-Key": api_key}, files=files, **kwargs)
        except httpx.TransportError as exc:
            error = f"{type(exc).__name__}: {exc}"
            continue
        if resp.status_code == 200:
            try:
                return resp.json()
            except ValueError as exc:
                raise VoiceAPIError("Phản hồi không phải JSON hợp lệ") from exc
        error = f"HTTP {resp.status_code}: {resp.text[:200]}"
        if resp.status_code not in _RETRY_STATUS:
            break
    raise VoiceAPIError(error)


def _extract_text(item: Any) -> str:
    if not isinstance(item, dict) or not isinstance(item.get("text"), str):
        raise VoiceAPIError("Phản hồi thiếu trường 'text'")
    return item["text"].strip()


def transcribe(samples: np.ndarray, sr: int = 16000) -> str:
    """Nhận dạng một đoạn âm thanh. Ném VoiceAPIError nếu thất bại."""
    payload = _post("/stt/v1/transcribe", files={"file": ("turn.wav", _to_wav_bytes(samples, sr), "audio/wav")})
    return _extract_text(payload)


def transcribe_batch(clips: List[np.ndarray], sr: int = 16000) -> List[str]:
    """Nhận dạng tối đa 64 đoạn trong một request, kết quả đúng thứ tự đầu vào. Ném VoiceAPIError nếu thất bại."""
    if not clips:
        return []
    files = [("files", (f"seg_{i}.wav", _to_wav_bytes(c, sr), "audio/wav")) for i, c in enumerate(clips)]
    payload = _post("/stt/v1/transcribe-batch", files=files, read_timeout=120.0)
    results = payload.get("results") if isinstance(payload, dict) else None
    if not isinstance(results, list) or len(results) != len(clips):
        raise VoiceAPIError("Số kết quả trả về không khớp số đoạn âm thanh đã gửi")
    return [_extract_text(r) for r in results]
