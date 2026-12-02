"""
MohFormRenderService:
1. Render HTML A4 chuẩn Bộ Y tế (Thông tư 32/2023/TT-BYT) cho 29 mẫu `01`–`29`
   và generic v2 HTML fallback cho các form mở rộng sau này (`render_engine == "generic_v2"`).
2. Xuất PDF trực tiếp trên Server (KHÔNG dùng trình duyệt / headless Chrome):
   - Engine mặc định: PyMuPDF (`fitz.Story` + `fitz.DocumentWriter` + Vietnamese TTF fonts).
   - Engine tùy chọn: LaTeX (`xelatex` / `pdflatex`) thông qua `moh_latex_service`.
"""

import html
import io
import os
import re
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    import fitz  # PyMuPDF
    PYMUPDF_AVAILABLE = True
except ImportError:
    PYMUPDF_AVAILABLE = False

from src.services.form_registry_service import form_registry_service
from src.services.moh_latex_service import (
    build_latex_from_json,
    compile_latex_to_pdf_bytes,
    find_latex_compiler,
)

BASE_DIR = Path(__file__).resolve().parent.parent.parent
PDF_OUTPUT_DIR = BASE_DIR / "outputs" / "pdf"


def _esc(val: Any) -> str:
    if val is None:
        return ""
    return html.escape(str(val))


def _safe_dict(val: Any) -> Dict[str, Any]:
    return val if isinstance(val, dict) else {}


def _char_boxes(value: Any, length: int) -> str:
    clean = str(value or "").replace("/", "").replace("-", "").replace(" ", "")
    chars = list(clean[:length])
    while len(chars) < length:
        chars.append("")
    return "".join(f'<span class="med-char-box">{_esc(ch)}</span>' for ch in chars)


def _check_item(label: str, checked: bool) -> str:
    mark = "X" if checked else ""
    return (
        f'<span style="white-space:nowrap;margin-right:8px;">'
        f'{_esc(label)} <span class="med-check-box">{mark}</span></span>'
    )


def resolve_unicode_font_files() -> Tuple[Optional[Path], Optional[Path], Optional[Path]]:
    """
    Tìm bộ font TrueType tiếng Việt (regular, bold, italic) cho fitz.Story.
    Ưu tiên: PDF_FONT_REGULAR/BOLD -> src/static/assets/fonts -> Windows Fonts -> Linux/macOS fonts.
    """
    project_fonts = BASE_DIR / "src" / "static" / "assets" / "fonts"
    win_fonts = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"

    candidates = [
        (os.getenv("PDF_FONT_REGULAR"), os.getenv("PDF_FONT_BOLD"), None),
        (project_fonts / "NotoSans-Regular.ttf", project_fonts / "NotoSans-Bold.ttf", None),
        (project_fonts / "DejaVuSans.ttf", project_fonts / "DejaVuSans-Bold.ttf", None),
        (win_fonts / "times.ttf", win_fonts / "timesbd.ttf", win_fonts / "timesi.ttf"),
        (win_fonts / "arial.ttf", win_fonts / "arialbd.ttf", win_fonts / "ariali.ttf"),
        (win_fonts / "tahoma.ttf", win_fonts / "tahomabd.ttf", None),
        (Path("/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"), Path("/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"), None),
        (Path("/usr/share/fonts/truetype/noto/NotoSerif-Regular.ttf"), Path("/usr/share/fonts/truetype/noto/NotoSerif-Bold.ttf"), None),
        (Path("/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf"), Path("/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf"), None),
        (Path("/System/Library/Fonts/Supplemental/Times New Roman.ttf"), Path("/System/Library/Fonts/Supplemental/Times New Roman Bold.ttf"), None),
    ]
    for reg, bold, ital in candidates:
        if reg and Path(str(reg)).is_file():
            reg_p = Path(str(reg))
            bold_p = Path(str(bold)) if bold and Path(str(bold)).is_file() else reg_p
            ital_p = Path(str(ital)) if ital and Path(str(ital)).is_file() else reg_p
            return reg_p, bold_p, ital_p
    return None, None, None


A4_PRINT_CSS = """
@page {
  size: A4 portrait;
  margin: 12mm 14mm 12mm 16mm;
}
* {
  box-sizing: border-box;
  -webkit-print-color-adjust: exact;
  print-color-adjust: exact;
}
body {
  margin: 0;
  padding: 16px;
  font-family: "Times New Roman", Times, serif;
  font-size: 11.5pt;
  line-height: 1.38;
  color: #000;
  background: #e9eef6;
}
.a4-page {
  width: 210mm;
  min-height: 280mm;
  padding: 12mm 14mm 12mm 16mm;
  margin: 0 auto 14px auto;
  background: #fff;
  box-shadow: 0 2px 10px rgba(15, 23, 42, 0.12);
  page-break-after: always;
  break-after: page;
}
.a4-page:last-child {
  page-break-after: auto;
  break-after: auto;
}
.med-dotted-line {
  border-bottom: 1px dotted #333;
  display: inline-block;
  min-height: 1.15em;
  padding: 0 4px;
  font-weight: 500;
}
.med-char-box {
  display: inline-block;
  width: 17px;
  height: 19px;
  line-height: 18px;
  border: 1px solid #111;
  font-size: 10.5pt;
  font-weight: 600;
  margin-right: -1px;
  text-align: center;
  vertical-align: middle;
  background: #fff;
}
.med-check-box {
  display: inline-block;
  width: 14px;
  height: 14px;
  line-height: 13px;
  border: 1px solid #111;
  font-size: 9.5pt;
  font-weight: bold;
  text-align: center;
  vertical-align: middle;
  margin-left: 3px;
  margin-right: 6px;
}
table.med-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 10.5pt;
}
table.med-table th,
table.med-table td {
  border: 1px solid #111;
  padding: 4px 6px;
  vertical-align: top;
}
@media print {
  body { background: #fff; padding: 0; }
  .a4-page { width: 100%; min-height: auto; margin: 0; padding: 0; box-shadow: none; }
}
"""


