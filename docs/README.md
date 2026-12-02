# MediAI Auto-Fill Form & Doctor Portal — Bộ Tài Liệu Tổng Quan

Bộ tài liệu này mô tả kiến trúc thực tế, luồng xử lý AI, thiết kế cơ sở dữ liệu, danh mục API, cấu trúc biểu mẫu **Bệnh Án Đau 19 Trang Vinmec + Trang Tổng Hợp K-SOAP**, cũng như hướng dẫn cài đặt và vận hành hệ thống **MediAI Auto-Fill Form & Doctor Portal**.

> [!NOTE]
> Bộ tài liệu trong thư mục `docs/` được tổng hợp trực tiếp từ mã nguồn hiện tại của dự án và phản ánh đầy đủ các phân hệ đã mở rộng (Doctor Portal Desktop/Mobile, SQLite EMR, K-SOAP, PDF PyMuPDF, ElevenLabs/Gipformer ASR, Meeting Studio). Các tài liệu cũ tại thư mục gốc vẫn được giữ nguyên để tham chiếu.

---

## 1. Giới Thiệu Hệ Thống

**MediAI Auto-Fill Form & Doctor Portal** là ứng dụng web độc lập chạy mặc định tại `http://localhost:8005` (`main.py`), hỗ trợ bác sĩ và nhân viên y tế trong toàn bộ vòng đời buổi khám đau chuyên sâu:

1. **Bàn Khám Bác Sĩ (Desktop `/doctor` & Mobile `/m`)**:
   - Quản lý hàng đợi khám bệnh trong ngày, hồ sơ bệnh nhân, lịch hẹn tái khám và lịch sử ca khám.
   - Studio khám bệnh 2 khung (Split-pane kéo thả) hỗ trợ thu âm micro thời gian thực qua WebSocket, tải file audio hội thoại (`.wav`, `.mp3`, `.m4a`, `.webm`...), và trò chuyện/ra lệnh bằng văn bản lâm sàng.
2. **Tự Động Điền Bệnh Án Đau 19 Trang Chuẩn Vinmec (`VM - BS - V1 - 012`) & K-SOAP**:
   - Chuẩn hóa âm thanh `16kHz mono`, phân tách lượt nói (Diarization), phân vai Bác sĩ / Bệnh nhân / Người nhà và dùng AI LLM (hoặc bộ quy tắc Offline NLP dự phòng) để tự động điền vào **198 field ID duy nhất** và **13 nhóm Beck BDI (`A`–`M`)**.
   - Hỗ trợ **Grounding** (bấm vào trường dữ liệu để cuộn tới câu thoại gốc), phát sáng ô AI vừa điền, tự tính điểm các thang đo lâm sàng (`VAS`, `DN4`, `Budapest CRPS`, `Beck BDI`).
   - Sinh **Trang Tổng Hợp K-SOAP** phân trục thời gian *Quá khứ → Hiện tại → Tương lai* và chèn làm **Trang 2** khi xem trước A4 hoặc xuất PDF (tổng cộng **20 trang**).
3. **Meeting Studio (`/meeting`)**:
   - Thu âm cuộc họp trực tiếp (WebSocket kết hợp NeMo Sortformer + ASR theo từng lượt) hoặc tải file ghi âm, tổng hợp biên bản có cấu trúc (`overview`, `speaker_roles`, `key_points`, `decisions`, `action_items`) và xuất file Word (`.docx`).
4. **Kiến Trúc Đa Biểu Mẫu (30+ Mẫu Bệnh Án Chuẩn Bộ Y Tế TT32 & Bệnh Án Đau)**:
   - Chuẩn JSON 3 tầng tại `src/forms/` (`core/prompt_policies.json`, `core/field_catalog.json`, `blocks/*.json`, `templates/*.json`) tái sử dụng toàn bộ trường trùng lặp và build **1 System Prompt duy nhất** theo từng form qua `PromptBuilder`.
   - Xuất PDF Server-Side trực tiếp cho cả 30 mẫu bằng `PyMuPDF` (kèm tùy chọn `xelatex`), không phụ thuộc trình duyệt.

---

## 2. Tóm Tắt Công Nghệ Cốt Lõi

