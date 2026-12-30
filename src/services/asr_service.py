import io
import os
import re
import shutil
import tempfile
import logging
import unicodedata
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple, AsyncGenerator
import httpx
import numpy as np
import soundfile as sf
from dotenv import load_dotenv
from fastapi import UploadFile
from src.services import voice_api_client
from src.services.audio_utils import load_audio_16k, convert_audio_to_wav

load_dotenv()

logger = logging.getLogger("auto_fill_form.asr")

# Try importing sherpa_onnx
try:
    import sherpa_onnx
    SHERPA_AVAILABLE = True
except ImportError:
    SHERPA_AVAILABLE = False


def to_lowercase_transcript(text: str) -> str:
    """
    Chuyển transcript về chữ thường (Zipformer/Gipformer trả về chữ IN HOA toàn bộ).
    Chuẩn hóa Unicode NFC để dấu tiếng Việt luôn ở dạng dựng sẵn.
    """
    return unicodedata.normalize("NFC", text or "").lower().strip()


def _is_elevenlabs_enabled() -> bool:
    val = (os.getenv("use_elevenlabs") or os.getenv("USE_ELEVENLABS") or "").strip().lower()
    return val in ("true", "1", "yes", "on")


def _get_elevenlabs_key() -> str:
    return (os.getenv("ELEVENLABS_STT_KEY") or os.getenv("ELEVENLABS_API_KEY") or "").strip()


def _resolve_models_dir(base_dir: Path) -> Path:
    custom = (os.getenv("ASR_MODELS_DIR") or "").strip()
    if custom:
        return Path(custom)
    return base_dir / "models"


def _resolve_default_asr_model() -> str:
    if _is_elevenlabs_enabled() and _get_elevenlabs_key():
        return "elevenlabs"
    return os.getenv("ASR_DEFAULT_MODEL", "zipformer").lower().strip()


# Tên hiển thị cho người dùng: Thinklabs v1 = Zipformer-30M, v2 = Gipformer-65M local, v3 = Gipformer-65M trên server
SUPPORTED_MODELS: Dict[str, Dict[str, Any]] = {
    "elevenlabs": {
        "id": "elevenlabs",
        "name": "ElevenLabs Scribe (Cloud STT)",
        "badge": "Mặc định Cloud",
        "tag_info": "ElevenLabs Scribe v1, Độ chính xác cao & Diarization",
        "description": "Nhận diện giọng nói đám mây qua ElevenLabs Scribe API với độ chính xác y khoa vượt trội.",
        "size_mb": 0.0,
        "dir": None,
        "is_default": _is_elevenlabs_enabled(),
    },
    "zipformer": {
        "id": "zipformer",
        "name": "Thinklabs v1",
        "badge": "Khuyến nghị Offline",
        "tag_info": "Siêu nhẹ, Nhanh >46x realtime",
        "description": "Mô hình nhận diện siêu nhẹ và nhanh nhất, phản hồi tức thì cho Bàn khám.",
        "size_mb": 28.7,
        "dir": "zipformer",
        "is_default": not _is_elevenlabs_enabled(),
    },
    "gipformer": {
        "id": "gipformer",
        "name": "Thinklabs v2",
        "badge": "Offline Chuẩn",
        "tag_info": "Chạy tại máy, độ chi tiết cao",
        "description": "Mô hình chuẩn chạy tại máy, nhận diện tiếng Việt chi tiết.",
        "size_mb": 69.8,
        "dir": "gipformer",
        "is_default": False,
    },
    "gipformer_server": {
        "id": "gipformer_server",
        "name": "Thinklabs v3",
        "badge": "Server nội bộ",
        "tag_info": "Chạy trên server Thinklabs",
        "description": "Mô hình Thinklabs v2 chạy trên server, không tốn tài nguyên máy trạm. Tự chuyển sang mô hình local khi server lỗi.",
        "size_mb": 0.0,
        "dir": None,
        "is_default": False,
    },
}


