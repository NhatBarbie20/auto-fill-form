# 02. Hệ Thống AI: ASR, Diarization, LLM, K-SOAP & Offline NLP

Hệ thống AI của dự án thực hiện chuỗi xử lý hoàn chỉnh từ **tín hiệu âm thanh thô** đến **dữ liệu bệnh án có cấu trúc 19 trang** và **phiếu tóm tắt K-SOAP**, đồng thời đảm bảo khả năng hoạt động dự phòng khi ngoại tuyến hoặc thiếu API Key.

---

## 1. Các Luồng Xử Lý Audio-to-EMR

### 1.1. Luồng Khám Trực Tiếp Bằng Micro (`WS /ws/doctor-live-exam`)

Bàn khám desktop, mobile và cuộc họp dùng chung [live_mic.js](../src/static/js/common/live_mic.js): thu âm `16kHz mono` bằng `AudioContext` + `ScriptProcessorNode`, cắt câu bằng VAD theo năng lượng rồi gửi từng câu dạng WAV.

- **Ngắt câu:** im lặng 400 ms. Nói liên tục quá 8 giây thì cắt tại chỗ nhỏ tiếng nhất trong 1,5 giây cuối, phần còn lại thuộc câu sau.
- **Ngưỡng:** lấy từ cài đặt VAD (`mediai_vad_sensitivity`), tự nâng theo tiếng ồn nền. Giữ lại 300 ms trước khi phát hiện tiếng nói.
- **Mất kết nối (bàn khám desktop/mobile):** `LiveSocket` giữ các câu chưa được server xác nhận (`audio_ack`), tự kết nối lại với `resume=1` và gửi lại. Server bỏ qua câu trùng theo `seq`, nối tiếp lời thoại và file ghi âm cũ. Cuộc họp chưa có cơ chế này.
- **Lỗi micro / STT:** hiển thị cho người dùng; server gửi `asr_error` khi không nhận dạng được.

```mermaid
sequenceDiagram
    participant C as "Client (doctor_audio.js / VAD 16kHz)"
    participant WS as "WS /ws/doctor-live-exam"
    participant ASR as "ASRService.decode_waveform"
    participant LLM as "PainRecordLLMService"
    participant DB as "SQLite (mediai.db)"

    C->>WS: Kết nối kèm patient_id & encounter_id
    loop Mỗi lượt nói (<= 8s)
        C->>WS: Binary WAV 16kHz mono
        WS->>WS: Ghi nối vào outputs/recordings/{encounter_id}.wav
        WS->>ASR: Giải mã tiếng Việt trong worker thread
        ASR-->>WS: Text lượt thoại
        WS->>DB: Autosave draft (transcript_turns, audio_duration)
        WS-->>C: event "turn_finalized"
        alt Có câu mới và đã qua 20s từ lần gọi trước (heartbeat)
            WS-->>C: event "extraction_started"
            WS->>LLM: extract_and_chat (hội thoại tích lũy)
            LLM-->>WS: updates + message + provider
            WS->>WS: Gắn câu bằng chứng (attach_evidence)
            WS->>DB: Autosave draft (form_data cập nhật)
            WS-->>C: event "form_extracted"
        end
    end
    C->>WS: {"action": "final_flush"}
    WS->>LLM: Trích xuất lần cuối các lượt còn lại
    WS->>DB: Autosave draft lần cuối
    WS-->>C: event "exam_completed"
    C->>C: Tự động gọi KsoapPanel.generate()
```

### 1.2. Luồng Tải File Audio 3 Bước + K-SOAP (`POST /api/v1/pipeline/*`)

Khi bác sĩ tải lên file âm thanh (`.wav`, `.mp3`, `.m4a`, `.ogg`, `.aac`, `.flac`, `.webm`), frontend gọi tuần tự 4 API trong [pipeline_router.py](../src/routers/pipeline_router.py):

