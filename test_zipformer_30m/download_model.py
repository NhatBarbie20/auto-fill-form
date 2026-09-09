"""
Script tải mô hình Zipformer-30M-RNNT-6000h từ HuggingFace (hynt/Zipformer-30M-RNNT-6000h)
Lưu vào thư mục: test_zipformer_30m/models/
"""
import os
import sys
import shutil
from pathlib import Path

# Đảm bảo console Windows in được tiếng Việt UTF-8
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

from huggingface_hub import hf_hub_download

REPO_ID = "hynt/Zipformer-30M-RNNT-6000h"
DEST_DIR = Path(__file__).parent / "models"

FILES_TO_DOWNLOAD = [
    # Mô hình định lượng int8 siêu nhẹ (~28MB tổng)
    "encoder-epoch-20-avg-10.int8.onnx",
    "decoder-epoch-20-avg-10.int8.onnx",
    "joiner-epoch-20-avg-10.int8.onnx",
    # Từ điển tokens & SentencePiece BPE model
    "config.json",  # File này thực chất là tokens.txt (mapping symbol -> ID)
    "bpe.model",
    # Mô hình fp32 chuẩn (tùy chọn)
    "encoder-epoch-20-avg-10.onnx",
    "decoder-epoch-20-avg-10.onnx",
    "joiner-epoch-20-avg-10.onnx",
]

def download_zipformer():
    DEST_DIR.mkdir(parents=True, exist_ok=True)
    print(f"[*] Bắt đầu tải mô hình {REPO_ID} vào: {DEST_DIR}...")
    
    downloaded_files = {}
    for filename in FILES_TO_DOWNLOAD:
        print(f" -> Đang tải {filename}...")
        try:
            file_path = hf_hub_download(
                repo_id=REPO_ID,
                filename=filename,
                local_dir=str(DEST_DIR),
                local_dir_use_symlinks=False
            )
            size_mb = os.path.getsize(file_path) / (1024 * 1024)
            print(f"    [OK] {filename} ({size_mb:.2f} MB)")
            downloaded_files[filename] = file_path
        except Exception as e:
            print(f"    [WARN] Không thể tải {filename}: {e}")

    # Trong repo hynt/Zipformer-30M-RNNT-6000h, file tokens.txt được đặt tên là config.json.
    # Ta tạo bản copy thành tokens.txt để tương thích chuẩn với sherpa-onnx.
    config_path = DEST_DIR / "config.json"
    tokens_path = DEST_DIR / "tokens.txt"
    if config_path.exists():
        shutil.copyfile(config_path, tokens_path)
        print(f"[*] Đã sao chép config.json -> {tokens_path.name} để sherpa-onnx nhận diện tokens.txt")

    print("\n[SUCCESS] Hoàn tất tải mô hình Zipformer-30M!")
    print(f"Danh sách file trong {DEST_DIR}:")
    for f in sorted(os.listdir(DEST_DIR)):
        f_size = os.path.getsize(DEST_DIR / f) / (1024 * 1024)
        print(f"  - {f}: {f_size:.2f} MB")

if __name__ == "__main__":
    download_zipformer()
