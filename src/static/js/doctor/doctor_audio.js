/**
 * Doctor Audio & Pipeline Controller — Non-Streaming Multi-Step Pipeline
 * Step 1 (ASR & Diarization) -> Step 2 (Role Assign) -> Step 3 (Extract Form 19 Trang)
 */

let examMediaRecorder = null;
let examAudioChunks = [];
let isExamRecording = false;

// ── Interactive Waveform Audio Player State ─────────────────────────────────
let activeUploadedAudio = null;
let activeUploadedAudioUrl = null;
let isUploadedAudioPlaying = false;

function escapeHtml(text) {
  if (!text) return '';
  return text
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}

function formatAudioTime(seconds) {
  if (isNaN(seconds) || seconds < 0) return '00:00';
  const m = Math.floor(seconds / 60);
  const s = Math.floor(seconds % 60);
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
}

// ── Multi-Speaker Styling Palettes & Label Helpers (Tông dịu mắt, không viền màu) ─
const SPEAKER_COLOR_PALETTES = [
  // 0: Bác sĩ / Speaker 1 — Tông Xanh dịu
  {
    textClass: 'text-blue-800 font-bold',
    dotClass: 'bg-blue-700',
    bubbleBg: 'bg-blue-50/70 text-slate-900',
    badgeBg: 'bg-blue-50 text-blue-800'
  },
  // 1: Bệnh nhân / Speaker 2 — Tông Vàng dịu
  {
    textClass: 'text-amber-800 font-bold',
    dotClass: 'bg-amber-700',
    bubbleBg: 'bg-amber-50/70 text-stone-900',
    badgeBg: 'bg-amber-50 text-amber-800'
  },
  // 2: Người nhà / Speaker 3 — Tông Xanh rêu dịu
  {
    textClass: 'text-teal-800 font-bold',
    dotClass: 'bg-teal-700',
    bubbleBg: 'bg-teal-50/50 text-slate-900',
    badgeBg: 'bg-teal-50 text-teal-800'
  },
  // 3: Người nói 4 — Tông Xám tím dịu
  {
    textClass: 'text-indigo-900 font-bold',
    dotClass: 'bg-indigo-700',
    bubbleBg: 'bg-indigo-50/40 text-slate-900',
    badgeBg: 'bg-indigo-50 text-indigo-800'
  },
  // 4+: Người nói 5+ — Tông Xám trung tính
  {
    textClass: 'text-gray-700 font-bold',
    dotClass: 'bg-gray-600',
    bubbleBg: 'bg-gray-100/80 text-gray-900',
    badgeBg: 'bg-gray-100 text-gray-800'
  }
];

function getTurnSpeakerDisplay(turn, speakerIndexMap = {}) {
  if (!turn) return { label: 'Speaker 1', ...SPEAKER_COLOR_PALETTES[0] };

  const rawName = turn.role_display || turn.speaker_id || turn.role || 'Speaker 1';
  const str = String(rawName).trim();
  const lower = str.toLowerCase();

  // Nhận diện vai trò tường minh (Bác sĩ / Bệnh nhân / Người nhà)
  if (lower === 'consultant' || lower === 'bác sĩ' || lower === 'doctor' || lower.includes('bác sĩ')) {
    return { label: 'Bác sĩ', ...SPEAKER_COLOR_PALETTES[0] };
  }
  if (lower === 'customer' || lower === 'bệnh nhân' || lower === 'patient' || lower.includes('bệnh nhân')) {
    return { label: 'Bệnh nhân', ...SPEAKER_COLOR_PALETTES[1] };
  }
  if (lower === 'family' || lower === 'relative' || lower === 'người nhà' || lower.includes('người nhà')) {
    return { label: 'Người nhà', ...SPEAKER_COLOR_PALETTES[2] };
  }

  // Tách chỉ số người nói từ chuỗi (Speaker 1 -> 0, Speaker 2 -> 1, Speaker 0 -> 0)
  const match = str.match(/\d+/);
  let idx = 0;
  if (match) {
    const num = parseInt(match[0], 10);
    idx = num > 0 ? num - 1 : 0;
  } else if (lower.includes('speaker a')) {
    idx = 0;
  } else if (lower.includes('speaker b')) {
    idx = 1;
  } else if (lower.includes('speaker c')) {
    idx = 2;
  } else if (lower.includes('speaker d')) {
    idx = 3;
  } else {
    if (!(str in speakerIndexMap)) {
      speakerIndexMap[str] = Object.keys(speakerIndexMap).length;
    }
    idx = speakerIndexMap[str];
  }

  const palette = SPEAKER_COLOR_PALETTES[idx % SPEAKER_COLOR_PALETTES.length];
  return {
    label: str,
    ...palette
  };
}

/**
 * Gom nhóm các lượt thoại (turns) liên tiếp của cùng một người nói thành một khối duy nhất
 * để hiển thị gộp trong một bong bóng chat (không làm thay đổi mảng turns gốc).
 */
