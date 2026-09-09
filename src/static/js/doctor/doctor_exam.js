/**
 * Doctor Portal - Active Exam Studio, Preview & Multi-Format Export Controller
 * Connected with /api/v1/pipeline/export-word and /api/pain-record/export
 */

let activeCurrentPatientCode = 'BN-2026-089';
let activeCurrentPatientName = 'Lê Văn A';
let currentPreviewMode = 'summary'; // 'summary' | 'full'
let isCurrentSessionDirty = false;
let currentSessionId = null;
let pendingExitCallback = null;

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

  // 3. Xóa trắng toàn bộ dữ liệu 19 trang Bệnh Án & trở về Trang 1
  if (window.painRecordApp) {
    if (typeof window.painRecordApp.clearAllFormData === 'function') {
      window.painRecordApp.clearAllFormData(true);
    }
    if (typeof window.painRecordApp.renderPage === 'function') {
      window.painRecordApp.renderPage(1);
    }
  }

  // 4. Xóa trắng iframe bản in A4
  const iframe = document.getElementById('previewA4Iframe');
  if (iframe) iframe.srcdoc = '';

  // 5. Đặt lại cờ trạng thái phiên
  isCurrentSessionDirty = false;
  currentSessionId = null;
  pendingExitCallback = null;
}

/**
 * Bắt đầu phiên khám với bệnh nhân cụ thể từ Hàng Đợi hoặc Tiếp Đón
 */
function startExamPatient(code, name, ageGender, allergy, bp, hr, reason, symptoms, spo2, temp, fee = '150.000 ₫') {
  // BƯỚC 1: Reset sạch hoàn toàn phiên khám trước
  resetConsultationStudio();

  activeCurrentPatientCode = code || 'BN-2026-089';
  activeCurrentPatientName = name || 'Lê Văn A';
  currentSessionId = 'EXAM-' + Date.now();
  isCurrentSessionDirty = false;

  document.getElementById('queueStateContainer').style.display = 'none';
  document.getElementById('activeExamStudio').style.display = 'flex';

  // Minimalist Header: Tên • Tuổi • Giới tính
  const patLabel = document.getElementById('activePatInfoLabel');
  if (patLabel) patLabel.textContent = `${name} • ${ageGender}`;
  
  // Khởi tạo Form và tự động điền dữ liệu tiếp đón ban đầu
  if (window.painRecordApp) {
    if (!window.painRecordApp.schema) {
      window.painRecordApp.init();
    }
    setTimeout(() => {
      painRecordApp.autoFillFromEncounter(code, name, ageGender, allergy, bp, hr, reason, symptoms, spo2, temp, fee);
    }, 180);
  }

  showToast(`🩺 Đã bắt đầu phiên khám trực tiếp bệnh nhân: ${name}`);
}

/**
 * Bắt đầu phiên khám mới với biểu mẫu để trống (Khám ngay)
 */
function startBlankExamNow() {
  // BƯỚC 1: Reset sạch hoàn toàn phiên khám trước
  resetConsultationStudio();

  activeCurrentPatientCode = '';
  activeCurrentPatientName = '';
  currentSessionId = 'EXAM-' + Date.now();
  isCurrentSessionDirty = false;

  document.getElementById('queueStateContainer').style.display = 'none';
  document.getElementById('activeExamStudio').style.display = 'flex';

  // Minimalist Header: Ca khám mới / Để trống thông tin
  const patLabel = document.getElementById('activePatInfoLabel');
  if (patLabel) patLabel.textContent = 'Ca Khám Mới • Chưa có thông tin';

  if (window.painRecordApp) {
    if (!window.painRecordApp.schema) {
      window.painRecordApp.init();
    }
    setTimeout(() => {
      window.painRecordApp.clearAllFormData(true);
      window.painRecordApp.renderPage(1);
    }, 120);
  }

  showToast('🩺 Đã vào phiên khám ngay (dữ liệu để trống).');
}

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

  const cb = customCallback || pendingExitCallback;
  pendingExitCallback = null;

  if (typeof cb === 'function') {
    cb();
  } else {
    showToast('📋 Đã hủy ca khám và quay lại Hàng Đợi.');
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
    showToast('↔️ Đã đặt lại tỷ lệ 2 khung hình 50:50');
  });
}

