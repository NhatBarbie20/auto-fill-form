"""
Script đổi chất giọng demo (Bác sĩ & Bệnh nhân - cả hai đều là nam trung niên/lớn tuổi Việt Nam)
bằng cả 3 phương pháp:
  1. ElevenLabs Speech-to-Speech (Voice Changer AI)  -> outputs/demo_voices/method1_elevenlabs_sts.wav
  2. Offline DSP Pitch + Formant Shifting (ffmpeg)   -> outputs/demo_voices/method2_offline_dsp.wav
  3. Re-synthesis từ Transcript (ElevenLabs TTS v2)  -> outputs/demo_voices/method3_tts_clean.wav
"""

import asyncio
import io
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List

import httpx
import numpy as np
import soundfile as sf
from dotenv import load_dotenv
from pydub import AudioSegment

# Đảm bảo import được src.*
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

load_dotenv(ROOT_DIR / ".env")

INPUT_AUDIO = ROOT_DIR / "outputs" / "uploads" / "conv_0a352db3_AUDIO1_Doan_Van_Nho_16k.wav"
OUTPUT_DIR = ROOT_DIR / "outputs" / "demo_voices"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

ELEVENLABS_KEY = (os.getenv("ELEVENLABS_STT_KEY") or os.getenv("ELEVENLABS_API_KEY") or "").strip()

# 2 giọng nam trung niên/lớn tuổi trong tài khoản ElevenLabs (có dự phòng nếu voice bị owner tắt)
VOICE_DOCTOR_CANDIDATES = [
    "JYT6xPLD3LGl0ui3YXNq",  # khanhlq (middle_aged, Vietnamese)
    "pqHfZKP75CvOlQylNhV4",  # Bill - Wise, Mature, Balanced (old, multilingual v2)
    "nPczCjzI2devNBz1zQrb",  # Brian - Deep, Resonant (middle_aged, multilingual v2)
]
VOICE_DOCTOR = VOICE_DOCTOR_CANDIDATES[0]
VOICE_PATIENT = "3dzbGqMm0n3OzdEspohl"  # Thiên Tôn (middle_aged, Vietnamese)


def normalize_dbfs(seg: AudioSegment, target_dbfs: float = -18.0) -> AudioSegment:
    if seg.dBFS == float("-inf"):
        return seg
    change = target_dbfs - seg.dBFS
    return seg.apply_gain(max(-12.0, min(15.0, change)))


def group_consecutive_turns(turns: List[Dict[str, Any]], max_gap_s: float = 1.8, max_dur_s: float = 25.0) -> List[Dict[str, Any]]:
    """Gộp các lượt thoại liên tiếp cùng vai trò (doctor/patient/family) để ngữ điệu mượt và ít request hơn."""
    groups: List[Dict[str, Any]] = []
    for t in turns:
        text = (t.get("text") or "").strip()
        if not text:
            continue
        role = str(t.get("role", "customer")).lower().strip()
        if role in ("consultant", "doctor"):
            norm_role = "doctor"
        elif role in ("family", "relative"):
            norm_role = "family"
        else:
            norm_role = "patient"
        st = float(t.get("start", 0.0))
        en = float(t.get("end", st + 1.0))

        if groups:
            prev = groups[-1]
            gap = st - prev["end"]
            new_dur = en - prev["start"]
            if prev["role"] == norm_role and gap <= max_gap_s and new_dur <= max_dur_s:
                prev["end"] = max(prev["end"], en)
                prev["text"] = prev["text"] + " " + text
                continue

        groups.append({
            "role": norm_role,
            "start": st,
            "end": en,
            "text": text,
        })
    return groups