function groupConsecutiveTurns(turns, speakerIndexMap = {}) {
  if (!Array.isArray(turns) || turns.length === 0) return [];

  const groups = [];
  for (const turn of turns) {
    if (!turn) continue;
    const text = String(turn.text || '').trim();
    if (!text) continue;

    const theme = getTurnSpeakerDisplay(turn, speakerIndexMap);
    const speakerKey = theme.label.trim().toLowerCase();
    const lastGroup = groups[groups.length - 1];

    if (lastGroup && lastGroup.speakerKey === speakerKey) {
      lastGroup.turns.push({ ...turn, text });
      if (turn.end !== undefined && turn.end !== null) {
        lastGroup.end = turn.end;
      }
    } else {
      groups.push({
        speakerKey,
        theme,
        start: turn.start,
        end: turn.end,
        turns: [{ ...turn, text }]
      });
    }
  }
  return groups;
}

// ── Setup & Bind Interactive Audio Waveform Player ──────────────────────────
function setupWaveformAudioPlayer(fileOrBlob, fileName = 'recording.wav') {
  stopAndResetWaveformAudio();

  try {
    activeUploadedAudioUrl = URL.createObjectURL(fileOrBlob);
    activeUploadedAudio = new Audio(activeUploadedAudioUrl);
  } catch (err) {
    console.error('Failed to create audio object:', err);
    return;
  }

  const container = document.getElementById('waveformContainer');
  const playIcon = document.getElementById('waveformPlayIcon');
  const timer = document.getElementById('audioPlaybackTimer');
  const nameBadge = document.getElementById('audioFileNameBadge');
  const statusBadge = document.getElementById('audioStatusBadge');

  if (container) {
    container.classList.add('has-audio');
  }
  if (nameBadge) {
    nameBadge.textContent = fileName || 'File ghi âm';
    nameBadge.title = fileName || 'File ghi âm';
  }
  if (statusBadge) {
    statusBadge.textContent = 'Sẵn sàng phát (Click để Play)';
  }
  if (playIcon) {
    playIcon.textContent = 'play_arrow';
  }

  activeUploadedAudio.addEventListener('loadedmetadata', () => {
    if (timer && activeUploadedAudio) {
      timer.textContent = `00:00 / ${formatAudioTime(activeUploadedAudio.duration)}`;
    }
  });

  activeUploadedAudio.addEventListener('timeupdate', () => {
    if (timer && activeUploadedAudio) {
      timer.textContent = `${formatAudioTime(activeUploadedAudio.currentTime)} / ${formatAudioTime(activeUploadedAudio.duration)}`;
    }
  });

  activeUploadedAudio.addEventListener('play', () => {
    isUploadedAudioPlaying = true;
    if (container) container.classList.add('playing');
    if (playIcon) playIcon.textContent = 'pause';
    if (statusBadge) statusBadge.textContent = 'Đang phát...';
  });

  activeUploadedAudio.addEventListener('pause', () => {
    isUploadedAudioPlaying = false;
    if (container) container.classList.remove('playing');
    if (playIcon) playIcon.textContent = 'play_arrow';
    if (statusBadge) statusBadge.textContent = 'Tạm dừng';
  });

  activeUploadedAudio.addEventListener('ended', () => {
    isUploadedAudioPlaying = false;
    if (container) container.classList.remove('playing');
    if (playIcon) playIcon.textContent = 'play_arrow';
    if (statusBadge) statusBadge.textContent = 'Đã phát xong';
    if (timer && activeUploadedAudio) {
      timer.textContent = `00:00 / ${formatAudioTime(activeUploadedAudio.duration)}`;
    }
  });
}

function togglePlayUploadedAudio() {
  if (!activeUploadedAudio) {
    showToast('Vui lòng tải lên tệp ghi âm hoặc thu âm để nghe lại.');
    return;
  }

  if (activeUploadedAudio.paused) {
    activeUploadedAudio.play().catch(e => {
      console.warn('Audio playback error:', e);
      showToast('Không thể phát tệp âm thanh: ' + e.message);
    });
  } else {
    activeUploadedAudio.pause();
  }
}

function stopAndResetWaveformAudio() {
  if (activeUploadedAudio) {
    activeUploadedAudio.pause();
    activeUploadedAudio.currentTime = 0;
    activeUploadedAudio = null;
  }
  if (activeUploadedAudioUrl) {
    URL.revokeObjectURL(activeUploadedAudioUrl);
    activeUploadedAudioUrl = null;
  }
  isUploadedAudioPlaying = false;

  const container = document.getElementById('waveformContainer');
  const playIcon = document.getElementById('waveformPlayIcon');
  const timer = document.getElementById('audioPlaybackTimer');
  const nameBadge = document.getElementById('audioFileNameBadge');
  const statusBadge = document.getElementById('audioStatusBadge');

  if (container) {
    container.classList.remove('has-audio', 'playing');
  }
  if (playIcon) playIcon.textContent = 'play_arrow';
  if (timer) timer.textContent = '00:00 / 00:00';
  if (nameBadge) {
    nameBadge.textContent = 'Chưa nạp audio';
    nameBadge.title = 'Chưa có file âm thanh';
  }
  if (statusBadge) statusBadge.textContent = 'Sẵn sàng';
}

function showToast(msg) {
  const t = document.getElementById('toast');
  if (!t) return;
  t.textContent = msg;
  t.classList.remove('opacity-0', 'translate-y-2', 'pointer-events-none');
  t.classList.add('opacity-100', 'translate-y-0');
  setTimeout(() => {
    t.classList.add('opacity-0', 'translate-y-2', 'pointer-events-none');
    t.classList.remove('opacity-100', 'translate-y-0');
  }, 4000);
}

