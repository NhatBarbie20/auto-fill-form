# Kiểm Định Dữ Liệu Đầu Ra AI (30/30 Biểu Mẫu)

## 1. Kiến trúc Validate 2 lớp
Hệ thống áp dụng kiểm định cho toàn bộ **30 biểu mẫu** (`01_noi_khoa` → `29_ngoai_tru_phcn` và `30_benh_an_dau`) tại tầng Backend, giữ nguyên độ trễ dưới **1 ms**:

1. **Lớp 1 — Structured Outputs (LLM API)** (`src/services/pain_record_llm.py`):
   - Gửi JSON Schema khung gọn (`updates`, `message`, `strict: true`, < 1 KB) tới Gemini (`response_json_schema`), OpenAI và OpenRouter để ép cấu trúc ngay lúc sinh token mà không nhồi 200+ trường gây đội latency.
   - Tự động fallback sang `json_object` nếu model trả HTTP 400/422.
2. **Lớp 2 — Hậu kiểm Pydantic v2** (`src/services/form_data_validator.py`, metadata tại `src/forms/core/field_catalog.json`):
   - **Whitelist & Khôi phục typo `field_id`**: loại trường bịa (`unknown_field`); tự cứu lỗi chính tả nhẹ như `provated_cause` → `provocated_cause` qua bảng alias và fuzzy match có chốt chặn (chỉ khớp trong cùng nhánh prefix và bỏ qua trường có chữ số để tránh nhầm chỉ số).
   - **Ép kiểu theo schema**: ngăn AI gắn nhầm `type: "text"`, đồng thời giữ ngoại lệ Trang 4 Form 30 cho phép song song cả `text` và `checkbox`.
   - **Ép kiểu mềm & lọc sai định dạng cho 8 kiểu**:
     - `checkbox`, `vas` (`0–10`), `rating_level` (`0–5`), `beck_score` (`0–3`) — cứu `"7/10"`, kẹp biên (`range_clamped`).
     - `number` — cứu đơn vị (`"40 tuổi"`, `"38,5°C"`), kiểm tra biên sinh lý (tuổi `0–130`, sinh hiệu, ngày điều trị), chặn `bool`/`NaN`/khoảng mơ hồ.
     - `enum` — tự map chuỗi/nhãn tiếng Việt từ `label_vi` (`"Nam"` → `1`), sai tập hợp sẽ loại.
     - `date` — chuẩn hóa `DD/MM/YYYY`, chặn ngày ảo (`31/02`), vẫn giữ năm đơn lẻ / `MM/YYYY` / `(?)`.
     - `text` theo `format` — `IN HOA`, `SYS/DIA` (biên Nhi `30 <= DIA < SYS <= 300`), `ICD-10` (hỗ trợ đa mã, tách riêng mã YHCT), `TIME_OR_HOUR`, `BHYT`, `VN_PHONE`, `PARA`.
   - **Kiểm tra chéo (chỉ cảnh báo `warning`, không xóa dữ liệu)**: `age_dob_mismatch` (hỗ trợ `donViTuoi` Tháng/Ngày cho Nhi/Sơ sinh), `vas_order_inconsistent`, `dn4_score_mismatch`, `beck_score_mismatch`, `date_order_inconsistent`, `treatment_days_mismatch`, `bmi_mismatch`, `discharge_death_inconsistent`, `gender_specialty_mismatch`.
   - Trả kèm `validation_warnings` và `validation_stats` qua các router (`/api/v1/forms/*`, `/api/v1/pipeline/*`, `/api/pain-record/*`, WS live).

## 2. Kết quả kiểm thử
- **Unit & Regression (`pytest tests/ -v`)**: **55/55 passed** (`1.15s`), phủ 8 kiểu, edge case Nhi/YHCT/Sản/Ngoại, mock fallback HTTP, độ trễ 100 updates `< 15 ms`, và **0 trường hợp lệ bị drop** trên toàn bộ **30/30 schema + 30 file sample**.
- **Thử nghiệm thực tế STT-600** (15 kịch bản × 2 mẫu `30_benh_an_dau` & `15_ngoai_tru`, model `google/gemini-3.5-flash`):
  - Role Assign: **30/30 (100%)**; Structured Output fallback: **0/30**; K-SOAP đầy đủ: **30/30**; tổng **880/885** trường hợp lệ, độ trễ validate TB **`0.15–0.40 ms`**.
  - Validator đã tự chuẩn hóa **8 lần** `hanhChinh.gioi` (`"1"` → `1`) và phát hiện **5 lần** typo `provated_cause` (đã cứu **5/5** về `provocated_cause` sau khi bổ sung alias/fuzzy).
