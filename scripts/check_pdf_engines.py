"""
Kiểm tra trạng thái các engine xuất PDF Server-Side (KHÔNG dùng trình duyệt)
và in hướng dẫn cài đặt chi tiết cho máy mới.

Chạy: python scripts/check_pdf_engines.py
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.services.moh_form_render_service import moh_form_render_service  # noqa: E402


def main() -> int:
    status = moh_form_render_service.get_pdf_engine_status()
    print("=== MediAI Server-Side PDF Engine Diagnostics (Zero-Browser) ===")
    print(f"  Default engine        : {status['default_engine']}")
    print(f"  PyMuPDF (fitz)        : {'OK' if status['pymupdf_available'] else 'MISSING'}")
    print(f"  Vietnamese TTF Font   : {'OK' if status['vietnamese_font_resolved'] else 'MISSING'}")
    if status["font_regular"]:
        print(f"    - Regular           : {status['font_regular']}")
    if status["font_bold"]:
        print(f"    - Bold              : {status['font_bold']}")
    print(f"  LaTeX (xelatex opt.)  : {'OK (' + str(status['latex_compiler']) + ')' if status['latex_available'] else 'Not installed (optional)'}")
    print(f"  Browser required      : {status['browser_required']}")

    if not status["pymupdf_available"]:
        print("\n[ACTION REQUIRED] Cài đặt PyMuPDF bằng: pip install -r requirements.txt (hoặc pip install pymupdf)")
        return 1

    if not status["vietnamese_font_resolved"]:
        print("\n[WARNING] Chưa tìm thấy font TrueType tiếng Việt:")
        print("  - Linux/Ubuntu/Docker: sudo apt-get install -y fonts-dejavu-core fonts-noto")
        print("  - Hoặc đặt PDF_FONT_REGULAR và PDF_FONT_BOLD trong file .env")

    if not status["latex_available"]:
        print("\n[INFO] Nếu muốn dùng engine LaTeX tùy chọn (PDF_ENGINE=latex):")
        print("  - Windows: winget install MiKTeX.MiKTeX")
        print("  - Ubuntu/Debian: sudo apt-get install -y texlive-xetex texlive-lang-other")

    return 0


if __name__ == "__main__":
    sys.exit(main())