// ── REALTIME LIVE MIC ENGINE VIA WEBSOCKET (/ws/doctor-live-exam) ───────────
let doctorLiveWs = null;
let liveAudioCtx = null;
let liveMicStream = null;
let liveProcessorNode = null;
let liveSpeechBuffer = [];
let liveSilenceStart = null;
let liveIsSpeaking = false;
let currentVadSensitivity = 75; // 0% - 100%
let vadEnergyThreshold = 0.010; // Active RMS threshold
const VAD_SILENCE_MS = 650;
const VAD_MAX_TURN_SEC = 10; // Nói liên tục quá 10s thì cắt cưỡng bức, không đợi khoảng lặng

function calculateVadRmsThreshold(percent) {
  const p = Math.max(0, Math.min(100, Number(percent) || 75));
  if (p <= 75) {
    // 0% -> 0.002, 75% -> 0.010
    return 0.002 + (p / 75) * 0.008;
  } else {
    // 75% -> 0.010, 100% -> 0.025
    return 0.010 + ((p - 75) / 25) * 0.015;
  }
}

function setLiveVadSensitivity(percent) {
  currentVadSensitivity = Math.max(0, Math.min(100, Number(percent) || 75));
  vadEnergyThreshold = calculateVadRmsThreshold(currentVadSensitivity);
  console.log(`[Audio VAD] 🎙️ Đã cập nhật độ nhạy VAD: ${currentVadSensitivity}% (Ngưỡng RMS: ${vadEnergyThreshold.toFixed(4)})`);
}

// Khôi phục thiết lập VAD từ localStorage nếu có
try {
  const savedVad = localStorage.getItem('mediai_vad_sensitivity');
  if (savedVad !== null) {
    setLiveVadSensitivity(savedVad);
  }
} catch (e) {}

function encodeWAV16kMono(samples, sampleRate = 16000) {
  const buffer = new ArrayBuffer(44 + samples.length * 2);
  const view = new DataView(buffer);

  function writeStr(offset, str) {
    for (let i = 0; i < str.length; i++) {
      view.setUint8(offset + i, str.charCodeAt(i));
    }
  }

  writeStr(0, 'RIFF');
  view.setUint32(4, 36 + samples.length * 2, true);
  writeStr(8, 'WAVE');
  writeStr(12, 'fmt ');
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true); // PCM
  view.setUint16(22, 1, true); // Mono
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  writeStr(36, 'data');
  view.setUint32(40, samples.length * 2, true);

  let offset = 44;
  for (let i = 0; i < samples.length; i++) {
    let s = Math.max(-1, Math.min(1, samples[i]));
    view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7FFF, true);
    offset += 2;
  }

  return new Blob([view], { type: 'audio/wav' });
}

function setLiveStatus(text, dotClass = 'bg-primary') {
  const label = document.getElementById('micStatusLabel');
  const dot = document.getElementById('micStatusDot');
  if (label) label.textContent = text;
  if (dot && dotClass) {
    dot.className = `w-2 h-2 rounded-full ${dotClass}`;
  }
}

function animateWaveformBarsLive(rms) {
  const bars = document.querySelectorAll('.waveform-bar');
  if (!bars || bars.length === 0) return;
  const scaled = Math.min(42, Math.max(4, Math.round(rms * 280)));
  bars.forEach((bar, idx) => {
    const factor = 0.5 + Math.sin(idx * 0.8) * 0.5;
    const h = Math.min(42, Math.max(4, Math.round(scaled * factor)));
    bar.style.height = `${h}px`;
    if (rms >= vadEnergyThreshold) {
      bar.classList.add('active');
    } else {
      bar.classList.remove('active');
    }
  });
}

