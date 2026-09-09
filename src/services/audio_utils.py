import os
import shutil
import subprocess
import logging
from pathlib import Path
from typing import Optional, Tuple
import numpy as np
import soundfile as sf

logger = logging.getLogger("auto_fill_form.audio_utils")

def convert_audio_to_wav(
    input_path: str,
    output_path: Optional[str] = None,
    target_sr: int = 16000
) -> str:
    """
    Chuyển đổi bất kỳ định dạng âm thanh nào (.m4a, .mp3, .ogg, .aac, .flac, .wav, .webm, ...)
    thành file WAV 16kHz Mono 16-bit PCM tương thích hoàn toàn với NeMo Diarization & Sherpa ASR.
    """
    input_p = Path(input_path)
    if not input_p.exists():
        raise FileNotFoundError(f"Không tìm thấy file audio: {input_path}")

    if output_path is None:
        # Tạo file đầu ra cùng thư mục hoặc trong outputs/uploads
        stem = input_p.stem
        parent_dir = input_p.parent
        output_path = str(parent_dir / f"{stem}_16k.wav")

    out_p = Path(output_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)

    # 1. Thử dùng ffmpeg (nhanh, chuẩn và hỗ trợ mọi codec m4a, aac, mp3, ogg, webm...)
    ffmpeg_bin = shutil.which("ffmpeg")
    if ffmpeg_bin:
        cmd = [
            ffmpeg_bin,
            "-y",
            "-i", str(input_p),
            "-ar", str(target_sr),
            "-ac", "1",
            "-c:a", "pcm_s16le",
            str(out_p)
        ]
        try:
            res = subprocess.run(cmd, capture_output=True, text=True, check=False)
            if res.returncode == 0 and out_p.exists() and out_p.stat().st_size > 0:
                logger.info(f"[AudioUtils] Đã convert bằng FFmpeg thành công: {out_p}")
                return str(out_p)
            else:
                logger.warning(f"[AudioUtils] FFmpeg conversion failed: {res.stderr}")
        except Exception as e:
            logger.warning(f"[AudioUtils] Lỗi khi chạy ffmpeg: {e}")

    # 2. Thử dùng pydub làm fallback
    try:
        from pydub import AudioSegment
        sound = AudioSegment.from_file(str(input_p))
        sound = sound.set_frame_rate(target_sr).set_channels(1)
        sound.export(str(out_p), format="wav")
        if out_p.exists() and out_p.stat().st_size > 0:
            logger.info(f"[AudioUtils] Đã convert bằng pydub thành công: {out_p}")
            return str(out_p)
    except Exception as e:
        logger.warning(f"[AudioUtils] Pydub fallback thất bại: {e}")

    # 3. Thử dùng soundfile + numpy làm fallback cuối cùng (dành cho file wav/flac/ogg cơ bản)
    try:
        data, sr = sf.read(str(input_p), dtype="float32")
        if data.ndim > 1:
            data = np.mean(data, axis=1)
        if sr != target_sr:
            num_samples = int(len(data) * float(target_sr) / sr)
            indices = np.linspace(0, len(data) - 1, num_samples)
            data = np.interp(indices, np.arange(len(data)), data).astype(np.float32)
        sf.write(str(out_p), data, target_sr, subtype="PCM_16")
        logger.info(f"[AudioUtils] Đã convert bằng soundfile thành công: {out_p}")
        return str(out_p)
    except Exception as e:
        logger.error(f"[AudioUtils] Tất cả phương thức convert đều thất bại cho file {input_path}: {e}")
        # Trả về input_path nếu không thể convert
        return str(input_p)


def load_audio_16k(audio_path: str) -> Tuple[np.ndarray, int]:
    """
    Đọc dữ liệu âm thanh dưới dạng np.ndarray (float32) 16kHz mono.
    Tự động chuyển đổi nếu file là m4a/mp3 hoặc sample rate khác 16000.
    """
    try:
        data, sr = sf.read(audio_path, dtype="float32")
        if data.ndim > 1:
            data = np.mean(data, axis=1)
        if sr != 16000:
            num_samples = int(len(data) * 16000.0 / sr)
            indices = np.linspace(0, len(data) - 1, num_samples)
            data = np.interp(indices, np.arange(len(data)), data).astype(np.float32)
            sr = 16000
        return data, 16000
    except Exception as exc:
        logger.info(f"[AudioUtils] sf.read không đọc được trực tiếp ({exc}), đang convert sang WAV 16k...")
        converted_wav = convert_audio_to_wav(audio_path)
        data, sr = sf.read(converted_wav, dtype="float32")
        if data.ndim > 1:
            data = np.mean(data, axis=1)
        return data, 16000
