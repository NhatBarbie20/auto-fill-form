/**
 * Doctor Portal - Active Exam Studio, Preview & Multi-Format Export Controller
 * Connected with /api/v1/pipeline/export-word and /api/pain-record/export
 */

let activeCurrentPatientCode = '';
let activeCurrentPatientName = '';
let isWalkInExam = false;
let smartMatchedPatient = null;
let smartMatchDebounceTimer = null;
let currentPreviewMode = 'summary'; // 'summary' | 'full'
let isCurrentSessionDirty = false;
let currentSessionId = null;
let pendingExitCallback = null;
window.activeFormId = '30_benh_an_dau';

/**
 * Trả về controller biểu mẫu đang kích hoạt (PainRecordRenderer cho 30_benh_an_dau, GenericFormRenderer cho các mẫu khác)
 */
function getActiveFormController() {
  if (window.activeFormId === '30_benh_an_dau') {
    return window.painRecordApp || (typeof painRecordApp !== 'undefined' ? painRecordApp : null);
  }
  return window.genericFormApp || null;
}
window.getActiveFormController = getActiveFormController;

/**
 * Nạp danh sách 30+ biểu mẫu vào dropdown #examFormSelector (nhóm theo chuyên khoa)
 */
async function loadAvailableFormsSelector() {
  const sel = document.getElementById('examFormSelector');
  if (!sel) return;
  try {
    const res = await fetch('/api/v1/forms/');
    if (!res.ok) return;
    const payload = await res.json();
    const templates = payload.templates || [];
    if (!templates.length) return;

    const groups = {};
    templates.forEach(t => {
      const cat = t.category || 'Khác';
      if (!groups[cat]) groups[cat] = [];
      groups[cat].push(t);
    });

    const PRIORITY_CATEGORY = 'Chuyên Khoa Điều Trị Đau (Pain Clinic)';
    const orderedCats = Object.keys(groups).sort((a, b) => {
      if (a === PRIORITY_CATEGORY) return -1;
      if (b === PRIORITY_CATEGORY) return 1;
      return 0;
    });

    sel.innerHTML = '';
    orderedCats.forEach(cat => {
      const items = groups[cat];
      const og = document.createElement('optgroup');
      og.label = cat;
      items.forEach(t => {
        const opt = document.createElement('option');
        opt.value = t.id;
        opt.textContent = `${t.code ? t.code + ' - ' : ''}${t.title}`;
        og.appendChild(opt);
      });
      sel.appendChild(og);
    });
    sel.value = window.activeFormId || '30_benh_an_dau';
  } catch (e) {
    console.warn('[DoctorExam] Không nạp được danh sách mẫu bệnh án:', e);
  }
}

/**
 * Chuyển biểu mẫu bệnh án đang sử dụng trong Studio (tự động build prompt tương ứng ở backend)
 */
async function switchActiveForm(formId) {
  const targetId = formId || '30_benh_an_dau';
  if (window.activeFormId === targetId) return;

  window.activeFormId = targetId;
  const sel = document.getElementById('examFormSelector');
  if (sel) sel.value = targetId;

  const isPainRecord = targetId === '30_benh_an_dau';
  if (isPainRecord) {
    if (window.painRecordApp) {
      await window.painRecordApp.init();
      window.painRecordApp.clearAllFormData(true);
    }
    if (window.KsoapPanel && typeof window.KsoapPanel.refresh === 'function') {
      window.KsoapPanel.refresh();
    }
  } else if (window.genericFormApp) {
    await window.genericFormApp.init(targetId);
  }

  // Prefill thông tin bệnh nhân đang khám nếu có
  const ctrl = getActiveFormController();
  if (ctrl && typeof ctrl.autoFillFromEncounter === 'function' && activeCurrentPatientName && !isWalkInExam) {
    const p = window.patientDatabase ? window.patientDatabase[activeCurrentPatientCode] : null;
    if (p) {
      ctrl.autoFillFromEncounter(
        p.id, p.name, `${p.age || ''} tuổi, ${p.gender || ''}`,
        p.allergies || 'Không có', p.vitals?.bp || '', p.vitals?.hr || '',
        '', '', p.vitals?.spo2 || '', p.vitals?.temp || ''
      );
    } else {
      ctrl.autoFillFromEncounter(activeCurrentPatientCode, activeCurrentPatientName, '', 'Không có', '', '', '', '', '', '');
    }
  }

  if (currentRightPaneMode === 'a4') {
    renderLiveA4Preview();
  }
  showToast(`Đã chuyển sang biểu mẫu: ${sel?.selectedOptions?.[0]?.textContent || targetId}`);
}
window.switchActiveForm = switchActiveForm;

document.addEventListener('DOMContentLoaded', () => {
  loadAvailableFormsSelector();
});

/**
 * Đánh dấu phiên khám hiện tại đã có dữ liệu (thoại, sửa form, audio)
 */
function markSessionDirty() {
  isCurrentSessionDirty = true;
}

/**
 * Dọn sạch triệt để toàn bộ trạng thái Studio phiên khám:
 * - Audio, microphone, WebSocket kết nối backend
 * - Bóng chat transcript & chat input
 * - Form 19 trang Bệnh Án Đau & các thang điểm
 * - Bản xem trước Vinmec A4
 */