def _render_outpatient_html(schema: Dict[str, Any], data: Dict[str, Any]) -> str:
    header = _safe_dict(data.get("header"))
    hc = _safe_dict(data.get("hanhChinh"))
    ba = _safe_dict(data.get("benhAn"))
    tk = _safe_dict(data.get("tongKet"))
    dia_chi = hc.get("diaChi") if isinstance(hc.get("diaChi"), dict) else {"soNha": hc.get("diaChi", "")}
    hoi_benh = _safe_dict(ba.get("hoiBenh"))
    kham_benh = _safe_dict(ba.get("khamBenh"))
    sinh_hieu = _safe_dict(kham_benh.get("sinhHieu"))
    den_kham = _safe_dict(hc.get("denKhamLuc"))
    cd_rv = _safe_dict(tk.get("chanDoanRaVien"))
    ho_so = _safe_dict(tk.get("hoSoPhimAnh"))

    title = header.get("tenBenhAn") or schema.get("title_vi", "BỆNH ÁN NGOẠI TRÚ")
    ma_so = header.get("maSo") or schema.get("official_code", "MS: 15/BV-01")

    return f"""<!DOCTYPE html>
<html lang="vi">
<head><meta charset="UTF-8" /><title>{_esc(title)}</title><style>{A4_PRINT_CSS}</style></head>
<body>
  <div class="a4-page">
    <table style="width:100%;margin-bottom:8px;">
      <tr>
        <td style="width:34%;vertical-align:top;">
          <div>Sở Y tế: <span class="med-dotted-line">{_esc(header.get("soYTe"))}</span></div>
          <div>Bệnh viện: <span class="med-dotted-line">{_esc(header.get("benhVien"))}</span></div>
          <div>Khoa: <span class="med-dotted-line">{_esc(header.get("khoa"))}</span></div>
        </td>
        <td style="width:36%;text-align:center;vertical-align:middle;">
          <div style="font-size:15pt;font-weight:bold;text-transform:uppercase;">{_esc(title)}</div>
        </td>
        <td style="width:30%;vertical-align:top;">
          <div>{_esc(ma_so)}</div>
          <div>Số ngoại trú: <span class="med-dotted-line">{_esc(header.get("soNgoaiTru"))}</span></div>
          <div>Số lưu trữ: <span class="med-dotted-line">{_esc(header.get("soLuuTru"))}</span></div>
          <div>Mã YT: <span class="med-dotted-line">{_esc(header.get("maYT"))}</span></div>
        </td>
      </tr>
    </table>

    <div style="font-weight:bold;margin:4px 0;">I. HÀNH CHÍNH:</div>
    <div style="margin-bottom:4px;">
      1. Họ và tên (In hoa): <strong class="med-dotted-line" style="min-width:200px;">{_esc(hc.get("hoVaTen"))}</strong>
      &nbsp; 2. Sinh ngày: {_char_boxes(hc.get("sinhNgay", ""), 8)}
      &nbsp; Tuổi: {_char_boxes(hc.get("tuoi", ""), 2)}
    </div>
    <div style="margin-bottom:4px;">
      3. Giới: {_check_item("1. Nam", hc.get("gioi") == 1)} {_check_item("2. Nữ", hc.get("gioi") == 2)}
      &nbsp; 4. Nghề nghiệp: <span class="med-dotted-line">{_esc(hc.get("ngheNghiep"))}</span>
      &nbsp; 5. Dân tộc: <span class="med-dotted-line">{_esc(hc.get("danToc"))}</span>
    </div>
    <div style="margin-bottom:4px;">
      6. Địa chỉ: Số nhà <span class="med-dotted-line">{_esc(dia_chi.get("soNha"))}</span>
      Thôn/phố: <span class="med-dotted-line">{_esc(dia_chi.get("thonPho"))}</span>
      Xã/phường: <span class="med-dotted-line">{_esc(dia_chi.get("xaPhuong"))}</span>
      Huyện/Q: <span class="med-dotted-line">{_esc(dia_chi.get("huyenQuan"))}</span>
      Tỉnh/TP: <span class="med-dotted-line">{_esc(dia_chi.get("tinhThanhPho"))}</span>
    </div>
    <div style="margin-bottom:4px;">
      7. Nơi làm việc: <span class="med-dotted-line">{_esc(hc.get("noiLamViec"))}</span>
      &nbsp; 8. Đối tượng: {_check_item("1.BHYT", hc.get("doiTuong") == 1)} {_check_item("2.Thu phí", hc.get("doiTuong") == 2)} {_check_item("3.Miễn", hc.get("doiTuong") == 3)} {_check_item("4.Khác", hc.get("doiTuong") == 4)}
    </div>
    <div style="margin-bottom:4px;">
      9. BHYT giá trị đến: <span class="med-dotted-line">{_esc(hc.get("bhytGiaTriDen"))}</span>
      &nbsp; Số thẻ BHYT: {_char_boxes(hc.get("soTheBhyt", ""), 15)}
    </div>
    <div style="margin-bottom:4px;">
      10. Người nhà báo tin: <span class="med-dotted-line">{_esc(hc.get("nguoiNha"))}</span>
      &nbsp; ĐT: <span class="med-dotted-line">{_esc(hc.get("dienThoaiNguoiNha"))}</span>
    </div>
    <div style="margin-bottom:6px;">
      11. Đến khám lúc: {_esc(den_kham.get("gio"))}h{_esc(den_kham.get("phut"))} ngày {_esc(den_kham.get("ngay"))}
      &nbsp; 12. Chẩn đoán nơi giới thiệu: <span class="med-dotted-line">{_esc(hc.get("chanDoanNoiGioiThieu"))}</span>
    </div>

    <div style="font-weight:bold;margin:4px 0;">II. LÝ DO VÀO VIỆN: <span class="med-dotted-line" style="min-width:300px;">{_esc(ba.get("lyDoVaoVien"))}</span></div>
    <div style="font-weight:bold;margin:4px 0;">III. HỎI BỆNH:</div>
    <div style="margin-bottom:4px;"><strong>1. Quá trình bệnh lý:</strong> <div class="med-dotted-line" style="width:100%;display:block;">{_esc(hoi_benh.get("quaTrinhBenhLy"))}</div></div>
    <div style="margin-bottom:4px;"><strong>2. Tiền sử bệnh:</strong> Bản thân: <span class="med-dotted-line">{_esc(hoi_benh.get("tienSuBanThan"))}</span> | Gia đình: <span class="med-dotted-line">{_esc(hoi_benh.get("tienSuGiaDinh"))}</span></div>

    <div style="font-weight:bold;margin:4px 0;">IV. KHÁM BỆNH:</div>
    <table style="width:100%;margin-bottom:6px;">
      <tr>
        <td style="width:68%;vertical-align:top;padding-right:8px;">
          <div><strong>1. Toàn thân:</strong> <div class="med-dotted-line" style="width:100%;display:block;">{_esc(kham_benh.get("toanThan"))}</div></div>
          <div style="margin-top:4px;"><strong>2. Các bộ phận:</strong> <div class="med-dotted-line" style="width:100%;display:block;">{_esc(kham_benh.get("cacBoPhan"))}</div></div>
        </td>
        <td style="width:32%;vertical-align:top;border:1px solid #111;padding:6px;font-style:italic;">
          <div>Mạch: <strong>{_esc(sinh_hieu.get("mach"))}</strong> l/p</div>
          <div>Nhiệt độ: <strong>{_esc(sinh_hieu.get("nhietDo"))}</strong> °C</div>
          <div>Huyết áp: <strong>{_esc(sinh_hieu.get("huyetAp"))}</strong> mmHg</div>
          <div>Nhịp thở: <strong>{_esc(sinh_hieu.get("nhipTho"))}</strong> l/p</div>
          <div>Cân nặng: <strong>{_esc(sinh_hieu.get("canNang"))}</strong> kg</div>
        </td>
      </tr>
    </table>
    <div style="margin-bottom:4px;"><strong>3. Tóm tắt kết quả cận lâm sàng:</strong> <span class="med-dotted-line">{_esc(kham_benh.get("tomTatKetQuaCanLamSang"))}</span></div>
    <div style="margin-bottom:4px;"><strong>4. Chẩn đoán ban đầu:</strong> <span class="med-dotted-line">{_esc(kham_benh.get("chanDoanBanDau"))}</span></div>
    <div style="margin-bottom:4px;"><strong>5. Đã xử lý:</strong> <span class="med-dotted-line">{_esc(kham_benh.get("daXuLy"))}</span></div>
    <div style="margin-bottom:4px;"><strong>6. Chẩn đoán khi ra viện:</strong> <span class="med-dotted-line">{_esc(kham_benh.get("chanDoanKhiRaVien"))}</span> (Mã: {_esc(kham_benh.get("maChanDoanRaVien"))})</div>
    <div style="margin-bottom:8px;"><strong>7. Điều trị ngoại trú:</strong> Từ ngày {_esc(kham_benh.get("dieuTriNgoaiTruTuNgay"))} đến ngày {_esc(kham_benh.get("dieuTriNgoaiTruDenNgay"))}</div>

    <table style="width:100%;text-align:center;margin-top:10px;">
      <tr>
        <td style="width:50%;"><strong>Giám đốc bệnh viện</strong><div style="margin-top:34px;">{_esc(ba.get("giamDocBenhVien"))}</div></td>
        <td style="width:50%;">
          <div style="font-style:italic;">Ngày {_esc(ba.get("ngayLamBenhAn"))} tháng {_esc(ba.get("thangLamBenhAn"))} năm {_esc(ba.get("namLamBenhAn"))}</div>
          <strong>Bác sỹ khám bệnh</strong><div style="margin-top:24px;">{_esc(ba.get("bacSyKhamBenh"))}</div>
        </td>
      </tr>
    </table>
  </div>

  <div class="a4-page">
    <div style="font-weight:bold;font-size:13pt;margin-bottom:6px;">TỔNG KẾT BỆNH ÁN NGOẠI TRÚ</div>
    <table class="med-table">
      <tr>
        <td colspan="4">
          <div><strong>1. Quá trình bệnh lý và diễn biến lâm sàng:</strong></div>
          <div style="margin-bottom:6px;">{_esc(tk.get("quaTrinhBenhLyVaDienBien"))}</div>
          <div><strong>2. Tóm tắt kết quả xét nghiệm cận lâm sàng:</strong></div>
          <div style="margin-bottom:6px;">{_esc(tk.get("tomTatKetQuaXetNghiem"))}</div>
          <div><strong>3. Chẩn đoán ra viện:</strong> Bệnh chính: {_esc(cd_rv.get("benhChinh"))} ({_esc(cd_rv.get("maBenhChinh"))}) | Kèm theo: {_esc(cd_rv.get("benhKemTheo"))} ({_esc(cd_rv.get("maBenhKemTheo"))})</div>
          <div style="margin-top:4px;"><strong>4. Phương pháp điều trị:</strong> {_esc(tk.get("phuongPhapDieuTri"))}</div>
          <div style="margin-top:4px;"><strong>5. Tình trạng ra viện:</strong> {_esc(tk.get("tinhTrangRaVien"))}</div>
          <div style="margin-top:4px;"><strong>6. Hướng điều trị tiếp:</strong> {_esc(tk.get("huongDieuTriTiep"))}</div>
        </td>
      </tr>
      <tr>
        <th colspan="2" style="width:42%;">Hồ sơ, phim, ảnh</th>
        <td rowspan="4" style="width:28%;"><strong>Người giao:</strong><div style="margin-top:26px;">{_esc(tk.get("nguoiGiaoHoSo"))}</div></td>
        <td rowspan="7" style="width:30%;text-align:center;">
          <div style="font-style:italic;">Ngày {_esc(tk.get("ngayTongKet"))}/{_esc(tk.get("thangTongKet"))}/{_esc(tk.get("namTongKet"))}</div>
          <strong>Bác sỹ điều trị</strong><div style="margin-top:60px;">{_esc(tk.get("bacSyDieuTri"))}</div>
        </td>
      </tr>
      <tr><th>Loại</th><th>Số tờ</th></tr>
      <tr><td>X-quang</td><td style="text-align:center;">{_esc(ho_so.get("xQuang"))}</td></tr>
      <tr><td>CT Scanner</td><td style="text-align:center;">{_esc(ho_so.get("ctScanner"))}</td></tr>
      <tr><td>Siêu âm</td><td style="text-align:center;">{_esc(ho_so.get("sieuAm"))}</td><td rowspan="3"><strong>Người nhận:</strong><div style="margin-top:26px;">{_esc(tk.get("nguoiNhanHoSo"))}</div></td></tr>
      <tr><td>Xét nghiệm / Khác</td><td style="text-align:center;">{_esc(ho_so.get("xetNghiem"))} / {_esc(ho_so.get("khacSoTo"))}</td></tr>
      <tr><td>Toàn bộ hồ sơ</td><td style="text-align:center;">{_esc(ho_so.get("toanBoHoSo"))}</td></tr>
    </table>
  </div>
</body>
</html>"""


