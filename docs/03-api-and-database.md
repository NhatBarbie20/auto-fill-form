# 03. Cơ Sở Dữ Liệu SQLite, Xác Thực & Danh Mục API

Tài liệu này mô tả chi tiết cấu trúc 5 bảng trong SQLite (`data/mediai.db`), cơ chế xác thực phiên làm việc của bác sĩ và toàn bộ REST API / WebSocket trên 10 routers của hệ thống.

---

## 1. Thiết Kế Cơ Sở Dữ Liệu SQLite ([db_manager.py](../src/services/db_manager.py))

- **Vị trí file CSDL**: `data/mediai.db` (tự động tạo thư mục `data/` và file DB khi gọi `init_db()` lúc khởi động server).
- **Cấu hình kết nối**: `PRAGMA journal_mode=WAL;`, `PRAGMA synchronous=NORMAL;`, `PRAGMA foreign_keys=ON;`, `timeout=30.0`.
- **Dữ liệu hạt giống (Seed data)**: Khi bảng `patients` đang trống (`COUNT(*) == 0`), `_seed_initial_data()` tự động nạp **3 bệnh nhân mẫu** (`BN-2026-089`, `BN-2026-090`, `BN-2026-091`), **4 ca khám đã ký số** (import dữ liệu bệnh án mẫu từ `test_pdf_preview/mock_data.py`), **3 lượt hàng đợi** và **3 lịch hẹn**.

### 1.1. Sơ Đồ Quan Hệ Thực Thể (ERD — 5 Bảng)

```mermaid
erDiagram
    patients ||--o{ encounters : "has encounters (ON DELETE CASCADE)"
    patients ||--o{ queue_items : "queues in (ON DELETE CASCADE)"
    encounters ||--o| queue_items : "links to (ON DELETE SET NULL)"
    patients ||--o{ appointments : "books (ON DELETE CASCADE)"

    patients {
        TEXT id PK
        TEXT name
        TEXT gender
        TEXT dob
        INTEGER age
        TEXT phone
        TEXT cccd
        TEXT insurance_code
        TEXT allergies
        TEXT chronic_diseases
        TEXT vitals_latest
        TEXT status
        TEXT profile_status
        INTEGER encounters_count
        TEXT created_at
        TEXT updated_at
    }

    encounters {
        TEXT id PK
        TEXT patient_id FK
        TEXT patient_name
        INTEGER is_walk_in
        TEXT doctor_name
        TEXT department
        TEXT visit_date
        TEXT diagnosis
        TEXT icd10
        TEXT vitals
        TEXT medications
        TEXT audio_path
        TEXT audio_duration
        TEXT transcript_turns
        TEXT form_data
        TEXT status
        TEXT signed_at
        TEXT created_at
        TEXT updated_at
    }

    queue_items {
        INTEGER id PK
        INTEGER queue_order
        TEXT patient_id FK
        TEXT encounter_id FK
        TEXT reason
        TEXT fee
        TEXT type
        TEXT status
        TEXT created_at
        TEXT updated_at
    }

    appointments {
        TEXT id PK
        TEXT patient_id FK
        TEXT doctor_name
        TEXT specialty
        TEXT appt_date
        TEXT appt_time
        TEXT reason
        TEXT fee
        TEXT status
        TEXT notes
        TEXT created_at
        TEXT updated_at
    }

    users {
        TEXT id PK
        TEXT username UK
        TEXT password_hash
        TEXT salt
        TEXT full_name
        TEXT short_name
        TEXT department
        TEXT room
        TEXT created_at
    }
```

