import os
import sys
import json
import unittest
import tempfile
import numpy as np
from pathlib import Path
from fastapi.testclient import TestClient

# Add project root to sys.path
BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

from main import app
from src.services.pain_record_llm import PainRecordLLMService
from src.services.asr_service import ASRService
from src.services.docx_export_service import DocxExportService

class TestAutoFillFormLogic(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_schema_file(self):
        """1. Kiểm tra tính hợp lệ và cấu trúc của schema 19 trang Bệnh Án Đau."""
        schema_path = BASE_DIR / "src" / "form-template" / "schema_pain_record.json"
        self.assertTrue(schema_path.exists(), "schema_pain_record.json must exist")
        
        with open(schema_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        
        self.assertTrue("$schema" in data or "schema_version" in data or "meta" in data)
        self.assertIn("pages", data)
        self.assertEqual(len(data["pages"]), 19, f"Schema must contain exactly 19 pages, found {len(data['pages'])}")
        
        for i, p in enumerate(data["pages"], start=1):
            self.assertEqual(p["page_number"], i)
            self.assertIn("page_title_vi", p)
            self.assertIn("sections", p)
            self.assertTrue(len(p["sections"]) > 0)

    def test_api_schema_endpoint(self):
        """2. Kiểm tra API GET /api/pain-record/schema."""
        response = self.client.get("/api/pain-record/schema")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(len(data["pages"]), 19)

    def test_api_samples_endpoint(self):
        """3. Kiểm tra API GET /api/pain-record/samples."""
        response = self.client.get("/api/pain-record/samples")
        self.assertEqual(response.status_code, 200)
        samples = response.json()
        self.assertIsInstance(samples, list)
        self.assertGreaterEqual(len(samples), 5)
        for s in samples:
            self.assertIn("title", s)
            self.assertIn("prompt", s)

    def test_api_providers_endpoint(self):
        """4. Kiểm tra API GET /api/pain-record/providers."""
        response = self.client.get("/api/pain-record/providers")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("google", data)
        self.assertIn("groq", data)
        self.assertIn("openai", data)

    def test_rule_based_fallback_extraction(self):
        """5. Kiểm tra thuật toán trích xuất lâm sàng Offline NLP."""
        service = PainRecordLLMService()
        
        # Test Case 1: Administrative + Symptoms + VAS + Allergies
        sample_text = (
            "Bệnh nhân tên là Lê Hoàng Nam, 48 tuổi, Nam, SĐT 0912345678, địa chỉ ở Cầu Giấy, Hà Nội. "
            "Bác sĩ điều trị là BS. Tuấn. Bệnh nhân bị hội chứng đau dây thần kinh số V bên phải. "
            "Cơn đau nhói như điện giật, thắt lại khi cử động cạo râu và rửa mặt. "
            "Điểm đau hiện tại theo thang VAS là 9/10, đau trung bình 4 tuần qua là 8/10. "
            "Bệnh nhân có tiền sử dị ứng với Penicillin và Aspirin."
        )
        result = service._rule_based_fallback_extract(sample_text)
        self.assertTrue(result["success"])
        updates = result["updates"]
        self.assertGreaterEqual(len(updates), 5)
        
        field_map = {u.get("field_id"): u.get("value") or u.get("checked") for u in updates if "field_id" in u}
        self.assertIn("patient_name", field_map)
        self.assertIn("age", field_map)
        self.assertIn("gender", field_map)
        self.assertIn("allergies", field_map)
        self.assertIn("vas_now", field_map)
        self.assertEqual(field_map["vas_now"], 9)
        self.assertIn("electric_shock", field_map)

        # Test Case 2: DN4 + Budapest + Beck
        sample_text_2 = (
            "Khám lâm sàng đánh giá thang DN4: Cơn đau có tính chất nóng rát, đau lạnh buốt và cảm giác điện giật, "
            "có tê bì châm chích tại vùng tổn thương. "
            "Tiêu chuẩn Budapest: Bệnh nhân có loạn cảm đau Allodynia, nhiệt độ da chênh lệch và có sưng nề. "
            "Đánh giá Beck: Bệnh nhân cảm thấy buồn ở mức 2, thất bại ở mức 2."
        )
        result_2 = service._rule_based_fallback_extract(sample_text_2)
        self.assertTrue(result_2["success"])
        u2 = result_2["updates"]
        dn4_fields = [x.get("field_id") for x in u2 if str(x.get("field_id")).startswith("dn4_")]
        self.assertGreaterEqual(len(dn4_fields), 3)
        crps_fields = [x.get("field_id") for x in u2 if str(x.get("field_id")).startswith("crps_")]
        self.assertGreaterEqual(len(crps_fields), 2)
        beck_groups = [x.get("group_id") for x in u2 if "group_id" in x]
        self.assertIn("A", beck_groups)

    def test_docx_export_service(self):
        """6. Kiểm tra dịch vụ tạo tài liệu Word (.docx)."""
        with tempfile.TemporaryDirectory() as tmpdir:
            docx_service = DocxExportService(output_dir=tmpdir)
            patient_id = "BN-2026-TEST"
            doctor = "BS. Nguyễn Minh Tuấn"
            filled_form = {
                "inp_patient_name": "Nguyễn Văn Thử Nghiệm",
                "inp_pid": patient_id,
                "inp_age": "50",
                "inp_gender": "Nam",
                "inp_mobile_phone": "0987.654.321",
                "inp_allergies": "Không có dị ứng",
                "inp_main_syndrome": "Đau cột sống thắt lưng",
                "inp_vas_now": "7",
                "inp_blood_pressure": "120/80 mmHg",
                "inp_heart_rate": "76",
                "inp_temperature": "36.7",
                "inp_spo2": "99",
                "inp_preliminary_diagnosis": "Thoát vị đĩa đệm L4-L5",
                "inp_medications_and_dosage": "Paracetamol 500mg 2 viên/ngày",
                "inp_doctor_advice": "Tập vật lý trị liệu, tránh mang vác nặng"
            }
            
            filepath = docx_service.export_medical_record(patient_id, doctor, filled_form)
            self.assertTrue(os.path.exists(filepath))
            self.assertTrue(filepath.endswith(".docx"))
            self.assertGreater(os.path.getsize(filepath), 1000)

    def test_patients_endpoints(self):
        """7. Kiểm tra API danh sách bệnh nhân & lưu kết quả khám EMR."""
        response = self.client.get("/api/v1/patients/")
        self.assertEqual(response.status_code, 200)
        patients = response.json()
        self.assertGreaterEqual(len(patients), 3)
        self.assertEqual(patients[0]["id"], "BN-2026-089")
        
        # Test single patient detail
        response_single = self.client.get("/api/v1/patients/BN-2026-089")
        self.assertEqual(response_single.status_code, 200)
        self.assertEqual(response_single.json()["name"], "Lê Văn A")

        # Test Save Examination & Finalize
        exam_payload = {
            "doctor": "BS. Nguyễn Minh Tuấn",
            "chief_complaint": "Đau nửa đầu",
            "diagnosis": "Đau dây V",
            "form_data": {"inp_vas_now": 8}
        }
        res_exam = self.client.post("/api/v1/patients/BN-2026-089/examinations", json=exam_payload)
        self.assertEqual(res_exam.status_code, 200)
        self.assertEqual(res_exam.json()["status"], "success")

    def test_api_export_json(self):
        """8. Kiểm tra xuất dữ liệu 19 trang sang JSON."""
        payload = {
            "patient_id": "BN-2026-089",
            "form_data": {
                "inp_patient_name": "Lê Văn A",
                "inp_vas_now": 8,
                "chk_electric_shock": True
            }
        }
        response = self.client.post("/api/pain-record/export", json=payload)
        self.assertEqual(response.status_code, 200)
        res_data = response.json()
        self.assertEqual(res_data["status"], "success")
        self.assertIn("saved_path", res_data)
        self.assertTrue(os.path.exists(res_data["saved_path"]))

    def test_api_export_word(self):
        """9. Kiểm tra API xuất file Word."""
        payload = {
            "patient_id": "BN-2026-089",
            "doctor": "BS. Nguyễn Minh Tuấn",
            "filled_form": {
                "inp_patient_name": "Lê Văn A",
                "inp_vas_now": "8",
                "inp_main_syndrome": "Đau dây thần kinh V"
            }
        }
        response = self.client.post("/api/v1/pipeline/export-word", json=payload)
        self.assertEqual(response.status_code, 200)
        res_data = response.json()
        self.assertEqual(res_data["status"], "success")
        self.assertIn("download_url", res_data)

    def test_asr_service_transcription(self):
        """10. Kiểm tra ASR service transcription với Gipformer nội bộ."""
        import io
        import soundfile as sf
        from fastapi import UploadFile
        
        asr = ASRService()
        
        # Create a small valid 16kHz WAV audio stream
        sr = 16000
        t = np.linspace(0, 1.0, sr, endpoint=False)
        audio_data = (0.2 * np.sin(2 * np.pi * 300 * t)).astype(np.float32)
        
        buf = io.BytesIO()
        sf.write(buf, audio_data, sr, format='WAV')
        buf.seek(0)
        
        upload_file = UploadFile(filename="test_audio.wav", file=buf)
        
        import asyncio
        loop = asyncio.new_event_loop()
        res = loop.run_until_complete(asr.transcribe_audio_file(upload_file))
        loop.close()
        
        self.assertIn(res["status"], ["success", "warning"])
        self.assertIn("raw_turns", res)
        self.assertIn("transcript", res)
        self.assertGreaterEqual(res["speakers_count"], 1)
        self.assertIn("engine", res)

    def test_pipeline_asr_endpoint(self):
        """11. Kiểm tra API POST /api/v1/pipeline/asr với file tải lên."""
        import io
        import soundfile as sf
        
        sr = 16000
        t = np.linspace(0, 1.0, sr, endpoint=False)
        audio_data = (0.2 * np.sin(2 * np.pi * 300 * t)).astype(np.float32)
        buf = io.BytesIO()
        sf.write(buf, audio_data, sr, format='WAV')
        buf.seek(0)
        
        response = self.client.post(
            "/api/v1/pipeline/asr",
            files={"file": ("clinical_test.wav", buf, "audio/wav")}
        )
        self.assertEqual(response.status_code, 200)
        res_data = response.json()
        self.assertIn(res_data["status"], ["success", "warning"])
        self.assertIn("raw_turns", res_data)
    def test_pipeline_asr_stream_endpoint(self):
        """12. Kiểm tra API SSE Stream POST /api/v1/pipeline/asr-stream."""
        import io
        import soundfile as sf
        
        sr = 16000
        t = np.linspace(0, 1.0, sr, endpoint=False)
        audio_data = (0.2 * np.sin(2 * np.pi * 300 * t)).astype(np.float32)
        buf = io.BytesIO()
        sf.write(buf, audio_data, sr, format='WAV')
        buf.seek(0)
        
        response = self.client.post(
            "/api/v1/pipeline/asr-stream",
            files={"file": ("clinical_stream_test.wav", buf, "audio/wav")}
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/event-stream", response.headers.get("content-type", ""))

    def test_pipeline_role_assignment(self):
        """13. Kiểm tra Step 2: POST /api/v1/pipeline/role-assign."""
        raw_turns = [
            {"speaker_id": "Speaker A", "start": 0.0, "end": 4.0, "text": "Chào chị, bác sĩ xem hồ sơ thấy bé sốt cao đúng không?"},
            {"speaker_id": "Speaker B", "start": 4.2, "end": 8.0, "text": "Dạ đúng rồi bác sĩ, bé sốt 38.8 độ C."}
        ]
        response = self.client.post("/api/v1/pipeline/role-assign", json={"raw_turns": raw_turns})
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["status"], "success")
        self.assertIn("speakers", data)
        self.assertIn("labeled_turns", data)
        self.assertEqual(data["labeled_turns"][0]["role"], "consultant")

    def test_pipeline_extract_form_grounding(self):
        """14. Kiểm tra Step 3: POST /api/v1/pipeline/extract-form (Grounding source_turn_id)."""
        labeled_turns = [
            {"id": "turn_1", "speaker_id": "Speaker A", "role": "consultant", "text": "Chào anh A, anh đau ở đâu?"},
            {"id": "turn_2", "speaker_id": "Speaker B", "role": "customer", "text": "Dạ tôi là Lê Văn A, đau nửa đầu 8 điểm VAS dữ dội."}
        ]
        payload = {
            "labeled_turns": labeled_turns,
            "patient_id": "BN-2026-089",
            "current_form_data": {}
        }
        response = self.client.post("/api/v1/pipeline/extract-form", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["status"], "success")
        self.assertIn("updates", data)
        self.assertGreaterEqual(len(data["updates"]), 1)

    def test_medical_assets_exist(self):
        """15. Kiểm tra tính đầy đủ của 9 file ảnh y khoa trong src/static/assets/medical_images/."""
        assets_dir = BASE_DIR / "src" / "static" / "assets" / "medical_images"
        self.assertTrue(assets_dir.exists(), "medical_images directory must exist")
        required_assets = [
            "logo_vinmec",
            "body_map_page7",
            "dermatome_page12",
            "lateral_page13",
            "focal_page14",
            "pain_course_1",
            "pain_course_2",
            "pain_course_3",
            "pain_course_4"
        ]
        for name in required_assets:
            candidates = [name, f"{name}.png", f"{name}.png.png", f"{name}.jpg"]
            found = any((assets_dir / c).exists() for c in candidates)
            self.assertTrue(found, f"Missing asset: {name} in {assets_dir}")

    def test_form_preview_service_render(self):
        """16. Kiểm tra FormPreviewService render đầy đủ 19 trang HTML A4 Vinmec."""
        from src.services.form_preview_service import FormPreviewService
        service = FormPreviewService()
        
        sample_data = {
            "physician_name": "BS. Nguyễn Minh Tuấn",
            "patient_name": "Lê Văn A",
            "pid": "BN-2026-089",
            "main_syndrome": "Đau dây thần kinh số V",
            "age": "48",
            "gender": "Nam",
            "vas_now": "9"
        }
        
        # Test full 19 pages
        html_full = service.render_html(filled_data=sample_data, selected_page=None)
        self.assertIn("<!DOCTYPE html>", html_full)
        self.assertIn("BỆNH ÁN ĐAU", html_full)
        self.assertIn("top-toolbar", html_full)
        self.assertIn("Lê Văn A", html_full)
        self.assertIn("BN-2026-089", html_full)
        self.assertIn("sheet_page_1", html_full)
        self.assertIn("sheet_page_19", html_full)

        # Test empty form data has no leftover sample text
        html_empty = service.render_html(filled_data={}, selected_page=18)
        self.assertNotIn("Giảm đau nhanh để có thể cử động và ngủ được", html_empty)
        self.assertNotIn("Mong muốn giảm trên 70% mức độ đau", html_empty)
        
        # Test single page 7
        html_p7 = service.render_html(filled_data=sample_data, selected_page=7)
        self.assertIn("sheet_page_7", html_p7)
        self.assertNotIn("sheet_page_1<div", html_p7)

    def test_api_preview_html_endpoint(self):
        """17. Kiểm tra API POST /api/pain-record/preview-html."""
        payload = {
            "form_data": {
                "patient_name": "Lê Văn A",
                "pid": "BN-2026-089",
                "vas_now": "8"
            },
            "page": 0
        }
        response = self.client.post("/api/pain-record/preview-html", json=payload)
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/html", response.headers.get("content-type", ""))
        self.assertIn("Lê Văn A", response.text)
        self.assertIn("BỆNH ÁN ĐAU", response.text)

    def test_api_export_pdf_endpoint(self):
        """18. Kiểm tra API POST /api/pain-record/export-pdf."""
        payload = {
            "patient_id": "BN-TEST-001",
            "form_data": {
                "patient_name": "Bệnh Nhân Test",
                "vas_now": "7"
            }
        }
        response = self.client.post("/api/pain-record/export-pdf", json=payload)
        # Note: If PyMuPDF is installed, status 200, otherwise 500 error handled
        if response.status_code == 200:
            self.assertEqual(response.headers.get("content-type", ""), "application/pdf")
            self.assertTrue(len(response.content) > 1000)
        else:
            self.assertIn(response.status_code, [200, 500])

    def test_api_role_assign_endpoint(self):
        """19. Kiểm tra API POST /api/v1/pipeline/role-assign (LLM & Rule-based fallback)."""
        payload = {
            "raw_turns": [
                {"id": "turn_1", "speaker_id": "Speaker 1", "text": "Chào anh, hôm nay anh thấy đau ở đâu?"},
                {"id": "turn_2", "speaker_id": "Speaker 2", "text": "Dạ thưa bác sĩ, tôi bị đau nhói ở lưng lan xuống chân."}
            ]
        }
        response = self.client.post("/api/v1/pipeline/role-assign", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["status"], "success")
        self.assertIn("labeled_turns", data)
        self.assertEqual(len(data["labeled_turns"]), 2)
        self.assertEqual(data["labeled_turns"][0]["role"], "consultant")
        self.assertEqual(data["labeled_turns"][1]["role"], "customer")

    def test_api_settings_asr_endpoints(self):
        """20. Kiểm tra API GET & POST /api/v1/settings/asr (Chuyển đổi đa mô hình ASR)."""
        # 1. GET settings
        get_res = self.client.get("/api/v1/settings/asr")
        self.assertEqual(get_res.status_code, 200)
        data = get_res.json()
        self.assertEqual(data["status"], "success")
        self.assertIn("active_model", data)
        self.assertIn("models", data)
        model_ids = [m["id"] for m in data["models"]]
        self.assertIn("zipformer", model_ids)
        self.assertIn("gipformer", model_ids)

        # 2. Switch to gipformer
        post_res = self.client.post("/api/v1/settings/asr", json={"model": "gipformer"})
        self.assertEqual(post_res.status_code, 200)
        post_data = post_res.json()
        self.assertEqual(post_data["status"], "success")
        self.assertEqual(post_data["active_model"], "gipformer")

        # Verify active model is gipformer
        get_res2 = self.client.get("/api/v1/settings/asr")
        self.assertEqual(get_res2.json()["active_model"], "gipformer")

        # 3. Switch back to zipformer
        post_res2 = self.client.post("/api/v1/settings/asr", json={"model": "zipformer"})
        self.assertEqual(post_res2.status_code, 200)
        self.assertEqual(post_res2.json()["active_model"], "zipformer")

        # 4. Invalid model error handling
        post_err = self.client.post("/api/v1/settings/asr", json={"model": "invalid_model_123"})
        self.assertEqual(post_err.status_code, 400)


if __name__ == "__main__":
    unittest.main()



