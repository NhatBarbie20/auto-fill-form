/**
 * Meeting Studio Controller — Minimalist Real-Time ASR + DIAR -> Auto Summary on Stop
 */

class MeetingStudioApp {
  constructor() {
    this.isRecording = false;
    this.ws = null;
    this.mic = null;
    this.segmenter = null;
    this.isMicStarting = false;

    this.turns = [];
    this.currentSummary = null;
    this.recSeconds = 0;
    this.recTimerInterval = null;
  }

  toast(msg) {
    const el = document.getElementById('toast');
    if (!el) return;
    el.textContent = msg;
    el.classList.add('show');
    clearTimeout(this._toastTimer);
    this._toastTimer = setTimeout(() => el.classList.remove('show'), 2600);
  }

  formatTime(sec) {
    if (isNaN(sec) || sec < 0) return '00:00';
    const m = Math.floor(sec / 60);
    const s = Math.floor(sec % 60);
    return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
  }

  escapeHtml(str) {
    return String(str || '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  async toggleRecord() {
    if (this.isMicStarting) return;
    if (!this.isRecording) {
      await this.startRecording();
    } else {
      await this.stopRecording();
    }
  }

  async startRecording() {
    this.isMicStarting = true;
    this.segmenter = new LiveMic.SpeechSegmenter((samples) => {
      if (!this.ws) return;
      const blob = LiveMic.encodeWav(samples);
      if (this.ws.readyState === WebSocket.OPEN) this.ws.send(blob);
      else if (this.ws.readyState === WebSocket.CONNECTING) this.waiting.push(blob);
    });
    const mic = new LiveMic.MicCapture({
      onSamples: (samples) => this.segmenter.push(samples),
      onProblem: (message) => this.toast(message)
    });
    try {
      await mic.start();
    } catch (err) {
      this.toast(err.message);
      return;
    } finally {
      this.isMicStarting = false;
    }
    this.mic = mic;
    this.waiting = [];

    // Mở kết nối WebSocket chạy ASR + DIAR trực tiếp
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${protocol}//${window.location.host}/api/v1/pipeline/ws/meeting-live`;
    this.ws = new WebSocket(wsUrl);
    this.ws.onopen = () => {
      this.waiting.forEach((blob) => this.ws.send(blob));
      this.waiting = [];
    };
    this.ws.onclose = () => {
      if (this.isRecording) this.toast('Mất kết nối máy chủ. Hãy dừng và ghi âm lại.');
    };

    this.ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        if (data.event === 'turn_finalized' && data.turn) {
          this.turns.push(data.turn);
          this.appendTurnUI(data.turn);
        } else if (data.event === 'summarizing') {
          this.setSummaryLoading('Đang tạo bản tóm tắt...');
        } else if (data.event === 'summary_ready') {
          if (Array.isArray(data.turns) && data.turns.length > 0) {
            this.turns = data.turns;
            this.renderAllTurns();
          }
          this.currentSummary = data.summary;
          this.renderSummary(data.summary);
          this.closeWebSocket();
        }
      } catch (e) {
        console.warn('[Meeting WS] Parse error:', e);
      }
    };

    this.isRecording = true;
    this.updateRecordButtonUI(true);

