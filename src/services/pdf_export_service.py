"""
Direct PDF Generator sử dụng PyMuPDF (fitz)
Tạo trực tiếp file .PDF chất lượng cao từ schema_pain_record.json cho Doctor Portal.

Khi form_data có khóa "ksoap_summary", một trang TỔNG HỢP K-SOAP được chèn làm Trang 2
(các trang biểu mẫu phía sau lùi một số, tổng số trang 19 → 20).
"""

import json
import os
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple

try:
    import fitz  # PyMuPDF
    PYMUPDF_AVAILABLE = True
except ImportError:
    PYMUPDF_AVAILABLE = False


KSOAP_KEY = "ksoap_summary"

# Kích thước chuẩn A4 (595.28 x 841.89 points)
PAGE_WIDTH = 595.3
PAGE_HEIGHT = 841.9
MARGIN_X = 40
MARGIN_Y = 40

NAVY = (0.12, 0.23, 0.54)
TEXT = (0.13, 0.13, 0.13)
MUTED = (0.42, 0.45, 0.5)

# (nhãn hiển thị, màu chữ/viền, màu nền) cho 5 nhóm từ khóa K-SOAP
KEYWORD_GROUPS = [
    ("present", "ĐANG CÓ", (0.72, 0.11, 0.11), (0.99, 0.92, 0.92)),
    ("absent", "PHỦ NHẬN", (0.33, 0.37, 0.42), (0.94, 0.95, 0.96)),
    ("past", "ĐÃ TỪNG", (0.11, 0.31, 0.68), (0.91, 0.95, 1.0)),
    ("family", "GIA ĐÌNH", (0.43, 0.2, 0.62), (0.96, 0.92, 0.99)),
    ("unknown", "CHƯA RÕ", (0.62, 0.38, 0.02), (1.0, 0.96, 0.86)),
]


