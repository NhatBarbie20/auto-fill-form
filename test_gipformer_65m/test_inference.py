"""
Script kiểm thử nhận diện giọng nói (ASR Inference) của Gipformer-65M bằng sherpa-onnx.
Kiểm tra cả 2 phiên bản: int8 (định lượng nhẹ) và fp32 (gốc).
Đo đạc tốc độ RTF (Real-Time Factor) và kết quả nhận diện.
"""
import os
import sys
import time
from pathlib import Path
import soundfile as sf
import numpy as np

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

import sherpa_onnx

MODELS_DIR = Path(__file__).parent / "models"
WORKSPACE_DIR = Path(__file__).parent.parent


def find_sample_audio() -> list[Path]:
    """Tìm một số file audio mẫu có sẵn trong workspace."""
    search_dirs = [
        WORKSPACE_DIR / "outputs" / "uploads",
        WORKSPACE_DIR / "scratch",
        WORKSPACE_DIR,
    ]
    candidates = []
    for sdir in search_dirs:
        if sdir.exists():
            for f in sdir.glob("*.wav"):
                size = f.stat().st_size
                if 50 * 1024 <= size <= 10 * 1024 * 1024:
                    candidates.append(f)
                    if len(candidates) >= 3:
                        return candidates
    return candidates


def generate_synthetic_audio(duration_sec: float = 3.0, sr: int = 16000) -> tuple[np.ndarray, int, float]:
    """Tạo file âm thanh nhân tạo dự phòng nếu chưa có file wav mẫu."""
    t = np.linspace(0, duration_sec, int(sr * duration_sec), endpoint=False)
    # Tần số tổ hợp mô phỏng âm thanh thanh âm (formants)
    signal = 0.4 * np.sin(2 * np.pi * 220 * t) + 0.3 * np.sin(2 * np.pi * 440 * t) + 0.1 * np.random.normal(0, 0.05, len(t))
    signal = signal.astype(np.float32)
    return signal, sr, duration_sec


def load_audio_16k(audio_path: Path) -> tuple[np.ndarray, int, float]:
    """Đọc audio và chuẩn hóa về 16kHz mono float32."""
    samples, sr = sf.read(str(audio_path), dtype="float32")
    if samples.ndim > 1:
        samples = np.mean(samples, axis=1)

    if sr != 16000:
        import librosa
        samples = librosa.resample(samples, orig_sr=sr, target_sr=16000)
        sr = 16000

    duration = len(samples) / sr
    return samples, sr, duration


def create_gipformer_recognizer(use_int8: bool = True, num_threads: int = 2):
    """Khởi tạo OfflineRecognizer từ các file ONNX của Gipformer-65M."""
    tokens_path = MODELS_DIR / "tokens.txt"

    if use_int8:
        encoder = str(MODELS_DIR / "encoder.int8.onnx")
        decoder = str(MODELS_DIR / "decoder.int8.onnx")
        joiner = str(MODELS_DIR / "joiner.int8.onnx")
        tag = "Gipformer-65M (int8 Quantized)"
    else:
        encoder = str(MODELS_DIR / "encoder.onnx")
        decoder = str(MODELS_DIR / "decoder.onnx")
        joiner = str(MODELS_DIR / "joiner.onnx")
        tag = "Gipformer-65M (fp32 Full Precision)"

    for p in [encoder, decoder, joiner, str(tokens_path)]:
        if not os.path.exists(p):
            raise FileNotFoundError(f"Không tìm thấy file: {p}")

    t0 = time.time()
    recognizer = sherpa_onnx.OfflineRecognizer.from_transducer(
        encoder=encoder,
        decoder=decoder,
        joiner=joiner,
        tokens=str(tokens_path),
        num_threads=num_threads,
        sample_rate=16000,
        feature_dim=80,
        decoding_method="greedy_search",
        provider="cpu",
    )
    init_time = time.time() - t0
    return recognizer, tag, init_time


def run_asr_test(recognizer, tag: str, samples: np.ndarray, sr: int, duration: float, audio_name: str):
    """Chạy thử nghiệm nhận diện âm thanh và đo đạc tốc độ RTF."""
    print(f"\n[{tag}] Đang xử lý: {audio_name} (Thời lượng: {duration:.2f}s)...")
    
    stream = recognizer.create_stream()
    stream.accept_waveform(sr, samples)

    # Đo thời gian giải mã thuần túy
    t_start = time.perf_counter()
    recognizer.decode_stream(stream)
    t_end = time.perf_counter()

    elapsed = t_end - t_start
    rtf = elapsed / duration if duration > 0 else 0.0
    text = stream.result.text.strip()

    print(f"  Thời gian decode: {elapsed*1000:.1f} ms")
    print(f"  RTF (Real-Time Factor): {rtf:.4f} (Nhanh gấp {1/rtf:.1f}x so với realtime)" if rtf > 0 else "")
    print(f"  Văn bản nhận diện: \"{text}\"")

    return {
        "tag": tag,
        "duration": duration,
        "elapsed": elapsed,
        "rtf": rtf,
        "text": text,
    }


def main():
    print("=" * 65)
    print("      KIỂM THỬ MÔ HÌNH GIPFORMER-65M (SHERPA-ONNX)      ")
    print("=" * 65)

    tokens_path = MODELS_DIR / "tokens.txt"
    if not tokens_path.exists():
        print(f"[ERR] Chưa tìm thấy mô hình trong {MODELS_DIR}.")
        print("Vui lòng chạy lệnh sau trước:")
        print("    python test_gipformer_65m/download_model.py")
        return

    # Tìm file audio kiểm thử
    sample_files = find_sample_audio()
    if sample_files:
        audio_path = sample_files[0]
        audio_name = audio_path.name
        samples, sr, duration = load_audio_16k(audio_path)
    else:
        audio_name = "synthetic_audio_3s"
        samples, sr, duration = generate_synthetic_audio(3.0, 16000)

    print(f"File audio kiểm thử: {audio_name} ({duration:.2f} giây)")

    # 1. Thử nghiệm phiên bản INT8
    int8_encoder = MODELS_DIR / "encoder.int8.onnx"
    if int8_encoder.exists():
        try:
            rec_int8, tag_int8, init_time_int8 = create_gipformer_recognizer(use_int8=True, num_threads=2)
            print(f"\n[OK] Khởi tạo {tag_int8} thành công trong {init_time_int8:.3f}s")
            run_asr_test(rec_int8, tag_int8, samples, sr, duration, audio_name)
        except Exception as e:
            print(f"[ERR] Không thể chạy INT8: {e}")
    else:
        print("\n[SKIP] Chưa tải phiên bản int8.")

    # 2. Thử nghiệm phiên bản FP32
    fp32_encoder = MODELS_DIR / "encoder.onnx"
    if fp32_encoder.exists():
        try:
            rec_fp32, tag_fp32, init_time_fp32 = create_gipformer_recognizer(use_int8=False, num_threads=2)
            print(f"\n[OK] Khởi tạo {tag_fp32} thành công trong {init_time_fp32:.3f}s")
            run_asr_test(rec_fp32, tag_fp32, samples, sr, duration, audio_name)
        except Exception as e:
            print(f"[ERR] Không thể chạy FP32: {e}")
    else:
        print("\n[SKIP] Chưa tải phiên bản fp32.")

    print("\n" + "=" * 65)
    print("[SUCCESS] Hoàn thành kiểm thử Gipformer-65M!")


if __name__ == "__main__":
    main()