| Thành phần | Công nghệ / Triển khai thực tế | Tệp nguồn chính |
| :--- | :--- | :--- |
| **Web Backend** | Python 3.10+, FastAPI (`>=0.110.0`), Uvicorn ASGI, Jinja2, Pydantic v2 | [main.py](../main.py), [src/routers/](../src/routers/) |
| **Frontend** | Vanilla JS (ES6+ modular), HTML5, CSS3, Tailwind CDN (login) | [src/templates/](../src/templates/), [src/static/js/](../src/static/js/) |
| **Cơ sở dữ liệu** | SQLite (chế độ `WAL`, `foreign_keys=ON`) tại `data/mediai.db` | [db_manager.py](../src/services/db_manager.py) |
| **Nhận diện giọng nói (ASR)** | ElevenLabs Scribe v1 (Cloud), Zipformer-30M (Sherpa-ONNX), Gipformer-65M (Sherpa-ONNX) | [asr_service.py](../src/services/asr_service.py) |
| **Phân tách người nói (Diarization)** | NVIDIA NeMo Sortformer (`diar_streaming_sortformer_4spk-v2`) + fallback MFCC Voiceprint | [diarization_service.py](../src/services/diarization_service.py), [doctor_voiceprint_service.py](../src/services/doctor_voiceprint_service.py) |
| **AI LLM & Offline NLP** | OpenRouter (`gemini-2.5-flash`, `deepseek-chat`, `gemini-3.8-flash`), Google Gemini, Thinklabs Gateway, Groq, OpenAI + Regex Clinical NLP | [pain_record_llm.py](../src/services/pain_record_llm.py) |
| **Xuất tài liệu** | HTML A4 Preview (`FormPreviewService`), PDF 20 trang (`PyMuPDF / fitz`), Word `.docx` (`python-docx`), JSON | [form_preview_service.py](../src/services/form_preview_service.py), [pdf_export_service.py](../src/services/pdf_export_service.py), [docx_export_service.py](../src/services/docx_export_service.py) |

---

## 3. Mục Lục Tài Liệu Trong `docs/`

| Tài liệu | Nội dung chính | Đối tượng phù hợp |
| :--- | :--- | :--- |
| [01. Kiến trúc tổng thể](./01-architecture.md) | Sơ đồ hệ thống, vòng đời khởi động FastAPI, cấu trúc 10 routers / 10 services, kiến trúc Frontend Desktop/Mobile/Meeting, template cũ chưa dùng và luồng khám bệnh | Tech Lead, Backend/Frontend Dev, BA |
| [02. Hệ thống AI (ASR, Diarization, LLM & K-SOAP)](./02-ai-pipeline.md) | Luồng Live Mic WebSocket, Upload Audio 3 bước, Meeting Studio, cơ chế đa engine ASR, NeMo Sortformer & MFCC fallback, chuỗi ưu tiên LLM, Offline NLP và prompt phân trục thời gian | AI/ML Engineer, Backend Dev |
| [03. CSDL SQLite, Xác thực & Danh mục API](./03-api-and-database.md) | Sơ đồ ERD 5 bảng SQLite (`data/mediai.db`), cơ chế auth `SHA-256 + HMAC cookie`, phạm vi bảo vệ route và bảng tham chiếu toàn bộ REST API + WebSocket | Backend Dev, Frontend Dev, QA |
| [04. Biểu mẫu 19 trang, K-SOAP & Xuất tài liệu](./04-pain-record-and-ksoap.md) | Chi tiết 19 trang schema Vinmec (`VM - BS - V1 - 012`), cơ chế render & tự tính điểm (`VAS`, `DN4`, `Budapest`, `Beck BDI`), cấu trúc trang tổng hợp K-SOAP (Trang 2 → 20 trang) và so sánh định dạng xuất (HTML/PDF/Word/JSON) | Product/BA, Frontend Dev, Lâm sàng |
| [05. Cài đặt, Vận hành, Kiểm thử & Lưu ý kỹ thuật](./05-setup-operations-and-notes.md) | Hướng dẫn cài đặt (gồm lưu ý thiếu `pymupdf` trong `requirements.txt`), toàn bộ biến môi trường `.env`, vị trí model/lưu trữ, bộ script test & sandbox, và danh sách lỗ hổng/lưu ý kỹ thuật cần xử lý | DevOps, QA, Maintainer |
| [06. Luồng Build Form Đa Biểu Mẫu & Changelog](./06-multi-form-flow-and-changelog.md) | Sơ đồ luồng build chuẩn JSON 3 tầng, luồng tương tác runtime từ chọn form đến xuất PDF Server-Side, hướng dẫn thêm form mới (`#31+`) và danh sách chi tiết toàn bộ tệp tạo mới/chỉnh sửa | Tech Lead, Dev, BA |
| [Ví dụ thực tế: `03_truyen_nhiem` sau khi build](./example-compiled-form-03-truyen-nhiem.md) | Toàn bộ cấu trúc 10 khối / 139 trường, System Prompt hoàn chỉnh được `PromptBuilder` biên dịch và dữ liệu JSON mẫu cho Bệnh án Truyền nhiễm | Backend Dev, AI/Prompt Engineer, BA |

---

## 4. Tài Liệu Gốc Tại Thư Mục Root (Tham Chiếu Bổ Sung)

- [README.md](../README.md) — Giới thiệu ngắn gọn ban đầu của dự án.
- [TECH_STACK.md](../TECH_STACK.md) — Tổng quan công nghệ giai đoạn đầu.
- [HUONG_DAN_CHAY.md](../HUONG_DAN_CHAY.md) — Hướng dẫn cài đặt và chạy nhanh trên Windows.
- [HUONG_DAN_SU_DUNG.md](../HUONG_DAN_SU_DUNG.md) — Hướng dẫn thao tác giao diện Bàn Khám Bác Sĩ cho người dùng cuối.
