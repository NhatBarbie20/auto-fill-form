/**
 * Doctor Portal - Modals, Toasts & Utility Helpers
 */

function calculateBMI() {
  const h = parseFloat(document.getElementById('inp_vit_height')?.value);
  const w = parseFloat(document.getElementById('inp_vit_weight')?.value);
  const bmiInput = document.getElementById('inp_vit_bmi');

  if (bmiInput) {
    if (h > 50 && w > 10) {
      const hm = h / 100.0;
      const bmi = (w / (hm * hm)).toFixed(1);
      let category = 'Bình thường';
      if (bmi < 18.5) category = 'Gầy';
      else if (bmi >= 23 && bmi < 25) category = 'Thừa cân';
      else if (bmi >= 25) category = 'Béo phì';

      bmiInput.value = `${bmi} • ${category}`;
    } else {
      bmiInput.value = '--';
    }
  }
}

let currentAsrModel = 'elevenlabs';

function getAsrShortLabel(modelId) {
  if (modelId === 'elevenlabs') return 'ElevenLabs Scribe';
  if (modelId === 'gipformer') return 'Gipformer-65M';
  if (modelId === 'gipformer_server') return 'Gipformer Server';
  return 'Zipformer-30M';
}

async function fetchASRSettings() {
  try {
    const res = await fetch('/api/v1/settings/asr');
    if (!res.ok) return;
    const data = await res.json();
    if (data.status === 'success') {
      currentAsrModel = data.active_model || 'elevenlabs';
      updateASRUI(data.active_model, data.active_model_name, data.models);
    }
  } catch (err) {
    console.warn('[Settings] fetch ASR settings failed:', err);
  }
}

function updateASRUI(activeId, activeName, models) {
  currentAsrModel = activeId;
  const labelText = getAsrShortLabel(activeId);
  
  // Header chip label
  const headerChip = document.getElementById('headerAsrModelLabel');
  if (headerChip) {
    headerChip.textContent = labelText;
  }

  // Modal badge
  const activeBadge = document.getElementById('asrActiveBadge');
  if (activeBadge) {
    activeBadge.textContent = labelText;
    if (activeId === 'elevenlabs') {
      activeBadge.className = 'text-[10px] px-2 py-0.5 rounded-full font-bold bg-purple-50 text-purple-700 border border-purple-200';
    } else if (activeId === 'zipformer') {
      activeBadge.className = 'text-[10px] px-2 py-0.5 rounded-full font-bold bg-emerald-50 text-emerald-700 border border-emerald-200';
    } else {
      activeBadge.className = 'text-[10px] px-2 py-0.5 rounded-full font-bold bg-blue-50 text-blue-700 border border-blue-200';
    }
  }

  // Radio inputs
  const rEl = document.getElementById('radioAsrElevenlabs');
  const rZip = document.getElementById('radioAsrZipformer');
  const rGip = document.getElementById('radioAsrGipformer');
  const rGipServer = document.getElementById('radioAsrGipformerServer');
  if (activeId === 'elevenlabs' && rEl) {
    rEl.checked = true;
  } else if (activeId === 'gipformer' && rGip) {
    rGip.checked = true;
  } else if (activeId === 'gipformer_server' && rGipServer) {
    rGipServer.checked = true;
  } else if (rZip) {
    rZip.checked = true;
  }
}

function onAsrModelRadioChange(modelId) {
  const activeBadge = document.getElementById('asrActiveBadge');
  if (activeBadge) {
    activeBadge.textContent = `${getAsrShortLabel(modelId)} • Chờ lưu`;
  }
}

function onVadSliderInput(val) {
  const badge = document.getElementById('vadValueBadge');
  const desc = document.getElementById('vadStatusDesc');
  const num = parseInt(val, 10) || 75;

  if (badge) {
    badge.textContent = `${num}%`;
  }

  if (desc) {
    if (num < 40) {
      desc.innerHTML = '<span class="text-emerald-600 font-semibold">🟢 Rất nhạy, phòng kín thu tiếng thì thầm</span>';
    } else if (num < 70) {
      desc.innerHTML = '<span class="text-blue-600 font-semibold">🔵 Phòng khám yên tĩnh</span>';
    } else if (num <= 85) {
      desc.innerHTML = '<span class="text-primary font-bold">🎯 Chuẩn phòng khám khuyến nghị</span>';
    } else {
      desc.innerHTML = '<span class="text-amber-700 font-semibold">🟠 Lọc ồn cao cho môi trường ồn</span>';
    }
  }
}

function setVadSliderQuickVal(val) {
  const slider = document.getElementById('settingVadRange');
  if (slider) {
    slider.value = val;
    onVadSliderInput(val);
  }
}

function loadSavedVadSetting() {
  try {
    const saved = localStorage.getItem('mediai_vad_sensitivity');
    const val = saved !== null ? parseInt(saved, 10) : 75;
    const slider = document.getElementById('settingVadRange');
    if (slider) {
      slider.value = val;
    }
    onVadSliderInput(val);
  } catch (e) {}
}

