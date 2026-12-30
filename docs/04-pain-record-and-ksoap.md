# 04. Biểu Mẫu Bệnh Án Đau 19 Trang, Trang K-SOAP & Xuất Tài Liệu

Tài liệu này mô tả cấu trúc biểu mẫu **Bệnh Án Đau 19 Trang Vinmec**, cơ chế render và tự động tính điểm trên giao diện, cấu trúc **Trang Tổng Hợp K-SOAP (Trang 2 → tổng 20 trang)** và các định dạng xuất tài liệu.

---

## 1. Cấu Trúc Schema 19 Trang ([schema_pain_record.json](../src/form-template/schema_pain_record.json))

- **Chuẩn schema**: `$schema = "MedicalPainRecordSchema/v1"`, mã biểu mẫu `form_code = "VM - BS - V1 - 012"`, `total_pages = 19`.
- **Quy mô trường dữ liệu**: **198 field ID duy nhất** (200 mục có `id` rải qua `fields`, `rows`, `options`, `vas_bars`, `patient_interrogation`/`physician_examination`, `categories`, `etiological_factors`) cộng thêm **13 nhóm Beck BDI (`A`–`M`)** (ánh xạ thành `beck_group_a` .. `beck_group_m` trên UI và LLM).

| Trang | Tiêu đề (Tiếng Việt) | Nội dung & Thành phần đặc biệt |
| :---: | :--- | :--- |
| **1** | Bệnh án đau & Thông tin người bệnh | Hành chính bệnh nhân, bác sĩ, khoa phòng, mã PID, ngày khám (`patient_name`, `pid`, `dob`, `age`, `gender`, `phone`, `address`, `doctor_name`...) |
| **2** | Tiền sử bệnh & Thuốc | Bệnh nền, tiền sử phẫu thuật/biến chứng, dị ứng, thuốc đang dùng & liều lượng, từng khám đau trước đây hay chưa |
| **3** | Bệnh sử đau & Miêu tả cơn đau hiện tại | Thời điểm khởi phát, diễn biến, vị trí đau, tính chất đau (bỏng rát, điện giật, nhói, co thắt...), yếu tố tăng/giảm |
| **4** | Cuộc sống hàng ngày & Chất lượng sống | Ảnh hưởng tới giấc ngủ, công việc, tâm trạng, sinh hoạt, vận động hàng ngày |
| **5** | Đo cường độ đau (Thang điểm VAS) | Thanh trượt **VAS 0–10** (`vas_score` / hiện tại, mạnh nhất 4 tuần, trung bình 4 tuần) |
| **6** | Bảng đánh giá các đặc tính cơn đau | Bảng 7 dòng đánh giá mức độ `0–5` (tự động tính tổng quy đổi theo hệ số trên UI) |
| **7** | Diễn tiến cơn đau, Thước phân loại & Sơ đồ cơ thể | 4 mẫu đồ thị diễn tiến cơn đau (`pain_course_1..4`), thước phân loại **0–38**, sơ đồ cơ thể (`body_map_page7`) |
| **8** | Bảng câu hỏi DN4 (Chẩn đoán đau thần kinh) | 10 mục (7 câu hỏi người bệnh + 3 mục khám thực thể), tự động cộng điểm `/10` (ngưỡng đau thần kinh `>= 4`) |
| **9** | Tiêu chuẩn chẩn đoán Budapest cho CRPS | Các nhóm triệu chứng/dấu hiệu CRPS (`allodynia`, `hyperalgesia`, nhiệt độ/màu sắc da, phù nề...) + checkbox loại trừ lẫn nhau `Có/Không` |
| **10** | Thang đánh giá trầm cảm Beck (BDI) — Phần 1 | 7 nhóm câu hỏi **`A`–`G`**, mỗi nhóm mức điểm `0–3` |
| **11** | Thang đánh giá trầm cảm Beck (BDI) — Phần 2 | 6 nhóm câu hỏi **`H`–`M`**, tổng điểm Beck BDI và phân mức độ trầm cảm |
| **12** | Sơ đồ khám thực thể & Cảm giác thần kinh toàn thân | Sơ đồ Dermatome mặt trước / mặt sau (`dermatome_page12`) |
| **13** | Sơ đồ khám cảm giác thần kinh toàn thân (Mặt nghiêng) | Sơ đồ mặt nghiêng (`lateral_page13`) |
| **14** | Sơ đồ khám cảm giác cục bộ | Sơ đồ mặt, bàn tay, vùng kín (`focal_page14`) |
| **15** | Quan sát lâm sàng & Bảng theo dõi điều trị | Nhận xét lâm sàng + bảng 8 dòng lịch sử phương pháp điều trị (`treatment_name_1..8`, `treatment_date_1..8`, `treatment_duration_1..8`, `treatment_tolerability_1..8`, `treatment_effect_1..8`) |
| **16** | Tổng hợp kết quả & Căn nguyên | Tổng hợp các yếu tố căn nguyên (`etiological_factors`, `etio_*`) |
| **17** | Điều trị có xâm lấn & Cam kết thủ thuật | Tên thủ thuật, tầng can thiệp, mã `ICD-10`, mã `CPT`, giải thích lợi ích/nguy cơ, tường trình thủ thuật |
| **18** | Chẩn đoán định hướng & Đề xuất kế hoạch | Nhóm hội chứng định hướng, kế hoạch điều trị, đồng ý của người bệnh (`patient_acceptance_*`), chữ ký bác sĩ |
| **19** | Theo dõi định kỳ (Tái khám) | Bảng 6 lần theo dõi tái khám (`followup_1..6_date`, `physician`, `next_step`, `next_app`) |