function appendLiveTurnBubble(turn) {
  if (typeof markSessionDirty === 'function') {
    markSessionDirty();
  }

  // Giữ lại lời thoại của phiên ghi âm trực tiếp (dùng cho trang tổng hợp K-SOAP)
  if (turn && turn.text) {
    (window.currentLiveTranscriptTurns = window.currentLiveTranscriptTurns || []).push(turn);
  }

  const transcriptArea = document.getElementById('transcriptArea');
  if (!transcriptArea) return;

  const cleanText = String(turn?.text || '').trim();
  if (!cleanText) return;

  // Ẩn dòng thông báo khởi tạo nếu có
  const hint = document.getElementById('initialTranscriptHint');
  if (hint) hint.style.display = 'none';

  const timeStr = `${formatAudioTime(turn.start)} - ${formatAudioTime(turn.end)}`;
  console.log(`[DoctorLiveWS] 🎙️ Render câu thoại [${timeStr}]: "${cleanText}"`);

  // Chỉ gộp bong bóng live khi turn có định danh người nói rõ ràng và trùng với bong bóng liền trước
  const hasSpeaker = Boolean(turn.role_display || turn.speaker_id || turn.role);
  const theme = hasSpeaker ? getTurnSpeakerDisplay(turn) : null;
  const speakerKey = theme ? theme.label.trim().toLowerCase() : '';

  const indicator = document.getElementById('liveProcessingIndicator');
  const lastBubble = (indicator && indicator.parentNode === transcriptArea)
    ? indicator.previousElementSibling
    : transcriptArea.lastElementChild;

  if (
    hasSpeaker &&
    lastBubble &&
    lastBubble.dataset &&
    lastBubble.dataset.liveTurnBubble === '1' &&
    lastBubble.dataset.speakerKey === speakerKey
  ) {
    // Cập nhật mốc thời gian kết thúc
    const timeEl = lastBubble.querySelector('.live-turn-time');
    if (timeEl) {
      const startSec = parseFloat(lastBubble.dataset.startSec);
      const startLabel = isNaN(startSec) ? formatAudioTime(turn.start) : formatAudioTime(startSec);
      timeEl.textContent = `${startLabel} - ${formatAudioTime(turn.end)}`;
    }
    // Nối thêm nội dung lượt thoại vào cùng bong bóng
    const textBox = lastBubble.querySelector('.live-turn-text');
    if (textBox) {
      const span = document.createElement('span');
      span.id = `turn_${turn.id || Date.now()}`;
      span.textContent = cleanText;
      textBox.appendChild(document.createTextNode(' '));
      textBox.appendChild(span);
    }
    transcriptArea.scrollTop = transcriptArea.scrollHeight;
    return;
  }

  const item = document.createElement('div');
  item.className = 'flex flex-col gap-1 text-xs py-1 animate-in fade-in duration-200';
  item.id = `turn_${turn.id || Date.now()}`;
  item.dataset.liveTurnBubble = '1';
  item.dataset.speakerKey = speakerKey;
  if (turn.start !== undefined && turn.start !== null) {
    item.dataset.startSec = String(turn.start);
  }

  const speakerHeaderHtml = theme
    ? `<span class="font-bold ${theme.textClass} mr-1">${escapeHtml(theme.label)}</span>`
    : '';
  const bubbleColorClass = theme
    ? `${theme.bubbleBg}`
    : 'bg-surface-container-lowest text-on-surface border-outline-variant/60';

  item.innerHTML = `
    <div class="flex items-center gap-1.5 text-[10px] text-primary/80 font-mono font-medium select-none">
      ${speakerHeaderHtml}
      <span class="material-symbols-outlined text-xs">schedule</span>
      <span class="live-turn-time">${timeStr}</span>
    </div>
    <div class="live-turn-text text-xs ${bubbleColorClass} px-3 py-2 rounded-lg border leading-relaxed shadow-2xs">
      <span id="bubble_${turn.id || Date.now()}">${escapeHtml(cleanText)}</span>
    </div>
  `;

  // Chèn trước chỉ báo đang xử lý
  if (indicator && indicator.parentNode === transcriptArea) {
    transcriptArea.insertBefore(item, indicator);
  } else {
    transcriptArea.appendChild(item);
  }
  transcriptArea.scrollTop = transcriptArea.scrollHeight;
}

function finalizeCurrentSpeechTurn() {
  if (liveSpeechBuffer.length > 16000 * 0.25) { // Tối thiểu 0.25 giây
    const wavBlob = encodeWAV16kMono(new Float32Array(liveSpeechBuffer), 16000);
    if (doctorLiveWs && doctorLiveWs.readyState === WebSocket.OPEN) {
      doctorLiveWs.send(wavBlob);
    }
  }
  liveSpeechBuffer = [];
  liveIsSpeaking = false;
  liveSilenceStart = null;
}

// ── AI Floating Status Pill Controller (used by both live mic and file upload) ──
let floatingPillTimer = null;

function showFloatingFillingStatus(text = "Đang điền thông tin...") {
  const pill = document.getElementById('aiFormFloatingPill');
  if (!pill) return;
  clearTimeout(floatingPillTimer);

  const icon = pill.querySelector('.pill-icon');
  const txt = pill.querySelector('.pill-text');
  if (icon) {
    icon.textContent = 'sync';
    icon.className = 'pill-icon material-symbols-outlined';
  }
  if (txt) txt.textContent = text;
  pill.style.display = 'inline-flex';
  requestAnimationFrame(() => {
    pill.className = 'ai-floating-pill processing show';
  });
}

function hideFloatingFillingStatus(successText = "Đã điền xong thông tin!") {
  const pill = document.getElementById('aiFormFloatingPill');
  if (!pill) return;
  clearTimeout(floatingPillTimer);

  const icon = pill.querySelector('.pill-icon');
  const txt = pill.querySelector('.pill-text');
  if (icon) {
    icon.textContent = 'check_circle';
    icon.className = 'pill-icon material-symbols-outlined';
  }
  if (txt) txt.textContent = successText;
  pill.className = 'ai-floating-pill success show';

  floatingPillTimer = setTimeout(() => {
    pill.classList.remove('show');
    setTimeout(() => {
      if (!pill.classList.contains('show')) pill.style.display = 'none';
    }, 320);
  }, 1200);
}

window.showFloatingFillingStatus = showFloatingFillingStatus;
window.hideFloatingFillingStatus = hideFloatingFillingStatus;