```mermaid
flowchart LR
    F["File Audio tải lên"] --> S1["1. POST /asr (Chuẩn hóa 16kHz + Sortformer Diarization + ASR)"]
    S1 --> S2["2. POST /role-assign (Phân vai consultant / customer / family)"]
    S2 --> S3["3. POST /extract-form (Trích xuất 19 trang + câu bằng chứng source_turn_ids)"]
    S3 --> S4["4. POST /ksoap-summary (Sinh phiếu tóm tắt K-SOAP Trang 2)"]
```

Ngoài ra, endpoint `POST /api/v1/pipeline/asr-stream` cung cấp luồng `text/event-stream` (SSE) chia chunk nhỏ liên tục thông qua `asr_service.stream_transcribe_and_extract()`.

### 1.3. Luồng Meeting Studio (`/meeting`)

1. **Chế độ thu âm trực tiếp (`WS /api/v1/pipeline/ws/meeting-live`)**:
   - Mỗi chunk WAV gửi lên được xử lý đồng thời bởi `StreamingSortformerSession.identify_speaker_for_turn()` (cửa sổ trượt 45 giây) và `ASRService.decode_waveform()`.
   - Khi nhận `{"action": "stop"}` hoặc `{"action": "final_flush"}`, server gọi `generate_meeting_summary(session_turns)` và phát sự kiện `summary_ready`.
2. **Chế độ tải file audio**:
   - Gọi `POST /api/v1/pipeline/asr` lấy `raw_turns`, sau đó gọi `POST /api/v1/pipeline/meeting-summary`.
   - Cấu trúc tóm tắt gồm: `title`, `overview`, `speaker_roles`, `key_points` (kèm `source_turn_id` để click highlight câu gốc), `decisions`, `action_items`. Nếu mọi LLM đều lỗi hoặc thiếu key, hệ thống chạy `_fallback_meeting_summary()` dựa trên từ khóa tiếng Việt.

---

## 2. Hệ Thống Nhận Dạng Giọng Nói Đa Engine (`asr_service.py`)

[asr_service.py](../src/services/asr_service.py) hỗ trợ 4 engine nhận dạng giọng nói tiếng Việt và cho phép chuyển nóng tại runtime qua `GET/POST /api/v1/settings/asr`:

| Engine ID | Tên hiển thị | Cơ chế chạy | Vị trí / Cấu hình | Ghi chú vận hành |
| :--- | :--- | :--- | :--- | :--- |
| `elevenlabs` | ElevenLabs Scribe (`scribe_v1`) | Cloud STT REST API (`https://api.elevenlabs.io/v1/speech-to-text`, `language_code="vi"`) | Biến môi trường `USE_ELEVENLABS` / `use_elevenlabs` + `ELEVENLABS_STT_KEY` (hoặc `ELEVENLABS_API_KEY`) | Được chọn làm mặc định nếu `USE_ELEVENLABS=true` và có key; khi lỗi/timeout tự fallback sang `zipformer`; có căn chỉnh mốc thời gian theo word-level timestamps với Sortformer |
| `zipformer` | Zipformer-30M (RNNT) | Local `sherpa-onnx` (`OfflineRecognizer.from_transducer`, CPU) | `models/zipformer/` (`int8` hoặc `fp32` + `tokens.txt`) | Mặc định offline nếu `ASR_DEFAULT_MODEL=zipformer` hoặc không bật ElevenLabs |
| `gipformer` | Gipformer-65M (RNNT) | Local `sherpa-onnx` (`OfflineRecognizer.from_transducer`, CPU) | `models/gipformer/` (`encoder/decoder/joiner[.int8].onnx` + `tokens.txt`) | Mô hình 65M tham số từ G-Group AI Lab |
| `gipformer_server` | Gipformer-65M (Server Thinklabs) | Thinklabs Voice API (`/stt/v1/transcribe`, `/stt/v1/transcribe-batch`) qua `voice_api_client.py` | `VOICE_API_KEY`, `VOICE_API_BASE_URL` (tùy chọn) | Micro trực tiếp gửi từng câu, file ghi âm gửi theo lô 32 đoạn; khi lỗi tự fallback sang `gipformer` local rồi `zipformer` |

