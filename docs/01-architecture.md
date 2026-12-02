# 01. Kiến Trúc Tổng Thể Hệ Thống

Tài liệu này trình bày bức tranh kiến trúc tổng quan của **MediAI Auto-Fill Form & Doctor Portal**, bao gồm mô hình phân tầng Backend–Frontend, vòng đời khởi động ứng dụng trong [main.py](../main.py), tổ chức mã nguồn và hành trình người dùng chính.

---

## 1. Sơ Đồ Kiến Trúc Tổng Quan

```mermaid
flowchart TD
    subgraph Client["Trình duyệt người dùng"]
        LoginUI["Đăng nhập (/login)"]
        DoctorUI["Doctor Portal Desktop (/doctor)"]
        MobileUI["Mobile Doctor Portal (/m, /mobile)"]
        MeetingUI["Meeting Studio (/meeting)"]
    end

    subgraph Backend["FastAPI Server (main.py - cổng 8005)"]
        WebR["Web Views Router"]
        AuthR["Auth Router (/api/v1/auth)"]
        EmrR["EMR Routers: Patients / Encounters / Queue / Appointments"]
        PipeR["Pipeline & Settings Routers (/api/v1/pipeline, /settings)"]
        FormR["Pain Record Router (/api/pain-record)"]
        WsDoc["WebSocket /ws/doctor-live-exam"]
        WsMeet["WebSocket /api/v1/pipeline/ws/meeting-live"]
    end

    subgraph Services["Tầng Nghiệp Vụ & AI (src/services/)"]
        DB["db_manager.py + auth_service.py"]
        Audio["audio_utils.py + asr_service.py"]
        Diar["diarization_service.py + doctor_voiceprint_service.py"]
        LLM["pain_record_llm.py (LLM Chain + Offline NLP)"]
        Export["form_preview_service.py / pdf_export_service.py / docx_export_service.py"]
    end

    subgraph Storage["Lưu trữ & Mô hình cục bộ"]
        SQLite["SQLite WAL (data/mediai.db)"]
        Outputs["outputs/ (docx, json, pdf, recordings, uploads)"]
        Models["models/ (zipformer, gipformer, diarization)"]
    end

    subgraph Cloud["Dịch vụ AI Cloud (tùy cấu hình .env)"]
        Eleven["ElevenLabs Scribe v1"]
        LLMs["OpenRouter / Google Gemini / Thinklabs / Groq / OpenAI"]
    end

    LoginUI --> AuthR
    DoctorUI --> WebR
    DoctorUI --> EmrR
    DoctorUI --> PipeR
    DoctorUI --> FormR
    DoctorUI --> WsDoc
    MobileUI --> EmrR
    MobileUI --> FormR
    MobileUI --> WsDoc
    MeetingUI --> PipeR
    MeetingUI --> WsMeet

    AuthR --> DB
    EmrR --> DB
    EmrR --> Export
    EmrR --> LLM
    FormR --> LLM
    FormR --> Export
    PipeR --> Audio
    PipeR --> Diar
    PipeR --> LLM
    PipeR --> Export
    WsDoc --> Audio
    WsDoc --> LLM
    WsDoc --> DB
    WsMeet --> Diar
    WsMeet --> Audio

    DB --> SQLite
    Export --> Outputs
    Audio --> Models
    Diar --> Models
    Audio --> Eleven
    LLM --> LLMs
```

---

## 2. Vòng Đời Khởi Động & Cấu Hình Entrypoint (`main.py`)

Điểm khởi chạy duy nhất của server là [main.py](../main.py), sử dụng `FastAPI` kết hợp `CORSMiddleware` (`allow_origins=["*"]`) và chạy mặc định qua `uvicorn` tại `0.0.0.0:8005` (`reload=True` khi chạy trực tiếp `python main.py`).

### Chuỗi `lifespan` khi khởi động:
1. **Khởi tạo CSDL đồng bộ**: Gọi `init_db()` từ [db_manager.py](../src/services/db_manager.py) để tạo thư mục `data/`, khởi tạo file `data/mediai.db` ở chế độ `WAL`, chạy migration cột bảng cũ (nếu có), đồng bộ `encounters_count` và nạp seed data mẫu nếu bảng `patients` trống.
2. **Nạp trước mô hình AI bất đồng bộ**: Tạo một `threading.Thread(..., daemon=True)` chạy nền (`background_preload`) để server mở cổng `< 1s` mà không bị nghẽn:
   - Nạp **NeMo Sortformer** qua `preload_diar_model()` ([diarization_service.py](../src/services/diarization_service.py)).
   - Nạp mô hình **ASR mặc định** qua `preload_asr_model()` ([asr_service.py](../src/services/asr_service.py)).
3. **Mount thư mục tĩnh & đầu ra**:
   - Tạo sẵn `outputs/docx`, `outputs/json`, `outputs/recordings`.
   - Mount `/static` → `src/static` và `/outputs` → `outputs`.
