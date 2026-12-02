# Ví Dụ Thực Tế Sau Khi Build: `03_truyen_nhiem` (BỆNH ÁN TRUYỀN NHIỄM)

Tài liệu này được xuất trực tiếp từ `FormRegistryService.resolve_form_schema("03_truyen_nhiem")` và `PromptBuilder.inspect_compiled_prompt("03_truyen_nhiem")` để xem trực tiếp dạng Markdown thay cho raw JSON API.

## 1. Thông Tin Tổng Quan

| Thuộc tính | Giá trị |
| :--- | :--- |
| **Form ID** | `03_truyen_nhiem` |
| **Mã biểu mẫu** | `03/BV1` (`MS: 03/BV-01`) |
| **Chuyên khoa** | Nội - Nhi - Chuyên khoa Nội |
| **Nhóm giao diện / Render** | `internal_standard` / `moh_standard` (`data_shape: nested`) |
| **Số khối tái sử dụng** | 10 blocks |
| **Tổng số trường** | 139 fields |
| **Độ dài System Prompt** | 21,562 ký tự (~5,390 tokens) |
| **Policies áp dụng** | `output_contract`, `temporal_axis`, `grounding_and_inference`, `asr_error_handling` |
| **Few-shot group** | `internal_standard` |

## 2. Cấu Trúc Biểu Mẫu Sau Khi Ghép Block (10 Khối -> 139 Trường)

### 2.1. Tiêu đề bệnh án nội trú (`header_standard` — Trang 1, 7 trường)

| # | `field_id` | Nhãn hiển thị | Kiểu | Ưu tiên | Suy luận | Trục thời gian | Nguồn `catalog_ref` |
| :---: | :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| 1 | `header.soYTe` | Sở Y tế | `text` | P3 | Không | `admin` | `header.so_y_te` |
| 2 | `header.benhVien` | Bệnh viện | `text` | P3 | Không | `admin` | `header.benh_vien` |
| 3 | `header.khoa` | Khoa / Trung tâm | `text` | P2 | Không | `admin` | `header.khoa` |
| 4 | `header.buong` | Buồng bệnh | `text` | P3 | Không | `admin` | `header.buong` |
| 5 | `header.giuong` | Giường bệnh | `text` | P3 | Không | `admin` | `header.giuong` |
| 6 | `header.soLuuTru` | Số lưu trữ | `text` | P3 | Không | `admin` | `header.ma_luu_tru` |
| 7 | `header.maYT` | Mã y tế (Mã YT) | `text` | P3 | Không | `admin` | `header.ma_yt` |

### 2.2. I. Hành chính (Người lớn) (`admin_adult` — Trang 1, 23 trường)

| # | `field_id` | Nhãn hiển thị | Kiểu | Ưu tiên | Suy luận | Trục thời gian | Nguồn `catalog_ref` |
| :---: | :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| 1 | `hanhChinh.hoVaTen` | Họ và tên người bệnh | `text` | P1 | Không | `admin` | `patient.full_name` |
| 2 | `hanhChinh.sinhNgay` | Ngày sinh | `date` | P1 | Có | `admin` | `patient.dob` |
| 3 | `hanhChinh.tuoi` | Tuổi | `number` | P1 | Có | `admin` | `patient.age` |
| 4 | `hanhChinh.gioi` | Giới tính (1: Nam, 2: Nữ) | `enum` | P1 | Có | `admin` | `patient.gender_code` |
| 5 | `hanhChinh.danToc` | Dân tộc | `text` | P3 | Không | `admin` | `patient.ethnic` |
| 6 | `hanhChinh.maDanToc` | Mã dân tộc | `text` | P3 | Không | `admin` | `patient.ethnic_code` |
| 7 | `hanhChinh.ngoaiKieu` | Ngoại kiều / Quốc gia | `text` | P3 | Không | `admin` | `patient.foreign_country` |
| 8 | `hanhChinh.maNgoaiKieu` | Mã ngoại kiều | `text` | P3 | Không | `admin` | `patient.foreign_code` |
| 9 | `hanhChinh.diaChi.soNha` | Số nhà / Đường | `text` | P2 | Không | `admin` | `patient.addr_so_nha` |
| 10 | `hanhChinh.diaChi.thonPho` | Thôn / Phố | `text` | P2 | Không | `admin` | `patient.addr_thon_pho` |
| 11 | `hanhChinh.diaChi.xaPhuong` | Xã / Phường | `text` | P2 | Không | `admin` | `patient.addr_xa_phuong` |
| 12 | `hanhChinh.diaChi.huyenQuan` | Quận / Huyện / Thị xã | `text` | P2 | Không | `admin` | `patient.addr_huyen_quan` |
| 13 | `hanhChinh.diaChi.maHuyenQuan` | Mã Huyện/Quận | `text` | P3 | Không | `admin` | `patient.addr_ma_huyen` |
| 14 | `hanhChinh.diaChi.tinhThanhPho` | Tỉnh / Thành phố | `text` | P2 | Không | `admin` | `patient.addr_tinh_tp` |
| 15 | `hanhChinh.diaChi.maTinhThanhPho` | Mã Tỉnh/TP | `text` | P3 | Không | `admin` | `patient.addr_ma_tinh` |
| 16 | `hanhChinh.doiTuong` | Đối tượng (1:BHYT, 2:Thu phí, 3:Miễn, 4:Khác) | `enum` | P2 | Có | `admin` | `patient.doi_tuong` |
| 17 | `hanhChinh.bhytGiaTriDen` | BHYT giá trị đến ngày | `date` | P3 | Không | `admin` | `patient.bhyt_expiry` |
| 18 | `hanhChinh.soTheBhyt` | Số thẻ BHYT | `text` | P3 | Không | `admin` | `patient.bhyt_number` |
| 19 | `hanhChinh.nguoiNha` | Họ tên, địa chỉ người nhà khi cần báo tin | `text` | P2 | Không | `admin` | `patient.relative_info` |
| 20 | `hanhChinh.dienThoaiNguoiNha` | Điện thoại người nhà | `text` | P2 | Không | `admin` | `patient.relative_phone` |
| 21 | `hanhChinh.ngheNghiep` | Nghề nghiệp | `text` | P2 | Có | `admin` | `patient.occupation` |
| 22 | `hanhChinh.maNgheNghiep` | Mã nghề nghiệp | `text` | P3 | Không | `admin` | `patient.occupation_code` |
| 23 | `hanhChinh.noiLamViec` | Nơi làm việc | `text` | P2 | Không | `admin` | `patient.workplace` |

### 2.3. II. Quản lý người bệnh (`management_inpatient` — Trang 1, 18 trường)

| # | `field_id` | Nhãn hiển thị | Kiểu | Ưu tiên | Suy luận | Trục thời gian | Nguồn `catalog_ref` |
| :---: | :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| 1 | `quanLyNguoiBenh.vaoVien.gio` | Giờ vào viện | `text` | P3 | Không | `admin` | `mgmt.admit_hour` |
| 2 | `quanLyNguoiBenh.vaoVien.phut` | Phút vào viện | `text` | P3 | Không | `admin` | `mgmt.admit_minute` |
| 3 | `quanLyNguoiBenh.vaoVien.ngay` | Ngày vào viện | `date` | P2 | Có | `admin` | `mgmt.admit_date` |
| 4 | `quanLyNguoiBenh.trucTiepVao` | Trực tiếp vào (1:Cấp cứu, 2:KKB, 3:Khoa ĐTr) | `enum` | P3 | Có | `admin` | `mgmt.direct_admit_type` |
| 5 | `quanLyNguoiBenh.noiGioiThieu` | Nơi giới thiệu (1:CQ y tế, 2:Tự đến, 3:Khác) | `enum` | P3 | Có | `admin` | `mgmt.referral_type` |
| 6 | `quanLyNguoiBenh.vaoVienLanThu` | Vào viện do bệnh này lần thứ | `text` | P3 | Có | `past` | `mgmt.admit_count` |
| 7 | `quanLyNguoiBenh.vaoKhoa.khoa` | Tên khoa nhập viện | `text` | P3 | Không | `admin` | `mgmt.dept_name` |
| 8 | `quanLyNguoiBenh.vaoKhoa.gio` | Giờ vào khoa | `text` | P3 | Không | `admin` | `mgmt.dept_hour` |
| 9 | `quanLyNguoiBenh.vaoKhoa.phut` | Phút vào khoa | `text` | P3 | Không | `admin` | `mgmt.dept_minute` |
| 10 | `quanLyNguoiBenh.vaoKhoa.ngay` | Ngày vào khoa | `date` | P3 | Có | `admin` | `mgmt.dept_date` |
| 11 | `quanLyNguoiBenh.vaoKhoa.soNgayDT` | Số ngày điều trị tại khoa | `text` | P3 | Không | `present` | `mgmt.dept_days` |
| 12 | `quanLyNguoiBenh.chuyenVien.loai` | Chuyển viện (1:Tuyến trên, 2:Tuyến dưới, 3:CK) | `enum` | P3 | Không | `plan` | `mgmt.transfer_hospital_type` |
| 13 | `quanLyNguoiBenh.chuyenVien.chuyenDen` | Chuyển đến cơ sở y tế | `text` | P3 | Không | `plan` | `mgmt.transfer_hospital_name` |
| 14 | `quanLyNguoiBenh.raVien.gio` | Giờ ra viện | `text` | P3 | Không | `plan` | `mgmt.discharge_hour` |
| 15 | `quanLyNguoiBenh.raVien.phut` | Phút ra viện | `text` | P3 | Không | `plan` | `mgmt.discharge_minute` |
| 16 | `quanLyNguoiBenh.raVien.ngay` | Ngày ra viện | `date` | P3 | Không | `plan` | `mgmt.discharge_date` |
| 17 | `quanLyNguoiBenh.raVien.hinhThuc` | Hình thức ra viện (1:Ra viện, 2:Xin về, 3:Bỏ về, 4:Đưa về) | `enum` | P3 | Không | `plan` | `mgmt.discharge_type` |
| 18 | `quanLyNguoiBenh.tongSoNgayDieuTri` | Tổng số ngày điều trị | `text` | P3 | Không | `present` | `mgmt.total_days` |