### 1.2. Ý Nghĩa Các Trường Đáng Chú Ý
- **`patients`**: Lưu hành chính đầy đủ (gồm thông tin người thân `rel_*`, mã BHYT `insurance_code`, `vitals_latest` dạng JSON string). Trường `profile_status` phân biệt hồ sơ đầy đủ (`complete`) và hồ sơ tạm cho bệnh nhân khám vãng lai (`walk_in_pending`).
- **`encounters`**: Lưu toàn bộ ca khám. Các cột JSON gồm `transcript_turns` (mảng câu thoại kèm `speaker_id`, `role_display`, `start`, `end`, `text`), `form_data` (object 19 trang + `ksoap_summary` nếu có), và `vitals`. `status` nhận giá trị `draft` hoặc `signed`. `is_walk_in = 1` đánh dấu ca Khám Ngay chưa định danh đầy đủ, cho phép đối chiếu trùng (`match-patient`) hoặc ghép sang hồ sơ khác (`relink`).
- **`queue_items`**: Hàng đợi trong ngày với `status` (`waiting`, `in_progress`, `completed`) và `type` (`general`, `walk_in`, ...).
- **`appointments`**: Lịch hẹn khám (`confirmed`, `cancelled`, ...).
- **`users`**: Tài khoản bác sĩ (`DOC-XXXXXX`), tự động chuẩn hóa tên (`BS. ...`) và sinh `short_name` hiển thị trên Mobile/Badge.

---

## 2. Cơ Chế Xác Thực ([auth_service.py](../src/services/auth_service.py) & [auth_router.py](../src/routers/auth_router.py))

- **Mật khẩu**: Băm bằng `SHA-256(password + salt)` với `salt = secrets.token_hex(16)`, đối chiếu bằng `hmac.compare_digest`. Yêu cầu tối thiểu khi đăng ký: `username >= 2` ký tự, `password >= 3` ký tự.
- **Token phiên làm việc**: Payload JSON `{"uid", "usr", "exp"}` mã hóa Base64URL + chữ ký `HMAC-SHA256` bằng `SECRET_KEY` (mặc định nếu chưa đặt env: `"mediai-standalone-doctor-secret-key-2026"`).
- **Truyền tải & Thời hạn**:
  - Cookie `HttpOnly` tên `mediai_session` (`samesite="lax"`): hạn **1 ngày** (hoặc **14 ngày** nếu `remember=True`; hàm `create_session_token` có mặc định `SESSION_EXPIRY_DAYS = 7`).
  - Hoặc header `Authorization: Bearer <token>`.
- **Phạm vi kiểm tra hiện tại**:
  - Đang bảo vệ các route web `/doctor`, `/m`, `/mobile` (chưa đăng nhập sẽ redirect về `/login?next=...`) và `/api/v1/auth/me` (trả `401`).
  - Các nhóm `/api/*` nghiệp vụ, `/meeting`, và 2 WebSocket hiện **chưa** bắt buộc middleware xác thực phiên.

---

## 3. Danh Mục Endpoint REST API & WebSocket

### 3.1. Web Views (`web_router.py`)
| Method | Đường dẫn | Mô tả |
| :--- | :--- | :--- |
| `GET` | `/login` | Trang đăng nhập & đăng ký bác sĩ (`login.html`). Nếu đã có phiên hợp lệ tự chuyển hướng theo `next` hoặc thiết bị (`/m` vs `/doctor`). |
| `GET` | `/` | Điều hướng thông minh: chưa đăng nhập → `/login`; đã đăng nhập → `/m` (nếu mobile `User-Agent`) hoặc `/doctor`. |
| `GET` | `/doctor` | Bàn Khám Bác Sĩ Desktop (`doctor/index.html`, yêu cầu đăng nhập). |
| `GET` | `/m`, `/mobile` | Bàn Khám Bác Sĩ Mobile (`mobile/index.html`, yêu cầu đăng nhập). |
| `GET` | `/mobile-preview` | Phục vụ trang xem trước `preview_mobile.html` độc lập ở thư mục gốc. |
| `GET` | `/meeting` | Giao diện Meeting Studio (`meeting/index.html`). |

