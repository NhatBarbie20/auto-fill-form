"""
Script tải mô hình Gipformer-65M từ HuggingFace (g-group-ai-lab/gipformer-65M-rnnt)
Lưu vào thư mục: test_gipformer_65m/models/
"""
import os
import sys
from pathlib import Path

# Đảm bảo console Windows in được tiếng Việt UTF-8
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

from huggingface_hub import hf_hub_download

REPO_ID = "g-group-ai-lab/gipformer-65M-rnnt"
DEST_DIR = Path(__file__).parent / "models"

FILES_TO_DOWNLOAD = [
    # Mô hình định lượng int8 (~80MB tổng)
    "encoder.int8.onnx",
    "decoder.int8.onnx",
    "joiner.int8.onnx",
    # Từ điển tokens & SentencePiece BPE model
    "tokens.txt",
    "bpe.model",
    # Mô hình fp32 chuẩn
    "encoder.onnx",
    "decoder.onnx",
    "joiner.onnx",
]


def download_gipformer():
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

    print("\n[SUCCESS] Hoàn tất tải mô hình Gipformer-65M!")
    print(f"Danh sách file trong {DEST_DIR}:")
    total_size = 0
    for f in sorted(os.listdir(DEST_DIR)):
        fp = DEST_DIR / f
        if fp.is_file():
            f_size = os.path.getsize(fp) / (1024 * 1024)
            total_size += f_size
            print(f"  - {f}: {f_size:.2f} MB")
    print(f"Tổng dung lượng: {total_size:.2f} MB")


if __name__ == "__main__":
    download_gipformer()
