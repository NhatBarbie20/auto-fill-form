"""
Script benchmark so sánh trực tiếp hiệu năng giữa:
1. Gipformer-65M (trong test_gipformer_65m/models/)
2. Zipformer-30M (trong models/zipformer/)

Đo đạc: Dung lượng file (MB), Thời gian khởi tạo (s), Tốc độ giải mã (ms),
Chỉ số RTF (Real-Time Factor) và kết quả text nhận diện.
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

WORKSPACE_DIR = Path(__file__).parent.parent
GIPFORMER_DIR = Path(__file__).parent / "models"
ZIPFORMER_DIR = WORKSPACE_DIR / "models" / "zipformer"


def get_dir_size_mb(directory: Path, pattern: str = "*.onnx") -> float:
    """Tính tổng dung lượng các file mô hình theo pattern."""
    if not directory.exists():
        return 0.0
    total = sum(f.stat().st_size for f in directory.glob(pattern))
    return total / (1024 * 1024)


def load_gipformer(use_int8: bool = True, num_threads: int = 2):
    """Nạp mô hình Gipformer-65M."""
    tokens_path = GIPFORMER_DIR / "tokens.txt"
    if use_int8 and (GIPFORMER_DIR / "encoder.int8.onnx").exists():
        encoder = str(GIPFORMER_DIR / "encoder.int8.onnx")
        decoder = str(GIPFORMER_DIR / "decoder.int8.onnx")
        joiner = str(GIPFORMER_DIR / "joiner.int8.onnx")
        tag = "Gipformer-65M (int8)"
        model_size = sum(os.path.getsize(f) for f in [encoder, decoder, joiner]) / (1024 * 1024)
    else:
        encoder = str(GIPFORMER_DIR / "encoder.onnx")
        decoder = str(GIPFORMER_DIR / "decoder.onnx")
        joiner = str(GIPFORMER_DIR / "joiner.onnx")
        tag = "Gipformer-65M (fp32)"
        model_size = sum(os.path.getsize(f) for f in [encoder, decoder, joiner]) / (1024 * 1024)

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
    return recognizer, tag, init_time, model_size


def load_zipformer(use_int8: bool = True, num_threads: int = 2):
    """Nạp mô hình Zipformer-30M."""
    tokens_path = ZIPFORMER_DIR / "tokens.txt"
    sub_dir = "int8" if use_int8 else "fp32"
    m_dir = ZIPFORMER_DIR / sub_dir

    if use_int8:
        encoder = str(m_dir / "encoder-epoch-20-avg-10.int8.onnx")
        decoder = str(m_dir / "decoder-epoch-20-avg-10.int8.onnx")
        joiner = str(m_dir / "joiner-epoch-20-avg-10.int8.onnx")
        tag = "Zipformer-30M (int8)"
    else:
        encoder = str(m_dir / "encoder-epoch-20-avg-10.onnx")
        decoder = str(m_dir / "decoder-epoch-20-avg-10.onnx")
        joiner = str(m_dir / "joiner-epoch-20-avg-10.onnx")
        tag = "Zipformer-30M (fp32)"

    model_size = sum(os.path.getsize(f) for f in [encoder, decoder, joiner]) / (1024 * 1024)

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
    return recognizer, tag, init_time, model_size


def find_sample_audio() -> Path | None:
    search_dirs = [
        WORKSPACE_DIR / "outputs" / "uploads",
        WORKSPACE_DIR / "scratch",
        WORKSPACE_DIR,
    ]
    for sdir in search_dirs:
        if sdir.exists():
            for f in sdir.glob("*.wav"):
                if 50 * 1024 <= f.stat().st_size <= 10 * 1024 * 1024:
                    return f
    return None


def run_benchmark():
    print("=" * 70)
    print("    BENCHMARK ĐỐI ĐẦU: GIPFORMER-65M vs ZIPFORMER-30M    ")
    print("=" * 70)

    # 1. Nạp Gipformer-65M
    print("\n[1/2] Đang nạp Gipformer-65M...")
    try:
        gip_rec, gip_tag, gip_init, gip_size = load_gipformer(use_int8=True, num_threads=2)
        print(f"  -> Nạp thành công {gip_tag} ({gip_size:.1f} MB) trong {gip_init:.3f}s")
    except Exception as e:
        print(f"[ERR] Không thể nạp Gipformer: {e}")
        print("Vui lòng chạy: python test_gipformer_65m/download_model.py")
        return

    # 2. Nạp Zipformer-30M
    print("\n[2/2] Đang nạp Zipformer-30M...")
    try:
        zip_rec, zip_tag, zip_init, zip_size = load_zipformer(use_int8=True, num_threads=2)
        print(f"  -> Nạp thành công {zip_tag} ({zip_size:.1f} MB) trong {zip_init:.3f}s")
    except Exception as e:
        print(f"[ERR] Không thể nạp Zipformer: {e}")
        return

    # 3. Chuẩn bị file audio
    audio_path = find_sample_audio()
    if audio_path:
        samples, sr = sf.read(str(audio_path), dtype="float32")
        if samples.ndim > 1:
            samples = np.mean(samples, axis=1)
        if sr != 16000:
            import librosa
            samples = librosa.resample(samples, orig_sr=sr, target_sr=16000)
            sr = 16000
        duration = len(samples) / sr
        audio_name = audio_path.name
    else:
        sr = 16000
        duration = 5.0
        t = np.linspace(0, duration, int(sr * duration), endpoint=False)
        samples = (0.4 * np.sin(2 * np.pi * 220 * t) + 0.3 * np.sin(2 * np.pi * 440 * t)).astype(np.float32)
        audio_name = "synthetic_5s"

    print(f"\n[ÂM THANH KIỂM THỬ]: {audio_name} (Thời lượng: {duration:.2f}s)")

    # Decode Gipformer
    s_gip = gip_rec.create_stream()
    s_gip.accept_waveform(sr, samples)
    t0 = time.perf_counter()
    gip_rec.decode_stream(s_gip)
    gip_time = time.perf_counter() - t0
    gip_rtf = gip_time / duration
    gip_text = s_gip.result.text.strip()

    # Decode Zipformer
    s_zip = zip_rec.create_stream()
    s_zip.accept_waveform(sr, samples)
    t0 = time.perf_counter()
    zip_rec.decode_stream(s_zip)
    zip_time = time.perf_counter() - t0
    zip_rtf = zip_time / duration
    zip_text = s_zip.result.text.strip()

    # In bảng so sánh
    print("\n" + "=" * 70)
    print(f"{'Tiêu chí':<25} | {'Gipformer-65M':<20} | {'Zipformer-30M':<20}")
    print("-" * 70)
    print(f"{'Dung lượng mô hình':<25} | {gip_size:.1f} MB{'':<13} | {zip_size:.1f} MB")
    print(f"{'Thời gian khởi tạo':<25} | {gip_init:.3f} s{'':<14} | {zip_init:.3f} s")
    print(f"{'Thời gian giải mã':<25} | {gip_time*1000:.1f} ms{'':<13} | {zip_time*1000:.1f} ms")
    print(f"{'RTF (Real-Time Factor)':<25} | {gip_rtf:.4f} ({1/gip_rtf:.1f}x){'':<7} | {zip_rtf:.4f} ({1/zip_rtf:.1f}x)")
    print("=" * 70)

    print("\n[Văn bản Gipformer-65M]:")
    print(f"  \"{gip_text}\"")
    print("\n[Văn bản Zipformer-30M]:")
    print(f"  \"{zip_text}\"")
    print("=" * 70)


if __name__ == "__main__":
    run_benchmark()