### 3.2. Xác thực (`auth_router.py` — prefix `/api/v1/auth`)
| Method | Đường dẫn | Tham số / Body chính | Mô tả |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/auth/register` | `full_name`, `department`, `username`, `password`, `room?` | Tạo tài khoản bác sĩ, cấp cookie `mediai_session` và trả về `token`. |
| `POST` | `/api/v1/auth/login` | `username`, `password`, `remember?` | Đăng nhập, đặt cookie `mediai_session` (1 hoặc 14 ngày) và trả về `token`. |
| `POST` | `/api/v1/auth/logout` | — | Xóa cookie `mediai_session`. |
| `GET` | `/api/v1/auth/me` | Cookie hoặc `Bearer token` | Trả về thông tin bác sĩ đang đăng nhập hoặc `401`. |

### 3.3. Biểu mẫu Bệnh Án Đau 19 Trang (`pain_record_router.py` — prefix `/api/pain-record` + `main.py`)
| Method | Đường dẫn | Tham số / Body chính | Mô tả |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/pain-record/schema` | — | Trả về toàn bộ JSON `src/form-template/schema_pain_record.json`. |
| `GET` | `/api/pain-record/providers` | — | Kiểm tra trạng thái cấu hình key của các nhà cung cấp LLM. |
| `POST` | `/api/pain-record/extract`, `/api/pain-record/chat` | `message`, `current_form_data?`, `custom_provider?`, `custom_key?` | Trích xuất văn bản lâm sàng điền form 19 trang (hoặc trả mock nếu `MOCK=true`). |
| `GET` | `/api/pain-record/samples` | — | Trả về 5 đoạn hội thoại lâm sàng mẫu (`SAMPLE_PROMPTS`). |
| `POST` | `/api/pain-record/export` | `patient_id?`, `form_data` | Lưu JSON chuẩn `MedicalPainRecordSchema/v1` vào `outputs/json/`. |
| `POST` | `/api/pain-record/preview-html` | `form_data?`, `page?` (`0` = tất cả) | Render HTML A4 Preview (kèm K-SOAP ở Trang 2 nếu có). |
| `POST` | `/api/pain-record/export-pdf` | `patient_id?`, `form_data?` | Tạo file PDF bằng PyMuPDF và trả về `FileResponse` (`application/pdf`). |
| `GET` | `/api/pain-record/image/{image_name}`, `/api/image/{image_name}` | `image_name` | Trả về ảnh giải phẫu PNG từ `src/static/assets/medical_images/` (fallback `test_pdf_preview/assets/`). |