function resetConsultationStudio() {
  console.log('[DoctorExam] Thực hiện Reset dọn sạch Studio ca khám');
  window.currentKsoapSummary = null;
  window.currentUploadedTranscriptTurns = null;
  window.currentLiveTranscriptTurns = null;
  if (window.KsoapPanel) window.KsoapPanel.clear();

  // 1. Dọn dẹp tài nguyên âm thanh & ngắt WebSocket
  if (typeof cleanupAllAudioAndWs === 'function') {
    cleanupAllAudioAndWs();
  }

  // 2. Dọn sạch toàn bộ bóng chat & khôi phục dòng hướng dẫn ban đầu
  const transcriptArea = document.getElementById('transcriptArea');
  if (transcriptArea) {
    transcriptArea.innerHTML = `
      <div id="initialTranscriptHint" class="text-[11px] text-outline text-center font-medium py-3">Sẵn sàng ghi âm khám bệnh</div>
      <div id="liveProcessingIndicator" style="display: none;" class="flex gap-2 items-center text-xs text-primary py-1">
        <span class="font-medium text-xs">Đang điền dữ liệu...</span>
      </div>
    `;
  }
  const chatInput = document.getElementById('chatExamInput');
  if (chatInput) chatInput.value = '';

  // 3. Xóa trắng toàn bộ dữ liệu biểu mẫu hiện tại
  const ctrl = getActiveFormController();
  if (ctrl && typeof ctrl.clearAllFormData === 'function') {
    ctrl.clearAllFormData(true);
  }
  if (window.activeFormId === '30_benh_an_dau' && window.painRecordApp && typeof window.painRecordApp.renderPage === 'function') {
    window.painRecordApp.renderPage(1);
  }

  // 4. Xóa trắng iframe bản in A4
  const iframe = document.getElementById('previewA4Iframe');
  if (iframe) iframe.srcdoc = '';

  // 5. Đặt lại cờ trạng thái phiên
  isCurrentSessionDirty = false;
  currentSessionId = null;
  pendingExitCallback = null;
  dismissSmartMatch();
}

/**
 * Bắt đầu phiên khám với bệnh nhân cụ thể từ Hàng Đợi hoặc Tiếp Đón
 */
function startExamPatient(code, name, ageGender, allergy, bp, hr, reason, symptoms, spo2, temp, fee = '150.000 ₫') {
  // BƯỚC 1: Reset sạch hoàn toàn phiên khám trước
  resetConsultationStudio();

  isWalkInExam = false;
  smartMatchedPatient = null;
  activeCurrentPatientCode = code || '';
  activeCurrentPatientName = name || 'Bệnh Nhân';
  currentSessionId = 'EXAM-' + Date.now();
  isCurrentSessionDirty = false;
  dismissSmartMatch();

  document.getElementById('queueStateContainer').style.display = 'none';
  document.getElementById('activeExamStudio').style.display = 'flex';

  // Minimalist Header: Tên • Tuổi • Giới tính
  const patLabel = document.getElementById('activePatInfoLabel');
  if (patLabel) patLabel.textContent = `${name} • ${ageGender}`;
  
  // Khởi tạo Form và tự động điền dữ liệu tiếp đón ban đầu
  const ctrl = getActiveFormController();
  if (ctrl) {
    if (!ctrl.schema && typeof ctrl.init === 'function') {
      ctrl.init(window.activeFormId);
    }
    setTimeout(() => {
      const activeCtrl = getActiveFormController();
      if (activeCtrl && typeof activeCtrl.autoFillFromEncounter === 'function') {
        activeCtrl.autoFillFromEncounter(code, name, ageGender, allergy, bp, hr, reason, symptoms, spo2, temp, fee);
      }
    }, 180);
  }

  showToast(`Đã bắt đầu phiên khám bệnh nhân ${name}`);
}

/**
 * Bắt đầu phiên khám mới với biểu mẫu để trống (Khám ngay)
 */
function startBlankExamNow() {
  // BƯỚC 1: Reset sạch hoàn toàn phiên khám trước
  resetConsultationStudio();

  isWalkInExam = true;
  smartMatchedPatient = null;
  activeCurrentPatientCode = '';
  activeCurrentPatientName = '';
  currentSessionId = 'EXAM-' + Date.now();
  isCurrentSessionDirty = false;
  dismissSmartMatch();

  document.getElementById('queueStateContainer').style.display = 'none';
  document.getElementById('activeExamStudio').style.display = 'flex';

  // Header: Ca khám nhanh
  const patLabel = document.getElementById('activePatInfoLabel');
  if (patLabel) patLabel.textContent = 'Ca khám nhanh';

  const ctrl = getActiveFormController();
  if (ctrl) {
    if (!ctrl.schema && typeof ctrl.init === 'function') {
      ctrl.init(window.activeFormId);
    }
    setTimeout(() => {
      const activeCtrl = getActiveFormController();
      if (activeCtrl && typeof activeCtrl.clearAllFormData === 'function') {
        activeCtrl.clearAllFormData(true);
      }
      if (window.activeFormId === '30_benh_an_dau' && activeCtrl && typeof activeCtrl.renderPage === 'function') {
        activeCtrl.renderPage(1);
      }
    }, 120);
  }

  showToast('Đã vào phiên khám ngay.');
}

/**
 * Xử lý khi tên bệnh nhân thay đổi (nhập tay hoặc AI bóc tách)
 */
function onPatientNameChanged(name) {
  if (!isWalkInExam) return;
  if (!name || name.trim().length < 2) {
    dismissSmartMatch();
    return;
  }
  clearTimeout(smartMatchDebounceTimer);
  smartMatchDebounceTimer = setTimeout(() => {
    checkSmartMatchForWalkIn(name.trim());
  }, 400);
}

/**
 * Tìm kiếm bệnh nhân cũ khớp với tên vừa nhận diện được
 */
async function checkSmartMatchForWalkIn(name) {
  try {
    const res = await fetch(`/api/v1/encounters/match-patient?name=${encodeURIComponent(name)}`);
    if (!res.ok) return;
    const data = await res.json();
    if (Array.isArray(data) && data.length > 0) {
      smartMatchedPatient = data[0];
      showSmartMatchBanner(data[0]);
    } else {
      smartMatchedPatient = null;
      dismissSmartMatch();
    }
  } catch (err) {
    console.error('Smart match error:', err);
  }
}

