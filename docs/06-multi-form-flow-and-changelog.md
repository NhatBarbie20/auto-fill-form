# 06. Luồng Build Form Đa Biểu Mẫu & Nhật Ký Thay Đổi

Tài liệu này mô tả chi tiết **luồng build form & biên dịch System Prompt động** cho 30+ mẫu bệnh án (hợp nhất từ `D:\Form Generating`), quy trình mở rộng thêm biểu mẫu mới, cùng bảng tổng hợp toàn bộ các tệp tạo mới và chỉnh sửa trong hệ thống.

---

## 1. Luồng Build Form & Biên Dịch Prompt Tổng Thể

Kiến trúc chia làm 2 giai đoạn rõ ràng: **Chuẩn hóa đặc tả 3 tầng (Build-time)** và **Lắp ghép + Trích xuất + Xuất PDF (Runtime)**.

```mermaid
flowchart TD
    subgraph Sources["Nguồn Đầu Vào"]
        FG["D:\\Form Generating (29 mẫu TT32 + samples)"]
        PR["Bệnh án Đau 19 trang (schema_pain_record.json)"]
    end

    subgraph Build["Giai Đoạn Build Đặc Tả (scripts/build_forms_spec.py)"]
        POL["Tầng 1: src/forms/core/prompt_policies.json"]
        CAT["Tầng 2A: src/forms/core/field_catalog.json (275 trường chuẩn)"]
        BLK["Tầng 2B: src/forms/blocks/*.json (30 khối tái sử dụng)"]
        TPL["Tầng 3: src/forms/templates/*.json (30 mẫu) + registry.json"]
        VAL["Kiểm định: scripts/validate_forms_spec.py"]
    end

    subgraph Runtime["Giai Đoạn Chạy Thực Tế (Runtime)"]
        REG["FormRegistryService.resolve_form_schema(form_id)"]
        PB["PromptBuilder.build_system_prompt(form_id)"]
        LLM["PainRecordLLMService + validate_and_normalize_updates"]
        UI["UI Controller (PainRecordRenderer / GenericFormRenderer)"]
        PDF["Zero-Browser Server PDF (PyMuPDF fitz / fitz.Story / xelatex)"]
        DB["SQLite data/mediai.db (cột encounters.form_id)"]
    end

    FG --> Build
    PR --> Build
    POL --> PB
    CAT --> REG
    BLK --> REG
    TPL --> REG
    REG --> PB
    REG --> UI
    PB -->|"1 System Prompt gọn theo form_id"| LLM
    LLM -->|"updates đã chuẩn hóa"| UI
    UI -->|"form_data + form_id"| DB
    UI -->|"export-pdf"| PDF
    DB -->|"lịch sử / preview-html / pdf"| PDF
```

### Nguyên tắc tái sử dụng (Không viết prompt riêng cho từng trường)
1. **Tái sử dụng trường nguyên tử (`field_catalog.json`)**: Mỗi khái niệm dùng chung (như `patient.full_name`, `patient.dob`, `vitals.bp`, `clinical.allergies`, `clinical.treatment_plan`) chỉ định nghĩa **1 lần duy nhất** về kiểu dữ liệu, nhãn tiếng Việt, từ khóa đồng nghĩa và cờ cho phép suy luận (`allow_inference`).
2. **Ánh xạ linh hoạt sang từng form (`blocks/*.json`)**: Một trường trong catalog có thể trỏ sang `target_key` lồng nhau cho 29 mẫu Bộ Y tế (`hanhChinh.hoVaTen`) hoặc `target_key` phẳng cho Bệnh án Đau (`patient_name`).
3. **Biên dịch 1 System Prompt duy nhất theo `form_id` (`PromptBuilder`)**: Khi chọn biểu mẫu nào, hệ thống chỉ lấy đúng policy, quy tắc khối, danh mục trường, bảng ánh xạ và few-shot của form đó — vừa khử trùng lặp, vừa tránh rò rỉ trường chuyên khoa khác, vừa tiết kiệm token.

---

## 2. Luồng Tương Tác Runtime Chi Tiết (Từ Chọn Form Đến Xuất PDF)

