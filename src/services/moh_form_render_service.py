"""
MohFormRenderService:
1. Render HTML A4 chuẩn Bộ Y tế (Thông tư 32/2023/TT-BYT) cho 29 mẫu `01`–`29`
   và generic v2 HTML fallback cho các form mở rộng sau này (`render_engine == "generic_v2"`),
   hỗ trợ chèn trang Tóm tắt K-SOAP làm Trang 2 khi có dữ liệu.
2. Xuất PDF trực tiếp 100% Server-Side (KHÔNG dùng trình duyệt / headless Chrome):
   - Engine mặc định: PyMuPDF Direct Vector Canvas (`MohPdfDrawer` dùng `page.draw_rect`,
     `page.draw_line(..., dashes=...)`, font TrueType Unicode tiếng Việt) vẽ sắc nét từng
     ô ký tự (Ngày sinh 8 ô, Tuổi 2 ô, BHYT 15 ô, ICD 4 ô, Mã 2 ô), ô tick checkbox [X],
     đường kẻ chấm, khung bảng 2 cột và ghép phần K-SOAP được dàn trang bằng LaTeX.
   - Hỗ trợ 3 chế độ xuất (`export_mode`): `form_and_summary` | `form_only` | `summary_only`.
   - Engine tùy chọn: LaTeX (`xelatex` / `pdflatex`) thông qua `moh_latex_service`.
"""

import html
import os
import re
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

try:
    import fitz  # PyMuPDF
    PYMUPDF_AVAILABLE = True
except ImportError:
    PYMUPDF_AVAILABLE = False

from src.services.clinical_latex_service import build_ksoap_latex, build_pain_record_latex
from src.services.form_preview_service import extract_ksoap_summary, render_ksoap_sheet
from src.services.form_registry_service import form_registry_service
from src.services.moh_latex_service import (
    build_latex_from_json,
    compile_latex_to_pdf_bytes,
    find_latex_compiler,
)
from src.services.pdf_export_service import PdfExportService

BASE_DIR = Path(__file__).resolve().parent.parent.parent
PDF_OUTPUT_DIR = BASE_DIR / "outputs" / "pdf"

A4_W = 595.28
A4_H = 841.89
MARGIN_L = 36.0
MARGIN_R = 559.28  # A4_W - 36
MARGIN_T = 30.0
MARGIN_B = 804.0
CONTENT_W = MARGIN_R - MARGIN_L


def _esc(val: Any) -> str:
    if val is None:
        return ""
    return html.escape(str(val))


def _safe_dict(val: Any) -> Dict[str, Any]:
    return val if isinstance(val, dict) else {}


def _clean_str(val: Any) -> str:
    if val is None or val is False:
        return ""
    return str(val).strip()


def _eq_num(val: Any, target: int) -> bool:
    if val is True or val is False or val in (None, ""):
        return False
    return str(val).strip() == str(target)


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
    Tìm bộ font TrueType tiếng Việt (regular, bold, italic) cho PDF Vector Drawer & fitz.Story.
    Ưu tiên: PDF_FONT_REGULAR/BOLD -> src/static/assets/fonts -> Windows Fonts -> Linux/macOS fonts.
    """
    project_fonts = BASE_DIR / "src" / "static" / "assets" / "fonts"
    win_fonts = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"

    candidates = [
        (os.getenv("PDF_FONT_REGULAR"), os.getenv("PDF_FONT_BOLD"), None),
        (project_fonts / "NotoSerif-Regular.ttf", project_fonts / "NotoSerif-Bold.ttf", None),
        (project_fonts / "NotoSans-Regular.ttf", project_fonts / "NotoSans-Bold.ttf", None),
        (project_fonts / "DejaVuSerif.ttf", project_fonts / "DejaVuSerif-Bold.ttf", None),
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
html {
  overflow-x: auto;
  scrollbar-gutter: stable;
  overscroll-behavior: contain;
}
body {
  margin: 0;
  padding: 14px;
  font-family: "Times New Roman", Times, "Liberation Serif", serif;
  font-size: 11.5pt;
  line-height: 1.38;
  color: #000;
  background: #e9eef6;
  overflow-x: auto;
  scrollbar-gutter: stable;
  overscroll-behavior: contain;
}
.moh-zoom-stage {
  margin: 0 auto;
  position: relative;
}
.moh-preview-wrap {
  width: 210mm;
  transform-origin: top left;
}
.a4-page {
  width: 210mm;
  min-height: 280mm;
  padding: 12mm 14mm 12mm 16mm;
  margin: 0 0 14px 0;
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
.ksoap-preview-wrapper .sheet-header-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  border-bottom: 1.5px solid #1e3a8a;
  padding-bottom: 6px;
  margin-bottom: 10px;
  font-family: "Times New Roman", Times, "Liberation Serif", serif;
  font-size: 10pt;
  color: #1e3a8a;
}
@media print {
  html, body { background: #fff; padding: 0; overflow: visible; }
  .moh-zoom-stage { width: 100% !important; height: auto !important; }
  .moh-preview-wrap { width: 100% !important; transform: none !important; }
  .a4-page { width: 100%; min-height: auto; margin: 0; padding: 0; box-shadow: none; }
}
"""


def _inject_ksoap_into_html(html_str: str, schema: Dict[str, Any], data: Dict[str, Any]) -> str:
    """Chèn trang A4 Tóm tắt K-SOAP làm Trang 1 (đầu tiên) trong HTML Preview."""
    summary = extract_ksoap_summary(data)
    if not summary:
        return html_str

    header = _safe_dict(data.get("header"))
    form_title = header.get("tenBenhAn") or schema.get("title_vi", "BỆNH ÁN")
    form_code = header.get("maSo") or schema.get("official_code", "")

    existing_pages = html_str.count('class="a4-page"') or 1
    total_pages = existing_pages + 1
    ksoap_sheet = render_ksoap_sheet(summary, data, page_no=1, total_pages=total_pages)
    ksoap_block = (
        '<div class="a4-page ksoap-sheet ksoap-preview-wrapper" id="sheet_page_1">\n'
        f'<div class="sheet-header-bar"><strong>{_esc(form_title)}</strong><span>{_esc(form_code)} &nbsp;|&nbsp; Trang 1 / {total_pages}</span></div>\n'
        + ksoap_sheet.split("\n", 1)[1]
    )

    first_page_idx = html_str.find('<div class="a4-page"')
    if first_page_idx != -1:
        return html_str[:first_page_idx] + ksoap_block + "\n" + html_str[first_page_idx:]
    body_start = html_str.find("<body>")
    if body_start != -1:
        pos = body_start + len("<body>")
        return html_str[:pos] + "\n" + ksoap_block + "\n" + html_str[pos:]
    return ksoap_block + "\n" + html_str


def _wrap_moh_responsive_preview(html_str: str) -> str:
    """Bọc các trang A4 Bộ Y tế trong khung scale vừa chiều ngang iframe, không sinh scrollbar ảo."""
    fit_script = """
<script>
(function () {
  function fitMohA4() {
    var stage = document.querySelector('.moh-zoom-stage');
    var wrap = document.querySelector('.moh-preview-wrap');
    if (!stage || !wrap) return;
    wrap.style.transform = 'none';
    var sheetW = wrap.offsetWidth || 794;
    var availW = Math.max(document.documentElement.clientWidth - 28, 280);
    var ratio = Math.min(availW / sheetW, 1);
    wrap.style.transform = 'scale(' + ratio + ')';
    stage.style.width = Math.round(sheetW * ratio) + 'px';
    stage.style.height = Math.round(wrap.scrollHeight * ratio) + 'px';
  }
  document.addEventListener('DOMContentLoaded', fitMohA4);
  window.addEventListener('load', fitMohA4);
  if (typeof ResizeObserver !== 'undefined') {
    new ResizeObserver(fitMohA4).observe(document.documentElement);
  } else {
    window.addEventListener('resize', fitMohA4);
  }
})();
</script>
"""
    if "<body>" in html_str and "</body>" in html_str and 'id="mohZoomStage"' not in html_str:
        html_str = html_str.replace("<body>", '<body><div class="moh-zoom-stage" id="mohZoomStage"><div class="moh-preview-wrap">', 1)
        html_str = html_str.replace("</body>", f"</div></div>{fit_script}</body>", 1)
    return html_str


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
      3. Giới: {_check_item("1. Nam", _eq_num(hc.get("gioi"), 1))} {_check_item("2. Nữ", _eq_num(hc.get("gioi"), 2))}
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
      &nbsp; 8. Đối tượng: {_check_item("1.BHYT", _eq_num(hc.get("doiTuong"), 1))} {_check_item("2.Thu phí", _eq_num(hc.get("doiTuong"), 2))} {_check_item("3.Miễn", _eq_num(hc.get("doiTuong"), 3))} {_check_item("4.Khác", _eq_num(hc.get("doiTuong"), 4))}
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
        3. Giới: {_check_item("1. Nam", _eq_num(hc.get("gioi"), 1))} {_check_item("2. Nữ", _eq_num(hc.get("gioi"), 2))}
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
        {_check_item("1.BHYT", _eq_num(hc.get("doiTuong"), 1))}
        {_check_item("2.Thu phí", _eq_num(hc.get("doiTuong"), 2))}
        {_check_item("3.Miễn", _eq_num(hc.get("doiTuong"), 3))}
        {_check_item("4.Khác", _eq_num(hc.get("doiTuong"), 4))}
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
              {_check_item("1.Cấp cứu", _eq_num(ql.get("trucTiepVao"), 1))}
              {_check_item("2.KKB", _eq_num(ql.get("trucTiepVao"), 2))}
              {_check_item("3.Khoa ĐTr", _eq_num(ql.get("trucTiepVao"), 3))}
            </div>
            <div>15. Vào khoa: <strong>{_esc(vao_khoa.get("khoa"))}</strong> lúc {_esc(vao_khoa.get("gio"))}h{_esc(vao_khoa.get("phut"))} ngày {_esc(vao_khoa.get("ngay"))} (Số ngày ĐTr: {_esc(vao_khoa.get("soNgayDT"))})</div>
          </td>
          <td style="width:50%;">
            <div>14. Nơi giới thiệu:
              {_check_item("1.Cơ quan y tế", _eq_num(ql.get("noiGioiThieu"), 1))}
              {_check_item("2.Tự đến", _eq_num(ql.get("noiGioiThieu"), 2))}
              {_check_item("3.Khác", _eq_num(ql.get("noiGioiThieu"), 3))}
            </div>
            <div>- Vào viện do bệnh này lần thứ: {_char_boxes(ql.get("vaoVienLanThu", ""), 1)}</div>
            <div>18. Ra viện: {_esc(ra_vien_ql.get("gio"))} giờ {_esc(ra_vien_ql.get("phut"))} ngày {_esc(ra_vien_ql.get("ngay"))}</div>
            <div>
              {_check_item("1.Ra viện", _eq_num(ra_vien_ql.get("hinhThuc"), 1))}
              {_check_item("2.Xin về", _eq_num(ra_vien_ql.get("hinhThuc"), 2))}
              {_check_item("3.Bỏ về", _eq_num(ra_vien_ql.get("hinhThuc"), 3))}
              {_check_item("4.Đưa về", _eq_num(ra_vien_ql.get("hinhThuc"), 4))}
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
              {_check_item("1. Khỏi", _eq_num(ttrv.get("ketQuaDieuTri"), 1))}
              {_check_item("2. Đỡ, giảm", _eq_num(ttrv.get("ketQuaDieuTri"), 2))}
              {_check_item("3. Không đổi", _eq_num(ttrv.get("ketQuaDieuTri"), 3))}
              {_check_item("4. Nặng hơn", _eq_num(ttrv.get("ketQuaDieuTri"), 4))}
              {_check_item("5. Tử vong", _eq_num(ttrv.get("ketQuaDieuTri"), 5))}
            </div>
            <div style="margin-top:4px;">25. Giải phẫu bệnh:
              {_check_item("1. Lành tính", _eq_num(ttrv.get("giaiPhauBenh"), 1))}
              {_check_item("2. Nghi ngờ", _eq_num(ttrv.get("giaiPhauBenh"), 2))}
              {_check_item("3. Ác tính", _eq_num(ttrv.get("giaiPhauBenh"), 3))}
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


