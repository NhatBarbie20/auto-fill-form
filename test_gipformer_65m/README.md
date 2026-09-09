# 🎙️ Dự Án Độc Lập Kiểm Thử Mô Hình Gipformer-65M (RNN-Transducer)

Thư mục này được tạo độc lập để bạn có thể tải về, chạy thử nghiệm ASR inference và đối chiếu so sánh mô hình **Gipformer-65M** với **Zipformer-30M** mà không làm ảnh hưởng đến mã nguồn chính của ứng dụng.

- **HuggingFace Repository**: [g-group-ai-lab/gipformer-65M-rnnt](https://huggingface.co/g-group-ai-lab/gipformer-65M-rnnt)
- **Kiến trúc**: Zipformer-Transducer (RNNT) tiếng Việt (G-Group AI Lab)
- **Runtime Inference**: `sherpa-onnx` OfflineRecognizer

---

## 📂 Cấu Trúc Thư Mục

```
test_gipformer_65m/
├── README.md                     # Hướng dẫn chi tiết sử dụng
├── download_model.py             # Script tải các file ONNX & tokens từ HuggingFace
├── test_inference.py             # Script chạy kiểm thử nhận diện (int8 & fp32)
├── compare_with_zipformer.py     # Script benchmark so sánh đối đầu với Zipformer-30M
└── models/                       # Thư mục lưu trữ trọng số mô hình tải về
    ├── encoder.int8.onnx
    ├── decoder.int8.onnx
    ├── joiner.int8.onnx
    ├── tokens.txt
    ├── bpe.model
    └── ... (tùy chọn fp32)
```

---

## 🚀 Hướng Dẫn Sử Dụng

### Bước 1: Tải mô hình từ HuggingFace
Chạy lệnh sau trong PowerShell hoặc Terminal:
```bash
python test_gipformer_65m/download_model.py
```
Script sẽ tự động tải các file `int8` (nhẹ), `fp32`, `tokens.txt` và `bpe.model` về thư mục `test_gipformer_65m/models/`.

### Bước 2: Chạy kiểm thử nhận diện (Inference)
```bash
python test_gipformer_65m/test_inference.py
```
- Tự động nạp mô hình qua `sherpa-onnx`.
- Tìm kiếm file audio thực tế có sẵn trong hệ thống (hoặc tạo tone kiểm thử).
- Đo đạc thời gian nạp mô hình, thời gian decode và chỉ số RTF (Real-Time Factor).

### Bước 3: Chạy benchmark so sánh với Zipformer-30M
```bash
python test_gipformer_65m/compare_with_zipformer.py
```
Script sẽ nạp cả 2 mô hình chạy song song trên cùng 1 đoạn audio để so sánh:
- Dung lượng file (MB)
- Tốc độ giải mã (ms)
- Chỉ số RTF (Real-Time Factor)
- Văn bản tiếng Việt nhận diện được
