import json
import os
from pathlib import Path
from typing import Dict, Any, Optional
from fastapi import APIRouter, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import HTMLResponse, FileResponse
from pydantic import BaseModel, Field

from src.services.pain_record_llm import PainRecordLLMService
from src.services.form_preview_service import FormPreviewService
from src.services.pdf_export_service import PdfExportService

router = APIRouter(prefix="/api/pain-record", tags=["Pain Record 19-Page Form"])

llm_service = PainRecordLLMService()
preview_service = FormPreviewService()
pdf_service = PdfExportService()

class ExtractRequest(BaseModel):
    message: str
    current_form_data: Optional[Dict[str, Any]] = None
    custom_provider: Optional[str] = Field(None, description="Nhà cung cấp LLM (openrouter/google/thinklabs/groq/openai; ưu tiên theo thứ tự này)")
    custom_key: Optional[str] = None

class ExportRequest(BaseModel):
    patient_id: Optional[str] = "BN-2026-089"
    form_data: Dict[str, Any]

class PreviewHtmlRequest(BaseModel):
    form_data: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Dữ liệu các trường đã điền")
    page: Optional[int] = Field(default=0, description="Trang cần xem (0 = tất cả 19 trang, 1-19 = xem trang cụ thể)")

class ExportPdfRequest(BaseModel):
    patient_id: Optional[str] = "BN-2026-089"
    form_data: Optional[Dict[str, Any]] = Field(default_factory=dict)

@router.get("/schema", summary="Lấy Schema 19 Trang Bệnh Án Đau Vinmec")
async def get_pain_record_schema():
    """Đọc file schema 19 trang tiêu chuẩn Vinmec."""
    schema_path = Path(__file__).resolve().parent.parent / "form-template" / "schema_pain_record.json"
    if not schema_path.exists():
        raise HTTPException(status_code=404, detail="Không tìm thấy schema_pain_record.json")
    
    with open(schema_path, "r", encoding="utf-8") as f:
        return json.load(f)

@router.get("/providers", summary="Kiểm tra trạng thái các nhà cung cấp LLM")
async def check_llm_providers():
    """Kiểm tra API Key của Google Gemini, Groq, OpenAI."""
    return llm_service.check_all_providers()

@router.post("/chat", summary="AI Chat Lâm Sàng & Tự Động Điền 19 Trang (Alias)")
@router.post("/extract", summary="AI Trích Xuất Y Khoa & Tự Động Điền 19 Trang")
async def extract_pain_record_fields(req: ExtractRequest):
    """Gửi hội thoại tới LLM hoặc Bộ Quy Tắc Fallback để bóc tách các trường form 19 trang."""
    is_mock = os.getenv("MOCK", "").strip().lower() in ("true", "1", "yes")
    mock_file_rel = os.getenv("MOCK_FILE_PATH", "src/mock/demo_mock_form.json")
    base_dir = Path(__file__).resolve().parent.parent.parent
    mock_file = base_dir / mock_file_rel

    if is_mock and mock_file.exists():
        try:
            with open(mock_file, "r", encoding="utf-8") as mf:
                mock_data = json.load(mf)
            mock_updates = mock_data.get("updates", [])
            return {
                "success": True,
                "updates": mock_updates,
                "validation_warnings": [],
                "validation_stats": {
                    "total_raw": len(mock_updates),
                    "accepted": len(mock_updates),
                    "coerced": 0,
                    "dropped": 0,
                    "cross_field_warnings": 0,
                },
                "message": mock_data.get("message", "✨ [Mock Demo] Đã tự động điền dữ liệu mẫu thành công."),
                "provider": "Mock Demo Extraction"
            }
        except Exception as e:
            pass

    result = await llm_service.extract_and_chat(
        user_message=req.message,
        current_form_data=req.current_form_data,
        custom_provider=req.custom_provider,
        custom_key=req.custom_key,
        reason="AI Chat / Khám Nhanh (POST /api/pain-record/extract)"
    )
    return result


import time
from datetime import datetime

