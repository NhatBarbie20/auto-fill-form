import os
import sys
import time
import json
import asyncio
from pathlib import Path

# Add project root to sys.path
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

try:
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    if hasattr(sys.stderr, 'reconfigure'):
        sys.stderr.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

from src.services.audio_utils import convert_audio_to_wav
from src.services.asr_service import ASRService
from src.services.diarization_service import DiarizationService
from src.services.pain_record_llm import PainRecordLLMService
from src.routers.pipeline_router import clean_and_index_turns, find_best_source_turn

TEST_AUDIO_FILE = r"C:\Users\loidi\Downloads\AUDIO1_Doan_Van_Nho.m4a"

async def run_trace():
    print("\n" + "="*80)
    print("  🔍 MEDI-AI PIPELINE TRACE - KIỂM TRA FILE ÂM THANH")
    print("="*80)
    print(f"  📁 Tệp đầu vào: {TEST_AUDIO_FILE}")
    
    if not os.path.exists(TEST_AUDIO_FILE):
        print(f"  ❌ LỖI: Tệp không tồn tại: {TEST_AUDIO_FILE}")
        return

    # -------------------------------------------------------------
    # BƯỚC 0: CHUYỂN ĐỔI SANG WAV 16KHZ MONO
    # -------------------------------------------------------------
    print("\n[BƯỚC 0] Chuyển đổi định dạng sang WAV 16kHz mono...")
    t0 = time.time()
    wav_path = convert_audio_to_wav(TEST_AUDIO_FILE)
    print(f"  -> File WAV: {wav_path} (Thời gian: {time.time() - t0:.2f}s)")

    # -------------------------------------------------------------
    # BƯỚC 1: ASR & DIARIZATION (TÁCH CÂU & NHẬN DIỆN GIỌNG NÓI)
    # -------------------------------------------------------------
    print("\n[BƯỚC 1] Chạy Phân đoạn Người nói (NeMo Sortformer) & Nhận diện (Zipformer-30M)...")
    t1 = time.time()
    asr_service = ASRService()
    try:
        diar = DiarizationService()
        segments = diar.diarize(wav_path)
        print(f"  -> Diarization tìm thấy {len(segments)} segments.")
        turns = asr_service.transcribe_segments(wav_path, segments)
        if not turns:
            turns = asr_service.transcribe_segments(wav_path, [])
    except Exception as exc:
        print(f"  ⚠️ Diarization exception ({exc}), chạy ASR trực tiếp...")
        turns = asr_service.transcribe_segments(wav_path, [])
    
    indexed_turns = clean_and_index_turns(turns)
    asr_duration = time.time() - t1
    print(f"  -> ASR hoàn tất trong {asr_duration:.2f}s. Tổng số lượt thoại: {len(indexed_turns)}")
    
    print("\n  --- [KẾT QUẢ ASR TRANSCRIPT] ---")
    for idx, t in enumerate(indexed_turns):
        print(f"  [{t.get('id', idx+1):<7}] [{t.get('start', 0.0):>5.1f}s - {t.get('end', 0.0):>5.1f}s] {t.get('speaker_id', 'Speaker'):<10}: {t.get('text', '')}")

    if not indexed_turns:
        print("  ❌ ASR không nhận diện được câu thoại nào! Dừng pipeline.")
        return

    # -------------------------------------------------------------
    # BƯỚC 2: ROLE ASSIGNMENT (PHÂN VAI BÁC SĨ / BỆNH NHÂN / NGƯỜI NHÀ)
    # -------------------------------------------------------------
    print("\n[BƯỚC 2] Phân vai người nói (Role Assignment)...")
    t2 = time.time()
    llm_service = PainRecordLLMService()
    role_res = await llm_service.assign_roles(raw_turns=indexed_turns)
    labeled_turns = role_res.get("labeled_turns", indexed_turns)
    print(f"  -> Phân vai hoàn tất trong {time.time() - t2:.2f}s (Provider: {role_res.get('provider')})")
    
    print("\n  --- [KẾT QUẢ PHÂN VAI (LABELED TURNS)] ---")
    for t in labeled_turns[:10]: # in 10 câu đầu
        print(f"  [{t.get('id'):<7}] {t.get('role_display', t.get('speaker_id')):<12}: \"{t.get('text')}\"")
    if len(labeled_turns) > 10:
        print(f"  ... ({len(labeled_turns) - 10} câu tiếp theo)")

    # -------------------------------------------------------------
    # BƯỚC 3: EXTRACT 19-PAGE FORM (BÓC TÁCH BỆNH ÁN 19 TRANG)
    # -------------------------------------------------------------
    print("\n[BƯỚC 3] Bóc tách thực thể y khoa vào 19 trang Bệnh Án Đau...")
    t3 = time.time()
    full_transcript_lines = []
    for t in labeled_turns:
        spk = t.get("role_display") or t.get("speaker_id") or "Speaker"
        t_id = t.get("id", "turn")
        full_transcript_lines.append(f"[{t_id}] {spk}: {t.get('text', '')}")
    full_transcript = "\n".join(full_transcript_lines)

    extract_res = await llm_service.extract_and_chat(
        user_message=full_transcript,
        reason="Trace Test File Audio (AUDIO1_Doan_Van_Nho)"
    )
    extract_duration = time.time() - t3

    updates = extract_res.get("updates", [])
    print(f"  -> Bóc tách hoàn tất trong {extract_duration:.2f}s")
    print(f"  -> Provider đã dùng: {extract_res.get('provider')}")
    print(f"  -> Tổng số trường trích xuất được: {len(updates)}")

    # Grounding check
    grounded_updates = []
    for u in updates:
        val = u.get("value") or ("Đã chọn" if u.get("checked") else "")
        if val:
            turn_id, snippet = find_best_source_turn(str(val), labeled_turns)
            u["source_turn_id"] = turn_id
            u["source_snippet"] = snippet
        grounded_updates.append(u)

    print("\n" + "="*80)
    print("  📋 DANH SÁCH CHI TIẾT CÁC TRƯỜNG ĐIỀN FORM (GROUPED BY PAGE)")
    print("="*80)
    from collections import defaultdict
    by_page = defaultdict(list)
    for u in grounded_updates:
        by_page[u.get("page", 1)].append(u)

    for p in sorted(by_page.keys(), key=lambda x: int(x) if str(x).isdigit() else 99):
        items = by_page[p]
        print(f"\n  📄 TRANG {p} ({len(items)} trường):")
        for it in items:
            fid = it.get("field_id", "?")
            ftype = it.get("type", "text")
            val = it.get("value") if ftype != "checkbox" else it.get("checked")
            src_turn = it.get("source_turn_id", "-")
            src_snip = (it.get("source_snippet") or "")[:40]
            print(f"    • [{ftype:^10}] {fid:<30} = {str(val):<35} (Nguồn: {src_turn} - \"{src_snip}\")")

    print("\n" + "="*80)
    print(f"  🏁 TỔNG KẾT TRACE:")
    print(f"     1. ASR & Diarization : {asr_duration:.2f}s ({len(indexed_turns)} câu)")
    print(f"     2. Role Assignment   : {time.time() - t2 - extract_duration:.2f}s")
    print(f"     3. 19-Page Extraction: {extract_duration:.2f}s ({len(updates)} trường)")
    print(f"     4. Tổng thời gian    : {time.time() - t0:.2f}s")
    print("="*80 + "\n")

if __name__ == "__main__":
    asyncio.run(run_trace())