async def step0_diarize_and_label(audio_path: Path) -> List[Dict[str, Any]]:
    """Bước chung: Chạy NeMo Sortformer + ASR + Phân vai Bác sĩ / Bệnh nhân / Người nhà."""
    cache_json = OUTPUT_DIR / f"{audio_path.stem}_turns.json"
    if not cache_json.exists() and audio_path.name == INPUT_AUDIO.name and (OUTPUT_DIR / "turns_metadata.json").exists():
        cache_json = OUTPUT_DIR / "turns_metadata.json"
    if cache_json.exists():
        print(f"[Step 0] Dùng lại metadata đã tách tại {cache_json}")
        return json.loads(cache_json.read_text(encoding="utf-8"))

    print("[Step 0] Đang chạy Diarization (NeMo Sortformer) + ASR + Phân vai...")
    from src.services.asr_service import ASRService
    from src.services.diarization_service import DiarizationService
    from src.services.pain_record_llm import PainRecordLLMService

    diar = DiarizationService()
    segments = diar.diarize(str(audio_path))
    print(f"  -> NeMo Sortformer tách được {len(segments)} phân đoạn.")

    asr = ASRService()
    raw_turns = asr.transcribe_segments(str(audio_path), segments, sr=16000)
    print(f"  -> ASR nhận diện được {len(raw_turns)} lượt thoại.")

    # Chuẩn hóa ID turn
    indexed = []
    for i, t in enumerate(raw_turns):
        indexed.append({
            "id": f"turn_{i + 1}",
            "speaker_id": t.get("speaker_id", "Speaker 1"),
            "start": round(float(t.get("start", 0.0)), 2),
            "end": round(float(t.get("end", 0.0)), 2),
            "text": (t.get("text") or "").strip(),
        })

    llm = PainRecordLLMService()
    role_res = await llm.assign_roles(raw_turns=indexed)
    labeled_turns = role_res.get("labeled_turns", indexed)
    print(f"  -> Phân vai hoàn tất ({role_res.get('provider')}).")

    cache_json.write_text(json.dumps(labeled_turns, ensure_ascii=False, indent=2), encoding="utf-8")
    return labeled_turns


def run_method1_elevenlabs_sts(audio_path: Path, groups: List[Dict[str, Any]]) -> Path:
    """Phương pháp 1: ElevenLabs Speech-to-Speech (Voice Changer AI)."""
    out_path = OUTPUT_DIR / "method1_elevenlabs_sts.wav"
    print(f"\n[Method 1] ElevenLabs Speech-to-Speech ({len(groups)} khối hội thoại)...")

    if not ELEVENLABS_KEY:
        raise RuntimeError("Thiếu ELEVENLABS_STT_KEY trong .env")

    orig_audio = AudioSegment.from_file(str(audio_path))
    total_ms = len(orig_audio)
    final_audio = AudioSegment.silent(duration=0, frame_rate=24000)

    timeout_cfg = httpx.Timeout(connect=15.0, read=90.0, write=30.0, pool=15.0)
    with httpx.Client(timeout=timeout_cfg) as client:
        for idx, g in enumerate(groups):
            st_ms = max(0, int(g["start"] * 1000) - 80)
            en_ms = min(total_ms, int(g["end"] * 1000) + 120)
            if en_ms - st_ms < 250:
                continue

            chunk = orig_audio[st_ms:en_ms]
            buf = io.BytesIO()
            chunk.export(buf, format="wav")
            wav_bytes = buf.getvalue()

            voice_id = VOICE_DOCTOR if g["role"] == "doctor" else VOICE_PATIENT
            voice_settings = json.dumps({
                "stability": 0.55 if g["role"] == "doctor" else 0.45,
                "similarity_boost": 0.80,
                "style": 0.15,
                "use_speaker_boost": True,
            })

            print(f"  [{idx + 1}/{len(groups)}] STS {g['role']} ({g['start']:.1f}s-{g['end']:.1f}s)...", flush=True)
            converted_seg = None
            for attempt in range(2):
                try:
                    resp = client.post(
                        f"https://api.elevenlabs.io/v1/speech-to-speech/{voice_id}",
                        headers={"xi-api-key": ELEVENLABS_KEY},
                        params={"output_format": "mp3_44100_128"},
                        data={
                            "model_id": "eleven_multilingual_sts_v2",
                            "voice_settings": voice_settings,
                            "remove_background_noise": "true",
                        },
                        files={"audio": ("seg.wav", wav_bytes, "audio/wav")},
                    )
                    if resp.status_code == 200 and len(resp.content) > 500:
                        converted_seg = AudioSegment.from_file(io.BytesIO(resp.content), format="mp3")
                        converted_seg = converted_seg.set_frame_rate(24000).set_channels(1)
                        converted_seg = normalize_dbfs(converted_seg, -18.0)
                        break
                    else:
                        print(f"    -> HTTP {resp.status_code}: {resp.text[:180]}")
                except Exception as exc:
                    print(f"    -> Lỗi thử lần {attempt + 1}: {exc}")
                time.sleep(1.0)

            if converted_seg is None:
                # Fallback cục bộ nếu 1 đoạn bị lỗi API
                converted_seg = chunk.set_frame_rate(24000).set_channels(1)

            if len(final_audio) > 0:
                pause_ms = 350 if idx > 0 and groups[idx - 1]["role"] == g["role"] else 500
                final_audio += AudioSegment.silent(duration=pause_ms, frame_rate=24000)
            final_audio += converted_seg

    final_audio.export(str(out_path), format="wav")
    print(f"[Method 1] Xong -> {out_path} ({len(final_audio) / 1000:.1f}s)")
    return out_path