function connectDoctorLiveWebSocket() {
  // Đóng kết nối cũ nếu có để dọn sạch session trên server
  if (doctorLiveWs) {
    try {
      doctorLiveWs.onclose = null;
      doctorLiveWs.onerror = null;
      doctorLiveWs.close();
    } catch (_) {}
    doctorLiveWs = null;
  }

  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  const patCode = typeof activeCurrentPatientCode !== 'undefined' && activeCurrentPatientCode ? activeCurrentPatientCode : 'BN-2026-089';
  const encId = typeof currentSessionId !== 'undefined' && currentSessionId ? currentSessionId : `EMR-${patCode.replace('BN-', '')}-${Date.now() % 10000}`;
  if (typeof currentSessionId !== 'undefined') {
    currentSessionId = encId;
  }
  const activeFormId = window.activeFormId || '30_benh_an_dau';
  const wsUrl = `${protocol}//${window.location.host}/ws/doctor-live-exam?patient_id=${encodeURIComponent(patCode)}&encounter_id=${encodeURIComponent(encId)}&form_id=${encodeURIComponent(activeFormId)}`;

  doctorLiveWs = new WebSocket(wsUrl);

  doctorLiveWs.onopen = () => {
    console.log(`[DoctorLiveWS] Connected for Encounter: ${encId} (Patient: ${patCode})`);
    setLiveStatus('Đang lắng nghe...', 'bg-error animate-ping');
  };

  doctorLiveWs.onmessage = (event) => {
    try {
      const data = JSON.parse(event.data);
      if (data.event === 'turn_finalized' && data.turn) {
        appendLiveTurnBubble(data.turn);
      } else if (data.event === 'extraction_started') {
        const ind = document.getElementById('liveProcessingIndicator');
        if (ind) ind.style.display = 'flex';
        setLiveStatus('Đang điền thông tin...', 'bg-primary animate-pulse');
        showFloatingFillingStatus('Đang điền thông tin...');
      } else if (data.event === 'form_extracted') {
        const ind = document.getElementById('liveProcessingIndicator');
        if (ind) ind.style.display = 'none';

        const appInstance = (typeof window.getActiveFormController === 'function' ? window.getActiveFormController() : null)
          || window.painRecordApp || (typeof painRecordApp !== 'undefined' ? painRecordApp : null);
        const effectiveUpdates = (data.updates && data.updates.length > 0) ? data.updates : (data.all_updates || []);
        
        if (effectiveUpdates.length > 0 && appInstance) {
          if (typeof switchExamRightPaneMode === 'function') {
            switchExamRightPaneMode('form');
          }
          appInstance.applyFormUpdates(effectiveUpdates);
          
          // Nhận diện nếu có tên bệnh nhân được trích xuất
          const nameUp = effectiveUpdates.find(u => {
            const clean = (u.field_id || '').replace(/^(inp_|chk_)/, '');
            return clean === 'patient_name' || clean === 'hanhChinh.hoVaTen';
          });
          if (nameUp && nameUp.value && typeof onPatientNameChanged === 'function') {
            onPatientNameChanged(nameUp.value);
          }
          
          hideFloatingFillingStatus(`Đã điền xong ${effectiveUpdates.length} thông tin!`);
          showToast(`✨ AI đã tự động điền ${effectiveUpdates.length} trường vào biểu mẫu.`);
        } else {
          hideFloatingFillingStatus('Đã đồng bộ thông tin');
        }

        if (isExamRecording) {
          setLiveStatus('Đang lắng nghe...', 'bg-error animate-ping');
        }
      } else if (data.event === 'exam_completed') {
        const ind = document.getElementById('liveProcessingIndicator');
        if (ind) ind.style.display = 'none';
        hideFloatingFillingStatus('Đã điền xong toàn bộ thông tin!');
        setLiveStatus('Đã hoàn tất phiên khám', 'bg-primary');
        // Ca ghi âm trực tiếp đã kết thúc → viết trang tổng hợp K-SOAP cho mọi biểu mẫu
        if (window.KsoapPanel) {
          window.KsoapPanel.generate({ onlyIfMissing: true });
        }
        if (data.audio_duration) {
          showToast(`Đã lưu tệp ghi âm ca khám (${data.audio_duration})`);
        }
      }
    } catch (e) {
      console.warn('[DoctorLiveWS] Message parse error:', e);
    }
  };

  doctorLiveWs.onerror = (err) => {
    console.error('[DoctorLiveWS] Error:', err);
    setLiveStatus('Lỗi kết nối máy chủ', 'bg-error');
  };

  doctorLiveWs.onclose = () => {
    console.log('[DoctorLiveWS] Closed');
  };
}