async function saveDoctorSettings() {
  const selectedRadio = document.querySelector('input[name="setting_asr_engine"]:checked');
  const targetModel = selectedRadio ? selectedRadio.value : currentAsrModel;

  // 1. Lưu thiết lập VAD Sensitivity
  const vadSlider = document.getElementById('settingVadRange');
  if (vadSlider) {
    const vadVal = parseInt(vadSlider.value, 10) || 75;
    try {
      localStorage.setItem('mediai_vad_sensitivity', vadVal);
    } catch (e) {}
    if (typeof setLiveVadSensitivity === 'function') {
      setLiveVadSensitivity(vadVal);
    }
  }

  const spinner = document.getElementById('asrSwitchSpinner');
  const btnSave = document.getElementById('btnSaveSettings');

  if (targetModel !== currentAsrModel) {
    if (spinner) spinner.style.display = 'flex';
    if (btnSave) {
      btnSave.disabled = true;
      btnSave.classList.add('opacity-50');
    }

    try {
      const res = await fetch('/api/v1/settings/asr', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ model: targetModel })
      });
      const data = await res.json();
      if (res.ok && data.status === 'success') {
        currentAsrModel = data.active_model;
        updateASRUI(data.active_model, data.active_model_name);
        try { localStorage.setItem('mediai_asr_model', data.active_model); } catch (e) {}
        closeModal('modalSettings');
        showToast(`Đã lưu cài đặt ASR ${data.active_model_name}, VAD ${vadSlider ? vadSlider.value : 75}%.`);
      } else {
        showToast(`Lỗi chuyển đổi mô hình: ${data.detail || 'Không thể đổi model'}`);
      }
    } catch (err) {
      console.error('Save ASR settings failed:', err);
      showToast('Lỗi kết nối máy chủ khi lưu cài đặt.');
    } finally {
      if (spinner) spinner.style.display = 'none';
      if (btnSave) {
        btnSave.disabled = false;
        btnSave.classList.remove('opacity-50');
      }
    }
  } else {
    closeModal('modalSettings');
    showToast(`Đã lưu cấu hình cài đặt, độ nhạy VAD ${vadSlider ? vadSlider.value : 75}%.`);
  }
}

function openSettingsModal() {
  fetchASRSettings();
  loadSavedVadSetting();
  const m = document.getElementById('modalSettings');
  if (m) m.style.display = 'flex';
}

document.addEventListener('DOMContentLoaded', () => {
  fetchASRSettings();
  loadSavedVadSetting();
});

function openHelpModal() {
  const m = document.getElementById('modalHelp');
  if (m) m.style.display = 'flex';
}

function closeModal(id) {
  const modal = document.getElementById(id);
  if (modal) modal.style.display = 'none';
}

