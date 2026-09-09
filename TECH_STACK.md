# 🛠️ TỔNG QUAN CÔNG NGHỆ DỰ ÁN MEDIIA AUTO-FILL FORM

> **Dự án**: MediAI Auto-Fill Form & Doctor Portal  
> **Mục tiêu**: Bàn khám bác sĩ thông minh & Tự động trích xuất thông tin lâm sàng từ giọng nói/văn bản để điền vào **Bệnh Án Đau 19 Trang Tiêu Chuẩn Vinmec**.

---

## 1. 💻 Ngôn Ngữ Lập Trình & Môi Trường

| Thành phần | Ngôn ngữ / Môi trường | Chi tiết sử dụng |
| :--- | :--- | :--- |
| **Backend** | Python 3.10+ | Xử lý API, điều phối pipeline âm thanh, AI trích xuất và xuất tài liệu |
| **Frontend** | Vanilla JavaScript (ES6+), HTML5, CSS3 | Giao diện Bàn khám (Doctor Studio), Split-pane, quản lý state và render form |
| **Hệ thống** | PowerShell / Windows Batch Script | Script khởi chạy tự động `start.bat` |

---

## 2. 🌐 Frameworks & Web Server

- **FastAPI (`>=0.110.0`)**: Web Framework hiệu năng cao, xây dựng RESTful APIs, quản lý luồng dữ liệu (Streaming Response), tích hợp Swagger UI (`/docs`).
- **Uvicorn (`>=0.28.0`)**: ASGI Server chạy ứng dụng asynchronous Python tốc độ cao.
- **Jinja2 (`>=3.1.3`)**: Template Engine render giao diện HTML theo cấu trúc module (Views, Components, Modals).
- **Pydantic (`>=2.6.0`)**: Kiểm tra và validate cấu trúc dữ liệu đầu vào/ra (Request/Response schemas).

---

## 3. 🤖 Mô Hình Trí Tuệ Nhân Tạo (AI / ML Models)

Dự án tích hợp hệ thống đa mô hình (Multi-modal) từ giọng nói đến hiểu ngôn ngữ y khoa:

### 🎙️ 3.1. Nhận Dạng Giọng Nói (Speech-to-Text - ASR)
- **Mô hình**: **Zipformer 30M RNN-Transducer (RNNT)** (`hynt/Zipformer-30M-RNNT-6000h`) tối ưu cho tiếng Việt, kích thước siêu nhẹ (~28.7 MB int8) và tốc độ vượt trội (RTF ~0.02, nhanh gấp >46x realtime).
- **Runtime Inference**: **Sherpa-ONNX (`sherpa-onnx>=1.10.0`)** chạy trực tiếp On-device (CPU/GPU) không phụ thuộc Internet.
- **Định dạng file**: ONNX weights (`encoder`, `decoder`, `joiner` dạng `int8`/`fp32`) trong thư mục `models/zipformer/`.

### 👥 3.2. Phân Tách Người Nói (Speaker Diarization)
- **Mô hình**: **NVIDIA NeMo Sortformer** (`diar_streaming_sortformer_4spk-v2.nemo`).
- **Nhiệm vụ**: Phân tách luồng âm thanh thành các đoạn thoại (Speaker Turn) của Bác sĩ và Bệnh nhân theo mốc thời gian (`start`, `end`).

### 🧠 3.3. Mô Hình Ngôn Ngữ Lớn (LLMs - Trích Xuất & Điền Bệnh Án)
Hệ thống hỗ trợ cơ chế linh hoạt chuyển đổi giữa nhiều nhà cung cấp:
- **Google Gemini**: Model `gemini-2.5-flash` (ưu tiên mặc định cho tốc độ và khả năng hiểu y khoa).
- **Groq Cloud**: Model `qwen/qwen3.6-27b` (xử lý siêu tốc độ).
- **OpenAI**: Model `gpt-4o-mini`.

### 🛡️ 3.4. Offline Clinical NLP Engine (Bộ Quy Tắc Lâm Sàng Dự Phòng)
- **Cơ chế**: Hệ thống trích xuất dựa trên Regular Expression & Medical Entity Pattern Matching độc lập.
- **Ưu điểm**: Hoạt động 100% khi mất mạng hoặc không có API Key, tự động bóc tách: Sinh hiệu (BP, HR, SpO2), Thang đau VAS, Dị ứng, Triệu chứng, Thang điểm DN4, Budapest CRPS, Beck BDI.

---

## 4. 📚 Danh Sách Thư Viện Chính (Core Libraries)

| Thư viện | Phiên bản | Mục đích & Chức năng |
| :--- | :--- | :--- |
| `fastapi` | `>=0.110.0` | Xây dựng API và định tuyến Router |
| `uvicorn[standard]` | `>=0.28.0` | Server ASGI chạy ứng dụng |
| `jinja2` | `>=3.1.3` | Render giao diện web HTML server-side |
| `python-multipart` | `>=0.0.9` | Tiếp nhận và xử lý tải lên file âm thanh (`.wav`, `.mp3`, `.m4a`) |
| `httpx` | `>=0.27.0` | HTTP Client bất đồng bộ để gọi API các mô hình LLM (Gemini, Groq, OpenAI) |
| `python-dotenv` | `>=1.0.1` | Đọc cấu hình biến môi trường từ `.env` |
| `pydantic` | `>=2.6.0` | Data validation và định nghĩa schema |
| `python-docx` | `>=1.1.0` | Xuất hồ sơ bệnh án thành file Microsoft Word (`.docx`) theo chuẩn format Vinmec |
| `sherpa-onnx` | `>=1.10.0` | Engine chạy mô hình ASR On-device |
| `soundfile` | `>=0.12.0` | Đọc, ghi và xử lý file âm thanh chuẩn WAV/PCM |
| `numpy` | `>=1.24.0` | Xử lý mảng số học, resample âm thanh về chuẩn `16kHz Mono Float32` |

---

## 5. 🎨 Kiến Trúc Frontend & UI/UX

- **Kiến trúc Modular JS**: Chia tách trách nhiệm rõ ràng (`doctor_state.js`, `doctor_audio.js`, `doctor_exam.js`, `doctor_queue.js`, `pain_record_renderer.js`).
- **Giao diện Doctor Studio**: Thiết kế Split-Pane (2 khung kéo thả tùy biến kích thước), hiệu ứng phát sáng AI (`ai-glow-active`), đồng bộ âm thanh - text (Grounding Turns).
- **CSS**: Pure Vanilla CSS với thiết kế hiện đại, bảng màu chuẩn y khoa, hiệu ứng glassmorphism, responsive và tối ưu hiệu năng.

---

## 6. 📋 Chuẩn Dữ Liệu & Tính Năng Xuất Bản (Export)

- **Chuẩn Dữ Liệu**: `schema_pain_record.json` chứa cấu trúc chi tiết 19 trang (Hành chính, Tiền sử, Đặc tính cơn đau, Sinh hoạt, VAS, DN4, Budapest CRPS, Beck BDI, Căn nguyên, Thủ thuật can thiệp...).
- **Đa định dạng xuất bản**:
  - 📄 **File Word (`.docx`)**: Sinh tự động bằng `python-docx` với layout bảng biểu chuyên nghiệp.
  - 🖨️ **Bản In / PDF (`.pdf`)**: Tối ưu in A4 cho Phiếu tóm tắt hoặc toàn văn 19 trang.
  - 📦 **File JSON (`.json`)**: Dữ liệu chuẩn theo schema y tế quốc tế để tích hợp EMR/HIS.