def _render_inpatient_moh_html(schema: Dict[str, Any], data: Dict[str, Any]) -> str:
    header = _safe_dict(data.get("header"))
    hc = _safe_dict(data.get("hanhChinh"))
    ql = _safe_dict(data.get("quanLyNguoiBenh"))
    cd = _safe_dict(data.get("chanDoan"))
    ttrv = _safe_dict(data.get("tinhTrangRaVien"))
    ba = _safe_dict(data.get("benhAn"))
    tk = _safe_dict(data.get("tongKet"))
    cfg = _safe_dict(schema.get("render_config"))

    title = header.get("tenBenhAn") or schema.get("title_vi", "BỆNH ÁN")
    ma_so = header.get("maSo") or schema.get("official_code", "MS: 01/BV-01")
    dia_chi = hc.get("diaChi") if isinstance(hc.get("diaChi"), dict) else {"soNha": hc.get("diaChi", "")}
    vao_vien = _safe_dict(ql.get("vaoVien"))
    vao_khoa = _safe_dict(ql.get("vaoKhoa"))
    ra_vien_ql = _safe_dict(ql.get("raVien"))
    ra_vien_cd = _safe_dict(cd.get("raVien"))
    hoi_benh = _safe_dict(ba.get("hoiBenh"))
    kham_benh = _safe_dict(ba.get("khamBenh"))
    sinh_hieu = _safe_dict(kham_benh.get("sinhHieu"))
    co_quan = _safe_dict(kham_benh.get("coQuan"))
    cd_khoa = _safe_dict(ba.get("chanDoanKhoa"))
    ho_so = _safe_dict(tk.get("hoSoPhimAnh"))
    yhct = _safe_dict(ba.get("yhct"))
    sinh_truong = _safe_dict(hoi_benh.get("quaTrinhSinhTruong"))

    organ_fields: List[Dict[str, Any]] = cfg.get("organFields", [])
    organ_rows = ""
    for org in organ_fields:
        k = org.get("key", "")
        lbl = org.get("label", k)
        val = co_quan.get(k, "")
        organ_rows += f"""
        <div style="margin-bottom:5px;">
          <strong>{_esc(lbl)}:</strong>
          <span class="med-dotted-line" style="width:100%;display:block;min-height:18px;">{_esc(val)}</span>
        </div>"""

    # Khối bổ sung cho Ngoại khoa / Nhi / YHCT nếu có
    extra_sections_html = ""
    if cfg.get("hasSurgicalBlock") or cfg.get("diagnosisVariant") == "surgical":
        extra_sections_html += f"""
        <div style="margin-top:6px;">
          <strong>Khám bệnh ngoại khoa / chuyên khoa:</strong>
          <div class="med-dotted-line" style="width:100%;display:block;">{_esc(kham_benh.get("benhNgoaiKhoa"))}</div>
        </div>"""

    if cfg.get("hasGrowthHistory"):
        extra_sections_html += f"""
        <div style="margin-top:6px;">
          <strong>Quá trình sinh trưởng (Nhi):</strong>
          Con thứ: {_esc(sinh_truong.get("conThuMay"))}, PARA: {_esc(sinh_truong.get("para"))},
          Cân nặng lúc sinh: {_esc(sinh_truong.get("canNangLucSinh"))} kg,
          Vận động: {_esc(sinh_truong.get("phatTrienVanDong"))},
          Tinh thần: {_esc(sinh_truong.get("phatTrienTinhThan"))},
          Tiêm chủng khác: {_esc(sinh_truong.get("tiemChungKhac"))}.
        </div>"""

    if cfg.get("hasTraditionalMedicine") and yhct:
        cd_yhct = _safe_dict(yhct.get("chanDoanYHCT"))
        dt_yhct = _safe_dict(yhct.get("dieuTriYHCT"))
        extra_sections_html += f"""
        <div style="margin-top:8px;border:1px solid #111;padding:6px;">
          <div style="font-weight:bold;">KHÁM & ĐIỀU TRỊ Y HỌC CỔ TRUYỀN (YHCT)</div>
          <div><strong>Vọng chẩn:</strong> {_esc(yhct.get("vongChan"))} | <strong>Văn chẩn:</strong> {_esc(yhct.get("vanChan"))}</div>
          <div><strong>Vấn chẩn:</strong> {_esc(yhct.get("vanChanHoi"))} | <strong>Thiết chẩn:</strong> {_esc(yhct.get("thietChan"))}</div>
          <div><strong>Biện chứng luận trị:</strong> {_esc(yhct.get("bienChungLuanTri"))}</div>
          <div><strong>Chẩn đoán YHCT:</strong> Bệnh danh: {_esc(cd_yhct.get("benhDanh"))}, Bát cương: {_esc(cd_yhct.get("batCuong"))}, Tạng phủ: {_esc(cd_yhct.get("tangPhu"))}, Kinh mạch: {_esc(cd_yhct.get("kinhMach"))}, Nguyên nhân: {_esc(cd_yhct.get("nguyenNhan"))}</div>
          <div><strong>Pháp điều trị:</strong> {_esc(dt_yhct.get("phapDieuTri"))} | <strong>Phương dược:</strong> {_esc(dt_yhct.get("phuongDuoc"))} | <strong>Không dùng thuốc:</strong> {_esc(dt_yhct.get("khongDungThuoc"))}</div>
        </div>"""

    surgical_diag_html = ""
    if cfg.get("diagnosisVariant") == "surgical":
        surgical_diag_html = f"""
        <div style="margin-top:4px;">+ Trước phẫu thuật: <span class="med-dotted-line">{_esc(ra_vien_cd.get("chanDoanTruocPhauThuat"))}</span> ({_esc(ra_vien_cd.get("maTruocPhauThuat"))})</div>
        <div>+ Sau phẫu thuật: <span class="med-dotted-line">{_esc(ra_vien_cd.get("chanDoanSauPhauThuat"))}</span> ({_esc(ra_vien_cd.get("maSauPhauThuat"))})</div>"""

    body_html = f"""
    <div class="a4-page">
      <table style="width:100%;margin-bottom:8px;">
        <tr>
          <td style="width:32%;vertical-align:top;">
            <div>Sở Y tế: <span class="med-dotted-line">{_esc(header.get("soYTe"))}</span></div>
            <div>Bệnh viện: <span class="med-dotted-line">{_esc(header.get("benhVien"))}</span></div>
            <div>Khoa: <span class="med-dotted-line">{_esc(header.get("khoa"))}</span> Giường: <span class="med-dotted-line">{_esc(header.get("giuong"))}</span></div>
          </td>
          <td style="width:38%;text-align:center;vertical-align:middle;">
            <div style="font-size:15pt;font-weight:bold;text-transform:uppercase;">{_esc(title)}</div>
          </td>
          <td style="width:30%;vertical-align:top;">
            <div>{_esc(ma_so)}</div>
            <div>Số lưu trữ: <span class="med-dotted-line">{_esc(header.get("soLuuTru"))}</span></div>
            <div>Mã YT: <span class="med-dotted-line">{_esc(header.get("maYT"))}</span></div>
          </td>
        </tr>
      </table>

      <div style="font-weight:bold;margin:4px 0;">I. HÀNH CHÍNH:</div>
      <div style="margin-bottom:4px;">
        1. Họ và tên (In hoa): <strong class="med-dotted-line" style="min-width:210px;">{_esc(hc.get("hoVaTen"))}</strong>
        &nbsp; 2. Sinh ngày: {_char_boxes(hc.get("sinhNgay", ""), 8)}
        &nbsp; Tuổi: {_char_boxes(hc.get("tuoi", ""), 2)}
      </div>
      <div style="margin-bottom:4px;">
        3. Giới: {_check_item("1. Nam", hc.get("gioi") == 1)} {_check_item("2. Nữ", hc.get("gioi") == 2)}
        &nbsp; 4. Nghề nghiệp: <span class="med-dotted-line" style="min-width:150px;">{_esc(hc.get("ngheNghiep"))}</span> {_char_boxes(hc.get("maNgheNghiep", ""), 2)}
      </div>
      <div style="margin-bottom:4px;">
        5. Dân tộc: <span class="med-dotted-line" style="min-width:120px;">{_esc(hc.get("danToc"))}</span> {_char_boxes(hc.get("maDanToc", ""), 2)}
        &nbsp; 6. Ngoại kiều: <span class="med-dotted-line" style="min-width:120px;">{_esc(hc.get("ngoaiKieu"))}</span> {_char_boxes(hc.get("maNgoaiKieu", ""), 2)}
      </div>
      <div style="margin-bottom:4px;">
        7. Địa chỉ: Số nhà <span class="med-dotted-line">{_esc(dia_chi.get("soNha"))}</span>
        Thôn, phố: <span class="med-dotted-line">{_esc(dia_chi.get("thonPho"))}</span>
        Xã, phường: <span class="med-dotted-line">{_esc(dia_chi.get("xaPhuong"))}</span>
      </div>
      <div style="margin-bottom:4px;">
        Huyện (Q, Tx): <span class="med-dotted-line" style="min-width:140px;">{_esc(dia_chi.get("huyenQuan"))}</span> {_char_boxes(dia_chi.get("maHuyenQuan", ""), 2)}
        &nbsp; Tỉnh, thành phố: <span class="med-dotted-line" style="min-width:140px;">{_esc(dia_chi.get("tinhThanhPho"))}</span> {_char_boxes(dia_chi.get("maTinhThanhPho", ""), 2)}
      </div>
      <div style="margin-bottom:4px;">
        8. Nơi làm việc: <span class="med-dotted-line" style="min-width:160px;">{_esc(hc.get("noiLamViec"))}</span>
        &nbsp; 9. Đối tượng:
        {_check_item("1.BHYT", hc.get("doiTuong") == 1)}
        {_check_item("2.Thu phí", hc.get("doiTuong") == 2)}
        {_check_item("3.Miễn", hc.get("doiTuong") == 3)}
        {_check_item("4.Khác", hc.get("doiTuong") == 4)}
      </div>
      <div style="margin-bottom:4px;">
        10. BHYT giá trị đến ngày: <span class="med-dotted-line">{_esc(hc.get("bhytGiaTriDen"))}</span>
        &nbsp; Số thẻ BHYT: {_char_boxes(hc.get("soTheBhyt", ""), 15)}
      </div>
      <div style="margin-bottom:6px;">
        11. Họ tên, địa chỉ người nhà khi cần báo tin: <span class="med-dotted-line">{_esc(hc.get("nguoiNha"))}</span>
        &nbsp; Điện thoại số: <span class="med-dotted-line">{_esc(hc.get("dienThoaiNguoiNha"))}</span>
      </div>

      <div style="font-weight:bold;margin-bottom:4px;">II. QUẢN LÝ NGƯỜI BỆNH:</div>
      <table class="med-table" style="margin-bottom:6px;">
        <tr>
          <td style="width:50%;">
            <div>12. Vào viện: {_esc(vao_vien.get("gio"))} giờ {_esc(vao_vien.get("phut"))} ph, ngày {_esc(vao_vien.get("ngay"))}</div>
            <div style="margin-top:4px;">13. Trực tiếp vào:
              {_check_item("1.Cấp cứu", ql.get("trucTiepVao") == 1)}
              {_check_item("2.KKB", ql.get("trucTiepVao") == 2)}
              {_check_item("3.Khoa ĐTr", ql.get("trucTiepVao") == 3)}
            </div>
            <div>15. Vào khoa: <strong>{_esc(vao_khoa.get("khoa"))}</strong> lúc {_esc(vao_khoa.get("gio"))}h{_esc(vao_khoa.get("phut"))} ngày {_esc(vao_khoa.get("ngay"))} (Số ngày ĐTr: {_esc(vao_khoa.get("soNgayDT"))})</div>
          </td>
          <td style="width:50%;">
            <div>14. Nơi giới thiệu:
              {_check_item("1.Cơ quan y tế", ql.get("noiGioiThieu") == 1)}
              {_check_item("2.Tự đến", ql.get("noiGioiThieu") == 2)}
              {_check_item("3.Khác", ql.get("noiGioiThieu") == 3)}
            </div>
            <div>- Vào viện do bệnh này lần thứ: {_char_boxes(ql.get("vaoVienLanThu", ""), 1)}</div>
            <div>18. Ra viện: {_esc(ra_vien_ql.get("gio"))} giờ {_esc(ra_vien_ql.get("phut"))} ngày {_esc(ra_vien_ql.get("ngay"))}</div>
            <div>
              {_check_item("1.Ra viện", ra_vien_ql.get("hinhThuc") == 1)}
              {_check_item("2.Xin về", ra_vien_ql.get("hinhThuc") == 2)}
              {_check_item("3.Bỏ về", ra_vien_ql.get("hinhThuc") == 3)}
              {_check_item("4.Đưa về", ra_vien_ql.get("hinhThuc") == 4)}
            </div>
            <div>19. Tổng số ngày điều trị: <strong>{_esc(ql.get("tongSoNgayDieuTri"))}</strong></div>
          </td>
        </tr>
      </table>

      <div style="font-weight:bold;margin-bottom:4px;">III. CHẨN ĐOÁN:</div>
      <table class="med-table" style="margin-bottom:6px;">
        <tr>
          <td style="width:50%;">
            <div>20. Nơi chuyển đến: <span class="med-dotted-line">{_esc(_safe_dict(cd.get("noiChuyenDen")).get("ten"))}</span></div>
            <div>Mã ICD: {_char_boxes(_safe_dict(cd.get("noiChuyenDen")).get("ma", ""), 4)}</div>
            <div style="margin-top:3px;">21. KKB, Cấp cứu: <span class="med-dotted-line">{_esc(_safe_dict(cd.get("kkbCapCuu")).get("ten"))}</span></div>
            <div>Mã ICD: {_char_boxes(_safe_dict(cd.get("kkbCapCuu")).get("ma", ""), 4)}</div>
            <div style="margin-top:3px;">22. Khi vào khoa: <span class="med-dotted-line">{_esc(_safe_dict(cd.get("khiVaoKhoaDieuTri")).get("ten"))}</span></div>
            <div>Mã ICD: {_char_boxes(_safe_dict(cd.get("khiVaoKhoaDieuTri")).get("ma", ""), 4)}</div>
            <div style="margin-top:3px;">{_check_item("+ Thủ thuật", bool(cd.get("thuThuat")))} {_check_item("+ Phẫu thuật", bool(cd.get("phauThuat")))}</div>
          </td>
          <td style="width:50%;">
            <div>23. Ra viện:</div>
            <div>+ Bệnh chính: <span class="med-dotted-line">{_esc(ra_vien_cd.get("benhChinh"))}</span></div>
            <div>Mã ICD: {_char_boxes(ra_vien_cd.get("maBenhChinh", ""), 4)}</div>
            <div style="margin-top:3px;">+ Bệnh kèm theo: <span class="med-dotted-line">{_esc(ra_vien_cd.get("benhKemTheo"))}</span></div>
            <div>Mã ICD: {_char_boxes(ra_vien_cd.get("maBenhKemTheo", ""), 4)}</div>
            {surgical_diag_html}
            <div style="margin-top:3px;">{_check_item("+ Tai biến", bool(ra_vien_cd.get("taiBien")))} {_check_item("+ Biến chứng", bool(ra_vien_cd.get("bienChung")))}</div>
          </td>
        </tr>
      </table>

      <div style="font-weight:bold;margin-bottom:4px;">IV. TÌNH TRẠNG RA VIỆN:</div>
      <table class="med-table" style="margin-bottom:10px;">
        <tr>
          <td style="width:48%;">
            <div>24. Kết quả điều trị:
              {_check_item("1. Khỏi", ttrv.get("ketQuaDieuTri") == 1)}
              {_check_item("2. Đỡ, giảm", ttrv.get("ketQuaDieuTri") == 2)}
              {_check_item("3. Không đổi", ttrv.get("ketQuaDieuTri") == 3)}
              {_check_item("4. Nặng hơn", ttrv.get("ketQuaDieuTri") == 4)}
              {_check_item("5. Tử vong", ttrv.get("ketQuaDieuTri") == 5)}
            </div>
            <div style="margin-top:4px;">25. Giải phẫu bệnh:
              {_check_item("1. Lành tính", ttrv.get("giaiPhauBenh") == 1)}
              {_check_item("2. Nghi ngờ", ttrv.get("giaiPhauBenh") == 2)}
              {_check_item("3. Ác tính", ttrv.get("giaiPhauBenh") == 3)}
            </div>
          </td>
          <td style="width:52%;">
            <div>26. Tử vong: {_esc(_safe_dict(ttrv.get("tuVong")).get("gio"))}h{_esc(_safe_dict(ttrv.get("tuVong")).get("phut"))} ngày {_esc(_safe_dict(ttrv.get("tuVong")).get("ngay"))}</div>
            <div>27. Nguyên nhân chính: <span class="med-dotted-line">{_esc(_safe_dict(ttrv.get("tuVong")).get("nguyenNhanChinh"))}</span></div>
            <div>28. Khám nghiệm tử thi: {_check_item("", bool(_safe_dict(ttrv.get("tuVong")).get("khamNghiemTuThi")))}</div>
          </td>
        </tr>
      </table>

      <table style="width:100%;text-align:center;margin-top:6px;">
        <tr>
          <td style="width:50%;"><strong>Giám đốc bệnh viện</strong><div style="margin-top:34px;">Họ tên: <span class="med-dotted-line">{_esc(ttrv.get("giamDocBenhVien"))}</span></div></td>
          <td style="width:50%;">
            <div style="font-style:italic;">Ngày {_esc(ttrv.get("ngayKy"))} tháng {_esc(ttrv.get("thangKy"))} năm {_esc(ttrv.get("namKy"))}</div>
            <strong>Trưởng khoa</strong><div style="margin-top:24px;">Họ tên: <span class="med-dotted-line">{_esc(ttrv.get("truongKhoa"))}</span></div>
          </td>
        </tr>
      </table>
    </div>

    <div class="a4-page">
      <div style="font-weight:bold;font-size:13pt;margin-bottom:6px;">A- BỆNH ÁN</div>
      <div style="margin-bottom:6px;">
        <strong>I. Lý do vào viện:</strong> <span class="med-dotted-line" style="min-width:300px;">{_esc(ba.get("lyDoVaoVien"))}</span>
        &nbsp; Vào ngày thứ: <span class="med-dotted-line">{_esc(ba.get("vaoNgayThu"))}</span> của bệnh
      </div>
      <div style="font-weight:bold;margin-bottom:4px;">II. Hỏi bệnh:</div>
      <div style="margin-bottom:6px;"><strong>1. Quá trình bệnh lý:</strong><div class="med-dotted-line" style="width:100%;display:block;">{_esc(hoi_benh.get("quaTrinhBenhLy"))}</div></div>
      <div style="margin-bottom:6px;">
        <strong>2. Tiền sử bệnh:</strong>
        <div>+ Bản thân: <span class="med-dotted-line">{_esc(hoi_benh.get("tienSuBanThan"))}</span></div>
        <div>+ Gia đình: <span class="med-dotted-line">{_esc(hoi_benh.get("tienSuGiaDinh"))}</span></div>
      </div>

      <div style="font-weight:bold;margin-bottom:4px;">III. Khám bệnh:</div>
      <table style="width:100%;margin-bottom:6px;">
        <tr>
          <td style="width:68%;vertical-align:top;padding-right:10px;">
            <strong>1. Toàn thân:</strong>
            <div class="med-dotted-line" style="width:100%;display:block;white-space:pre-line;">{_esc(kham_benh.get("toanThan"))}</div>
          </td>
          <td style="width:32%;vertical-align:top;border:1px solid #111;padding:6px;font-style:italic;">
            <div>Mạch: <strong>{_esc(sinh_hieu.get("mach"))}</strong> lần/ph</div>
            <div>Nhiệt độ: <strong>{_esc(sinh_hieu.get("nhietDo"))}</strong> °C</div>
            <div>Huyết áp: <strong>{_esc(sinh_hieu.get("huyetAp"))}</strong> mmHg</div>
            <div>Nhịp thở: <strong>{_esc(sinh_hieu.get("nhipTho"))}</strong> lần/ph</div>
            <div>Cân nặng: <strong>{_esc(sinh_hieu.get("canNang"))}</strong> kg</div>
          </td>
        </tr>
      </table>

      <div style="font-weight:bold;margin-bottom:4px;">2. Các cơ quan:</div>
      {organ_rows}
      {extra_sections_html}

      <div style="margin-top:6px;"><strong>3. Các xét nghiệm cận lâm sàng cần làm:</strong><div class="med-dotted-line" style="width:100%;display:block;">{_esc(kham_benh.get("xetNghiemCanLam"))}</div></div>
      <div style="margin-top:6px;"><strong>4. Tóm tắt bệnh án:</strong><div class="med-dotted-line" style="width:100%;display:block;">{_esc(kham_benh.get("tomTatBenhAn"))}</div></div>
      <div style="margin-top:6px;">
        <strong>IV. Chẩn đoán khi vào khoa điều trị:</strong>
        <div>+ Bệnh chính: <span class="med-dotted-line">{_esc(cd_khoa.get("benhChinh"))}</span></div>
        <div>+ Bệnh kèm theo: <span class="med-dotted-line">{_esc(cd_khoa.get("benhKemTheo"))}</span></div>
        <div>+ Phân biệt: <span class="med-dotted-line">{_esc(cd_khoa.get("phanBiet"))}</span></div>
      </div>
      <div style="margin-top:4px;"><strong>V. Tiên lượng:</strong> <span class="med-dotted-line">{_esc(ba.get("tienLuong"))}</span></div>
      <div style="margin-top:4px;"><strong>VI. Hướng điều trị:</strong> <span class="med-dotted-line">{_esc(ba.get("huongDieuTri"))}</span></div>
      <div style="text-align:right;margin-top:10px;">
        <div style="font-style:italic;">Ngày {_esc(ba.get("ngayLamBenhAn"))} tháng {_esc(ba.get("thangLamBenhAn"))} năm {_esc(ba.get("namLamBenhAn"))}</div>
        <strong>Bác sỹ làm bệnh án</strong>
        <div style="margin-top:26px;">Họ tên: <span class="med-dotted-line">{_esc(ba.get("bacSyLamBenhAn"))}</span></div>
      </div>
    </div>

    <div class="a4-page">
      <div style="font-weight:bold;font-size:13pt;margin-bottom:6px;">B. TỔNG KẾT BỆNH ÁN</div>
      <table class="med-table">
        <tr>
          <td colspan="4">
            <div><strong>1. Quá trình bệnh lý và diễn biến lâm sàng:</strong></div>
            <div style="margin-bottom:6px;white-space:pre-line;">{_esc(tk.get("quaTrinhBenhLyVaDienBien"))}</div>
            <div><strong>2. Tóm tắt kết quả xét nghiệm cận lâm sàng có giá trị chẩn đoán:</strong></div>
            <div style="margin-bottom:6px;white-space:pre-line;">{_esc(tk.get("tomTatKetQuaXetNghiem"))}</div>
            <div><strong>3. Phương pháp điều trị:</strong></div>
            <div style="margin-bottom:6px;white-space:pre-line;">{_esc(tk.get("phuongPhapDieuTri"))}</div>
            <div><strong>4. Tình trạng người bệnh ra viện:</strong></div>
            <div style="margin-bottom:6px;white-space:pre-line;">{_esc(tk.get("tinhTrangRaVien"))}</div>
            <div><strong>5. Hướng điều trị và các chế độ tiếp theo:</strong></div>
            <div style="margin-bottom:6px;white-space:pre-line;">{_esc(tk.get("huongDieuTriTiep"))}</div>
          </td>
        </tr>
        <tr>
          <th colspan="2" style="width:42%;">Hồ sơ, phim, ảnh</th>
          <td rowspan="4" style="width:28%;"><div style="text-align:center;font-weight:bold;">Người giao hồ sơ:</div><div style="margin-top:30px;">Họ tên: {_esc(tk.get("nguoiGiaoHoSo"))}</div></td>
          <td rowspan="8" style="width:30%;text-align:center;">
            <div style="font-style:italic;">Ngày {_esc(tk.get("ngayTongKet"))} tháng {_esc(tk.get("thangTongKet"))} năm {_esc(tk.get("namTongKet"))}</div>
            <div style="font-weight:bold;margin-top:4px;">Bác sỹ điều trị</div>
            <div style="margin-top:70px;text-align:left;">Họ tên: {_esc(tk.get("bacSyDieuTri"))}</div>
          </td>
        </tr>
        <tr><th>Loại</th><th style="width:12%;text-align:center;">Số tờ</th></tr>
        <tr><td>- X - quang</td><td style="text-align:center;">{_esc(ho_so.get("xQuang"))}</td></tr>
        <tr><td>- CT Scanner</td><td style="text-align:center;">{_esc(ho_so.get("ctScanner"))}</td></tr>
        <tr><td>- Siêu âm</td><td style="text-align:center;">{_esc(ho_so.get("sieuAm"))}</td><td rowspan="4"><div style="text-align:center;font-weight:bold;">Người nhận hồ sơ:</div><div style="margin-top:30px;">Họ tên: {_esc(tk.get("nguoiNhanHoSo"))}</div></td></tr>
        <tr><td>- Xét nghiệm</td><td style="text-align:center;">{_esc(ho_so.get("xetNghiem"))}</td></tr>
        <tr><td>- Khác: {_esc(ho_so.get("khacLoai"))}</td><td style="text-align:center;">{_esc(ho_so.get("khacSoTo"))}</td></tr>
        <tr><td>- Toàn bộ hồ sơ</td><td style="text-align:center;">{_esc(ho_so.get("toanBoHoSo"))}</td></tr>
      </table>
    </div>
    """
    return f"""<!DOCTYPE html><html lang="vi"><head><meta charset="UTF-8" /><title>{_esc(title)}</title><style>{A4_PRINT_CSS}</style></head><body>{body_html}</body></html>"""