# ══════════════════════════════════════════════════════════════════════════════
# Direct PyMuPDF Vector Drawer cho Mẫu Bộ Y tế (01-29 + generic_v2)
# Vẽ trực tiếp từng ô ký tự, checkbox [X], đường kẻ chấm, bảng viền — sắc nét 100%
# ══════════════════════════════════════════════════════════════════════════════


class _MohFonts:
    """Quản lý cặp font TrueType (Regular / Bold / Italic) hỗ trợ đầy đủ tiếng Việt."""

    def __init__(self):
        reg_p, bold_p, ital_p = resolve_unicode_font_files()
        if reg_p:
            self.reg_path = str(reg_p)
            self.bold_path = str(bold_p or reg_p)
            self.ital_path = str(ital_p or reg_p)
            self.reg_name, self.bold_name, self.ital_name = "mohr", "mohb", "mohi"
            self.m_reg = fitz.Font(fontfile=self.reg_path)
            self.m_bold = fitz.Font(fontfile=self.bold_path)
            self.m_ital = fitz.Font(fontfile=self.ital_path)
        else:
            self.reg_path = self.bold_path = self.ital_path = None
            self.reg_name, self.bold_name, self.ital_name = "helv", "hebo", "heit"
            self.m_reg = fitz.Font("helv")
            self.m_bold = fitz.Font("hebo")
            self.m_ital = fitz.Font("heit")

    def attach(self, page) -> None:
        if self.reg_path:
            page.insert_font(fontname=self.reg_name, fontfile=self.reg_path)
            page.insert_font(fontname=self.bold_name, fontfile=self.bold_path)
            page.insert_font(fontname=self.ital_name, fontfile=self.ital_path)

    def width(self, text: str, size: float, bold: bool = False, italic: bool = False) -> float:
        f = self.m_bold if bold else (self.m_ital if italic else self.m_reg)
        return f.text_length(str(text or ""), fontsize=size)

    def font_key(self, bold: bool = False, italic: bool = False) -> str:
        return self.bold_name if bold else (self.ital_name if italic else self.reg_name)

    def wrap(self, text: str, size: float, max_w: float, bold: bool = False) -> List[str]:
        if max_w <= 20:
            return [str(text or "")]
        out: List[str] = []
        for para in str(text or "").replace("\r", "").split("\n"):
            words = para.split()
            if not words:
                out.append("")
                continue
            cur = ""
            for w in words:
                trial = f"{cur} {w}".strip()
                if cur and self.width(trial, size, bold) > max_w:
                    out.append(cur)
                    cur = w
                else:
                    cur = trial
            if cur:
                out.append(cur)
        return out or [""]