```mermaid
sequenceDiagram
    participant Doc as "Bác sĩ (/doctor)"
    participant ExamJS as "doctor_exam.js / Controller"
    participant API as "FastAPI (/api/v1/forms, /ws, /encounters)"
    participant RegPB as "FormRegistry + PromptBuilder"
    participant LLM as "PainRecordLLM + Offline NLP"
    participant Render as "PyMuPDF / MohFormRenderService"
    participant DB as "SQLite (mediai.db)"

    Doc->>ExamJS: Chọn mẫu trên #examFormSelector (switchActiveForm)
    alt form_id == "30_benh_an_dau"
        ExamJS->>API: GET /api/pain-record/schema
        API-->>ExamJS: Khởi tạo PainRecordRenderer (19 trang + K-SOAP)
    else form_id != "30_benh_an_dau" (01..29 hoặc #31+)
        ExamJS->>API: GET /api/v1/forms/{form_id}/schema
        API->>RegPB: resolve_form_schema(form_id)
        RegPB-->>ExamJS: Khởi tạo GenericFormRenderer (nested dot-path)
    end

    Doc->>ExamJS: Ghi âm Live Mic / Upload Audio / Chat lâm sàng
    ExamJS->>API: WS /ws/doctor-live-exam?form_id=... hoặc POST /extract
    API->>RegPB: build_system_prompt(form_id) (cache RAM)
    RegPB-->>API: 1 System Prompt chuyên biệt cho form_id
    API->>LLM: Gọi LLM Chain (hoặc _rule_based_fallback_moh khi offline)
    LLM->>RegPB: validate_and_normalize_updates(form_id, updates)
    RegPB-->>ExamJS: updates hợp lệ + Grounding source_turn_ids
    ExamJS->>ExamJS: Điền tự động lên UI + hiệu ứng ai-glow-active

    Doc->>API: Bấm "Xuất PDF (Server)" -> POST /api/v1/forms/{form_id}/export-pdf
    API->>Render: PyMuPDF fitz.Story (01..29) hoặc PdfExportService (30)
    Render-->>Doc: Tải file .pdf trực tiếp (Zero-Browser)

    Doc->>API: Ký số -> POST /draft & POST /finalize (kèm form_id)
    API->>DB: Lưu encounters (form_id, form_data, transcript_turns)
```

---

## 3. Quy Trình Mở Rộng Cho Biểu Mẫu Mới (`#31+`)

Khi cần thêm một biểu mẫu y tế mới (ví dụ *Phiếu khám Tim mạch*, *Bệnh án Cấp cứu*):
1. Nếu có trường hoàn toàn mới chưa có trong hệ thống → bổ sung vào [field_catalog.json](../src/forms/core/field_catalog.json) hoặc khai báo thẳng trong `custom_fields` của template.
2. Nếu có nhóm trường mới dùng cho nhiều form → tạo thêm file block trong `src/forms/blocks/`.
3. Tạo 1 file JSON mới trong `src/forms/templates/<new_form_id>.json` khai báo `blocks` lắp ghép, `prompt_profile`, `render_engine` (`"moh_standard"` nếu dùng khung TT32 hoặc `"generic_v2"` cho form bảng tổng quát), rồi đăng ký vào [registry.json](../src/forms/registry.json).
4. **Không cần sửa code Python hay JavaScript**: `FormRegistryService`, `PromptBuilder`, API `/api/v1/forms/*`, `GenericFormRenderer`, và `MohFormRenderService` tự động nhận diện ngay.

---

## 4. Bảng Chi Tiết Toàn Bộ Các Thay Đổi (Changelog)

### 4.1. Các tệp & thư mục tạo mới