---

## 2. Engine Render Biểu Mẫu Trên Trình Duyệt ([pain_record_renderer.js](../src/static/js/pain_record_renderer.js))

Class `PainRecordRenderer` nạp `/api/pain-record/schema` (có sẵn template fallback nội bộ) và hỗ trợ chạy **nhiều instance độc lập** trên cùng trang (`window.painRecordApp` cho Bàn khám chính và `window.histPainRecordApp` cho Modal sửa bệnh án lịch sử):

- **Mục lục 19 trang & Scroll-Spy**: Dùng `IntersectionObserver` theo dõi cuộn trang, hỗ trợ tìm kiếm nhanh tên trang/nội dung và hiển thị chấm cảnh báo khi thiếu trường quan trọng (`getMissingCriticalFields()`).
- **Tự động tính điểm lâm sàng**:
  - Cập nhật đồng bộ thang VAS (`0–10`).
  - Tính điểm lưới Page 6 (7 mục nhân hệ số).
  - Tự động cộng điểm **DN4** (`/10`) và gắn nhãn cảnh báo đau thần kinh khi `>= 4`.
  - Tự động cộng tổng điểm **Beck BDI** qua 13 nhóm `A`–`M` và phân loại mức độ.
  - Khóa chọn chéo (mutual exclusion) cho các cặp checkbox đối lập ở tiêu chuẩn Budapest CRPS và mục chấp thuận thủ thuật Trang 18.
- **Hiệu ứng AI & Grounding**:
  - `applyFormUpdates()` gán hiệu ứng phát sáng xanh `ai-glow-active` cho các ô vừa được AI điền và tự cuộn tới trang tương ứng.
  - Bấm vào ô AI đã điền thì khung hội thoại cuộn tới và tô sáng câu bằng chứng ([doctor_evidence.js](../src/static/js/doctor/doctor_evidence.js)). LLM trả mã câu trong `source_turns`; [evidence_service.py](../src/services/evidence_service.py) chỉ nhận mã có thật, không xác định được thì để trống. Với ô tích, lần bấm đầu chỉ xem bằng chứng, lần thứ hai mới đổi. Chưa có trên bản mobile và lịch sử ca khám.
  - Ô bác sĩ đã sửa tay (kể cả xóa trống) bị khóa, AI không ghi đè mà chỉ báo giá trị đề xuất ([field_lock.js](../src/static/js/common/field_lock.js), dùng cho cả desktop và mobile). Yêu cầu gõ trong khung chat vẫn được ghi. Ca đã ký số chỉ nhận thêm lời thoại và ghi âm đến muộn, nội dung đã ký giữ nguyên.

---

## 3. Trang Tổng Hợp K-SOAP (Chèn Làm Trang 2 → Tổng 20 Trang)

Từ các bản cập nhật gần đây, hệ thống bổ sung **Trang Tổng Hợp K-SOAP** (theo phương pháp *Keyword + SOAP* của Li et al., arXiv 2408.14568, chia trục thời gian **Quá khứ → Hiện tại → Tương lai**):