def _ffmpeg_shift_voice(in_wav: str, out_wav: str, factor: float, low_boost_db: float = 3.0):
    """
    Dịch đồng thời cao độ (pitch) & âm sắc (formant) bằng ffmpeg asetrate + atempo.
    factor < 1.0 (ví dụ 0.89, 0.82) tạo giọng nam trầm và lớn tuổi tự nhiên, giữ nguyên tốc độ nói.
    """
    sr = 24000
    new_rate = int(sr * factor)
    tempo = round(1.0 / factor, 5)
    af = (
        f"aresample={sr},"
        f"asetrate={new_rate},"
        f"aresample={sr},"
        f"atempo={tempo},"
        f"highpass=f=75,"
        f"equalizer=f=180:width_type=o:width=1.5:g={low_boost_db},"
        f"equalizer=f=3200:width_type=o:width=1.5:g=-2.0"
    )
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-i", in_wav,
        "-af", af,
        "-ar", str(sr), "-ac", "1",
        out_wav,
    ]
    subprocess.run(cmd, check=True)


def _align_length(arr: np.ndarray, target_len: int) -> np.ndarray:
    """Căn chỉnh chính xác độ dài mảng âm thanh về target_len bằng nội suy tuyến tính."""
    if len(arr) == target_len:
        return arr
    if len(arr) == 0:
        return np.zeros(target_len, dtype=np.float32)
    x_old = np.linspace(0.0, 1.0, len(arr))
    x_new = np.linspace(0.0, 1.0, target_len)
    return np.interp(x_new, x_old, arr).astype(np.float32)