def _get_by_path(data: Dict[str, Any], path: str) -> Any:
    cur: Any = data
    for part in path.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return None
    return cur


def _render_generic_v2_html(schema: Dict[str, Any], data: Dict[str, Any]) -> str:
    """Fallback HTML renderer cho các form mở rộng mới (#31+) chưa cần template riêng."""
    blocks_html = []
    for sec in schema.get("sections", []):
        rows = []
        for f in sec.get("fields", []):
            val = _get_by_path(data, f["field_id"])
            if val is None and f["field_id"] in data:
                val = data[f["field_id"]]
            disp = "Có" if val is True else ("Không" if val is False else (str(val) if val not in (None, "") else ""))
            rows.append(f'<tr><td style="width:38%;font-weight:bold;">{_esc(f.get("label_vi"))}</td><td>{_esc(disp)}</td></tr>')
        blocks_html.append(
            f'<div style="font-weight:bold;margin:8px 0 4px 0;">{_esc(sec.get("title_vi"))}</div>'
            f'<table class="med-table" style="margin-bottom:8px;">{"".join(rows)}</table>'
        )
    return (
        f'<!DOCTYPE html><html lang="vi"><head><meta charset="UTF-8" />'
        f'<title>{_esc(schema.get("title_vi", "Biểu mẫu y tế"))}</title>'
        f'<style>{A4_PRINT_CSS}</style></head><body>'
        f'<div class="a4-page"><h2 style="text-align:center;">{_esc(schema.get("title_vi"))}</h2>'
        f'<div style="text-align:center;margin-bottom:10px;">{_esc(schema.get("official_code"))}</div>'
        f'{"".join(blocks_html)}</div></body></html>'
    )