/**
 * Hiển thị thanh banner gợi ý ghép hồ sơ
 */
function showSmartMatchBanner(pat) {
  const banner = document.getElementById('smartMatchBanner');
  const textEl = document.getElementById('smartMatchText');
  if (banner && textEl) {
    const info = [pat.name, pat.id, pat.gender, pat.age ? `${pat.age}T` : '', pat.phone ? `SĐT: ${pat.phone}` : ''].filter(Boolean).join(' • ');
    textEl.innerHTML = `Phát hiện hồ sơ có sẵn: <strong>${escapeHtml(pat.name)}</strong> (${escapeHtml(pat.id)}) ${pat.phone ? '• ' + escapeHtml(pat.phone) : ''}`;
    banner.classList.remove('hidden');
    banner.style.display = 'flex';
  }
}

/**
 * Bác sĩ nhấp Đồng ý ghép vào hồ sơ có sẵn
 */
function applySmartMatch() {
  if (!smartMatchedPatient) return;
  const pat = smartMatchedPatient;
  activeCurrentPatientCode = pat.id;
  activeCurrentPatientName = pat.name;
  
  const nameInp = document.getElementById('inp_patient_name') || document.querySelector('[name="inp_patient_name"]');
  if (nameInp) nameInp.value = pat.name;
  const pidInp = document.getElementById('inp_pid') || document.querySelector('[name="inp_pid"]');
  if (pidInp) pidInp.value = pat.id;
  
  const patLabel = document.getElementById('activePatInfoLabel');
  if (patLabel) patLabel.textContent = `${pat.name} • ${pat.gender || ''} ${pat.age ? pat.age + ' tuổi' : ''}`;
  
  dismissSmartMatch();
  showToast(`đã đồng bộ với hồ sơ có sẵn: ${pat.name} - ${pat.id}`);
}

/**
 * Ẩn thanh banner gợi ý
 */
function dismissSmartMatch() {
  const banner = document.getElementById('smartMatchBanner');
  if (banner) {
    banner.classList.add('hidden');
    banner.style.display = 'none';
  }
}

// Bắt sự kiện gõ phím trên ô Họ tên bệnh nhân
document.addEventListener('input', (e) => {
  if (e.target && (e.target.id === 'inp_patient_name' || e.target.name === 'inp_patient_name' || e.target.name === 'patient_name')) {
    onPatientNameChanged(e.target.value);
  }
});

// Gắn vào window để gọi từ inline HTML
window.onPatientNameChanged = onPatientNameChanged;
window.applySmartMatch = applySmartMatch;
window.dismissSmartMatch = dismissSmartMatch;

/**
 * Exit Guard: Kiểm tra phiên khám khi người dùng bấm Hủy, Quay lại hoặc chuyển Tab
 */
function requestExitExamStudio(reason = 'cancel', onConfirmed = null) {
  const studio = document.getElementById('activeExamStudio');
  const isStudioActive = studio && studio.style.display !== 'none';

  if (!isStudioActive) {
    if (typeof onConfirmed === 'function') onConfirmed();
    return;
  }

  const hasLiveMic = typeof isExamRecording !== 'undefined' && isExamRecording;
  const hasAudioActive = typeof activeUploadedAudio !== 'undefined' && activeUploadedAudio !== null;

  // Nếu ca khám có dữ liệu hoặc đang ghi âm -> bật Modal xác thực
  if (isCurrentSessionDirty || hasLiveMic || hasAudioActive) {
    pendingExitCallback = onConfirmed;

    const patInfo = document.getElementById('abortPatInfo');
    if (patInfo) {
      patInfo.textContent = activeCurrentPatientName
        ? `${activeCurrentPatientName} (${activeCurrentPatientCode || 'Chưa có mã'})`
        : 'Ca khám mới (chưa có thông tin)';
    }

    const micWarn = document.getElementById('abortMicWarning');
    if (micWarn) {
      micWarn.style.display = hasLiveMic ? 'flex' : 'none';
    }

    const modal = document.getElementById('modalConfirmAbortExam');
    if (modal) modal.style.display = 'flex';
    return;
  }

  // Nếu phiên sạch (chưa nhập liệu gì, chưa ghi âm) -> thoát ngay êm đẹp
  confirmAbortExam(onConfirmed);
}

/**
 * Xác nhận Hủy ca khám: Dọn sạch tài nguyên và đưa về màn hình Hàng Đợi
 */
function confirmAbortExam(customCallback = null) {
  const modal = document.getElementById('modalConfirmAbortExam');
  if (modal) modal.style.display = 'none';

  resetConsultationStudio();

  document.getElementById('activeExamStudio').style.display = 'none';
  document.getElementById('queueStateContainer').style.display = 'flex';

  if (window.DataManager && typeof window.renderQueueTable === 'function') {
    window.DataManager.fetchQueue().then(queueData => {
      if (queueData) window.renderQueueTable(queueData.items, queueData.kpi);
    }).catch(() => {});
  }

  const cb = customCallback || pendingExitCallback;
  pendingExitCallback = null;

  if (typeof cb === 'function') {
    cb();
  } else {
    showToast('Đã hủy ca khám, quay lại hàng đợi.');
  }
}

/**
 * Hàm quay lại hàng đợi (tương thích ngược với các nút gọi cũ)
 */
function returnToQueue() {
  requestExitExamStudio('back');
}

