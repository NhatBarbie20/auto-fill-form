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

  const GROUPS = [
    ['present', 'ĐANG CÓ', '#b91c1c', '#fdecec'],
    ['absent', 'PHỦ NHẬN', '#545f6b', '#f0f2f4'],
    ['past', 'ĐÃ TỪNG', '#1c4fad', '#e8f1ff'],
    ['family', 'GIA ĐÌNH', '#6e339e', '#f5ebfc'],
    ['unknown', 'CHƯA RÕ', '#9e6105', '#fff5db']
  ];

  let isGenerating = false;
  let lastError = '';

  const esc = (v) => String(v == null ? '' : v)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

  function hasContent(s) {
    if (!s || typeof s !== 'object') return false;
    const kw = s.keywords || {};
    const subj = s.subjective || {};
    const a = s.assessment || {};
    return Object.values(kw).some(v => Array.isArray(v) && v.length)
      || Object.values(subj).some(v => (Array.isArray(v) ? v.length : !!v))
      || !!s.objective
      || Object.values(a).some(Boolean)
      || (Array.isArray(s.plan) && s.plan.length > 0);
  }

  function bar(title) {
    return `<div style="color:#1e3a8a;font-weight:800;font-size:13px;margin:12px 0 5px;">${title}</div>`;
  }

  function row(label, text) {
    if (!text || !String(text).trim()) return '';
    return `<div style="display:flex;margin:2px 0 4px;">
      <div style="width:118px;flex:none;font-weight:700;color:#1e3a8a;">${label}</div>
      <div style="flex:1;">${esc(text)}</div>
    </div>`;
  }

  function band(label) {
    return `<div style="display:flex;align-items:center;margin:6px 0 4px;">
      <span style="background:#edf2fa;border:1px solid #ccd8ec;color:#1e3a8a;font-weight:700;font-size:10px;padding:1px 7px;white-space:nowrap;">${label}</span>
      <span style="flex:1;border-top:1px solid #d9e0ec;"></span>
    </div>`;
  }

  function renderSummary(s) {
    const kw = s.keywords || {};
    const subj = s.subjective || {};
    const a = s.assessment || {};
    const timeline = (subj.timeline || []).filter(r => r && r.event);
    const steps = (s.plan || []).filter(p => p && p.step);
    let h = '';

    h += bar('I. Triệu chứng &amp; bệnh');
    let kwHtml = '';
    GROUPS.forEach(([key, label, fg, bg]) => {
      const items = (kw[key] || []).map(x => String(x).trim()).filter(Boolean);
      if (!items.length) return;
      kwHtml += `<div style="display:flex;align-items:flex-start;margin:3px 0;">
        <div style="width:74px;flex:none;font-weight:700;font-size:10.5px;padding-top:3px;color:${fg};">${label}</div>
        <div style="display:flex;flex-wrap:wrap;gap:3px 5px;">
          ${items.map(x => `<span style="border:1px solid ${fg};color:${fg};background:${bg};border-radius:4px;padding:1px 6px;font-size:11.5px;white-space:nowrap;">${esc(x)}</span>`).join('')}
        </div>
      </div>`;
    });
    h += kwHtml || '<div style="color:#6b7480;">Chưa trích được từ khóa.</div>';

    h += bar('II. Lời kể của người bệnh');
    h += row('Lý do khám:', subj.chief_complaint);
    if (timeline.length || subj.past_history) {
      h += band('Quá khứ');
      if (timeline.length) {
        h += `<div style="border-left:1.5px solid #b3c2e0;margin:2px 0 4px 8px;">${timeline.map(r => `
          <div style="display:flex;position:relative;margin:0 0 3px;padding-left:10px;">
            <span style="position:absolute;left:-4.5px;top:5px;width:7px;height:7px;border-radius:50%;background:#1e3a8a;"></span>
            <div style="width:108px;flex:none;font-weight:700;color:#1e3a8a;padding-right:6px;">${esc(r.when || '—')}</div>
            <div style="flex:1;">${esc(r.event)}</div>
          </div>`).join('')}</div>`;
      }
      h += row('Tiền sử khác:', subj.past_history);
    }
    if (subj.current_status || subj.current_medications || subj.life_impact) {
      h += band('Hiện tại');
      h += row('Tình trạng đau:', subj.current_status);
      h += row('Thuốc đang dùng:', subj.current_medications);
      h += row('Ảnh hưởng sống:', subj.life_impact);
    }

    h += bar('III. Thăm khám &amp; cận lâm sàng');
    h += s.objective
      ? `<div>${esc(s.objective)}</div>`
      : '<div style="color:#6b7480;">Chưa ghi nhận dữ kiện thăm khám khách quan trong buổi khám.</div>';

    h += bar('IV. Nhận định của bác sĩ');
    const aHtml = row('Chẩn đoán:', a.diagnosis) + row('Căn cứ:', a.reasoning) + row('Đã loại trừ:', a.ruled_out);
    h += aHtml || '<div style="color:#6b7480;">Chưa ghi nhận nhận định của bác sĩ.</div>';

    h += bar('V. Kế hoạch');
    h += steps.length
      ? `<ol style="margin:2px 0 0;padding-left:22px;list-style:decimal;">${steps.map(p => `
          <li style="margin-bottom:3px;">${esc(p.step)}${p.condition ? `<div style="color:#9e6105;font-size:11.5px;">Điều kiện: ${esc(p.condition)}</div>` : ''}</li>`).join('')}</ol>`
      : '<div style="color:#6b7480;">Chưa ghi nhận kế hoạch điều trị.</div>';

    return h;
  }

  function cardInnerHtml() {
    const s = window.currentKsoapSummary;
    const ready = hasContent(s);
    const btnLabel = isGenerating ? 'Đang tạo...' : (ready ? 'Tạo lại' : 'Tạo tóm tắt');
    let body = '';
    if (isGenerating) {
      body = '<div style="padding:8px 2px;color:#1e3a8a;">Đang tạo tóm tắt...</div>';
    } else if (ready) {
      body = renderSummary(s);
    } else if (lastError) {
      body = `<div style="padding:6px 2px;color:#b91c1c;">${esc(lastError)}</div>`;
    }
    const hasBody = !!body;
    return `
      <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;${hasBody ? 'border-bottom:1px solid #d9e0ec;padding-bottom:8px;margin-bottom:6px;' : ''}">
        <h2 style="font-size:14px;font-weight:800;color:#1e3a8a;margin:0;">Tóm tắt</h2>
        <button type="button" id="btnKsoapGenerate" ${isGenerating ? 'disabled' : ''}
          style="flex:none;border:1px solid #1e3a8a;color:${ready ? '#1e3a8a' : '#fff'};background:${ready ? '#fff' : '#1e3a8a'};font-weight:700;font-size:12px;padding:5px 12px;border-radius:8px;cursor:pointer;opacity:${isGenerating ? '.6' : '1'};">
          ${btnLabel}
        </button>
      </div>
      <div style="font-family:'Times New Roman', Times, 'Liberation Serif', serif;font-size:13.5px;line-height:1.45;color:#1f2328;">${body}</div>`;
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
      card.style.cssText = 'background:#fff;border:1px solid #c7d2e6;border-left:4px solid #1e3a8a;border-radius:12px;padding:14px 16px;margin-bottom:14px;box-shadow:0 1px 3px rgba(0,0,0,.06);';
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