class MohFormRenderService:
    """Render HTML & Server-Side PDF (PyMuPDF Story mặc định + LaTeX tùy chọn) cho các mẫu Bộ Y tế và form mở rộng."""

    def render_html(self, form_id: str, data: Optional[Dict[str, Any]] = None) -> str:
        schema = form_registry_service.resolve_form_schema(form_id)
        payload = data or {}
        engine = schema.get("render_engine", "moh_standard")
        if engine == "generic_v2":
            return _render_generic_v2_html(schema, payload)
        cfg = schema.get("render_config", {})
        if cfg.get("summaryVariant") == "outpatient":
            return _render_outpatient_html(schema, payload)
        return _render_inpatient_moh_html(schema, payload)

    @staticmethod
    def _prepare_story_html(html_str: str, reg_font: Optional[Path], bold_font: Optional[Path], ital_font: Optional[Path]) -> Tuple[str, Optional["fitz.Archive"]]:
        archive = None
        font_face_css = ""
        if reg_font:
            font_dir = reg_font.parent
            archive = fitz.Archive(str(font_dir))
            bold_name = bold_font.name if (bold_font and bold_font.parent == font_dir) else reg_font.name
            ital_name = ital_font.name if (ital_font and ital_font.parent == font_dir) else reg_font.name
            font_face_css = f"""
            @font-face {{ font-family: "MedSerif"; src: url("{reg_font.name}"); font-weight: normal; font-style: normal; }}
            @font-face {{ font-family: "MedSerif"; src: url("{bold_name}"); font-weight: bold; font-style: normal; }}
            @font-face {{ font-family: "MedSerif"; src: url("{ital_name}"); font-weight: normal; font-style: italic; }}
            """

        # Tối ưu CSS cho fitz.Story (MuPDF HTML engine)
        story_css = f"""
        {font_face_css}
        body {{
          font-family: {"'MedSerif', " if reg_font else ""}serif;
          font-size: 9.5pt;
          line-height: 1.32;
          color: #111;
          background: #fff;
          margin: 0;
          padding: 0;
        }}
        .a4-page {{
          width: 100%;
          margin: 0;
          padding: 0;
          page-break-after: always;
        }}
        .a4-page:last-child {{ page-break-after: auto; }}
        .med-dotted-line {{
          border-bottom: 1px dotted #333;
          padding: 0 3px;
        }}
        .med-char-box {{
          border: 1px solid #222;
          padding: 0 3px;
          margin-right: 1px;
          font-weight: bold;
          font-size: 8.5pt;
        }}
        .med-check-box {{
          border: 1px solid #222;
          padding: 0 3px;
          font-weight: bold;
          font-size: 8.5pt;
        }}
        table {{ width: 100%; border-collapse: collapse; }}
        table.med-table th, table.med-table td {{
          border: 1px solid #222;
          padding: 3px 5px;
          vertical-align: top;
          font-size: 9pt;
        }}
        """
        cleaned = re.sub(r"<style>.*?</style>", f"<style>{story_css}</style>", html_str, count=1, flags=re.DOTALL)
        return cleaned, archive

    def render_html_to_pdf_bytes(self, html_str: str) -> bytes:
        """Render trực tiếp HTML sang PDF bytes trên Server bằng PyMuPDF fitz.Story (không cần trình duyệt)."""
        if not PYMUPDF_AVAILABLE:
            raise RuntimeError("PyMuPDF (fitz) chưa được cài đặt. Chạy: pip install pymupdf")

        reg_font, bold_font, ital_font = resolve_unicode_font_files()
        story_html, archive = self._prepare_story_html(html_str, reg_font, bold_font, ital_font)

        story = fitz.Story(html=story_html, archive=archive) if archive else fitz.Story(html=story_html)
        bio = io.BytesIO()
        writer = fitz.DocumentWriter(bio)
        mediabox = fitz.paper_rect("a4")
        where = mediabox + (32, 30, -32, -30)
        more = 1
        while more:
            dev = writer.begin_page(mediabox)
            more, _ = story.place(where)
            story.draw(dev)
            writer.end_page()
        writer.close()

        # Tối ưu dung lượng PDF bằng subset_fonts + deflate
        doc = fitz.open("pdf", bio.getvalue())
        try:
            doc.subset_fonts()
        except Exception:
            pass
        out = io.BytesIO()
        doc.save(out, deflate=True, garbage=3)
        doc.close()
        return out.getvalue()

    def build_latex(self, form_id: str, data: Optional[Dict[str, Any]] = None) -> str:
        schema = form_registry_service.resolve_form_schema(form_id)
        tpl_cfg = {
            "id": schema["form_id"],
            "code": schema["code"],
            "officialCode": schema["official_code"],
            "title": schema["title_vi"],
            "config": schema.get("render_config", {}),
        }
        return build_latex_from_json(tpl_cfg, data or {})

    def generate_pdf(
        self,
        form_id: str,
        data: Optional[Dict[str, Any]] = None,
        filename: Optional[str] = None,
        engine: str = "auto",
    ) -> str:
        """
        Xuất file PDF server-side (không qua browser) vào `outputs/pdf/` và trả về đường dẫn file.
        `engine`: 'auto' | 'pymupdf' | 'latex'
        """
        PDF_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        canonical = form_registry_service.resolve_form_id(form_id)
        if not filename:
            filename = f"benh_an_{canonical}_{int(time.time())}.pdf"

        resolved_engine = (engine or os.getenv("PDF_ENGINE", "auto")).lower().strip()
        pdf_bytes: Optional[bytes] = None

        if resolved_engine == "latex":
            tex_src = self.build_latex(canonical, data)
            pdf_bytes = compile_latex_to_pdf_bytes(tex_src, filename_prefix=canonical)
        elif resolved_engine == "auto" and os.getenv("PDF_ENGINE", "").lower().strip() == "latex" and find_latex_compiler():
            try:
                tex_src = self.build_latex(canonical, data)
                pdf_bytes = compile_latex_to_pdf_bytes(tex_src, filename_prefix=canonical)
            except Exception:
                pdf_bytes = None

        if pdf_bytes is None:
            html_str = self.render_html(canonical, data)
            pdf_bytes = self.render_html_to_pdf_bytes(html_str)

        out_path = PDF_OUTPUT_DIR / filename
        out_path.write_bytes(pdf_bytes)
        return str(out_path)

    @staticmethod
    def get_pdf_engine_status() -> Dict[str, Any]:
        reg, bold, _ = resolve_unicode_font_files()
        xelatex_path = find_latex_compiler()
        return {
            "default_engine": "pymupdf",
            "pymupdf_available": PYMUPDF_AVAILABLE,
            "vietnamese_font_resolved": bool(reg),
            "font_regular": str(reg) if reg else None,
            "font_bold": str(bold) if bold else None,
            "latex_available": bool(xelatex_path),
            "latex_compiler": xelatex_path,
            "browser_required": False,
        }


moh_form_render_service = MohFormRenderService()
