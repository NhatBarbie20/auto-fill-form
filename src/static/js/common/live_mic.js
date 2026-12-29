/**
 * Bộ thu âm trực tiếp dùng chung cho bàn khám desktop, mobile và cuộc họp.
 *  - SpeechSegmenter : VAD theo năng lượng, cắt câu và gửi đi nhận dạng
 *  - MicCapture      : mở micro, báo lỗi rõ ràng, phát hiện micro không có tiếng
 *  - LiveSocket      : WebSocket ca khám, tự kết nối lại và gửi lại âm thanh chưa được xác nhận
 */
(function (root) {
  const SAMPLE_RATE = 16000;
  const FRAME = 320; // 20 ms
  const FRAME_MS = 20;

  const VAD = {
    silenceMs: 400,     // im lặng bao lâu thì kết thúc câu
    maxTurnMs: 8000,    // nói liên tục quá mốc này thì cắt
    cutSearchMs: 1500,  // tìm chỗ nhỏ tiếng nhất trong khoảng cuối này để cắt
    preRollMs: 300,     // giữ lại phần ngay trước khi phát hiện tiếng nói
    startMs: 60,        // phải có tiếng liên tục chừng này mới tính là nói (bỏ tiếng click)
    minVoicedMs: 120,   // đoạn có ít tiếng hơn thì bỏ
    noiseWindowMs: 8000,
    maxThreshold: 0.05
  };

  const frames = (ms) => Math.ceil(ms / FRAME_MS);

  function thresholdFromSensitivity(percent) {
    const n = Number(percent);
    const p = Math.max(0, Math.min(100, Number.isFinite(n) ? n : 75));
    // 0% -> 0.002 (rất nhạy), 75% -> 0.010, 100% -> 0.025 (lọc ồn)
    return p <= 75 ? 0.002 + (p / 75) * 0.008 : 0.010 + ((p - 75) / 25) * 0.015;
  }

  function savedThreshold() {
    try {
      const saved = localStorage.getItem('mediai_vad_sensitivity');
      return thresholdFromSensitivity(saved === null ? 75 : saved);
    } catch (_) {
      return thresholdFromSensitivity(75);
    }
  }

  function rmsOf(samples) {
    let sum = 0;
    for (let i = 0; i < samples.length; i++) sum += samples[i] * samples[i];
    return samples.length ? Math.sqrt(sum / samples.length) : 0;
  }

  class SpeechSegmenter {
    /**
     * @param {(samples: Float32Array) => void} onSegment nhận từng câu đã cắt
     * @param {() => number} getBaseThreshold ngưỡng RMS tối thiểu theo cài đặt
     */
    constructor(onSegment, getBaseThreshold = savedThreshold) {
      this.onSegment = onSegment;
      this.getBaseThreshold = getBaseThreshold;
      this.reset();
    }

    reset() {
      this.rest = new Float32Array(0);
      this.preRoll = [];
      this.segment = []; // [{ data, voiced, level }]
      this.speaking = false;
      this.startRun = 0;
      this.silentRun = 0;
      this.level = 0;
      this.noise = 0;
      this.history = [];
      this.frameCount = 0;
    }

    push(samples) {
      const all = new Float32Array(this.rest.length + samples.length);
      all.set(this.rest);
      all.set(samples, this.rest.length);
      let i = 0;
      for (; i + FRAME <= all.length; i += FRAME) this._frame(all.slice(i, i + FRAME));
      this.rest = all.slice(i);
    }

    /** Gửi nốt câu đang nói dở (khi người dùng bấm dừng). */
    flush() {
      if (this.speaking) {
        if (this.rest.length) this.segment.push({ data: this.rest, voiced: false, level: 0 });
        this._emit(this.segment);
      }
      this.reset();
    }

    _thresholds() {
      const base = this.getBaseThreshold();
      const on = Math.max(base, Math.min(VAD.maxThreshold, this.noise * 2.5));
      const off = Math.min(on, Math.max(base * 0.6, Math.min(VAD.maxThreshold, this.noise * 1.6)));
      return { on, off };
    }

    _trackNoise() {
      // Tiếng ồn nền = mức nhỏ nhất thường gặp (phân vị 5%) trong vài giây gần đây
      this.history.push(this.level);
      if (this.history.length > frames(VAD.noiseWindowMs)) this.history.shift();
      if (++this.frameCount % 10 === 0 && this.history.length >= frames(1000)) {
        const sorted = this.history.slice().sort((a, b) => a - b);
        this.noise = sorted[Math.floor(sorted.length * 0.05)];
      }
    }

    _frame(data) {
      this.level = 0.5 * this.level + 0.5 * rmsOf(data);
      this._trackNoise();
      const { on, off } = this._thresholds();

      if (!this.speaking) {
        this.startRun = this.level >= on ? this.startRun + 1 : 0;
        this.preRoll.push({ data, voiced: this.level >= on, level: this.level });
        if (this.preRoll.length > frames(VAD.preRollMs)) this.preRoll.shift();
        if (this.startRun >= frames(VAD.startMs)) {
          this.speaking = true;
          this.segment = this.preRoll;
          this.preRoll = [];
          this.startRun = 0;
          this.silentRun = 0;
        }
        return;
      }

      const voiced = this.level >= off;
      this.segment.push({ data, voiced, level: this.level });
      this.silentRun = voiced ? 0 : this.silentRun + 1;

      if (this.silentRun >= frames(VAD.silenceMs)) {
        this._emit(this.segment);
        this.segment = [];
        this.speaking = false;
      } else if (this.segment.length >= frames(VAD.maxTurnMs)) {
        const cut = this._quietestCut();
        this._emit(this.segment.slice(0, cut));
        this.segment = this.segment.slice(cut); // phần còn lại thuộc câu kế tiếp
      }
    }

    _quietestCut() {
      const s = this.segment;
      let best = s.length - 1;
      let min = Infinity;
      for (let i = Math.max(1, s.length - frames(VAD.cutSearchMs)); i < s.length - 1; i++) {
        const e = s[i - 1].level + s[i].level + s[i + 1].level;
        if (e <= min) { min = e; best = i; }
      }
      return best;
    }

    _emit(list) {
      if (list.filter((f) => f.voiced).length < frames(VAD.minVoicedMs)) return;
      const out = new Float32Array(list.reduce((n, f) => n + f.data.length, 0));
      let o = 0;
      for (const f of list) { out.set(f.data, o); o += f.data.length; }
      this.onSegment(out);
    }
  }

  function encodeWav(samples, sampleRate = SAMPLE_RATE) {
    const view = new DataView(new ArrayBuffer(44 + samples.length * 2));
    const str = (o, s) => { for (let i = 0; i < s.length; i++) view.setUint8(o + i, s.charCodeAt(i)); };
    str(0, 'RIFF');
    view.setUint32(4, 36 + samples.length * 2, true);
    str(8, 'WAVE');
    str(12, 'fmt ');
    view.setUint32(16, 16, true);
    view.setUint16(20, 1, true); // PCM
    view.setUint16(22, 1, true); // Mono
    view.setUint32(24, sampleRate, true);
    view.setUint32(28, sampleRate * 2, true);
    view.setUint16(32, 2, true);
    view.setUint16(34, 16, true);
    str(36, 'data');
    view.setUint32(40, samples.length * 2, true);
    for (let i = 0; i < samples.length; i++) {
      const s = Math.max(-1, Math.min(1, samples[i]));
      view.setInt16(44 + i * 2, s < 0 ? s * 0x8000 : s * 0x7FFF, true);
    }
    return new Blob([view], { type: 'audio/wav' });
  }

  function micErrorMessage(err) {
    switch (err && err.name) {
      case 'InsecureContext':
        return 'Micro chỉ dùng được khi mở app bằng HTTPS hoặc localhost.';
      case 'NotAllowedError':
      case 'SecurityError':
        return 'Micro đang bị chặn. Hãy cho phép micro trong cài đặt trang của trình duyệt rồi thử lại.';
      case 'NotFoundError':
      case 'OverconstrainedError':
        return 'Không tìm thấy micro trên thiết bị này.';
      case 'NotReadableError':
      case 'AbortError':
        return 'Không mở được micro, có thể ứng dụng khác đang sử dụng.';
      default:
        return `Không mở được micro${err && err.message ? `: ${err.message}` : '.'}`;
    }
  }

  class MicCapture {
    /** onSamples(Float32Array, rms); onProblem(thông báo) khi micro có vấn đề; onRecovered() khi có tiếng trở lại. */
    constructor({ onSamples, onProblem = () => {}, onRecovered = () => {} }) {
      Object.assign(this, { onSamples, onProblem, onRecovered });
      this.active = false;
    }

    /** Phải gọi trực tiếp từ thao tác bấm của người dùng (iOS yêu cầu). Ném Error có message tiếng Việt. */
    async start() {
      const AudioContextClass = window.AudioContext || window.webkitAudioContext;
      try {
        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
          throw Object.assign(new Error('insecure'), { name: 'InsecureContext' });
        }
        // Tạo trước khi chờ cấp quyền để iOS vẫn coi là trong thao tác bấm
        this.ctx = new AudioContextClass({ sampleRate: SAMPLE_RATE });
        this.stream = await navigator.mediaDevices.getUserMedia({
          audio: { channelCount: 1, sampleRate: SAMPLE_RATE, echoCancellation: true, noiseSuppression: true }
        });
        this.active = true;
        if (this.ctx.state !== 'running') await Promise.race([this.ctx.resume(), new Promise((r) => setTimeout(r, 1500))]);
        this.source = this.ctx.createMediaStreamSource(this.stream);
        this.node = this.ctx.createScriptProcessor(2048, 1, 1);
      } catch (err) {
        console.warn('[LiveMic] Không mở được micro:', err);
        this.stop();
        throw new Error(micErrorMessage(err));
      }

      this.lastDataAt = Date.now();
      this.startedAt = Date.now();
      this.heardSound = false;
      this.problem = false;

      this.node.onaudioprocess = (e) => {
        if (!this.active) return;
        const input = e.inputBuffer.getChannelData(0);
        const rms = rmsOf(input);
        this.lastDataAt = Date.now();
        if (rms > 0.001) this.heardSound = true;
        this.onSamples(input, rms);
      };
      this.source.connect(this.node);
      this.node.connect(this.ctx.destination);

      this.stream.getAudioTracks().forEach((t) => {
        t.onended = () => this.active && this._report('Micro đã bị ngắt. Hãy kiểm tra thiết bị rồi ghi âm lại.');
      });
      this.ctx.onstatechange = () => this._resume();
      this.watchdog = setInterval(() => this._check(), 1000);
    }

    _resume() {
      if (this.active && this.ctx && this.ctx.state !== 'running' && this.ctx.state !== 'closed') {
        this.ctx.resume().catch(() => {});
      }
    }

    _check() {
      const now = Date.now();
      const ended = this.stream.getAudioTracks().every((t) => t.readyState === 'ended');
      if (ended) return;
      if (now - this.lastDataAt > 3000) {
        this._resume();
        this._report('Trình duyệt đang tạm dừng micro. Hãy chạm vào màn hình hoặc ghi âm lại.');
      } else if (!this.heardSound && now - this.startedAt > 5000) {
        this._report('Micro không có tiếng. Hãy kiểm tra micro có bị tắt tiếng hoặc chọn nhầm thiết bị không.');
      } else if (this.problem && this.heardSound) {
        this.problem = false;
        this.onRecovered();
      }
    }

    _report(message) {
      if (this.problem) return;
      this.problem = true;
      this.onProblem(message);
    }

    stop() {
      this.active = false;
      clearInterval(this.watchdog);
      if (this.node) { this.node.onaudioprocess = null; try { this.node.disconnect(); } catch (_) {} }
      if (this.source) { try { this.source.disconnect(); } catch (_) {} }
      if (this.stream) this.stream.getTracks().forEach((t) => { t.onended = null; t.stop(); });
      if (this.ctx) { this.ctx.onstatechange = null; if (this.ctx.state !== 'closed') this.ctx.close().catch(() => {}); }
      this.node = this.source = this.stream = this.ctx = null;
    }
  }

  // Các lượt thoại đã hiển thị theo từng ca khám, để ghi tiếp hoặc kết nối lại không bị lặp
  const seenTurns = new Map();

  class LiveSocket {
    /** onEvent(data) nhận sự kiện từ server; onState('connected' | 'reconnecting' | 'failed'). */
    constructor({ encounterId, params = {}, onEvent, onState = () => {}, unsent = [] }) {
      Object.assign(this, { encounterId, params, onEvent, onState });
      this.resume = seenTurns.has(encounterId);
      if (!this.resume) seenTurns.set(encounterId, new Set());
      this.seen = seenTurns.get(encounterId);
      this.pending = unsent.slice(); // âm thanh chưa được server xác nhận: [{ seq, blob }]
      this.seq = Date.now(); // luôn tăng giữa các lần ghi của cùng một ca khám
      this.finishing = false;
      this.closed = false;
      this.retry = 0;
      this._connect();
    }

    get connected() {
      return Boolean(this.ws && this.ws.readyState === WebSocket.OPEN);
    }

    sendAudio(blob) {
      const item = { seq: ++this.seq, blob };
      this.pending.push(item);
      if (this.connected) this._sendItem(item);
    }

    /** Gửi hết âm thanh còn lại rồi báo kết thúc ca. */
    finish() {
      this.finishing = true;
      if (this.connected) this._sendFinal();
      this.finishTimer = setTimeout(() => {
        if (this.closed) return;
        this.close();
        this.onState('failed');
      }, 90000);
    }

    close() {
      this.closed = true;
      clearTimeout(this.retryTimer);
      clearTimeout(this.finishTimer);
      clearInterval(this.pingTimer);
      this._drop();
    }

    _drop() {
      const ws = this.ws;
      this.ws = null;
      if (!ws) return;
      ws.onopen = ws.onmessage = ws.onerror = ws.onclose = null;
      try { ws.close(); } catch (_) {}
    }

    _connect() {
      const q = new URLSearchParams({ ...this.params, encounter_id: this.encounterId });
      if (this.resume) q.set('resume', '1');
      const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
      const ws = new WebSocket(`${protocol}//${window.location.host}/ws/doctor-live-exam?${q}`);
      this.ws = ws;
      const connectTimer = setTimeout(() => ws.readyState === WebSocket.CONNECTING && this._lost(), 10000);

      ws.onopen = () => {
        clearTimeout(connectTimer);
        this.resume = true;
        this.retry = 0;
        this.lastMessageAt = Date.now();
        console.log(`[LiveSocket] Đã kết nối ca khám ${this.encounterId}`);
        this.pending.forEach((item) => this._sendItem(item));
        if (this.finishing) this._sendFinal();
        clearInterval(this.pingTimer);
        this.pingTimer = setInterval(() => this._ping(), 10000);
        this.onState('connected');
      };
      ws.onmessage = (event) => {
        this.lastMessageAt = Date.now();
        let data;
        try { data = JSON.parse(event.data); } catch (_) { return; }
        this._handle(data);
      };
      ws.onclose = () => { clearTimeout(connectTimer); this._lost(); };
    }

    _handle(data) {
      if (data.event === 'audio_ack') {
        this.pending = this.pending.filter((p) => p.seq > data.seq);
      } else if (data.event === 'session_ready') {
        (data.turns || []).forEach((turn) => this._turn(turn));
      } else if (data.event === 'turn_finalized') {
        this._turn(data.turn);
      } else if (data.event !== 'pong') {
        if (data.event === 'exam_completed') this.close();
        this.onEvent(data);
      }
    }

    _turn(turn) {
      if (!turn) return;
      const key = `${turn.id}|${turn.start}|${turn.text}`;
      if (this.seen.has(key)) return;
      this.seen.add(key);
      this.onEvent({ event: 'turn_finalized', turn });
    }

    _lost() {
      if (this.closed) return;
      clearInterval(this.pingTimer);
      this._drop();
      const delay = Math.min(8000, 1000 * 2 ** this.retry++);
      console.warn(`[LiveSocket] Mất kết nối, thử lại sau ${delay} ms (${this.pending.length} đoạn chờ gửi)`);
      this.onState('reconnecting');
      clearTimeout(this.retryTimer);
      this.retryTimer = setTimeout(() => !this.closed && this._connect(), delay);
    }

    _ping() {
      if (!this.connected) return;
      // Khi đang chốt ca, server bận trích xuất nên có thể trả lời chậm
      if (!this.finishing && Date.now() - this.lastMessageAt > 45000) return this._lost();
      this.ws.send(JSON.stringify({ action: 'ping' }));
    }

    _sendItem(item) {
      this.ws.send(JSON.stringify({ action: 'audio', seq: item.seq }));
      this.ws.send(item.blob);
    }

    _sendFinal() {
      this.ws.send(JSON.stringify({ action: 'final_flush' }));
    }
  }

  root.LiveMic = { VAD, SAMPLE_RATE, SpeechSegmenter, MicCapture, LiveSocket, encodeWav, thresholdFromSensitivity, savedThreshold };
})(typeof window !== 'undefined' ? window : globalThis);