### 3.1. Cấu trúc JSON `ksoap_summary` (`pain_record_llm.py`)
```json
{
  "keywords": {
    "present": ["Triệu chứng/bệnh đang có"],
    "absent": ["Triệu chứng/bệnh được phủ nhận"],
    "past": ["Bệnh cũ/phẫu thuật cũ"],
    "family": ["Tiền sử gia đình"],
    "unknown": ["Chẩn đoán nghi ngờ chờ làm test"]
  },
  "subjective": {
    "chief_complaint": "Lý do đến khám (1 câu)",
    "timeline": [
      { "when": "Mốc thời gian", "event": "Sự kiện quá khứ theo thứ tự tăng dần" }
    ],
    "past_history": "Bệnh nền, dị ứng, phẫu thuật khác, gia đình",
    "current_status": "Mô tả cơn đau hiện tại",
    "current_medications": "Thuốc đang dùng hoặc ghi rõ đã ngừng",
    "life_impact": "Ảnh hưởng giấc ngủ, công việc, tâm trạng, sinh hoạt"
  },
  "objective": "Kết quả thăm khám, thang điểm đã đo, cận lâm sàng",
  "assessment": {
    "diagnosis": "Chẩn đoán / hướng chẩn đoán của bác sĩ hôm nay",
    "reasoning": "Căn cứ lâm sàng (1-3 câu)",
    "ruled_out": "Chẩn đoán đã loại trừ hoặc chẩn đoán cũ bị bác bỏ"
  },
  "plan": [
    { "step": "Bước thực hiện tiếp theo", "condition": "Điều kiện (nếu có)" }
  ]
}
```

### 3.2. Cách tích hợp vào UI, Database & Tài liệu xuất
- **Trên Studio Desktop ([doctor_ksoap.js](../src/static/js/doctor/doctor_ksoap.js))**: Chèn thẻ K-SOAP (`#ksoap_page_section`) ngay sau Trang 1 và thêm nút `#nav_ksoap_btn` vào mục lục. Tự động gọi `POST /api/v1/pipeline/ksoap-summary` khi kết thúc phiên thu âm live (`exam_completed`) hoặc sau Bước 3 upload file audio.
- **Lưu trữ & Ký số ([encounters_router.py](../src/routers/encounters_router.py))**: Được lưu dưới khóa `form_data["ksoap_summary"]`. Khi ký số (`POST /api/v1/encounters/{id}/finalize`), hệ thống giữ nguyên `ksoap_summary` hiện có và đặt tác vụ nền `ensure_ksoap_summary()` để sinh bù nếu chưa có. Nếu gọi tải PDF của ca `signed` mà chưa có K-SOAP, backend sẽ sinh trước khi xuất PDF.
- **Đánh số trang khi xem trước / xuất PDF**:
  - **HTML Preview** ([form_preview_service.py](../src/services/form_preview_service.py)): Khi `ksoap_summary` có dữ liệu, chèn làm **Trang 2**, đẩy các trang biểu mẫu 2–19 thành **3–20** (**20 trang**).
  - **PDF Export** ([pdf_export_service.py](../src/services/pdf_export_service.py)): Luôn dành **Trang 2** cho K-SOAP (hiển thị trang giữ chỗ nếu ca chưa có dữ liệu K-SOAP) → **luôn xuất 20 trang**.

---

## 4. So Sánh Các Định Dạng Xem Trước & Xuất Bản

| Định dạng | Service phụ trách | Phạm vi nội dung | Ghi chú kỹ thuật |
| :--- | :--- | :--- | :--- |
| **HTML A4 Preview** | `form_preview_service.py` | Phiếu tóm tắt A4 hoặc toàn bộ 19/20 trang (có K-SOAP ở Trang 2) | Nhúng 9 ảnh y khoa dạng Base64 Data URI; có thanh zoom, Fit-Width, đổi màu mực xanh/đen và bảng `ALIASES` chuẩn hóa tên trường. |
| **PDF (`.pdf`)** | `pdf_export_service.py` | Đầy đủ **20 trang A4** (Trang 1 + Trang 2 K-SOAP + Trang 3–20) | Dùng **PyMuPDF (`fitz`)** vẽ vector & text trực tiếp; tự tìm font Unicode tiếng Việt (`PDF_FONT_REGULAR/BOLD` → `src/static/assets/fonts/` → Windows/Linux/macOS system fonts). |
| **Word Bệnh Án (`.docx`)** | `docx_export_service.py` (`export_medical_record`) | **Phiếu tóm tắt 4 mục** (Hành chính, Sinh hiệu, Đánh giá đau & thang điểm, Chẩn đoán & Kế hoạch) | Dùng `python-docx`, lưu vào `outputs/docx/`. Không phải bản tái tạo đầy đủ 19 trang. |
| **Word Cuộc Họp (`.docx`)** | `docx_export_service.py` (`export_meeting_summary`) | Tiêu đề, Tổng quan, Điểm chính, Quyết định, Hành động & Transcript | Dùng cho phân hệ Meeting Studio, lưu vào `outputs/docx/`. |
| **JSON (`.json`)** | `pain_record_router.py` (`POST /api/pain-record/export`) | Toàn bộ `form_data` theo chuẩn `MedicalPainRecordSchema/v1` | Lưu vào `outputs/json/pain_record_{patient_id}_{ts}.json`. |
