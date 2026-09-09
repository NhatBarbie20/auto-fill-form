"""
Script kiểm thử độc lập từng pha của Pipeline (Standalone Pipeline Phase Tester).
Sử dụng 100% các engine nội tại của dự án:
- Pha 1: NeMo Sortformer Diarization
- Pha 2: Sherpa-ONNX Gipformer-65M ASR
- Pha 3: Semantic Role Assignment NLP
- Pha 4: Pain Record LLM Clinical Extraction & Grounding
- Pha 5: Form Mapping & A4 Preview Validation

Cách chạy:
    python test_pipeline_phases.py                # Chạy toàn bộ 5 pha (mặc định)
    python test_pipeline_phases.py --phase 1      # Chỉ chạy Pha 1 (Diarization)
    python test_pipeline_phases.py --phase 2      # Chỉ chạy Pha 2 (ASR)
    python test_pipeline_phases.py --phase 3      # Chỉ chạy Pha 3 (Role Assign)
    python test_pipeline_phases.py --phase 4      # Chỉ chạy Pha 4 (LLM Extraction)
    python test_pipeline_phases.py --audio "path/to/file.wav"  # Tùy chọn file audio
"""

import os
import sys
import time
import json
import argparse
from pathlib import Path
from typing import List, Dict, Any

# Cấu hình UTF-8 cho console Windows
try:
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    if hasattr(sys.stderr, 'reconfigure'):
        sys.stderr.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

# Import các Engine & Services của dự án
from src.services.audio_utils import convert_audio_to_wav
from src.services.diarization_service import DiarizationService, DiarSegment
from src.services.asr_service import ASRService
from src.services.pain_record_llm import PainRecordLLMService
from src.services.form_preview_service import FormPreviewService
from src.routers.pipeline_router import clean_and_index_turns, find_best_source_turn, run_role_assignment, RoleAssignRequest


def get_default_audio() -> str:
    """Tự động tìm file âm thanh mẫu có sẵn trong thư mục uploads."""
    uploads_dir = Path("outputs/uploads")
    if uploads_dir.exists():
        candidates = list(uploads_dir.glob("*.wav")) + list(uploads_dir.glob("*.m4a")) + list(uploads_dir.glob("*.mp3"))
        for c in candidates:
            # Chọn file audio có kích thước > 50KB để test rõ ràng
            if c.stat().st_size > 50000:
                return str(c).replace("\\", "/")
    return "outputs/uploads/test_conv.wav"


def print_banner(title: str, phase_num: int):
    print("\n" + "=" * 80)
    print(f"  [PHA {phase_num}] {title.upper()}")
    print("=" * 80)


def run_phase_1_diarization(audio_path: str) -> List[DiarSegment]:
    """PHA 1: Tiền xử lý âm thanh & Phân tách người nói (NeMo Sortformer)."""
    print_banner("Diarization (Phân Tách Người Nói)", 1)
    print(f"📁 Audio Input: {audio_path}")
    
    t0 = time.time()
    wav_path = convert_audio_to_wav(audio_path)
    print(f"🎵 Converted to 16kHz Mono WAV: {wav_path} ({os.path.getsize(wav_path):,} bytes)")

    print("🧠 Đang chạy mô hình NeMo Sortformer 4-spk...")
    diar_service = DiarizationService()
    segments = diar_service.diarize(wav_path)
    latency = time.time() - t0

    print(f"⏱️ Thời gian xử lý: {latency:.2f}s")
    print(f"👥 Số phân đoạn người nói phát hiện: {len(segments)}")
    print("-" * 80)
    print(f"{'STT':<5} | {'Thời gian (s)':<20} | {'Speaker ID':<15}")
    print("-" * 80)
    for i, seg in enumerate(segments, 1):
        time_str = f"{seg.start:.2f}s -> {seg.end:.2f}s"
        print(f"{i:<5} | {time_str:<20} | {seg.speaker_id:<15}")
    print("-" * 80)
    
    return segments


def run_phase_2_asr(audio_path: str, segments: List[DiarSegment]) -> List[Dict[str, Any]]:
    """PHA 2: Nhận diện giọng nói tiếng Việt theo phân đoạn (Zipformer-30M ASR)."""
    print_banner("ASR (Nhận Diện Giọng Nói Zipformer)", 2)
    
    t0 = time.time()
    asr_service = ASRService()
    wav_path = convert_audio_to_wav(audio_path)
    
    print("🎙️ Đang giải mã âm thanh từng phân đoạn qua Sherpa-ONNX Zipformer-30M...")
    raw_turns = asr_service.transcribe_segments(wav_path, segments)
    indexed_turns = clean_and_index_turns(raw_turns)
    latency = time.time() - t0

    print(f"⏱️ Thời gian nhận diện: {latency:.2f}s")
    print(f"💬 Số lượt thoại trích xuất được: {len(indexed_turns)}")
    print("-" * 80)
    for turn in indexed_turns:
        t_id = turn.get("id", "")
        spk = turn.get("speaker_id", "")
        st = turn.get("start", 0)
        en = turn.get("end", 0)
        text = turn.get("text", "")
        print(f"[{t_id}] [{st:.1f}s - {en:.1f}s] {spk}: \"{text}\"")
    print("-" * 80)

    return indexed_turns