async function startLiveMicrophone() {
  connectDoctorLiveWebSocket();

  liveMicStream = await navigator.mediaDevices.getUserMedia({
    audio: {
      channelCount: 1,
      sampleRate: 16000,
      echoCancellation: true,
      noiseSuppression: true
    }
  });

  const AudioContextClass = window.AudioContext || window.webkitAudioContext;
  liveAudioCtx = new AudioContextClass({ sampleRate: 16000 });

  const sourceNode = liveAudioCtx.createMediaStreamSource(liveMicStream);
  liveProcessorNode = liveAudioCtx.createScriptProcessor(4096, 1, 1);

  liveSpeechBuffer = [];
  liveSilenceStart = null;
  liveIsSpeaking = false;

  liveProcessorNode.onaudioprocess = (e) => {
    if (!isExamRecording) return;

    const inputData = e.inputBuffer.getChannelData(0);

    // Tính RMS năng lượng âm lượng
    let sumSquares = 0;
    for (let i = 0; i < inputData.length; i++) {
      sumSquares += inputData[i] * inputData[i];
    }
    const rms = Math.sqrt(sumSquares / inputData.length);

    animateWaveformBarsLive(rms);

    if (rms >= vadEnergyThreshold) {
      liveSilenceStart = null;
      if (!liveIsSpeaking) {
        liveIsSpeaking = true;
      }
      for (let i = 0; i < inputData.length; i++) {
        liveSpeechBuffer.push(inputData[i]);
      }
      if (liveSpeechBuffer.length >= 16000 * VAD_MAX_TURN_SEC) {
        finalizeCurrentSpeechTurn();
      }
    } else {
      if (liveIsSpeaking) {
        // Gom thêm đuôi âm thanh
        for (let i = 0; i < inputData.length; i++) {
          liveSpeechBuffer.push(inputData[i]);
        }
        if (!liveSilenceStart) {
          liveSilenceStart = Date.now();
        } else if (Date.now() - liveSilenceStart >= VAD_SILENCE_MS) {
          finalizeCurrentSpeechTurn();
        }
      }
    }
  };

  sourceNode.connect(liveProcessorNode);
  liveProcessorNode.connect(liveAudioCtx.destination);
}

function stopLiveMicrophone() {
  if (liveIsSpeaking && liveSpeechBuffer.length > 0) {
    finalizeCurrentSpeechTurn();
  }

  // Gửi thông báo kết thúc để chạy mẻ vét
  if (doctorLiveWs && doctorLiveWs.readyState === WebSocket.OPEN) {
    doctorLiveWs.send(JSON.stringify({ action: 'final_flush' }));
  }

  if (liveProcessorNode) {
    try { liveProcessorNode.disconnect(); } catch (_) {}
    liveProcessorNode = null;
  }
  if (liveMicStream) {
    liveMicStream.getTracks().forEach(t => t.stop());
    liveMicStream = null;
  }
  if (liveAudioCtx && liveAudioCtx.state !== 'closed') {
    try { liveAudioCtx.close(); } catch (_) {}
    liveAudioCtx = null;
  }

  const bars = document.querySelectorAll('.waveform-bar');
  bars.forEach(b => {
    b.style.height = '';
    b.classList.remove('active');
  });
}

// ── Live Micro Recording Toggle ─────────────────────────────────────────────
async function toggleExamMic() {
  const btn = document.getElementById('btnToggleMic');
  const icon = document.getElementById('micIcon');

  if (!isExamRecording) {
    try {
      await startLiveMicrophone();
      isExamRecording = true;

      if (btn) {
        btn.classList.remove('bg-error-container', 'text-error');
        btn.classList.add('bg-error', 'text-on-error', 'animate-pulse');
      }
      if (icon) icon.textContent = 'stop';
      setLiveStatus('Đang lắng nghe...', 'bg-error animate-ping');

    } catch (err) {
      console.error('Microphone access error:', err);
      setLiveStatus('Không thể mở micro', 'bg-error');
    }
  } else {
    isExamRecording = false;
    stopLiveMicrophone();

    if (btn) {
      btn.classList.remove('bg-error', 'text-on-error', 'animate-pulse');
      btn.classList.add('bg-error-container', 'text-error');
    }
    if (icon) icon.textContent = 'mic';
    setLiveStatus('Đã hoàn tất phiên khám', 'bg-primary');

    // Thông báo gợi ý các trường còn thiếu sau khi dừng ghi âm
    if (window.painRecordApp && typeof window.painRecordApp.getMissingCriticalFields === 'function') {
      const missing = window.painRecordApp.getMissingCriticalFields();
      if (missing.length > 0) {
        const names = missing.slice(0, 3).map(m => m.label).join(', ');
        const suffix = missing.length > 3 ? ` và ${missing.length - 3} trường khác` : '';
        showToast(`💡 Đã dừng mic. Chưa có thông tin: ${names}${suffix}`);
      }
    }
  }
}

// ── File Upload Handler ─────────────────────────────────────────────────────
async function handleAudioFileUpload(e) {
  const fileInput = e.target;
  const file = fileInput.files ? fileInput.files[0] : null;
  if (!file) return;

  if (typeof markSessionDirty === 'function') {
    markSessionDirty();
  }

  setupWaveformAudioPlayer(file, file.name);

  try {
    await processStandardPipeline(file);
  } finally {
    fileInput.value = '';
  }
}

/**
 * Dọn sạch triệt để toàn bộ tài nguyên âm thanh & ngắt kết nối WebSocket
 * Phục vụ cho quy trình Teardown phiên khám
 */