// ================= RESIZABLE SPLIT-PANE LOGIC =================
const resizer = document.getElementById('paneResizer');
const paneLeft = document.getElementById('paneLeft');
const studioContainer = document.getElementById('activeExamStudio');
let isDragging = false;

if (resizer) {
  resizer.addEventListener('mousedown', (e) => {
    isDragging = true;
    document.body.style.cursor = 'col-resize';
    document.body.style.userSelect = 'none';
  });

  window.addEventListener('mousemove', (e) => {
    if (!isDragging) return;
    const containerRect = studioContainer.getBoundingClientRect();
    const offsetLeft = e.clientX - containerRect.left;
    const containerWidth = containerRect.width;
    const minW = 280;
    const maxW = containerWidth - 320;

    if (offsetLeft >= minW && offsetLeft <= maxW) {
      const pct = (offsetLeft / containerWidth) * 100;
      paneLeft.style.width = `${pct}%`;
    }
  });

  window.addEventListener('mouseup', () => {
    if (isDragging) {
      isDragging = false;
      document.body.style.cursor = '';
      document.body.style.userSelect = '';
    }
  });

  // Double-click resets to 50/50 balance
  resizer.addEventListener('dblclick', () => {
    paneLeft.style.width = '50%';
    showToast('Đã đặt lại tỷ lệ hai khung hình 50:50');
  });
}

function editField(id) {
  const field = document.getElementById(id);
  if (field) {
    field.focus();
    field.select();
    showToast('Đang chỉnh sửa trường dữ liệu...');
  }
}

// ================= RIGHT PANE MODE SWITCHER: FORM vs A4 PREVIEW =================

let currentRightPaneMode = 'form';

function switchExamRightPaneMode(mode) {
  currentRightPaneMode = mode;
  const btnForm = document.getElementById('btnPaneModeForm');
  const btnA4 = document.getElementById('btnPaneModeA4');
  const formArea = document.getElementById('formContentArea');
  const a4Container = document.getElementById('formA4PreviewContainer');

  if (mode === 'form') {
    if (btnForm) {
      btnForm.className = 'px-3 py-1 rounded-md text-xs font-bold transition-all bg-primary text-on-primary shadow-xs flex items-center gap-1.5 cursor-pointer';
    }
    if (btnA4) {
      btnA4.className = 'px-3 py-1 rounded-md text-xs font-semibold text-on-surface-variant hover:text-primary transition-all flex items-center gap-1.5 cursor-pointer';
    }
    if (formArea) formArea.style.display = 'block';
    if (a4Container) a4Container.style.display = 'none';
  } else {
    if (btnForm) {
      btnForm.className = 'px-3 py-1 rounded-md text-xs font-semibold text-on-surface-variant hover:text-primary transition-all flex items-center gap-1.5 cursor-pointer';
    }
    if (btnA4) {
      btnA4.className = 'px-3 py-1 rounded-md text-xs font-bold transition-all bg-primary text-on-primary shadow-xs flex items-center gap-1.5 cursor-pointer';
    }
    if (formArea) formArea.style.display = 'none';
    if (a4Container) {
      a4Container.style.display = 'flex';
      renderLiveA4Preview();
    }
  }
}

window.onFormChange = function() {
  if (typeof markSessionDirty === 'function') {
    markSessionDirty();
  }
  const ctrl = getActiveFormController();
  if (ctrl && typeof ctrl.renderCriticalFieldsSuggestions === 'function') {
    ctrl.renderCriticalFieldsSuggestions();
  }
};

let _isRenderingA4Preview = false;

async function renderLiveA4Preview() {
  const loading = document.getElementById('previewA4LoadingIndicator');
  const iframe = document.getElementById('previewA4Iframe');
  if (!iframe || _isRenderingA4Preview) return;

  _isRenderingA4Preview = true;
  if (loading) {
    loading.style.display = 'flex';
  }

  try {
    const ctrl = getActiveFormController();
    const formData = ctrl && typeof ctrl.collectCurrentFormData === 'function' ? ctrl.collectCurrentFormData() : {};
    const formId = window.activeFormId || '30_benh_an_dau';
    // Trang 2 — tổng hợp K-SOAP cho mọi mẫu bệnh án khi đã sinh
    if (window.currentKsoapSummary) {
      formData.ksoap_summary = window.currentKsoapSummary;
    }

    const response = await fetch(`/api/v1/forms/${encodeURIComponent(formId)}/preview-html`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        form_data: formData,
        page: 0,
        include_ksoap: true
      })
    });

    if (response.ok) {
      const htmlText = await response.text();
      iframe.srcdoc = htmlText;
    } else {
      iframe.srcdoc = `<div style="font-family:sans-serif; padding:40px; text-align:center; color:#ef4444;">
        <h3>⚠️ Không thể tải bản xem trước A4</h3>
        <p>Vui lòng thử lại sau.</p>
      </div>`;
    }
  } catch (err) {
    console.error('Render A4 Preview error:', err);
    iframe.srcdoc = `<div style="font-family:sans-serif; padding:40px; text-align:center; color:#ef4444;">
      <h3>⚠️ Lỗi kết nối máy chủ khi tạo bản in A4</h3>
    </div>`;
  } finally {
    _isRenderingA4Preview = false;
    if (loading) {
      setTimeout(() => { loading.style.display = 'none'; }, 200);
    }
  }
}

// ================= VIEWPORT-AWARE POPOVER HELPERS (EXPORT & MISSING FIELDS) =================

