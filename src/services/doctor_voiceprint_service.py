import os
import json
import logging
from pathlib import Path
from typing import Dict, Any, Optional, Tuple
import numpy as np
import soundfile as sf
import torch
import torchaudio

logger = logging.getLogger("auto_fill_form.voiceprint")

BASE_DIR = Path(__file__).resolve().parent.parent.parent
OUTPUTS_DIR = BASE_DIR / "outputs"
VOICEPRINT_FILE = OUTPUTS_DIR / "doctor_voiceprint.json"


class DoctorVoiceprintService:
    """
    Chế độ 1: Acoustic Voiceprint Enrollment & Matching.
    Nhận diện Bác sĩ dựa trên đặc trưng sóng âm sinh học (Voiceprint Embedding)
    từ file âm thanh mẫu do Bác sĩ tải lên hoặc ghi âm trước.
    """

    def __init__(self):
        OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
        self.cached_profile: Optional[Dict[str, Any]] = None
        self._load_cached_profile()

    def _load_cached_profile(self):
        if VOICEPRINT_FILE.exists():
            try:
                with open(VOICEPRINT_FILE, "r", encoding="utf-8") as f:
                    self.cached_profile = json.load(f)
                logger.info(f"[Voiceprint] Đã nạp profile Bác sĩ: {self.cached_profile.get('doctor_name')}")
            except Exception as e:
                logger.warning(f"[Voiceprint] Không thể đọc profile cũ: {e}")
                self.cached_profile = None

    def extract_voiceprint(self, audio_data: np.ndarray, sr: int = 16000) -> np.ndarray:
        """
        Trích xuất vector đặc trưng âm học chuẩn hóa (128-dim Acoustic Voiceprint).
        Bao gồm: 40-dim MFCCs + Delta + Delta-Delta + Spectral Statistics (Mean, Std).
        """
        if audio_data.ndim > 1:
            audio_data = np.mean(audio_data, axis=1)

        # Đảm bảo kiểu float32
        if audio_data.dtype != np.float32:
            audio_data = audio_data.astype(np.float32)

        # Chuẩn hóa biên độ
        max_val = np.max(np.abs(audio_data))
        if max_val > 1e-4:
            audio_data = audio_data / max_val

        waveform = torch.from_numpy(audio_data).unsqueeze(0)  # (1, T)

        # Trích xuất 40-dim MFCCs
        mfcc_transform = torchaudio.transforms.MFCC(
            sample_rate=sr,
            n_mfcc=40,
            melkwargs={
                "n_fft": 512,
                "n_mels": 80,
                "hop_length": 160,
                "mel_scale": "htk",
            }
        )

        with torch.no_grad():
            mfcc = mfcc_transform(waveform)  # (1, 40, frames)
            delta = torchaudio.functional.compute_deltas(mfcc)
            delta2 = torchaudio.functional.compute_deltas(delta)

            # Tính thống kê Mean và Std qua các frames
            mfcc_mean = torch.mean(mfcc, dim=-1).squeeze(0).numpy()
            mfcc_std = torch.std(mfcc, dim=-1).squeeze(0).numpy()
            delta_mean = torch.mean(delta, dim=-1).squeeze(0).numpy()
            delta2_mean = torch.mean(delta2, dim=-1).squeeze(0).numpy()

        # Ghép thành vector đặc trưng âm học
        feature_vec = np.concatenate([
            mfcc_mean[:32],
            mfcc_std[:32],
            delta_mean[:32],
            delta2_mean[:32]
        ])  # 128-dim vector

        # L2 Normalization
        norm = np.linalg.norm(feature_vec)
        if norm > 1e-6:
            feature_vec = feature_vec / norm

        return feature_vec.astype(np.float32)

    def cosine_similarity(self, v1: np.ndarray, v2: np.ndarray) -> float:
        """Tính độ tương đồng Cosine giữa 2 vector âm học (-1.0 đến +1.0)."""
        norm1 = np.linalg.norm(v1)
        norm2 = np.linalg.norm(v2)
        if norm1 < 1e-6 or norm2 < 1e-6:
            return 0.0
        return float(np.dot(v1, v2) / (norm1 * norm2))

    def enroll_doctor_audio(
        self,
        audio_path_or_bytes: Any,
        doctor_name: str = "BS. Nguyễn Minh Tuấn",
        sample_rate: int = 16000
    ) -> Dict[str, Any]:
        """
        Đăng ký giọng Bác sĩ từ file tải lên hoặc byte array.
        """
        if isinstance(audio_path_or_bytes, (str, Path)):
            audio_data, sr = sf.read(str(audio_path_or_bytes), dtype="float32")
        elif isinstance(audio_path_or_bytes, bytes):
            import io
            audio_data, sr = sf.read(io.BytesIO(audio_path_or_bytes), dtype="float32")
        elif isinstance(audio_path_or_bytes, np.ndarray):
            audio_data = audio_path_or_bytes
            sr = sample_rate
        else:
            raise ValueError("Định dạng âm thanh không hợp lệ.")

        # Resample về 16000 nếu cần
        if sr != 16000:
            from src.services.audio_utils import load_audio_16k
            # Fallback đơn giản với numpy
            target_len = int(len(audio_data) * 16000 / sr)
            orig_idx = np.linspace(0, len(audio_data) - 1, len(audio_data))
            new_idx = np.linspace(0, len(audio_data) - 1, target_len)
            audio_data = np.interp(new_idx, orig_idx, audio_data).astype(np.float32)
            sr = 16000

        duration_sec = round(len(audio_data) / sr, 2)
        if duration_sec < 1.0:
            raise ValueError(f"Tệp âm thanh quá ngắn ({duration_sec}s). Vui lòng cung cấp ít nhất 2-5 giây.")

        vector = self.extract_voiceprint(audio_data, sr=16000)

        profile = {
            "doctor_name": doctor_name,
            "duration_sec": duration_sec,
            "embedding": vector.tolist(),
            "sample_rate": 16000,
            "enrolled_at": str(np.datetime64("now"))
        }

        # Lưu vào đĩa
        with open(VOICEPRINT_FILE, "w", encoding="utf-8") as f:
            json.dump(profile, f, ensure_ascii=False, indent=2)

        self.cached_profile = profile
        logger.info(f"[Voiceprint] Đã đăng ký thành công hồ sơ âm thanh cho {doctor_name} ({duration_sec}s)")

        return {
            "status": "success",
            "doctor_name": doctor_name,
            "duration_sec": duration_sec,
            "message": f"Đã lưu mẫu giọng Bác sĩ thành công ({duration_sec}s). Sẵn sàng nhận diện trong Pipeline!"
        }

    def is_doctor_enrolled(self) -> bool:
        return self.cached_profile is not None and "embedding" in self.cached_profile

    def get_enrolled_profile(self) -> Optional[Dict[str, Any]]:
        return self.cached_profile

    def identify_speaker_roles(
        self,
        speaker_samples: Dict[str, np.ndarray],
        threshold: float = 0.65
    ) -> Dict[str, Any]:
        """
        Chế độ 1: So khớp các speaker phát hiện được với profile Bác sĩ đã lưu.
        Áp dụng thuật toán Relative Cosine Winner-Take-All:
        Người có độ tương đồng cao nhất với vector Bác sĩ sẽ được gán là Bác sĩ.
        """
        if not self.is_doctor_enrolled():
            # Nếu chưa có profile Bác sĩ, fallback theo thứ tự xuất hiện
            spk_list = list(speaker_samples.keys())
            mapping = {}
            for i, spk in enumerate(spk_list):
                mapping[spk] = "Bác sĩ" if i == 0 else "Bệnh nhân"
            return {
                "status": "warning",
                "reason": "no_enrolled_doctor",
                "speaker_mapping": mapping,
                "scores": {}
            }

        doc_vec = np.array(self.cached_profile["embedding"], dtype=np.float32)
        scores: Dict[str, float] = {}

        for spk_id, audio in speaker_samples.items():
            if audio is None or len(audio) < 1600:  # Ít hơn 0.1s
                scores[spk_id] = 0.0
                continue
            vec = self.extract_voiceprint(audio, sr=16000)
            sim = self.cosine_similarity(vec, doc_vec)
            scores[spk_id] = round(sim, 4)

        if not scores:
            return {"status": "error", "speaker_mapping": {}, "scores": {}}

        # Tìm speaker có điểm tương đồng cao nhất với Bác sĩ
        best_spk = max(scores, key=scores.get)
        best_score = scores[best_spk]

        speaker_mapping = {}
        for spk in scores:
            if spk == best_spk and best_score >= threshold:
                speaker_mapping[spk] = "Bác sĩ"
            elif spk == best_spk and len(scores) == 1:
                # Chỉ có 1 người nói
                speaker_mapping[spk] = "Bác sĩ" if best_score >= 0.50 else "Bệnh nhân"
            else:
                speaker_mapping[spk] = "Bệnh nhân"

        return {
            "status": "success",
            "doctor_speaker": best_spk,
            "best_score": best_score,
            "scores": scores,
            "speaker_mapping": speaker_mapping
        }


# Singleton instance
doctor_voiceprint_service = DoctorVoiceprintService()
