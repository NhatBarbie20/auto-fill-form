# 05. Cài Đặt, Vận Hành, Kiểm Thử & Lưu Ý Kỹ Thuật

Tài liệu này hướng dẫn cài đặt môi trường, cấu hình đầy đủ biến `.env`, quản lý mô hình/thư mục dữ liệu, sử dụng bộ script kiểm thử và tổng hợp các vấn đề kỹ thuật cần lưu ý trong mã nguồn hiện tại.

---

## 1. Yêu Cầu Môi Trường & Cài Đặt

### 1.1. Phần mềm nền
- **Python**: `3.10+` (nên dùng virtual environment `.venv`).
- **FFmpeg** (khuyến nghị cài vào `PATH`): [audio_utils.py](../src/services/audio_utils.py) ưu tiên dùng `ffmpeg` để chuyển đổi `.m4a`, `.mp3`, `.ogg`, `.aac`, `.flac`, `.webm` sang `16kHz mono PCM-16 WAV` (nếu thiếu `ffmpeg` sẽ fallback sang `pydub`, rồi `soundfile + numpy`).
- **Font tiếng Việt cho xuất PDF**: Trên Windows có sẵn `arial.ttf` / `tahoma.ttf` trong `C:\Windows\Fonts`. Trên Linux/Docker cần cài `fonts-dejavu-core` hoặc `fonts-noto`, hoặc đặt đường dẫn qua `PDF_FONT_REGULAR` / `PDF_FONT_BOLD`.

### 1.2. Cài đặt thư viện Python & Engine xuất PDF Server-Side (Zero-Browser)
```powershell
# 1. Kích hoạt môi trường ảo (nếu có)
.venv\Scripts\activate

# 2. Cài đặt các gói Python, bao gồm PyMuPDF để vẽ và ghép trang PDF
pip install -r requirements.txt

# 3. Kiểm tra trạng thái engine PDF và font tiếng Việt
python scripts/check_pdf_engines.py
```

- **K-SOAP và Bệnh án Đau** dùng LaTeX. Trình biên dịch sẽ ưu tiên `xelatex`. Dùng MiKTeX trên Windows hoặc TeX Live có XeLaTeX trên Linux.
- **Phần biểu mẫu Bộ Y tế** dùng PyMuPDF theo mặc định và có thể chọn `PDF_ENGINE=latex` hoặc truyền `engine="latex"`. Khi xuất kèm K-SOAP, các trang tóm tắt được ghép sau trang đầu của hồ sơ.

### 1.3. Kiến trúc Đa Biểu Mẫu & PromptBuilder (30 mẫu từ `D:\Form Generating`)
- Bộ đặc tả 3 tầng nằm tại `src/forms/` (`core/prompt_policies.json`, `core/field_catalog.json`, `blocks/*.json`, `examples/*.json`, `templates/*.json`, `registry.json`).
- Kiểm định tính toàn vẹn 30 mẫu bằng: `python scripts/validate_forms_spec.py`.

---

## 2. Khởi Chạy Ứng Dụng

- **Cách 1 (Windows 1-click)**: Chạy [start.bat](../start.bat).
  - Lưu ý: `start.bat` sẽ tự copy `.env.example` sang `.env` nếu chưa tồn tại `.env` rồi chạy `python main.py`.
- **Cách 2 (Dòng lệnh)**:
  ```powershell
  python main.py
  ```
- **Các URL mặc định** (cổng `8005`):
  - Cổng đăng nhập / điều hướng chính: `http://localhost:8005/`
  - Bàn Khám Bác Sĩ (Desktop): `http://localhost:8005/doctor`
  - Bàn Khám Di Động (Mobile): `http://localhost:8005/m`
  - Meeting Studio: `http://localhost:8005/meeting`
  - Swagger API Docs: `http://localhost:8005/docs`

> [!CAUTION]
> File [.env.example](../.env.example) đang đặt sẵn **`MOCK=true`**. Nếu khởi chạy bằng `start.bat` lần đầu mà không sửa `.env`, hai endpoint `POST /api/pain-record/extract` và `POST /api/v1/pipeline/extract-form` sẽ trả về dữ liệu mẫu từ `src/mock/demo_mock_form.json` thay vì gọi LLM thật. Đặt **`MOCK=false`** để chạy trích xuất AI thực tế.

---

## 3. Bảng Tham Chiếu Đầy Đủ Biến Môi Trường (`.env`)

Mã nguồn đọc nhiều biến môi trường chưa được liệt kê trong `.env.example`. Dưới đây là danh sách tổng hợp đầy đủ từ code:

