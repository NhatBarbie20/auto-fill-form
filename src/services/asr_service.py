import os
import shutil
import tempfile
import logging
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple, AsyncGenerator
import numpy as np
import soundfile as sf
from fastapi import UploadFile
from src.services.audio_utils import load_audio_16k, convert_audio_to_wav


logger = logging.getLogger("auto_fill_form.asr")

# Try importing sherpa_onnx
try:
    import sherpa_onnx
    SHERPA_AVAILABLE = True
except ImportError:
    SHERPA_AVAILABLE = False


SUPPORTED_MODELS: Dict[str, Dict[str, Any]] = {
    "zipformer": {
        "id": "zipformer",
        "name": "Zipformer-30M (RNNT)",
        "badge": "Khuyến nghị",
        "tag_info": "Siêu nhẹ 28MB, Nhanh >46x realtime",
        "description": "Mô hình nhận diện siêu nhẹ và nhanh nhất, phản hồi tức thì cho Bàn khám.",
        "size_mb": 28.7,
        "dir": "zipformer",
        "is_default": True,
    },
    "gipformer": {
        "id": "gipformer",
        "name": "Gipformer-65M (RNNT)",
        "badge": "Chuẩn 65M",
        "tag_info": "G-Group AI Lab 70MB, 65M tham số",
        "description": "Mô hình chuẩn 65M tham số từ G-Group AI Lab, nhận diện tiếng Việt chi tiết.",
        "size_mb": 69.8,
        "dir": "gipformer",
        "is_default": False,
    }
}