function editField(id) {
  const field = document.getElementById(id);
  if (field) {
    field.focus();
    field.select();
    showToast('✏️ Đang chỉnh sửa trường dữ liệu...');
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

let _a4PreviewDebounceTimer = null;
window.onFormChange = function() {
  if (typeof markSessionDirty === 'function') {
    markSessionDirty();
  }
  clearTimeout(_a4PreviewDebounceTimer);
  _a4PreviewDebounceTimer = setTimeout(() => {
    renderLiveA4Preview();
  }, 250);
};

async function renderLiveA4Preview() {
  const loading = document.getElementById('previewA4LoadingIndicator');
  const iframe = document.getElementById('previewA4Iframe');
  if (!iframe) return;

  if (loading) loading.style.display = 'flex';

  try {
    const formData = typeof painRecordApp !== 'undefined' ? painRecordApp.collectCurrentFormData() : {};
    
    const response = await fetch('/api/pain-record/preview-html', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        form_data: formData,
        page: 0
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
    if (loading) {
      setTimeout(() => { loading.style.display = 'none'; }, 200);
    }
  }
}

// ================= QUICK EXPORT DROPDOWN HANDLERS =================

function toggleQuickExportDropdown(event) {
  if (event) event.stopPropagation();
  const menu = document.getElementById('quickExportMenu');
  if (menu) {
    menu.style.display = menu.style.display === 'none' ? 'block' : 'none';
  }
}

function hideQuickExportDropdown() {
  const menu = document.getElementById('quickExportMenu');
  if (menu) menu.style.display = 'none';
}

// Close dropdown when clicking outside
document.addEventListener('click', function(event) {
  const container = document.getElementById('exportDropdownContainer');
  if (container && !container.contains(event.target)) {
    hideQuickExportDropdown();
  }
});

async function downloadWordDoc() {
  showToast('📄 Đang khởi tạo file Word (.docx) chuẩn Vinmec...');

  try {
    const formData = typeof painRecordApp !== 'undefined' ? painRecordApp.collectCurrentFormData() : {};
    
    // Call backend docx export endpoint
    const res = await fetch('/api/v1/pipeline/export-word', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        patient_id: activeCurrentPatientCode || 'BN-2026-089',
        doctor: 'BS. Nguyễn Minh Tuấn',
        filled_form: formData
      })
    });

    if (res.ok) {
      const result = await res.json();
      if (result.download_url) {
        window.location.href = result.download_url;
      }
      showToast('✅ Đã tải xuống file biên bản khám Word (.docx) thành công!');
    } else {
      if (typeof painRecordApp !== 'undefined') {
        painRecordApp.exportJSON();
      }
    }
  } catch (err) {
    console.error('Word export error:', err);
    if (typeof painRecordApp !== 'undefined') {
      painRecordApp.exportJSON();
    }
  }
}

function printPDFDoc() {
  showToast('🖨️ Đang mở trình in tài liệu PDF chuẩn A4...');
  const iframe = document.getElementById('previewA4Iframe');
  if (iframe && iframe.contentWindow) {
    try {
      iframe.contentWindow.print();
      return;
    } catch (e) {
      console.warn('Iframe print notice:', e);
    }
  }
  window.print();
}

function downloadJSONDoc() {
  if (typeof painRecordApp !== 'undefined') {
    painRecordApp.exportJSON();
  }
}


function copySummaryText() {
  const formData = typeof painRecordApp !== 'undefined' ? painRecordApp.collectCurrentFormData() : {};
  const pName = formData['inp_patient_name'] || activeCurrentPatientName || 'Lê Văn A';
  const pCode = formData['inp_pid'] || activeCurrentPatientCode || 'BN-2026-089';
  const pReason = formData['inp_main_syndrome'] || 'Đau lâm sàng';
  const pDiag = formData['inp_preliminary_diagnosis'] || 'Đau thần kinh';
  const vas = formData['inp_vas_now'] || '8';

  const summary = `[BỆNH ÁN ĐAU VINMEC]
- Bệnh nhân: ${pName} (${pCode})
- Lý do khám: ${pReason}
- Thang đau VAS: ${vas}/10
- Chẩn đoán: ${pDiag}
- Bác sĩ điều trị: BS. Nguyễn Minh Tuấn
- Thời gian: ${new Date().toLocaleString('vi-VN')}`;

  navigator.clipboard.writeText(summary).then(() => {
    showToast('📋 Đã sao chép tóm tắt ca khám vào bộ nhớ tạm!');
  }).catch(() => {
    showToast('📋 Đã tạo bản tóm tắt ca khám.');
  });
}

function openFinalizeModal() {
  const patNameEl = document.getElementById('modalPatName');
  const patFeeEl = document.getElementById('modalPatFee');
  const signTimeEl = document.getElementById('currentSignTime');

  if (patNameEl) patNameEl.textContent = `${activeCurrentPatientName} (${activeCurrentPatientCode})`;
  if (patFeeEl) patFeeEl.textContent = '150.000 ₫';
  if (signTimeEl) signTimeEl.textContent = new Date().toLocaleString('vi-VN');
  
  const modal = document.getElementById('modalFinalize');
  if (modal) modal.style.display = 'flex';
}