| Nhóm | Biến môi trường | Mặc định / Ghi chú | Tệp sử dụng |
| :--- | :--- | :--- | :--- |
| **Server & Auth** | `HOST`, `PORT` | `0.0.0.0`, `8005` | `main.py` |
| | `SECRET_KEY` | Fallback `"mediai-standalone-doctor-secret-key-2026"` (nên đổi khi triển khai) | `auth_service.py` |
| | `FACILITY_NAME`, `CLINIC_TITLE` | Tên bệnh viện / trung tâm mặc định | `.env.example` |
| **Mock Mode** | `MOCK`, `MOCK_FILE_PATH` | `true`, `src/mock/demo_mock_form.json` | `pain_record_router.py`, `pipeline_router.py` |
| **LLM Providers** | `OPEN_ROUTER` hoặc `OPENROUTER_API_KEY` | Ưu tiên số 1 (`gemini-2.5-flash` → `deepseek-chat` → `gemini-3.8-flash`) | `pain_record_llm.py`, `pipeline_router.py` |
| | `GOOGLE_API_KEY` | Google Gemini (`gemini-2.5-flash`) | `pain_record_llm.py`, `pipeline_router.py` |
| | `THINKLABS_API_KEY` | Key cho Thinklabs LLM Gateway | `pain_record_llm.py`, `pipeline_router.py` |
| | `THINKLABS_API_BASE_URL` | `https://llm-gateway-ih2.thinklabs.com.vn/v1` | `pain_record_llm.py`, `pipeline_router.py` |
| | `THINKLABS_MODEL_NAME` | `gemma-4-26b-a4b-it-4bit-MLX-VLM` | `pain_record_llm.py`, `pipeline_router.py` |
| | `GROQ_API_KEY` | `qwen/qwen3.6-27b` (extract) / `qwen/qwen-2.5-72b-instruct` (role-assign, meeting) | `pain_record_llm.py`, `pipeline_router.py` |
| | `OPENAI_API_KEY` | `gpt-4o-mini` (chỉ dùng trong extract/K-SOAP) | `pain_record_llm.py` |
| **ASR Engines** | `USE_ELEVENLABS` hoặc `use_elevenlabs` | `true`/`1`/`yes`/`on` để ưu tiên ElevenLabs mặc định | `asr_service.py` |
| | `ELEVENLABS_STT_KEY` hoặc `ELEVENLABS_API_KEY` | API key cho ElevenLabs Scribe | `asr_service.py` |
| | `ELEVENLABS_STT_MODEL` | `scribe_v1` | `asr_service.py` |
| | `VOICE_API_KEY` | API key Thinklabs Voice API, cần cho engine `gipformer_server` | `voice_api_client.py` |
| | `VOICE_API_BASE_URL` | `https://rhel-ai.ih1.thinklabs.com.vn/voice` (nội bộ: `http://10.0.1.70/voice`) | `voice_api_client.py` |
| | `ASR_DEFAULT_MODEL` | `zipformer` (nếu không dùng ElevenLabs) | `asr_service.py` |
| **PDF Fonts** | `PDF_FONT_REGULAR`, `PDF_FONT_BOLD` | Đường dẫn tuyệt đối tới file `.ttf` hỗ trợ tiếng Việt | `pdf_export_service.py` |

---

## 4. Bố Trí Thư Mục Mô Hình & Dữ Liệu Runtime

| Thư mục / Tệp | Trạng thái & Vai trò |
| :--- | :--- |
| `models/zipformer/` | Nơi đặt trọng số ONNX của Zipformer-30M (`int8/` hoặc `fp32/` + `tokens.txt`). *Hiện chưa có file trọng số trong repo.* |
| `models/gipformer/` | Nơi đặt trọng số ONNX của Gipformer-65M. *Hiện chỉ có `tokens.txt`, chưa có file `.onnx`.* |
| `models/diarization/` | Nơi đặt `diar_streaming_sortformer_4spk-v2.nemo` (nếu không có sẽ tải pretrained từ NVIDIA/HF khi có mạng). |
| `data/mediai.db` | CSDL SQLite chính (tự sinh khi khởi chạy lần đầu). |
| `outputs/recordings/` | File `.wav` 16kHz mono thu âm trực tiếp từ `/ws/doctor-live-exam`. |
| `outputs/uploads/` | File âm thanh tạm khi gọi `/api/v1/pipeline/asr` và `/asr-stream`. |
| `outputs/docx/`, `outputs/pdf/`, `outputs/json/` | Các file Word, PDF và JSON đã xuất. |
| `outputs/doctor_voiceprint.json` | File lưu vector đặc trưng MFCC của `DoctorVoiceprintService` (nếu dùng). |

---

## 5. Bộ Script Kiểm Thử, Tiện Ích & Sandbox