### 2.4. III. Chẩn đoán (Hệ Nội) (`diagnosis_internal` — Trang 1, 14 trường)

| # | `field_id` | Nhãn hiển thị | Kiểu | Ưu tiên | Suy luận | Trục thời gian | Nguồn `catalog_ref` |
| :---: | :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| 1 | `chanDoan.noiChuyenDen.ten` | Chẩn đoán nơi chuyển đến | `text` | P2 | Không | `past` | `diag.referral_text` |
| 2 | `chanDoan.noiChuyenDen.ma` | Mã ICD nơi chuyển đến | `text` | P3 | Không | `past` | `diag.referral_icd` |
| 3 | `chanDoan.kkbCapCuu.ten` | Chẩn đoán KKB / Cấp cứu | `text` | P2 | Không | `present` | `diag.kkb_text` |
| 4 | `chanDoan.kkbCapCuu.ma` | Mã ICD KKB / Cấp cứu | `text` | P3 | Không | `present` | `diag.kkb_icd` |
| 5 | `chanDoan.khiVaoKhoaDieuTri.ten` | Chẩn đoán khi vào khoa điều trị | `text` | P2 | Không | `present` | `diag.admit_dept_text` |
| 6 | `chanDoan.khiVaoKhoaDieuTri.ma` | Mã ICD khi vào khoa điều trị | `text` | P3 | Không | `present` | `diag.admit_dept_icd` |
| 7 | `chanDoan.thuThuat` | Có làm thủ thuật | `checkbox` | P3 | Không | `present` | `diag.has_procedure` |
| 8 | `chanDoan.phauThuat` | Có phẫu thuật | `checkbox` | P3 | Không | `present` | `diag.has_surgery` |
| 9 | `chanDoan.raVien.benhChinh` | Chẩn đoán ra viện - Bệnh chính | `text` | P2 | Không | `present` | `diag.discharge_main` |
| 10 | `chanDoan.raVien.maBenhChinh` | Mã ICD Bệnh chính ra viện | `text` | P3 | Không | `present` | `diag.discharge_main_icd` |
| 11 | `chanDoan.raVien.benhKemTheo` | Chẩn đoán ra viện - Bệnh kèm theo | `text` | P2 | Không | `present` | `diag.discharge_comorbid` |
| 12 | `chanDoan.raVien.maBenhKemTheo` | Mã ICD Bệnh kèm theo ra viện | `text` | P3 | Không | `present` | `diag.discharge_comorbid_icd` |
| 13 | `chanDoan.raVien.taiBien` | Có tai biến | `checkbox` | P3 | Không | `present` | `diag.has_complication_tai_bien` |
| 14 | `chanDoan.raVien.bienChung` | Có biến chứng | `checkbox` | P3 | Không | `present` | `diag.has_complication_bien_chung` |

### 2.5. IV. Tình trạng ra viện (`discharge_standard` — Trang 1, 15 trường)

| # | `field_id` | Nhãn hiển thị | Kiểu | Ưu tiên | Suy luận | Trục thời gian | Nguồn `catalog_ref` |
| :---: | :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| 1 | `tinhTrangRaVien.ketQuaDieuTri` | Kết quả điều trị (1:Khỏi, 2:Đỡ/giảm, 3:Không đổi, 4:Nặng hơn, 5:Tử vong) | `enum` | P2 | Không | `present` | `discharge.outcome` |
| 2 | `tinhTrangRaVien.giaiPhauBenh` | Giải phẫu bệnh (1:Lành tính, 2:Nghi ngờ, 3:Ác tính) | `enum` | P3 | Không | `present` | `discharge.pathology` |
| 3 | `tinhTrangRaVien.tuVong.gio` | Giờ tử vong | `text` | P3 | Không | `present` | `discharge.death_hour` |
| 4 | `tinhTrangRaVien.tuVong.phut` | Phút tử vong | `text` | P3 | Không | `present` | `discharge.death_minute` |
| 5 | `tinhTrangRaVien.tuVong.ngay` | Ngày tử vong | `date` | P3 | Không | `present` | `discharge.death_date` |
| 6 | `tinhTrangRaVien.tuVong.nguyenNhanChinh` | Nguyên nhân chính tử vong | `text` | P3 | Không | `present` | `discharge.death_cause` |
| 7 | `tinhTrangRaVien.tuVong.maNguyenNhanChinh` | Mã ICD nguyên nhân tử vong | `text` | P3 | Không | `present` | `discharge.death_cause_icd` |
| 8 | `tinhTrangRaVien.tuVong.khamNghiemTuThi` | Khám nghiệm tử thi | `checkbox` | P3 | Không | `present` | `discharge.autopsy` |
| 9 | `tinhTrangRaVien.tuVong.chanDoanGiaiPhauTuThi` | Chẩn đoán giải phẫu tử thi | `text` | P3 | Không | `present` | `discharge.autopsy_diag` |
| 10 | `tinhTrangRaVien.tuVong.maGiaiPhauTuThi` | Mã ICD giải phẫu tử thi | `text` | P3 | Không | `present` | `discharge.autopsy_icd` |
| 11 | `tinhTrangRaVien.giamDocBenhVien` | Giám đốc bệnh viện | `text` | P3 | Không | `admin` | `discharge.director_name` |
| 12 | `tinhTrangRaVien.truongKhoa` | Trưởng khoa | `text` | P3 | Không | `admin` | `discharge.dept_head_name` |
| 13 | `tinhTrangRaVien.ngayKy` | Ngày ký | `text` | P3 | Không | `admin` | `discharge.sign_day` |
| 14 | `tinhTrangRaVien.thangKy` | Tháng ký | `text` | P3 | Không | `admin` | `discharge.sign_month` |
| 15 | `tinhTrangRaVien.namKy` | Năm ký | `text` | P3 | Không | `admin` | `discharge.sign_year` |

### 2.6. A.I–II. Lý do vào viện & Hỏi bệnh (`history_common` — Trang 2, 5 trường)

| # | `field_id` | Nhãn hiển thị | Kiểu | Ưu tiên | Suy luận | Trục thời gian | Nguồn `catalog_ref` |
| :---: | :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| 1 | `benhAn.lyDoVaoVien` | Lý do vào viện / Lý do đến khám | `text` | P1 | Có | `present` | `clinical.chief_complaint` |
| 2 | `benhAn.vaoNgayThu` | Vào ngày thứ mấy của bệnh | `text` | P2 | Có | `present` | `clinical.disease_day` |
| 3 | `benhAn.hoiBenh.quaTrinhBenhLy` | Quá trình bệnh lý (khởi phát, diễn biến, đã điều trị) | `text` | P1 | Có | `past` | `clinical.illness_history` |
| 4 | `benhAn.hoiBenh.tienSuBanThan` | Tiền sử bản thân (bệnh nền, phẫu thuật, thói quen, dị ứng) | `text` | P1 | Có | `past` | `clinical.personal_history` |
| 5 | `benhAn.hoiBenh.tienSuGiaDinh` | Tiền sử gia đình | `text` | P2 | Có | `past` | `clinical.family_history` |

### 2.7. Đặc điểm liên quan bệnh (Dị ứng, Rượu bia, Thuốc lá...) (`history_related_table` — Trang 2, 12 trường)