class MohPdfDrawer:
    """Vẽ vector trực tiếp biểu mẫu Bộ Y tế lên các trang A4 PyMuPDF (fitz)."""

    INK = (0.05, 0.05, 0.05)
    BLUE_INK = (0.04, 0.14, 0.36)
    DOT_COLOR = (0.35, 0.35, 0.35)
    BORDER = (0.08, 0.08, 0.08)

    def __init__(self, doc: "fitz.Document", fonts: _MohFonts):
        self.doc = doc
        self.f = fonts
        self.page: Optional["fitz.Page"] = None
        self.y = MARGIN_T
        self.form_pages: List["fitz.Page"] = []

    def new_page(self) -> "fitz.Page":
        self.page = self.doc.new_page(width=A4_W, height=A4_H)
        self.f.attach(self.page)
        self.y = MARGIN_T
        self.form_pages.append(self.page)
        return self.page

    def ensure_space(self, need_h: float) -> None:
        if self.page is None or self.y + need_h > MARGIN_B:
            self.new_page()

    def text(
        self,
        x: float,
        y: float,
        s: Any,
        size: float = 9.5,
        bold: bool = False,
        italic: bool = False,
        color=INK,
        page=None,
    ) -> float:
        p = page or self.page
        txt = str(s if s is not None else "")
        if p is not None and txt:
            p.insert_text(
                fitz.Point(x, y),
                txt,
                fontsize=size,
                fontname=self.f.font_key(bold=bold, italic=italic),
                color=color,
            )
        return x + self.f.width(txt, size, bold=bold, italic=italic)

    def text_centered(
        self,
        cx: float,
        y: float,
        s: Any,
        size: float = 9.5,
        bold: bool = False,
        italic: bool = False,
        color=INK,
        page=None,
    ) -> None:
        txt = str(s if s is not None else "")
        w = self.f.width(txt, size, bold=bold, italic=italic)
        self.text(cx - w / 2.0, y, txt, size=size, bold=bold, italic=italic, color=color, page=page)

    def dotted_line(self, x1: float, x2: float, y_base: float, page=None) -> None:
        p = page or self.page
        if p is not None and x2 > x1 + 4:
            p.draw_line(
                fitz.Point(x1, y_base + 1.8),
                fitz.Point(x2, y_base + 1.8),
                color=self.DOT_COLOR,
                width=0.55,
                dashes="[1.2 1.8] 0",
            )

    def dotted_field(
        self,
        x: float,
        x_end: float,
        y_base: float,
        label: str,
        value: Any,
        size: float = 9.2,
        label_bold: bool = False,
        val_bold: bool = False,
        min_dot_w: float = 36.0,
        page=None,
    ) -> float:
        """Vẽ nhãn + đường kẻ chấm + giá trị nổi phía trên đường chấm; trả về x_end."""
        x_cur = self.text(x, y_base, label, size=size, bold=label_bold, page=page)
        x_dot = x_cur + 3.0
        target_end = max(x_end, x_dot + min_dot_w)
        self.dotted_line(x_dot, target_end, y_base, page=page)
        val_s = _clean_str(value)
        if val_s:
            # Cắt gọn nếu quá dài trên một dòng đơn
            avail = max(18.0, target_end - x_dot - 4.0)
            while val_s and self.f.width(val_s, size, bold=val_bold) > avail:
                val_s = val_s[:-1]
            self.text(x_dot + 2.5, y_base, val_s, size=size, bold=val_bold, color=self.BLUE_INK, page=page)
        return target_end

    def char_boxes(
        self,
        x: float,
        y_base: float,
        value: Any,
        count: int,
        box_w: float = 12.2,
        box_h: float = 13.8,
        font_size: float = 8.8,
        page=None,
    ) -> float:
        """Vẽ cụm ô ký tự vuông sắc nét (Ngày sinh 8 ô, Tuổi 2 ô, BHYT 15 ô, ICD 4 ô...)."""
        p = page or self.page
        clean = _clean_str(value).replace("/", "").replace("-", "").replace(" ", "")
        chars = list(clean[:count])
        while len(chars) < count:
            chars.append("")
        top = y_base - box_h + 2.4
        bot = y_base + 2.4
        for i, ch in enumerate(chars):
            bx = x + i * box_w
            if p is not None:
                p.draw_rect(
                    fitz.Rect(bx, top, bx + box_w, bot),
                    color=self.BORDER,
                    fill=(1, 1, 1),
                    width=0.65,
                )
                if ch:
                    cw = self.f.width(ch, font_size, bold=True)
                    tx = bx + (box_w - cw) / 2.0
                    ty = top + (box_h + font_size * 0.72) / 2.0
                    self.text(tx, ty, ch, size=font_size, bold=True, color=self.BLUE_INK, page=p)
        return x + count * box_w

    def checkbox(
        self,
        x: float,
        y_base: float,
        label: str,
        checked: bool,
        size: float = 9.0,
        box_sz: float = 9.2,
        gap_after: float = 6.5,
        page=None,
    ) -> float:
        """Vẽ nhãn + ô tick vuông sắc nét (có dấu X đậm khi checked=True)."""
        p = page or self.page
        x_end_lbl = self.text(x, y_base, label, size=size, page=p) if label else x
        bx = x_end_lbl + (3.0 if label else 0.0)
        top = y_base - box_sz + 1.6
        if p is not None:
            p.draw_rect(
                fitz.Rect(bx, top, bx + box_sz, top + box_sz),
                color=self.BORDER,
                fill=(1, 1, 1),
                width=0.65,
            )
            if checked:
                mark = "X"
                mw = self.f.width(mark, size=8.0, bold=True)
                self.text(
                    bx + (box_sz - mw) / 2.0,
                    top + (box_sz + 5.8) / 2.0,
                    mark,
                    size=8.0,
                    bold=True,
                    color=self.BLUE_INK,
                    page=p,
                )
        return bx + box_sz + gap_after

    def check_group_flow(
        self,
        x_start: float,
        y_base: float,
        max_x: float,
        items: List[Tuple[str, bool]],
        size: float = 8.8,
        line_h: float = 13.0,
        box_sz: float = 9.0,
        page=None,
    ) -> float:
        """Vẽ nhóm nhiều checkbox, tự động xuống dòng nếu chạm max_x; trả về y_base của dòng cuối."""
        x = x_start
        y = y_base
        for lbl, chk in items:
            need = self.f.width(lbl, size) + box_sz + 12.0
            if x > x_start and x + need > max_x:
                x = x_start
                y += line_h
            x = self.checkbox(x, y, lbl, chk, size=size, box_sz=box_sz, gap_after=5.5, page=page)
        return y

    def multiline_dotted_block(
        self,
        label: str,
        value: Any,
        min_lines: int = 2,
        x: float = MARGIN_L,
        max_x: float = MARGIN_R,
        size: float = 9.4,
        line_h: float = 14.5,
        inline_first: bool = True,
        label_bold: bool = True,
    ) -> None:
        """Vẽ mục có tiêu đề + nội dung nhiều dòng kèm đường kẻ chấm dưới mỗi dòng (tự nhảy trang)."""
        val_s = _clean_str(value)
        lbl_w = self.f.width(label, size, bold=label_bold) + 6.0 if label else 0.0

        if inline_first and label and lbl_w < (max_x - x) * 0.55:
            # Dòng đầu viết nhãn bên trái, phần nội dung còn lại ở bên phải
            self.ensure_space(line_h + 4)
            first_avail = (max_x - x) - lbl_w - 4.0
            words = val_s.replace("\r", "").replace("\n", " \n ").split(" ") if val_s else []
            first_line = ""
            rest_words: List[str] = []
            hit_newline = False
            for idx, w in enumerate(words):
                if w == "\n":
                    rest_words = words[idx + 1 :]
                    hit_newline = True
                    break
                trial = f"{first_line} {w}".strip()
                if first_line and self.f.width(trial, size) > first_avail:
                    rest_words = words[idx:]
                    break
                first_line = trial
            else:
                rest_words = []

            self.text(x, self.y, label, size=size, bold=label_bold)
            self.dotted_line(x + lbl_w, max_x, self.y)
            if first_line:
                self.text(x + lbl_w + 2.0, self.y, first_line, size=size, color=self.BLUE_INK)
            self.y += line_h

            remaining_text = " ".join(rest_words).replace(" \n ", "\n").strip()
            wrapped = self.f.wrap(remaining_text, size, max_x - x - 4.0) if (remaining_text or hit_newline) else []
            extra_needed = max(min_lines - 1, len(wrapped))
            for i in range(extra_needed):
                self.ensure_space(line_h)
                self.dotted_line(x, max_x, self.y)
                if i < len(wrapped) and wrapped[i]:
                    self.text(x + 2.0, self.y, wrapped[i], size=size, color=self.BLUE_INK)
                self.y += line_h
            return

        # Dạng nhãn ở trên, nội dung kẻ chấm bên dưới
        if label:
            self.ensure_space(line_h)
            self.text(x, self.y, label, size=size, bold=label_bold)
            self.y += line_h
        wrapped = self.f.wrap(val_s, size, max_x - x - 4.0) if val_s else []
        n_lines = max(min_lines, len(wrapped))
        for i in range(n_lines):
            self.ensure_space(line_h)
            self.dotted_line(x, max_x, self.y)
            if i < len(wrapped) and wrapped[i]:
                self.text(x + 2.0, self.y, wrapped[i], size=size, color=self.BLUE_INK)
            self.y += line_h

    def two_col_box(
        self,
        left_fn: Callable[[float, float, float], float],
        right_fn: Callable[[float, float, float], float],
        x_left: float = MARGIN_L,
        x_right: float = MARGIN_R,
        split_ratio: float = 0.5,
        pad_x: float = 6.0,
        pad_top: float = 12.0,
        pad_bot: float = 6.0,
    ) -> None:
        """Vẽ khung bảng 2 cột có viền ngoài và vạch chia dọc chính giữa."""
        top_y = self.y
        mid_x = x_left + (x_right - x_left) * split_ratio
        y_start = top_y + pad_top
        end_l = left_fn(x_left + pad_x, mid_x - pad_x, y_start)
        end_r = right_fn(mid_x + pad_x, x_right - pad_x, y_start)
        bot_y = max(end_l, end_r) + pad_bot
        if self.page is not None:
            self.page.draw_rect(fitz.Rect(x_left, top_y, x_right, bot_y), color=self.BORDER, width=0.75)
            self.page.draw_line(fitz.Point(mid_x, top_y), fitz.Point(mid_x, bot_y), color=self.BORDER, width=0.75)
        self.y = bot_y

    def draw_vitals_box(self, x1: float, y_top: float, x2: float, sinh_hieu: Dict[str, Any]) -> float:
        """Vẽ hộp Sinh hiệu đóng khung bên phải mục Khám toàn thân."""
        rows = [
            ("Mạch:", _clean_str(sinh_hieu.get("mach")), "lần/ph"),
            ("Nhiệt độ:", _clean_str(sinh_hieu.get("nhietDo")), "°C"),
            ("Huyết áp:", _clean_str(sinh_hieu.get("huyetAp")), "mmHg"),
            ("Nhịp thở:", _clean_str(sinh_hieu.get("nhipTho")), "lần/ph"),
            ("Cân nặng:", _clean_str(sinh_hieu.get("canNang")), "kg"),
        ]
        line_h = 15.0
        box_h = 10.0 + len(rows) * line_h
        if self.page is not None:
            self.page.draw_rect(fitz.Rect(x1, y_top, x2, y_top + box_h), color=self.BORDER, fill=(0.99, 0.995, 1.0), width=0.75)
        cy = y_top + 14.0
        for lbl, val, unit in rows:
            u_w = self.f.width(unit, 8.6, italic=True)
            x_unit = x2 - 6.0 - u_w
            self.text(x1 + 6.0, cy, lbl, size=8.8, italic=True)
            x_v1 = x1 + 54.0
            self.dotted_line(x_v1, x_unit - 4.0, cy)
            if val:
                self.text_centered((x_v1 + x_unit - 4.0) / 2.0, cy, val, size=9.0, bold=True, color=self.BLUE_INK)
            self.text(x_unit, cy, unit, size=8.6, italic=True)
            cy += line_h
        return y_top + box_h

    def draw_moh_header(
        self,
        header: Dict[str, Any],
        title: str,
        ma_so: str,
        outpatient: bool = False,
    ) -> None:
        """Vẽ phần đầu trang Bìa (Sở Y tế / Bệnh viện / Tên Bệnh án / MS / Số lưu trữ / Mã YT)."""
        y0 = self.y
        c1_end = MARGIN_L + 165.0
        c3_x = MARGIN_R - 145.0

        self.dotted_field(MARGIN_L, c1_end, y0 + 10, "Sở Y tế:", header.get("soYTe"), size=9.0)
        self.dotted_field(MARGIN_L, c1_end, y0 + 24, "Bệnh viện:", header.get("benhVien"), size=9.0)
        if outpatient:
            self.dotted_field(MARGIN_L, c1_end, y0 + 38, "Khoa:", header.get("khoa"), size=9.0)
        else:
            mid_k = MARGIN_L + 102.0
            self.dotted_field(MARGIN_L, mid_k, y0 + 38, "Khoa:", header.get("khoa"), size=9.0, min_dot_w=24)
            self.dotted_field(mid_k + 4, c1_end, y0 + 38, "Giường:", header.get("giuong"), size=9.0, min_dot_w=18)

        # Cột giữa: Tên Bệnh án (tự xuống dòng nếu tên dài)
        center_x = (c1_end + c3_x) / 2.0
        title_u = str(title or "BỆNH ÁN").upper()
        t_lines = self.f.wrap(title_u, 13.5, c3_x - c1_end - 12.0, bold=True)
        ty = y0 + (18.0 if len(t_lines) == 1 else 13.0)
        for tl in t_lines[:2]:
            self.text_centered(center_x, ty, tl, size=13.5, bold=True)
            ty += 16.0

        # Cột phải: Mã số, Số lưu trữ, Mã YT
        self.text(c3_x, y0 + 10, ma_so, size=9.0, bold=False)
        if outpatient and header.get("soNgoaiTru") is not None:
            self.dotted_field(c3_x, MARGIN_R, y0 + 23, "Số ngoại trú:", header.get("soNgoaiTru"), size=8.8, min_dot_w=24)
            self.dotted_field(c3_x, MARGIN_R, y0 + 35, "Số lưu trữ:", header.get("soLuuTru"), size=8.8, min_dot_w=24)
            self.dotted_field(c3_x, MARGIN_R, y0 + 47, "Mã YT:", header.get("maYT"), size=8.8, min_dot_w=24)
            self.y = y0 + 54.0
        else:
            self.dotted_field(c3_x, MARGIN_R, y0 + 24, "Số lưu trữ:", header.get("soLuuTru"), size=9.0, min_dot_w=28)
            self.dotted_field(c3_x, MARGIN_R, y0 + 38, "Mã YT:", header.get("maYT"), size=9.0, min_dot_w=28)
            self.y = y0 + 49.0

    # ── Bố cục Nội trú (01-14, 18-28) ─────────────────────────────────────────
    def draw_inpatient(self, schema: Dict[str, Any], data: Dict[str, Any]) -> None:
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

        # === TRANG 1: HÀNH CHÍNH + QUẢN LÝ + CHẨN ĐOÁN + TÌNH TRẠNG RA VIỆN ===
        self.new_page()
        self.draw_moh_header(header, title, ma_so, outpatient=False)

        self.text(MARGIN_L, self.y + 8, "I. HÀNH CHÍNH:", size=9.8, bold=True)
        self.y += 22.0

        # Dòng 1: Họ tên + Sinh ngày 8 ô + Tuổi 2 ô
        x_tuoi_lbl = MARGIN_R - 2 * 12.2 - 30.0
        x_dob_boxes = x_tuoi_lbl - 8 * 12.2 - 10.0
        x_dob_lbl = x_dob_boxes - self.f.width("2. Sinh ngày:", 9.2) - 4.0
        self.dotted_field(MARGIN_L, x_dob_lbl - 8.0, self.y, "1. Họ và tên (In hoa):", str(hc.get("hoVaTen") or "").upper(), size=9.2, val_bold=True)
        self.text(x_dob_lbl, self.y, "2. Sinh ngày:", size=9.2)
        self.char_boxes(x_dob_boxes, self.y, hc.get("sinhNgay"), 8, box_w=12.2, box_h=13.5)
        self.text(x_tuoi_lbl, self.y, "Tuổi:", size=9.2)
        self.char_boxes(MARGIN_R - 2 * 12.2, self.y, hc.get("tuoi"), 2, box_w=12.2, box_h=13.5)
        self.y += 18.0

        # Dòng 2: Giới + Nghề nghiệp [2 ô]
        gx = self.text(MARGIN_L, self.y, "3. Giới:", size=9.2) + 4.0
        gx = self.checkbox(gx, self.y, "1. Nam", _eq_num(hc.get("gioi"), 1), size=9.2)
        gx = self.checkbox(gx, self.y, "2. Nữ", _eq_num(hc.get("gioi"), 2), size=9.2)
        self.dotted_field(gx + 8.0, MARGIN_R - 2 * 12.2 - 6.0, self.y, "4. Nghề nghiệp:", hc.get("ngheNghiep"), size=9.2)
        self.char_boxes(MARGIN_R - 2 * 12.2, self.y, hc.get("maNgheNghiep"), 2, box_w=12.2, box_h=13.5)
        self.y += 18.0

        # Dòng 3: Dân tộc [2 ô] + Ngoại kiều [2 ô]
        mid_row3 = MARGIN_L + CONTENT_W * 0.48
        self.dotted_field(MARGIN_L, mid_row3 - 2 * 12.2 - 6.0, self.y, "5. Dân tộc:", hc.get("danToc"), size=9.2)
        self.char_boxes(mid_row3 - 2 * 12.2, self.y, hc.get("maDanToc"), 2, box_w=12.2, box_h=13.5)
        self.dotted_field(mid_row3 + 12.0, MARGIN_R - 2 * 12.2 - 6.0, self.y, "6. Ngoại kiều:", hc.get("ngoaiKieu"), size=9.2)
        self.char_boxes(MARGIN_R - 2 * 12.2, self.y, hc.get("maNgoaiKieu"), 2, box_w=12.2, box_h=13.5)
        self.y += 18.0

        # Dòng 4: Địa chỉ
        dx1 = MARGIN_L + 150.0
        dx2 = dx1 + 170.0
        ax = self.text(MARGIN_L, self.y, "7. Địa chỉ:", size=9.2) + 4.0
        self.dotted_field(ax, dx1, self.y, "Số nhà", dia_chi.get("soNha"), size=9.0, min_dot_w=24)
        self.dotted_field(dx1 + 6.0, dx2, self.y, "Thôn, phố:", dia_chi.get("thonPho"), size=9.0, min_dot_w=28)
        self.dotted_field(dx2 + 6.0, MARGIN_R, self.y, "Xã, phường:", dia_chi.get("xaPhuong"), size=9.0, min_dot_w=28)
        self.y += 18.0

        # Dòng 5: Huyện [2 ô] + Tỉnh [2 ô]
        mid_row5 = MARGIN_L + CONTENT_W * 0.49
        self.dotted_field(MARGIN_L, mid_row5 - 2 * 12.2 - 6.0, self.y, "Huyện (Q, Tx):", dia_chi.get("huyenQuan"), size=9.2)
        self.char_boxes(mid_row5 - 2 * 12.2, self.y, dia_chi.get("maHuyenQuan"), 2, box_w=12.2, box_h=13.5)
        self.dotted_field(mid_row5 + 10.0, MARGIN_R - 2 * 12.2 - 6.0, self.y, "Tỉnh, thành phố:", dia_chi.get("tinhThanhPho"), size=9.2)
        self.char_boxes(MARGIN_R - 2 * 12.2, self.y, dia_chi.get("maTinhThanhPho"), 2, box_w=12.2, box_h=13.5)
        self.y += 18.0

        # Dòng 6: Nơi làm việc + Đối tượng (4 checkbox)
        dx_obj = MARGIN_L + 225.0
        self.dotted_field(MARGIN_L, dx_obj - 8.0, self.y, "8. Nơi làm việc:", hc.get("noiLamViec"), size=9.2)
        ox = self.text(dx_obj, self.y, "9. Đối tượng:", size=9.0) + 4.0
        self.y = self.check_group_flow(
            ox,
            self.y,
            MARGIN_R,
            [
                ("1.BHYT", _eq_num(hc.get("doiTuong"), 1)),
                ("2.Thu phí", _eq_num(hc.get("doiTuong"), 2)),
                ("3.Miễn", _eq_num(hc.get("doiTuong"), 3)),
                ("4.Khác", _eq_num(hc.get("doiTuong"), 4)),
            ],
            size=8.8,
            line_h=13.5,
        )
        self.y += 18.0

        # Dòng 7: BHYT giá trị đến ngày + Số thẻ BHYT [15 ô]
        bhyt_boxes_x = MARGIN_R - 15 * 12.0
        bhyt_lbl_x = bhyt_boxes_x - self.f.width("Số thẻ BHYT:", 9.0) - 4.0
        self.dotted_field(MARGIN_L, bhyt_lbl_x - 8.0, self.y, "10. BHYT giá trị đến ngày:", hc.get("bhytGiaTriDen"), size=9.0)
        self.text(bhyt_lbl_x, self.y, "Số thẻ BHYT:", size=9.0)
        self.char_boxes(bhyt_boxes_x, self.y, hc.get("soTheBhyt"), 15, box_w=12.0, box_h=13.5, font_size=8.3)
        self.y += 18.0

        # Dòng 8: Người nhà + Điện thoại
        phone_x = MARGIN_R - 150.0
        self.dotted_field(MARGIN_L, phone_x - 8.0, self.y, "11. Họ tên, địa chỉ người nhà khi cần báo tin:", hc.get("nguoiNha"), size=9.0)
        self.dotted_field(phone_x, MARGIN_R, self.y, "Điện thoại số:", hc.get("dienThoaiNguoiNha"), size=9.0, min_dot_w=24)
        self.y += 18.0

        # === II. QUẢN LÝ NGƯỜI BỆNH ===
        self.text(MARGIN_L, self.y, "II. QUẢN LÝ NGƯỜI BỆNH:", size=9.8, bold=True)
        self.y += 5.0

        def _ql_left(lx1: float, lx2: float, ly: float) -> float:
            vv_txt = (
                f"12. Vào viện: {_clean_str(vao_vien.get('gio')) or '....'} giờ "
                f"{_clean_str(vao_vien.get('phut')) or '....'} ph, ngày {_clean_str(vao_vien.get('ngay')) or '..../..../....'}"
            )
            self.text(lx1, ly, vv_txt, size=8.9)
            ly += 15.0
            tx = self.text(lx1, ly, "13. Trực tiếp vào:", size=8.9) + 4.0
            ly = self.check_group_flow(
                tx,
                ly,
                lx2,
                [
                    ("1.Cấp cứu", _eq_num(ql.get("trucTiepVao"), 1)),
                    ("2.KKB", _eq_num(ql.get("trucTiepVao"), 2)),
                    ("3.Khoa ĐTr", _eq_num(ql.get("trucTiepVao"), 3)),
                ],
                size=8.6,
                line_h=13.0,
                box_sz=8.6,
            )
            ly += 15.0
            vk_txt = (
                f"15. Vào khoa: {_clean_str(vao_khoa.get('khoa')) or '........'} "
                f"lúc {_clean_str(vao_khoa.get('gio')) or '..'}h{_clean_str(vao_khoa.get('phut')) or '..'} "
                f"ngày {_clean_str(vao_khoa.get('ngay')) or '../../....'} (Số ngày ĐTr: {_clean_str(vao_khoa.get('soNgayDT')) or '..'})"
            )
            for wl in self.f.wrap(vk_txt, 8.8, lx2 - lx1):
                self.text(lx1, ly, wl, size=8.8)
                ly += 12.5
            return ly - 2.0

        def _ql_right(rx1: float, rx2: float, ry: float) -> float:
            nx = self.text(rx1, ry, "14. Nơi giới thiệu:", size=8.9) + 4.0
            ry = self.check_group_flow(
                nx,
                ry,
                rx2,
                [
                    ("1.Cơ quan y tế", _eq_num(ql.get("noiGioiThieu"), 1)),
                    ("2.Tự đến", _eq_num(ql.get("noiGioiThieu"), 2)),
                    ("3.Khác", _eq_num(ql.get("noiGioiThieu"), 3)),
                ],
                size=8.5,
                line_h=13.0,
                box_sz=8.6,
            )
            ry += 15.0
            lx_box = self.text(rx1, ry, "- Vào viện do bệnh này lần thứ:", size=8.9) + 5.0
            self.char_boxes(lx_box, ry, ql.get("vaoVienLanThu"), 1, box_w=12.0, box_h=12.8, font_size=8.5)
            ry += 16.0
            rv_txt = (
                f"18. Ra viện: {_clean_str(ra_vien_ql.get('gio')) or '..'} giờ "
                f"{_clean_str(ra_vien_ql.get('phut')) or '..'} ngày {_clean_str(ra_vien_ql.get('ngay')) or '../../....'}"
            )
            self.text(rx1, ry, rv_txt, size=8.9)
            ry += 14.0
            ry = self.check_group_flow(
                rx1,
                ry,
                rx2,
                [
                    ("1.Ra viện", _eq_num(ra_vien_ql.get("hinhThuc"), 1)),
                    ("2.Xin về", _eq_num(ra_vien_ql.get("hinhThuc"), 2)),
                    ("3.Bỏ về", _eq_num(ra_vien_ql.get("hinhThuc"), 3)),
                    ("4.Đưa về", _eq_num(ra_vien_ql.get("hinhThuc"), 4)),
                ],
                size=8.5,
                line_h=12.5,
                box_sz=8.5,
            )
            ry += 14.0
            self.dotted_field(rx1, rx2 - 8.0, ry, "19. Tổng số ngày điều trị:", ql.get("tongSoNgayDieuTri"), size=8.9, val_bold=True)
            return ry + 2.0

        self.two_col_box(_ql_left, _ql_right, split_ratio=0.50)
        self.y += 14.0

        # === III. CHẨN ĐOÁN ===
        self.text(MARGIN_L, self.y, "III. CHẨN ĐOÁN:", size=9.8, bold=True)
        self.y += 5.0

        def _cd_row_with_icd(x1: float, x2: float, y: float, label: str, name_val: Any, icd_val: Any) -> float:
            self.dotted_field(x1, x2 - 2.0, y, label, name_val, size=8.9)
            y += 14.5
            ix = self.text(x1, y, "Mã ICD:", size=8.8) + 5.0
            self.char_boxes(ix, y, icd_val, 4, box_w=12.5, box_h=13.0, font_size=8.6)
            return y + 16.0

        def _cd_left(lx1: float, lx2: float, ly: float) -> float:
            ncd = _safe_dict(cd.get("noiChuyenDen"))
            kkb = _safe_dict(cd.get("kkbCapCuu"))
            kvk = _safe_dict(cd.get("khiVaoKhoaDieuTri"))
            ly = _cd_row_with_icd(lx1, lx2, ly, "20. Nơi chuyển đến:", ncd.get("ten"), ncd.get("ma"))
            ly = _cd_row_with_icd(lx1, lx2, ly, "21. KKB, Cấp cứu:", kkb.get("ten"), kkb.get("ma"))
            ly = _cd_row_with_icd(lx1, lx2, ly, "22. Khi vào khoa:", kvk.get("ten"), kvk.get("ma"))
            ly = self.check_group_flow(
                lx1,
                ly,
                lx2,
                [("+ Thủ thuật", bool(cd.get("thuThuat"))), ("+ Phẫu thuật", bool(cd.get("phauThuat")))],
                size=8.8,
                box_sz=8.8,
            )
            return ly + 2.0

        def _cd_right(rx1: float, rx2: float, ry: float) -> float:
            self.text(rx1, ry, "23. Ra viện:", size=8.9, bold=True)
            ry += 14.0
            ry = _cd_row_with_icd(rx1, rx2, ry, "+ Bệnh chính:", ra_vien_cd.get("benhChinh"), ra_vien_cd.get("maBenhChinh"))
            ry = _cd_row_with_icd(rx1, rx2, ry, "+ Bệnh kèm theo:", ra_vien_cd.get("benhKemTheo"), ra_vien_cd.get("maBenhKemTheo"))
            if cfg.get("diagnosisVariant") == "surgical":
                ry = _cd_row_with_icd(rx1, rx2, ry, "+ Trước PT:", ra_vien_cd.get("chanDoanTruocPhauThuat"), ra_vien_cd.get("maTruocPhauThuat"))
                ry = _cd_row_with_icd(rx1, rx2, ry, "+ Sau PT:", ra_vien_cd.get("chanDoanSauPhauThuat"), ra_vien_cd.get("maSauPhauThuat"))
            ry = self.check_group_flow(
                rx1,
                ry,
                rx2,
                [("+ Tai biến", bool(ra_vien_cd.get("taiBien"))), ("+ Biến chứng", bool(ra_vien_cd.get("bienChung")))],
                size=8.8,
                box_sz=8.8,
            )
            return ry + 2.0

        self.two_col_box(_cd_left, _cd_right, split_ratio=0.50)
        self.y += 14.0

        # === IV. TÌNH TRẠNG RA VIỆN ===
        self.text(MARGIN_L, self.y, "IV. TÌNH TRẠNG RA VIỆN:", size=9.8, bold=True)
        self.y += 5.0

        def _ttrv_left(lx1: float, lx2: float, ly: float) -> float:
            kx = self.text(lx1, ly, "24. Kết quả điều trị:", size=8.8) + 4.0
            ly = self.check_group_flow(
                kx,
                ly,
                lx2,
                [
                    ("1. Khỏi", _eq_num(ttrv.get("ketQuaDieuTri"), 1)),
                    ("2. Đỡ, giảm", _eq_num(ttrv.get("ketQuaDieuTri"), 2)),
                    ("3. Không đổi", _eq_num(ttrv.get("ketQuaDieuTri"), 3)),
                    ("4. Nặng hơn", _eq_num(ttrv.get("ketQuaDieuTri"), 4)),
                    ("5. Tử vong", _eq_num(ttrv.get("ketQuaDieuTri"), 5)),
                ],
                size=8.6,
                line_h=13.5,
                box_sz=8.6,
            )
            ly += 16.0
            gx = self.text(lx1, ly, "25. Giải phẫu bệnh:", size=8.8) + 4.0
            ly = self.check_group_flow(
                gx,
                ly,
                lx2,
                [
                    ("1. Lành tính", _eq_num(ttrv.get("giaiPhauBenh"), 1)),
                    ("2. Nghi ngờ", _eq_num(ttrv.get("giaiPhauBenh"), 2)),
                    ("3. Ác tính", _eq_num(ttrv.get("giaiPhauBenh"), 3)),
                ],
                size=8.6,
                line_h=13.5,
                box_sz=8.6,
            )
            return ly + 2.0

        def _ttrv_right(rx1: float, rx2: float, ry: float) -> float:
            tv = _safe_dict(ttrv.get("tuVong"))
            tv_txt = (
                f"26. Tử vong: {_clean_str(tv.get('gio')) or '..'}h{_clean_str(tv.get('phut')) or '..'} "
                f"ngày {_clean_str(tv.get('ngay')) or '../../....'}"
            )
            self.text(rx1, ry, tv_txt, size=8.8)
            ry += 15.0
            self.dotted_field(rx1, rx2 - 4.0, ry, "27. Nguyên nhân chính:", tv.get("nguyenNhanChinh"), size=8.8)
            ry += 16.0
            self.checkbox(rx1, ry, "28. Khám nghiệm tử thi:", bool(tv.get("khamNghiemTuThi")), size=8.8, box_sz=8.8)
            return ry + 4.0

        self.two_col_box(_ttrv_left, _ttrv_right, split_ratio=0.49)
        self.y += 18.0

        # Chữ ký cuối Trang 1
        c_left = MARGIN_L + CONTENT_W * 0.25
        c_right = MARGIN_L + CONTENT_W * 0.75
        ngay_ky = _clean_str(ttrv.get("ngayKy")) or "..."
        thang_ky = _clean_str(ttrv.get("thangKy")) or "..."
        nam_ky = _clean_str(ttrv.get("namKy")) or "20..."
        self.text_centered(c_left, self.y + 8, "Giám đốc bệnh viện", size=9.6, bold=True)
        self.text_centered(c_right, self.y - 3, f"Ngày {ngay_ky} tháng {thang_ky} năm {nam_ky}", size=9.2, italic=True)
        self.text_centered(c_right, self.y + 10, "Trưởng khoa", size=9.6, bold=True)
        sig_y = min(MARGIN_B - 14.0, self.y + 52.0)
        self.dotted_field(c_left - 85.0, c_left + 85.0, sig_y, "Họ tên:", ttrv.get("giamDocBenhVien"), size=9.2)
        self.dotted_field(c_right - 85.0, c_right + 85.0, sig_y, "Họ tên:", ttrv.get("truongKhoa"), size=9.2)

        # === TRANG 2+: A- BỆNH ÁN ===
        self.new_page()
        self.text(MARGIN_L, self.y + 10, "A- BỆNH ÁN", size=12.0, bold=True)
        self.y += 24.0

        x_ngay_thu = MARGIN_R - 125.0
        self.dotted_field(MARGIN_L, x_ngay_thu - 10.0, self.y, "I. Lý do vào viện:", ba.get("lyDoVaoVien"), size=9.6, label_bold=True)
        self.dotted_field(x_ngay_thu, MARGIN_R - 42.0, self.y, "Vào ngày thứ:", ba.get("vaoNgayThu"), size=9.4, min_dot_w=24)
        self.text(MARGIN_R - 40.0, self.y, "của bệnh", size=9.4)
        self.y += 18.0

        self.text(MARGIN_L, self.y, "II. Hỏi bệnh:", size=9.8, bold=True)
        self.y += 15.0
        self.multiline_dotted_block("1. Quá trình bệnh lý:", hoi_benh.get("quaTrinhBenhLy"), min_lines=3)
        self.text(MARGIN_L, self.y, "2. Tiền sử bệnh:", size=9.5, bold=True)
        self.y += 14.0
        self.multiline_dotted_block("+ Bản thân:", hoi_benh.get("tienSuBanThan"), min_lines=2, label_bold=False)
        self.multiline_dotted_block("+ Gia đình:", hoi_benh.get("tienSuGiaDinh"), min_lines=2, label_bold=False)

        self.ensure_space(105.0)
        self.text(MARGIN_L, self.y + 2, "III. Khám bệnh:", size=9.8, bold=True)
        self.y += 16.0

        # Toàn thân bên trái + Khung Sinh hiệu bên phải
        vitals_x1 = MARGIN_R - 170.0
        vitals_top = self.y - 10.0
        left_end_y = self.y
        # Vẽ hộp Sinh hiệu trước để biết đáy hộp
        vitals_bot = self.draw_vitals_box(vitals_x1, vitals_top, MARGIN_R, sinh_hieu)
        # Vẽ Toàn thân bên trái (giới hạn chiều rộng tới vitals_x1 - 10)
        toan_than_max_x = vitals_x1 - 12.0
        saved_y = self.y
        tt_lines = self.f.wrap(_clean_str(kham_benh.get("toanThan")), 9.4, toan_than_max_x - MARGIN_L - 4.0)
        self.text(MARGIN_L, saved_y, "1. Toàn thân:", size=9.4, bold=True)
        cy = saved_y + 14.0
        for i in range(max(4, len(tt_lines))):
            self.dotted_line(MARGIN_L, toan_than_max_x, cy)
            if i < len(tt_lines) and tt_lines[i]:
                self.text(MARGIN_L + 2.0, cy, tt_lines[i], size=9.4, color=self.BLUE_INK)
            cy += 14.5
        self.y = max(cy, vitals_bot + 10.0)

        self.ensure_space(20.0)
        self.text(MARGIN_L, self.y, "2. Các cơ quan:", size=9.5, bold=True)
        self.y += 14.0
        organ_fields: List[Dict[str, Any]] = cfg.get("organFields", [])
        for org in organ_fields:
            k = org.get("key", "")
            lbl = str(org.get("label", k)).strip()
            prefix_lbl = lbl if lbl.startswith("+") else f"+ {lbl}"
            self.multiline_dotted_block(f"{prefix_lbl}:", co_quan.get(k, ""), min_lines=1, label_bold=True, size=9.2, line_h=14.0)

        if cfg.get("hasSurgicalBlock") or cfg.get("diagnosisVariant") == "surgical":
            self.multiline_dotted_block("Khám bệnh ngoại khoa / chuyên khoa:", kham_benh.get("benhNgoaiKhoa"), min_lines=2)

        if cfg.get("hasGrowthHistory"):
            st_txt = (
                f"Con thứ: {_clean_str(sinh_truong.get('conThuMay'))}, PARA: {_clean_str(sinh_truong.get('para'))}, "
                f"Cân nặng lúc sinh: {_clean_str(sinh_truong.get('canNangLucSinh'))} kg, "
                f"Vận động: {_clean_str(sinh_truong.get('phatTrienVanDong'))}, "
                f"Tinh thần: {_clean_str(sinh_truong.get('phatTrienTinhThan'))}, "
                f"Tiêm chủng khác: {_clean_str(sinh_truong.get('tiemChungKhac'))}"
            )
            self.multiline_dotted_block("Quá trình sinh trưởng (Nhi):", st_txt, min_lines=2)

        if cfg.get("hasTraditionalMedicine") and yhct:
            cd_yhct = _safe_dict(yhct.get("chanDoanYHCT"))
            dt_yhct = _safe_dict(yhct.get("dieuTriYHCT"))
            self.ensure_space(80.0)
            self.text(MARGIN_L, self.y + 2, "KHÁM & ĐIỀU TRỊ Y HỌC CỔ TRUYỀN (YHCT):", size=9.5, bold=True)
            self.y += 14.0
            self.multiline_dotted_block("Vọng chẩn:", yhct.get("vongChan"), min_lines=1, label_bold=True, size=9.1)
            self.multiline_dotted_block("Văn chẩn:", yhct.get("vanChan"), min_lines=1, label_bold=True, size=9.1)
            self.multiline_dotted_block("Vấn chẩn:", yhct.get("vanChanHoi"), min_lines=1, label_bold=True, size=9.1)
            self.multiline_dotted_block("Thiết chẩn:", yhct.get("thietChan"), min_lines=1, label_bold=True, size=9.1)
            self.multiline_dotted_block("Biện chứng luận trị:", yhct.get("bienChungLuanTri"), min_lines=1, label_bold=True, size=9.1)
            cd_y_txt = (
                f"Bệnh danh: {_clean_str(cd_yhct.get('benhDanh'))} | Bát cương: {_clean_str(cd_yhct.get('batCuong'))} | "
                f"Tạng phủ: {_clean_str(cd_yhct.get('tangPhu'))} | Kinh mạch: {_clean_str(cd_yhct.get('kinhMach'))} | "
                f"Nguyên nhân: {_clean_str(cd_yhct.get('nguyenNhan'))}"
            )
            self.multiline_dotted_block("Chẩn đoán YHCT:", cd_y_txt, min_lines=1, label_bold=True, size=9.1)
            dt_y_txt = (
                f"Pháp điều trị: {_clean_str(dt_yhct.get('phapDieuTri'))} | "
                f"Phương dược: {_clean_str(dt_yhct.get('phuongDuoc'))} | "
                f"Không dùng thuốc: {_clean_str(dt_yhct.get('khongDungThuoc'))}"
            )
            self.multiline_dotted_block("Điều trị YHCT:", dt_y_txt, min_lines=1, label_bold=True, size=9.1)

        self.multiline_dotted_block("3. Các xét nghiệm cận lâm sàng cần làm:", kham_benh.get("xetNghiemCanLam"), min_lines=2)
        self.multiline_dotted_block("4. Tóm tắt bệnh án:", kham_benh.get("tomTatBenhAn"), min_lines=2)

        self.ensure_space(65.0)
        self.text(MARGIN_L, self.y, "IV. Chẩn đoán khi vào khoa điều trị:", size=9.5, bold=True)
        self.y += 14.0
        self.multiline_dotted_block("+ Bệnh chính:", cd_khoa.get("benhChinh"), min_lines=1, label_bold=False)
        self.multiline_dotted_block("+ Bệnh kèm theo:", cd_khoa.get("benhKemTheo"), min_lines=1, label_bold=False)
        self.multiline_dotted_block("+ Phân biệt:", cd_khoa.get("phanBiet"), min_lines=1, label_bold=False)
        self.multiline_dotted_block("V. Tiên lượng:", ba.get("tienLuong"), min_lines=1)
        self.multiline_dotted_block("VI. Hướng điều trị:", ba.get("huongDieuTri"), min_lines=2)

        self.ensure_space(58.0)
        bx_r = MARGIN_L + CONTENT_W * 0.74
        self.text_centered(bx_r, self.y + 4, f"Ngày {_clean_str(ba.get('ngayLamBenhAn')) or '...'} tháng {_clean_str(ba.get('thangLamBenhAn')) or '...'} năm {_clean_str(ba.get('namLamBenhAn')) or '20...'}", size=9.0, italic=True)
        self.text_centered(bx_r, self.y + 16, "Bác sỹ làm bệnh án", size=9.5, bold=True)
        self.dotted_field(bx_r - 80.0, bx_r + 80.0, self.y + 48.0, "Họ tên:", ba.get("bacSyLamBenhAn"), size=9.2)

        # === TRANG CUỐI: B. TỔNG KẾT BỆNH ÁN ===
        self.new_page()
        self.text(MARGIN_L, self.y + 10, "B. TỔNG KẾT BỆNH ÁN", size=12.0, bold=True)
        self.y += 22.0

        box_top = self.y
        self.y += 14.0
        inner_l, inner_r = MARGIN_L + 6.0, MARGIN_R - 6.0
        for lbl, val, min_l in [
            ("1. Quá trình bệnh lý và diễn biến lâm sàng:", tk.get("quaTrinhBenhLyVaDienBien"), 3),
            ("2. Tóm tắt kết quả xét nghiệm cận lâm sàng có giá trị chẩn đoán:", tk.get("tomTatKetQuaXetNghiem"), 3),
            ("3. Phương pháp điều trị:", tk.get("phuongPhapDieuTri"), 3),
            ("4. Tình trạng người bệnh ra viện:", tk.get("tinhTrangRaVien"), 3),
            ("5. Hướng điều trị và các chế độ tiếp theo:", tk.get("huongDieuTriTiep"), 3),
        ]:
            # Giữ bảng không đứt đoạn nếu phần thân trên còn vừa trang
            self.multiline_dotted_block(lbl, val, min_lines=min_l, x=inner_l, max_x=inner_r, inline_first=False, line_h=14.0)
            self.y += 3.0

        tbl_mid_y = self.y + 4.0
        if self.page is not None and tbl_mid_y <= MARGIN_B - 140.0:
            self.page.draw_rect(fitz.Rect(MARGIN_L, box_top, MARGIN_R, tbl_mid_y), color=self.BORDER, width=0.75)

        # Bảng Hồ sơ, phim, ảnh + Người giao/nhận + Bác sỹ điều trị
        self.ensure_space(165.0)
        if self.y > tbl_mid_y + 2:
            tbl_top = self.y
        else:
            tbl_top = tbl_mid_y
        col1_w = 155.0
        col2_w = 55.0
        col3_w = 148.0
        x_c1 = MARGIN_L
        x_c2 = x_c1 + col1_w
        x_c3 = x_c2 + col2_w
        x_c4 = x_c3 + col3_w
        x_c5 = MARGIN_R

        row_h = 20.0
        doc_rows = [
            ("- X - quang", ho_so.get("xQuang")),
            ("- CT Scanner", ho_so.get("ctScanner")),
            ("- Siêu âm", ho_so.get("sieuAm")),
            ("- Xét nghiệm", ho_so.get("xetNghiem")),
            (f"- Khác: {_clean_str(ho_so.get('khacLoai'))}", ho_so.get("khacSoTo")),
            ("- Toàn bộ hồ sơ", ho_so.get("toanBoHoSo")),
        ]
        total_rows = 2 + len(doc_rows)
        tbl_bot = tbl_top + total_rows * row_h
        p = self.page
        if p is not None:
            p.draw_rect(fitz.Rect(x_c1, tbl_top, x_c5, tbl_bot), color=self.BORDER, width=0.75)
            p.draw_line(fitz.Point(x_c3, tbl_top), fitz.Point(x_c3, tbl_bot), color=self.BORDER, width=0.75)
            p.draw_line(fitz.Point(x_c4, tbl_top), fitz.Point(x_c4, tbl_bot), color=self.BORDER, width=0.75)
            p.draw_line(fitz.Point(x_c2, tbl_top + row_h), fitz.Point(x_c2, tbl_bot), color=self.BORDER, width=0.75)
            for r in range(1, total_rows):
                ry_line = tbl_top + r * row_h
                p.draw_line(fitz.Point(x_c1, ry_line), fitz.Point(x_c3, ry_line), color=self.BORDER, width=0.65)
            # Chia đôi cột Người giao / Người nhận ở giữa 6 hàng dưới
            split_gn = tbl_top + 4 * row_h
            p.draw_line(fitz.Point(x_c3, split_gn), fitz.Point(x_c4, split_gn), color=self.BORDER, width=0.75)

        self.text_centered((x_c1 + x_c3) / 2.0, tbl_top + 13.5, "Hồ sơ, phim, ảnh", size=9.2, bold=True)
        self.text_centered((x_c1 + x_c2) / 2.0, tbl_top + row_h + 13.5, "Loại", size=9.0, bold=True)
        self.text_centered((x_c2 + x_c3) / 2.0, tbl_top + row_h + 13.5, "Số tờ", size=9.0, bold=True)

        for idx, (lbl, val) in enumerate(doc_rows):
            ry_t = tbl_top + (2 + idx) * row_h + 13.5
            self.text(x_c1 + 5.0, ry_t, lbl[:28], size=8.8)
            if _clean_str(val):
                self.text_centered((x_c2 + x_c3) / 2.0, ry_t, _clean_str(val), size=9.0, bold=True, color=self.BLUE_INK)

        # Cột Người giao / Người nhận
        self.text_centered((x_c3 + x_c4) / 2.0, tbl_top + 14.0, "Người giao hồ sơ:", size=9.1, bold=True)
        self.dotted_field(x_c3 + 5.0, x_c4 - 5.0, tbl_top + 3.5 * row_h, "Họ tên:", tk.get("nguoiGiaoHoSo"), size=8.8)
        split_gn = tbl_top + 4 * row_h
        self.text_centered((x_c3 + x_c4) / 2.0, split_gn + 14.0, "Người nhận hồ sơ:", size=9.1, bold=True)
        self.dotted_field(x_c3 + 5.0, x_c4 - 5.0, tbl_bot - 10.0, "Họ tên:", tk.get("nguoiNhanHoSo"), size=8.8)

        # Cột Bác sỹ điều trị
        self.text_centered(
            (x_c4 + x_c5) / 2.0,
            tbl_top + 15.0,
            f"Ngày {_clean_str(tk.get('ngayTongKet')) or '...'} tháng {_clean_str(tk.get('thangTongKet')) or '...'} năm {_clean_str(tk.get('namTongKet')) or '20...'}",
            size=8.6,
            italic=True,
        )
        self.text_centered((x_c4 + x_c5) / 2.0, tbl_top + 30.0, "Bác sỹ điều trị", size=9.5, bold=True)
        self.dotted_field(x_c4 + 6.0, x_c5 - 6.0, tbl_bot - 10.0, "Họ tên:", tk.get("bacSyDieuTri"), size=8.8)

    # ── Bố cục Ngoại trú (15, 16, 17, 29) ─────────────────────────────────────
    def draw_outpatient(self, schema: Dict[str, Any], data: Dict[str, Any]) -> None:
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

        self.new_page()
        self.draw_moh_header(header, title, ma_so, outpatient=True)

        self.text(MARGIN_L, self.y + 8, "I. HÀNH CHÍNH:", size=9.8, bold=True)
        self.y += 22.0

        x_tuoi_lbl = MARGIN_R - 2 * 12.2 - 30.0
        x_dob_boxes = x_tuoi_lbl - 8 * 12.2 - 10.0
        x_dob_lbl = x_dob_boxes - self.f.width("2. Sinh ngày:", 9.2) - 4.0
        self.dotted_field(MARGIN_L, x_dob_lbl - 8.0, self.y, "1. Họ và tên (In hoa):", str(hc.get("hoVaTen") or "").upper(), size=9.2, val_bold=True)
        self.text(x_dob_lbl, self.y, "2. Sinh ngày:", size=9.2)
        self.char_boxes(x_dob_boxes, self.y, hc.get("sinhNgay"), 8, box_w=12.2, box_h=13.5)
        self.text(x_tuoi_lbl, self.y, "Tuổi:", size=9.2)
        self.char_boxes(MARGIN_R - 2 * 12.2, self.y, hc.get("tuoi"), 2, box_w=12.2, box_h=13.5)
        self.y += 18.0

        gx = self.text(MARGIN_L, self.y, "3. Giới:", size=9.2) + 4.0
        gx = self.checkbox(gx, self.y, "1. Nam", _eq_num(hc.get("gioi"), 1), size=9.2)
        gx = self.checkbox(gx, self.y, "2. Nữ", _eq_num(hc.get("gioi"), 2), size=9.2)
        mid4 = gx + 145.0
        self.dotted_field(gx + 6.0, mid4, self.y, "4. Nghề nghiệp:", hc.get("ngheNghiep"), size=9.2)
        self.dotted_field(mid4 + 8.0, MARGIN_R, self.y, "5. Dân tộc:", hc.get("danToc"), size=9.2)
        self.y += 18.0

        ax = self.text(MARGIN_L, self.y, "6. Địa chỉ:", size=9.1) + 4.0
        self.dotted_field(ax, MARGIN_L + 155.0, self.y, "Số nhà", dia_chi.get("soNha"), size=9.0, min_dot_w=24)
        self.dotted_field(MARGIN_L + 160.0, MARGIN_L + 335.0, self.y, "Thôn/phố:", dia_chi.get("thonPho"), size=9.0, min_dot_w=24)
        self.dotted_field(MARGIN_L + 340.0, MARGIN_R, self.y, "Xã/phường:", dia_chi.get("xaPhuong"), size=9.0, min_dot_w=24)
        self.y += 17.0
        mid5 = MARGIN_L + CONTENT_W * 0.49
        self.dotted_field(MARGIN_L, mid5 - 6.0, self.y, "Huyện (Q, Tx):", dia_chi.get("huyenQuan"), size=9.1)
        self.dotted_field(mid5 + 8.0, MARGIN_R, self.y, "Tỉnh/TP:", dia_chi.get("tinhThanhPho"), size=9.1)
        self.y += 18.0

        dx_obj = MARGIN_L + 225.0
        self.dotted_field(MARGIN_L, dx_obj - 8.0, self.y, "7. Nơi làm việc:", hc.get("noiLamViec"), size=9.1)
        ox = self.text(dx_obj, self.y, "8. Đối tượng:", size=9.0) + 4.0
        self.y = self.check_group_flow(
            ox,
            self.y,
            MARGIN_R,
            [
                ("1.BHYT", _eq_num(hc.get("doiTuong"), 1)),
                ("2.Thu phí", _eq_num(hc.get("doiTuong"), 2)),
                ("3.Miễn", _eq_num(hc.get("doiTuong"), 3)),
                ("4.Khác", _eq_num(hc.get("doiTuong"), 4)),
            ],
            size=8.8,
        )
        self.y += 18.0

        bhyt_x = MARGIN_R - 15 * 12.0
        bhyt_lx = bhyt_x - self.f.width("Số thẻ BHYT:", 9.0) - 4.0
        self.dotted_field(MARGIN_L, bhyt_lx - 8.0, self.y, "9. BHYT giá trị đến:", hc.get("bhytGiaTriDen"), size=9.0)
        self.text(bhyt_lx, self.y, "Số thẻ BHYT:", size=9.0)
        self.char_boxes(bhyt_x, self.y, hc.get("soTheBhyt"), 15, box_w=12.0, box_h=13.5, font_size=8.3)
        self.y += 18.0

        self.dotted_field(MARGIN_L, MARGIN_R - 145.0, self.y, "10. Người nhà báo tin:", hc.get("nguoiNha"), size=9.0)
        self.dotted_field(MARGIN_R - 140.0, MARGIN_R, self.y, "ĐT:", hc.get("dienThoaiNguoiNha"), size=9.0, min_dot_w=24)
        self.y += 17.0

        dk_txt = f"11. Đến khám lúc: {_clean_str(den_kham.get('gio')) or '..'}h{_clean_str(den_kham.get('phut')) or '..'} ngày {_clean_str(den_kham.get('ngay')) or '../../....'}"
        self.text(MARGIN_L, self.y, dk_txt, size=9.0)
        self.dotted_field(MARGIN_L + 205.0, MARGIN_R, self.y, "12. Chẩn đoán nơi giới thiệu:", hc.get("chanDoanNoiGioiThieu"), size=9.0)
        self.y += 19.0

        self.multiline_dotted_block("II. LÝ DO VÀO VIỆN:", ba.get("lyDoVaoVien"), min_lines=1)
        self.text(MARGIN_L, self.y + 2, "III. HỎI BỆNH:", size=9.6, bold=True)
        self.y += 15.0
        self.multiline_dotted_block("1. Quá trình bệnh lý:", hoi_benh.get("quaTrinhBenhLy"), min_lines=2)
        self.dotted_field(MARGIN_L, MARGIN_L + 260.0, self.y, "2. Tiền sử bệnh - Bản thân:", hoi_benh.get("tienSuBanThan"), size=9.1)
        self.dotted_field(MARGIN_L + 266.0, MARGIN_R, self.y, "Gia đình:", hoi_benh.get("tienSuGiaDinh"), size=9.1)
        self.y += 18.0

        self.text(MARGIN_L, self.y + 2, "IV. KHÁM BỆNH:", size=9.6, bold=True)
        self.y += 15.0
        vitals_x1 = MARGIN_R - 170.0
        vitals_bot = self.draw_vitals_box(vitals_x1, self.y - 10.0, MARGIN_R, sinh_hieu)
        left_end = vitals_x1 - 12.0
        tt_lines = self.f.wrap(_clean_str(kham_benh.get("toanThan")), 9.2, left_end - MARGIN_L - 4.0)
        bp_lines = self.f.wrap(_clean_str(kham_benh.get("cacBoPhan")), 9.2, left_end - MARGIN_L - 4.0)
        self.text(MARGIN_L, self.y, "1. Toàn thân:", size=9.2, bold=True)
        cy = self.y + 13.5
        for i in range(max(2, len(tt_lines))):
            self.dotted_line(MARGIN_L, left_end, cy)
            if i < len(tt_lines) and tt_lines[i]:
                self.text(MARGIN_L + 2.0, cy, tt_lines[i], size=9.2, color=self.BLUE_INK)
            cy += 13.5
        self.text(MARGIN_L, cy, "2. Các bộ phận:", size=9.2, bold=True)
        cy += 13.5
        for i in range(max(2, len(bp_lines))):
            self.dotted_line(MARGIN_L, left_end, cy)
            if i < len(bp_lines) and bp_lines[i]:
                self.text(MARGIN_L + 2.0, cy, bp_lines[i], size=9.2, color=self.BLUE_INK)
            cy += 13.5
        self.y = max(cy + 4.0, vitals_bot + 8.0)

        self.multiline_dotted_block("3. Tóm tắt kết quả cận lâm sàng:", kham_benh.get("tomTatKetQuaCanLamSang"), min_lines=1)
        self.multiline_dotted_block("4. Chẩn đoán ban đầu:", kham_benh.get("chanDoanBanDau"), min_lines=1)
        self.multiline_dotted_block("5. Đã xử lý:", kham_benh.get("daXuLy"), min_lines=1)

        self.ensure_space(40.0)
        icd_x = MARGIN_R - 4 * 12.2 - 50.0
        self.dotted_field(MARGIN_L, icd_x - 8.0, self.y, "6. Chẩn đoán khi ra viện:", kham_benh.get("chanDoanKhiRaVien"), size=9.2)
        ix = self.text(icd_x, self.y, "Mã ICD:", size=9.0) + 4.0
        self.char_boxes(ix, self.y, kham_benh.get("maChanDoanRaVien"), 4, box_w=12.2, box_h=13.0)
        self.y += 16.0
        dt_nt = (
            f"7. Điều trị ngoại trú: Từ ngày {_clean_str(kham_benh.get('dieuTriNgoaiTruTuNgay')) or '../../....'} "
            f"đến ngày {_clean_str(kham_benh.get('dieuTriNgoaiTruDenNgay')) or '../../....'}"
        )
        self.text(MARGIN_L, self.y, dt_nt, size=9.2)
        self.y += 18.0

        self.ensure_space(55.0)
        c_l = MARGIN_L + CONTENT_W * 0.25
        c_r = MARGIN_L + CONTENT_W * 0.75
        self.text_centered(c_l, self.y + 8, "Giám đốc bệnh viện", size=9.4, bold=True)
        self.text_centered(
            c_r,
            self.y - 3,
            f"Ngày {_clean_str(ba.get('ngayLamBenhAn')) or '...'} tháng {_clean_str(ba.get('thangLamBenhAn')) or '...'} năm {_clean_str(ba.get('namLamBenhAn')) or '20...'}",
            size=9.0,
            italic=True,
        )
        self.text_centered(c_r, self.y + 10, "Bác sỹ khám bệnh", size=9.4, bold=True)
        self.dotted_field(c_l - 75.0, c_l + 75.0, self.y + 42.0, "Họ tên:", ba.get("giamDocBenhVien"), size=9.0)
        self.dotted_field(c_r - 75.0, c_r + 75.0, self.y + 42.0, "Họ tên:", ba.get("bacSyKhamBenh"), size=9.0)

        # Trang tổng kết ngoại trú
        self.new_page()
        self.text(MARGIN_L, self.y + 10, "TỔNG KẾT BỆNH ÁN NGOẠI TRÚ", size=12.0, bold=True)
        self.y += 24.0
        for lbl, val, min_l in [
            ("1. Quá trình bệnh lý và diễn biến lâm sàng:", tk.get("quaTrinhBenhLyVaDienBien"), 3),
            ("2. Tóm tắt kết quả xét nghiệm cận lâm sàng:", tk.get("tomTatKetQuaXetNghiem"), 3),
            (
                "3. Chẩn đoán ra viện:",
                f"Bệnh chính: {_clean_str(cd_rv.get('benhChinh'))} ({_clean_str(cd_rv.get('maBenhChinh'))}) | Kèm theo: {_clean_str(cd_rv.get('benhKemTheo'))} ({_clean_str(cd_rv.get('maBenhKemTheo'))})",
                1,
            ),
            ("4. Phương pháp điều trị:", tk.get("phuongPhapDieuTri"), 2),
            ("5. Tình trạng ra viện:", tk.get("tinhTrangRaVien"), 2),
            ("6. Hướng điều trị tiếp:", tk.get("huongDieuTriTiep"), 2),
        ]:
            self.multiline_dotted_block(lbl, val, min_lines=min_l)
            self.y += 4.0

        self.ensure_space(135.0)
        bx_t = self.y + 6.0
        self.text(MARGIN_L, bx_t, "Hồ sơ, phim, ảnh:", size=9.5, bold=True)
        self.y = bx_t + 16.0
        self.text(
            MARGIN_L,
            self.y,
            f"X-quang: {_clean_str(ho_so.get('xQuang')) or '..'}  |  CT: {_clean_str(ho_so.get('ctScanner')) or '..'}  |  "
            f"Siêu âm: {_clean_str(ho_so.get('sieuAm')) or '..'}  |  XN: {_clean_str(ho_so.get('xetNghiem')) or '..'}  |  "
            f"Tổng hồ sơ: {_clean_str(ho_so.get('toanBoHoSo')) or '..'}",
            size=9.2,
        )
        self.y += 24.0
        self.dotted_field(MARGIN_L, MARGIN_L + 170.0, self.y, "Người giao:", tk.get("nguoiGiaoHoSo"), size=9.2)
        self.dotted_field(MARGIN_L + 185.0, MARGIN_L + 355.0, self.y, "Người nhận:", tk.get("nguoiNhanHoSo"), size=9.2)
        self.dotted_field(MARGIN_L + 370.0, MARGIN_R, self.y, "BS điều trị:", tk.get("bacSyDieuTri"), size=9.2)

    # ── Generic v2 Vector Fallback (#31+) ──────────────────────────────────────
    def draw_generic_v2(self, schema: Dict[str, Any], data: Dict[str, Any]) -> None:
        self.new_page()
        self.text_centered(A4_W / 2.0, self.y + 12, str(schema.get("title_vi", "BIỂU MẪU Y TẾ")).upper(), size=13.5, bold=True)
        self.y += 26.0
        if schema.get("official_code"):
            self.text_centered(A4_W / 2.0, self.y, str(schema.get("official_code")), size=9.5, italic=True)
            self.y += 16.0

        for sec in schema.get("sections", []):
            self.ensure_space(34.0)
            self.text(MARGIN_L, self.y, str(sec.get("title_vi", "")), size=10.0, bold=True)
            self.y += 15.0
            for f in sec.get("fields", []):
                val = _get_by_path(data, f["field_id"])
                if val is None and f["field_id"] in data:
                    val = data[f["field_id"]]
                ftype = str(f.get("type", "text"))
                if ftype == "boolean":
                    self.ensure_space(16.0)
                    self.checkbox(MARGIN_L + 4.0, self.y, f.get("label_vi", ""), bool(val), size=9.2)
                    self.y += 15.0
                else:
                    disp = str(val) if val not in (None, "") else ""
                    self.multiline_dotted_block(f"{f.get('label_vi', '')}:", disp, min_lines=1, label_bold=True, size=9.2, line_h=14.0)
            self.y += 6.0