def _resolve_unicode_fonts() -> Tuple[Optional[str], Optional[str]]:
    """
    Tìm cặp font TrueType (thường, đậm) hiển thị được tiếng Việt.
    Font Helvetica dựng sẵn của PDF không có các ký tự có dấu tiếng Việt.
    Thứ tự: biến môi trường PDF_FONT_REGULAR / PDF_FONT_BOLD → thư mục fonts của dự án → font hệ thống.
    """
    base_dir = Path(__file__).resolve().parent.parent.parent
    project_fonts = base_dir / "src" / "static" / "assets" / "fonts"
    win_fonts = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"

    candidates: List[Tuple[Any, Any]] = [
        (os.getenv("PDF_FONT_REGULAR"), os.getenv("PDF_FONT_BOLD")),
        (project_fonts / "NotoSans-Regular.ttf", project_fonts / "NotoSans-Bold.ttf"),
        (project_fonts / "DejaVuSans.ttf", project_fonts / "DejaVuSans-Bold.ttf"),
        (win_fonts / "arial.ttf", win_fonts / "arialbd.ttf"),
        (win_fonts / "tahoma.ttf", win_fonts / "tahomabd.ttf"),
        ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        ("/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf", "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf"),
        ("/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"),
        ("/System/Library/Fonts/Supplemental/Arial.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
        ("/Library/Fonts/Arial.ttf", "/Library/Fonts/Arial Bold.ttf"),
    ]
    for regular, bold in candidates:
        if regular and Path(str(regular)).is_file():
            bold_path = str(bold) if bold and Path(str(bold)).is_file() else str(regular)
            return str(regular), bold_path
    return None, None


class _Fonts:
    """Gói tên font đã nhúng + đối tượng đo độ rộng chữ."""

    def __init__(self):
        self.regular_path, self.bold_path = _resolve_unicode_fonts()
        if self.regular_path:
            self.regular, self.bold = "vn", "vnb"
            self.measure_regular = fitz.Font(fontfile=self.regular_path)
            self.measure_bold = fitz.Font(fontfile=self.bold_path)
        else:
            # Không tìm thấy font Unicode → dùng Helvetica dựng sẵn (dấu tiếng Việt sẽ hiển thị sai)
            self.regular, self.bold = "helv", "hebo"
            self.measure_regular = fitz.Font("helv")
            self.measure_bold = fitz.Font("hebo")

    def attach(self, page) -> None:
        if self.regular_path:
            page.insert_font(fontname=self.regular, fontfile=self.regular_path)
            page.insert_font(fontname=self.bold, fontfile=self.bold_path)

    def width(self, text: str, size: float, bold: bool = False) -> float:
        return (self.measure_bold if bold else self.measure_regular).text_length(text, fontsize=size)

    def wrap(self, text: str, size: float, max_width: float, bold: bool = False) -> List[str]:
        """Ngắt dòng theo từ sao cho mỗi dòng không vượt max_width."""
        lines: List[str] = []
        for paragraph in str(text).replace("\r", "").split("\n"):
            current = ""
            for word in paragraph.split():
                trial = f"{current} {word}".strip()
                if current and self.width(trial, size, bold) > max_width:
                    lines.append(current)
                    current = word
                else:
                    current = trial
            lines.append(current)
        return [ln for ln in lines if ln] or [""]


class _KsoapLayout:
    """
    Dàn trang K-SOAP. Chạy được ở chế độ đo (page=None) để thử cỡ chữ trước khi vẽ thật,
    nhờ đó nội dung luôn được thu vừa một trang A4.
    """

    def __init__(self, fonts: _Fonts, page, scale: float, top: float, bottom: float):
        self.f = fonts
        self.page = page
        self.s = scale
        self.y = top
        self.bottom = bottom
        self.left = MARGIN_X
        self.right = PAGE_WIDTH - MARGIN_X
        self.truncated = False

    # ── primitives ────────────────────────────────────────────────────────────
    def _fits(self, height: float) -> bool:
        return self.y + height <= self.bottom

    def _text(self, x: float, y: float, text: str, size: float, bold: bool = False, color=TEXT) -> None:
        if self.page is not None and self.y <= self.bottom:
            self.page.insert_text(fitz.Point(x, y), text, fontsize=size, fontname=self.f.bold if bold else self.f.regular, color=color)

    def gap(self, h: float) -> None:
        self.y += h * self.s

    def section_bar(self, title: str) -> None:
        h = 15 * self.s
        size = 9.5 * self.s
        self.gap(5)
        if self.page is not None and self._fits(h):
            # Đề mục đánh số La Mã, chữ đậm, không tô nền
            self._text(self.left + 2, self.y + h - 5 * self.s, title, size + 0.6 * self.s, True, NAVY)
        elif not self._fits(h):
            self.truncated = True
        self.y += h + 2 * self.s

    def time_band(self, label: str) -> None:
        """Dải phụ đánh dấu QUÁ KHỨ / HIỆN TẠI bên trong mục S."""
        size = 7.5 * self.s
        h = 11 * self.s
        if self.page is not None and self._fits(h):
            w = self.f.width(label, size, True) + 10
            self.page.draw_rect(fitz.Rect(self.left, self.y, self.left + w, self.y + h), color=(0.8, 0.85, 0.93), fill=(0.93, 0.95, 0.98), width=0.5)
            self._text(self.left + 5, self.y + h - 3.2 * self.s, label, size, True, NAVY)
            self.page.draw_line(fitz.Point(self.left + w, self.y + h / 2), fitz.Point(self.right, self.y + h / 2), color=(0.85, 0.88, 0.93), width=0.5)
        self.y += h + 4 * self.s

    def paragraph(self, text: str, x: Optional[float] = None, size: float = 8.8, bold: bool = False, color=TEXT) -> None:
        x = self.left + 4 if x is None else x
        size *= self.s
        line_h = size * 1.33
        for line in self.f.wrap(text, size, self.right - x - 2, bold):
            if not self._fits(line_h):
                self.truncated = True
                return
            self._text(x, self.y + size, line, size, bold, color)
            self.y += line_h

    def labeled(self, label: str, text: str, label_w: float = 92) -> None:
        """Một dòng 'Nhãn: nội dung' — nhãn đậm bên trái, nội dung ngắt dòng bên phải."""
        if not text:
            return
        size = 8.8 * self.s
        line_h = size * 1.33
        x_val = self.left + 4 + label_w * self.s
        lines = self.f.wrap(text, size, self.right - x_val - 2)
        for i, line in enumerate(lines):
            if not self._fits(line_h):
                self.truncated = True
                return
            if i == 0:
                self._text(self.left + 4, self.y + size, label, size, True, NAVY)
            self._text(x_val, self.y + size, line, size)
            self.y += line_h
        self.y += 2.2 * self.s

    def chips(self, label: str, items: List[str], fg, bg) -> None:
        """Một hàng từ khóa: nhãn nhóm + các thẻ từ khóa tự xuống dòng."""
        if not items:
            return
        size = 8 * self.s
        chip_h = 12.5 * self.s
        row_h = chip_h + 3.5 * self.s
        label_w = 62 * self.s
        x0 = self.left + 4 + label_w
        if not self._fits(row_h):
            self.truncated = True
            return
        self._text(self.left + 4, self.y + chip_h - 3.6 * self.s, label, 7.6 * self.s, True, fg)
        x = x0
        for item in items:
            w = self.f.width(item, size) + 9
            if x + w > self.right and x > x0:
                x = x0
                self.y += row_h
                if not self._fits(row_h):
                    self.truncated = True
                    return
            if self.page is not None:
                self.page.draw_rect(fitz.Rect(x, self.y, min(x + w, self.right), self.y + chip_h), color=fg, fill=bg, width=0.5, radius=0.25)
            self._text(x + 4.5, self.y + chip_h - 3.7 * self.s, item, size, False, fg)
            x += w + 4
        self.y += row_h + 1.5 * self.s

    def timeline(self, rows: List[Dict[str, str]]) -> None:
        size = 8.8 * self.s
        line_h = size * 1.33
        when_w = 86 * self.s
        x_dot = self.left + 9
        x_when = self.left + 17
        x_event = x_when + when_w
        for idx, row in enumerate(rows):
            when_lines = self.f.wrap(row.get("when") or "—", size, when_w - 6, True)
            event_lines = self.f.wrap(row.get("event", ""), size, self.right - x_event - 2)
            n = max(len(when_lines), len(event_lines))
            if not self._fits(n * line_h):
                self.truncated = True
                return
            y_top = self.y
            if self.page is not None:
                self.page.draw_circle(fitz.Point(x_dot, y_top + size * 0.62), 2.1 * self.s, color=NAVY, fill=NAVY)
                if idx < len(rows) - 1:
                    self.page.draw_line(fitz.Point(x_dot, y_top + size * 0.62), fitz.Point(x_dot, y_top + n * line_h + 2.5 * self.s + size * 0.62), color=(0.7, 0.76, 0.88), width=0.7)
            for i in range(n):
                if i < len(when_lines):
                    self._text(x_when, self.y + size, when_lines[i], size, True, NAVY)
                if i < len(event_lines):
                    self._text(x_event, self.y + size, event_lines[i], size)
                self.y += line_h
            self.y += 2.5 * self.s

    def plan_steps(self, steps: List[Dict[str, str]]) -> None:
        size = 8.8 * self.s
        line_h = size * 1.33
        x_text = self.left + 20
        for idx, step in enumerate(steps, start=1):
            lines = self.f.wrap(step.get("step", ""), size, self.right - x_text - 2)
            cond = (step.get("condition") or "").strip()
            cond_lines = self.f.wrap(f"Điều kiện: {cond}", size * 0.93, self.right - x_text - 2) if cond else []
            if not self._fits((len(lines) + len(cond_lines)) * line_h):
                self.truncated = True
                return
            self._text(self.left + 6, self.y + size, f"{idx}.", size, True, NAVY)
            for line in lines:
                self._text(x_text, self.y + size, line, size)
                self.y += line_h
            for line in cond_lines:
                self._text(x_text, self.y + size * 0.93, line, size * 0.93, False, (0.62, 0.38, 0.02))
                self.y += line_h * 0.95
            self.y += 2.5 * self.s


class PdfExportService:
    def __init__(self, output_dir: str = "outputs/pdf"):
        self.base_dir = Path(__file__).resolve().parent.parent.parent
        self.output_dir = self.base_dir / output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.schema_path = self.base_dir / "src" / "form-template" / "schema_pain_record.json"

    def get_schema(self) -> Dict[str, Any]:
        if not self.schema_path.exists():
            return {"meta": {}, "pages": []}
        with open(self.schema_path, "r", encoding="utf-8") as f:
            return json.load(f)

    # ── Thành phần dùng chung cho mọi trang ───────────────────────────────────
    @staticmethod
    def _draw_header(page, fonts: "_Fonts", form_code: str, page_no: int, total: int) -> None:
        page.draw_rect(fitz.Rect(MARGIN_X, MARGIN_Y, PAGE_WIDTH - MARGIN_X, MARGIN_Y + 45), color=NAVY, fill=(0.95, 0.97, 1.0), width=1)
        page.insert_text(fitz.Point(MARGIN_X + 10, MARGIN_Y + 18), "BỆNH VIỆN ĐA KHOA QUỐC TẾ VINMEC", fontsize=11, fontname=fonts.bold, color=NAVY)
        page.insert_text(fitz.Point(MARGIN_X + 10, MARGIN_Y + 30), "TRUNG TÂM QUẢN LÝ VÀ ĐIỀU TRỊ ĐAU CHUYÊN SÂU", fontsize=8.5, fontname=fonts.regular, color=(0.28, 0.35, 0.44))
        page.insert_text(fitz.Point(MARGIN_X + 10, MARGIN_Y + 40), "Địa chỉ: 458 Minh Khai, Hà Nội | Hotline: 1900 232389", fontsize=7.5, fontname=fonts.regular, color=(0.4, 0.45, 0.5))
        page.insert_text(fitz.Point(PAGE_WIDTH - MARGIN_X - 120, MARGIN_Y + 18), f"Mã form: {form_code}", fontsize=8.5, fontname=fonts.regular, color=NAVY)
        page.insert_text(fitz.Point(PAGE_WIDTH - MARGIN_X - 120, MARGIN_Y + 32), f"Trang: {page_no} / {total}", fontsize=8.5, fontname=fonts.regular, color=(0.3, 0.3, 0.3))

    @staticmethod
    def _draw_title_bar(page, fonts: "_Fonts", text: str) -> float:
        title_top = MARGIN_Y + 55
        page.draw_rect(fitz.Rect(MARGIN_X, title_top, PAGE_WIDTH - MARGIN_X, title_top + 26), color=NAVY, fill=NAVY)
        page.insert_text(fitz.Point(MARGIN_X + 15, title_top + 16), text, fontsize=10, fontname=fonts.bold, color=(1, 1, 1))
        return title_top

    @staticmethod
    def _draw_footer(page, fonts: "_Fonts", page_no: int, total: int) -> None:
        footer_y = PAGE_HEIGHT - MARGIN_Y
        page.draw_line(fitz.Point(MARGIN_X, footer_y - 12), fitz.Point(PAGE_WIDTH - MARGIN_X, footer_y - 12), color=(0.8, 0.8, 0.8), width=0.8)
        page.insert_text(fitz.Point(MARGIN_X, footer_y), "Bệnh viện Đa khoa Quốc tế Vinmec - Hồ sơ bệnh án bảo mật y tế", fontsize=7.5, fontname=fonts.regular, color=(0.5, 0.5, 0.5))
        page.insert_text(fitz.Point(PAGE_WIDTH - MARGIN_X - 100, footer_y), f"Trang {page_no} / {total}", fontsize=7.5, fontname=fonts.regular, color=(0.5, 0.5, 0.5))

    # ── Trang 2: TỔNG HỢP K-SOAP ──────────────────────────────────────────────
    @staticmethod
    def extract_ksoap(filled_data: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        """Lấy bản tổng hợp K-SOAP hợp lệ từ form_data (chấp nhận cả dạng chuỗi JSON)."""
        summary = (filled_data or {}).get(KSOAP_KEY)
        if isinstance(summary, str):
            try:
                summary = json.loads(summary)
            except Exception:
                return None
        if not isinstance(summary, dict):
            return None
        has_content = (
            any((summary.get("keywords") or {}).values())
            or any(v for v in (summary.get("subjective") or {}).values())
            or summary.get("objective")
            or any((summary.get("assessment") or {}).values())
            or summary.get("plan")
        )
        return summary if has_content else None

    def _compose_ksoap(self, layout: "_KsoapLayout", summary: Dict[str, Any], patient_line: str) -> None:
        kw = summary.get("keywords") or {}
        subj = summary.get("subjective") or {}
        assess = summary.get("assessment") or {}

        if patient_line:
            layout.paragraph(patient_line, size=8.6, color=MUTED)
            layout.gap(2)

        # K — Từ khóa
        layout.section_bar("I. Triệu chứng & bệnh")
        any_kw = False
        for key, label, fg, bg in KEYWORD_GROUPS:
            items = [str(x) for x in (kw.get(key) or []) if str(x).strip()]
            if items:
                any_kw = True
                layout.chips(label, items, fg, bg)
        if not any_kw:
            layout.paragraph("Chưa trích được từ khóa.", color=MUTED)

        # S — Chủ quan
        layout.section_bar("II. Lời kể của người bệnh")
        layout.labeled("Lý do khám:", subj.get("chief_complaint", ""))
        timeline = [r for r in (subj.get("timeline") or []) if isinstance(r, dict) and r.get("event")]
        if timeline or subj.get("past_history"):
            layout.time_band("Quá khứ")
            layout.timeline(timeline)
            layout.labeled("Tiền sử khác:", subj.get("past_history", ""))
        if subj.get("current_status") or subj.get("current_medications") or subj.get("life_impact"):
            layout.time_band("Hiện tại")
            layout.labeled("Tình trạng đau:", subj.get("current_status", ""))
            layout.labeled("Thuốc đang dùng:", subj.get("current_medications", ""))
            layout.labeled("Ảnh hưởng sống:", subj.get("life_impact", ""))

        # O — Khách quan
        layout.section_bar("III. Thăm khám & cận lâm sàng")
        layout.paragraph(summary.get("objective") or "Chưa ghi nhận dữ kiện thăm khám khách quan trong buổi khám.",
                         color=TEXT if summary.get("objective") else MUTED)

        # A — Đánh giá
        layout.section_bar("IV. Nhận định của bác sĩ")
        if any(assess.get(k) for k in ("diagnosis", "reasoning", "ruled_out")):
            layout.labeled("Chẩn đoán:", assess.get("diagnosis", ""))
            layout.labeled("Căn cứ:", assess.get("reasoning", ""))
            layout.labeled("Đã loại trừ:", assess.get("ruled_out", ""))
        else:
            layout.paragraph("Chưa ghi nhận nhận định của bác sĩ.", color=MUTED)

        # P — Kế hoạch
        layout.section_bar("V. Kế hoạch")
        steps = [p for p in (summary.get("plan") or []) if isinstance(p, dict) and p.get("step")]
        if steps:
            layout.plan_steps(steps)
        else:
            layout.paragraph("Chưa ghi nhận kế hoạch điều trị.", color=MUTED)

    def _draw_ksoap_page(self, doc, fonts: "_Fonts", summary: Dict[str, Any], filled_data: Dict[str, Any],
                         form_code: str, page_no: int, total: int) -> None:
        page = doc.new_page(width=PAGE_WIDTH, height=PAGE_HEIGHT)
        fonts.attach(page)
        self._draw_header(page, fonts, form_code, page_no, total)
        title_top = self._draw_title_bar(page, fonts, f"{page_no}. TÓM TẮT")

        def _fv(key: str) -> str:
            val = filled_data.get(key, filled_data.get(f"inp_{key}", ""))
            return str(val).strip() if val not in (None, False) else ""

        parts = []
        if _fv("patient_name"):
            parts.append(f"Người bệnh: {_fv('patient_name')}")
        if _fv("pid"):
            parts.append(f"PID: {_fv('pid')}")
        if _fv("age"):
            parts.append(f"{_fv('age')} tuổi")
        elif _fv("dob"):
            parts.append(f"Sinh: {_fv('dob')}")
        if _fv("gender"):
            parts.append(_fv("gender"))
        patient_line = "   •   ".join(parts)

        top = title_top + 34
        note_h = 22
        bottom = PAGE_HEIGHT - MARGIN_Y - 14 - note_h

        # Thử cỡ chữ từ lớn tới nhỏ ở chế độ đo; lấy cỡ lớn nhất mà nội dung vừa một trang
        chosen = 0.72
        for scale in (1.0, 0.94, 0.88, 0.82, 0.77, 0.72):
            probe = _KsoapLayout(fonts, None, scale, top, bottom)
            self._compose_ksoap(probe, summary, patient_line)
            if not probe.truncated:
                chosen = scale
                break

        layout = _KsoapLayout(fonts, page, chosen, top, bottom)
        if not summary:
            # Chưa có bản tổng hợp → in trang chờ, giữ nguyên vị trí Trang 2
            if patient_line:
                layout.paragraph(patient_line, size=8.6, color=MUTED)
            layout.gap(26)
            layout.paragraph("Chưa có tóm tắt.", size=10, color=MUTED)
            self._draw_footer(page, fonts, page_no, total)
            return
        self._compose_ksoap(layout, summary, patient_line)

        # Ghi chú nguồn gốc ở cuối trang
        generated = str(summary.get("generated_at", "")).replace("T", " ")
        note = "Trang tổng hợp do AI sinh từ hội thoại và bệnh án, chưa thay thế nhận định của bác sĩ — cần rà soát trước khi sử dụng."
        if layout.truncated:
            note = "(Nội dung đã được rút gọn cho vừa một trang.) " + note
        y_note = PAGE_HEIGHT - MARGIN_Y - 14 - note_h + 9
        for i, line in enumerate(fonts.wrap(note + (f" Sinh lúc: {generated}." if generated else ""), 7, PAGE_WIDTH - 2 * MARGIN_X)[:2]):
            page.insert_text(fitz.Point(MARGIN_X, y_note + i * 9), line, fontsize=7, fontname=fonts.regular, color=MUTED)

        self._draw_footer(page, fonts, page_no, total)

    # ── Sinh PDF ──────────────────────────────────────────────────────────────
    def generate_pdf(self, filled_data: Dict[str, Any], filename: str = "benh_an_dau_vinmec.pdf") -> str:
        """Tạo file PDF thực tế và lưu vào thư mục outputs/pdf."""
        if not PYMUPDF_AVAILABLE:
            raise RuntimeError("PyMuPDF (fitz) chưa được cài đặt. Hãy chạy: pip install pymupdf")

        filled_data = filled_data or {}
        schema = self.get_schema()
        output_path = self.output_dir / filename
        doc = fitz.open()
        fonts = _Fonts()

        meta = schema.get("meta", {})
        pages = schema.get("pages", [])

        ksoap = self.extract_ksoap(filled_data)
        base_total = int(meta.get("total_pages", 19) or 19)
        total_pages = base_total + 1  # Trang 2 luôn dành cho tổng hợp K-SOAP (chưa có thì in trang chờ)
        ksoap_drawn = False

        for page_data in pages:
            pnum = page_data.get("page_number", 1)
            # Trang K-SOAP chiếm vị trí Trang 2 → các trang biểu mẫu từ 2 trở đi lùi một số
            display_num = pnum + 1 if (isinstance(pnum, int) and pnum >= 2) else pnum
            ptitle_vi = page_data.get("page_title_vi", "BỆNH ÁN ĐAU")
            pcode = page_data.get("form_code", meta.get("form_code", "VM - BS - V1 - 012"))

            if not ksoap_drawn and isinstance(pnum, int) and pnum >= 2:
                self._draw_ksoap_page(doc, fonts, ksoap or {}, filled_data, meta.get("form_code", "VM - BS - V1 - 012"), 2, total_pages)
                ksoap_drawn = True

            page = doc.new_page(width=PAGE_WIDTH, height=PAGE_HEIGHT)
            fonts.attach(page)
            F = fonts.regular

            # --- 1. HEADER BỆNH VIỆN + 2. TIÊU ĐỀ TRANG ---
            self._draw_header(page, fonts, pcode, display_num, total_pages)
            title_top = self._draw_title_bar(page, fonts, f"{display_num}. {ptitle_vi.upper()}")

            # --- 3. CÁC SECTION VÀ TRƯỜNG DỮ LIỆU ---
            curr_y = title_top + 38
            for sec in page_data.get("sections", []):
                stitle_vi = sec.get("section_title_vi", "")
                stitle_en = sec.get("section_title_en", "")

                # Section title bar
                if stitle_vi:
                    page.draw_rect(fitz.Rect(MARGIN_X, curr_y, PAGE_WIDTH - MARGIN_X, curr_y + 18), color=(0.8, 0.85, 0.9), fill=(0.93, 0.95, 0.98))
                    page.insert_text(fitz.Point(MARGIN_X + 8, curr_y + 13), f"• {stitle_vi} ({stitle_en})", fontsize=8.5, fontname=F, color=NAVY)
                    curr_y += 24

                # Fields
                fields = sec.get("fields", [])
                for i in range(0, len(fields), 2):
                    f1 = fields[i]
                    f2 = fields[i+1] if i+1 < len(fields) else None

                    # Cột trái
                    f1_id = f1.get("id", "")
                    f1_val = str(filled_data.get(f1_id, filled_data.get(f"inp_{f1_id}", f1.get("value", ""))))
                    f1_label = f1.get("label_vi", "")

                    page.insert_text(fitz.Point(MARGIN_X + 10, curr_y), f"{f1_label}:", fontsize=8, fontname=F, color=(0.2, 0.2, 0.2))
                    page.insert_text(fitz.Point(MARGIN_X + 120, curr_y), f1_val or "...", fontsize=8, fontname=F, color=(0.1, 0.2, 0.5))
                    page.draw_line(fitz.Point(MARGIN_X + 120, curr_y + 2), fitz.Point(MARGIN_X + 240, curr_y + 2), color=(0.8, 0.8, 0.8), width=0.5)

                    # Cột phải
                    if f2:
                        f2_id = f2.get("id", "")
                        f2_val = str(filled_data.get(f2_id, filled_data.get(f"inp_{f2_id}", f2.get("value", ""))))
                        f2_label = f2.get("label_vi", "")

                        page.insert_text(fitz.Point(MARGIN_X + 260, curr_y), f"{f2_label}:", fontsize=8, fontname=F, color=(0.2, 0.2, 0.2))
                        page.insert_text(fitz.Point(MARGIN_X + 370, curr_y), f2_val or "...", fontsize=8, fontname=F, color=(0.1, 0.2, 0.5))
                        page.draw_line(fitz.Point(MARGIN_X + 370, curr_y + 2), fitz.Point(PAGE_WIDTH - MARGIN_X - 10, curr_y + 2), color=(0.8, 0.8, 0.8), width=0.5)

                    curr_y += 16
                    if curr_y > PAGE_HEIGHT - 80:
                        break

                # Checkboxes & Options
                options = sec.get("options", sec.get("onset_types", sec.get("factors", [])))
                if options:
                    col_w = (PAGE_WIDTH - 2 * MARGIN_X) / 3
                    for idx, opt in enumerate(options):
                        col_idx = idx % 3
                        if col_idx == 0 and idx > 0:
                            curr_y += 15
                        if curr_y > PAGE_HEIGHT - 80:
                            break

                        opt_id = opt.get("id", "")
                        opt_checked = filled_data.get(opt_id, opt.get("checked", False))
                        box_x = MARGIN_X + 10 + col_idx * col_w

                        # Vẽ ô checkbox
                        page.draw_rect(fitz.Rect(box_x, curr_y - 7, box_x + 9, curr_y + 2), color=(0.4, 0.4, 0.4), width=1)
                        if opt_checked:
                            page.insert_text(fitz.Point(box_x + 1.5, curr_y), "X", fontsize=8, fontname=F, color=NAVY)

                        opt_label = opt.get("label_vi", "")[:25]
                        page.insert_text(fitz.Point(box_x + 14, curr_y), opt_label, fontsize=7.5, fontname=F, color=(0.2, 0.2, 0.2))

                    curr_y += 20

                curr_y += 8
                if curr_y > PAGE_HEIGHT - 90:
                    break

            # --- 4. FOOTER ---
            self._draw_footer(page, fonts, display_num, total_pages)

        # Schema chỉ có 1 trang (hoặc rỗng) nhưng vẫn có K-SOAP → thêm vào cuối
        if not ksoap_drawn:
            self._draw_ksoap_page(doc, fonts, ksoap or {}, filled_data, meta.get("form_code", "VM - BS - V1 - 012"), 2, total_pages)

        doc.save(str(output_path), garbage=3, deflate=True)
        doc.close()
        return str(output_path)