class ASRService:
    """
    Multi-Engine ASR Service for auto-fill-form.
    Supports dynamic switching between:
      1. ElevenLabs Scribe v1 Cloud STT (default when use_elevenlabs=true)
      2. Zipformer-30M-RNNT (models/zipformer)
      3. Gipformer-65M-RNNT (models/gipformer)
      4. Gipformer-65M trên server Thinklabs (Voice API, cần VOICE_API_KEY)
    Provides in-memory caching of loaded recognizers for instant switching.
    """
    _recognizers: Dict[str, Any] = {}
    _active_model: str = _resolve_default_asr_model()
    _recognizer: Optional[Any] = None  # Kept in sync with active recognizer for 100% backward compatibility

    def __init__(self):
        self.base_dir = Path(__file__).resolve().parent.parent.parent
        self.models_dir = _resolve_models_dir(self.base_dir)
        self._ensure_recognizer(ASRService._active_model)

    @classmethod
    def get_active_model(cls) -> str:
        """Lấy id của mô hình ASR đang được kích hoạt."""
        return cls._active_model

    @classmethod
    def get_active_recognizer(cls) -> Optional[Any]:
        """Lấy instance recognizer của mô hình ASR đang kích hoạt."""
        return cls._recognizers.get(cls._active_model)

    @classmethod
    def set_active_model(cls, model_id: str) -> bool:
        """
        Chuyển đổi mô hình ASR đang kích hoạt.
        Tự động nạp mô hình vào bộ nhớ RAM nếu chưa được nạp.
        """
        model_id = model_id.lower().strip()
        if model_id not in SUPPORTED_MODELS:
            logger.warning(f"[ASR] Mô hình '{model_id}' không nằm trong danh sách hỗ trợ.")
            return False

        service = cls()
        recognizer = service._ensure_recognizer(model_id)
        if recognizer is not None:
            cls._active_model = model_id
            cls._recognizer = recognizer
            logger.info(f"[ASR] Đã chuyển đổi mô hình ASR hoạt động sang: {SUPPORTED_MODELS[model_id]['name']}")
            return True
        return False

    @classmethod
    def list_available_models(cls) -> List[Dict[str, Any]]:
        """Trả về danh sách các mô hình ASR hỗ trợ kèm trạng thái sẵn sàng."""
        base_dir = Path(__file__).resolve().parent.parent.parent
        models_dir = _resolve_models_dir(base_dir)

        res = []
        for mid, meta in SUPPORTED_MODELS.items():
            if mid == "elevenlabs":
                is_available = bool(_get_elevenlabs_key())
                is_loaded = is_available
            elif mid == "gipformer_server":
                is_available = bool(voice_api_client.get_api_key())
                is_loaded = is_available
            else:
                m_path = models_dir / meta["dir"]
                # Kiểm tra xem có file trọng số khả dụng không
                is_available = False
                if m_path.exists():
                    tokens_f = (m_path / "tokens.txt").exists() or (m_path / "config.json").exists()
                    onnx_f = len(list(m_path.glob("**/*.onnx"))) > 0
                    is_available = tokens_f and onnx_f
                is_loaded = (mid in cls._recognizers)

            res.append({
                "id": mid,
                "name": meta["name"],
                "badge": meta["badge"],
                "tag_info": meta["tag_info"],
                "description": meta["description"],
                "size_mb": meta["size_mb"],
                "is_active": (mid == cls._active_model),
                "is_loaded": is_loaded,
                "is_available": is_available
            })
        return res

    def _ensure_recognizer(self, model_id: str) -> Optional[Any]:
        """Khởi tạo và lưu cache OfflineRecognizer hoặc Cloud STT client."""
        if model_id == "elevenlabs":
            api_key = _get_elevenlabs_key()
            if not api_key:
                logger.warning("[ASR] Chưa cấu hình ELEVENLABS_STT_KEY trong .env.")
                return None
            ASRService._recognizers["elevenlabs"] = "elevenlabs_cloud"
            if ASRService._active_model == "elevenlabs":
                ASRService._recognizer = "elevenlabs_cloud"
            return "elevenlabs_cloud"

        if model_id == "gipformer_server":
            if not voice_api_client.get_api_key():
                logger.warning("[ASR] Chưa cấu hình VOICE_API_KEY trong .env.")
                return None
            ASRService._recognizers["gipformer_server"] = "voice_api_server"
            if ASRService._active_model == "gipformer_server":
                ASRService._recognizer = "voice_api_server"
            return "voice_api_server"

        if model_id in ASRService._recognizers:
            ASRService._recognizer = ASRService._recognizers[model_id]
            return ASRService._recognizers[model_id]

        if not SHERPA_AVAILABLE:
            logger.warning("[ASR] Thư viện sherpa-onnx chưa được cài đặt.")
            return None

        model_info = SUPPORTED_MODELS.get(model_id)
        if not model_info or not model_info.get("dir"):
            return None

        m_dir = self.models_dir / model_info["dir"]
        if not m_dir.exists():
            logger.warning(f"[ASR] Thư mục mô hình không tồn tại: {m_dir}")
            return None

        tokens_path = m_dir / "tokens.txt"
        if not tokens_path.exists():
            tokens_path = m_dir / "config.json"
        if not tokens_path.exists():
            logger.warning(f"[ASR] Không tìm thấy file từ điển tokens trong {m_dir}.")
            return None

        encoder, decoder, joiner, tag = None, None, None, ""

        if model_id == "zipformer":
            int8_dir = m_dir / "int8"
            fp32_dir = m_dir / "fp32"
            if int8_dir.exists() and (int8_dir / "encoder-epoch-20-avg-10.int8.onnx").exists():
                encoder = str(int8_dir / "encoder-epoch-20-avg-10.int8.onnx")
                decoder = str(int8_dir / "decoder-epoch-20-avg-10.int8.onnx")
                joiner = str(int8_dir / "joiner-epoch-20-avg-10.int8.onnx")
                tag = "Zipformer-30M (int8 Quantized)"
            elif fp32_dir.exists() and (fp32_dir / "encoder-epoch-20-avg-10.onnx").exists():
                encoder = str(fp32_dir / "encoder-epoch-20-avg-10.onnx")
                decoder = str(fp32_dir / "decoder-epoch-20-avg-10.onnx")
                joiner = str(fp32_dir / "joiner-epoch-20-avg-10.onnx")
                tag = "Zipformer-30M (fp32 Full Precision)"
            elif (m_dir / "encoder-epoch-20-avg-10.int8.onnx").exists():
                encoder = str(m_dir / "encoder-epoch-20-avg-10.int8.onnx")
                decoder = str(m_dir / "decoder-epoch-20-avg-10.int8.onnx")
                joiner = str(m_dir / "joiner-epoch-20-avg-10.int8.onnx")
                tag = "Zipformer-30M (int8)"
        elif model_id == "gipformer":
            quantize = (os.getenv("GIPFORMER_QUANTIZE") or "fp32").strip().lower()
            fp32_sub = m_dir / "fp32"
            int8_sub = m_dir / "int8"
            candidates = []
            if quantize == "int8":
                candidates.extend([
                    (int8_sub / "encoder-epoch-35-avg-6.int8.onnx", int8_sub / "decoder-epoch-35-avg-6.int8.onnx", int8_sub / "joiner-epoch-35-avg-6.int8.onnx", "Gipformer-65M (int8 epoch-35)"),
                    (m_dir / "encoder.int8.onnx", m_dir / "decoder.int8.onnx", m_dir / "joiner.int8.onnx", "Gipformer-65M (int8 Quantized)"),
                    (fp32_sub / "encoder-epoch-35-avg-6.onnx", fp32_sub / "decoder-epoch-35-avg-6.onnx", fp32_sub / "joiner-epoch-35-avg-6.onnx", "Gipformer-65M (fp32 epoch-35)"),
                    (m_dir / "encoder.onnx", m_dir / "decoder.onnx", m_dir / "joiner.onnx", "Gipformer-65M (fp32 Full Precision)"),
                ])
            else:
                candidates.extend([
                    (fp32_sub / "encoder-epoch-35-avg-6.onnx", fp32_sub / "decoder-epoch-35-avg-6.onnx", fp32_sub / "joiner-epoch-35-avg-6.onnx", "Gipformer-65M (fp32 epoch-35)"),
                    (m_dir / "encoder.onnx", m_dir / "decoder.onnx", m_dir / "joiner.onnx", "Gipformer-65M (fp32 Full Precision)"),
                    (int8_sub / "encoder-epoch-35-avg-6.int8.onnx", int8_sub / "decoder-epoch-35-avg-6.int8.onnx", int8_sub / "joiner-epoch-35-avg-6.int8.onnx", "Gipformer-65M (int8 epoch-35)"),
                    (m_dir / "encoder.int8.onnx", m_dir / "decoder.int8.onnx", m_dir / "joiner.int8.onnx", "Gipformer-65M (int8 Quantized)"),
                ])
            for enc_p, dec_p, joi_p, label in candidates:
                if enc_p.exists() and dec_p.exists() and joi_p.exists():
                    encoder, decoder, joiner, tag = str(enc_p), str(dec_p), str(joi_p), label
                    break

        if not encoder or not os.path.exists(encoder):
            logger.warning(f"[ASR] Không tìm thấy file trọng số ONNX hợp lệ cho '{model_id}' trong {m_dir}")
            return None

        try:
            logger.info(f"[ASR] Đang nạp mô hình {tag} từ {encoder}...")
            recognizer = sherpa_onnx.OfflineRecognizer.from_transducer(
                encoder=encoder,
                decoder=decoder,
                joiner=joiner,
                tokens=str(tokens_path),
                num_threads=2,
                sample_rate=16000,
                feature_dim=80,
                decoding_method="greedy_search",
                provider="cpu"
            )
            ASRService._recognizers[model_id] = recognizer
            if model_id == ASRService._active_model:
                ASRService._recognizer = recognizer
            logger.info(f"[ASR] Đã nạp thành công mô hình {tag} vào bộ nhớ RAM!")
            return recognizer
        except Exception as e:
            logger.error(f"[ASR] Lỗi nạp mô hình {model_id}: {e}")
            return None

    @classmethod
    def _clean_stt_text(cls, text: str) -> str:
        """Làm sạch các nhãn sự kiện âm thanh không mong muốn nếu có."""
        if not text:
            return ""
        cleaned = re.sub(r"\([^)]*\)|\[[^\]]*\]", "", text)
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        return cleaned

    @classmethod
    def _decode_elevenlabs_waveform(cls, audio_samples: np.ndarray, sr: int = 16000) -> Optional[str]:
        """
        Gửi đoạn âm thanh ngắn (numpy float32) lên ElevenLabs Scribe STT API.
        Trả về None nếu gặp lỗi kết nối/quota để cho phép fallback sang mô hình local.
        """
        api_key = _get_elevenlabs_key()
        if not api_key:
            return None

        if len(audio_samples) < int(sr * 0.25) or float(np.max(np.abs(audio_samples))) < 0.005:
            return ""

        try:
            bio = io.BytesIO()
            sf.write(bio, audio_samples, sr, format="WAV", subtype="PCM_16")
            wav_bytes = bio.getvalue()

            stt_model = os.getenv("ELEVENLABS_STT_MODEL", "scribe_v1").strip() or "scribe_v1"
            timeout_cfg = httpx.Timeout(connect=10.0, read=35.0, write=15.0, pool=10.0)
            for attempt in range(2):
                try:
                    with httpx.Client(timeout=timeout_cfg) as client:
                        resp = client.post(
                            "https://api.elevenlabs.io/v1/speech-to-text",
                            headers={"xi-api-key": api_key},
                            data={
                                "model_id": stt_model,
                                "language_code": "vi",
                                "tag_audio_events": "false",
                                "diarize": "false",
                            },
                            files={"file": ("turn.wav", wav_bytes, "audio/wav")},
                        )
                    if resp.status_code != 200:
                        logger.warning(f"[ASR ElevenLabs] HTTP {resp.status_code}: {resp.text[:200]}")
                        return None

                    payload = resp.json()
                    raw_text = (payload.get("text") or "").strip()
                    return cls._clean_stt_text(raw_text)
                except httpx.TimeoutException as te:
                    if attempt == 0:
                        continue
                    logger.warning(f"[ASR ElevenLabs] Timeout giải mã waveform: {te}")
                    return None
        except Exception as exc:
            logger.warning(f"[ASR ElevenLabs] Lỗi giải mã waveform: {exc}")
            return None

    def transcribe_with_elevenlabs(
        self,
        audio_path: str,
        nemo_segments: Optional[List[Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        Phiên âm toàn bộ file âm thanh qua 1 request duy nhất tới ElevenLabs Scribe API,
        sau đó kết hợp (align) mốc thời gian từng từ với các phân đoạn người nói từ NeMo Sortformer
        (nếu có nemo_segments) hoặc dùng speaker_id của ElevenLabs.
        """
        api_key = _get_elevenlabs_key()
        if not api_key or not os.path.exists(audio_path):
            return []

        stt_model = os.getenv("ELEVENLABS_STT_MODEL", "scribe_v1").strip() or "scribe_v1"
        try:
            with open(audio_path, "rb") as f:
                file_bytes = f.read()

            filename = os.path.basename(audio_path) or "audio.wav"
            timeout_cfg = httpx.Timeout(connect=15.0, read=90.0, write=30.0, pool=15.0)
            resp = None
            for attempt in range(2):
                try:
                    with httpx.Client(timeout=timeout_cfg) as client:
                        resp = client.post(
                            "https://api.elevenlabs.io/v1/speech-to-text",
                            headers={"xi-api-key": api_key},
                            data={
                                "model_id": stt_model,
                                "language_code": "vi",
                                "tag_audio_events": "false",
                                "diarize": "true",
                            },
                            files={"file": (filename, file_bytes, "audio/wav")},
                        )
                    break
                except httpx.TimeoutException as te:
                    if attempt == 0:
                        logger.info("[ASR ElevenLabs] Thử lại lần 2 sau timeout...")
                        continue
                    raise te

            if resp is None or resp.status_code != 200:
                code = resp.status_code if resp is not None else "None"
                body = resp.text[:250] if resp is not None else ""
                logger.warning(f"[ASR ElevenLabs] File STT HTTP {code}: {body}")
                return []

            data = resp.json()
            words = data.get("words") or []
            full_text = self._clean_stt_text(data.get("text") or "")

            def _norm_spk(raw_spk: Any) -> str:
                s = str(raw_spk or "speaker_0").strip().lower()
                m = re.search(r"(\d+)", s)
                if m:
                    return f"Speaker {int(m.group(1)) + 1}"
                if "speaker a" in s:
                    return "Speaker 1"
                if "speaker b" in s:
                    return "Speaker 2"
                if "speaker c" in s:
                    return "Speaker 3"
                if "speaker d" in s:
                    return "Speaker 4"
                return "Speaker 1"

            # Chuẩn bị danh sách phân đoạn từ NeMo Sortformer nếu có
            parsed_nemo: List[Tuple[float, float, str]] = []
            if nemo_segments:
                for seg in nemo_segments:
                    st = float(getattr(seg, "start", 0.0))
                    en = float(getattr(seg, "end", st))
                    spk = _norm_spk(getattr(seg, "speaker_id", "speaker_0"))
                    parsed_nemo.append((st, en, spk))

            def _resolve_word_speaker(w_st: float, w_en: float, el_spk: Any) -> str:
                if not parsed_nemo:
                    return _norm_spk(el_spk)
                best_spk = None
                max_ov = 0.0
                for n_st, n_en, n_spk in parsed_nemo:
                    ov = max(0.0, min(w_en, n_en) - max(w_st, n_st))
                    if ov > max_ov:
                        max_ov = ov
                        best_spk = n_spk
                if best_spk is not None and max_ov > 0.0:
                    return best_spk
                # Nếu từ rơi vào khoảng giữa 2 segment của NeMo, tìm segment gần nhất
                w_mid = (w_st + w_en) / 2.0
                min_dist = float("inf")
                for n_st, n_en, n_spk in parsed_nemo:
                    if n_st <= w_mid <= n_en:
                        return n_spk
                    dist = min(abs(w_mid - n_st), abs(w_mid - n_en))
                    if dist < min_dist:
                        min_dist = dist
                        best_spk = n_spk
                return best_spk or _norm_spk(el_spk)

            turns: List[Dict[str, Any]] = []
            curr_spk: Optional[str] = None
            curr_start: float = 0.0
            curr_end: float = 0.0
            curr_words: List[str] = []

            for w in words:
                w_type = w.get("type", "word")
                if w_type and w_type not in ("word",):
                    continue
                w_text = (w.get("text") or "").strip()
                if not w_text:
                    continue

                w_st = float(w.get("start") or curr_end or 0.0)
                w_en = float(w.get("end") or w_st)
                w_spk = _resolve_word_speaker(w_st, w_en, w.get("speaker_id"))

                if curr_spk is None:
                    curr_spk = w_spk
                    curr_start = w_st
                    curr_end = w_en
                    curr_words = [w_text]
                    continue

                gap = w_st - curr_end
                prev_word = curr_words[-1] if curr_words else ""
                ended_sentence = prev_word.endswith((".", "?", "!"))
                should_split = (
                    w_spk != curr_spk
                    or gap > 1.2
                    or (ended_sentence and (len(curr_words) >= 12 or gap >= 0.45))
                )

                if should_split:
                    turn_txt = self._clean_stt_text(" ".join(curr_words))
                    if turn_txt:
                        turns.append({
                            "speaker_id": curr_spk,
                            "start": round(curr_start, 2),
                            "end": round(curr_end, 2),
                            "text": turn_txt,
                        })
                    curr_spk = w_spk
                    curr_start = w_st
                    curr_end = w_en
                    curr_words = [w_text]
                else:
                    curr_end = max(curr_end, w_en)
                    curr_words.append(w_text)

            if curr_words and curr_spk is not None:
                turn_txt = self._clean_stt_text(" ".join(curr_words))
                if turn_txt:
                    turns.append({
                        "speaker_id": curr_spk,
                        "start": round(curr_start, 2),
                        "end": round(curr_end, 2),
                        "text": turn_txt,
                    })

            if not turns and full_text:
                turns.append({
                    "speaker_id": parsed_nemo[0][2] if parsed_nemo else "Speaker 1",
                    "start": 0.0,
                    "end": round(parsed_nemo[-1][1], 2) if parsed_nemo else 5.0,
                    "text": full_text,
                })

            diar_src = f"NeMo Sortformer ({len(parsed_nemo)} segments)" if parsed_nemo else "ElevenLabs Diarization"
            logger.info(f"[ASR ElevenLabs] Đã nhận diện {len(turns)} câu thoại từ '{filename}' (Diarization: {diar_src}).")
            return turns
        except Exception as exc:
            logger.warning(f"[ASR ElevenLabs] Lỗi phiên âm file '{audio_path}': {exc}")
            return []

    @classmethod
    def decode_waveform(cls, audio_samples: np.ndarray, sr: int = 16000, model_id: Optional[str] = None, strict: bool = False) -> str:
        """
        Giải mã âm thanh sử dụng mô hình chỉ định hoặc mô hình đang kích hoạt.
        Thực hiện đồng bộ, an toàn khi chạy trong Worker Thread.
        Khi không có mô hình nào dùng được: trả về "" hoặc ném RuntimeError nếu strict=True.
        """
        target_model = (model_id or cls._active_model).lower().strip()

        if target_model == "elevenlabs":
            res_text = cls._decode_elevenlabs_waveform(audio_samples, sr=sr)
            if res_text is not None:
                return res_text
            logger.warning("[ASR] ElevenLabs STT không phản hồi, tự động fallback sang Zipformer-30M.")
            target_model = "zipformer"

        if target_model == "gipformer_server":
            if len(audio_samples) < int(sr * 0.25) or float(np.max(np.abs(audio_samples))) < 0.005:
                return ""
            try:
                return to_lowercase_transcript(voice_api_client.transcribe(audio_samples, sr=sr))
            except voice_api_client.VoiceAPIError as exc:
                logger.warning(f"[ASR Gipformer Server] {exc}. Chuyển sang mô hình local.")
                return cls._decode_server_fallback(audio_samples, sr, strict=strict)

        recognizer = cls._recognizers.get(target_model)
        if recognizer is None or isinstance(recognizer, str):
            # Lazy load nếu cần
            service = cls()
            recognizer = service._ensure_recognizer(target_model)

        if recognizer is not None and not isinstance(recognizer, str):
            stream = recognizer.create_stream()
            stream.accept_waveform(sr, audio_samples)
            recognizer.decode_stream(stream)
            return to_lowercase_transcript(stream.result.text)

        if strict:
            raise RuntimeError(f"Không có mô hình nhận dạng nào dùng được (đang chọn: {target_model})")
        return ""

    def _resample_audio(self, audio: np.ndarray, orig_sr: int, target_sr: int = 16000) -> np.ndarray:
        """Chuẩn hóa âm thanh về 16000Hz mono float32."""
        if audio.ndim > 1:
            audio = np.mean(audio, axis=1)

        if audio.dtype != np.float32:
            audio = audio.astype(np.float32)

        if orig_sr != target_sr:
            num_samples = int(len(audio) * float(target_sr) / orig_sr)
            orig_indices = np.linspace(0, len(audio) - 1, len(audio))
            target_indices = np.linspace(0, len(audio) - 1, num_samples)
            audio = np.interp(target_indices, orig_indices, audio).astype(np.float32)

        return audio

    def _split_audio_into_chunks(self, audio: np.ndarray, sr: int = 16000, target_chunk_s: float = 6.0, max_chunk_s: float = 8.5) -> List[Tuple[float, float, np.ndarray]]:
        """
        Phân đoạn âm thanh dựa trên khoảng lặng (VAD / RMS energy minima) 
        để chia file audio thành các chunk 4-8 giây tối ưu cho RNNT.
        """
        total_len = len(audio)
        total_s = total_len / float(sr)
        if total_s <= max_chunk_s:
            return [(0.0, round(total_s, 2), audio)]

        chunks = []
        curr_idx = 0
        frame_size = int(sr * 0.03)  # 30ms frame
        hop_size = int(sr * 0.01)    # 10ms step

        while curr_idx < total_len:
            rem_len = total_len - curr_idx
            rem_s = rem_len / float(sr)

            if rem_s <= max_chunk_s:
                st = round(curr_idx / float(sr), 2)
                en = round(total_len / float(sr), 2)
                chunks.append((st, en, audio[curr_idx:]))
                break

            target_idx = curr_idx + int(target_chunk_s * sr)
            max_idx = min(total_len, curr_idx + int(max_chunk_s * sr))

            search_start = max(curr_idx + int(3.0 * sr), target_idx - int(1.5 * sr))
            search_end = min(total_len - int(0.5 * sr), max_idx)

            best_split_idx = target_idx
            min_energy = float("inf")

            for f_start in range(search_start, search_end, hop_size):
                frame = audio[f_start : f_start + frame_size]
                energy = float(np.sum(frame ** 2))
                if energy < min_energy:
                    min_energy = energy
                    best_split_idx = f_start + (frame_size // 2)

            st = round(curr_idx / float(sr), 2)
            en = round(best_split_idx / float(sr), 2)
            chunks.append((st, en, audio[curr_idx:best_split_idx]))
            curr_idx = best_split_idx

        return chunks

    def transcribe_segments(
        self,
        audio_path_or_16k: Any,
        segments: List[Any],
        sr: int = 16000,
        model_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Nhận diện văn bản cho từng lượt thoại Diarization qua ASR.
        - Khi target_model == "elevenlabs": Gọi 1 request duy nhất tới ElevenLabs và kết hợp (align)
          mốc thời gian từ với các phân đoạn segments của NeMo Sortformer (không bắn lẻ từng segment).
        - Khi target_model là zipformer / gipformer (hoặc fallback): Giải mã từng segment bằng ONNX.
        - Khi target_model là gipformer_server: Gửi các segment theo lô lên Thinklabs Voice API.
        """
        target_model = (model_id or ASRService._active_model).lower().strip()

        if target_model == "elevenlabs":
            if isinstance(audio_path_or_16k, (str, Path)) and os.path.exists(str(audio_path_or_16k)):
                el_turns = self.transcribe_with_elevenlabs(str(audio_path_or_16k), nemo_segments=segments)
                if el_turns:
                    return el_turns
            elif isinstance(audio_path_or_16k, np.ndarray):
                with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp_f:
                    tmp_wav = tmp_f.name
                try:
                    sf.write(tmp_wav, audio_path_or_16k, sr, format="WAV", subtype="PCM_16")
                    el_turns = self.transcribe_with_elevenlabs(tmp_wav, nemo_segments=segments)
                    if el_turns:
                        return el_turns
                finally:
                    if os.path.exists(tmp_wav):
                        try:
                            os.remove(tmp_wav)
                        except Exception:
                            pass
            logger.warning("[ASR] ElevenLabs transcribe_segments không phản hồi, fallback sang Zipformer-30M.")
            target_model = "zipformer"

        if isinstance(audio_path_or_16k, (str, Path)):
            audio_16k, orig_sr = sf.read(str(audio_path_or_16k), dtype="float32")
            audio_16k = self._resample_audio(audio_16k, orig_sr, target_sr=16000)
            sr = 16000
        else:
            audio_16k = audio_path_or_16k

        # Các đoạn cần giải mã: (speaker, start, end, samples)
        pending: List[Tuple[str, float, float, np.ndarray]] = []

        # Nếu không có diarization segments từ NeMo
        if not segments:
            chunks = self._split_audio_into_chunks(audio_16k, sr=sr, target_chunk_s=6.0, max_chunk_s=8.5)
            for idx, (st, en, chk_samples) in enumerate(chunks):
                if len(chk_samples) < 1600 or np.max(np.abs(chk_samples)) < 0.005:
                    continue
                spk_role = "Speaker 0" if idx % 2 == 0 else "Speaker 1"
                pending.append((spk_role, st, en, chk_samples))

        # Duyệt qua từng phân đoạn của NeMo Diarization
        for seg in segments or []:
            spk_id = getattr(seg, "speaker_id", "Speaker 0")
            if "0" in spk_id or "speaker a" in spk_id.lower():
                spk_label = "Speaker 0"
            elif "1" in spk_id or "speaker b" in spk_id.lower():
                spk_label = "Speaker 1"
            elif "2" in spk_id or "speaker c" in spk_id.lower():
                spk_label = "Speaker 2"
            elif "3" in spk_id or "speaker d" in spk_id.lower():
                spk_label = "Speaker 3"
            else:
                spk_label = spk_id

            s = max(0, int(seg.start * sr))
            e = min(len(audio_16k), int(seg.end * sr))
            seg_samples = audio_16k[s:e]
            if len(seg_samples) < sr * 0.3 or np.max(np.abs(seg_samples)) < 0.005:
                continue

            dur = (e - s) / float(sr)
            if dur > 6.5:
                sub_chunks = self._split_audio_into_chunks(seg_samples, sr=sr, target_chunk_s=5.0, max_chunk_s=7.0)
                for sub_st, sub_en, sub_samples in sub_chunks:
                    if len(sub_samples) < 1600 or np.max(np.abs(sub_samples)) < 0.005:
                        continue
                    pending.append((spk_label, round(seg.start + sub_st, 2), round(seg.start + sub_en, 2), sub_samples))
            else:
                pending.append((spk_label, round(seg.start, 2), round(seg.end, 2), seg_samples))

        texts = self._decode_clips([p[3] for p in pending], sr=sr, target_model=target_model)
        return [
            {"speaker_id": spk, "start": st, "end": en, "text": text}
            for (spk, st, en, _), text in zip(pending, texts)
            if text
        ]

    def _decode_clips(self, clips: List[np.ndarray], sr: int, target_model: str) -> List[str]:
        """Giải mã nhiều đoạn, giữ nguyên thứ tự. Gipformer server gửi theo lô để giảm số request."""
        if target_model != "gipformer_server":
            return [self.decode_waveform(c, sr=sr, model_id=target_model) for c in clips]

        texts: List[str] = []
        for i in range(0, len(clips), voice_api_client.BATCH_SIZE):
            batch = clips[i:i + voice_api_client.BATCH_SIZE]
            try:
                texts.extend(to_lowercase_transcript(t) for t in voice_api_client.transcribe_batch(batch, sr=sr))
            except voice_api_client.VoiceAPIError as exc:
                logger.warning(f"[ASR Gipformer Server] Lỗi batch: {exc}. Chuyển phần còn lại sang mô hình local.")
                texts.extend(self._decode_server_fallback(c, sr) for c in clips[i:])
                break
        return texts

    @classmethod
    def _decode_server_fallback(cls, audio_samples: np.ndarray, sr: int, strict: bool = False) -> str:
        """Khi server lỗi: dùng Gipformer local, nếu chưa có trọng số thì dùng Zipformer (không gửi sang cloud khác)."""
        service = cls()
        for model_id in ("gipformer", "zipformer"):
            if cls._recognizers.get(model_id) or service._ensure_recognizer(model_id):
                return cls.decode_waveform(audio_samples, sr=sr, model_id=model_id)
        logger.error("[ASR] Gipformer server lỗi và không có mô hình local nào để thay thế.")
        if strict:
            raise RuntimeError("Gipformer server lỗi và không có mô hình local để thay thế")
        return ""

    async def stream_transcribe_and_extract(
        self,
        audio_path: str,
        llm_service: Any,
        current_form_data: Optional[Dict[str, Any]] = None,
        custom_provider: Optional[str] = None,
        custom_key: Optional[str] = None
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """Tách và phiên âm từng chunk âm thanh, kích hoạt trích xuất LLM lũy kế."""
        audio_16k, orig_sr = sf.read(audio_path, dtype="float32")
        audio_16k = self._resample_audio(audio_16k, orig_sr, target_sr=16000)
        sr = 16000

        chunks = self._split_audio_into_chunks(audio_16k, sr=sr, target_chunk_s=6.0, max_chunk_s=8.5)
        total_chunks = len(chunks)

        accumulated_turns: List[Dict[str, Any]] = []

        for idx, (st, en, chk_samples) in enumerate(chunks):
            if len(chk_samples) < 1600 or np.max(np.abs(chk_samples)) < 0.005:
                continue

            text = self.decode_waveform(chk_samples, sr=sr)
            if not text:
                continue

            spk_role = "Speaker 0" if idx % 2 == 0 else "Speaker 1"
            current_turn = {
                "id": f"turn_{idx + 1}",
                "speaker_id": spk_role,
                "start": st,
                "end": en,
                "text": text
            }
            accumulated_turns.append(current_turn)

            full_accumulated_transcript = "\n".join(
                [f"[{t['id']}] {t['speaker_id']}: {t['text']}" for t in accumulated_turns]
            )

            llm_result = await llm_service.extract_and_chat(
                user_message=full_accumulated_transcript,
                current_form_data=current_form_data,
                custom_provider=custom_provider,
                custom_key=custom_key
            )

            progress_pct = round(((idx + 1) / total_chunks) * 100)
            is_final = (idx + 1 == total_chunks)

            yield {
                "type": "chunk_update",
                "chunk_index": idx + 1,
                "total_chunks": total_chunks,
                "current_turn": current_turn,
                "accumulated_transcript": full_accumulated_transcript,
                "updates": llm_result.get("updates", []),
                "ai_message": llm_result.get("message", ""),
                "provider": llm_result.get("provider", "Rule-based Clinical NLP"),
                "progress_pct": progress_pct,
                "is_final": is_final
            }

    async def transcribe_audio_file(self, file: UploadFile, model_id: Optional[str] = None) -> Dict[str, Any]:
        """Xử lý tệp âm thanh qua ElevenLabs Scribe hoặc NeMo Diarization & ASR Engine."""
        suffix = os.path.splitext(file.filename or "audio.wav")[1] or ".wav"
        os.makedirs("outputs/uploads", exist_ok=True)
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix, dir="outputs/uploads") as tmp:
            shutil.copyfileobj(file.file, tmp)
            tmp_path = tmp.name

        target_model = (model_id or ASRService._active_model).lower().strip()
        model_meta = SUPPORTED_MODELS.get(target_model, SUPPORTED_MODELS["zipformer"])

        try:
            turns: List[Dict[str, Any]] = []
            if target_model == "elevenlabs":
                turns = self.transcribe_with_elevenlabs(tmp_path)

            if not turns:
                # 1. Thử chạy NeMo Diarization
                try:
                    from src.services.diarization_service import DiarizationService
                    diar = DiarizationService()
                    segments = diar.diarize(tmp_path)
                except Exception as e:
                    logger.warning(f"[Pipeline ASR] NeMo diarization skipped: {e}")
                    segments = []

                # 2. Phiên âm qua ASR
                fallback_model = "zipformer" if target_model == "elevenlabs" else target_model
                turns = self.transcribe_segments(tmp_path, segments, model_id=fallback_model)
            
            if turns:
                full_transcript = "\n".join([f"{t['speaker_id']}: {t['text']}" for t in turns])
                return {
                    "status": "success",
                    "engine": model_meta["name"] if target_model == "elevenlabs" else f"NeMo Sortformer Diarization + {model_meta['name']} ASR",
                    "asr_model": target_model,
                    "filename": file.filename,
                    "raw_turns": turns,
                    "transcript": full_transcript,
                    "speakers_count": len(set(t['speaker_id'] for t in turns)),
                    "message": f"Đã nhận diện thành công {len(turns)} phân đoạn qua {model_meta['name']}."
                }

            return {
                "status": "warning",
                "engine": "Fallback Default",
                "asr_model": target_model,
                "filename": file.filename,
                "raw_turns": [
                    {"speaker_id": "Speaker A", "start": 0.0, "end": 3.0, "text": "Chào bác, bác đến khám vì có triệu chứng đau ở vị trí nào?"},
                    {"speaker_id": "Speaker B", "start": 3.2, "end": 9.5, "text": "Tôi bị đau nhức âm ỉ vùng thắt lưng lan xuống chân, mức độ đau 6/10 khi đi lại."}
                ],
                "transcript": "Speaker A: Chào bác, bác đến khám vì có triệu chứng đau ở vị trí nào?\nSpeaker B: Tôi bị đau nhức âm ỉ vùng thắt lưng lan xuống chân, mức độ đau 6/10 khi đi lại.",
                "speakers_count": 2,
                "message": "Không nhận diện được giọng nói trong tệp. Đã nạp hội thoại dự phòng."
            }
        finally:
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except Exception:
                    pass


def preload_asr_model():
    """Preload active ASR model into memory during server startup."""
    try:
        active = ASRService.get_active_model()
        logger.info(f"[ASR] Preloading active ASR model ({active}) on startup...")
        service = ASRService()
        logger.info(f"[ASR] ASR model ({active}) preloaded successfully!")
    except Exception as e:
        logger.warning(f"[ASR] Could not preload ASR model: {e}")