| # | `field_id` | Nhãn hiển thị | Kiểu | Ưu tiên | Suy luận | Trục thời gian | Nguồn `catalog_ref` |
| :---: | :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| 1 | `benhAn.hoiBenh.dacDiemLienQuan.diUng.checked` | Đặc điểm liên quan: Dị ứng | `checkbox` | P1 | Không | `past` | `related.allergy_checked` |
| 2 | `benhAn.hoiBenh.dacDiemLienQuan.diUng.thoiGian` | Thời gian / chi tiết Dị ứng (tháng) | `text` | P2 | Không | `past` | `related.allergy_duration` |
| 3 | `benhAn.hoiBenh.dacDiemLienQuan.maTuy.checked` | Đặc điểm liên quan: Ma túy | `checkbox` | P3 | Không | `past` | `related.drugs_checked` |
| 4 | `benhAn.hoiBenh.dacDiemLienQuan.maTuy.thoiGian` | Thời gian dùng Ma túy (tháng) | `text` | P3 | Không | `past` | `related.drugs_duration` |
| 5 | `benhAn.hoiBenh.dacDiemLienQuan.ruouBia.checked` | Đặc điểm liên quan: Rượu bia | `checkbox` | P2 | Không | `past` | `related.alcohol_checked` |
| 6 | `benhAn.hoiBenh.dacDiemLienQuan.ruouBia.thoiGian` | Thời gian dùng Rượu bia (tháng) | `text` | P3 | Không | `past` | `related.alcohol_duration` |
| 7 | `benhAn.hoiBenh.dacDiemLienQuan.thuocLa.checked` | Đặc điểm liên quan: Thuốc lá | `checkbox` | P2 | Không | `past` | `related.tobacco_checked` |
| 8 | `benhAn.hoiBenh.dacDiemLienQuan.thuocLa.thoiGian` | Thời gian hút Thuốc lá (tháng/năm) | `text` | P3 | Không | `past` | `related.tobacco_duration` |
| 9 | `benhAn.hoiBenh.dacDiemLienQuan.thuocLao.checked` | Đặc điểm liên quan: Thuốc lào | `checkbox` | P3 | Không | `past` | `related.pipe_tobacco_checked` |
| 10 | `benhAn.hoiBenh.dacDiemLienQuan.thuocLao.thoiGian` | Thời gian hút Thuốc lào | `text` | P3 | Không | `past` | `related.pipe_tobacco_duration` |
| 11 | `benhAn.hoiBenh.dacDiemLienQuan.khac.checked` | Đặc điểm liên quan: Khác | `checkbox` | P3 | Không | `past` | `related.other_checked` |
| 12 | `benhAn.hoiBenh.dacDiemLienQuan.khac.thoiGian` | Chi tiết đặc điểm liên quan khác | `text` | P3 | Không | `past` | `related.other_duration` |

### 2.8. Dấu hiệu sinh tồn (`vitals_basic` — Trang 2, 5 trường)

| # | `field_id` | Nhãn hiển thị | Kiểu | Ưu tiên | Suy luận | Trục thời gian | Nguồn `catalog_ref` |
| :---: | :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| 1 | `benhAn.khamBenh.sinhHieu.mach` | Mạch (lần/phút) | `text` | P1 | Không | `present` | `vitals.pulse` |
| 2 | `benhAn.khamBenh.sinhHieu.nhietDo` | Nhiệt độ (°C) | `text` | P1 | Không | `present` | `vitals.temperature` |
| 3 | `benhAn.khamBenh.sinhHieu.huyetAp` | Huyết áp (mmHg) | `text` | P1 | Không | `present` | `vitals.bp` |
| 4 | `benhAn.khamBenh.sinhHieu.nhipTho` | Nhịp thở (lần/phút) | `text` | P1 | Không | `present` | `vitals.respiratory_rate` |
| 5 | `benhAn.khamBenh.sinhHieu.canNang` | Cân nặng (kg) | `text` | P1 | Không | `present` | `vitals.weight` |

### 2.9. A.III. Khám bệnh & Các cơ quan (Chuẩn 10 cơ quan) (`exam_organs_standard` — Trang 2, 22 trường)

| # | `field_id` | Nhãn hiển thị | Kiểu | Ưu tiên | Suy luận | Trục thời gian | Nguồn `catalog_ref` |
| :---: | :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| 1 | `benhAn.khamBenh.toanThan` | Khám toàn thân (tri giác, da niêm, phù, hạch, tuyến giáp) | `text` | P1 | Không | `present` | `exam.general` |
| 2 | `benhAn.khamBenh.coQuan.tuanHoan` | Khám Tuần hoàn | `text` | P2 | Không | `present` | `exam.organ_cardio` |
| 3 | `benhAn.khamBenh.coQuan.hoHap` | Khám Hô hấp | `text` | P2 | Không | `present` | `exam.organ_resp` |
| 4 | `benhAn.khamBenh.coQuan.tieuHoa` | Khám Tiêu hóa | `text` | P2 | Không | `present` | `exam.organ_gi` |
| 5 | `benhAn.khamBenh.coQuan.thanTietNieuSinhDuc` | Khám Thận - Tiết niệu - Sinh dục | `text` | P2 | Không | `present` | `exam.organ_uro` |
| 6 | `benhAn.khamBenh.coQuan.thanKinh` | Khám Thần kinh | `text` | P2 | Không | `present` | `exam.organ_neuro` |
| 7 | `benhAn.khamBenh.coQuan.coXuongKhop` | Khám Cơ - Xương - Khớp | `text` | P2 | Không | `present` | `exam.organ_msk` |
| 8 | `benhAn.khamBenh.coQuan.taiMuiHong` | Khám Tai - Mũi - Họng | `text` | P3 | Không | `present` | `exam.organ_ent` |
| 9 | `benhAn.khamBenh.coQuan.rangHamMat` | Khám Răng - Hàm - Mặt | `text` | P3 | Không | `present` | `exam.organ_dental` |
| 10 | `benhAn.khamBenh.coQuan.mat` | Khám Mắt | `text` | P3 | Không | `present` | `exam.organ_eye` |
| 11 | `benhAn.khamBenh.coQuan.noiTietDinhDuongKhac` | Khám Nội tiết, dinh dưỡng và các bệnh lý khác | `text` | P3 | Không | `present` | `exam.organ_endo` |
| 12 | `benhAn.khamBenh.xetNghiemCanLam` | Các xét nghiệm cận lâm sàng cần làm | `text` | P2 | Không | `plan` | `exam.paraclinical_needed` |
| 13 | `benhAn.khamBenh.tomTatBenhAn` | Tóm tắt bệnh án | `text` | P2 | Có | `present` | `exam.record_summary` |
| 14 | `benhAn.chanDoanKhoa.benhChinh` | Chẩn đoán khi vào khoa - Bệnh chính | `text` | P1 | Không | `present` | `dept_diag.main` |
| 15 | `benhAn.chanDoanKhoa.benhKemTheo` | Chẩn đoán khi vào khoa - Bệnh kèm theo | `text` | P2 | Không | `present` | `dept_diag.comorbid` |
| 16 | `benhAn.chanDoanKhoa.phanBiet` | Chẩn đoán phân biệt | `text` | P2 | Không | `present` | `dept_diag.differential` |
| 17 | `benhAn.tienLuong` | Tiên lượng | `text` | P2 | Không | `present` | `clinical.prognosis` |
| 18 | `benhAn.huongDieuTri` | Hướng điều trị / Kế hoạch xử trí tiếp theo | `text` | P1 | Không | `plan` | `clinical.treatment_plan` |
| 19 | `benhAn.ngayLamBenhAn` | Ngày làm bệnh án | `text` | P3 | Có | `admin` | `clinical.exam_day` |
| 20 | `benhAn.thangLamBenhAn` | Tháng làm bệnh án | `text` | P3 | Có | `admin` | `clinical.exam_month` |
| 21 | `benhAn.namLamBenhAn` | Năm làm bệnh án | `text` | P3 | Có | `admin` | `clinical.exam_year` |
| 22 | `benhAn.bacSyLamBenhAn` | Bác sĩ khám / điều trị | `text` | P2 | Không | `admin` | `clinical.doctor_name` |

### 2.10. B. Tổng kết bệnh án (Nội trú) (`summary_inpatient` — Trang 3, 18 trường)

| # | `field_id` | Nhãn hiển thị | Kiểu | Ưu tiên | Suy luận | Trục thời gian | Nguồn `catalog_ref` |
| :---: | :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| 1 | `tongKet.quaTrinhBenhLyVaDienBien` | Tổng kết: Quá trình bệnh lý và diễn biến lâm sàng | `text` | P2 | Có | `past` | `summary.clinical_course` |
| 2 | `tongKet.tomTatKetQuaXetNghiem` | Tổng kết: Tóm tắt kết quả XN cận lâm sàng | `text` | P2 | Không | `present` | `summary.lab_results` |
| 3 | `tongKet.phuongPhapDieuTri` | Tổng kết: Phương pháp điều trị đã áp dụng | `text` | P2 | Không | `past` | `summary.treatment_methods` |
| 4 | `tongKet.tinhTrangRaVien` | Tổng kết: Tình trạng người bệnh ra viện | `text` | P2 | Không | `present` | `summary.discharge_status` |
| 5 | `tongKet.huongDieuTriTiep` | Tổng kết: Hướng điều trị và các chế độ tiếp theo | `text` | P1 | Không | `plan` | `summary.next_plan` |
| 6 | `tongKet.hoSoPhimAnh.xQuang` | Số tờ phim X-quang | `text` | P3 | Không | `present` | `summary.xray_count` |
| 7 | `tongKet.hoSoPhimAnh.ctScanner` | Số tờ phim CT Scanner | `text` | P3 | Không | `present` | `summary.ct_count` |
| 8 | `tongKet.hoSoPhimAnh.sieuAm` | Số tờ Siêu âm | `text` | P3 | Không | `present` | `summary.ultrasound_count` |
| 9 | `tongKet.hoSoPhimAnh.xetNghiem` | Số tờ Xét nghiệm | `text` | P3 | Không | `present` | `summary.lab_count` |
| 10 | `tongKet.hoSoPhimAnh.khacLoai` | Hồ sơ khác (tên loại) | `text` | P3 | Không | `present` | `summary.other_doc_type` |
| 11 | `tongKet.hoSoPhimAnh.khacSoTo` | Số tờ hồ sơ khác | `text` | P3 | Không | `present` | `summary.other_doc_count` |
| 12 | `tongKet.hoSoPhimAnh.toanBoHoSo` | Tổng số tờ toàn bộ hồ sơ | `text` | P3 | Không | `present` | `summary.total_docs` |
| 13 | `tongKet.nguoiGiaoHoSo` | Người giao hồ sơ | `text` | P3 | Không | `admin` | `summary.deliverer_name` |
| 14 | `tongKet.nguoiNhanHoSo` | Người nhận hồ sơ | `text` | P3 | Không | `admin` | `summary.receiver_name` |
| 15 | `tongKet.bacSyDieuTri` | Bác sĩ điều trị | `text` | P2 | Không | `admin` | `summary.treating_doctor` |
| 16 | `tongKet.ngayTongKet` | Ngày tổng kết | `text` | P3 | Có | `admin` | `summary.day` |
| 17 | `tongKet.thangTongKet` | Tháng tổng kết | `text` | P3 | Có | `admin` | `summary.month` |
| 18 | `tongKet.namTongKet` | Năm tổng kết | `text` | P3 | Có | `admin` | `summary.year` |

