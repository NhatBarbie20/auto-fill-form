"""
Dedicated Test Server for Pain Record PDF Preview & Interactive Studio
Khởi chạy máy chủ thử nghiệm để tương tác điền form, chọn options và xem trước/xuất PDF từ schema_pain_record.json
"""

import json
from pathlib import Path
from typing import Dict, Any, Optional
from fastapi import FastAPI, Query, HTTPException, Body
from fastapi.responses import HTMLResponse, FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import uvicorn

from test_pdf_preview.mock_data import (
    get_mock_data_for_schema,
    get_available_presets,
    get_preset_data,
    PRESETS_MAP
)
from test_pdf_preview.html_renderer import render_schema_to_html
from test_pdf_preview.pdf_generator import PainRecordPdfGenerator

app = FastAPI(title="Vinmec Pain Record PDF Interactive Studio")

BASE_DIR = Path(__file__).resolve().parent.parent
MODULE_DIR = Path(__file__).resolve().parent
SCHEMA_PATH = BASE_DIR / "src" / "form-template" / "schema_pain_record.json"
TEMPLATES_DIR = MODULE_DIR / "templates"
STUDIO_HTML_PATH = TEMPLATES_DIR / "interactive_studio.html"
STATIC_DIR = BASE_DIR / "src" / "static"

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


def load_schema() -> Dict[str, Any]:
    if not SCHEMA_PATH.exists():
        raise FileNotFoundError(f"Không tìm thấy file schema tại: {SCHEMA_PATH}")
    with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


class PreviewPayload(BaseModel):
    filled_data: Dict[str, Any] = {}
    page: int = 0


class GeneratePdfPayload(BaseModel):
    filled_data: Dict[str, Any] = {}
    filename: Optional[str] = "benh_an_dau_preview.pdf"


@app.get("/", response_class=HTMLResponse)
async def interactive_studio_home():
    """Giao diện Interactive Studio chính: Split-Screen Form Editor + Live A4 Preview."""
    if not STUDIO_HTML_PATH.exists():
        raise HTTPException(status_code=404, detail="Không tìm thấy file template interactive_studio.html")
    with open(STUDIO_HTML_PATH, "r", encoding="utf-8") as f:
        return HTMLResponse(content=f.read())


@app.get("/api/presets")
async def list_presets_endpoint():
    """Trả về danh sách tóm tắt các preset có sẵn."""
    return JSONResponse(content=get_available_presets())


@app.get("/api/presets/{preset_id}")
async def get_preset_endpoint(preset_id: str):
    """Lấy dữ liệu chi tiết của 1 preset."""
    if preset_id not in PRESETS_MAP:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy preset: {preset_id}")
    return JSONResponse(content=get_preset_data(preset_id))


@app.get("/api/schema")
async def get_schema_endpoint():
    """Trả về schema_pain_record.json gốc."""
    return JSONResponse(content=load_schema())


@app.get("/api/image/{image_name}")
async def get_image_asset_endpoint(image_name: str):
    """Cung cấp ảnh y khoa cho Form Editor."""
    for candidate in [
        BASE_DIR / "src" / "static" / "assets" / "medical_images" / f"{image_name}.png.png",
        BASE_DIR / "src" / "static" / "assets" / "medical_images" / f"{image_name}.png",
        BASE_DIR / "src" / "static" / "assets" / "medical_images" / f"{image_name}",
        MODULE_DIR / "assets" / f"{image_name}.png.png",
        MODULE_DIR / "assets" / f"{image_name}.png",
        MODULE_DIR / "assets" / f"{image_name}",
        BASE_DIR / "src" / "static" / f"{image_name}.jpg",
    ]:
        if candidate.exists():
            return FileResponse(path=str(candidate), media_type="image/png")
    raise HTTPException(status_code=404, detail=f"Không tìm thấy ảnh: {image_name}")


@app.post("/api/preview", response_class=HTMLResponse)
async def api_preview_endpoint(payload: PreviewPayload):
    """Render nhanh HTML xem trước dựa trên dữ liệu form đang điền từ client."""
    schema = load_schema()
    selected_page = None if payload.page == 0 else payload.page
    html_content = render_schema_to_html(
        schema=schema,
        filled_data=payload.filled_data,
        selected_page=selected_page
    )
    return HTMLResponse(content=html_content)


@app.post("/api/generate-pdf")
async def api_generate_pdf_endpoint(payload: GeneratePdfPayload):
    """Sinh file PDF chuẩn bằng PyMuPDF từ dữ liệu form đang điền và trả về file download."""
    schema = load_schema()
    filename = payload.filename or "benh_an_dau_vinmec_19trang.pdf"
    if not filename.endswith(".pdf"):
        filename += ".pdf"

    generator = PainRecordPdfGenerator(output_dir=str(MODULE_DIR / "outputs"))
    pdf_path = generator.generate_pdf(schema, payload.filled_data, filename=filename)

    return FileResponse(
        path=pdf_path,
        filename=filename,
        media_type="application/pdf"
    )


@app.get("/preview-standalone", response_class=HTMLResponse)
async def preview_standalone_page(
    page: int = Query(default=0, description="Chọn số trang cần xem (0 = tất cả 19 trang)"),
    mode: str = Query(default="filled", description="'filled' hoặc 'blank'"),
    data: Optional[str] = Query(default=None, description="Dữ liệu JSON string đã mã hóa URI")
):
    """Xem trực tiếp bản A4 độc lập (cho in ấn hoặc mở tab mới)."""
    schema = load_schema()
    
    if data:
        try:
            filled_data = json.loads(data)
        except Exception:
            filled_data = get_mock_data_for_schema(schema)
    elif mode == "filled":
        filled_data = get_mock_data_for_schema(schema)
    else:
        filled_data = {}

    selected = None if page == 0 else page
    html_content = render_schema_to_html(schema, filled_data=filled_data, selected_page=selected)
    return HTMLResponse(content=html_content)


@app.get("/download-pdf")
async def download_pdf_default():
    """Endpoint tải nhanh PDF mẫu mặc định."""
    schema = load_schema()
    filled_data = get_mock_data_for_schema(schema)
    
    generator = PainRecordPdfGenerator(output_dir=str(MODULE_DIR / "outputs"))
    pdf_path = generator.generate_pdf(schema, filled_data, filename="benh_an_dau_vinmec_19trang.pdf")
    
    return FileResponse(
        path=pdf_path,
        filename="benh_an_dau_vinmec_19trang.pdf",
        media_type="application/pdf"
    )


if __name__ == "__main__":
    print("🚀 Đang khởi chạy Vinmec Pain Record Studio tại: http://localhost:8088")
    uvicorn.run("test_pdf_preview.server:app", host="127.0.0.1", port=8088, reload=True)
