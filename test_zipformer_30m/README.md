# Dự Án Nhỏ Thử Nghiệm & Đánh Giá: Zipformer-30M-RNNT-6000h

Thư mục này là một module độc lập (sandbox) dùng để tải về, kiểm thử và benchmark mô hình **Zipformer-30M-RNNT-6000h** từ HuggingFace ([hynt/Zipformer-30M-RNNT-6000h](https://huggingface.co/hynt/Zipformer-30M-RNNT-6000h)) trước khi tích hợp vào phân hệ ASR chính của hệ thống.

---

## 1. Cấu Trúc Thư Mục

```
test_zipformer_30m/
├── models/                               # Nơi lưu trữ các file mô hình ONNX & từ điển
│   ├── encoder-epoch-20-avg-10.int8.onnx # Encoder int8 (26.42 MB)
│   ├── decoder-epoch-20-avg-10.int8.onnx # Decoder int8 (1.25 MB)
│   ├── joiner-epoch-20-avg-10.int8.onnx  # Joiner int8 (0.99 MB)
│   ├── encoder-epoch-20-avg-10.onnx      # Encoder fp32 (87.91 MB)
│   ├── decoder-epoch-20-avg-10.onnx      # Decoder fp32 (4.93 MB)
│   ├── joiner-epoch-20-avg-10.onnx       # Joiner fp32 (3.91 MB)
│   ├── bpe.model                         # SentencePiece Model (0.26 MB)
│   ├── config.json                       # Raw tokens mapping từ HuggingFace
│   └── tokens.txt                        # Bản copy chuẩn hóa cho sherpa-onnx
├── download_model.py                     # Script tải trọn gói mô hình từ HuggingFace Hub
├── test_inference.py                     # Script chạy thử nghiệm nhận diện âm thanh
├── compare_with_gipformer.py             # Script benchmark đối đầu với Gipformer-65M
└── README.md                             # Hướng dẫn chi tiết & báo cáo đánh giá
```

---

## 2. Cách Chạy Thử Nghiệm

### Bước 1: Tải mô hình
```bash
python test_zipformer_30m/download_model.py
```

### Bước 2: Chạy kiểm thử nhận diện (Inference)
```bash
python test_zipformer_30m/test_inference.py
```

### Bước 3: Chạy so sánh đối đầu với Gipformer-65M
```bash
python test_zipformer_30m/compare_with_gipformer.py
```

---

## 3. Hướng Dẫn Tích Hợp Vào Dự Án Chính

Mô hình Zipformer-30M tương thích 100% với `sherpa-onnx` hiện tại trong `src/services/asr_service.py`.

Để tích hợp, chỉ cần thêm tùy chọn nạp engine trong `ASRService`:
```python
def load_zipformer_engine(self):
    tokens_path = "test_zipformer_30m/models/tokens.txt"
    encoder = "test_zipformer_30m/models/encoder-epoch-20-avg-10.int8.onnx"
    decoder = "test_zipformer_30m/models/decoder-epoch-20-avg-10.int8.onnx"
    joiner = "test_zipformer_30m/models/joiner-epoch-20-avg-10.int8.onnx"

    return sherpa_onnx.OfflineRecognizer.from_transducer(
        encoder=encoder,
        decoder=decoder,
        joiner=joiner,
        tokens=tokens_path,
        num_threads=2,
        sample_rate=16000,
        feature_dim=80,
        decoding_method="greedy_search",
        provider="cpu"
    )
```