function _positionPopoverFallback(menu, btn, alignRight = true) {
  if (!menu || !btn) return;
  const r = btn.getBoundingClientRect();
  const menuW = Math.min(256, window.innerWidth - 16);
  const preferredLeft = alignRight ? (r.right - menuW) : r.left;
  const left = Math.min(Math.max(8, preferredLeft), window.innerWidth - menuW - 8);
  const fitsBelow = r.bottom + 6 + (menu.offsetHeight || 220) <= window.innerHeight - 8;
  menu.style.position = 'fixed';
  menu.style.margin = '0';
  menu.style.left = `${left}px`;
  if (fitsBelow) {
    menu.style.top = `${r.bottom + 6}px`;
    menu.style.bottom = 'auto';
  } else {
    menu.style.top = 'auto';
    menu.style.bottom = `${Math.max(8, window.innerHeight - r.top + 6)}px`;
  }
}

document.addEventListener('DOMContentLoaded', () => {
  const menu = document.getElementById('quickExportMenu');
  const btn = document.getElementById('btnQuickExport');
  if (!menu || !btn) return;
  const hasAnchorCss = typeof CSS !== 'undefined' && typeof CSS.supports === 'function' && CSS.supports('position-area: block-end');
  if (!hasAnchorCss) {
    menu.addEventListener('toggle', (e) => {
      if (e.newState === 'open') _positionPopoverFallback(menu, btn, true);
    });
  }
});

function toggleQuickExportDropdown(event) {
  if (event) event.stopPropagation();
  const menu = document.getElementById('quickExportMenu');
  const btn = document.getElementById('btnQuickExport');
  if (!menu) return;
  if (typeof menu.togglePopover === 'function') {
    menu.togglePopover();
    return;
  }
  const isOpen = menu.style.display === 'block';
  menu.style.display = isOpen ? 'none' : 'block';
  if (!isOpen) _positionPopoverFallback(menu, btn, true);
}

function hideQuickExportDropdown() {
  const menu = document.getElementById('quickExportMenu');
  if (!menu) return;
  if (typeof menu.hidePopover === 'function') {
    try { menu.hidePopover(); } catch (_) {}
  } else {
    menu.style.display = 'none';
  }
}

function _escapeDropdownHtml(str) {
  return String(str == null ? '' : str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function hideMissingFieldsDropdown() {
  const menu = document.getElementById('missingFieldsMenu');
  if (!menu) return;
  if (typeof menu.hidePopover === 'function') {
    try { menu.hidePopover(); } catch (_) {}
  } else {
    menu.style.display = 'none';
  }
}

function toggleMissingFieldsDropdown(event) {
  if (event) event.stopPropagation();
  const menu = document.getElementById('missingFieldsMenu');
  const btn = document.getElementById('btnMissingFields');
  if (!menu) return;
  if (typeof menu.togglePopover === 'function') {
    menu.togglePopover();
    return;
  }
  const isOpen = menu.style.display === 'block';
  menu.style.display = isOpen ? 'none' : 'block';
  if (!isOpen) _positionPopoverFallback(menu, btn, false);
}

function selectMissingFieldItem(controllerGlobalName, fieldId, page) {
  hideMissingFieldsDropdown();
  const ctrl = controllerGlobalName ? window[controllerGlobalName] : getActiveFormController();
  if (ctrl && typeof ctrl.focusCriticalField === 'function') {
    ctrl.focusCriticalField(fieldId, page);
    return;
  }
  const el = document.getElementById(fieldId);
  if (el) {
    el.scrollIntoView({ behavior: 'smooth', block: 'center' });
    if (typeof el.focus === 'function') el.focus();
  }
}
window.selectMissingFieldItem = selectMissingFieldItem;

function renderMissingFieldsDropdown(missingItems, controllerGlobalName) {
  const bar = document.getElementById('missingFieldsSuggestionBar');
  if (!bar) return;

  const items = Array.isArray(missingItems) ? missingItems : [];
  if (items.length === 0) {
    bar.innerHTML = `
      <span class="inline-flex items-center gap-1 text-[11px] font-semibold px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200 whitespace-nowrap" title="Đã đủ thông tin cốt lõi">
        <span class="material-symbols-outlined text-xs">check_circle</span>
        <span>Đủ</span>
      </span>
    `;
    return;
  }

  const ctrlName = controllerGlobalName || (window.activeFormId === '30_benh_an_dau' ? 'painRecordApp' : 'genericFormApp');
  const supportsPopover = typeof HTMLElement !== 'undefined' && Object.hasOwn(HTMLElement.prototype, 'popover');
  const itemRows = items.map(m => {
    const pageBadge = m.page ? `<span class="text-[10px] font-bold text-amber-700 bg-amber-50 border border-amber-200 rounded px-1.5 py-0.5 shrink-0">P.${_escapeDropdownHtml(m.page)} ↗</span>` : '';
    return `
      <button type="button"
        class="missing-field-option w-full px-3 py-1.5 text-left text-xs text-on-surface hover:bg-amber-50/80 flex items-center justify-between gap-2 transition-colors cursor-pointer"
        data-ctrl="${_escapeDropdownHtml(ctrlName)}"
        data-field-id="${_escapeDropdownHtml(m.id || m.targetId || m.field_id || '')}"
        data-page="${_escapeDropdownHtml(m.page || '')}">
        <span class="truncate font-medium">${_escapeDropdownHtml(m.label || '')}</span>
        ${pageBadge}
      </button>
    `;
  }).join('');

  bar.innerHTML = `
    <div class="relative inline-block text-left" id="missingFieldsDropdownContainer">
      <button id="btnMissingFields" type="button" popovertarget="missingFieldsMenu"
        class="topbar-compact-btn px-2 py-1 rounded-lg bg-amber-50 border border-amber-300 text-amber-800 hover:bg-amber-100 text-[11px] font-bold flex items-center gap-1 transition-colors cursor-pointer whitespace-nowrap"
        title="Danh sách trường cốt lõi còn thiếu (${items.length})">
        <span class="material-symbols-outlined text-[13px] text-amber-600">warning</span>
        <span>Thiếu (${items.length})</span>
        <span class="material-symbols-outlined text-[14px]">expand_more</span>
      </button>
      <div id="missingFieldsMenu" popover="auto"
        class="w-64 max-w-[calc(100vw-16px)] max-h-72 overflow-y-auto bg-surface-container-lowest border border-outline-variant rounded-xl shadow-xl py-1.5 text-left">
        <div class="px-3 py-1 border-b border-outline-variant/60 text-[10px] font-bold uppercase tracking-wider text-amber-800">
          Trường cốt lõi còn thiếu (${items.length})
        </div>
        ${itemRows}
      </div>
    </div>
  `;

  const btn = document.getElementById('btnMissingFields');
  const menu = document.getElementById('missingFieldsMenu');
  if (btn && !supportsPopover) {
    btn.addEventListener('click', toggleMissingFieldsDropdown);
  }
  if (menu) {
    const hasAnchorCss = typeof CSS !== 'undefined' && typeof CSS.supports === 'function' && CSS.supports('position-area: block-end');
    if (!hasAnchorCss && btn) {
      menu.addEventListener('toggle', (e) => {
        if (e.newState === 'open') _positionPopoverFallback(menu, btn, false);
      });
    }
    menu.addEventListener('click', (e) => {
      const optionBtn = e.target.closest('.missing-field-option');
      if (!optionBtn) return;
      const cName = optionBtn.dataset.ctrl;
      const fId = optionBtn.dataset.fieldId;
      const pageNum = optionBtn.dataset.page ? parseInt(optionBtn.dataset.page, 10) : undefined;
      selectMissingFieldItem(cName, fId, pageNum);
    });
  }
}
window.renderMissingFieldsDropdown = renderMissingFieldsDropdown;

// Legacy fallback outside click (when browser lacks native popover="auto" light-dismiss)
document.addEventListener('click', function(event) {
  if (Object.hasOwn(HTMLElement.prototype, 'popover')) return;
  const exportContainer = document.getElementById('exportDropdownContainer');
  if (exportContainer && !exportContainer.contains(event.target)) {
    hideQuickExportDropdown();
  }
  const missingContainer = document.getElementById('missingFieldsDropdownContainer');
  if (missingContainer && !missingContainer.contains(event.target)) {
    hideMissingFieldsDropdown();
  }
});

async function downloadWordDoc() {
  showToast('Đang khởi tạo tệp Word...');

  try {
    const ctrl = getActiveFormController();
    const formData = ctrl && typeof ctrl.collectCurrentFormData === 'function' ? ctrl.collectCurrentFormData() : {};
    
    // Call backend docx export endpoint
    const res = await fetch('/api/v1/pipeline/export-word', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        patient_id: activeCurrentPatientCode || 'BN-2026-089',
        doctor: (typeof getCurrentDoctorName === 'function') ? getCurrentDoctorName() : 'Bác sĩ điều trị',
        filled_form: formData
      })
    });

    if (res.ok) {
      const result = await res.json();
      if (result.download_url) {
        window.location.href = result.download_url;
      }
      showToast('Đã tải xuống tệp Word thành công.');
    } else if (ctrl && typeof ctrl.exportJSON === 'function') {
      ctrl.exportJSON();
    }
  } catch (err) {
    console.error('Word export error:', err);
  }
}

