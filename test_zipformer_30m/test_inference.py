"""
Script kiểm thử nhận diện giọng nói (ASR Inference) của Zipformer-30M-RNNT-6000h bằng sherpa-onnx.
Kiểm tra cả 2 phiên bản: int8 (định lượng siêu nhẹ) và fp32 (gốc).
Đo đạc tốc độ RTF (Real-Time Factor) và độ chính xác nhận diện.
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
                # Chọn các file có dung lượng từ 100KB đến 5MB
                size = f.stat().st_size
                if 100 * 1024 <= size <= 5 * 1024 * 1024:
                    candidates.append(f)
                    if len(candidates) >= 3:
                        return candidates
    return candidates


def load_audio_16k(audio_path: Path) -> tuple[np.ndarray, int, float]:
    """Đọc audio và chuẩn hóa về 16kHz mono float32."""
    samples, sr = sf.read(str(audio_path), dtype="float32")
    if samples.ndim > 1:
        samples = np.mean(samples, axis=1)

    # Resample nếu cần
    if sr != 16000:
        import librosa
        samples = librosa.resample(samples, orig_sr=sr, target_sr=16000)
        sr = 16000

    duration = len(samples) / sr
    return samples, sr, duration


def create_zipformer_recognizer(use_int8: bool = True, num_threads: int = 2):
    """Khởi tạo OfflineRecognizer từ các file ONNX của Zipformer-30M."""
    tokens_path = MODELS_DIR / "tokens.txt"
    if not tokens_path.exists():
        tokens_path = MODELS_DIR / "config.json"

    if use_int8:
        encoder = str(MODELS_DIR / "encoder-epoch-20-avg-10.int8.onnx")
        decoder = str(MODELS_DIR / "decoder-epoch-20-avg-10.int8.onnx")
        joiner = str(MODELS_DIR / "joiner-epoch-20-avg-10.int8.onnx")
        tag = "Zipformer-30M (int8 Quantized)"
    else:
        encoder = str(MODELS_DIR / "encoder-epoch-20-avg-10.onnx")
        decoder = str(MODELS_DIR / "decoder-epoch-20-avg-10.onnx")
        joiner = str(MODELS_DIR / "joiner-epoch-20-avg-10.onnx")
        tag = "Zipformer-30M (fp32 Full Precision)"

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


def run_asr_test(recognizer, tag: str, audio_path: Path):
    """Chạy thử nghiệm nhận diện một file âm thanh và đo tốc độ."""
    samples, sr, duration = load_audio_16k(audio_path)

    t0 = time.time()
    stream = recognizer.create_stream()
    stream.accept_waveform(sr, samples)
    recognizer.decode_stream(stream)
    text = stream.result.text.strip()
    infer_time = time.time() - t0

    rtf = infer_time / duration if duration > 0 else 0.0

    print(f"\n=======================================================")
    print(f"[*] Mô hình        : {tag}")
    print(f"[*] File âm thanh  : {audio_path.name}")
    print(f"[*] Thời lượng     : {duration:.2f} giây")
    print(f"[*] Thời gian xử lý: {infer_time * 1000:.1f} ms ({infer_time:.3f} s)")
    print(f"[*] RTF            : {rtf:.4f} (Nhanh gấp {1/rtf:.1f}x thời gian thực)" if rtf > 0 else "")
    print(f"[*] KẾT QUẢ ASR    :")
    print(f'   "{text}"')
    print(f"=======================================================")
    return {
        "tag": tag,
        "audio": audio_path.name,
        "duration": duration,
        "infer_time": infer_time,
        "rtf": rtf,
        "text": text,
    }


def main():
    print("=========================================================")
    print("  KIỂM THỬ ASR ZIPFORMER-30M-RNNT-6000h (sherpa-onnx)   ")
    print("=========================================================")

    audio_files = find_sample_audio()
    if not audio_files:
        print("[ERR] Không tìm thấy file âm thanh .wav mẫu nào trong workspace để test.")
        return

    test_audio = audio_files[0]
    print(f"[*] Sử dụng file audio mẫu: {test_audio} ({test_audio.stat().st_size / 1024:.1f} KB)")

    # 1. Test bản int8
    int8_enc = MODELS_DIR / "encoder-epoch-20-avg-10.int8.onnx"
    if int8_enc.exists():
        try:
            print("\n-> Đang khởi tạo mô hình int8...")
            rec_int8, tag_int8, init_t = create_zipformer_recognizer(use_int8=True, num_threads=2)
            print(f"   Khởi tạo thành công trong {init_t:.2f}s")
            run_asr_test(rec_int8, tag_int8, test_audio)
        except Exception as e:
            print(f"[ERR] Lỗi test int8: {e}")

    # 2. Test bản fp32 (nếu có)
    fp32_enc = MODELS_DIR / "encoder-epoch-20-avg-10.onnx"
    if fp32_enc.exists():
        try:
            print("\n-> Đang khởi tạo mô hình fp32...")
            rec_fp32, tag_fp32, init_t = create_zipformer_recognizer(use_int8=False, num_threads=2)
            print(f"   Khởi tạo thành công trong {init_t:.2f}s")
            run_asr_test(rec_fp32, tag_fp32, test_audio)
        except Exception as e:
            print(f"[ERR] Lỗi test fp32: {e}")


if __name__ == "__main__":
    main()