def run_method2_offline_dsp(
    audio_path: Path,
    groups: List[Dict[str, Any]],
    *,
    strong: bool = False,
    medium: bool = False,
    out_filename: str = "",
) -> Path:
    """
    Phương pháp 2 (Full-Track Continuous Blending + Cosine Crossfade):
    Tạo các track nguyên vẹn liên tục cả file bằng ffmpeg (hỗ trợ 2 hoặc 3 người nói),
    sau đó trộn mượt bằng mặt nạ Cosine Crossfade tại trung điểm khoảng nghỉ giữa các lượt nói.
    """
    sr = 24000
    if out_filename:
        smooth_path = OUTPUT_DIR / out_filename
        out_path = None
    else:
        smooth_path = OUTPUT_DIR / "method2_offline_dsp_smooth.wav"
        out_path = OUTPUT_DIR / "method2_offline_dsp.wav"

    # Cấu hình biến đổi giọng (strong / medium / mild)
    if strong:
        mode_tag = " STRONG"
        profiles = {
            "doctor": (0.85, 4.0),
            "patient": (0.76, 5.0),
            "family": (1.14, 1.0),
            "other": (1.14, 1.0),
        }
    elif medium:
        mode_tag = " MEDIUM"
        profiles = {
            "doctor": (0.89, 3.0),
            "patient": (0.81, 3.5),
            "family": (1.11, 1.0),
            "other": (1.11, 1.0),
        }
    else:
        mode_tag = ""
        profiles = {
            "doctor": (0.91, 2.5),
            "patient": (0.83, 4.0),
            "family": (1.10, 1.0),
            "other": (1.10, 1.0),
        }

    # Sắp xếp các khối theo mốc thời gian tăng dần rồi mới gộp khối liền kề cùng vai
    sorted_groups = sorted(groups, key=lambda x: (float(x.get("start", 0.0)), float(x.get("end", 0.0))))
    role_blocks: List[Dict[str, Any]] = []
    for g in sorted_groups:
        r = g["role"] if g["role"] in profiles else "patient"
        if role_blocks and role_blocks[-1]["role"] == r:
            role_blocks[-1]["end"] = max(role_blocks[-1]["end"], float(g["end"]))
        else:
            role_blocks.append({"role": r, "start": float(g["start"]), "end": float(g["end"])})

    active_roles = sorted(list({b["role"] for b in role_blocks})) or ["doctor"]
    print(
        f"\n[Method 2 Smooth{mode_tag}] Full-Track Blending "
        f"({len(role_blocks)} khối, roles={active_roles})...",
        flush=True,
    )

    with tempfile.TemporaryDirectory() as tmpdir:
        base_wav = os.path.join(tmpdir, "base_24k.wav")
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(audio_path), "-ar", str(sr), "-ac", "1", base_wav],
            check=True,
        )
        orig_samples, _ = sf.read(base_wav, dtype="float32")
        if orig_samples.ndim > 1:
            orig_samples = np.mean(orig_samples, axis=1)
        n_samples = len(orig_samples)

        # Tạo track nguyên vẹn cho từng vai trò
        tracks: Dict[str, np.ndarray] = {}
        ref_rms = None
        for r in active_roles:
            factor, low_db = profiles[r]
            t_wav = os.path.join(tmpdir, f"track_{r}.wav")
            _ffmpeg_shift_voice(base_wav, t_wav, factor=factor, low_boost_db=low_db)
            arr, _ = sf.read(t_wav, dtype="float32")
            if arr.ndim > 1:
                arr = np.mean(arr, axis=1)
            arr = _align_length(arr, n_samples)
            rms = float(np.sqrt(np.mean(arr ** 2))) + 1e-8
            if ref_rms is None:
                ref_rms = rms
            else:
                arr = arr * (ref_rms / rms)
            tracks[r] = arr

        # Xây dựng trọng số trộn mượt cho từng track (tổng trọng số tại mọi thời điểm = 1.0)
        weights: Dict[str, np.ndarray] = {r: np.zeros(n_samples, dtype=np.float32) for r in active_roles}
        if not role_blocks:
            weights[active_roles[0]][:] = 1.0
        else:
            first_role = role_blocks[0]["role"]
            weights[first_role][:] = 1.0

            for i in range(len(role_blocks) - 1):
                curr_b = role_blocks[i]
                next_b = role_blocks[i + 1]
                r0, r1 = curr_b["role"], next_b["role"]
                if r0 == r1:
                    continue

                gap_s = max(0.0, next_b["start"] - curr_b["end"])
                mid_s = (curr_b["end"] + next_b["start"]) / 2.0
                fade_s = min(0.22, max(0.04, gap_s * 0.6))

                f_start = max(0, int((mid_s - fade_s / 2.0) * sr))
                f_end = min(n_samples, int((mid_s + fade_s / 2.0) * sr))

                if f_end > f_start:
                    t_ramp = np.linspace(0.0, np.pi, f_end - f_start, dtype=np.float32)
                    blend = 0.5 * (1.0 - np.cos(t_ramp))
                    for r in active_roles:
                        if r == r0:
                            weights[r][f_start:f_end] = 1.0 - blend
                        elif r == r1:
                            weights[r][f_start:f_end] = blend
                        else:
                            weights[r][f_start:f_end] = 0.0
                if f_end < n_samples:
                    for r in active_roles:
                        weights[r][f_end:] = 1.0 if r == r1 else 0.0

        # Trộn liên tục và giới hạn đỉnh tránh clipping
        mixed = np.zeros(n_samples, dtype=np.float32)
        for r in active_roles:
            mixed += weights[r] * tracks[r]

        peak = float(np.max(np.abs(mixed))) + 1e-8
        if peak > 0.92:
            mixed = mixed * (0.92 / peak)

        sf.write(str(smooth_path), mixed, sr, subtype="PCM_16")
        if out_path is not None:
            sf.write(str(out_path), mixed, sr, subtype="PCM_16")

    print(f"[Method 2 Smooth] Xong -> {smooth_path} ({n_samples / sr:.1f}s)", flush=True)
    return smooth_path