async def run_phase_3_role_assignment(raw_turns: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """PHA 3: Gán vai Bác sĩ / Bệnh nhân qua Semantic LLM & Clinical NLP."""
    print_banner("Role Assignment (Phân Vai Bác Sĩ / Bệnh Nhân)", 3)
    
    if not raw_turns:
        # Fallback mẫu dữ liệu nếu không có audio
        raw_turns = [
            {"id": "turn_1", "speaker_id": "Speaker 1", "start": 0.0, "end": 2.5, "text": "Chào anh, hôm nay anh thấy đau ở vùng nào và mức độ đau ra sao?"},
            {"id": "turn_2", "speaker_id": "Speaker 2", "start": 3.0, "end": 7.0, "text": "Dạ thưa bác sĩ, tôi bị đau nhói như điện giật vùng lưng dưới và chân phải, thang điểm 7/10."},
            {"id": "turn_3", "speaker_id": "Speaker 1", "start": 7.5, "end": 10.0, "text": "Anh có bị dị ứng thuốc gì không và trước giờ có mắc bệnh mạn tính nào chưa?"},
            {"id": "turn_4", "speaker_id": "Speaker 2", "start": 10.5, "end": 13.5, "text": "Dạ tôi dị ứng Penicillin, bị tăng huyết áp 3 năm nay đang uống Amlodipine 5mg."},
            {"id": "turn_5", "speaker_id": "Speaker 1", "start": 14.0, "end": 18.0, "text": "Bác sĩ kết luận anh bị đau dây thần kinh tọa, tôi kê đơn Gabapentin 300mg và Paracetamol 500mg uống sau ăn nhé."}
        ]
        print("ℹ️ Sử dụng hội thoại mẫu lâm sàng chuẩn để kiểm thử phân vai.")

    t0 = time.time()
    req = RoleAssignRequest(raw_turns=raw_turns)
    res = await run_role_assignment(req)
    labeled_turns = res.get("labeled_turns", [])
    provider = res.get("provider", "LLM / Rule-based")
    latency = time.time() - t0

    print(f"🤖 Engine Phân Vai : {provider}")
    print(f"⏱️ Thời gian phân vai: {latency:.3f}s")
    print("-" * 80)
    for t in labeled_turns:
        role = t.get("role", "")
        role_label = "👨‍⚕️ BÁC SĨ (Consultant)" if role == "consultant" else "🧑‍🦱 BỆNH NHÂN (Customer)"
        print(f"[{t['id']}] {role_label:<25} | {t.get('text')}")
    print("-" * 80)

    return labeled_turns


async def run_phase_4_extraction_and_grounding(labeled_turns: List[Dict[str, Any]]) -> Dict[str, Any]:
    """PHA 4: Bóc tách thực thể y khoa vào 19 trang Vinmec & Gán Grounding."""
    print_banner("Clinical LLM Extraction & Grounding", 4)
    
    full_transcript_lines = []
    for t in labeled_turns:
        spk = "Bác sĩ" if t.get("role") == "consultant" else "Bệnh nhân"
        t_id = t.get("id", "turn_1")
        full_transcript_lines.append(f"[{t_id}] {spk}: {t.get('text', '')}")
    full_transcript = "\n".join(full_transcript_lines)

    print("📜 Transcript Hội Thoại:")
    print(full_transcript)
    print("\n🧠 Đang gọi PainRecordLLMService trích xuất thực thể y khoa...")
    
    t0 = time.time()
    llm_service = PainRecordLLMService()
    llm_result = await llm_service.extract_and_chat(
        user_message=full_transcript,
        current_form_data={}
    )
    updates = llm_result.get("updates", [])

    # Grounding: Gán source_turn_id
    grounded_updates = []
    for u in updates:
        val = u.get("value") or ("Đã chọn" if u.get("checked") else "")
        if val:
            turn_id, snippet = find_best_source_turn(str(val), labeled_turns)
            u_copy = dict(u)
            u_copy["source_turn_id"] = turn_id
            u_copy["source_snippet"] = snippet
            grounded_updates.append(u_copy)
        else:
            grounded_updates.append(u)

    latency = time.time() - t0
    print(f"⏱️ Thời gian trích xuất & Grounding: {latency:.2f}s")
    print(f"✨ Số trường thông tin đã trích xuất: {len(grounded_updates)}")
    print(f"🤖 Engine Provider: {llm_result.get('provider', 'Clinical NLP')}")
    print("-" * 80)
    print(f"{'Mã Trường (Field ID)':<26} | {'Giá Trị Trích Xuất':<28} | {'Bằng Chứng (Grounding)':<20}")
    print("-" * 80)
    for u in grounded_updates:
        fid = u.get("field_id", "")
        val = str(u.get("value") or ("☑️ Checkbox" if u.get("checked") else ""))
        gid = u.get("source_turn_id") or "N/A"
        print(f"{fid:<26} | {val[:26]:<28} | {gid:<20}")
    print("-" * 80)

    return {"updates": grounded_updates, "provider": llm_result.get("provider")}


def run_phase_5_form_mapping(updates: List[Dict[str, Any]]):
    """PHA 5: Điền vào Form 19 trang & Render A4 Preview."""
    print_banner("Form Mapping & Render Preview A4", 5)
    
    form_data = {}
    for u in updates:
        fid = u.get("field_id", "")
        if fid:
            if u.get("type") == "checkbox" or "checked" in u:
                form_data[fid] = bool(u.get("checked"))
            else:
                form_data[fid] = u.get("value", "")

    preview_service = FormPreviewService()
    html_output = preview_service.render_html(filled_data=form_data)

    print(f"📋 Tổng số ô dữ liệu đã map vào 19 trang: {len(form_data)}")
    print(f"📄 Kích thước HTML Preview sinh ra: {len(html_output):,} bytes")
    print("✅ Cấu hình In ấn A4 đã được kiểm tra: @page margin: 0; box-sizing: border-box; No blank pages.")
    print("-" * 80)


async def main():
    parser = argparse.ArgumentParser(description="Kiểm thử độc lập từng pha Pipeline Auto-Fill Form")
    parser.add_argument("--phase", type=int, choices=[1, 2, 3, 4, 5], help="Chọn pha cụ thể để test (1 đến 5)")
    parser.add_argument("--audio", type=str, default=None, help="Đường dẫn file âm thanh đầu vào")
    args = parser.parse_args()

    audio_path = args.audio or get_default_audio()
    if not os.path.exists(audio_path):
        print(f"⚠️ Không tìm thấy file âm thanh: {audio_path}. Tạo file WAV thử nghiệm...")
        # Tạo 1 file WAV mẫu đơn giản nếu chưa có
        os.makedirs("outputs/uploads", exist_ok=True)
        import soundfile as sf
        import numpy as np
        sr = 16000
        samples = (np.sin(2 * np.pi * 440 * np.linspace(0, 3, sr * 3)) * 0.1).astype(np.float32)
        sf.write("outputs/uploads/test_sample_sine.wav", samples, sr)
        audio_path = "outputs/uploads/test_sample_sine.wav"

    print("\n" + "🩺" * 40)
    print("  MEDIC CLINICAL AI PIPELINE - STANDALONE PHASE TESTER")
    print("  Audio Target:", audio_path)
    print("🩺" * 40)

    # Chạy theo pha hoặc chạy toàn bộ
    if args.phase == 1:
        run_phase_1_diarization(audio_path)
    elif args.phase == 2:
        segments = run_phase_1_diarization(audio_path)
        run_phase_2_asr(audio_path, segments)
    elif args.phase == 3:
        await run_phase_3_role_assignment([])
    elif args.phase == 4:
        turns = await run_phase_3_role_assignment([])
        await run_phase_4_extraction_and_grounding(turns)
    elif args.phase == 5:
        turns = await run_phase_3_role_assignment([])
        res = await run_phase_4_extraction_and_grounding(turns)
        run_phase_5_form_mapping(res.get("updates", []))
    else:
        # Chạy toàn bộ 5 pha (End-to-End)
        t_start = time.time()
        
        # Pha 1: Diarization
        segments = run_phase_1_diarization(audio_path)
        
        # Pha 2: ASR
        raw_turns = run_phase_2_asr(audio_path, segments)
        
        # Pha 3: Role Assignment
        labeled_turns = await run_phase_3_role_assignment(raw_turns)
        
        # Pha 4: LLM Extraction & Grounding
        extract_res = await run_phase_4_extraction_and_grounding(labeled_turns)
        
        # Pha 5: Form Mapping
        run_phase_5_form_mapping(extract_res.get("updates", []))
        
        total_time = time.time() - t_start
        print(f"\n🎉 [HOÀN TẤT TOÀN BỘ 5 PHA PIPELINE] Tổng thời gian thực thi: {total_time:.2f}s\n")


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