function cleanupAllAudioAndWs() {
  console.log('[DoctorAudio] Dọn sạch toàn bộ luồng âm thanh & WebSocket');

  // 1. Tắt Live Mic nếu đang chạy
  if (isExamRecording) {
    try {
      stopLiveMicrophone();
    } catch (err) {
      console.warn('Lỗi khi dừng live mic:', err);
    }
  }

  // 2. Dừng MediaRecorder chuẩn nếu có
  if (examMediaRecorder && examMediaRecorder.state !== 'inactive') {
    try {
      examMediaRecorder.stop();
      examMediaRecorder.stream.getTracks().forEach(t => t.stop());
    } catch (_) {}
  }
  examMediaRecorder = null;
  examAudioChunks = [];

  // 3. Đảm bảo toàn bộ microphone hardware track được giải phóng
  if (liveMicStream) {
    try {
      liveMicStream.getTracks().forEach(t => t.stop());
    } catch (_) {}
    liveMicStream = null;
  }
  if (liveAudioCtx && liveAudioCtx.state !== 'closed') {
    try { liveAudioCtx.close(); } catch (_) {}
    liveAudioCtx = null;
  }
  liveProcessorNode = null;
  liveSpeechBuffer = [];
  liveSilenceStart = null;
  liveIsSpeaking = false;

  // 4. Ngắt và hủy đối tượng WebSocket
  if (doctorLiveWs) {
    try {
      doctorLiveWs.onopen = null;
      doctorLiveWs.onmessage = null;
      doctorLiveWs.onerror = null;
      doctorLiveWs.onclose = null;
      doctorLiveWs.close();
    } catch (_) {}
    doctorLiveWs = null;
  }

  isExamRecording = false;

  // 5. Đặt lại UI Micro
  const btn = document.getElementById('btnToggleMic');
  const icon = document.getElementById('micIcon');
  if (btn) {
    btn.classList.remove('bg-error', 'text-on-error', 'animate-pulse');
    btn.classList.add('bg-error-container', 'text-error');
  }
  if (icon) icon.textContent = 'mic';
  setLiveStatus('Micro: Sẵn sàng', 'bg-primary');

  // 6. Reset giao diện sóng âm thanh và audio player
  stopAndResetWaveformAudio();

  const bars = document.querySelectorAll('.waveform-bar');
  bars.forEach(b => {
    b.style.height = '';
    b.classList.remove('active');
  });
}

function stopExamAudio() {
  cleanupAllAudioAndWs();
}