def run_method3_tts_clean(groups: List[Dict[str, Any]]) -> Path:
    """Phương pháp 3: Đọc lại từ Transcript bằng 2 giọng Nam Việt Nam (ElevenLabs Multilingual v2)."""
    out_path = OUTPUT_DIR / "method3_tts_clean.wav"
    print(f"\n[Method 3] ElevenLabs Multilingual v2 TTS ({len(groups)} khối hội thoại)...")

    if not ELEVENLABS_KEY:
        raise RuntimeError("Thiếu ELEVENLABS_STT_KEY trong .env")

    final_audio = AudioSegment.silent(duration=0, frame_rate=24000)
    timeout_cfg = httpx.Timeout(connect=15.0, read=60.0, write=20.0, pool=15.0)

    with httpx.Client(timeout=timeout_cfg) as client:
        for idx, g in enumerate(groups):
            text = g["text"].strip()
            if not text:
                continue

            voice_candidates = VOICE_DOCTOR_CANDIDATES if g["role"] == "doctor" else [VOICE_PATIENT]
            print(f"  [{idx + 1}/{len(groups)}] TTS {g['role']}: {text[:55]}...", flush=True)

            seg_audio = None
            for vid in voice_candidates:
                try:
                    resp = client.post(
                        f"https://api.elevenlabs.io/v1/text-to-speech/{vid}",
                        headers={
                            "xi-api-key": ELEVENLABS_KEY,
                            "Content-Type": "application/json",
                        },
                        params={"output_format": "mp3_44100_128"},
                        json={
                            "text": text,
                            "model_id": "eleven_multilingual_v2",
                            "voice_settings": {
                                "stability": 0.55 if g["role"] == "doctor" else 0.45,
                                "similarity_boost": 0.78,
                                "style": 0.15,
                                "use_speaker_boost": True,
                            },
                        },
                    )
                    if resp.status_code == 200 and len(resp.content) > 500:
                        seg_audio = AudioSegment.from_file(io.BytesIO(resp.content), format="mp3")
                        seg_audio = seg_audio.set_frame_rate(24000).set_channels(1)
                        seg_audio = normalize_dbfs(seg_audio, -18.0)
                        break
                    else:
                        print(f"    -> Voice {vid} HTTP {resp.status_code}: {resp.text[:140]}")
                except Exception as exc:
                    print(f"    -> Voice {vid} lỗi: {exc}")
                time.sleep(0.5)

            if seg_audio is not None:
                if len(final_audio) > 0:
                    pause_ms = 320 if idx > 0 and groups[idx - 1]["role"] == g["role"] else 520
                    final_audio += AudioSegment.silent(duration=pause_ms, frame_rate=24000)
                final_audio += seg_audio

    final_audio.export(str(out_path), format="wav")
    print(f"[Method 3] Xong -> {out_path} ({len(final_audio) / 1000:.1f}s)")
    return out_path


