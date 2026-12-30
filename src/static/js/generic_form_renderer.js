/**
 * GenericFormRenderer: Trình render & điều phối biểu mẫu động cho các mẫu Bộ Y tế (01-29)
 * và mọi biểu mẫu mới mở rộng sau này từ `GET /api/v1/forms/{form_id}/schema`.
 * Hỗ trợ cấu trúc JSON nested (dot-path) và giữ interface đồng nhất với PainRecordRenderer.
 */
class GenericFormRenderer {
  constructor(
    containerId = 'formContentArea',
    navListId = 'pageNavList',
    instanceName = 'genericFormApp',
    onDirtyCallback = null
  ) {
    this.containerId = containerId;
    this.navListId = navListId;
    this.instanceName = instanceName;
    this.onDirtyCallback = onDirtyCallback;

    this.formId = null;
    this.schema = null;
    this.sample = {};
    this.fieldsMap = {};
    this.tocCollapsed = false;
    this._observer = null;
  }

  _escapeHtml(str) {
    if (str === null || str === undefined) return '';
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  _setByPath(obj, path, value) {
    if (!path) return;
    if (!path.includes('.')) {
      obj[path] = value;
      return;
    }
    const parts = path.split('.');
    let cur = obj;
    for (let i = 0; i < parts.length - 1; i++) {
      const p = parts[i];
      if (!cur[p] || typeof cur[p] !== 'object' || Array.isArray(cur[p])) {
        cur[p] = {};
      }
      cur = cur[p];
    }
    cur[parts[parts.length - 1]] = value;
  }

  _getByPath(obj, path) {
    if (!obj || !path) return undefined;
    if (Object.prototype.hasOwnProperty.call(obj, path)) return obj[path];
    if (!path.includes('.')) return undefined;
    const parts = path.split('.');
    let cur = obj;
    for (const p of parts) {
      if (cur && typeof cur === 'object' && p in cur) {
        cur = cur[p];
      } else {
        return undefined;
      }
    }
    return cur;
  }

  _domId(fieldId) {
    return `${this.instanceName}__${fieldId.replace(/[^a-zA-Z0-9_]/g, '_')}`;
  }

  async init(formId) {
    this.formId = formId || '01_noi_khoa';
    const res = await fetch(`/api/v1/forms/${encodeURIComponent(this.formId)}/schema`);
    if (!res.ok) {
      throw new Error(`Không nạp được schema biểu mẫu ${this.formId}`);
    }
    const payload = await res.json();
    this.schema = payload.schema;
    this.sample = payload.sample || {};
    this.fieldsMap = {};
    (this.schema.fields || []).forEach(f => {
      this.fieldsMap[f.field_id] = f;
    });

    if (this.instanceName === 'genericFormApp' && window.FieldEvidence) window.FieldEvidence.clear();
    if (this.instanceName === 'genericFormApp' && window.FieldLock) window.FieldLock.clear();
    this.renderTOC();
    this.renderSections();
    this._setupScrollSpy();

    if (this.instanceName === 'genericFormApp' && window.KsoapPanel && typeof window.KsoapPanel.refresh === 'function') {
      window.KsoapPanel.refresh();
    }
  }

  renderTOC() {
    const navList = document.getElementById(this.navListId);
    if (!navList || !this.schema) return;
    navList.innerHTML = '';

    (this.schema.sections || []).forEach((sec, idx) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.id = `${this.instanceName}_nav_${idx}`;
      btn.dataset.sectionIdx = String(idx);
      btn.dataset.searchText = `${sec.title_vi} ${sec.block_id}`.toLowerCase();
      btn.className =
        'w-full text-left px-2.5 py-2 rounded-lg text-[11px] font-medium transition-all flex items-center gap-2 hover:bg-surface-container-high text-on-surface-variant cursor-pointer';
      btn.innerHTML = `
        <span class="w-5 h-5 rounded-md bg-primary/10 text-primary text-[10px] font-bold flex items-center justify-center shrink-0">${idx + 1}</span>
        <span class="truncate flex-1">${this._escapeHtml(sec.title_vi)}</span>
      `;
      btn.onclick = () => this.scrollToSection(idx);
      navList.appendChild(btn);
    });
  }