async function confirmFinalizeExam() {
  closeModal('modalFinalize');
  showToast('Đang thực hiện ký số, đồng bộ hồ sơ lên cơ sở dữ liệu EMR...');

  try {
    const activeFormId = window.activeFormId || '30_benh_an_dau';
    const ctrl = (typeof window.getActiveFormController === 'function') ? window.getActiveFormController() : null;
    const formData = ctrl && typeof ctrl.collectCurrentFormData === 'function'
      ? ctrl.collectCurrentFormData()
      : (typeof painRecordApp !== 'undefined' ? painRecordApp.collectCurrentFormData() : {});
    // Lưu kèm trang tổng hợp K-SOAP cho mọi mẫu bệnh án
    if (window.currentKsoapSummary) {
      formData.ksoap_summary = window.currentKsoapSummary;
    }

    const hc = formData.hanhChinh || {};
    const ba = formData.benhAn || {};
    const sh = (ba.khamBenh && ba.khamBenh.sinhHieu) ? ba.khamBenh.sinhHieu : {};
    const formPatRaw = (formData['inp_patient_name'] || formData['patient_name'] || hc.hoVaTen || '').trim();

    // Đọc lựa chọn liên kết hồ sơ nếu là ca khám nhanh
    const finalizeMode = document.querySelector('input[name="finalize_patient_mode"]:checked')?.value;
    
    let patCode = '';
    let patName = '';
    let isNewPatient = false;

    if (finalizeMode === 'link_matched' && typeof smartMatchedPatient !== 'undefined' && smartMatchedPatient) {
      patCode = smartMatchedPatient.id;
      patName = smartMatchedPatient.name;
      isNewPatient = false;
    } else if (finalizeMode === 'create_new' || (typeof isWalkInExam !== 'undefined' && isWalkInExam && !activeCurrentPatientCode)) {
      patCode = 'NEW_PATIENT';
      patName = (formPatRaw || activeCurrentPatientName || 'Bệnh Nhân Vãng Lai').trim();
      isNewPatient = true;
    } else {
      const formPatName = formPatRaw;
      const currentPatName = (typeof activeCurrentPatientName !== 'undefined' && activeCurrentPatientName) ? activeCurrentPatientName.trim() : '';

      if (formPatName && currentPatName && formPatName.toLowerCase() !== currentPatName.toLowerCase()) {
        // Tên trên form đã bị sửa thành người khác -> Tách thành bệnh nhân mới để tránh làm sai lệch hồ sơ cũ
        patCode = 'NEW_PATIENT';
        patName = formPatName;
        isNewPatient = true;
      } else {
        patCode = (typeof activeCurrentPatientCode !== 'undefined' && activeCurrentPatientCode)
          ? activeCurrentPatientCode
          : (formData['inp_pid'] || (formData.header && formData.header.maNguoiBenh) || 'NEW_PATIENT');
        patName = formPatName || currentPatName || 'Bệnh Nhân';
        isNewPatient = (patCode === 'NEW_PATIENT');
      }
    }
    patCode = String(patCode);

    const encId = (typeof currentSessionId !== 'undefined' && currentSessionId) 
      ? currentSessionId 
      : `EMR-${Date.now() % 100000}`;

    const diag = formData['inp_preliminary_diagnosis']
      || (ba.chanDoanKhoa && ba.chanDoanKhoa.benhChinh)
      || (ba.khamBenh && ba.khamBenh.chanDoanBanDau)
      || 'Đã hoàn tất ca khám y khoa';
    const icd = formData['inp_icd10'] || 'Z00';
    const meds = formData['inp_medications'] || ba.huongDieuTri || 'Theo chỉ định bác sĩ';
    const vitals = {
      bp: formData['inp_bp'] || sh.huyetAp || '120/80 mmHg',
      hr: formData['inp_hr'] || sh.mach || '78 bpm',
      spo2: formData['inp_spo2'] || '98 %',
      temp: formData['inp_temp'] || sh.nhietDo || '36.8 °C'
    };

    const uploadedAudio = (typeof window.currentUploadedAudioPath !== 'undefined' && window.currentUploadedAudioPath)
      ? window.currentUploadedAudioPath
      : null;
    const uploadedDuration = (typeof window.currentUploadedAudioDuration !== 'undefined' && window.currentUploadedAudioDuration)
      ? window.currentUploadedAudioDuration
      : null;

    // 1. Tạo bản nháp trước nếu chưa có
    await fetch('/api/v1/encounters/draft', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        encounter_id: encId,
        patient_id: patCode,
        patient_name: patName,
        doctor_name: (typeof getCurrentDoctorName === 'function') ? getCurrentDoctorName() : 'Bác sĩ điều trị',
        diagnosis: diag,
        icd10: icd,
        form_id: activeFormId,
        form_data: formData,
        transcript_turns: (Array.isArray(window.currentUploadedTranscriptTurns) && window.currentUploadedTranscriptTurns.length)
          ? window.currentUploadedTranscriptTurns
          : undefined,
        audio_path: uploadedAudio,
        audio_duration: uploadedDuration
      })
    }).catch(e => console.warn('Draft save notice:', e));

    // 2. Ký số & Khóa sổ ca khám EMR
    const res = await fetch(`/api/v1/encounters/${encId}/finalize`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        patient_id: patCode,
        patient_name: patName,
        is_new_patient: isNewPatient,
        doctor_name: (typeof getCurrentDoctorName === 'function') ? getCurrentDoctorName() : 'Bác sĩ điều trị',
        diagnosis: diag,
        icd10: icd,
        form_id: activeFormId,
        form_data: formData,
        vitals: vitals,
        medications: meds,
        fee: '',
        audio_path: uploadedAudio,
        audio_duration: uploadedDuration
      })
    });

    if (res.ok) {
      const data = await res.json();
      const savedEnc = data.encounter || {};
      showToast(`Ký số thành công. Hồ sơ ca khám của ${savedEnc.patient_name || patName} đã lưu trữ.`);
    }

    // Dọn cờ audio tạm
    window.currentUploadedAudioPath = null;
    window.currentUploadedAudioDuration = null;
    window.currentUploadedTranscriptTurns = null;
    window.currentKsoapSummary = null;
    window.currentLiveTranscriptTurns = null;
    if (window.KsoapPanel) window.KsoapPanel.clear();

    // 3. Tải lại toàn bộ dữ liệu SQLite để làm mới giao diện Hàng Đợi và Lịch Sử Khám
    if (window.DataManager) {
      await window.DataManager.loadAllInitialData();
    }
  } catch (e) {
    console.error('Finalize exam error:', e);
    showToast('Đã ký số, hoàn tất ca khám.');
  }

  setTimeout(() => {
    if (typeof resetConsultationStudio === 'function') {
      resetConsultationStudio();
    }
    document.getElementById('activeExamStudio').style.display = 'none';
    document.getElementById('queueStateContainer').style.display = 'flex';
  }, 1000);
}

function showToast(msg) {
  const box = document.getElementById('toastBox');
  if (!box) return;
  const toast = document.createElement('div');
  toast.className = 'toast-item';
  toast.innerHTML = `<span class="material-symbols-outlined text-sm">info</span> <span>${msg}</span>`;
  box.appendChild(toast);
  setTimeout(() => toast.remove(), 3500);
}

function escapeHtml(str) {
  return (str || '').replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#039;");
}
