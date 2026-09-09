import os
import json
from pathlib import Path

source_file = Path("test_pdf_preview/html_renderer.py")
target_file = Path("src/services/form_preview_service.py")

with open(source_file, "r", encoding="utf-8") as f:
    content = f.read()

# Replace ASSETS_DIR logic
old_assets = 'ASSETS_DIR = Path(__file__).resolve().parent / "assets"'
new_assets = '''BASE_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = BASE_DIR / "static" / "assets" / "medical_images"
FALLBACK_ASSETS_DIR = BASE_DIR.parent / "test_pdf_preview" / "assets"'''

content = content.replace(old_assets, new_assets)

# Update get_asset_base64 to search both ASSETS_DIR and FALLBACK_ASSETS_DIR
old_func_top = '''def get_asset_base64(name: str) -> str:
    """Tự động tìm kiếm file ảnh trong thư mục assets và chuyển sang base64 data URI."""
    if not ASSETS_DIR.exists():
        return ""'''

new_func_top = '''def get_asset_base64(name: str) -> str:
    """Tự động tìm kiếm file ảnh trong thư mục assets và chuyển sang base64 data URI."""
    dirs_to_check = [ASSETS_DIR, FALLBACK_ASSETS_DIR]'''

content = content.replace(old_func_top, new_func_top)
content = content.replace('p = ASSETS_DIR / c', '''p = None
        for d in dirs_to_check:
            if d.exists() and (d / c).exists():
                p = d / c
                break
        if p is None:
            continue''')

# Add class FormPreviewService
service_class = '''

class FormPreviewService:
    """Service render Form Preview A4 chuẩn 19 trang Vinmec cho Doctor Portal."""
    def __init__(self):
        self.schema_path = BASE_DIR / "form-template" / "schema_pain_record.json"

    def get_schema(self) -> dict:
        if not self.schema_path.exists():
            return {"meta": {}, "pages": []}
        with open(self.schema_path, "r", encoding="utf-8") as f:
            return json.load(f)

    def render_html(self, filled_data: dict | None = None, selected_page: int | None = None) -> str:
        schema = self.get_schema()
        return render_schema_to_html(schema=schema, filled_data=filled_data, selected_page=selected_page)
'''
content += service_class

with open(target_file, "w", encoding="utf-8") as f:
    f.write(content)

print(f"Successfully wrote {target_file} with size {len(content)} bytes")