### 3.4. Pipeline AI & Meeting Studio (`pipeline_router.py` — prefix `/api/v1/pipeline`)
| Method / Protocol | Đường dẫn | Đầu vào / Sự kiện | Mô tả |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/pipeline/asr` | Multipart `file` | Bước 1: Chuẩn hóa 16kHz WAV, chạy NeMo Sortformer + ASR, trả `raw_turns`. |
| `POST` | `/api/v1/pipeline/role-assign` | `raw_turns`, `custom_provider?`, `custom_key?` | Bước 2: Phân vai `consultant` / `customer` / `family`. |
| `POST` | `/api/v1/pipeline/extract-form` | `labeled_turns`, `patient_id?`, `current_form_data?`, `custom_provider?`, `custom_key?` | Bước 3: Bóc tách form 19 trang kèm câu bằng chứng `source_turn_ids` (có xét `MOCK=true`). |
| `POST` | `/api/v1/pipeline/ksoap-summary` | `labeled_turns`, `form_data?` | Bước 3b: Sinh trang tổng hợp K-SOAP từ hội thoại + bệnh án. |
| `POST` | `/api/v1/pipeline/export-word` | `patient_id?`, `doctor?`, `filled_form`, `raw_turns?` | Bước 4: Xuất file Word tóm tắt (`.docx`) vào `outputs/docx/`. |
| `POST` | `/api/v1/pipeline/asr-stream` | Multipart `file`, `custom_provider?`, `current_form_data?` | Stream SSE (`text/event-stream`) phiên âm & trích xuất từng chunk. |
| `POST` | `/api/v1/pipeline/meeting-summary` | `turns` | Sinh bản tóm tắt cuộc họp (`title`, `overview`, `speaker_roles`, `key_points`, `decisions`, `action_items`). |
| `POST` | `/api/v1/pipeline/meeting-export-word` | `summary`, `turns?` | Xuất biên bản cuộc họp ra file Word (`.docx`). |
| `WS` | `/api/v1/pipeline/ws/meeting-live` | Binary WAV chunks + JSON `{"action": "stop"\|"final_flush"\|"ping"}` | Diarization (`StreamingSortformerSession`) + ASR live theo từng lượt; trả `turn_finalized`, `summarizing`, `summary_ready`. |

### 3.5. Live Micro Bàn Khám (`doctor_stream_router.py`)
| Protocol | Đường dẫn | Query / Sự kiện | Mô tả |
| :--- | :--- | :--- | :--- |
| `WS` | `/ws/doctor-live-exam` | Query `patient_id`, `encounter_id?`, `form_id?`, `resume?` | Nhận binary WAV 16kHz mono từng câu nói; ghi nối file `outputs/recordings/{encounter_id}.wav`; giải mã ASR; auto trích xuất LLM tối đa mỗi 20s khi có câu mới; trả `turn_finalized`, `extraction_started`, `form_extracted`, `exam_completed`, `pong`; nhận JSON `final_flush` / `ping`. |

### 3.6. Bệnh Nhân, Ca Khám, Hàng Đợi, Lịch Hẹn & Cài Đặt
- **Patients (`/api/v1/patients` — `patients_router.py`)**:
  - `GET /api/v1/patients/`: Lọc theo `search`, `gender`, `allergy`, `profile_status` (mặc định `"complete"`).
  - `POST /api/v1/patients/`: Tạo mới hoặc cập nhật (upsert) bệnh nhân.
  - `GET /api/v1/patients/{patient_id}` & `PUT /api/v1/patients/{patient_id}`: Xem và cập nhật chi tiết hồ sơ.
  - `POST /api/v1/patients/{patient_id}/examinations`: Tạo nháp và ký số ngay (endpoint tương thích).
- **Encounters (`/api/v1/encounters` — `encounters_router.py`)**:
  - `GET /api/v1/encounters/match-patient?name=...&phone=...`: Tìm bệnh nhân cũ gợi ý ghép cho ca vãng lai.
  - `GET /api/v1/encounters/`: Lọc theo `patient_id`, `icd10`, `status`.
  - `GET /api/v1/encounters/{encounter_id}`: Chi tiết ca khám kèm JSON đã parse (`form_data_parsed`, `turns_parsed`).
  - `POST /api/v1/encounters/draft`: Autosave bản nháp ca khám.
  - `POST /api/v1/encounters/{encounter_id}/finalize`: Ký số khóa sổ ca khám, giữ `ksoap_summary` nếu đã có và đặt background task `ensure_ksoap_summary`.
  - `POST /api/v1/encounters/{encounter_id}/relink`: Chuyển ca khám sang `target_patient_id`.
  - `PUT /api/v1/encounters/{encounter_id}`: Cập nhật `form_data`, `diagnosis`, `icd10`, `vitals`, `medications` từ màn hình lịch sử.
  - `GET /api/v1/encounters/{encounter_id}/audio`: Tải/phát file `.wav` ghi âm.
  - `GET /api/v1/encounters/{encounter_id}/preview-html`: Render HTML A4 Preview từ dữ liệu đã lưu.
  - `GET /api/v1/encounters/{encounter_id}/pdf`: Bảo đảm đã sinh K-SOAP (nếu ca `signed`), xuất và tải PDF.
- **Queue (`/api/v1/queue` — `queue_router.py`)**:
  - `GET /api/v1/queue/?today_only=true`: Trả `{kpi: {waiting, in_progress, completed}, items}`.
  - `POST /api/v1/queue/`, `PUT /api/v1/queue/{queue_id}/status`, `DELETE /api/v1/queue/{queue_id}`.
- **Appointments (`/api/v1/appointments` — `appointments_router.py`)**:
  - `GET /api/v1/appointments/` (lọc `date`, `status`, `specialty`), `POST /api/v1/appointments/`, `PUT /api/v1/appointments/{appt_id}`, `DELETE /api/v1/appointments/{appt_id}` (chuyển `status='cancelled'`).
- **Settings (`/api/v1/settings` — `settings_router.py`)**:
  - `GET /api/v1/settings/asr`: Trả `active_model`, `active_model_name`, danh sách trạng thái `models`.
  - `POST /api/v1/settings/asr`: Đổi engine ASR (`elevenlabs`, `zipformer`, `gipformer`, `gipformer_server`).