// ── STANDARD 3-STEP PIPELINE EXECUTION ───────────────────────────────────────
async function processStandardPipeline(file) {
  const transcriptArea = document.getElementById('transcriptArea');
  const bars = document.querySelectorAll('.waveform-bar');
  bars.forEach(b => b.classList.add('active'));

  if (transcriptArea) {
    transcriptArea.innerHTML = `
      <div class="p-3 bg-surface-container rounded-xl border border-outline-variant/60 text-xs flex items-center gap-2.5 animate-pulse text-primary">
        <span class="material-symbols-outlined animate-spin text-sm" data-icon="sync">sync</span>
        <span><b>Bước 1/3:</b> Nhận diện giọng nói</span>
      </div>
    `;
  }

  try {
    // ══════════════════════════════════════════════════════════════════════════
    // STEP 1: ASR & DIARIZATION
    // ══════════════════════════════════════════════════════════════════════════
    showToast(`Bước 1/3: Đang nhận diện tệp ${file.name}...`);
    const formData = new FormData();
    formData.append('file', file);

    const asrRes = await fetch('/api/v1/pipeline/asr', {
      method: 'POST',
      body: formData
    });

    if (!asrRes.ok) {
      throw new Error(`Lỗi ASR (${asrRes.status}): ${asrRes.statusText}`);
    }

    const asrData = await asrRes.json();
    window.currentUploadedAudioPath = asrData.audio_path || null;
    if (typeof activeUploadedAudio !== 'undefined' && activeUploadedAudio && activeUploadedAudio.duration) {
      window.currentUploadedAudioDuration = formatAudioTime(activeUploadedAudio.duration);
    } else {
      window.currentUploadedAudioDuration = '00:00';
    }

    const rawTurns = asrData.raw_turns || [];

    if (rawTurns.length === 0) {
      throw new Error('Không phát hiện được lượt thoại nào trong file âm thanh.');
    }

    // ══════════════════════════════════════════════════════════════════════════
    // STEP 2: ROLE ASSIGNMENT & SPEAKER SEQUENCING
    // ══════════════════════════════════════════════════════════════════════════
    showToast(`Bước 2/3: Đang phân đoạn, đồng bộ lượt thoại cho ${rawTurns.length} câu...`);
    if (transcriptArea) {
      transcriptArea.innerHTML = `
        <div class="p-3 bg-surface-container rounded-xl border border-outline-variant/60 text-xs flex items-center gap-2.5 animate-pulse text-secondary">
          <span class="material-symbols-outlined animate-spin text-sm" data-icon="sync">sync</span>
          <span><b>Bước 2/3:</b> Đang phân đoạn, đồng bộ lượt thoại người nói...</span>
        </div>
      `;
    }

    const roleRes = await fetch('/api/v1/pipeline/role-assign', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ raw_turns: rawTurns })
    });

    let labeledTurns = rawTurns;
    if (roleRes.ok) {
      const roleData = await roleRes.json();
      labeledTurns = roleData.labeled_turns || rawTurns;
    }
    // Giữ lại lời thoại để gửi kèm khi ký số (dùng sinh trang tổng hợp K-SOAP trong PDF)
    window.currentUploadedTranscriptTurns = labeledTurns;

    // Render hoàn chỉnh các bong bóng chat trong Studio (gộp các lượt thoại liên tiếp cùng người nói)
    if (transcriptArea) {
      transcriptArea.innerHTML = '';
      const speakerMap = {};
      const groupedTurns = groupConsecutiveTurns(labeledTurns, speakerMap);

      groupedTurns.forEach(group => {
        const theme = group.theme;
        const firstTurnId = group.turns[0]?.id || '';
        const startVal = group.start !== undefined && group.start !== null ? group.start : 0;
        const endVal = group.end !== undefined && group.end !== null ? group.end : startVal;

        const mergedTextHtml = group.turns
          .map(t => `<span id="bubble_${escapeHtml(String(t.id || ''))}">${escapeHtml(t.text)}</span>`)
          .join(' ');

        const bubble = document.createElement('div');
        bubble.className = 'flex gap-2.5 text-xs animate-in fade-in duration-300';
        bubble.dataset.turnIds = group.turns.map(t => t.id || '').filter(Boolean).join(',');
        if (firstTurnId && group.turns.length === 1) {
          bubble.id = `bubble_wrap_${firstTurnId}`;
        }
        bubble.innerHTML = `
          <div class="text-xs font-bold ${theme.textClass} w-24 shrink-0 flex flex-col gap-0.5 pt-0.5">
            <span>${escapeHtml(theme.label)}:</span>
            <span class="text-[10px] text-gray-400 font-mono font-normal">[${startVal}s - ${endVal}s]</span>
          </div>
          <div class="text-xs ${theme.bubbleBg} px-3.5 py-2.5 rounded-xl leading-relaxed flex-1">
            "${mergedTextHtml}"
          </div>
        `;
        transcriptArea.appendChild(bubble);
      });
      transcriptArea.scrollTop = transcriptArea.scrollHeight;
    }

    // ══════════════════════════════════════════════════════════════════════════
    // STEP 3: EXTRACT CLINICAL FORM & GROUNDING
    // ══════════════════════════════════════════════════════════════════════════
    const activeFormId = window.activeFormId || '30_benh_an_dau';
    showToast('Bước 3/3: Đang điền thực thể y khoa vào biểu mẫu...');
    window.showFloatingFillingStatus('Đang điền thông tin vào biểu mẫu...');

    const appInstance = (typeof window.getActiveFormController === 'function' ? window.getActiveFormController() : null)
      || window.painRecordApp || (typeof painRecordApp !== 'undefined' ? painRecordApp : null);
    let currentFormData = {};
    if (appInstance && typeof appInstance.collectCurrentFormData === 'function') {
      try {
        currentFormData = appInstance.collectCurrentFormData();
      } catch (_) {}
    }

    const providerSelect = document.getElementById('aiProviderSelect');
    const apiKeyInput = document.getElementById('aiApiKeyInput');
    const customProvider = providerSelect ? providerSelect.value : null;
    const customKey = apiKeyInput ? apiKeyInput.value : null;
    const targetPid = (typeof activeCurrentPatientCode !== 'undefined' && activeCurrentPatientCode) ? activeCurrentPatientCode : null;

    console.log('[DoctorAudio] Gửi yêu cầu trích xuất Form Bước 3...', { formId: activeFormId, turnsCount: labeledTurns.length });
    const extractRes = await fetch('/api/v1/pipeline/extract-form', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        labeled_turns: labeledTurns,
        patient_id: targetPid,
        form_id: activeFormId,
        custom_provider: customProvider,
        custom_key: customKey,
        current_form_data: currentFormData
      })
    });

    if (extractRes.ok) {
      const extractData = await extractRes.json();
      const updates = extractData.updates || extractData.fields || [];

      if (updates.length > 0 && appInstance) {
        if (typeof switchExamRightPaneMode === 'function') {
          switchExamRightPaneMode('form');
        }
        appInstance.applyFormUpdates(updates);

        // Nhận diện nếu có tên bệnh nhân được trích xuất
        const nameUp = updates.find(u => {
          const clean = (u.field_id || '').replace(/^(inp_|chk_)/, '');
          return clean === 'patient_name' || clean === 'hanhChinh.hoVaTen';
        });
        if (nameUp && nameUp.value && typeof onPatientNameChanged === 'function') {
          onPatientNameChanged(nameUp.value);
        }

        hideFloatingFillingStatus(`Đã điền xong ${updates.length} thông tin!`);
        showToast(`✨ Đã tự động điền ${updates.length} trường vào biểu mẫu.`);
      } else {
        hideFloatingFillingStatus('Đã phân tích xong cuộc trò chuyện!');
        showToast('Đã phân tích xong cuộc trò chuyện.');
      }

      // STEP 3b: Sinh trang tổng hợp K-SOAP cho mọi mẫu bệnh án
      window.currentKsoapSummary = null;
      if (window.KsoapPanel) {
        await window.KsoapPanel.generate({ turns: labeledTurns });
      }
    } else {
      const errorBody = await extractRes.text();
      console.error('[DoctorAudio] Bước 3 thất bại:', extractRes.status, errorBody);
      hideFloatingFillingStatus('Không thể bóc tách dữ liệu');
      showToast('Không thể bóc tách tự động dữ liệu form.');
    }

  } catch (err) {
    console.error('Pipeline processing error:', err);
    showToast(`Lỗi phân tích: ${err.message}`);
  } finally {
    bars.forEach(b => b.classList.remove('active'));
  }
}