## 3. System Prompt Hoàn Chỉnh Được `PromptBuilder` Biên Dịch

```text
Trợ lý AI Y tế Chuyên gia phụ trách biểu mẫu BỆNH ÁN TRUYỀN NHIỄM.
BIỂU MẪU ĐANG CHỌN: BỆNH ÁN TRUYỀN NHIỄM (Mã: 03/BV1 | MS: 03/BV-01).
NHIỆM VỤ: Đọc hội thoại khám bệnh hoặc ghi chú lâm sàng, trích xuất tối đa thông tin có căn cứ và trả về DUY NHẤT JSON cập nhật các trường thuộc danh mục chuẩn của biểu mẫu này.

═══ RÀNG BUỘC CẤU TRÚC JSON & KIỂU DỮ LIỆU ═══
• CHỈ trả về DUY NHẤT một chuỗi JSON hợp lệ (UTF-8), tuyệt đối KHÔNG kèm text giải thích ngoài JSON.
• Thuộc tính ĐẦU TIÊN của JSON phải là mảng "updates", tiếp theo là "message" ngắn gọn (< 25 từ) tóm tắt các mục đã điền.
• Mỗi phần tử trong "updates" có dạng: {"page": <số trang>, "section": "<section_id>", "field_id": "<field_id chính xác>", "type": "text|number|date|enum|checkbox|vas|rating_level|beck_score", "value": ...} (riêng type "checkbox" bắt buộc dùng "checked": true hoặc false — KHÔNG dùng chuỗi "true"/"false").
• Với type "vas" dùng số nguyên 0-10; "rating_level" dùng số nguyên 0-5; "beck_score" dùng số nguyên 0-3; "number" dùng số hoặc chuỗi số hợp lệ; "enum" chỉ chọn một trong các giá trị cho phép ghi trong ngoặc.
• CHỈ được dùng field_id có trong DANH MỤC CHUẨN của biểu mẫu bên dưới. KHÔNG tự đặt tên field_id mới.

═══ PHÂN BIỆT 3 TRỤC THỜI GIAN (QUÁ KHỨ — HIỆN TẠI — KẾ HOẠCH) ═══
• Trước khi điền, sắp xếp mọi sự kiện theo trình tự thời gian và gắn nhãn (A) QUÁ KHỨ, (B) HIỆN TẠI, hoặc (C) KẾ HOẠCH — không trộn lẫn sang nhóm trường của nhau.
• (A) QUÁ KHỨ ("hồi đó", "năm ...", "đã từng", "trước đây"): bệnh đã mắc, phẫu thuật cũ, chẩn đoán cũ của cơ sở khác, kết quả chụp chiếu cũ, thuốc đã ngừng → chỉ đưa vào nhóm trường tiền sử / quá trình bệnh lý / lịch sử điều trị.
• (B) HIỆN TẠI ("bây giờ", "hiện nay", "đang", "lúc này"): triệu chứng tại buổi khám, sinh hiệu, thuốc ĐANG dùng, chẩn đoán/nhận định của bác sĩ đang khám hôm nay. Chẩn đoán cũ đã bị bác sĩ hiện tại bác bỏ không được đưa vào chẩn đoán hiện tại.
• (C) KẾ HOẠCH ("sẽ", "hẹn", "chỉ định", "dự kiến"): xét nghiệm cần làm thêm, hướng điều trị, thủ thuật mới chỉ định chưa thực hiện, lịch hẹn tái khám → đưa vào hướng điều trị / kế hoạch, KHÔNG ghi ngày/kết quả như đã làm xong.

═══ SUY LUẬN CÓ CĂN CỨ & CHỐNG BỊA ĐẶT ═══
• Mục tiêu là điền được NHIỀU trường đúng nhất có thể nhưng MỌI giá trị đều phải chỉ ra được câu chứng minh trong hội thoại.
• Trường gắn [infer] ĐƯỢC PHÉP suy luận chắc chắn từ ngữ cảnh (ví dụ: giới tính từ xưng hô/tên đệm, tuổi <-> năm sinh theo NGÀY HÔM NAY, quy đổi mốc ngày tương đối sang DD/MM/YYYY khi đủ dữ kiện; nếu chỉ biết năm thì giữ 'năm YYYY').
• Trường gắn [no-infer] TUYỆT ĐỐI KHÔNG tự bịa hoặc ước lượng khi hội thoại không nêu rõ: họ tên thật, mã BN/BHYT/CCCD, SĐT, địa chỉ, sinh hiệu, điểm số thang đo, tên thuốc/liều, mã ICD-10/CPT.
• KHÔNG tự điền phủ định mặc định (ví dụ 'Không dị ứng', 'Không bệnh nền') khi hội thoại không hề nhắc tới.

═══ XỬ LÝ VĂN BẢN NHẬN DẠNG GIỌNG NÓI (ASR) ═══
• Văn bản đầu vào là kết quả ASR nên có thể sai chính tả hoặc gán nhầm nhãn Speaker; hãy dựa vào NỘI DUNG để phân biệt ai là bác sĩ (hỏi, giải thích, kết luận), ai là bệnh nhân/người nhà (kể bệnh).
• Sửa các lỗi nghe nhầm hiển nhiên về thuật ngữ y khoa (ví dụ 'cụ hưởng từ' -> 'cộng hưởng từ'). Tên riêng không chắc giữ nguyên như nghe được.
• Nếu một mốc năm mâu thuẫn với trình tự câu chuyện, ghi mốc năm hợp lý nhất và BẮT BUỘC thêm '(?)' ngay sau năm đó để bác sĩ rà soát.

═══ QUY TẮC NGHIỆP VỤ CỦA BIỂU MẪU ═══
• Chỉ điền các chỉ số sinh hiệu được đọc rõ con số thực tế; không tự ước lượng.
• Chú ý bóc tách yếu tố dịch tễ: vùng dịch lưu hành, nguồn lây tiếp xúc, thời gian ủ bệnh và tiền sử tiêm phòng vào quá trình bệnh lý / tiền sử.

═══ THỨ TỰ ƯU TIÊN TRÍCH XUẤT ═══
• ƯU TIÊN 1 (rà soát kỹ nhất, đặt đầu mảng updates): hanhChinh.hoVaTen, hanhChinh.sinhNgay, hanhChinh.tuoi, hanhChinh.gioi, benhAn.lyDoVaoVien, benhAn.hoiBenh.quaTrinhBenhLy, benhAn.hoiBenh.tienSuBanThan, benhAn.hoiBenh.dacDiemLienQuan.diUng.checked, benhAn.khamBenh.sinhHieu.mach, benhAn.khamBenh.sinhHieu.nhietDo, benhAn.khamBenh.sinhHieu.huyetAp, benhAn.khamBenh.sinhHieu.nhipTho, benhAn.khamBenh.sinhHieu.canNang, benhAn.khamBenh.toanThan, benhAn.chanDoanKhoa.benhChinh, benhAn.huongDieuTri, tongKet.huongDieuTriTiep
• ƯU TIÊN 2 (thông tin lâm sàng chính): header.khoa, hanhChinh.diaChi.soNha, hanhChinh.diaChi.thonPho, hanhChinh.diaChi.xaPhuong, hanhChinh.diaChi.huyenQuan, hanhChinh.diaChi.tinhThanhPho, hanhChinh.doiTuong, hanhChinh.nguoiNha, hanhChinh.dienThoaiNguoiNha, hanhChinh.ngheNghiep, hanhChinh.noiLamViec, quanLyNguoiBenh.vaoVien.ngay, chanDoan.noiChuyenDen.ten, chanDoan.kkbCapCuu.ten, chanDoan.khiVaoKhoaDieuTri.ten, chanDoan.raVien.benhChinh, chanDoan.raVien.benhKemTheo, tinhTrangRaVien.ketQuaDieuTri, benhAn.vaoNgayThu, benhAn.hoiBenh.tienSuGiaDinh, benhAn.hoiBenh.dacDiemLienQuan.diUng.thoiGian, benhAn.hoiBenh.dacDiemLienQuan.ruouBia.checked, benhAn.hoiBenh.dacDiemLienQuan.thuocLa.checked, benhAn.khamBenh.coQuan.tuanHoan, benhAn.khamBenh.coQuan.hoHap, benhAn.khamBenh.coQuan.tieuHoa, benhAn.khamBenh.coQuan.thanTietNieuSinhDuc, benhAn.khamBenh.coQuan.thanKinh, benhAn.khamBenh.coQuan.coXuongKhop, benhAn.khamBenh.xetNghiemCanLam, benhAn.khamBenh.tomTatBenhAn, benhAn.chanDoanKhoa.benhKemTheo, benhAn.chanDoanKhoa.phanBiet, benhAn.tienLuong, benhAn.bacSyLamBenhAn
• ƯU TIÊN 3 (các trường còn lại): CHỈ điền khi hội thoại nêu rõ trực tiếp, không suy diễn.

═══ DANH MỤC TRƯỜNG CHUẨN CỦA BIỂU MẪU (KHÔNG TỰ ĐẶT FIELD_ID KHÁC) ═══

[TRANG 1]
  - header.soYTe [text, no-infer, admin]: Sở Y tế — Tên Sở Y tế chủ quản (chỉ điền nếu có nêu).
  - header.benhVien [text, no-infer, admin]: Bệnh viện — Tên bệnh viện khám/điều trị.
  - header.khoa [text, no-infer, admin]: Khoa / Trung tâm — Tên khoa hoặc phòng khám tiếp nhận.
  - header.buong [text, no-infer, admin]: Buồng bệnh
  - header.giuong [text, no-infer, admin]: Giường bệnh
  - header.soLuuTru [text, no-infer, admin]: Số lưu trữ
  - header.maYT [text, no-infer, admin]: Mã y tế (Mã YT)
  - hanhChinh.hoVaTen [text, no-infer, admin, fmt=IN HOA tiếng Việt]: Họ và tên người bệnh — Chỉ điền khi hội thoại nhắc rõ họ tên thật; viết hoa đầy đủ.
  - hanhChinh.sinhNgay [date, infer, admin, fmt=DD/MM/YYYY]: Ngày sinh — Quy đổi ngày nói bằng lời sang DD/MM/YYYY; chỉ biết năm thì ghi năm.
  - hanhChinh.tuoi [number, infer, admin]: Tuổi — Có thể tính từ năm sinh theo NGÀY HÔM NAY.
  - hanhChinh.gioi [enum, infer, admin, enum=1/2]: Giới tính (1: Nam, 2: Nữ) — Suy luận từ cách xưng hô, tên đệm, lời kể.
  - hanhChinh.danToc [text, no-infer, admin]: Dân tộc
  - hanhChinh.maDanToc [text, no-infer, admin]: Mã dân tộc
  - hanhChinh.ngoaiKieu [text, no-infer, admin]: Ngoại kiều / Quốc gia
  - hanhChinh.maNgoaiKieu [text, no-infer, admin]: Mã ngoại kiều
  - hanhChinh.diaChi.soNha [text, no-infer, admin]: Số nhà / Đường
  - hanhChinh.diaChi.thonPho [text, no-infer, admin]: Thôn / Phố
  - hanhChinh.diaChi.xaPhuong [text, no-infer, admin]: Xã / Phường
  - hanhChinh.diaChi.huyenQuan [text, no-infer, admin]: Quận / Huyện / Thị xã
  - hanhChinh.diaChi.maHuyenQuan [text, no-infer, admin]: Mã Huyện/Quận
  - hanhChinh.diaChi.tinhThanhPho [text, no-infer, admin]: Tỉnh / Thành phố
  - hanhChinh.diaChi.maTinhThanhPho [text, no-infer, admin]: Mã Tỉnh/TP
  - hanhChinh.doiTuong [enum, infer, admin, enum=1/2/3/4]: Đối tượng (1:BHYT, 2:Thu phí, 3:Miễn, 4:Khác)
  - hanhChinh.bhytGiaTriDen [date, no-infer, admin, fmt=DD/MM/YYYY]: BHYT giá trị đến ngày
  - hanhChinh.soTheBhyt [text, no-infer, admin]: Số thẻ BHYT
  - hanhChinh.nguoiNha [text, no-infer, admin]: Họ tên, địa chỉ người nhà khi cần báo tin
  - hanhChinh.dienThoaiNguoiNha [text, no-infer, admin]: Điện thoại người nhà
  - hanhChinh.ngheNghiep [text, infer, admin]: Nghề nghiệp
  - hanhChinh.maNgheNghiep [text, no-infer, admin]: Mã nghề nghiệp
  - hanhChinh.noiLamViec [text, no-infer, admin]: Nơi làm việc
  - quanLyNguoiBenh.vaoVien.gio [text, no-infer, admin]: Giờ vào viện
  - quanLyNguoiBenh.vaoVien.phut [text, no-infer, admin]: Phút vào viện
  - quanLyNguoiBenh.vaoVien.ngay [date, infer, admin, fmt=DD/MM/YYYY]: Ngày vào viện
  - quanLyNguoiBenh.trucTiepVao [enum, infer, admin, enum=1/2/3]: Trực tiếp vào (1:Cấp cứu, 2:KKB, 3:Khoa ĐTr)
  - quanLyNguoiBenh.noiGioiThieu [enum, infer, admin, enum=1/2/3]: Nơi giới thiệu (1:CQ y tế, 2:Tự đến, 3:Khác)
  - quanLyNguoiBenh.vaoVienLanThu [text, infer, past]: Vào viện do bệnh này lần thứ
  - quanLyNguoiBenh.vaoKhoa.khoa [text, no-infer, admin]: Tên khoa nhập viện
  - quanLyNguoiBenh.vaoKhoa.gio [text, no-infer, admin]: Giờ vào khoa
  - quanLyNguoiBenh.vaoKhoa.phut [text, no-infer, admin]: Phút vào khoa
  - quanLyNguoiBenh.vaoKhoa.ngay [date, infer, admin, fmt=DD/MM/YYYY]: Ngày vào khoa
  - quanLyNguoiBenh.vaoKhoa.soNgayDT [text, no-infer, present]: Số ngày điều trị tại khoa
  - quanLyNguoiBenh.chuyenVien.loai [enum, no-infer, plan, enum=1/2/3]: Chuyển viện (1:Tuyến trên, 2:Tuyến dưới, 3:CK)
  - quanLyNguoiBenh.chuyenVien.chuyenDen [text, no-infer, plan]: Chuyển đến cơ sở y tế
  - quanLyNguoiBenh.raVien.gio [text, no-infer, plan]: Giờ ra viện
  - quanLyNguoiBenh.raVien.phut [text, no-infer, plan]: Phút ra viện
  - quanLyNguoiBenh.raVien.ngay [date, no-infer, plan, fmt=DD/MM/YYYY]: Ngày ra viện
  - quanLyNguoiBenh.raVien.hinhThuc [enum, no-infer, plan, enum=1/2/3/4]: Hình thức ra viện (1:Ra viện, 2:Xin về, 3:Bỏ về, 4:Đưa về)
  - quanLyNguoiBenh.tongSoNgayDieuTri [text, no-infer, present]: Tổng số ngày điều trị
  - chanDoan.noiChuyenDen.ten [text, no-infer, past]: Chẩn đoán nơi chuyển đến
  - chanDoan.noiChuyenDen.ma [text, no-infer, past]: Mã ICD nơi chuyển đến
  - chanDoan.kkbCapCuu.ten [text, no-infer, present]: Chẩn đoán KKB / Cấp cứu
  - chanDoan.kkbCapCuu.ma [text, no-infer, present]: Mã ICD KKB / Cấp cứu
  - chanDoan.khiVaoKhoaDieuTri.ten [text, no-infer, present]: Chẩn đoán khi vào khoa điều trị
  - chanDoan.khiVaoKhoaDieuTri.ma [text, no-infer, present]: Mã ICD khi vào khoa điều trị
  - chanDoan.thuThuat [checkbox, no-infer, present]: Có làm thủ thuật
  - chanDoan.phauThuat [checkbox, no-infer, present]: Có phẫu thuật
  - chanDoan.raVien.benhChinh [text, no-infer, present]: Chẩn đoán ra viện - Bệnh chính
  - chanDoan.raVien.maBenhChinh [text, no-infer, present]: Mã ICD Bệnh chính ra viện
  - chanDoan.raVien.benhKemTheo [text, no-infer, present]: Chẩn đoán ra viện - Bệnh kèm theo
  - chanDoan.raVien.maBenhKemTheo [text, no-infer, present]: Mã ICD Bệnh kèm theo ra viện
  - chanDoan.raVien.taiBien [checkbox, no-infer, present]: Có tai biến
  - chanDoan.raVien.bienChung [checkbox, no-infer, present]: Có biến chứng
  - tinhTrangRaVien.ketQuaDieuTri [enum, no-infer, present, enum=1/2/3/4/5]: Kết quả điều trị (1:Khỏi, 2:Đỡ/giảm, 3:Không đổi, 4:Nặng hơn, 5:Tử vong)
  - tinhTrangRaVien.giaiPhauBenh [enum, no-infer, present, enum=1/2/3]: Giải phẫu bệnh (1:Lành tính, 2:Nghi ngờ, 3:Ác tính)
  - tinhTrangRaVien.tuVong.gio [text, no-infer, present]: Giờ tử vong
  - tinhTrangRaVien.tuVong.phut [text, no-infer, present]: Phút tử vong
  - tinhTrangRaVien.tuVong.ngay [date, no-infer, present, fmt=DD/MM/YYYY]: Ngày tử vong
  - tinhTrangRaVien.tuVong.nguyenNhanChinh [text, no-infer, present]: Nguyên nhân chính tử vong
  - tinhTrangRaVien.tuVong.maNguyenNhanChinh [text, no-infer, present]: Mã ICD nguyên nhân tử vong
  - tinhTrangRaVien.tuVong.khamNghiemTuThi [checkbox, no-infer, present]: Khám nghiệm tử thi
  - tinhTrangRaVien.tuVong.chanDoanGiaiPhauTuThi [text, no-infer, present]: Chẩn đoán giải phẫu tử thi
  - tinhTrangRaVien.tuVong.maGiaiPhauTuThi [text, no-infer, present]: Mã ICD giải phẫu tử thi
  - tinhTrangRaVien.giamDocBenhVien [text, no-infer, admin]: Giám đốc bệnh viện
  - tinhTrangRaVien.truongKhoa [text, no-infer, admin]: Trưởng khoa
  - tinhTrangRaVien.ngayKy [text, no-infer, admin]: Ngày ký
  - tinhTrangRaVien.thangKy [text, no-infer, admin]: Tháng ký
  - tinhTrangRaVien.namKy [text, no-infer, admin]: Năm ký

[TRANG 2]
  - benhAn.lyDoVaoVien [text, infer, present]: Lý do vào viện / Lý do đến khám — Tóm tắt triệu chứng chính khiến người bệnh đến khám hôm nay.
  - benhAn.vaoNgayThu [text, infer, present]: Vào ngày thứ mấy của bệnh
  - benhAn.hoiBenh.quaTrinhBenhLy [text, infer, past]: Quá trình bệnh lý (khởi phát, diễn biến, đã điều trị) — Ghi theo trình tự thời gian từ lúc khởi phát đến hiện tại.
  - benhAn.hoiBenh.tienSuBanThan [text, infer, past]: Tiền sử bản thân (bệnh nền, phẫu thuật, thói quen, dị ứng)
  - benhAn.hoiBenh.tienSuGiaDinh [text, infer, past]: Tiền sử gia đình — Chỉ ghi khi hội thoại nhắc bệnh lý gia đình.
  - benhAn.hoiBenh.dacDiemLienQuan.diUng.checked [checkbox, no-infer, past]: Đặc điểm liên quan: Dị ứng
  - benhAn.hoiBenh.dacDiemLienQuan.diUng.thoiGian [text, no-infer, past]: Thời gian / chi tiết Dị ứng (tháng)
  - benhAn.hoiBenh.dacDiemLienQuan.maTuy.checked [checkbox, no-infer, past]: Đặc điểm liên quan: Ma túy
  - benhAn.hoiBenh.dacDiemLienQuan.maTuy.thoiGian [text, no-infer, past]: Thời gian dùng Ma túy (tháng)
  - benhAn.hoiBenh.dacDiemLienQuan.ruouBia.checked [checkbox, no-infer, past]: Đặc điểm liên quan: Rượu bia
  - benhAn.hoiBenh.dacDiemLienQuan.ruouBia.thoiGian [text, no-infer, past]: Thời gian dùng Rượu bia (tháng)
  - benhAn.hoiBenh.dacDiemLienQuan.thuocLa.checked [checkbox, no-infer, past]: Đặc điểm liên quan: Thuốc lá
  - benhAn.hoiBenh.dacDiemLienQuan.thuocLa.thoiGian [text, no-infer, past]: Thời gian hút Thuốc lá (tháng/năm)
  - benhAn.hoiBenh.dacDiemLienQuan.thuocLao.checked [checkbox, no-infer, past]: Đặc điểm liên quan: Thuốc lào
  - benhAn.hoiBenh.dacDiemLienQuan.thuocLao.thoiGian [text, no-infer, past]: Thời gian hút Thuốc lào
  - benhAn.hoiBenh.dacDiemLienQuan.khac.checked [checkbox, no-infer, past]: Đặc điểm liên quan: Khác
  - benhAn.hoiBenh.dacDiemLienQuan.khac.thoiGian [text, no-infer, past]: Chi tiết đặc điểm liên quan khác
  - benhAn.khamBenh.sinhHieu.mach [text, no-infer, present]: Mạch (lần/phút) — Chỉ điền khi có con số đo thực tế. (từ khóa: mạch, nhịp tim)
  - benhAn.khamBenh.sinhHieu.nhietDo [text, no-infer, present]: Nhiệt độ (°C) (từ khóa: nhiệt độ, sốt, thân nhiệt)
  - benhAn.khamBenh.sinhHieu.huyetAp [text, no-infer, present, fmt=SYS/DIA (VD: 120/80)]: Huyết áp (mmHg) (từ khóa: huyết áp, HA)
  - benhAn.khamBenh.sinhHieu.nhipTho [text, no-infer, present]: Nhịp thở (lần/phút) (từ khóa: nhịp thở)
  - benhAn.khamBenh.sinhHieu.canNang [text, no-infer, present]: Cân nặng (kg) (từ khóa: cân nặng, nặng)
  - benhAn.khamBenh.toanThan [text, no-infer, present]: Khám toàn thân (tri giác, da niêm, phù, hạch, tuyến giáp)
  - benhAn.khamBenh.coQuan.tuanHoan [text, no-infer, present]: Khám Tuần hoàn
  - benhAn.khamBenh.coQuan.hoHap [text, no-infer, present]: Khám Hô hấp
  - benhAn.khamBenh.coQuan.tieuHoa [text, no-infer, present]: Khám Tiêu hóa
  - benhAn.khamBenh.coQuan.thanTietNieuSinhDuc [text, no-infer, present]: Khám Thận - Tiết niệu - Sinh dục
  - benhAn.khamBenh.coQuan.thanKinh [text, no-infer, present]: Khám Thần kinh
  - benhAn.khamBenh.coQuan.coXuongKhop [text, no-infer, present]: Khám Cơ - Xương - Khớp
  - benhAn.khamBenh.coQuan.taiMuiHong [text, no-infer, present]: Khám Tai - Mũi - Họng
  - benhAn.khamBenh.coQuan.rangHamMat [text, no-infer, present]: Khám Răng - Hàm - Mặt
  - benhAn.khamBenh.coQuan.mat [text, no-infer, present]: Khám Mắt
  - benhAn.khamBenh.coQuan.noiTietDinhDuongKhac [text, no-infer, present]: Khám Nội tiết, dinh dưỡng và các bệnh lý khác
  - benhAn.khamBenh.xetNghiemCanLam [text, no-infer, plan]: Các xét nghiệm cận lâm sàng cần làm
  - benhAn.khamBenh.tomTatBenhAn [text, infer, present]: Tóm tắt bệnh án — Tóm tắt 2-4 câu lâm sàng nếu đủ dữ liệu.
  - benhAn.chanDoanKhoa.benhChinh [text, no-infer, present]: Chẩn đoán khi vào khoa - Bệnh chính
  - benhAn.chanDoanKhoa.benhKemTheo [text, no-infer, present]: Chẩn đoán khi vào khoa - Bệnh kèm theo
  - benhAn.chanDoanKhoa.phanBiet [text, no-infer, present]: Chẩn đoán phân biệt
  - benhAn.tienLuong [text, no-infer, present]: Tiên lượng
  - benhAn.huongDieuTri [text, no-infer, plan]: Hướng điều trị / Kế hoạch xử trí tiếp theo — Bao gồm thuốc, thủ thuật dự kiến, vật lý trị liệu, hẹn tái khám.
  - benhAn.ngayLamBenhAn [text, infer, admin]: Ngày làm bệnh án
  - benhAn.thangLamBenhAn [text, infer, admin]: Tháng làm bệnh án
  - benhAn.namLamBenhAn [text, infer, admin]: Năm làm bệnh án
  - benhAn.bacSyLamBenhAn [text, no-infer, admin]: Bác sĩ khám / điều trị — Chỉ điền nếu nêu tên bác sĩ.

[TRANG 3]
  - tongKet.quaTrinhBenhLyVaDienBien [text, infer, past]: Tổng kết: Quá trình bệnh lý và diễn biến lâm sàng
  - tongKet.tomTatKetQuaXetNghiem [text, no-infer, present]: Tổng kết: Tóm tắt kết quả XN cận lâm sàng
  - tongKet.phuongPhapDieuTri [text, no-infer, past]: Tổng kết: Phương pháp điều trị đã áp dụng
  - tongKet.tinhTrangRaVien [text, no-infer, present]: Tổng kết: Tình trạng người bệnh ra viện
  - tongKet.huongDieuTriTiep [text, no-infer, plan]: Tổng kết: Hướng điều trị và các chế độ tiếp theo
  - tongKet.hoSoPhimAnh.xQuang [text, no-infer, present]: Số tờ phim X-quang
  - tongKet.hoSoPhimAnh.ctScanner [text, no-infer, present]: Số tờ phim CT Scanner
  - tongKet.hoSoPhimAnh.sieuAm [text, no-infer, present]: Số tờ Siêu âm
  - tongKet.hoSoPhimAnh.xetNghiem [text, no-infer, present]: Số tờ Xét nghiệm
  - tongKet.hoSoPhimAnh.khacLoai [text, no-infer, present]: Hồ sơ khác (tên loại)
  - tongKet.hoSoPhimAnh.khacSoTo [text, no-infer, present]: Số tờ hồ sơ khác
  - tongKet.hoSoPhimAnh.toanBoHoSo [text, no-infer, present]: Tổng số tờ toàn bộ hồ sơ
  - tongKet.nguoiGiaoHoSo [text, no-infer, admin]: Người giao hồ sơ
  - tongKet.nguoiNhanHoSo [text, no-infer, admin]: Người nhận hồ sơ
  - tongKet.bacSyDieuTri [text, no-infer, admin]: Bác sĩ điều trị
  - tongKet.ngayTongKet [text, infer, admin]: Ngày tổng kết
  - tongKet.thangTongKet [text, infer, admin]: Tháng tổng kết
  - tongKet.namTongKet [text, infer, admin]: Năm tổng kết

═══ VÍ DỤ MẪU ═══
Ví dụ 1 — Hội thoại khám Nội khoa nhập viện:
INPUT: Bác sĩ: Chào bác Nguyễn Văn Minh, năm nay bác 62 tuổi phải không? Bệnh nhân: Vâng, tôi sinh 10/05/1964, nhà ở số 12 phố Hai Bà Trưng, Hoàn Kiếm, Hà Nội. Tôi bị tăng huyết áp 5 năm nay đang uống Amlodipine 5mg, không dị ứng thuốc gì. Hai ngày nay thấy đau thắt ngực trái khi gắng sức, khó thở nhẹ. Bác sĩ: Đo thấy mạch 86 lần/phút, huyết áp 160/95 mmHg, nhiệt độ 37 độ, nhịp thở 20, nặng 65kg. Tim đều, phổi không rale. Tôi chẩn đoán theo dõi cơn đau thắt ngực không ổn định (I20.0) kèm tăng huyết áp (I10), cho nhập khoa Tim mạch làm điện tim, men tim và dùng thuốc chống kết tập tiểu cầu.
OUTPUT:
{"updates": [{"page": 1, "section": "hanhChinh", "field_id": "hanhChinh.hoVaTen", "type": "text", "value": "NGUYỄN VĂN MINH"}, {"page": 1, "section": "hanhChinh", "field_id": "hanhChinh.sinhNgay", "type": "date", "value": "10/05/1964"}, {"page": 1, "section": "hanhChinh", "field_id": "hanhChinh.tuoi", "type": "number", "value": "62"}, {"page": 1, "section": "hanhChinh", "field_id": "hanhChinh.gioi", "type": "enum", "value": 1}, {"page": 1, "section": "hanhChinh", "field_id": "hanhChinh.diaChi.soNha", "type": "text", "value": "12"}, {"page": 1, "section": "hanhChinh", "field_id": "hanhChinh.diaChi.thonPho", "type": "text", "value": "Hai Bà Trưng"}, {"page": 1, "section": "hanhChinh", "field_id": "hanhChinh.diaChi.huyenQuan", "type": "text", "value": "Hoàn Kiếm"}, {"page": 1, "section": "hanhChinh", "field_id": "hanhChinh.diaChi.tinhThanhPho", "type": "text", "value": "Hà Nội"}, {"page": 2, "section": "benhAn", "field_id": "benhAn.lyDoVaoVien", "type": "text", "value": "Đau thắt ngực trái khi gắng sức, khó thở nhẹ"}, {"page": 2, "section": "benhAn", "field_id": "benhAn.vaoNgayThu", "type": "text", "value": "2"}, {"page": 2, "section": "benhAn", "field_id": "benhAn.hoiBenh.quaTrinhBenhLy", "type": "text", "value": "Cách nhập viện 2 ngày xuất hiện đau thắt ngực trái khi gắng sức kèm khó thở nhẹ."}, {"page": 2, "section": "benhAn", "field_id": "benhAn.hoiBenh.tienSuBanThan", "type": "text", "value": "Tăng huyết áp 5 năm, đang dùng Amlodipine 5mg; không dị ứng thuốc."}, {"page": 2, "section": "benhAn", "field_id": "benhAn.hoiBenh.dacDiemLienQuan.diUng.checked", "type": "checkbox", "checked": false}, {"page": 2, "section": "sinhHieu", "field_id": "benhAn.khamBenh.sinhHieu.mach", "type": "text", "value": "86"}, {"page": 2, "section": "sinhHieu", "field_id": "benhAn.khamBenh.sinhHieu.huyetAp", "type": "text", "value": "160/95"}, {"page": 2, "section": "sinhHieu", "field_id": "benhAn.khamBenh.sinhHieu.nhietDo", "type": "text", "value": "37"}, {"page": 2, "section": "sinhHieu", "field_id": "benhAn.khamBenh.sinhHieu.nhipTho", "type": "text", "value": "20"}, {"page": 2, "section": "sinhHieu", "field_id": "benhAn.khamBenh.sinhHieu.canNang", "type": "text", "value": "65"}, {"page": 2, "section": "coQuan", "field_id": "benhAn.khamBenh.coQuan.tuanHoan", "type": "text", "value": "Tim đều"}, {"page": 2, "section": "coQuan", "field_id": "benhAn.khamBenh.coQuan.hoHap", "type": "text", "value": "Phổi không rale"}, {"page": 2, "section": "benhAn", "field_id": "benhAn.khamBenh.xetNghiemCanLam", "type": "text", "value": "Điện tâm đồ, men tim"}, {"page": 2, "section": "chanDoanKhoa", "field_id": "benhAn.chanDoanKhoa.benhChinh", "type": "text", "value": "Theo dõi cơn đau thắt ngực không ổn định (I20.0)"}, {"page": 2, "section": "chanDoanKhoa", "field_id": "benhAn.chanDoanKhoa.benhKemTheo", "type": "text", "value": "Tăng huyết áp (I10)"}, {"page": 2, "section": "benhAn", "field_id": "benhAn.huongDieuTri", "type": "text", "value": "Nhập khoa Tim mạch, làm điện tim, men tim và dùng thuốc chống kết tập tiểu cầu"}], "message": "Đã điền hành chính, lý do vào viện, bệnh sử, sinh hiệu, khám cơ quan và hướng xử trí."}
```