Transcript của `zipformer`, `gipformer` và `gipformer_server` được chuyển về chữ thường bằng `to_lowercase_transcript()`; ElevenLabs giữ nguyên vì đã viết hoa đúng.

> [!NOTE]
> Trong kho lưu trữ hiện tại, thư mục `models/` mới chỉ chứa `models/gipformer/tokens.txt` (chưa có các file trọng số `.onnx`). Nếu chạy hoàn toàn offline, cần tải đầy đủ model vào `models/zipformer/` hoặc `models/gipformer/`.

---

## 3. Phân Tách Người Nói (Diarization) & Voiceprint Fallback

### 3.1. NVIDIA NeMo Sortformer ([diarization_service.py](../src/services/diarization_service.py))
- Sử dụng `SortformerEncLabelModel`: ưu tiên nạp file local `models/diarization/diar_streaming_sortformer_4spk-v2.nemo`, nếu không có sẽ tải từ HuggingFace/NVIDIA pretrained (`nvidia/diar_streaming_sortformer_4spk-v2`). Tự động chọn CUDA nếu khả dụng, ngược lại chạy CPU.
- **Chế độ batch (`diarize`)**: Trả về danh sách `DiarSegment(speaker_id, start, end)` cho file audio đã chuẩn hóa `16kHz`.
- **Chế độ streaming (`StreamingSortformerSession`)**: Giữ buffer tối đa **45 giây** gần nhất (`_max_window_sec = 45.0`), chạy Sortformer trên cửa sổ trượt để xác định nhãn người nói cho lượt thoại mới nhất.

### 3.2. Voiceprint Fallback ([doctor_voiceprint_service.py](../src/services/doctor_voiceprint_service.py))
- Nếu NeMo Sortformer chưa cài hoặc lỗi khi chạy streaming, `StreamingSortformerSession` tự động chuyển sang `_identify_by_voiceprint()`:
  - Trích xuất đặc trưng âm học **40 MFCCs + delta + delta-delta** qua `torchaudio.transforms.MFCC`, tổng hợp mean/std thành vector chuẩn hóa L2 **128 chiều**.
  - Phân cụm online các người nói trong phiên dựa trên cosine similarity (ngưỡng mặc định `>= 0.90`).
- Dịch vụ `DoctorVoiceprintService` có sẵn hàm đăng ký mẫu giọng bác sĩ (`outputs/doctor_voiceprint.json`), tuy nhiên hiện chưa có router API hoặc màn hình UI để bác sĩ thu mẫu giọng trước.

---

## 4. Chuỗi Ưu Tiên LLM, Prompt Thời Gian & Offline NLP (`pain_record_llm.py`)

### 4.1. Chuỗi Fallback Tự Động Cho Trích Xuất 19 Trang & K-SOAP

Trong [pain_record_llm.py](../src/services/pain_record_llm.py), hàm `_default_provider_chain()` tự động chọn provider đầu tiên có API Key hợp lệ (trên 10 ký tự) theo thứ tự ưu tiên:

1. **`openrouter_gemini_2.5`**: OpenRouter — `google/gemini-2.5-flash` (biến `OPEN_ROUTER` hoặc `OPENROUTER_API_KEY`)
2. **`openrouter_deepseek`**: OpenRouter — `deepseek/deepseek-chat`
3. **`openrouter_gemini_3.8`**: OpenRouter — `google/gemini-3.8-flash`
4. **`google`**: Google Gemini REST API — `gemini-2.5-flash` (`GOOGLE_API_KEY`)
5. **`thinklabs`**: Thinklabs Gateway — mặc định `https://llm-gateway-ih2.thinklabs.com.vn/v1`, model `gemma-4-26b-a4b-it-4bit-MLX-VLM` (`THINKLABS_API_KEY`, `THINKLABS_API_BASE_URL`, `THINKLABS_MODEL_NAME`)
6. **`groq`**: Groq Cloud — `qwen/qwen3.6-27b` cho trích xuất form / K-SOAP (`GROQ_API_KEY`)
7. **`openai`**: OpenAI — `gpt-4o-mini` (`OPENAI_API_KEY`)
8. **Offline Fallback**: `_rule_based_fallback_extract()` dùng Regular Expression & đối sánh mẫu từ khóa y khoa.