  scrollToSection(idx) {
    const el = document.getElementById(`${this.instanceName}_sec_${idx}`);
    if (el) {
      el.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  }

  _isLongField(f) {
    if (f.type !== 'text') return false;
    const id = f.field_id;
    return (
      id.includes('quaTrinh') ||
      id.includes('tienSu') ||
      id.includes('lyDoVaoVien') ||
      id.includes('toanThan') ||
      id.includes('coQuan.') ||
      id.includes('benhNgoaiKhoa') ||
      id.includes('cacBoPhan') ||
      id.includes('tomTat') ||
      id.includes('xetNghiem') ||
      id.includes('huongDieuTri') ||
      id.includes('phuongPhap') ||
      id.includes('tinhTrangRaVien') ||
      id.includes('daXuLy') ||
      id.includes('bienChung') ||
      id.includes('yhct.')
    );
  }

  renderSections() {
    const container = document.getElementById(this.containerId);
    if (!container || !this.schema) return;

    const headerHtml = `
      <div class="bg-primary/5 border border-primary/20 rounded-xl p-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <div class="text-[10px] font-bold uppercase tracking-wider text-primary">${this._escapeHtml(this.schema.official_code || this.schema.code)} • ${this._escapeHtml(this.schema.category || '')}</div>
          <h2 class="text-base font-bold text-on-surface mt-0.5">${this._escapeHtml(this.schema.title_vi)}</h2>
        </div>
        <button type="button" onclick="window.${this.instanceName} && window.${this.instanceName}.fillDemoSample()" class="px-3 py-1.5 rounded-lg bg-surface-container-lowest border border-outline-variant text-[11px] font-bold text-primary hover:bg-primary/10 transition-colors cursor-pointer">
          Điền nhanh dữ liệu mẫu
        </button>
      </div>
    `;

    const sectionsHtml = (this.schema.sections || [])
      .map((sec, idx) => {
        const fieldsHtml = (sec.fields || [])
          .map(f => {
            const domId = this._domId(f.field_id);
            const isLong = this._isLongField(f);
            const colSpanClass = isLong ? 'md:col-span-2' : '';
            const priorityBadge =
              f.priority === 1
                ? '<span class="text-[9px] px-1.5 py-0.2 bg-primary/10 text-primary rounded font-bold">Chính</span>'
                : '';

            let controlHtml = '';
            if (f.type === 'checkbox') {
              controlHtml = `
                <label class="flex items-center gap-2 py-1.5 px-2.5 rounded-lg border border-outline-variant bg-surface-container-lowest hover:bg-surface-container cursor-pointer">
                  <input type="checkbox" id="${domId}" data-field-id="${this._escapeHtml(f.field_id)}" data-field-type="checkbox" class="rounded text-primary focus:ring-primary" onchange="window.${this.instanceName}._notifyDirty()"/>
                  <span class="text-xs font-medium text-on-surface">${this._escapeHtml(f.label_vi)}</span>
                </label>
              `;
              return `<div class="${colSpanClass} flex flex-col justify-end">${controlHtml}</div>`;
            }

            if (f.type === 'enum' && Array.isArray(f.enum_values) && f.enum_values.length > 0) {
              const opts = ['<option value="">-- Chọn --</option>']
                .concat(
                  f.enum_values.map(v => {
                    let lbl = String(v);
                    if (f.field_id === 'hanhChinh.gioi') lbl = v === 1 ? '1. Nam' : '2. Nữ';
                    if (f.field_id === 'hanhChinh.doiTuong') {
                      const map = { 1: '1. BHYT', 2: '2. Thu phí', 3: '3. Miễn', 4: '4. Khác' };
                      lbl = map[v] || lbl;
                    }
                    return `<option value="${this._escapeHtml(v)}">${this._escapeHtml(lbl)}</option>`;
                  })
                )
                .join('');
              controlHtml = `
                <select id="${domId}" data-field-id="${this._escapeHtml(f.field_id)}" data-field-type="enum" class="w-full bg-surface-container-lowest rounded-lg border border-outline-variant px-2.5 py-1.5 text-xs text-on-surface focus:ring-1 focus:ring-primary focus:border-primary" onchange="window.${this.instanceName}._notifyDirty()">
                  ${opts}
                </select>
              `;
            } else if (isLong) {
              controlHtml = `
                <textarea id="${domId}" rows="2" data-field-id="${this._escapeHtml(f.field_id)}" data-field-type="${this._escapeHtml(f.type)}" class="w-full bg-surface-container-lowest rounded-lg border border-outline-variant px-2.5 py-1.5 text-xs text-on-surface focus:ring-1 focus:ring-primary focus:border-primary resize-y" oninput="window.${this.instanceName}._notifyDirty()"></textarea>
              `;
            } else {
              controlHtml = `
                <input type="text" id="${domId}" data-field-id="${this._escapeHtml(f.field_id)}" data-field-type="${this._escapeHtml(f.type)}" class="w-full bg-surface-container-lowest rounded-lg border border-outline-variant px-2.5 py-1.5 text-xs text-on-surface focus:ring-1 focus:ring-primary focus:border-primary" oninput="window.${this.instanceName}._notifyDirty()"/>
              `;
            }

            return `
              <div class="${colSpanClass}">
                <div class="flex items-center justify-between gap-1 mb-1">
                  <label for="${domId}" class="text-[11px] font-semibold text-on-surface-variant">${this._escapeHtml(f.label_vi)}</label>
                  ${priorityBadge}
                </div>
                ${controlHtml}
              </div>
            `;
          })
          .join('');

        return `
          <div id="${this.instanceName}_sec_${idx}" data-section-idx="${idx}" class="bg-surface-container-lowest rounded-xl border border-outline-variant p-4 shadow-2xs space-y-3">
            <div class="flex items-center justify-between border-b border-outline-variant/60 pb-2">
              <div class="flex items-center gap-2">
                <span class="w-6 h-6 rounded-lg bg-primary text-on-primary text-xs font-bold flex items-center justify-center">${idx + 1}</span>
                <h3 class="text-xs font-bold text-on-surface uppercase tracking-wide">${this._escapeHtml(sec.title_vi)}</h3>
              </div>
              <span class="text-[10px] text-outline font-medium">Trang ${sec.page || 1}</span>
            </div>
            <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
              ${fieldsHtml}
            </div>
          </div>
        `;
      })
      .join('');

    container.innerHTML = headerHtml + sectionsHtml;
    this.renderCriticalFieldsSuggestions();
  }

  _setupScrollSpy() {
    if (this._observer) {
      this._observer.disconnect();
      this._observer = null;
    }
    const container = document.getElementById(this.containerId);
    if (!container) return;
    const cards = container.querySelectorAll('[data-section-idx]');
    if (!cards.length || typeof IntersectionObserver === 'undefined') return;

    this._observer = new IntersectionObserver(
      entries => {
        entries.forEach(entry => {
          if (entry.isIntersecting) {
            const idx = entry.target.dataset.sectionIdx;
            const navList = document.getElementById(this.navListId);
            if (!navList) return;
            navList.querySelectorAll('button').forEach(b => {
              const active = b.dataset.sectionIdx === idx;
              b.classList.toggle('bg-primary/10', active);
              b.classList.toggle('text-primary', active);
              b.classList.toggle('font-bold', active);
            });
          }
        });
      },
      { root: container, threshold: 0.2 }
    );
    cards.forEach(c => this._observer.observe(c));
  }

  _notifyDirty() {
    if (typeof this.onDirtyCallback === 'function') {
      this.onDirtyCallback();
    } else if (typeof window.markSessionDirty === 'function') {
      window.markSessionDirty();
    }
    this.renderCriticalFieldsSuggestions();
  }

  collectCurrentFormData() {
    const data = {
      templateId: this.formId,
      header: {
        tenBenhAn: this.schema ? this.schema.title_vi : '',
        maSo: this.schema ? this.schema.official_code : ''
      }
    };
    const container = document.getElementById(this.containerId);
    if (!container) return data;

    container.querySelectorAll('[data-field-id]').forEach(el => {
      const fid = el.dataset.fieldId;
      const ftype = el.dataset.fieldType;
      if (!fid) return;

      if (ftype === 'checkbox') {
        this._setByPath(data, fid, Boolean(el.checked));
      } else {
        const raw = (el.value || '').trim();
        if (raw !== '') {
          let val = raw;
          if (ftype === 'enum' && /^\d+$/.test(raw)) {
            val = parseInt(raw, 10);
          }
          this._setByPath(data, fid, val);
        }
      }
    });
    return data;
  }

  populateFormData(data, silent = true) {
    const container = document.getElementById(this.containerId);
    if (!container || !data) return;

    container.querySelectorAll('[data-field-id]').forEach(el => {
      const fid = el.dataset.fieldId;
      const ftype = el.dataset.fieldType;
      const val = this._getByPath(data, fid);
      if (val === undefined || val === null) return;

      if (ftype === 'checkbox') {
        el.checked = Boolean(val);
      } else {
        el.value = String(val);
      }
    });

    if (!silent) this._notifyDirty();
    this.renderCriticalFieldsSuggestions();
  }

  clearAllFormData(silent = true) {
    const container = document.getElementById(this.containerId);
    if (!container) return;
    if (this.instanceName === 'genericFormApp' && window.FieldEvidence) window.FieldEvidence.clear();
    if (this.instanceName === 'genericFormApp' && window.FieldLock) window.FieldLock.clear();
    container.querySelectorAll('[data-field-id]').forEach(el => {
      if (el.type === 'checkbox') {
        el.checked = false;
      } else {
        el.value = '';
      }
      el.classList.remove('ai-glow-active');
    });
    if (!silent) this._notifyDirty();
    this.renderCriticalFieldsSuggestions();
  }

  resetForm() {
    this.clearAllFormData(false);
    if (typeof showToast === 'function') {
      showToast('Đã xóa trắng biểu mẫu.');
    }
  }

  /** Ghi các cập nhật lên biểu mẫu, trừ ô bác sĩ đã sửa tay (`force`: ghi cả lên ô đó). Trả về những cập nhật đã ghi. */
  applyFormUpdates(updates, { force = false } = {}) {
    if (!Array.isArray(updates)) return [];
    if (!force && this.instanceName === 'genericFormApp' && window.FieldLock) updates = window.FieldLock.filter(updates);
    if (!updates.length) return updates;
    let firstUpdatedEl = null;

    updates.forEach(u => {
      const fid = u.field_id;
      if (!fid) return;
      const el = document.getElementById(this._domId(fid));
      if (!el) return;

      if (u.type === 'checkbox' || el.type === 'checkbox') {
        el.checked = Boolean(u.checked !== undefined ? u.checked : u.value);
      } else if (u.value !== undefined && u.value !== null) {
        el.value = String(u.value);
      }

      el.classList.add('ai-glow-active');
      setTimeout(() => el.classList.remove('ai-glow-active'), 3200);

      if (!firstUpdatedEl) firstUpdatedEl = el;
    });

    // Không kéo biểu mẫu đi khi bác sĩ đang xem bằng chứng của một ô
    if (firstUpdatedEl && !(window.FieldEvidence && window.FieldEvidence.isHolding())) {
      firstUpdatedEl.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
    if (this.instanceName === 'genericFormApp' && window.FieldEvidence) window.FieldEvidence.register(updates);
    this._notifyDirty();
    return updates;
  }

  async sendClinicalChat() {
    const inputEl = document.getElementById('chatExamInput');
    const transcriptEl = document.getElementById('transcriptArea');
    const liveIndicator = document.getElementById('liveProcessingIndicator');
    if (!inputEl) return;
    const text = inputEl.value.trim();
    if (!text) return;

    if (typeof window.markSessionDirty === 'function') {
      window.markSessionDirty();
    }
    const hint = document.getElementById('initialTranscriptHint');
    if (hint) hint.style.display = 'none';

    let chatTurnId = null;
    if (transcriptEl) {
      const bubble = document.createElement('div');
      bubble.className = 'flex justify-end';
      bubble.innerHTML = `
        <div class="bg-primary text-on-primary rounded-2xl rounded-tr-xs px-3.5 py-2 text-xs max-w-[85%] shadow-xs">
          <div class="font-bold text-[10px] text-white/80 pb-0.5">Speaker 1</div>
          <div>${this._escapeHtml(text)}</div>
        </div>
      `;
      transcriptEl.appendChild(bubble);
      transcriptEl.scrollTop = transcriptEl.scrollHeight;
      if (window.FieldEvidence) chatTurnId = window.FieldEvidence.tagChat(bubble);
    }
    inputEl.value = '';

    if (liveIndicator) liveIndicator.style.display = 'flex';
    if (typeof window.showFloatingFillingStatus === 'function') {
      window.showFloatingFillingStatus('Đang điền thông tin...');
    }

    try {
      const currentData = this.collectCurrentFormData();
      const res = await fetch(`/api/v1/forms/${encodeURIComponent(this.formId)}/extract`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          message: text,
          current_form_data: currentData
        })
      });

      if (res.ok) {
        const result = await res.json();
        if (transcriptEl) {
          const aiBubble = document.createElement('div');
          aiBubble.className = 'flex justify-start';
          aiBubble.innerHTML = `
            <div class="bg-surface-container text-on-surface rounded-2xl rounded-tl-xs px-3.5 py-2 text-xs max-w-[88%] shadow-xs border border-outline-variant/60">
              <div class="font-bold text-[10px] text-primary flex items-center gap-1 pb-0.5">
                <span class="material-symbols-outlined text-xs">smart_toy</span>
                <span>MediAI Trợ Lý (${this._escapeHtml(this.formId)})</span>
              </div>
              <div>${this._escapeHtml(result.message || 'Đã điền dữ liệu thành công!')}</div>
            </div>
          `;
          transcriptEl.appendChild(aiBubble);
          transcriptEl.scrollTop = transcriptEl.scrollHeight;
        }
        if (Array.isArray(result.updates)) {
          if (chatTurnId) result.updates.forEach(u => { u.source_turn_ids = [chatTurnId]; });
          this.applyFormUpdates(result.updates, { force: true });
          const nameUp = result.updates.find(u => u.field_id === 'hanhChinh.hoVaTen');
          if (nameUp && nameUp.value && typeof window.onPatientNameChanged === 'function') {
            window.onPatientNameChanged(nameUp.value);
          }
          if (typeof showToast === 'function') {
            showToast(`✨ AI đã điền ${result.updates.length} trường vào ${this.schema?.title_vi || this.formId}!`);
          }
        }
      }
    } catch (err) {
      console.error('[GenericFormRenderer] Chat error:', err);
    } finally {
      if (liveIndicator) liveIndicator.style.display = 'none';
      if (typeof window.hideFloatingFillingStatus === 'function') {
        window.hideFloatingFillingStatus('Hoàn tất');
      }
    }
  }

  fillDemoSample() {
    if (!this.sample || !Object.keys(this.sample).length) {
      if (typeof showToast === 'function') showToast('Biểu mẫu này chưa có dữ liệu mẫu.');
      return;
    }
    if (window.FieldEvidence) window.FieldEvidence.clear();
    if (window.FieldLock) window.FieldLock.clear();
    this.populateFormData(this.sample, false);
    if (this.sample.ksoap_summary && window.KsoapPanel && typeof window.KsoapPanel.set === 'function') {
      window.KsoapPanel.set(this.sample.ksoap_summary);
    }
    if (typeof showToast === 'function') {
      showToast(`Đã điền dữ liệu mẫu cho ${this.schema?.title_vi || this.formId}`);
    }
  }

  autoFillFromEncounter(code, name, ageGender, allergy, bp, hr, reason, symptoms, spo2, temp) {
    const patch = {
      header: { maNguoiBenh: code || '' },
      hanhChinh: { hoVaTen: (name || '').toUpperCase() },
      benhAn: {
        lyDoVaoVien: reason || symptoms || '',
        hoiBenh: { tienSuBanThan: allergy && allergy !== 'Không có' ? `Dị ứng: ${allergy}` : '' },
        khamBenh: {
          sinhHieu: {
            huyetAp: (bp || '').replace(/\s*mmHg/i, '').trim(),
            mach: (hr || '').replace(/\s*bpm/i, '').trim(),
            nhietDo: (temp || '').replace(/\s*°C/i, '').trim()
          }
        }
      }
    };
    const ag = String(ageGender || '');
    const ageM = ag.match(/(\d+)/);
    if (ageM) patch.hanhChinh.tuoi = ageM[1];
    if (/nữ/i.test(ag)) patch.hanhChinh.gioi = 2;
    else if (/nam/i.test(ag)) patch.hanhChinh.gioi = 1;

    this.populateFormData(patch, true);
  }

  getMissingCriticalFields() {
    const data = this.collectCurrentFormData();
    const missing = [];
    const name = this._getByPath(data, 'hanhChinh.hoVaTen');
    if (!name) missing.push({ field_id: 'hanhChinh.hoVaTen', label: 'Họ và tên' });
    const reason = this._getByPath(data, 'benhAn.lyDoVaoVien');
    if (!reason && this.fieldsMap['benhAn.lyDoVaoVien']) {
      missing.push({ field_id: 'benhAn.lyDoVaoVien', label: 'Lý do vào viện' });
    }
    return missing;
  }

  focusCriticalField(fieldId) {
    const el = document.getElementById(this._domId(fieldId)) || document.getElementById(fieldId);
    if (!el) return;
    el.scrollIntoView({ behavior: 'smooth', block: 'center' });
    setTimeout(() => {
      if (typeof el.focus === 'function') el.focus();
      const parentWrapper = el.closest('.form-group') || el.parentElement || el;
      parentWrapper.classList.add('field-pulse-highlight');
      setTimeout(() => parentWrapper.classList.remove('field-pulse-highlight'), 2200);
    }, 180);
  }

  renderCriticalFieldsSuggestions() {
    const missing = this.getMissingCriticalFields();
    if (typeof window.renderMissingFieldsDropdown === 'function') {
      window.renderMissingFieldsDropdown(
        missing.map(m => ({ id: m.field_id, label: m.label })),
        'genericFormApp'
      );
      return;
    }
    const bar = document.getElementById('missingFieldsSuggestionBar');
    if (!bar) return;
    if (!missing.length) {
      bar.innerHTML = '';
      return;
    }
    bar.innerHTML = missing
      .slice(0, 3)
      .map(
        m =>
          `<button type="button" onclick="document.getElementById('${this._domId(m.field_id)}')?.focus()" class="px-2 py-0.5 rounded-full bg-amber-50 border border-amber-200 text-amber-800 text-[10px] font-medium hover:bg-amber-100 cursor-pointer">Thiếu: ${this._escapeHtml(m.label)}</button>`
      )
      .join('');
  }

  toggleTOC() {
    const sidebar = document.getElementById('tocSidebar');
    const openBtn = document.getElementById('btnOpenTOC');
    const resizer = document.getElementById('tocResizer');
    this.tocCollapsed = !this.tocCollapsed;
    if (sidebar) sidebar.style.display = this.tocCollapsed ? 'none' : 'flex';
    if (resizer) resizer.style.display = this.tocCollapsed ? 'none' : 'flex';
    if (openBtn) openBtn.style.display = this.tocCollapsed ? 'flex' : 'none';
  }

  filterTOC(query) {
    const q = (query || '').trim().toLowerCase();
    const navList = document.getElementById(this.navListId);
    if (!navList) return;
    navList.querySelectorAll('button').forEach(btn => {
      const txt = btn.dataset.searchText || btn.textContent.toLowerCase();
      btn.style.display = !q || txt.includes(q) ? 'flex' : 'none';
    });
  }

  exportJSON() {
    const data = this.collectCurrentFormData();
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${this.formId || 'benh_an'}_${Date.now()}.json`;
    a.click();
    URL.revokeObjectURL(url);
    if (typeof showToast === 'function') showToast('Đã tải xuống file JSON bệnh án.');
  }
}

window.GenericFormRenderer = GenericFormRenderer;
window.genericFormApp = new GenericFormRenderer('formContentArea', 'pageNavList', 'genericFormApp');