| Tệp / Thư mục | Vai trò & Thay đổi chính |
| :--- | :--- |
| `src/forms/core/prompt_policies.json` | Tầng 1: Chứa 6 policy dùng chung (`output_contract`, `temporal_axis`, `grounding_and_inference`, `asr_error_handling`, `pain_scales_strict_scoring`, `yhct_terminology`). |
| `src/forms/core/field_catalog.json` | Tầng 2A: Từ điển **275 trường nguyên tử chuẩn** dùng chung trên cả 30 biểu mẫu. |
| `src/forms/blocks/*.json` | Tầng 2B: **30 khối tái sử dụng** (24 khối Thông tư 32 + 6 khối trong `blocks/pain_record/`). |
| `src/forms/templates/*.json` & `src/forms/registry.json` | Tầng 3: 30 file cấu hình biểu mẫu + danh mục trung tâm [registry.json](../src/forms/registry.json). |
| `src/forms/examples/*.json` & `src/forms/samples/*.sample.json` | Ví dụ few-shot theo 6 `layout_group` và 30 bộ dữ liệu JSON mẫu (độc lập với ổ `D:\Form Generating`). |
| [src/services/form_registry_service.py](../src/services/form_registry_service.py) | Nạp registry/catalog/blocks/templates và resolve schema hoàn chỉnh cho từng `form_id`. |
| [src/services/prompt_builder.py](../src/services/prompt_builder.py) | Biên dịch 1 System Prompt duy nhất theo `form_id` (cache RAM), khử trùng lặp và hậu kiểm `validate_and_normalize_updates()`. |
| [src/services/moh_form_render_service.py](../src/services/moh_form_render_service.py) | Render HTML A4 (TT32 Nội trú, Ngoại trú, `generic_v2`) và xuất PDF Server-Side không dùng trình duyệt qua `PyMuPDF fitz.Story` + font TrueType tiếng Việt. |
| [src/services/moh_latex_service.py](../src/services/moh_latex_service.py) | Port từ `D:\Form Generating` hỗ trợ xuất `.tex` và biên dịch `xelatex` tùy chọn (`engine="latex"`). |
| [src/routers/forms_router.py](../src/routers/forms_router.py) | Cung cấp nhóm API `/api/v1/forms/*` (`list`, `pdf-engines`, `schema`, `compiled-prompt`, `extract`, `preview-html`, `export-pdf`, `export-latex`). |
| [src/static/js/generic_form_renderer.js](../src/static/js/generic_form_renderer.js) | UI Renderer động cho các mẫu `01`–`29` và form mở rộng `#31+` (nested dot-path, AI glow, grounding, TOC, sample fill). |
| [scripts/build_forms_spec.py](../scripts/build_forms_spec.py) | Sinh chuẩn JSON 3 tầng từ `D:\Form Generating` và schema Bệnh án Đau. |
| [scripts/validate_forms_spec.py](../scripts/validate_forms_spec.py) | Kiểm định 30/30 mẫu (ref, block, policy, không trùng `target_key`). |
| [scripts/check_pdf_engines.py](../scripts/check_pdf_engines.py) | Chẩn đoán trạng thái `PyMuPDF`, font tiếng Việt và `xelatex` trên máy cài đặt. |
| [scripts/test_multi_form_prompt_builder.py](../scripts/test_multi_form_prompt_builder.py) | Bộ test tự động kiểm tra PromptBuilder, validation, Offline NLP MoH, API `/api/v1/forms/*`, PDF và SQLite roundtrip. |
| [docs/example-compiled-form-03-truyen-nhiem.md](./example-compiled-form-03-truyen-nhiem.md) | Ví dụ trực quan dạng Markdown của form `03_truyen_nhiem` sau khi build (10 khối, 139 trường, System Prompt hoàn chỉnh, sample JSON). |

### 4.2. Các tệp hiện có đã chỉnh sửa

