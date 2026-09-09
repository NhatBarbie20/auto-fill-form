from __future__ import annotations

import os
import tempfile
import logging
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import numpy as np
import soundfile as sf

logger = logging.getLogger("auto_fill_form.diarization")

BASE_DIR = Path(__file__).resolve().parent.parent.parent
_DEFAULT_MODEL_PATH = str(BASE_DIR / "models" / "diarization" / "diar_streaming_sortformer_4spk-v2.nemo")

_PRESET = dict(
    chunk_len=340,
    chunk_right_context=40,
    fifo_len=40,
    spkcache_update_period=300,
    spkcache_len=188,
)


@dataclass
class DiarSegment:
    start: float
    end: float
    speaker_id: str


@lru_cache(maxsize=1)
def _load_diar_model(model_path: str, device_config: str = "auto"):
    from nemo.collections.asr.models import SortformerEncLabelModel
    import torch

    if device_config == "auto":
        device = "cuda" if torch.cuda.is_available() else "cpu"
        logger.info("[Diarization] Auto-selected device: %s", device)
    elif device_config == "cuda":
        if not torch.cuda.is_available():
            logger.warning("[Diarization] CUDA not available, falling back to CPU")
            device = "cpu"
        else:
            device = "cuda"
    else:
        device = "cpu"

    if os.path.exists(model_path):
        logger.info(f"[Diarization] Loading NeMo Sortformer from {model_path} ({device})...")
        model = SortformerEncLabelModel.restore_from(
            restore_path=model_path,
            map_location=device,
            strict=False,
        )
    else:
        logger.info("[Diarization] Restoring pretrained nvidia/diar_streaming_sortformer_4spk-v2...")
        model = SortformerEncLabelModel.from_pretrained(
            "nvidia/diar_streaming_sortformer_4spk-v2"
        )

    sm = model.sortformer_modules
    sm.chunk_len = _PRESET["chunk_len"]
    sm.chunk_right_context = _PRESET["chunk_right_context"]
    sm.fifo_len = _PRESET["fifo_len"]
    sm.spkcache_update_period = _PRESET["spkcache_update_period"]
    sm.spkcache_len = _PRESET["spkcache_len"]
    sm._check_streaming_parameters()

    model.eval()
    logger.info("[Diarization] NeMo Sortformer model ready!")
    return model


def preload_diar_model(model_path: str = _DEFAULT_MODEL_PATH, device_config: str = "auto"):
    """Preload NeMo Sortformer model into memory during server startup."""
    try:
        logger.info("[Diarization] Preloading NeMo Sortformer diarization model on startup...")
        _load_diar_model(model_path, device_config)
        logger.info("[Diarization] NeMo Sortformer model preloaded successfully!")
    except Exception as e:
        logger.warning(f"[Diarization] Could not preload NeMo model: {e}")



def _parse_segment(seg) -> tuple[float, float, str]:
    if isinstance(seg, str):
        parts = seg.split()
        if parts[0] == "SPEAKER" and len(parts) >= 8:
            start = float(parts[3])
            duration = float(parts[4])
            end = start + duration
            speaker_id = parts[7]
            return start, end, speaker_id
        return float(parts[0]), float(parts[1]), parts[2]
    elif isinstance(seg, dict):
        start = float(seg.get("start", seg.get("begin", 0)))
        end = float(seg.get("end", 0))
        if "duration" in seg and end == 0:
            end = start + float(seg["duration"])
        spk = str(seg.get("speaker", seg.get("label", seg.get("speaker_id", "speaker_0"))))
        return start, end, spk
    else:
        return float(seg[0]), float(seg[1]), str(seg[2])


from src.services.audio_utils import convert_audio_to_wav


def _preprocess_audio(audio_path: str) -> str:
    """Convert audio to 16kHz mono WAV for NeMo Sortformer."""
    upload_dir = Path("outputs/uploads").resolve()
    upload_dir.mkdir(parents=True, exist_ok=True)
    stem = Path(audio_path).stem
    tmp_path = (upload_dir / f"prep_{stem}.wav").resolve()
    try:
        res = convert_audio_to_wav(audio_path, output_path=str(tmp_path), target_sr=16000)
        return str(Path(res).resolve()).replace("\\", "/")
    except Exception as e:
        logger.warning(f"[Diarization] Preprocess audio warning: {e}")
        return str(Path(audio_path).resolve()).replace("\\", "/")