### 5.1. Thư mục `scripts/`
| Script | Mục đích |
| :--- | :--- |
| [scripts/test_api_keys.py](../scripts/test_api_keys.py) | Kiểm tra tính hợp lệ của các API key LLM trong `.env` (Thinklabs, Gemini, Groq, OpenAI...). |
| [scripts/test_db_persistence.py](../scripts/test_db_persistence.py) | Kiểm thử CRUD và persistence trên SQLite `db_manager.py`. |
| [scripts/test_doctor_stream_ws.py](../scripts/test_doctor_stream_ws.py) | Test end-to-end WebSocket `/ws/doctor-live-exam` qua `TestClient` với audio WAV cắt nhỏ. |
| [scripts/test_queue_sorting_and_walkin.py](../scripts/test_queue_sorting_and_walkin.py) | Test sắp xếp hàng đợi và luồng ca Khám Ngay (walk-in). |
| [scripts/test_walk_in_comprehensive.py](../scripts/test_walk_in_comprehensive.py) | Test `/api/v1/encounters/match-patient` và hoàn tất ca walk-in. |
| [scripts/fix_encounter_data.py](../scripts/fix_encounter_data.py) | Script xử lý dữ liệu một lần sửa các ca walk-in bị gắn nhầm bệnh nhân trong `data/mediai.db`. |
| [scripts/migrate_encounters_19pages.py](../scripts/migrate_encounters_19pages.py) | Script làm giàu dữ liệu form 19 trang cho các ca khám trong `data/mediai.db` từ `test_pdf_preview/mock_data.py`. |

### 5.2. Các thư mục Sandbox thử nghiệm
- **`test_pdf_preview/`**: Interactive Studio thử nghiệm render HTML & PDF 19 trang độc lập ([server.py](../test_pdf_preview/server.py) chạy trên cổng `8088`, [run_test.py](../test_pdf_preview/run_test.py)). **Lưu ý**: [db_manager.py](../src/services/db_manager.py) đang import trực tiếp `test_pdf_preview.mock_data` khi seed DB, vì vậy **không nên xóa thư mục `test_pdf_preview/`** nếu chưa tách `mock_data.py`.
- **`test_zipformer_30m/` & `test_gipformer_65m/`**: Bộ script benchmark, tải model và so sánh tốc độ/chất lượng hai mô hình ASR (`download_model.py`, `test_inference.py`, `compare_with_*.py`).

---

## 6. Lưu Ý Kỹ Thuật, Lỗ Hổng & Điểm Cần Cải Thiện

1. **Bảo mật & Phân quyền API**:
   - Cookie phiên `mediai_session` hiện chỉ chặn ở tầng web route (`/doctor`, `/m`). Toàn bộ `/api/*`, `/meeting`, và 2 WebSocket chưa có middleware kiểm tra đăng nhập.
   - Mật khẩu trong `auth_service.py` dùng `SHA-256 + salt` (nên nâng cấp lên `bcrypt` hoặc `argon2`), giới hạn tối thiểu chỉ 3 ký tự, và `SECRET_KEY` đang có chuỗi fallback cứng trong mã nguồn.
2. **Chênh lệch tên trường giữa Schema, LLM và PDF Export**:
   - `schema_pain_record.json` định nghĩa các ID như `vas_now`, `vas_strongest_4weeks`, `vas_average_4weeks`, `ruler_score`, `observation_content`, trong khi `pain_record_llm.py` hướng dẫn LLM trả về `vas_current`, `vas_max`, `vas_min`, `pain_scale_score`, `clinical_synthesis`.
   - `form_preview_service.py` có bảng `ALIASES` để hợp nhất khi render HTML A4, nhưng `pdf_export_service.py` chưa có bảng ánh xạ đầy đủ tương đương cho một số trường không có tiền tố.
3. **Tính năng chưa nối hết & Mã cũ tồn đọng**:
   - `doctor_voiceprint_service.py` đã có backend trích xuất MFCC 128 chiều nhưng chưa có endpoint API và UI đăng ký mẫu giọng bác sĩ.
   - 9 file HTML cũ ở gốc `src/templates/` (như `doctor_dashboard.html`, `assistant_dashboard.html`, `manager_dashboard.html`...) và `src/static/js/pain_record_renderer.js.bak` hiện không còn sử dụng.
4. **Độ trễ của tài liệu gốc**:
   - `README.md` và `TECH_STACK.md` ở thư mục gốc mới ghi nhận 4 routers, 3 services, 19 trang và Zipformer/Gemini/Groq/OpenAI — chưa cập nhật 10 routers/10 services, K-SOAP (20 trang), ElevenLabs, Gipformer, OpenRouter, Thinklabs và Meeting Studio như bộ tài liệu trong `docs/`.