| Tệp | Thay đổi chi tiết |
| :--- | :--- |
| [requirements.txt](../requirements.txt) | Bổ sung `pymupdf>=1.24.0` để cài đủ engine PDF server-side bằng 1 lệnh `pip install -r requirements.txt`. |
| [main.py](../main.py) | Đăng ký `forms_router` vào ứng dụng FastAPI. |
| [src/services/pain_record_llm.py](../src/services/pain_record_llm.py) | Thêm `form_id` vào `extract_and_chat()` & các hàm `_call_*`, dùng `PromptBuilder` + `validate_and_normalize_updates()`, bổ sung `_rule_based_fallback_moh()` cho 29 mẫu TT32. |
| [src/services/db_manager.py](../src/services/db_manager.py) | Thêm cột `form_id TEXT DEFAULT '30_benh_an_dau'` vào `encounters` (+ migration `ALTER TABLE`), cập nhật SELECT/INSERT/UPDATE nháp/ký số/lịch sử, sửa `finalize_encounter` fallback `patient_id` từ draft. |
| [src/routers/doctor_stream_router.py](../src/routers/doctor_stream_router.py) | Nhận query `form_id` ở `/ws/doctor-live-exam`, truyền cho `extract_and_chat`, lưu nested path và `form_id` vào bản nháp. |
| [src/routers/pipeline_router.py](../src/routers/pipeline_router.py) | Thêm `form_id` vào `FormExtractRequest` (`/api/v1/pipeline/extract-form`), giới hạn chế độ `MOCK=true` chỉ áp cho `30_benh_an_dau`. |
| [src/routers/encounters_router.py](../src/routers/encounters_router.py) | Nhận `form_id` ở `/draft`, `/finalize`, `PUT /{id}`; điều phối `/preview-html` và `/pdf` theo `enc.form_id`. |
| [src/templates/doctor/index.html](../src/templates/doctor/index.html) | Nhúng `generic_form_renderer.js` và tăng query version cache-busting cho các script `doctor_*.js`. |
| [src/templates/doctor/views/queue_exam_view.html](../src/templates/doctor/views/queue_exam_view.html) | Thêm dropdown `#examFormSelector`, định tuyến TOC/chat/reset về `getActiveFormController()`, đổi nút in sang **Xuất PDF (Server)**. |
| [src/static/js/doctor/doctor_exam.js](../src/static/js/doctor/doctor_exam.js) | Thêm `activeFormId`, `getActiveFormController()`, `loadAvailableFormsSelector()`, `switchActiveForm()`, thay `printPDFDoc()` sang gọi `/api/v1/forms/{form_id}/export-pdf` (tải file PDF server-side). |
| [src/static/js/doctor/doctor_audio.js](../src/static/js/doctor/doctor_audio.js) | Gắn `form_id` vào WS & `extract-form`, cập nhật kết quả qua `getActiveFormController()`, chỉ chạy `KsoapPanel` cho `30_benh_an_dau`. |
| [src/static/js/doctor/doctor_modals.js](../src/static/js/doctor/doctor_modals.js) | Thu thập `formData` từ controller đang chọn và gửi kèm `form_id` khi lưu nháp & ký số. |
| [src/static/js/doctor/doctor_history.js](../src/static/js/doctor/doctor_history.js) | Tự nhận diện `encounter.form_id` trong modal xem/sửa lịch sử (dùng `GenericFormRenderer` cho mẫu `01`–`29`). |
| [docs/README.md](./README.md) & [docs/05-setup-operations-and-notes.md](./05-setup-operations-and-notes.md) | Cập nhật tài liệu kiến trúc đa biểu mẫu và hướng dẫn cài đặt PDF zero-browser. |

---

## 5. Ghi Nhận Cần Tinh Chỉnh Từ Kiểm Thử Thực Tế (`BN-2026-095` / `03_truyen_nhiem`)

Qua quá trình kiểm tra ca `BN-2026-095` (`03_truyen_nhiem`), có 4 điểm nhỏ nên tinh chỉnh ở bước kế tiếp:
1. Chuyển câu mô tả `vas` / `rating_level` / `beck_score` khỏi policy chung `output_contract` sang policy riêng `pain_scales_strict_scoring` để prompt của 29 mẫu Bộ Y tế sạch hơn nữa.
2. Truyền tóm tắt `current_form_data` vào `user_prompt` trong `PainRecordLLMService.extract_and_chat()` để LLM có sẵn ngữ cảnh bệnh nhân đã điền trước.
3. Sửa lookup bệnh nhân trong `switchActiveForm()` ở `doctor_exam.js` từ `window.DataManager?.findPatient?.(code)` (không tồn tại) sang `window.patientDatabase?.[code]` để không bị mất tuổi/giới/ngày sinh/sinh hiệu khi đổi biểu mẫu giữa ca khám.
4. Bổ sung trường `benhAn.hoiBenh.dichTe` hoặc gắn `vitals_extended` (`chieuCao`, `bmi`) cho `03_truyen_nhiem` nếu cần hiển thị riêng trên form.