class MohFormRenderService:
    """Render HTML & 100% Server-Side Vector PDF (PyMuPDF Direct Canvas mặc định + LaTeX tùy chọn) cho mẫu 01-29 & generic."""

    def render_html(self, form_id: str, data: Optional[Dict[str, Any]] = None, include_ksoap: bool = True) -> str:
        schema = form_registry_service.resolve_form_schema(form_id)
        payload = data or {}
        engine = schema.get("render_engine", "moh_standard")
        if engine == "generic_v2":
            html_out = _render_generic_v2_html(schema, payload)
        else:
            cfg = schema.get("render_config", {})
            if cfg.get("summaryVariant") == "outpatient":
                html_out = _render_outpatient_html(schema, payload)
            else:
                html_out = _render_inpatient_moh_html(schema, payload)

        if include_ksoap:
            html_out = _inject_ksoap_into_html(html_out, schema, payload)
        return _wrap_moh_responsive_preview(html_out)

    @staticmethod
    def _render_summary_pdf(schema: dict, data: dict, summary: dict, *, numbered: bool) -> bytes:
        header = _safe_dict(data.get("header"))
        title = header.get("tenBenhAn") or schema.get("title_vi", "BỆNH ÁN")
        code = header.get("maSo") or schema.get("official_code", "")
        hospital = _clean_str(header.get("benhVien"))
        source = build_ksoap_latex(
            summary, data, code=code, hospital=hospital or title,
            subtitle=title if hospital else "", numbered=numbered,
        )
        return compile_latex_to_pdf_bytes(source, filename_prefix="ksoap")

    def render_moh_vector_pdf_bytes(
        self,
        form_id: str,
        data: Optional[Dict[str, Any]] = None,
        export_mode: str = "form_and_summary",
    ) -> bytes:
        """Render the form and append the LaTeX summary after its first page."""
        schema = form_registry_service.resolve_form_schema(form_id)
        payload = data or {}
        mode = (export_mode or "form_and_summary").strip().lower()
        header = _safe_dict(payload.get("header"))
        title = header.get("tenBenhAn") or schema.get("title_vi", "BỆNH ÁN")
        ma_so = header.get("maSo") or schema.get("official_code", "")
        summary = extract_ksoap_summary(payload)

        if mode == "summary_only":
            return self._render_summary_pdf(schema, payload, summary or {}, numbered=True)
        if not PYMUPDF_AVAILABLE:
            raise RuntimeError("PyMuPDF (fitz) chưa được cài đặt. Chạy: pip install pymupdf")

        summary_pdf = (
            self._render_summary_pdf(schema, payload, summary, numbered=False)
            if mode == "form_and_summary" and summary else None
        )
        with fitz.open() as doc:
            fonts = _MohFonts()
            drawer = MohPdfDrawer(doc, fonts)
            self._draw_vector_form(drawer, schema, payload)
            if summary_pdf:
                with fitz.open("pdf", summary_pdf) as summary_doc:
                    doc.insert_pdf(summary_doc, start_at=0)
            self._draw_vector_footers(doc, fonts, title, ma_so)
            return doc.tobytes(deflate=True, garbage=3)

    @staticmethod
    def _draw_vector_form(drawer, schema: dict, payload: dict) -> None:
        engine = schema.get("render_engine", "moh_standard")
        cfg = _safe_dict(schema.get("render_config"))
        if engine == "generic_v2":
            drawer.draw_generic_v2(schema, payload)
        elif cfg.get("summaryVariant") == "outpatient":
            drawer.draw_outpatient(schema, payload)
        else:
            drawer.draw_inpatient(schema, payload)

    @staticmethod
    def _draw_vector_footers(doc, fonts, title: str, ma_so: str) -> None:
        total_pages = len(doc)
        for idx, p in enumerate(doc):
            fonts.attach(p)
            p.draw_line(fitz.Point(MARGIN_L, MARGIN_B + 4), fitz.Point(MARGIN_R, MARGIN_B + 4), color=(0.78, 0.78, 0.78), width=0.5)
            p.insert_text(
                fitz.Point(MARGIN_L, MARGIN_B + 15),
                f"{title} ({ma_so})",
                fontsize=7.5,
                fontname=fonts.reg_name,
                color=(0.42, 0.42, 0.42),
            )
            lbl = f"Trang {idx + 1} / {total_pages}"
            lw = fonts.width(lbl, 7.5)
            p.insert_text(
                fitz.Point(MARGIN_R - lw, MARGIN_B + 15),
                lbl,
                fontsize=7.5,
                fontname=fonts.reg_name,
                color=(0.42, 0.42, 0.42),
            )

        try:
            doc.subset_fonts()
        except Exception:
            pass

    def build_latex(self, form_id: str, data: Optional[Dict[str, Any]] = None) -> str:
        canonical = form_registry_service.resolve_form_id(form_id)
        if canonical == "30_benh_an_dau":
            schema = PdfExportService().get_schema()
            payload = data or {}
            source, _ = build_pain_record_latex(schema, payload, summary=extract_ksoap_summary(payload))
            return source
        schema = form_registry_service.resolve_form_schema(canonical)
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
        export_mode: str = "form_and_summary",
    ) -> str:
        """
        Xuất file PDF 100% server-side (không qua browser) vào `outputs/pdf/` và trả về đường dẫn file.
        `engine`: 'auto' | 'pymupdf' | 'latex'
        `export_mode`: 'form_and_summary' | 'form_only' | 'summary_only'
        """
        PDF_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        canonical = form_registry_service.resolve_form_id(form_id)
        mode = (export_mode or "form_and_summary").strip().lower()
        if not filename:
            filename = f"benh_an_{canonical}_{int(time.time())}.pdf"

        resolved_engine = (engine or os.getenv("PDF_ENGINE", "auto")).lower().strip()
        pdf_bytes: Optional[bytes] = None

        if mode != "summary_only" and (
            resolved_engine == "latex"
            or (resolved_engine == "auto" and os.getenv("PDF_ENGINE", "").lower().strip() == "latex" and find_latex_compiler())
        ):
            try:
                tex_src = self.build_latex(canonical, data)
                pdf_bytes = compile_latex_to_pdf_bytes(tex_src, filename_prefix=canonical)
            except Exception:
                if resolved_engine == "latex":
                    raise
            summary = extract_ksoap_summary(data) if mode == "form_and_summary" else None
            if pdf_bytes is not None and summary:
                if not PYMUPDF_AVAILABLE:
                    raise RuntimeError("Cần PyMuPDF để ghép phần K-SOAP vào PDF bệnh án.")
                schema = form_registry_service.resolve_form_schema(canonical)
                summary_pdf = self._render_summary_pdf(schema, data or {}, summary, numbered=False)
                with fitz.open("pdf", pdf_bytes) as form_doc, fitz.open("pdf", summary_pdf) as summary_doc:
                    form_doc.insert_pdf(summary_doc, start_at=0)
                    pdf_bytes = form_doc.tobytes(deflate=True, garbage=3)

        if pdf_bytes is None:
            pdf_bytes = self.render_moh_vector_pdf_bytes(canonical, data or {}, export_mode=mode)

        out_path = PDF_OUTPUT_DIR / filename
        out_path.write_bytes(pdf_bytes)
        return str(out_path)

    @staticmethod
    def get_pdf_engine_status() -> Dict[str, Any]:
        reg, bold, _ = resolve_unicode_font_files()
        xelatex_path = find_latex_compiler()
        return {
            "default_engine": "pymupdf_vector",
            "pain_record_engine": "latex",
            "ksoap_engine": "latex",
            "pymupdf_available": PYMUPDF_AVAILABLE,
            "vietnamese_font_resolved": bool(reg),
            "font_regular": str(reg) if reg else None,
            "font_bold": str(bold) if bold else None,
            "latex_available": bool(xelatex_path),
            "latex_compiler": xelatex_path,
            "browser_required": False,
        }


moh_form_render_service = MohFormRenderService()
