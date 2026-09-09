# 🏥 MediAI Auto-Fill Form & Doctor Portal

Dự án độc lập (**Standalone Project**) hỗ trợ **Bàn Khám Bác Sĩ & Tự Động Điền Bệnh Án Đau 19 Trang Vinmec** bằng Trí Tuệ Nhân Tạo (AI LLM & NLP).

---

## 🌟 1. Tính Năng Nổi Bật

1. **Bàn Khám Bác Sĩ Chuẩn Quốc Tế**:
   - Sidebar điều hướng thu gọn / mở rộng mượt mà.
   - Hàng đợi tiếp đón bệnh nhân trực quan, tìm kiếm & lọc nhanh.
   - Studio khám bệnh 2 khung (Split-pane) có vạch kéo thay đổi tỷ lệ linh hoạt.

2. **Biểu Mẫu Bệnh Án Đau 19 Trang Vinmec**:
   - Mục lục 19 trang có thể mở rộng xem hết tên trang và tìm kiếm theo nội dung.
   - Các ô nhập liệu trắng sạch, không có chữ mờ/chìm gây nhiễu thị giác.
   - Tự động tính điểm Thang đau thần kinh DN4 (`/10`), Tiêu chuẩn Budapest CRPS và Thang trầm cảm Beck BDI.

3. **Pipeline Tải File Audio & AI Tự Động Điền**:
   - Tải file âm thanh `.wav`, `.mp3`, `.m4a` $\rightarrow$ Nhận diện giọng nói & tách lượt thoại Bác sĩ / Bệnh nhân $\rightarrow$ AI LLM phân tích và điền tự động vào 19 trang.
   - Hiệu ứng phát sáng xanh `ai-glow-active` xung quanh các ô vừa được AI điền.
   - **Offline NLP Fallback**: Vẫn tự động trích xuất được Sinh hiệu, Thang đau VAS, Dị ứng, Triệu chứng ngay cả khi chưa có API Key hoặc mất mạng.

4. **Bản Xem Trước (Preview) & Tùy Chọn Tải Đa Định Dạng**:
   - Chuyển đổi 2 chế độ xem: **Phiếu Khám Tóm Tắt (A4)** và **Toàn Bộ 19 Trang Đầy Đủ Chi Tiết**.
   - Hỗ trợ tải: File Word (.docx), In / Lưu PDF (.pdf), File JSON (.json), Sao chép Text.

---

## 📁 2. Cấu Trúc Dự Án

```
auto-fill-form/
├── main.py                     # Entrypoint FastAPI (Cổng: 8005)
├── requirements.txt            # Danh sách thư viện Python
├── .env.example / .env         # Cấu hình API Keys & Cổng
├── start.bat                   # File chạy 1-click trên Windows
├── README.md                   # Tài liệu hướng dẫn
│
├── src/
│   ├── routers/                # Web View & API Endpoints
│   │   ├── web_router.py       # Render Doctor Portal UI
│   │   ├── pain_record_router.py # API 19 trang, LLM extract, Export JSON
│   │   ├── pipeline_router.py  # API Audio ASR & Xuất file Word (.docx)
│   │   └── patients_router.py  # API Danh sách bệnh nhân & EMR
│   ├── services/               # Nghiệp vụ AI & Xử lý tài liệu
│   │   ├── pain_record_llm.py  # AI LLM (Gemini/Groq/OpenAI) + Fallback NLP
│   │   ├── asr_service.py      # Audio upload & transcription
│   │   └── docx_export_service.py # Tạo file Word (.docx) chuẩn Vinmec
│   ├── form-template/          # Schema 19 trang Bệnh Án Đau
│   ├── templates/              # HTML Jinja2 Templates (Views, Components, Modals)
│   └── static/                 # CSS & JavaScript Controllers
└── outputs/                    # Thư mục lưu file Word & JSON xuất ra
```

---

## 🚀 3. Hướng Dẫn Cài Đặt & Khởi Chạy

### Cách 1: Chạy 1-click bằng `start.bat` (Khuyên dùng trên Windows)
Chỉ cần nhấp đúp vào file `start.bat` trong thư mục `auto-fill-form`.

### Cách 2: Chạy bằng dòng lệnh (Terminal / Command Prompt)
```bash
# 1. Di chuyển vào thư mục dự án
cd auto-fill-form

# 2. Cài đặt các thư viện cần thiết
pip install -r requirements.txt

# 3. Khởi chạy server
python main.py
```

Sau khi khởi chạy thành công:
- 🌐 **Giao diện Bàn Khám Bác Sĩ**: [http://localhost:8005/](http://localhost:8005/)
- 📄 **Tài liệu API (Swagger UI)**: [http://localhost:8005/docs](http://localhost:8005/docs)

---

## 🔑 4. Cấu Hình API Keys LLM (Tùy chọn)

Mở file `.env` và điền key của nhà cung cấp bạn muốn sử dụng:
```env
GOOGLE_API_KEY=your_gemini_api_key_here
GROQ_API_KEY=your_groq_api_key_here
OPENAI_API_KEY=your_openai_api_key_here
```
*(Lưu ý: Nếu không điền key, hệ thống vẫn tự động trích xuất bằng Bộ Quy Tắc Lâm Sàng Offline).*