let _pendingKsoapExportMode = 'form_and_summary';

async function downloadServerPdf(exportMode = 'form_and_summary') {
  const modeLabel =
    exportMode === 'summary_only'
      ? 'Phiếu tóm tắt K-SOAP PDF'
      : exportMode === 'form_only'
      ? 'PDF bệnh án'
      : 'PDF bệnh án + Tóm tắt K-SOAP';
  showToast(`Đang tạo ${modeLabel} trên máy chủ...`);

  try {
    const formId = window.activeFormId || '30_benh_an_dau';
    const ctrl = getActiveFormController();
    const formData = ctrl && typeof ctrl.collectCurrentFormData === 'function' ? ctrl.collectCurrentFormData() : {};
    if (exportMode !== 'form_only' && window.currentKsoapSummary) {
      formData.ksoap_summary = window.currentKsoapSummary;
    } else if (exportMode === 'form_only') {
      delete formData.ksoap_summary;
    }

    const res = await fetch(`/api/v1/forms/${encodeURIComponent(formId)}/export-pdf`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        patient_id: activeCurrentPatientCode || 'BN-2026-089',
        form_data: formData,
        engine: 'auto',
        export_mode: exportMode
      })
    });
    if (!res.ok) {
      const errTxt = await res.text();
      throw new Error(errTxt || `HTTP ${res.status}`);
    }
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    const disp = res.headers.get('Content-Disposition') || '';
    const fnMatch = disp.match(/filename\*?=(?:UTF-8'')?["']?([^"';]+)["']?/i);
    const safePat = (activeCurrentPatientCode || 'BenhAn').replace(/[^a-zA-Z0-9_-]/g, '_');
    const prefix = exportMode === 'summary_only' ? 'tom_tat_ksoap' : exportMode === 'form_and_summary' ? 'benh_an_va_ksoap' : 'benh_an';
    a.download = fnMatch && fnMatch[1] ? decodeURIComponent(fnMatch[1]) : `${prefix}_${formId}_${safePat}.pdf`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
    showToast(`Đã xuất và tải xuống ${modeLabel} thành công.`);
  } catch (err) {
    console.error('Server PDF export error:', err);
    showToast(`Lỗi xuất PDF: ${err.message || 'Không thành công'}`);
  }
}