4. **Đăng ký 10 routers & endpoint ảnh y khoa**:
   - Gắn 10 router trong `src/routers/` và route `GET /api/image/{image_name}` phục vụ ảnh PNG giải phẫu từ `src/static/assets/medical_images/` (fallback sang `test_pdf_preview/assets/`).
   - Bắt lỗi `RequestValidationError` trả về HTTP `422` kèm log chi tiết trường bị lỗi ra console.

---

## 3. Cấu Trúc Backend (`src/routers/` & `src/services/`)

### 3.1. Nhóm 10 Routers (`src/routers/`)
- **Giao diện Web & Xác thực**:
  - [web_router.py](../src/routers/web_router.py): Render Jinja2 cho `/login`, `/`, `/doctor`, `/m` (`/mobile`), `/mobile-preview`, `/meeting` và điều hướng thông minh theo `User-Agent` (mobile vs desktop).
  - [auth_router.py](../src/routers/auth_router.py): `/api/v1/auth/*` xử lý đăng ký, đăng nhập, đăng xuất và `/me`.
- **Xử lý Giọng nói & AI Pipeline**:
  - [doctor_stream_router.py](../src/routers/doctor_stream_router.py): WebSocket `/ws/doctor-live-exam` cho micro thời gian thực trên Bàn khám.
  - [pipeline_router.py](../src/routers/pipeline_router.py): `/api/v1/pipeline/*` cho pipeline tách bước (`/asr`, `/role-assign`, `/extract-form`, `/ksoap-summary`, `/export-word`, `/asr-stream`) và cụm Meeting Studio (`/meeting-summary`, `/meeting-export-word`, `/ws/meeting-live`).
  - [pain_record_router.py](../src/routers/pain_record_router.py): `/api/pain-record/*` phục vụ schema 19 trang, kiểm tra LLM providers, chat trích xuất, xuất JSON, HTML A4 preview và PDF.
  - [settings_router.py](../src/routers/settings_router.py): `/api/v1/settings/asr` xem và chuyển nóng engine ASR.
- **Quản lý Nghiệp vụ EMR**:
  - [patients_router.py](../src/routers/patients_router.py): `/api/v1/patients/*` CRUD hồ sơ bệnh nhân.
  - [encounters_router.py](../src/routers/encounters_router.py): `/api/v1/encounters/*` lưu nháp, ký số (`finalize`), gợi ý trùng bệnh nhân (`match-patient`), ghép ca vãng lai (`relink`), cập nhật lịch sử, phát WAV ghi âm, xem HTML A4 và tải PDF.
  - [queue_router.py](../src/routers/queue_router.py): `/api/v1/queue/*` quản lý hàng đợi khám và thống kê KPI.
  - [appointments_router.py](../src/routers/appointments_router.py): `/api/v1/appointments/*` quản lý lịch hẹn khám/tái khám.

### 3.2. Nhóm 10 Services (`src/services/`)
- `db_manager.py`: Kết nối SQLite, schema 5 bảng, seed data, CRUD bệnh nhân/ca khám/hàng đợi/lịch hẹn, fuzzy match và relink ca vãng lai.
- `auth_service.py`: Hash mật khẩu `SHA-256 + salt`, tạo/xác thực token phiên ký `HMAC-SHA256`.
- `audio_utils.py`: Chuẩn hóa file audio đầu vào về `16kHz mono PCM-16 WAV` (`ffmpeg` → `pydub` → `soundfile + numpy`).
- `asr_service.py`: Điều phối 3 engine ASR (`elevenlabs`, `zipformer`, `gipformer`), chia chunk theo năng lượng VAD và streaming SSE.
- `diarization_service.py`: Phân tách người nói bằng NVIDIA NeMo Sortformer (batch & sliding window 45s) kèm fallback MFCC clustering.
- `doctor_voiceprint_service.py`: Trích xuất vector MFCC 128 chiều và tính độ tương đồng cosine.
- `pain_record_llm.py`: Chuỗi fallback 7 cấu hình LLM (OpenRouter, Google Gemini, Thinklabs, Groq, OpenAI) + Offline Rule-based NLP + sinh K-SOAP + phân vai thoại.
- `form_preview_service.py`: Render HTML A4 chuẩn Vinmec (tự động chèn K-SOAP ở Trang 2, nhúng base64 ảnh y khoa, thanh công cụ zoom/màu mực).
- `pdf_export_service.py`: Render PDF 20 trang trực tiếp bằng PyMuPDF (`fitz`).
- `docx_export_service.py`: Xuất Word `.docx` tóm tắt 4 mục cho ca khám hoặc biên bản cuộc họp Meeting Studio.

---

## 4. Kiến Trúc Frontend (`src/templates/` & `src/static/`)

Frontend không sử dụng framework SPA (React/Vue) mà được xây dựng bằng **Jinja2 templates** kết hợp **Vanilla JS (ES6+) chia module** và Pure CSS.

