# Hướng Dẫn Chạy MediAI Auto-Fill Form Server

### 1. Chuẩn bị môi trường
- Kích hoạt môi trường ảo (nếu có):
  ```bash
  .venv\Scripts\activate
  ```
- Cài đặt thư viện (nếu chạy lần đầu):
  ```bash
  pip install -r requirements.txt
  ```

---

### 2. Khởi động Server
Chọn **1 trong 2** cách:

- **Cách 1 (Nhanh nhất):** Nhấp đúp vào file `start.bat`
- **Cách 2 (Dùng lệnh):**
  ```bash
  python main.py
  ```

---

### 3. Đường dẫn truy cập
Sau khi server báo chạy thành công trên cổng `8005`:

- **Doctor Portal (Bàn Khám Bác Sĩ & Bệnh Án 19 Trang):** [http://localhost:8005/](http://localhost:8005/)
- **API Docs (Swagger):** [http://localhost:8005/docs](http://localhost:8005/docs)

*(Nhấn `Ctrl + C` trong terminal để tắt server)*