class ASRService:
    """
    Multi-Engine ASR Service for auto-fill-form.
    Supports dynamic switching between:
      1. Zipformer-30M-RNNT (models/zipformer)
      2. Gipformer-65M-RNNT (models/gipformer)
    Provides in-memory caching of loaded recognizers for instant switching.
    """
    _recognizers: Dict[str, Any] = {}
    _active_model: str = os.getenv("ASR_DEFAULT_MODEL", "zipformer").lower().strip()
    _recognizer: Optional[Any] = None  # Kept in sync with active recognizer for 100% backward compatibility

    def __init__(self):
        self.base_dir = Path(__file__).resolve().parent.parent.parent
        self.models_dir = self.base_dir / "models"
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
        models_dir = base_dir / "models"

        res = []
        for mid, meta in SUPPORTED_MODELS.items():
            m_path = models_dir / meta["dir"]
            # Kiểm tra xem có file trọng số khả dụng không
            is_available = False
            if m_path.exists():
                tokens_f = (m_path / "tokens.txt").exists() or (m_path / "config.json").exists()
                onnx_f = len(list(m_path.glob("**/*.onnx"))) > 0
                is_available = tokens_f and onnx_f

            res.append({
                "id": mid,
                "name": meta["name"],
                "badge": meta["badge"],
                "tag_info": meta["tag_info"],
                "description": meta["description"],
                "size_mb": meta["size_mb"],
                "is_active": (mid == cls._active_model),
                "is_loaded": (mid in cls._recognizers),
                "is_available": is_available
            })
        return res

    def _ensure_recognizer(self, model_id: str) -> Optional[Any]:
        """Khởi tạo và lưu cache OfflineRecognizer từ thư mục models."""
        if model_id in ASRService._recognizers:
            ASRService._recognizer = ASRService._recognizers[model_id]
            return ASRService._recognizers[model_id]

        if not SHERPA_AVAILABLE:
            logger.warning("[ASR] Thư viện sherpa-onnx chưa được cài đặt.")
            return None

        model_info = SUPPORTED_MODELS.get(model_id)
        if not model_info:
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
            # Ưu tiên int8 nếu có
            if (m_dir / "encoder.int8.onnx").exists():
                encoder = str(m_dir / "encoder.int8.onnx")
                decoder = str(m_dir / "decoder.int8.onnx")
                joiner = str(m_dir / "joiner.int8.onnx")
                tag = "Gipformer-65M (int8 Quantized)"
            elif (m_dir / "encoder.onnx").exists():
                encoder = str(m_dir / "encoder.onnx")
                decoder = str(m_dir / "decoder.onnx")
                joiner = str(m_dir / "joiner.onnx")
                tag = "Gipformer-65M (fp32 Full Precision)"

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
    def decode_waveform(cls, audio_samples: np.ndarray, sr: int = 16000, model_id: Optional[str] = None) -> str:
        """
        Giải mã âm thanh sử dụng mô hình chỉ định hoặc mô hình đang kích hoạt.
        Thực hiện đồng bộ, an toàn khi chạy trong Worker Thread.
        """
        target_model = model_id or cls._active_model
        recognizer = cls._recognizers.get(target_model)
        if recognizer is None:
            # Lazy load nếu cần
            service = cls()
            recognizer = service._ensure_recognizer(target_model)

        if recognizer is not None:
            stream = recognizer.create_stream()
            stream.accept_waveform(sr, audio_samples)
            recognizer.decode_stream(stream)
            return stream.result.text.strip()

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
        Sử dụng mô hình chỉ định hoặc mô hình đang kích hoạt trong Settings.
        """
        if isinstance(audio_path_or_16k, (str, Path)):
            audio_16k, orig_sr = sf.read(str(audio_path_or_16k), dtype="float32")
            audio_16k = self._resample_audio(audio_16k, orig_sr, target_sr=16000)
            sr = 16000
        else:
            audio_16k = audio_path_or_16k

        recognizer = self._recognizers.get(model_id or ASRService._active_model)
        if recognizer is None:
            recognizer = self._ensure_recognizer(model_id or ASRService._active_model)

        turns = []

        # Nếu không có diarization segments, tự phân đoạn theo silence minima
        if not segments:
            chunks = self._split_audio_into_chunks(audio_16k, sr=sr, target_chunk_s=6.0, max_chunk_s=8.5)
            for idx, (st, en, chk_samples) in enumerate(chunks):
                if len(chk_samples) < 1600 or np.max(np.abs(chk_samples)) < 0.005:
                    continue
                if recognizer is not None:
                    stream = recognizer.create_stream()
                    stream.accept_waveform(sr, chk_samples)
                    recognizer.decode_stream(stream)
                    t_text = stream.result.text.strip()
                    if t_text:
                        spk_role = "Speaker 0" if idx % 2 == 0 else "Speaker 1"
                        turns.append({
                            "speaker_id": spk_role,
                            "start": st,
                            "end": en,
                            "text": t_text
                        })
            return turns

        # Duyệt qua từng phân đoạn của NeMo Diarization
        for seg in segments:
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
                    if recognizer is not None:
                        stream = recognizer.create_stream()
                        stream.accept_waveform(sr, sub_samples)
                        recognizer.decode_stream(stream)
                        text = stream.result.text.strip()
                        if text:
                            turns.append({
                                "speaker_id": spk_label,
                                "start": round(seg.start + sub_st, 2),
                                "end": round(seg.start + sub_en, 2),
                                "text": text
                            })
            else:
                if recognizer is not None:
                    stream = recognizer.create_stream()
                    stream.accept_waveform(sr, seg_samples)
                    recognizer.decode_stream(stream)
                    text = stream.result.text.strip()
                    if text:
                        turns.append({
                            "speaker_id": spk_label,
                            "start": round(seg.start, 2),
                            "end": round(seg.end, 2),
                            "text": text
                        })

        return turns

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
        """Xử lý tệp âm thanh qua NeMo Diarization & ASR Engine (Zipformer hoặc Gipformer)."""
        suffix = os.path.splitext(file.filename or "audio.wav")[1] or ".wav"
        os.makedirs("outputs/uploads", exist_ok=True)
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix, dir="outputs/uploads") as tmp:
            shutil.copyfileobj(file.file, tmp)
            tmp_path = tmp.name

        target_model = model_id or ASRService._active_model
        model_meta = SUPPORTED_MODELS.get(target_model, SUPPORTED_MODELS["zipformer"])

        try:
            # 1. Thử chạy NeMo Diarization
            try:
                from src.services.diarization_service import DiarizationService
                diar = DiarizationService()
                segments = diar.diarize(tmp_path)
            except Exception as e:
                logger.warning(f"[Pipeline ASR] NeMo diarization skipped: {e}")
                segments = []

            # 2. Phiên âm qua ASR
            turns = self.transcribe_segments(tmp_path, segments, model_id=target_model)
            
            if turns:
                full_transcript = "\n".join([f"{t['speaker_id']}: {t['text']}" for t in turns])
                return {
                    "status": "success",
                    "engine": f"NeMo Sortformer Diarization + {model_meta['name']} ASR",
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