SAMPLE_PROMPTS = [
    {
        "title": "Case 1: Hành chính & Đau dây thần kinh V (Trang 1, 3, 5)",
        "category": "Hành chính & Cơn đau",
        "prompt": "Bệnh nhân tên là Lê Hoàng Nam, 48 tuổi, Nam, SĐT 0912345678, địa chỉ ở Cầu Giấy, Hà Nội. Bác sĩ điều trị là BS. Tuấn. Bệnh nhân bị hội chứng đau dây thần kinh số V bên phải (Trigeminal Neuralgia). Cơn đau nhói như điện giật, thắt lại khi cử động cạo râu và rửa mặt. Điểm đau hiện tại theo thang VAS là 9/10, đau trung bình 4 tuần qua là 8/10."
    },
    {
        "title": "Case 2: Tiền sử bệnh, Dị ứng & Thuốc (Trang 2)",
        "category": "Tiền sử & Thuốc",
        "prompt": "Bệnh nhân có tiền sử dị ứng với kháng sinh Penicillin và Aspirin. Từng phẫu thuật mổ ruột thừa năm 2018 không biến chứng. Đang điều trị bệnh Tăng huyết áp và Đái tháo đường Type 2. Đang dùng thuốc Oxcarbazepine 300mg 2 lần/ngày và Amlodipine 5mg. Không dùng thuốc chống đông máu."
    },
    {
        "title": "Case 3: Thang đánh giá trầm cảm Beck BDI (Trang 10 & 11)",
        "category": "Tâm lý & Beck BDI",
        "prompt": "Đánh giá thang trầm cảm Beck cho bệnh nhân: Bệnh nhân cảm thấy buồn ở mức 2 (luôn buồn không dứt), có cảm giác thất bại ở mức 2 (nhìn lại toàn thấy thất bại), khó khăn khi đưa ra quyết định ở mức 2, cảm thấy ăn không ngon miệng mức 3 (mất hết cảm giác thèm ăn), và dễ mệt mỏi ở mức 2."
    },
    {
        "title": "Case 4: Bảng câu hỏi DN4 & Tiêu chuẩn Budapest CRPS (Trang 8 & 9)",
        "category": "DN4 & Budapest",
        "prompt": "Khám lâm sàng đánh giá thang DN4: Cơn đau có tính chất nóng rát, đau lạnh buốt và cảm giác điện giật, có tê bì châm chích tại vùng tổn thương. Khám thấy có giảm cảm giác châm kim và tăng đau khi cọ xát. Về tiêu chuẩn Budapest: Bệnh nhân có loạn cảm đau (Allodynia), nhiệt độ da hai bên chênh lệch rõ rệt, và có sưng nề bàn tay phải."
    },
    {
        "title": "Case 5: Kế hoạch điều trị can thiệp & Thủ thuật (Trang 16, 17, 18)",
        "category": "Điều trị & Thủ thuật",
        "prompt": "Chẩn đoán căn nguyên là đau dây V do chèn ép mạch máu thần kinh. Chỉ định thủ thuật: Tiêm phong bế hạch Gasser (Gasserian Ganglion Block) bên phải, mã ICD-10 là G50.0. Đã tư vấn đầy đủ lợi ích và nguy cơ cũng như chi phí thủ thuật cho bệnh nhân. Bệnh nhân đồng ý thực hiện vào ngày 25/08/2026."
    }
]

@router.get("/samples", summary="Lấy danh sách các đoạn hội thoại lâm sàng mẫu")
async def get_clinical_sample_prompts():
    """Trả về danh sách 5 case lâm sàng mẫu cho Bệnh Án Đau 19 Trang."""
    return SAMPLE_PROMPTS

@router.post("/export", summary="Xuất Bệnh Án 19 Trang Dạng JSON")
async def export_pain_record_json(req: ExportRequest):
    """Xuất toàn bộ 19 trang theo chuẩn JSON schema quốc tế."""
    out_dir = Path("outputs/json")
    out_dir.mkdir(parents=True, exist_ok=True)
    timestamp = int(time.time())
    filename = f"pain_record_{req.patient_id}_{timestamp}.json"
    filepath = out_dir / filename
    
    export_payload = {
        "schema_version": "MedicalPainRecordSchema/v1",
        "facility": "",
        "clinic": "TRUNG TÂM QUẢN LÝ VÀ ĐIỀU TRỊ ĐAU CHUYÊN SÂU",
        "patient_id": req.patient_id,
        "exported_at": datetime.now().isoformat(),
        "data": req.form_data
    }
    
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(export_payload, f, ensure_ascii=False, indent=2)
        
    return {
        "status": "success",
        "filename": filename,
        "saved_path": str(filepath),
        "data": export_payload
    }

@router.post("/preview-html", response_class=HTMLResponse, summary="Render HTML Preview A4 19 Trang Vinmec")
async def preview_pain_record_html(req: PreviewHtmlRequest):
    """Render HTML Form Preview chuẩn A4 Vinmec với dữ liệu thực tế."""
    selected_page = None if not req.page or req.page == 0 else req.page
    html_content = preview_service.render_html(
        filled_data=req.form_data or {},
        selected_page=selected_page
    )
    return HTMLResponse(content=html_content)

@router.get("/image/{image_name}", summary="Cung cấp ảnh y khoa cho Form")
async def get_medical_image_endpoint(image_name: str):
    """Cung cấp ảnh y khoa phục vụ sơ đồ cơ thể và biểu đồ đau."""
    base_dir = Path(__file__).resolve().parent.parent
    for candidate in [
        base_dir / "static" / "assets" / "medical_images" / f"{image_name}.png.png",
        base_dir / "static" / "assets" / "medical_images" / f"{image_name}.png",
        base_dir / "static" / "assets" / "medical_images" / f"{image_name}",
        base_dir.parent / "test_pdf_preview" / "assets" / f"{image_name}.png.png",
        base_dir.parent / "test_pdf_preview" / "assets" / f"{image_name}.png",
        base_dir.parent / "test_pdf_preview" / "assets" / f"{image_name}",
    ]:
        if candidate.exists():
            return FileResponse(path=str(candidate), media_type="image/png")
    raise HTTPException(status_code=404, detail=f"Không tìm thấy ảnh: {image_name}")

@router.post("/export-pdf", summary="Xuất File PDF 19 Trang Vinmec")
async def export_pain_record_pdf(req: ExportPdfRequest):
    """Biên dịch Bệnh án Đau bằng LaTeX và trả về PDF để tải."""
    filename = f"benh_an_{(req.patient_id or 'BN').replace('-', '_').replace('/', '_')}_{int(time.time())}.pdf"
    try:
        pdf_path = await run_in_threadpool(
            pdf_service.generate_pdf,
            filled_data=req.form_data or {},
            filename=filename
        )
        return FileResponse(
            path=pdf_path,
            filename=filename,
            media_type="application/pdf"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi tạo file PDF: {str(e)}")