def _extract_room_noise_track(audio_path: Path, groups: List[Dict[str, Any]], target_len: int, sr: int = 24000) -> np.ndarray:
    """
    Trích xuất tiếng ồn nền thật (room tone) từ các khoảng không có tiếng người nói
    trong file audio gốc, rồi ghép lặp mượt (cosine crossfade 150ms) thành track dài target_len.
    """
    with tempfile.TemporaryDirectory() as tmpdir:
        base_wav = os.path.join(tmpdir, "orig_24k.wav")
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(audio_path), "-ar", str(sr), "-ac", "1", base_wav],
            check=True,
        )
        orig, _ = sf.read(base_wav, dtype="float32")
        if orig.ndim > 1:
            orig = np.mean(orig, axis=1)

    n = len(orig)
    speech_mask = np.zeros(n, dtype=bool)
    pad = int(0.18 * sr)
    for g in groups:
        s = max(0, int(float(g.get("start", 0.0)) * sr) - pad)
        e = min(n, int(float(g.get("end", 0.0)) * sr) + pad)
        speech_mask[s:e] = True

    # Thu thập các đoạn im lặng / nền phòng >= 0.30s ngoài vùng nói
    noise_clips: List[np.ndarray] = []
    min_clip = int(0.30 * sr)
    i = 0
    while i < n:
        if not speech_mask[i]:
            j = i
            while j < n and not speech_mask[j]:
                j += 1
            if j - i >= min_clip:
                seg = orig[i:j]
                # Bỏ qua nếu vô tình có tiếng động quá lớn / dính giọng
                if float(np.sqrt(np.mean(seg ** 2))) < 0.06:
                    noise_clips.append(seg)
            i = j
        else:
            i += 1

    # Fallback: nếu ít khoảng nghỉ dài, lấy 15% khung 250ms có RMS thấp nhất trong toàn file
    if sum(len(c) for c in noise_clips) < int(2.5 * sr):
        win = int(0.25 * sr)
        frames = [(float(np.sqrt(np.mean(orig[k:k + win] ** 2))), orig[k:k + win]) for k in range(0, n - win, win)]
        frames.sort(key=lambda x: x[0])
        take = max(8, len(frames) // 7)
        noise_clips = [f[1] for f in frames[:take] if f[0] > 1e-5]

    if not noise_clips:
        return np.zeros(target_len, dtype=np.float32)

    # Ghép lặp mượt bằng cosine crossfade 120ms để không có điểm giật/khựng
    xfade = int(0.12 * sr)
    out = np.zeros(target_len + sr, dtype=np.float32)
    pos = 0
    clip_idx = 0
    while pos < target_len:
        clip = noise_clips[clip_idx % len(noise_clips)]
        clip_idx += 1
        c_len = len(clip)
        if c_len <= xfade * 2:
            continue
        if pos == 0:
            end_p = min(len(out), c_len)
            out[:end_p] = clip[:end_p]
            pos = end_p
        else:
            start_p = pos - xfade
            end_p = min(len(out), start_p + c_len)
            actual_len = end_p - start_p
            if actual_len <= xfade:
                break
            ramp = 0.5 * (1.0 - np.cos(np.linspace(0.0, np.pi, xfade, dtype=np.float32)))
            out[start_p:start_p + xfade] = out[start_p:start_p + xfade] * (1.0 - ramp) + clip[:xfade] * ramp
            out[start_p + xfade:end_p] = clip[xfade:actual_len]
            pos = end_p

    return out[:target_len]


def run_method4_tts_with_orig_noise(
    audio_path: Path,
    groups: List[Dict[str, Any]],
    *,
    out_filename: str = "",
    female_doctor: bool = False,
    all_female_pro: bool = False,
) -> Path:
    """
    Phương pháp 4:
    - Tạo giọng đọc chuẩn Việt Nam (hết lơ lớ) bằng ElevenLabs model bản địa (eleven_turbo_v2_5 + language_code='vi')
      giữ nguyên văn 100% lời thoại gốc.
    - Hỗ trợ all_female_pro=True (3 giọng Professional Verified 'vi': Nhu, Nhung, Huyen),
      female_doctor=True (BS Mai - Nữ), hoặc mặc định nam (BS Tri).
    - Cân chỉnh màu âm phòng khám (acoustic matching) và hòa trộn tiếng ồn nền thật trích từ audio gốc.
    """
    out_path = OUTPUT_DIR / (out_filename or "method4_elevenlabs_tts_with_noise.wav")
    sr = 24000
    if all_female_pro:
        doc_tag = "All Female Pro (BS: Nhu, BN: Nhung, NN: Huyen)"
    elif female_doctor:
        doc_tag = "Nữ (BS Mai)"
    else:
        doc_tag = "Nam (BS Tri)"
    print(f"\n[Method 4] ElevenLabs Native VI TTS [{doc_tag}] + Real Room Noise ({len(groups)} khối)...", flush=True)

    if not ELEVENLABS_KEY:
        raise RuntimeError("Thiếu ELEVENLABS_STT_KEY trong .env")

    if all_female_pro:
        # 100% Professional Voice Clones (10/10 verified_languages: 'vi')
        doc_voices = ["A5w1fw5x0uXded1LDvZp", "0ggMuQ1r9f9jqBu50nJn", "X0V9HEDEuaVhVqzVPUKM"]  # Nhu -> Thắm -> Giang
        pat_voices = ["jpmnSYDOADVEpZksbLmc", "foH7s9fX31wFFH2yqrFa", "HAAKLJlaJeGl18MKHYeg"]  # Nhung (Bắc, trung niên) -> Huyen -> Trang
        fam_voices = ["foH7s9fX31wFFH2yqrFa", "0ggMuQ1r9f9jqBu50nJn", "HAAKLJlaJeGl18MKHYeg"]  # Huyen -> Thắm -> Trang
    elif female_doctor:
        doc_voices = ["rIKcaLDxZDhn0PESi4uq", "jpmnSYDOADVEpZksbLmc", "0ggMuQ1r9f9jqBu50nJn"]
        pat_voices = ["ApLUrrV0E6wpvq66Cz8B", "3dzbGqMm0n3OzdEspohl"]
        fam_voices = ["oCs6wGSlB5krvqJfeYA1", "fcY7kbNzIzWnYoSxexOY"]
    else:
        doc_voices = ["dVaQiyVCo5DiqrDJy0gt", "KJmTHSk3TjHp87WObL98", "JYT6xPLD3LGl0ui3YXNq"]
        pat_voices = ["ApLUrrV0E6wpvq66Cz8B", "3dzbGqMm0n3OzdEspohl"]
        fam_voices = ["fcY7kbNzIzWnYoSxexOY", "oCs6wGSlB5krvqJfeYA1", "jpmnSYDOADVEpZksbLmc"]
    tts_models = ["eleven_turbo_v2_5", "eleven_flash_v2_5"]

    tts_track = AudioSegment.silent(duration=350, frame_rate=sr)
    timeout_cfg = httpx.Timeout(connect=15.0, read=60.0, write=20.0, pool=15.0)
    total_non_empty = 0
    rendered_count = 0

    with httpx.Client(timeout=timeout_cfg) as client:
        for idx, g in enumerate(groups):
            text = (g.get("text") or "").strip()
            if not text:
                continue
            total_non_empty += 1

            if g["role"] == "doctor":
                v_list = doc_voices
            elif g["role"] == "family":
                v_list = fam_voices
            else:
                v_list = pat_voices
            print(f"  [{idx + 1}/{len(groups)}] M4 {g['role']}: {text[:55]}...", flush=True)

            seg_audio = None
            for vid in v_list:
                for model_id in tts_models:
                    for attempt in range(3):
                        try:
                            resp = client.post(
                                f"https://api.elevenlabs.io/v1/text-to-speech/{vid}",
                                headers={
                                    "xi-api-key": ELEVENLABS_KEY,
                                    "Content-Type": "application/json",
                                },
                                params={"output_format": "mp3_44100_128"},
                                json={
                                    "text": text,
                                    "model_id": model_id,
                                    "language_code": "vi",
                                    "voice_settings": {
                                        "stability": 0.62 if g["role"] == "doctor" else 0.55,
                                        "similarity_boost": 0.82,
                                        "style": 0.05,
                                        "use_speaker_boost": True,
                                    },
                                },
                            )
                            if resp.status_code == 200 and len(resp.content) > 400:
                                seg_audio = AudioSegment.from_file(io.BytesIO(resp.content), format="mp3")
                                seg_audio = seg_audio.set_frame_rate(sr).set_channels(1)
                                seg_audio = normalize_dbfs(seg_audio, -18.5)
                                break
                            elif resp.status_code in (401, 403, 404):
                                print(f"    -> {vid}/{model_id} HTTP {resp.status_code}: {resp.text[:140]}")
                                break
                            else:
                                print(f"    -> {vid}/{model_id} lần {attempt + 1} HTTP {resp.status_code}: {resp.text[:120]}")
                        except Exception as exc:
                            print(f"    -> {vid}/{model_id} lần {attempt + 1} lỗi: {exc}")
                        time.sleep(0.6)
                    if seg_audio is not None:
                        break
                if seg_audio is not None:
                    break

            if seg_audio is not None:
                rendered_count += 1
                if len(tts_track) > 350:
                    pause_ms = 280 if idx > 0 and groups[idx - 1]["role"] == g["role"] else 480
                    tts_track += AudioSegment.silent(duration=pause_ms, frame_rate=sr)
                tts_track += seg_audio

    print(f"  -> Đã đọc đầy đủ {rendered_count}/{total_non_empty} khối lời thoại gốc.", flush=True)

    tts_track += AudioSegment.silent(duration=450, frame_rate=sr)

    with tempfile.TemporaryDirectory() as tmpdir:
        raw_tts_wav = os.path.join(tmpdir, "tts_raw.wav")
        room_tts_wav = os.path.join(tmpdir, "tts_room.wav")
        tts_track.export(raw_tts_wav, format="wav")

        # Cân chỉnh màu âm phòng khám (bớt sắc lạnh studio để hòa quyện với tiếng ồn nền gốc)
        af = (
            "highpass=f=90,"
            "lowpass=f=7200,"
            "equalizer=f=220:width_type=o:width=1.5:g=1.5,"
            "equalizer=f=4500:width_type=o:width=1.5:g=-2.5,"
            "aecho=0.8:0.88:18:0.08"
        )
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", raw_tts_wav, "-af", af, "-ar", str(sr), "-ac", "1", room_tts_wav],
            check=True,
        )

        tts_samples, _ = sf.read(room_tts_wav, dtype="float32")
        if tts_samples.ndim > 1:
            tts_samples = np.mean(tts_samples, axis=1)

        # Trích tiếng ồn nền thật từ chính audio gốc
        noise_samples = _extract_room_noise_track(audio_path, groups, len(tts_samples), sr=sr)

        # Hòa trộn tiếng ồn nền ở mức SNR ~19 dB (nghe thật như phòng khám, không ảnh hưởng ASR)
        tts_rms = float(np.sqrt(np.mean(tts_samples ** 2))) + 1e-8
        noise_rms = float(np.sqrt(np.mean(noise_samples ** 2))) + 1e-8
        if noise_rms > 1e-6:
            target_noise_rms = tts_rms * (10.0 ** (-19.0 / 20.0))
            noise_scaled = noise_samples * (target_noise_rms / noise_rms)
            mixed = tts_samples + noise_scaled
        else:
            mixed = tts_samples

        peak = float(np.max(np.abs(mixed))) + 1e-8
        if peak > 0.92:
            mixed = mixed * (0.92 / peak)

        sf.write(str(out_path), mixed, sr, subtype="PCM_16")

    print(f"[Method 4] Xong -> {out_path} ({len(tts_samples) / sr:.1f}s)", flush=True)
    return out_path