### 4.1. Các giao diện đang hoạt động
1. **Đăng nhập / Đăng ký ([login.html](../src/templates/login.html))**:
   - Giao diện Tailwind CSS, gọi `/api/v1/auth/login` hoặc `/api/v1/auth/register`, lưu thông tin hiển thị vào `localStorage` (`mediai_current_doctor`) và chuyển hướng tới `/doctor` hoặc `/m`.
2. **Bàn Khám Bác Sĩ Desktop ([src/templates/doctor/index.html](../src/templates/doctor/index.html))**:
   - Tổ chức tách lớp rõ ràng:
     - `components/sidebar.html`: Thanh điều hướng trái thu gọn/mở rộng, chuyển tab nội bộ, liên kết nhanh sang `/meeting` và `/m`.
     - `views/`: 4 màn hình chính (`queue_exam_view.html`, `patients_view.html`, `schedule_view.html`, `history_view.html`).
     - `modals/`: 8 modal nghiệp vụ (tiếp nhận toàn diện 4 phần, cài đặt ASR/VAD & ký số, thêm nhanh vào hàng đợi, xem/sửa hồ sơ bệnh nhân, lịch sử ca khám + phát audio, xem/sửa bệnh án lịch sử, đặt lịch hẹn, xem trước/xuất bản A4).
   - Điều khiển bởi 10 module JS trong `src/static/js/doctor/`:
     - `doctor_state.js`: Kho dữ liệu in-memory và `DataManager` đồng bộ API từ SQLite.
     - `doctor_main.js`: Điều hướng view, exit guard khi rời buổi khám, đăng xuất.
     - `doctor_audio.js`: Thu âm micro (RMS VAD phía client), streaming WebSocket `/ws/doctor-live-exam`, pipeline upload file 3 bước và trình phát sóng âm thanh.
     - `doctor_ksoap.js`: Quản lý và render thẻ K-SOAP ở Trang 2 (`#ksoap_page_section`).
     - `doctor_exam.js`: Vòng đời studio khám, vạch kéo split-pane, Smart Match bệnh nhân vãng lai, A4 preview và xuất Word/PDF/JSON/Text.
     - `doctor_modals.js`: Cài đặt ASR/VAD, tính BMI, lưu nháp và ký số hoàn tất (`confirmFinalizeExam`).
     - `doctor_queue.js`, `doctor_patients.js`, `doctor_schedule.js`, `doctor_history.js`: Quản lý từng phân hệ nghiệp vụ tương ứng.
3. **Bàn Khám Mobile ([src/templates/mobile/index.html](../src/templates/mobile/index.html) & [mobile_doctor.js](../src/static/js/mobile/mobile_doctor.js))**:
   - Giao diện di động riêng với 4 tab dưới đáy (Hàng đợi, Bệnh nhân, Lịch hẹn, Lịch sử), studio 2 tab (Audio / Biểu mẫu 19 trang + A4 Preview) và bottom sheets.
4. **Meeting Studio ([src/templates/meeting/index.html](../src/templates/meeting/index.html) & [meeting_studio.js](../src/static/js/meeting/meeting_studio.js))**:
   - Giao diện 2 cột độc lập: cột trái hiển thị luồng hội thoại theo từng người nói; cột phải hiển thị bản tóm tắt cuộc họp (click `key_points` để nhảy tới câu thoại gốc), sao chép và xuất Word.
5. **Engine Biểu Mẫu Dùng Chung ([pain_record_renderer.js](../src/static/js/pain_record_renderer.js))**:
   - Class `PainRecordRenderer` đọc schema 19 trang, hỗ trợ nhiều instance song song (`painRecordApp` khi đang khám và `histPainRecordApp` khi xem/sửa ca lịch sử).

### 4.2. Các template cũ không còn được phục vụ
Các tệp HTML nằm trực tiếp dưới `src/templates/` như `doctor_dashboard.html` (bản monolithic 278 KB cũ), `assistant_dashboard.html`, `manager_dashboard.html`, `autofill_demo.html`, `autofill_roles_preview.html`, `patient_detail.html`, `patients.html`, `silero_mic.html`, `tts_dashboard.html` hiện **không được bất kỳ router nào tham chiếu**.

---

## 5. Luồng Nghiệp Vụ Khám Bệnh Chính (Doctor Portal)

```mermaid
flowchart LR
    A["Đăng nhập (/login)"] --> B["Hàng đợi hoặc Tạo ca Khám Ngay"]
    B --> C["Active Exam Studio (2 khung)"]
    C --> D1["Live Mic (WS /ws/doctor-live-exam)"]
    C --> D2["Upload Audio (ASR -> Role -> Extract)"]
    C --> D3["Chat lâm sàng / Nhập tay 19 trang"]
    D1 --> E["Cập nhật Form 19 trang + AI Glow + Grounding"]
    D2 --> E
    D3 --> E
    E --> F["Sinh Trang Tổng Hợp K-SOAP (Trang 2)"]
    F --> G["Xem trước A4 / Xuất PDF, Word, JSON"]
    G --> H["Ký số & Lưu EMR (Finalize)"]
    H --> I["Lịch sử ca khám (Nghe audio, Sửa form, Ghép BN vãng lai)"]
```
