# Hướng Dẫn Sử Dụng Bàn Khám Bác Sĩ (MediAI Doctor Portal)

Tài liệu tóm tắt quy trình làm việc từ đăng nhập đến các thao tác trong phòng khám.

---

## PHẦN 1: TRUY CẬP & TÀI KHOẢN

### 1.1. Đăng Nhập
1. Truy cập: `http://localhost:8005/login`.
2. Nhập **Tên đăng nhập** và **Mật khẩu** (hoặc chọn tài khoản mẫu để thử nghiệm).
3. Nhấn **Đăng nhập vào hệ thống**.

### 1.2. Đăng Ký
1. Chuyển sang tab **Đăng ký**.
2. Điền thông tin: Họ tên, Chuyên khoa, Tên đăng nhập, Mật khẩu.
3. Nhấn **Đăng ký tài khoản**.

---

## PHẦN 2: THANH ĐIỀU HƯỚNG (SIDEBAR BÊN TRÁI)

Thanh menu dọc bên trái cho phép chuyển đổi nhanh giữa các khu vực:
- **Hàng đợi khám**: Danh sách bệnh nhân chờ khám trong ngày.
- **Hồ sơ bệnh nhân**: Tra cứu thông tin cá nhân, tiền sử bệnh và dị ứng.
- **Lịch khám**: Xem lịch hẹn khám bệnh.
- **Lịch sử ca khám**: Xem lại các bệnh án cũ đã ký số.
- **Đăng xuất**: Nút thoát tài khoản ở góc dưới cùng.

---

## PHẦN 3: BÀN KHÁM BÁC SĨ (STUDIO KHÁM TRỰC TIẾP)

### 3.1. Bố Cục Bàn Khám
Giao diện chia làm 2 khung làm việc song song:
- **Khung bên trái**: Ghi âm, danh sách lời thoại và khung chat với AI.
- **Khung bên phải**: Biểu mẫu bệnh án 19 trang Vinmec và chế độ xem bản in A4.
- **Thanh phân cách**: Kéo sang trái/phải để điều chỉnh độ rộng 2 khung.

### 3.2. Ghi Âm & Tải Tệp Âm Thanh
- **Nút Micro tròn (Ghi âm trực tiếp)**: Bấm để bắt đầu ghi âm cuộc khám; bấm lại để dừng. AI sẽ tự động phân vai thoại Bác sĩ - Bệnh nhân và điền thông tin vào form.
- **Nút Tải tệp âm thanh**: Chọn file ghi âm có sẵn (`.wav`, `.mp3`, `.m4a`) để AI xử lý và điền biểu mẫu.

### 3.3. Khung Hội Thoại & Chat Lâm Sàng
- **Vùng hội thoại (Transcript)**: Xem và sao chép các câu thoại đã nhận diện.
- **Ô nhập văn bản (Chat lâm sàng)**: Gõ thông tin bổ sung hoặc dán kết quả xét nghiệm/cận lâm sàng.
- **Nút "Gửi AI"**: Bấm để AI trích xuất thông tin vừa nhập và cập nhật vào biểu mẫu.

### 3.4. Chế Độ "Bản In A4"
- **Nút "Nhập liệu"**: Chế độ điền và chỉnh sửa thông tin trên biểu mẫu.
- **Nút "Bản in A4"**: Bấm để tải và xem trước toàn bộ 19 trang in theo mẫu chuẩn Vinmec trước khi xuất file.

### 3.5. Xuất Hồ Sơ, Hủy Ca & Ký Số
- **Nút "Tải xuống"**: Chọn xuất file **Word** (.docx), in/lưu **PDF** (A4), hoặc tải file **JSON**.
- **Nút "Xóa trắng"**: Đặt lại toàn bộ dữ liệu trên 19 trang về mặc định.
- **Nút "Hủy"**: Đóng phòng khám để quay lại hàng đợi (có cảnh báo nếu dữ liệu chưa lưu).
- **Nút "Hoàn tất" (Ký số)**: Kiểm tra thông tin, khóa hồ sơ và lưu ca khám vào hệ thống EMR.

### 3.6. Xem Lại Ca Khám Sau Khi Đã Khám
- **Truy cập**: Chọn mục **"Lịch sử ca khám"** trên thanh menu bên trái.
- **Tìm kiếm**: Gõ tên bệnh nhân, mã ca khám hoặc mã PID vào ô tìm kiếm để lọc nhanh.
- **Xem chi tiết bệnh án**: Nhấp vào ca khám để mở lại biểu mẫu 19 trang:
  - Xem ở 2 chế độ: biểu mẫu nhập liệu hoặc bản in PDF.
  - Chỉnh sửa thông tin và bấm **"Lưu thay đổi"** nếu cần cập nhật lại hồ sơ EMR.
  - Tải lại file **Word**, **PDF** hoặc **In ấn** trực tiếp.