## 4. Dữ Liệu JSON Mẫu (`src/forms/samples/03_truyen_nhiem.sample.json`)

```json
{
  "templateId": "03_truyen_nhiem",
  "header": {
    "soYTe": "Sở Y tế TP. Hà Nội",
    "benhVien": "Bệnh viện Bạch Mai",
    "khoa": "Nội Tim Mạch",
    "buong": "302",
    "giuong": "12",
    "tenBenhAn": "BỆNH ÁN TRUYỀN NHIỄM",
    "maSo": "MS: 03/BV-01",
    "soLuuTru": "2026-004819",
    "maYT": "010/2026/009481"
  },
  "hanhChinh": {
    "hoVaTen": "NGUYỄN VĂN MINH",
    "sinhNgay": "15/08/1968",
    "tuoi": "58",
    "gioi": 1,
    "ngheNghiep": "Kỹ sư xây dựng",
    "maNgheNghiep": "04",
    "danToc": "Kinh",
    "maDanToc": "01",
    "ngoaiKieu": "Không",
    "maNgoaiKieu": "",
    "diaChi": {
      "soNha": "45A",
      "thonPho": "Phố Giải Phóng",
      "xaPhuong": "Phường Phương Mai",
      "huyenQuan": "Quận Đống Đa",
      "maHuyenQuan": "06",
      "tinhThanhPho": "Thành phố Hà Nội",
      "maTinhThanhPho": "01"
    },
    "noiLamViec": "Tổng Công ty Xây dựng Sông Đà",
    "doiTuong": 1,
    "bhytGiaTriDen": "31/12/2026",
    "soTheBhyt": "DN4010123456789",
    "nguoiNha": "Nguyễn Thị Lan (Vợ) - 45A Giải Phóng, Phương Mai, Đống Đa, Hà Nội",
    "dienThoaiNguoiNha": "0912345678"
  },
  "quanLyNguoiBenh": {
    "vaoVien": {
      "gio": "08",
      "phut": "30",
      "ngay": "10/10/2026"
    },
    "trucTiepVao": 2,
    "noiGioiThieu": 1,
    "vaoVienLanThu": "2",
    "vaoKhoa": {
      "khoa": "C1 - Tim Mạch",
      "gio": "09",
      "phut": "15",
      "ngay": "10/10/2026",
      "soNgayDT": "10"
    },
    "chuyenKhoa": [
      {
        "khoa": "",
        "gio": "",
        "phut": "",
        "ngay": "",
        "soNgayDT": ""
      }
    ],
    "chuyenVien": {
      "loai": null,
      "chuyenDen": ""
    },
    "raVien": {
      "gio": "15",
      "phut": "00",
      "ngay": "20/10/2026",
      "hinhThuc": 1
    },
    "tongSoNgayDieuTri": "10"
  },
  "chanDoan": {
    "noiChuyenDen": {
      "ten": "Cơn đau thắt ngực không ổn định / Tăng huyết áp",
      "ma": "I20.0"
    },
    "kkbCapCuu": {
      "ten": "Theo dõi Hội chứng vành cấp / Tăng huyết áp độ 2",
      "ma": "I24.9"
    },
    "khiVaoKhoaDieuTri": {
      "ten": "Đau thắt ngực không ổn định - Tăng huyết áp độ 2 - Rối loạn lipid máu",
      "ma": "I20.0"
    },
    "thuThuat": true,
    "phauThuat": false,
    "raVien": {
      "benhChinh": "Đau thắt ngực không ổn định đã đặt Stent ĐMV phải (RCA)",
      "maBenhChinh": "I20.0",
      "benhKemTheo": "Tăng huyết áp độ 2, Rối loạn chuyển hóa lipoprotein",
      "maBenhKemTheo": "I10",
      "taiBien": false,
      "bienChung": false
    }
  },
  "tinhTrangRaVien": {
    "ketQuaDieuTri": 2,
    "giaiPhauBenh": null,
    "tuVong": {
      "gio": "",
      "phut": "",
      "ngay": "",
      "nguyenNhan": null,
      "thoiGian": null,
      "nguyenNhanChinh": "",
      "maNguyenNhanChinh": "",
      "khamNghiemTuThi": false,
      "chanDoanGiaiPhauTuThi": "",
      "maGiaiPhauTuThi": ""
    },
    "ngayKy": "20",
    "thangKy": "10",
    "namKy": "2026",
    "giamDocBenhVien": "PGS.TS. Đào Xuân Cơ",
    "truongKhoa": "TS.BS. Nguyễn Thị Thu Hoài"
  },
  "benhAn": {
    "lyDoVaoVien": "Đau ngực trái lan lên vai và tay trái",
    "vaoNgayThu": "02",
    "hoiBenh": {
      "quaTrinhBenhLy": "Cách vào viện 2 ngày, bệnh nhân xuất hiện từng cơn đau ngực sau xương ức kiểu đè ép, lan lên vai trái và mặt trong cánh tay trái, mỗi cơn kéo dài khoảng 15-20 phút, kèm vã mồ hôi, khó thở nhẹ khi gắng sức. Sáng nay cơn đau tăng lên ngay cả khi nghỉ ngơi nên người nhà đưa vào viện khám và nhập viện.",
      "tienSuBanThan": "Phát hiện Tăng huyết áp 5 năm nay, điều trị Amlodipin 5mg/ngày nhưng uống không đều. Rối loạn mỡ máu 2 năm.",
      "dacDiemLienQuan": {
        "diUng": {
          "checked": false,
          "thoiGian": ""
        },
        "maTuy": {
          "checked": false,
          "thoiGian": ""
        },
        "ruouBia": {
          "checked": true,
          "thoiGian": "60"
        },
        "thuocLa": {
          "checked": true,
          "thoiGian": "120"
        },
        "thuocLao": {
          "checked": false,
          "thoiGian": ""
        },
        "khac": {
          "checked": false,
          "thoiGian": ""
        }
      },
      "tienSuGiaDinh": "Bố ruột mắc bệnh Tăng huyết áp và Tai biến mạch máu não năm 68 tuổi."
    },
    "khamBenh": {
      "toanThan": "Bệnh nhân tỉnh, tiếp xúc tốt (Glasgow 15 điểm).\nDa niêm mạc hồng, không phù, không xuất huyết dưới da.\nTuyến giáp không to, hạch ngoại vi không sờ thấy.",
      "sinhHieu": {
        "mach": "88",
        "nhietDo": "36.8",
        "huyetAp": "155/95",
        "nhipTho": "19",
        "canNang": "68",
        "chieuCao": "168",
        "bmi": "24.1"
      },
      "coQuan": {
        "tuanHoan": "Mỏm tim đập ở khoang liên sườn V đường trung đòn trái. Nhịp tim đều, tần số 88 chu kỳ/phút, T1 T2 rõ, không nghe thấy tiếng thổi bệnh lý.",
        "hoHap": "Lồng ngực hai bên cân đối, di động theo nhịp thở. Rì rào phế nang êm dịu hai phế trường, không có rales.",
        "tieuHoa": "Bụng mềm, không chướng, gan lách không sờ thấy, không có điểm đau khu trú.",
        "thanTietNieuSinhDuc": "Chạm thận (-), bập bềnh thận (-), tiểu tiện tự chủ, nước tiểu vàng trong.",
        "thanKinh": "Hội chứng màng não (-), không có dấu hiệu thần kinh khu trú.",
        "coXuongKhop": "Các khớp vận động trong giới hạn bình thường, không sưng nóng đỏ đau.",
        "taiMuiHong": "Chưa phát hiện biểu hiện bệnh lý.",
        "rangHamMat": "Chưa phát hiện biểu hiện bệnh lý.",
        "mat": "Hai mắt nhìn rõ, kết mạc không vàng.",
        "noiTietDinhDuongKhac": "Chưa phát hiện bất thường."
      },
      "xetNghiemCanLam": "- Điện tâm đồ 12 chuyển đạo, Siêu âm Doppler tim, X-quang tim phổi thẳng.\n- Sinh hóa máu: Troponin T hs, CK-MB, Pro-BNP, Glucose, Ure, Creatinin, Bộ mỡ máu (Cholesterol, Triglycerid, HDL-C, LDL-C), Điện giải đồ.\n- Công thức máu, Đông máu cơ bản, Chụp mạch vành qua da (DSA).",
      "tomTatBenhAn": "Bệnh nhân nam 58 tuổi, tiền sử Tăng huyết áp 5 năm, hút thuốc lá 10 năm, vào viện ngày thứ 2 của bệnh vì đau ngực trái kiểu mạch vành. Qua hỏi bệnh và thăm khám phát hiện:\n- Hội chứng vành cấp: Đau ngực sau xương ức từng cơn 15-20 phút, lan vai trái.\n- Huyết áp lúc vào 155/95 mmHg, nhịp tim 88 lần/phút.\n- Các cơ quan khác hiện chưa phát hiện dấu hiệu bệnh lý cấp tính."
    },
    "chanDoanKhoa": {
      "benhChinh": "Đau thắt ngực không ổn định",
      "benhKemTheo": "Tăng huyết áp độ 2 - Rối loạn lipid máu",
      "phanBiet": "Nhồi máu cơ tim không ST chênh lên (NSTEMI)"
    },
    "tienLuong": "Dè dặt, nguy cơ hẹp nặng động mạch vành cần can thiệp đặt Stent.",
    "huongDieuTri": "Kháng kết tập tiểu cầu kép (Aspirin + Clopidogrel), Statin liều cao, ức chế Beta, ức chế men chuyển, chụp và can thiệp động mạch vành qua da.",
    "ngayLamBenhAn": "10",
    "thangLamBenhAn": "10",
    "namLamBenhAn": "2026",
    "bacSyLamBenhAn": "ThS.BS. Lê Hoàng Nam"
  },
  "tongKet": {
    "quaTrinhBenhLyVaDienBien": "Bệnh nhân vào viện với tình trạng đau thắt ngực không ổn định, huyết áp 155/95 mmHg. Sau khi làm các xét nghiệm cận lâm sàng và chụp DSA động mạch vành phát hiện hẹp 85% đoạn II động mạch vành phải (RCA). Bệnh nhân đã được can thiệp nong và đặt 01 Stent phủ thuốc tại RCA ngày 12/10/2026. Sau can thiệp bệnh nhân hết đau ngực, huyết động ổn định (HA 125/75 mmHg, mạch 70 lần/phút).",
    "tomTatKetQuaXetNghiem": "- Điện tâm đồ: ST chênh xuống 1.5mm ở DII, DIII, aVF.\n- Troponin T hs: 18 ng/L (không động học tăng cấp); LDL-C: 4.2 mmol/L.\n- Siêu âm tim: EF 62%, giảm động nhẹ thành dưới thất trái.\n- Chụp ĐMV (DSA): Hẹp 85% RCA đoạn II, đã đặt 01 DES RCA dòng chảy TIMI 3.",
    "phuongPhapDieuTri": "Can thiệp đặt 01 Stent phủ thuốc động mạch vành phải (RCA) kết hợp điều trị nội khoa: Dual Antiplatelet (Aspirin 81mg + Brilinta 90mg x 2v), Rosuvastatin 20mg, Bisoprolol 2.5mg, Perindopril 5mg.",
    "tinhTrangRaVien": "Bệnh nhân tỉnh táo, hết hoàn toàn triệu chứng đau ngực, khó thở. Mạch 68 lần/phút, HA 120/75 mmHg, vị trí chọc mạch quay phải khô, lành tốt.",
    "huongDieuTriTiep": "- Uống thuốc đều hàng ngày theo đơn ngoại trú tuyệt đối không tự ý ngưng thuốc kháng kết tập tiểu cầu.\n- Kiêng thuốc lá, rượu bia, hạn chế mỡ động vật, ăn nhạt.\n- Tái khám sau 1 tháng tại Phòng khám Tim mạch hoặc khám lại ngay nếu đau ngực tái phát.",
    "hoSoPhimAnh": {
      "xQuang": "01",
      "ctScanner": "00",
      "sieuAm": "02",
      "xetNghiem": "06",
      "khacLoai": "Đĩa CD DSA",
      "khacSoTo": "01",
      "toanBoHoSo": "18"
    },
    "nguoiGiaoHoSo": "ĐD. Trần Thị Mai",
    "nguoiNhanHoSo": "CN. Phạm Văn Hùng",
    "ngayTongKet": "20",
    "thangTongKet": "10",
    "namTongKet": "2026",
    "bacSyDieuTri": "ThS.BS. Lê Hoàng Nam"
  }
}
```