function openKsoapExportPromptModal(targetMode) {
  _pendingKsoapExportMode = targetMode || 'form_and_summary';
  const modal = document.getElementById('modalKsoapExportPrompt');
  const desc = document.getElementById('ksoapExportPromptDesc');
  const statusEl = document.getElementById('ksoapExportPromptStatus');
  const btnOnly = document.getElementById('btnKsoapExportFormOnly');
  const btnGen = document.getElementById('btnKsoapGenerateAndExport');

  if (statusEl) statusEl.style.display = 'none';
  if (btnGen) btnGen.disabled = false;
  if (btnOnly) {
    btnOnly.disabled = false;
    btnOnly.style.display = _pendingKsoapExportMode === 'form_and_summary' ? 'inline-flex' : 'none';
  }
  if (desc) {
    desc.textContent =
      _pendingKsoapExportMode === 'summary_only'
        ? 'Ca khám chưa có bản Tóm tắt K-SOAP để xuất PDF riêng. Bạn có muốn hệ thống tạo Tóm tắt K-SOAP ngay bây giờ rồi tải xuống không?'
        : 'Ca khám chưa tạo bản Tóm tắt K-SOAP. Bạn muốn hệ thống tạo Tóm tắt K-SOAP ngay để ghép cùng bệnh án, hay chỉ xuất PDF bệnh án?';
  }
  if (modal) {
    modal.style.display = 'flex';
  } else {
    downloadServerPdf(_pendingKsoapExportMode === 'summary_only' ? 'summary_only' : 'form_only');
  }
}

function exportPdfWithSummary() {
  if (window.KsoapPanel && typeof window.KsoapPanel.isReady === 'function' && window.KsoapPanel.isReady()) {
    downloadServerPdf('form_and_summary');
    return;
  }
  openKsoapExportPromptModal('form_and_summary');
}

function exportPdfFormOnly() {
  downloadServerPdf('form_only');
}

function exportPdfSummaryOnly() {
  if (window.KsoapPanel && typeof window.KsoapPanel.isReady === 'function' && window.KsoapPanel.isReady()) {
    downloadServerPdf('summary_only');
    return;
  }
  openKsoapExportPromptModal('summary_only');
}

async function confirmGenerateKsoapAndExport() {
  const statusEl = document.getElementById('ksoapExportPromptStatus');
  const btnOnly = document.getElementById('btnKsoapExportFormOnly');
  const btnGen = document.getElementById('btnKsoapGenerateAndExport');
  if (statusEl) statusEl.style.display = 'flex';
  if (btnGen) btnGen.disabled = true;
  if (btnOnly) btnOnly.disabled = true;

  const summary = window.KsoapPanel ? await window.KsoapPanel.generate({ manual: true }) : null;

  if (statusEl) statusEl.style.display = 'none';
  if (btnGen) btnGen.disabled = false;
  if (btnOnly) btnOnly.disabled = false;

  if (summary && window.KsoapPanel && window.KsoapPanel.isReady()) {
    if (typeof closeModal === 'function') closeModal('modalKsoapExportPrompt');
    await downloadServerPdf(_pendingKsoapExportMode);
  } else {
    showToast('Chưa đủ thông tin hội thoại hoặc bệnh án để tạo K-SOAP. Vui lòng điền thêm dữ liệu hoặc chọn Chỉ xuất PDF bệnh án.');
  }
}

function confirmExportWithoutKsoap() {
  if (typeof closeModal === 'function') closeModal('modalKsoapExportPrompt');
  downloadServerPdf('form_only');
}

function printPDFDoc() {
  exportPdfFormOnly();
}

window.downloadServerPdf = downloadServerPdf;
window.exportPdfWithSummary = exportPdfWithSummary;
window.exportPdfFormOnly = exportPdfFormOnly;
window.exportPdfSummaryOnly = exportPdfSummaryOnly;
window.confirmGenerateKsoapAndExport = confirmGenerateKsoapAndExport;
window.confirmExportWithoutKsoap = confirmExportWithoutKsoap;
window.printPDFDoc = printPDFDoc;

function downloadJSONDoc() {
  const ctrl = getActiveFormController();
  if (ctrl && typeof ctrl.exportJSON === 'function') {
    ctrl.exportJSON();
  }
}


function copySummaryText() {
  const ctrl = getActiveFormController();
  const formData = ctrl && typeof ctrl.collectCurrentFormData === 'function' ? ctrl.collectCurrentFormData() : {};
  const hc = formData.hanhChinh || {};
  const ba = formData.benhAn || {};
  const pName = formData['inp_patient_name'] || hc.hoVaTen || activeCurrentPatientName || 'Bệnh nhân';
  const pCode = formData['inp_pid'] || activeCurrentPatientCode || '';
  const pReason = formData['inp_main_syndrome'] || ba.lyDoVaoVien || 'Khám lâm sàng';
  const pDiag = formData['inp_preliminary_diagnosis'] || (ba.chanDoanKhoa && ba.chanDoanKhoa.benhChinh) || 'Chưa kết luận';
  const vas = formData['inp_vas_now'] || '--';

  const summary = `[BỆNH ÁN ĐAU VINMEC]
- Bệnh nhân: ${pName} (${pCode})
- Lý do khám: ${pReason}
- Thang đau VAS: ${vas}/10
- Chẩn đoán: ${pDiag}
- Bác sĩ điều trị: ${(typeof getCurrentDoctorName === 'function') ? getCurrentDoctorName() : 'Bác sĩ điều trị'}
- Thời gian: ${new Date().toLocaleString('vi-VN')}`;

  navigator.clipboard.writeText(summary).then(() => {
    showToast('Đã sao chép tóm tắt ca khám.');
  }).catch(() => {
    showToast('Đã tạo bản tóm tắt ca khám.');
  });
}