> [!IMPORTANT]
> Lưu ý khác biệt nhỏ giữa các tác vụ LLM:
> - Tác vụ **Phân vai (`assign_roles`)** và **Tóm tắt cuộc họp (`generate_meeting_summary`)** sử dụng `qwen/qwen-2.5-72b-instruct` khi gọi Groq và **không** bao gồm OpenAI trong chuỗi fallback.
> - Nếu biến môi trường `MOCK=true` (mặc định trong `.env.example`), hai endpoint REST `POST /api/pain-record/extract` và `POST /api/v1/pipeline/extract-form` sẽ trả ngay dữ liệu mẫu từ `src/mock/demo_mock_form.json` thay vì gọi LLM; ngược lại, WebSocket `/ws/doctor-live-exam` không đọc biến `MOCK` và luôn gọi `llm_service.extract_and_chat()`.

### 4.2. Quy Tắc Prompt Lâm Sàng Chống Ảo Giác & Phân Trục Thời Gian

`SYSTEM_PROMPT` và `KSOAP_SYSTEM_PROMPT` trong `pain_record_llm.py` áp đặt các ràng buộc chặt chẽ:
- **Phân biệt 3 mốc thời gian**:
  - **(A) Quá khứ**: các lần khám trước (`seen_doctor_before`, `doctor_name_specialty`), mọi phẫu thuật cũ (`past_surgical_interventions`), kết quả chụp chiếu cũ (`explorations_and_results`), bảng lịch sử điều trị Trang 15 (`treatment_*_1..8`), thuốc đã ngừng dùng.
  - **(B) Hiện tại**: triệu chứng ngay tại buổi khám (Trang 3, 6, 7, 8), điểm đau hôm nay (`vas_current` — không lấy điểm đau trong quá khứ), thuốc đang dùng (`medications_and_dosage`), nhận định của bác sĩ đang khám (`main_syndrome`, `diagnostic_etiology`, `clinical_synthesis`). Chẩn đoán cũ của cơ sở khác không được gộp vào chẩn đoán hiện tại nếu bị bác sĩ hôm nay bác bỏ.
  - **(C) Kế hoạch**: đề xuất thủ thuật, lịch hẹn, chuyển khám (Trang 17, 18, 19).
- **Chống bịa thông tin**: Tuyệt đối không tự bịa `patient_name` hoặc `pid` nếu hội thoại không nhắc tới; không tự chấm điểm thang đo khi chưa hỏi đủ tiêu chí; giữ mốc thời gian tương đối theo đúng độ chi tiết thực tế (`NGÀY HÔM NAY` dùng để quy đổi mốc tương đối sang `DD/MM/YYYY` khi đủ dữ kiện).
- **Xử lý phát biểu nhạy cảm trong K-SOAP**: Ghi nguyên văn theo lời người bệnh nếu có biểu hiện chán sống, không tự nâng cấp thành thuật ngữ chẩn đoán tâm thần nặng hơn nếu bác sĩ không kết luận.

### 4.3. Offline Clinical NLP Fallback
Khi không có mạng hoặc chưa cấu hình API Key LLM:
- `_rule_based_fallback_extract()` bóc tách các trường cốt lõi: họ tên/tuổi/SĐT, sinh hiệu (huyết áp, mạch, SpO2, nhiệt độ), thang đau `VAS`, dị ứng thuốc, tính chất đau `DN4`, tiêu chuẩn `Budapest CRPS`, các nhóm `Beck BDI`, chẩn đoán và thuốc thường gặp.
- `_rule_based_role_assignment()` chấm điểm từ khóa xưng hô/câu hỏi lâm sàng để gán nhãn `consultant` (Bác sĩ), `customer` (Bệnh nhân) hoặc `family` (Người nhà).