def diarize_only_groups(audio_path: Path) -> List[Dict[str, Any]]:
    """Tách nhanh phân đoạn người nói bằng NeMo Sortformer (không cần ASR/LLM)."""
    from src.services.diarization_service import DiarizationService
    print(f"[Diar Only] Đang chạy NeMo Sortformer trên {audio_path.name}...", flush=True)
    diar = DiarizationService()
    segments = diar.diarize(str(audio_path))
    segments.sort(key=lambda s: (float(s.start), float(s.end)))
    print(f"  -> Tách được {len(segments)} phân đoạn.", flush=True)

    spk_map: Dict[str, str] = {}
    role_order = ["doctor", "patient", "other"]
    groups: List[Dict[str, Any]] = []
    for seg in segments:
        spk = str(getattr(seg, "speaker_id", "speaker_0")).strip().lower()
        if spk not in spk_map:
            spk_map[spk] = role_order[min(len(spk_map), len(role_order) - 1)]
        groups.append({
            "role": spk_map[spk],
            "start": round(float(seg.start), 3),
            "end": round(float(seg.end), 3),
            "text": "",
        })
    print(f"  -> Ánh xạ người nói: {spk_map}", flush=True)
    return groups


async def main():
    def _arg_val(flag: str, default: str = "") -> str:
        if flag in sys.argv:
            i = sys.argv.index(flag)
            if i + 1 < len(sys.argv):
                return sys.argv[i + 1].strip()
        return default

    input_path = Path(_arg_val("--input")) if _arg_val("--input") else INPUT_AUDIO
    out_name = _arg_val("--out-name")
    only = _arg_val("--only").lower() or None
    strong = "--strong" in sys.argv
    medium = "--medium" in sys.argv
    diar_only = "--diar-only" in sys.argv
    female_doctor = "--female-doctor" in sys.argv
    all_female_pro = "--all-female-pro" in sys.argv

    if not input_path.exists():
        raise FileNotFoundError(f"Không tìm thấy file đầu vào: {input_path}")

    print(f"=== XỬ LÝ ĐỔI GIỌNG DEMO: {input_path.name} ===")
    if diar_only:
        groups = diarize_only_groups(input_path)
    else:
        labeled_turns = await step0_diarize_and_label(input_path)
        groups = group_consecutive_turns(labeled_turns)

    doc_cnt = sum(1 for g in groups if g["role"] == "doctor")
    pat_cnt = sum(1 for g in groups if g["role"] == "patient")
    oth_cnt = sum(1 for g in groups if g["role"] == "other")
    print(f"Tổng cộng {len(groups)} khối hội thoại (Spk1/Doctor: {doc_cnt}, Spk2/Patient: {pat_cnt}, Spk3/Other: {oth_cnt}).")

    if only in (None, "method2", "2"):
        out_f = run_method2_offline_dsp(input_path, groups, strong=strong, medium=medium, out_filename=out_name)
        print(f"  -> File kết quả: {out_f} ({out_f.stat().st_size / 1024:.1f} KB)")
    if only in (None, "method1", "1"):
        run_method1_elevenlabs_sts(input_path, groups)
    if only in (None, "method3", "3"):
        run_method3_tts_clean(groups)
    if only in (None, "method4", "4"):
        out_f4 = run_method4_tts_with_orig_noise(
            input_path, groups, out_filename=out_name, female_doctor=female_doctor, all_female_pro=all_female_pro
        )
        print(f"  -> File kết quả: {out_f4} ({out_f4.stat().st_size / 1024:.1f} KB)")

    print("\n=== HOÀN TẤT ===")


if __name__ == "__main__":
    asyncio.run(main())
