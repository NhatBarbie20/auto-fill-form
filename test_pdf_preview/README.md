# Bộ Công Cụ Test Preview & Interactive Studio Bệnh Án Đau (schema_pain_record.json)

Thư mục này cung cấp môi trường thử nghiệm và tương tác toàn diện để:
1. **Giao diện Interactive Studio (Split-Screen)**: Điền biểu mẫu, tích chọn checkbox/option, kéo thanh trượt VAS, tự động tính điểm DN4 & Beck BDI.
2. **Xem trước (Live A4 Preview) tức thì**: Cập nhật bản in y khoa 19 trang Vinmec theo thời gian thực (Real-time).
3. **Bộ Presets Ca Bệnh Mẫu Đa Dạng**: Nạp nhanh các ca bệnh thực tế (Đau thần kinh hốc nách, Đau thần kinh tọa rễ L5-S1, Đau dây V kịch phát, Hội chứng CRPS Budapest).
4. **Dàn trang chuẩn A4 y khoa**: Nhận diện thương hiệu Vinmec, song ngữ Việt - Anh, bảng biểu, thang điểm VAS, sơ đồ cơ thể, và chữ ký bác sĩ.
5. **Xuất PDF chuẩn (.pdf) hoặc In ấn**: Tạo trực tiếp file `.pdf` qua thư viện PyMuPDF (fitz) từ dữ liệu form đang điền hoặc in ấn A4 chuẩn.

---

## 📁 Cấu trúc thư mục

```text
test_pdf_preview/
├── __init__.py
├── mock_data.py          # Dữ liệu mẫu (Mock data) & 4 bộ Preset ca lâm sàng
├── html_renderer.py      # Bộ render HTML/CSS Print-ready chuẩn A4
├── pdf_generator.py      # Tạo file .pdf trực tiếp bằng PyMuPDF (fitz)
├── server.py             # Máy chủ FastAPI chạy Interactive Studio & Live Preview
├── run_test.py           # CLI Runner để chạy nhanh các chế độ
├── templates/
│   └── interactive_studio.html  # Giao diện Web Studio tương tác hiện đại
├── outputs/              # Nơi chứa file HTML và PDF sau khi xuất
└── README.md             # Hướng dẫn chi tiết
```

---

## 🚀 Hướng dẫn sử dụng

### 1. Khởi chạy Giao diện Tương tác Studio (FastAPI Web App):
```powershell
python test_pdf_preview/run_test.py --serve
```
*Trình duyệt sẽ tự động mở tại [http://localhost:8088](http://localhost:8088) với giao diện Split-Screen Form Editor + Live A4 Preview.*

#### Các tính năng trong Studio:
- **Chọn Preset Ca Bệnh**: Nạp nhanh 4 kịch bản bệnh án mẫu với đầy đủ thông số.
- **Điền Form & Tích chọn Option**:
  - Checkbox đặc tính cơn đau (Dao cắt, Buốt lạnh, Điện giật, Nóng rát...).
  - Checkbox yếu tố làm tăng đau (Vận động, Cơ học, Đè ép da...).
  - Thanh trượt VAS (0-10) đổi màu trực quan theo cường độ đau.
  - Bảng trắc nghiệm DN4 tự động tính tổng điểm và đưa ra kết luận chẩn đoán.
  - Checkbox Tiêu chuẩn Budapest CRPS, Thông tin thủ thuật xâm lấn, Kế hoạch điều trị.
- **⚡ Live Preview**: Tự động render bản in A4 bên phải khi vừa gõ hoặc tích chọn.
- **📥 Tải PDF**: Sinh file `.pdf` thực tế từ dữ liệu form hiện tại qua PyMuPDF.
- **💾 Lưu / Nạp JSON**: Lưu cấu hình bệnh án ra file JSON và nạp lại bất cứ lúc nào.
- **🖨️ In A4**: Hỗ trợ in trực tiếp hoặc xuất PDF bằng hộp thoại máy in.

---

### 2. Tạo file HTML Preview tĩnh mở trình duyệt:
```powershell
python test_pdf_preview/run_test.py --html
```

---

### 3. Tạo trực tiếp file `.pdf`:
```powershell
python test_pdf_preview/run_test.py --pdf
```
*File PDF sẽ được sinh ra tại `test_pdf_preview/outputs/preview_pain_record.pdf`.*

---

### 4. Xem riêng 1 trang bất kỳ (ví dụ trang 3 hoặc trang 5):
```powershell
python test_pdf_preview/run_test.py --html --page 5
```