function openFinalizeModal() {
  const patNameEl = document.getElementById('modalPatName');
  const patFeeEl = document.getElementById('modalPatFee');
  const signTimeEl = document.getElementById('currentSignTime');
  const resolutionBox = document.getElementById('finalizePatientResolutionBox');
  const resolutionOpts = document.getElementById('finalizePatientOptions');

  const ctrl = getActiveFormController();
  const formData = ctrl && typeof ctrl.collectCurrentFormData === 'function' ? ctrl.collectCurrentFormData() : {};
  const hc = formData.hanhChinh || {};
  const currentName = (formData['inp_patient_name'] || formData['patient_name'] || hc.hoVaTen || activeCurrentPatientName || '').trim();

  if (patFeeEl) patFeeEl.textContent = '150.000 ₫';
  if (signTimeEl) signTimeEl.textContent = new Date().toLocaleString('vi-VN');

  // Kiểm tra nếu là ca khám nhanh / chưa có mã bệnh nhân cố định
  if (isWalkInExam || !activeCurrentPatientCode) {
    if (patNameEl) {
      patNameEl.textContent = currentName ? `${currentName} - Ca khám nhanh` : 'Ca khám nhanh';
    }

    if (resolutionBox && resolutionOpts) {
      resolutionBox.style.display = 'flex';
      let html = '';

      if (smartMatchedPatient) {
        html += `
          <label class="flex items-start gap-2 p-2 rounded-lg border border-primary/40 bg-primary/5 hover:bg-primary/10 cursor-pointer transition-colors">
            <input type="radio" name="finalize_patient_mode" value="link_matched" checked class="mt-0.5 accent-primary" />
            <div class="flex-1">
              <div class="font-bold text-on-surface text-xs">🔗 Ghép vào hồ sơ tìm thấy: <span class="text-primary font-semibold">${escapeHtml(smartMatchedPatient.name)}</span> • ${escapeHtml(smartMatchedPatient.id)}</div>
              <div class="text-[11px] text-on-surface-variant">${escapeHtml(smartMatchedPatient.gender || '')} ${smartMatchedPatient.age ? '• ' + smartMatchedPatient.age + ' tuổi' : ''} ${smartMatchedPatient.phone ? '• SĐT: ' + escapeHtml(smartMatchedPatient.phone) : ''}</div>
            </div>
          </label>
          <label class="flex items-start gap-2 p-2 rounded-lg border border-outline-variant hover:bg-surface-container cursor-pointer transition-colors">
            <input type="radio" name="finalize_patient_mode" value="create_new" class="mt-0.5 accent-primary" />
            <div class="flex-1">
              <div class="font-bold text-on-surface text-xs">✨ Tạo hồ sơ bệnh nhân mới</div>
              <div class="text-[11px] text-on-surface-variant">Tên: <strong>${escapeHtml(currentName || 'Ca khám nhanh')}</strong> • Hệ thống tự cấp mã mới BN-2026-xxx</div>
            </div>
          </label>
        `;
      } else {
        html += `
          <label class="flex items-start gap-2 p-2 rounded-lg border border-primary/40 bg-primary/5 hover:bg-primary/10 cursor-pointer transition-colors">
            <input type="radio" name="finalize_patient_mode" value="create_new" checked class="mt-0.5 accent-primary" />
            <div class="flex-1">
              <div class="font-bold text-on-surface text-xs">✨ Tạo hồ sơ bệnh nhân mới</div>
              <div class="text-[11px] text-on-surface-variant">Tên: <strong>${escapeHtml(currentName || 'Ca khám nhanh')}</strong> • Tự động sinh mã BN-2026-xxx, có thể ghép hồ sơ sau</div>
            </div>
          </label>
        `;
      }
      resolutionOpts.innerHTML = html;
    }
  } else {
    // Ca khám bệnh nhân có sẵn từ hàng đợi
    if (patNameEl) {
      patNameEl.textContent = `${activeCurrentPatientName} • ${activeCurrentPatientCode}`;
    }
    if (resolutionBox) {
      resolutionBox.style.display = 'none';
    }
  }
  
  // Kiểm tra các trường quan trọng còn thiếu trước khi ký số
  const missingAlert = document.getElementById('finalizeMissingFieldsAlert');
  const missingList = document.getElementById('finalizeMissingFieldsList');
  if (missingAlert && missingList) {
    const ctrl = getActiveFormController();
    const missing = (ctrl && typeof ctrl.getMissingCriticalFields === 'function')
      ? ctrl.getMissingCriticalFields()
      : [];

    if (missing.length > 0) {
      missingAlert.style.display = 'flex';
      missingList.innerHTML = missing.map(m => `
        <span class="inline-flex items-center gap-1 bg-amber-100 text-amber-900 border border-amber-300 px-2 py-0.5 rounded text-[11px] font-semibold">
          • ${escapeHtml(m.label)}${m.page ? ` (Trang ${m.page})` : ''}
        </span>
      `).join('');
    } else {
      missingAlert.style.display = 'none';
      missingList.innerHTML = '';
    }
  }

  const modal = document.getElementById('modalFinalize');
  if (modal) modal.style.display = 'flex';
}

/**
 * Đóng modal ký số và cuộn ngay đến ô thông tin thiếu đầu tiên để bác sĩ điền
 */
function goToFirstMissingField() {
  const modal = document.getElementById('modalFinalize');
  if (modal) modal.style.display = 'none';

  if (window.painRecordApp && typeof window.painRecordApp.getMissingCriticalFields === 'function') {
    const missing = window.painRecordApp.getMissingCriticalFields();
    if (missing.length > 0) {
      window.painRecordApp.focusCriticalField(missing[0].targetId, missing[0].page);
    }
  }
}