class DiarizationService:
    def __init__(self, model_path: str | None = None):
        self._model_path = model_path or _DEFAULT_MODEL_PATH

    def diarize(self, audio_path: str) -> list[DiarSegment]:
        """Chạy Speaker Diarization bằng NeMo Sortformer trên file WAV. Trả về danh sách DiarSegment."""
        ready_path = _preprocess_audio(audio_path)

        try:
            model = _load_diar_model(self._model_path, "auto")
            results = model.diarize(audio=ready_path, batch_size=1)
            segments: list[DiarSegment] = []
            for seg in results[0]:
                try:
                    start, end, spk = _parse_segment(seg)
                    segments.append(DiarSegment(start=start, end=end, speaker_id=spk))
                except Exception:
                    continue
            return segments
        except Exception as e:
            logger.warning(f"[Diarization] NeMo diarize warning: {e}")
            return []
        finally:
            if os.path.exists(ready_path) and ready_path != audio_path:
                try:
                    os.remove(ready_path)
                except Exception:
                    pass


class StreamingSortformerSession:
    """
    Quản lý phiên Streaming Diarization với NVIDIA NeMo Sortformer.
    Duy trì Arrival-Order Speaker Cache (AOSC) và theo dõi các speaker theo thời gian thực.
    """
    def __init__(self, model_path: str | None = None):
        self._model_path = model_path or _DEFAULT_MODEL_PATH
        self.accumulated_audio: list[np.ndarray] = []
        self.total_samples = 0
        self.sample_rate = 16000
        self.speaker_history: list[dict] = []
        self._model = None
        self._init_model()

    def _init_model(self):
        try:
            self._model = _load_diar_model(self._model_path, "auto")
        except Exception as e:
            logger.warning(f"[StreamingSortformer] Không thể nạp mô hình: {e}")
            self._model = None

    def feed_audio(self, samples: np.ndarray):
        """Thêm các mẫu âm thanh 16kHz vào bộ đệm phiên."""
        if samples.ndim > 1:
            samples = np.mean(samples, axis=1)
        if samples.dtype != np.float32:
            samples = samples.astype(np.float32)

        self.accumulated_audio.append(samples)
        self.total_samples += len(samples)

    def identify_speaker_for_turn(self, turn_samples: np.ndarray, start_s: float, end_s: float) -> str:
        """
        Xác định Speaker ID (Speaker 0, Speaker 1...) cho câu thoại.
        Ưu tiên: Chạy mô hình học sâu NeMo Sortformer trên cửa sổ tích lũy hội thoại.
        Dự phòng (Fallback): Acoustic Voiceprint Prototype Clustering với ngưỡng tương đồng hiệu chỉnh.
        """
        if turn_samples.ndim > 1:
            turn_samples = np.mean(turn_samples, axis=1)
        if turn_samples.dtype != np.float32:
            turn_samples = turn_samples.astype(np.float32)

        self.accumulated_audio.append(turn_samples)
        self.total_samples += len(turn_samples)

        # 1. Chạy nhận diện bằng mô hình NeMo Sortformer trên sliding window
        if self._model is not None and len(turn_samples) >= 1600:
            try:
                import tempfile
                max_window_samples = self.sample_rate * 45  # 45 giây cửa sổ trượt
                accum_audio = np.concatenate(self.accumulated_audio)
                if len(accum_audio) > max_window_samples:
                    window_audio = accum_audio[-max_window_samples:]
                else:
                    window_audio = accum_audio

                with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
                    tmp_wav = f.name
                sf.write(tmp_wav, window_audio, self.sample_rate)

                results = self._model.diarize(audio=tmp_wav, batch_size=1)
                try:
                    os.remove(tmp_wav)
                except Exception:
                    pass

                # Khoảng thời gian của turn hiện tại trong window
                curr_turn_dur = len(turn_samples) / float(self.sample_rate)
                curr_turn_end_w = len(window_audio) / float(self.sample_rate)
                curr_turn_start_w = max(0.0, curr_turn_end_w - curr_turn_dur)

                best_spk = None
                max_overlap = 0.0

                for seg in results[0]:
                    s_st, s_en, spk = _parse_segment(seg)
                    overlap = max(0.0, min(curr_turn_end_w, s_en) - max(curr_turn_start_w, s_st))
                    if overlap > max_overlap:
                        max_overlap = overlap
                        best_spk = spk

                if best_spk and max_overlap > 0.15:
                    digits = ''.join([c for c in best_spk if c.isdigit()])
                    assigned = f"Speaker {digits}" if digits else f"Speaker {best_spk}"
                    logger.info(f"[REALTIME DIAR] [Sortformer] Gan cum '{assigned}' (overlap: {max_overlap:.2f}s)")
                    print(f"[REALTIME DIAR] [Sortformer] Gan cum '{assigned}' (overlap: {max_overlap:.2f}s)")
                    self.speaker_history.append({"start": start_s, "end": end_s, "speaker_id": assigned})
                    return assigned
            except Exception as exc:
                logger.warning(f"[StreamingSortformer] Sortformer diarize warning: {exc}")

        # 2. Fallback: Acoustic Voiceprint Prototype Clustering
        return self._identify_by_voiceprint(turn_samples, start_s, end_s)

    def _identify_by_voiceprint(self, turn_samples: np.ndarray, start_s: float, end_s: float) -> str:
        """Thuật toán dự phòng phân cụm theo vector âm học giọng nói."""
        try:
            from src.services.doctor_voiceprint_service import doctor_voiceprint_service
            emb = doctor_voiceprint_service.extract_voiceprint(turn_samples)

            if not hasattr(self, 'speaker_prototypes'):
                self.speaker_prototypes = {}

            if not self.speaker_prototypes:
                self.speaker_prototypes["Speaker 0"] = emb
                assigned = "Speaker 0"
                print(f"[REALTIME DIAR] [Voiceprint] Khoi tao cum dau tien -> Gan: 'Speaker 0'")
            else:
                best_spk = None
                best_sim = -1.0
                for spk_name, proto_emb in self.speaker_prototypes.items():
                    sim = doctor_voiceprint_service.cosine_similarity(emb, proto_emb)
                    if sim > best_sim:
                        best_sim = sim
                        best_spk = spk_name

                # Ngưỡng calibrated 0.90 cho môi trường cùng micro
                if best_sim >= 0.90:
                    assigned = best_spk
                    # Cập nhật trọng tâm cụm bằng running average
                    self.speaker_prototypes[assigned] = 0.8 * self.speaker_prototypes[assigned] + 0.2 * emb
                    norm = np.linalg.norm(self.speaker_prototypes[assigned])
                    if norm > 1e-6:
                        self.speaker_prototypes[assigned] /= norm
                    print(f"[REALTIME DIAR] [Voiceprint] Khop cum '{assigned}' (sim: {best_sim:.4f} >= 0.90)")
                else:
                    new_idx = len(self.speaker_prototypes)
                    assigned = f"Speaker {new_idx}"
                    self.speaker_prototypes[assigned] = emb
                    sim_msg = f"{best_sim:.4f}" if best_sim >= 0 else "N/A"
                    print(f"[REALTIME DIAR] [Voiceprint] Tao cum moi '{assigned}' (cao nhat {best_spk}: {sim_msg} < 0.90)")

            self.speaker_history.append({"start": start_s, "end": end_s, "speaker_id": assigned})
            return assigned
        except Exception as e:
            logger.warning(f"[StreamingSortformer] Loi voiceprint fallback: {e}")
            assigned = "Speaker 0" if not self.speaker_history else self.speaker_history[-1].get("speaker_id", "Speaker 0")
            print(f"[REALTIME DIAR] [Fallback] Gan: '{assigned}'")
            self.speaker_history.append({"start": start_s, "end": end_s, "speaker_id": assigned})
            return assigned

    def reset(self):
        """Làm mới phiên khi bắt đầu ca khám mới."""
        self.accumulated_audio.clear()
        self.total_samples = 0
        self.speaker_history.clear()
        if hasattr(self, 'speaker_prototypes'):
            self.speaker_prototypes.clear()