    this.recSeconds = 0;
    const timerEl = document.getElementById('recTimer');
    if (timerEl) timerEl.textContent = '00:00';
    clearInterval(this.recTimerInterval);
    this.recTimerInterval = setInterval(() => {
      this.recSeconds++;
      if (timerEl) timerEl.textContent = this.formatTime(this.recSeconds);
    }, 1000);
  }

  async stopRecording() {
    this.isRecording = false;
    clearInterval(this.recTimerInterval);
    this.updateRecordButtonUI(false);

    // Giải phóng micro rồi gửi nốt đoạn thoại cuối cùng nếu đang nói dở
    if (this.mic) {
      this.mic.stop();
      this.mic = null;
    }
    if (this.segmenter) this.segmenter.flush();

    // Kích hoạt bước tóm tắt ngay khi ấn Stop
    this.setSummaryLoading('Đang tạo bản tóm tắt...');

    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify({ action: 'stop' }));
    } else if (this.turns.length > 0) {
      await this.requestSummaryViaRest();
    } else {
      this.setSummaryEmpty('Chưa có hội thoại để tóm tắt');
    }
  }

  closeWebSocket() {
    if (this.ws) {
      try { this.ws.close(); } catch (_) {}
      this.ws = null;
    }
  }

  updateRecordButtonUI(recording) {
    const btn = document.getElementById('btnRecord');
    const txt = document.getElementById('recBtnText');
    if (!btn || !txt) return;

    if (recording) {
      btn.className = 'btn btn-stop';
      txt.textContent = 'Dừng';
    } else {
      btn.className = 'btn btn-primary';
      txt.textContent = 'Ghi âm';
    }
  }

  appendTurnUI(turn) {
    const list = document.getElementById('transcriptList');
    if (!list) return;
    const empty = document.getElementById('emptyTranscript');
    if (empty) empty.remove();

    const spk = turn.role_display || turn.speaker_id || 'Speaker 1';
    const timeStr = `${this.formatTime(turn.start)} - ${this.formatTime(turn.end)}`;

    const div = document.createElement('div');
    div.className = 'turn-item';
    div.id = `turn_el_${turn.id || this.turns.length}`;
    div.innerHTML = `
      <div class="turn-meta">
        <span class="turn-speaker">${this.escapeHtml(spk)}</span>
        <span class="turn-time">${timeStr}</span>
      </div>
      <div class="turn-text">${this.escapeHtml(turn.text)}</div>
    `;
    list.appendChild(div);
    list.scrollTop = list.scrollHeight;
  }

  renderAllTurns() {
    const list = document.getElementById('transcriptList');
    if (!list) return;
    list.innerHTML = '';
    if (!this.turns || this.turns.length === 0) {
      list.innerHTML = '<div id="emptyTranscript" class="empty-state">Bấm Ghi âm hoặc Tải tệp</div>';
      return;
    }
    this.turns.forEach(t => this.appendTurnUI(t));
  }

  setSummaryLoading(text) {
    const box = document.getElementById('summaryContainer');
    if (!box) return;
    box.innerHTML = `<div class="empty-state" style="color:var(--blue);font-weight:600;">${this.escapeHtml(text)}</div>`;
  }

  setSummaryEmpty(text) {
    const box = document.getElementById('summaryContainer');
    if (!box) return;
    box.innerHTML = `<div id="emptySummary" class="empty-state">${this.escapeHtml(text)}</div>`;
  }

  renderSummary(sum) {
    const box = document.getElementById('summaryContainer');
    if (!box || !sum) return;
    box.innerHTML = '';

    // 1. Tổng quan
    if (sum.overview) {
      const b = document.createElement('div');
      b.className = 'sum-block';
      b.innerHTML = `
        <div class="sum-heading">${this.escapeHtml(sum.title || 'Tổng quan')}</div>
        <div class="sum-text">${this.escapeHtml(sum.overview)}</div>
      `;
      box.appendChild(b);
    }

    // 2. Nội dung chính
    if (Array.isArray(sum.key_points) && sum.key_points.length > 0) {
      const b = document.createElement('div');
      b.className = 'sum-block';
      const ul = document.createElement('ul');
      ul.className = 'sum-list';

      sum.key_points.forEach(kp => {
        const li = document.createElement('li');
        const txt = typeof kp === 'object' ? (kp.text || '') : String(kp);
        const turnId = typeof kp === 'object' ? kp.source_turn_id : null;
        li.textContent = txt;
        if (turnId) {
          li.className = 'clickable';
          li.onclick = () => this.scrollToTurn(turnId);
        }
        ul.appendChild(li);
      });

      b.innerHTML = `<div class="sum-heading">Nội dung chính</div>`;
      b.appendChild(ul);
      box.appendChild(b);
    }

    // 3. Kết luận / Quyết định
    if (Array.isArray(sum.decisions) && sum.decisions.length > 0) {
      const b = document.createElement('div');
      b.className = 'sum-block';
      const itemsHtml = sum.decisions.map(d => `<li>${this.escapeHtml(d)}</li>`).join('');
      b.innerHTML = `
        <div class="sum-heading">Kết luận</div>
        <ul class="sum-list">${itemsHtml}</ul>
      `;
      box.appendChild(b);
    }

    // 4. Công việc cần làm
    if (Array.isArray(sum.action_items) && sum.action_items.length > 0) {
      const b = document.createElement('div');
      b.className = 'sum-block';
      const itemsHtml = sum.action_items.map(item => {
        if (typeof item === 'object') {
          const owner = item.owner ? `<span class="tag-owner">[${this.escapeHtml(item.owner)}]</span>` : '';
          const due = item.due ? ` <span style="color:var(--muted);font-size:11.5px;">(${this.escapeHtml(item.due)})</span>` : '';
          return `<li>${owner}${this.escapeHtml(item.task || '')}${due}</li>`;
        }
        return `<li>${this.escapeHtml(item)}</li>`;
      }).join('');
      b.innerHTML = `
        <div class="sum-heading">Công việc tiếp theo</div>
        <ul class="sum-list">${itemsHtml}</ul>
      `;
      box.appendChild(b);
    }
  }

  scrollToTurn(turnId) {
    document.querySelectorAll('.turn-item.highlight').forEach(el => el.classList.remove('highlight'));
    const target = document.getElementById(`turn_el_${turnId}`);
    if (target) {
      target.classList.add('highlight');
      target.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
  }

  async requestSummaryViaRest() {
    try {
      const res = await fetch('/api/v1/pipeline/meeting-summary', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ turns: this.turns })
      });
      if (!res.ok) throw new Error('Summary error');
      const data = await res.json();
      if (Array.isArray(data.turns)) {
        this.turns = data.turns;
        this.renderAllTurns();
      }
      this.currentSummary = data.summary;
      this.renderSummary(data.summary);
    } catch (e) {
      this.setSummaryEmpty('Lỗi khi tạo bản tóm tắt');
    }
  }

  async handleFileUpload(event) {
    const input = event.target;
    const file = input.files ? input.files[0] : null;
    if (!file) return;

    const list = document.getElementById('transcriptList');
    if (list) {
      list.innerHTML = '<div class="empty-state" style="color:var(--blue);font-weight:600;">Đang nhận diện ASR + DIAR...</div>';
    }
    this.setSummaryLoading('Đang xử lý...');

    try {
      const formData = new FormData();
      formData.append('file', file);

      const asrRes = await fetch('/api/v1/pipeline/asr', {
        method: 'POST',
        body: formData
      });
      if (!asrRes.ok) throw new Error('ASR failed');
      const asrData = await asrRes.json();
      this.turns = asrData.raw_turns || [];
      this.renderAllTurns();

      if (this.turns.length > 0) {
        this.setSummaryLoading('Đang tạo bản tóm tắt...');
        await this.requestSummaryViaRest();
      } else {
        this.setSummaryEmpty('Không nhận diện được hội thoại');
      }
    } catch (err) {
      if (list) list.innerHTML = '<div class="empty-state">Lỗi xử lý tệp âm thanh</div>';
      this.setSummaryEmpty('Chưa có bản tóm tắt');
    } finally {
      input.value = '';
    }
  }

  clearAll() {
    if (this.isRecording) {
      this.stopRecording();
    }
    this.turns = [];
    this.currentSummary = null;
    this.recSeconds = 0;
    const timerEl = document.getElementById('recTimer');
    if (timerEl) timerEl.textContent = '00:00';
    this.renderAllTurns();
    this.setSummaryEmpty('Ấn Dừng sau khi ghi âm để tạo tóm tắt');
  }

  copySummary() {
    if (!this.currentSummary) {
      this.toast('Chưa có tóm tắt');
      return;
    }
    const s = this.currentSummary;
    const lines = [];
    lines.push((s.title || 'BẢN TÓM TẮT CUỘC HỌP').toUpperCase());
    if (s.overview) lines.push(`\nTổng quan:\n${s.overview}`);
    if (Array.isArray(s.key_points) && s.key_points.length > 0) {
      lines.push('\nNội dung chính:');
      s.key_points.forEach(k => lines.push(`- ${typeof k === 'object' ? k.text : k}`));
    }
    if (Array.isArray(s.decisions) && s.decisions.length > 0) {
      lines.push('\nKết luận:');
      s.decisions.forEach(d => lines.push(`- ${d}`));
    }
    if (Array.isArray(s.action_items) && s.action_items.length > 0) {
      lines.push('\nCông việc tiếp theo:');
      s.action_items.forEach(a => {
        if (typeof a === 'object') {
          lines.push(`- [${a.owner || ''}] ${a.task || ''}`);
        } else {
          lines.push(`- ${a}`);
        }
      });
    }

    navigator.clipboard.writeText(lines.join('\n')).then(() => {
      this.toast('Đã sao chép');
    });
  }

  async exportWord() {
    if (!this.currentSummary) {
      this.toast('Chưa có tóm tắt');
      return;
    }
    try {
      const res = await fetch('/api/v1/pipeline/meeting-export-word', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          summary: this.currentSummary,
          turns: this.turns
        })
      });
      if (!res.ok) throw new Error('Export failed');
      const data = await res.json();
      if (data.download_url) {
        const a = document.createElement('a');
        a.href = data.download_url;
        a.download = data.filename || 'tom_tat_cuoc_hop.docx';
        document.body.appendChild(a);
        a.click();
        a.remove();
        this.toast('Đã tải file Word');
      }
    } catch (e) {
      this.toast('Lỗi xuất file Word');
    }
  }
}

window.meetingApp = new MeetingStudioApp();

