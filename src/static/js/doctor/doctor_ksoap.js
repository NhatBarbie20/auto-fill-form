/**
 * Doctor Portal — Trang 2: TỔNG HỢP CA KHÁM THEO ĐỊNH DẠNG K-SOAP
 *
 * - Hiển thị một khối "Trang 2" ngay sau Trang 1 trong màn Nhập liệu (kèm mục trong Mục lục).
 * - Giữ bản tổng hợp của ca đang khám ở window.currentKsoapSummary; bản in A4 và thao tác ký số đọc từ đó.
 * - Bản tổng hợp được AI viết MỘT LẦN khi kết thúc ca (sau khi tải file ghi âm xong / khi dừng ghi âm);
 *   bác sĩ có thể bấm "Tạo lại" nếu đã sửa bệnh án.
 */
(function () {
  const CARD_ID = 'ksoap_page_section';
  const NAV_ID = 'nav_ksoap_btn';

  // Tông màu tối giản cho các nhóm từ khóa (chữ xám đậm, nền trung tính)
  const GROUPS = [
    ['present', 'Đang có', '#1e293b', '#f1f5f9'],
    ['absent', 'Phủ nhận', '#475569', '#f8fafc'],
    ['past', 'Đã từng', '#334155', '#f8fafc'],
    ['family', 'Gia đình', '#334155', '#f8fafc'],
    ['unknown', 'Chưa rõ', '#475569', '#f8fafc']
  ];

  let isGenerating = false;
  let lastError = '';

  const esc = (v) => String(v == null ? '' : v)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

  function hasContent(s) {
    if (!s || typeof s !== 'object') return false;
    const pi = s.patient_info || {};
    const kw = s.keywords || {};
    const subj = s.subjective || {};
    const a = s.assessment || {};
    return Object.values(pi).some(Boolean)
      || Object.values(kw).some(v => Array.isArray(v) && v.length)
      || Object.values(subj).some(v => (Array.isArray(v) ? v.length : !!v))
      || !!s.objective
      || Object.values(a).some(Boolean)
      || (Array.isArray(s.plan) && s.plan.length > 0);
  }

  function resolvePatientInfo(s) {
    const pi = Object.assign({}, (s && s.patient_info) || {});
    // Bổ sung fallback từ form hiện tại cho ca khám cũ chưa có patient_info
    const ctrl = (typeof window.getActiveFormController === 'function') ? window.getActiveFormController() : null;
    const app = ctrl || window.painRecordApp || window.genericFormApp;
    const fd = (app && typeof app.collectCurrentFormData === 'function') ? (app.collectCurrentFormData() || {}) : {};
    const hc = (fd.hanhChinh && typeof fd.hanhChinh === 'object') ? fd.hanhChinh : {};
    const hdr = (fd.header && typeof fd.header === 'object') ? fd.header : {};
    const fv = (...keys) => {
      for (const k of keys) {
        const v = fd[k] ?? fd['inp_' + k] ?? hc[k] ?? hdr[k];
        if (v !== undefined && v !== null && v !== false && typeof v !== 'object' && String(v).trim()) {
          return String(v).trim();
        }
      }
      return '';
    };
    let g = pi.gender || fv('gender', 'gioi', 'gioiTinh');
    if (g === '1') g = 'Nam';
    else if (g === '2') g = 'Nữ';

    return {
      full_name: pi.full_name || fv('patient_name', 'hoVaTen', 'hoTen'),
      dob: pi.dob || fv('dob', 'sinhNgay', 'ngaySinh'),
      age: pi.age || fv('age', 'tuoi'),
      gender: g,
      phone: pi.phone || fv('mobile_phone', 'phone', 'dienThoai', 'soDienThoai', 'home_phone'),
      address: pi.address || fv('address', 'diaChi', 'choOHienNay'),
      occupation: pi.occupation || fv('occupation', 'job', 'ngheNghiep'),
      pid: pi.pid || fv('pid', 'maNguoiBenh', 'maYT', 'soLuuTru', 'soNgoaiTru')
    };
  }

  function bar(title) {
    return `<div style="color:#0f172a;font-weight:700;font-size:13.5px;margin:12px 0 4px;letter-spacing:.1px;">${title}</div>`;
  }

  function sectionBody(innerHtml) {
    return `<div style="padding-left:16px;font-size:12px;line-height:1.5;color:#1e293b;">${innerHtml}</div>`;
  }

  function row(label, text) {
    if (!text || !String(text).trim()) return '';
    return `<div style="display:flex;margin:2px 0 3px;">
      <div style="width:112px;flex:none;font-weight:600;color:#475569;">${label}</div>
      <div style="flex:1;color:#0f172a;">${esc(text)}</div>
    </div>`;
  }

  function band(label) {
    return `<div style="display:flex;align-items:center;gap:8px;margin:6px 0 3px;">
      <span style="color:#475569;font-weight:700;font-size:11px;text-transform:uppercase;letter-spacing:.3px;white-space:nowrap;">${label}</span>
      <span style="flex:1;border-top:1px solid #e2e8f0;"></span>
    </div>`;
  }

  function renderSummary(s) {
    const pi = resolvePatientInfo(s);
    const kw = s.keywords || {};
    const subj = s.subjective || {};
    const a = s.assessment || {};
    const timeline = (subj.timeline || []).filter(r => r && r.event);
    const steps = (s.plan || []).filter(p => p && p.step);
    let h = '';

    // I. Thông tin người bệnh
    h += bar('I. Thông tin người bệnh');
    const infoRows = [
      row('Họ và tên:', pi.full_name),
      row('Ngày sinh:', pi.dob),
      row('Tuổi:', pi.age),
      row('Giới tính:', pi.gender),
      row('Số điện thoại:', pi.phone),
      row('Địa chỉ:', pi.address),
      row('Nghề nghiệp:', pi.occupation),
      row('Mã bệnh nhân:', pi.pid)
    ].join('');
    h += sectionBody(infoRows || '<div style="color:#64748b;">Chưa ghi nhận thông tin hành chính.</div>');

    // II. Triệu chứng & bệnh
    h += bar('II. Triệu chứng &amp; bệnh');
    let kwHtml = '';
    GROUPS.forEach(([key, label, fg, bg]) => {
      const items = (kw[key] || []).map(x => String(x).trim()).filter(Boolean);
      if (!items.length) return;
      kwHtml += `<div style="display:flex;align-items:flex-start;margin:3px 0;">
        <div style="width:74px;flex:none;font-weight:600;font-size:11px;padding-top:2px;color:#475569;">${label}:</div>
        <div style="display:flex;flex-wrap:wrap;gap:3px 5px;">
          ${items.map(x => `<span style="border:1px solid #cbd5e1;color:${fg};background:${bg};border-radius:4px;padding:1px 6px;font-size:11px;white-space:nowrap;">${esc(x)}</span>`).join('')}
        </div>
      </div>`;
    });
    h += sectionBody(kwHtml || '<div style="color:#64748b;">Chưa trích được từ khóa.</div>');

    // III. Lời kể của người bệnh
    h += bar('III. Lời kể của người bệnh');
    let subjHtml = row('Lý do khám:', subj.chief_complaint);
    if (timeline.length || subj.past_history) {
      subjHtml += band('Quá khứ');
      if (timeline.length) {
        subjHtml += `<div style="border-left:1.5px solid #cbd5e1;margin:2px 0 4px 6px;">${timeline.map(r => `
          <div style="display:flex;position:relative;margin:0 0 3px;padding-left:10px;">
            <span style="position:absolute;left:-3.5px;top:6px;width:5px;height:5px;border-radius:50%;background:#475569;"></span>
            <div style="width:102px;flex:none;font-weight:600;color:#334155;padding-right:6px;">${esc(r.when || '—')}</div>
            <div style="flex:1;color:#0f172a;">${esc(r.event)}</div>
          </div>`).join('')}</div>`;
      }
      subjHtml += row('Tiền sử khác:', subj.past_history);
    }
    if (subj.current_status || subj.current_medications || subj.life_impact) {
      subjHtml += band('Hiện tại');
      subjHtml += row('Tình trạng đau:', subj.current_status);
      subjHtml += row('Thuốc đang dùng:', subj.current_medications);
      subjHtml += row('Ảnh hưởng sống:', subj.life_impact);
    }
    h += sectionBody(subjHtml || '<div style="color:#64748b;">Chưa ghi nhận lời kể của người bệnh.</div>');

    // IV. Thăm khám & cận lâm sàng
    h += bar('IV. Thăm khám &amp; cận lâm sàng');
    h += sectionBody(
      s.objective
        ? `<div>${esc(s.objective)}</div>`
        : '<div style="color:#64748b;">Chưa ghi nhận dữ kiện thăm khám khách quan trong buổi khám.</div>'
    );

    // V. Nhận định của bác sĩ
    h += bar('V. Nhận định của bác sĩ');
    const aHtml = row('Chẩn đoán:', a.diagnosis) + row('Căn cứ:', a.reasoning) + row('Đã loại trừ:', a.ruled_out);
    h += sectionBody(aHtml || '<div style="color:#64748b;">Chưa ghi nhận nhận định của bác sĩ.</div>');

    // VI. Kế hoạch
    h += bar('VI. Kế hoạch');
    h += sectionBody(
      steps.length
        ? `<ol style="margin:2px 0 0;padding-left:18px;list-style:decimal;">${steps.map(p => `
            <li style="margin-bottom:3px;">${esc(p.step)}${p.condition ? `<div style="color:#64748b;font-size:11px;font-style:italic;">Điều kiện: ${esc(p.condition)}</div>` : ''}</li>`).join('')}</ol>`
        : '<div style="color:#64748b;">Chưa ghi nhận kế hoạch điều trị.</div>'
    );

    return h;
  }

  function cardInnerHtml() {
    const s = window.currentKsoapSummary;
    const ready = hasContent(s);
    const btnLabel = isGenerating ? 'Đang tạo...' : (ready ? 'Tạo lại' : 'Tạo tóm tắt');
    let body = '';
    if (isGenerating) {
      body = '<div style="padding:8px 2px;color:#334155;font-size:12px;">Đang tạo tóm tắt...</div>';
    } else if (ready) {
      body = renderSummary(s);
    } else if (lastError) {
      body = `<div style="padding:6px 2px;color:#b91c1c;font-size:12px;">${esc(lastError)}</div>`;
    }
    const hasBody = !!body;
    return `
      <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;${hasBody ? 'border-bottom:1px solid #e2e8f0;padding-bottom:8px;margin-bottom:6px;' : ''}">
        <h2 style="font-size:14px;font-weight:700;color:#0f172a;margin:0;">Tóm tắt</h2>
        <button type="button" id="btnKsoapGenerate" ${isGenerating ? 'disabled' : ''}
          style="flex:none;border:1px solid #cbd5e1;color:${ready ? '#0f172a' : '#fff'};background:${ready ? '#fff' : '#1e3a8a'};font-weight:600;font-size:12px;padding:4px 11px;border-radius:6px;cursor:pointer;opacity:${isGenerating ? '.6' : '1'};">
          ${btnLabel}
        </button>
      </div>
      <div style="font-family:'Times New Roman', Times, 'Liberation Serif', serif;color:#0f172a;">${body}</div>`;
  }

  function ensureCard() {
    const container = document.getElementById('formContentArea');
    if (!container) return;
    const anchor =
      container.querySelector('#page_section_1') ||
      container.querySelector('#genericFormApp_sec_0') ||
      container.firstElementChild;
    if (!anchor) return;

    let card = document.getElementById(CARD_ID);
    if (!card) {
      card = document.createElement('div');
      card.id = CARD_ID;
      // Không dùng class/thuộc tính data-page của các trang biểu mẫu để không ảnh hưởng tới bộ đếm trang & thu thập dữ liệu
      card.style.cssText = 'background:#fff;border:1px solid #e2e8f0;border-radius:10px;padding:14px 16px;margin-bottom:14px;';
    }
    if (card.nextElementSibling !== anchor) anchor.insertAdjacentElement('beforebegin', card);
    card.innerHTML = cardInnerHtml();
    const btn = card.querySelector('#btnKsoapGenerate');
    if (btn) btn.onclick = () => generate({ manual: true });
  }

  function ensureNav() {
    const nav = document.getElementById('pageNavList');
    if (!nav || document.getElementById(NAV_ID)) return;
    const first =
      nav.querySelector('#nav_page_btn_1') ||
      nav.querySelector('#genericFormApp_nav_0') ||
      nav.firstElementChild;
    if (!first) return;
    const btn = document.createElement('button');
    btn.id = NAV_ID;
    btn.type = 'button';
    btn.dataset.searchText = 'k tóm tắt summary ksoap';
    btn.className = 'w-full text-left p-2 rounded-lg text-xs font-semibold flex items-center gap-2 transition-all hover:bg-surface-container text-on-surface-variant cursor-pointer';
    btn.innerHTML = `
      <span class="w-5 h-5 rounded-md flex items-center justify-center font-bold text-[10px] shrink-0 bg-primary/10 text-primary">K</span>
      <span class="truncate font-medium text-[11px] flex-1">Tóm tắt K-SOAP</span>`;
    btn.onclick = () => {
      if (typeof switchExamRightPaneMode === 'function') switchExamRightPaneMode('form');
      const card = document.getElementById(CARD_ID);
      if (card) card.scrollIntoView({ behavior: 'smooth', block: 'start' });
    };
    first.insertAdjacentElement('beforebegin', btn);
  }

  function refresh() {
    ensureCard();
    ensureNav();
    // Đang xem bản in A4 → nạp lại để Trang 2 hiện nội dung mới
    const a4 = document.getElementById('formA4PreviewContainer');
    if (a4 && a4.style.display !== 'none' && typeof renderLiveA4Preview === 'function') {
      renderLiveA4Preview();
    }
  }

  function currentTurns(explicitTurns) {
    if (Array.isArray(explicitTurns) && explicitTurns.length) return explicitTurns;
    if (Array.isArray(window.currentUploadedTranscriptTurns) && window.currentUploadedTranscriptTurns.length) return window.currentUploadedTranscriptTurns;
    if (Array.isArray(window.currentLiveTranscriptTurns) && window.currentLiveTranscriptTurns.length) return window.currentLiveTranscriptTurns;
    return [];
  }

  /**
   * Gọi AI viết trang tổng hợp.
   * opts.turns: lượt thoại; opts.manual: do bác sĩ bấm nút; opts.onlyIfMissing: bỏ qua nếu ca này đã có bản tổng hợp.
   */
  async function generate(opts = {}) {
    if (isGenerating) return window.currentKsoapSummary || null;
    if (opts.onlyIfMissing && hasContent(window.currentKsoapSummary)) return window.currentKsoapSummary;

    const ctrl = (typeof window.getActiveFormController === 'function') ? window.getActiveFormController() : null;
    const app = ctrl || window.painRecordApp || window.genericFormApp;
    const formData = (app && typeof app.collectCurrentFormData === 'function') ? app.collectCurrentFormData() : {};
    const formId = window.activeFormId || '30_benh_an_dau';
    const turns = currentTurns(opts.turns);

    isGenerating = true;
    lastError = '';
    ensureCard();
    if (typeof window.showFloatingFillingStatus === 'function') window.showFloatingFillingStatus('Đang tạo tóm tắt K-SOAP...');

    let summary = null;
    try {
      const res = await fetch('/api/v1/pipeline/ksoap-summary', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ labeled_turns: turns, form_data: formData, form_id: formId })
      });
      if (!res.ok) throw new Error(`Máy chủ trả về lỗi ${res.status}`);
      const data = await res.json();
      summary = data && data.summary ? data.summary : null;
      if (!summary) lastError = (data && data.message) || 'Chưa tạo được tóm tắt K-SOAP.';
    } catch (err) {
      console.warn('[K-SOAP] Không tạo được trang tổng hợp:', err);
      lastError = 'Chưa tạo được tóm tắt K-SOAP.';
    }

    isGenerating = false;
    if (summary) {
      window.currentKsoapSummary = summary;
      if (typeof markSessionDirty === 'function') markSessionDirty();
    }
    if (typeof window.hideFloatingFillingStatus === 'function') {
      window.hideFloatingFillingStatus(summary ? 'Đã có tóm tắt K-SOAP' : 'Chưa tạo được tóm tắt');
    }
    if (typeof showToast === 'function') {
      showToast(summary ? 'Đã tạo bản tóm tắt K-SOAP.' : (lastError || 'Chưa tạo được tóm tắt.'));
    }
    refresh();
    return summary;
  }

  function isReady() {
    return hasContent(window.currentKsoapSummary);
  }

  function setSummary(summary) {
    window.currentKsoapSummary = hasContent(summary) ? summary : null;
    lastError = '';
    refresh();
  }

  function clear() {
    window.currentKsoapSummary = null;
    lastError = '';
    isGenerating = false;
    ensureCard();
  }

  function install() {
    const app = window.painRecordApp;
    if (app && !app.__ksoapPatched) {
      app.__ksoapPatched = true;
      ['renderAllPages', 'renderNavigation'].forEach((name) => {
        if (typeof app[name] !== 'function') return;
        const original = app[name].bind(app);
        app[name] = function (...args) {
          const result = original(...args);
          try { ensureCard(); ensureNav(); } catch (e) { console.warn('[K-SOAP] render notice:', e); }
          return result;
        };
      });
    }
    ensureCard();
    ensureNav();
  }

  window.KsoapPanel = { generate, set: setSummary, clear, refresh, hasContent, isReady };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', install);
  } else {
    install();
  }
  // Renderer khởi tạo biểu mẫu trong DOMContentLoaded của nó → cài lại sau một nhịp để chắc chắn khối Trang 2 đã có
  window.addEventListener('load', () => setTimeout(install, 0));
})();
