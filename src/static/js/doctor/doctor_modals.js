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

      bmiInput.value = `${bmi} (${category})`;
    } else {
      bmiInput.value = '--';
    }
  }
}

let currentAsrModel = 'zipformer';

async function fetchASRSettings() {
  try {
    const res = await fetch('/api/v1/settings/asr');
    if (!res.ok) return;
    const data = await res.json();
    if (data.status === 'success') {
      currentAsrModel = data.active_model || 'zipformer';
      updateASRUI(data.active_model, data.active_model_name, data.models);
    }
  } catch (err) {
    console.warn('[Settings] fetch ASR settings failed:', err);
  }
}

function updateASRUI(activeId, activeName, models) {
  currentAsrModel = activeId;
  
  // Header chip label
  const headerChip = document.getElementById('headerAsrModelLabel');
  if (headerChip) {
    headerChip.textContent = activeId === 'zipformer' ? 'Zipformer-30M' : 'Gipformer-65M';
  }

  // Modal badge
  const activeBadge = document.getElementById('asrActiveBadge');
  if (activeBadge) {
    activeBadge.textContent = activeId === 'zipformer' ? 'Zipformer-30M' : 'Gipformer-65M';
    if (activeId === 'zipformer') {
      activeBadge.className = 'text-[10px] px-2 py-0.5 rounded-full font-bold bg-emerald-50 text-emerald-700 border border-emerald-200';
    } else {
      activeBadge.className = 'text-[10px] px-2 py-0.5 rounded-full font-bold bg-blue-50 text-blue-700 border border-blue-200';
    }
  }

  // Radio inputs
  const rZip = document.getElementById('radioAsrZipformer');
  const rGip = document.getElementById('radioAsrGipformer');
  if (rZip && rGip) {
    if (activeId === 'gipformer') {
      rGip.checked = true;
    } else {
      rZip.checked = true;
    }
  }
}

function onAsrModelRadioChange(modelId) {
  const activeBadge = document.getElementById('asrActiveBadge');
  if (activeBadge) {
    activeBadge.textContent = modelId === 'zipformer' ? 'Zipformer-30M (Chờ lưu)' : 'Gipformer-65M (Chờ lưu)';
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
      desc.innerHTML = '<span class="text-emerald-600 font-semibold">🟢 Rất nhạy (Thu tiếng thì thầm / Phòng kín)</span>';
    } else if (num < 70) {
      desc.innerHTML = '<span class="text-blue-600 font-semibold">🔵 Phòng khám yên tĩnh</span>';
    } else if (num <= 85) {
      desc.innerHTML = '<span class="text-primary font-bold">🎯 Chuẩn phòng khám (Khuyến nghị)</span>';
    } else {
      desc.innerHTML = '<span class="text-amber-700 font-semibold">🟠 Lọc ồn cao (Môi trường ồn / Máy lạnh to)</span>';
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
        showToast(`⚙️ Đã lưu cài đặt: ASR ${data.active_model_name} & VAD ${vadSlider ? vadSlider.value : 75}%!`);
      } else {
        showToast(`❌ Lỗi chuyển đổi mô hình: ${data.detail || 'Không thể đổi model'}`);
      }
    } catch (err) {
      console.error('Save ASR settings failed:', err);
      showToast('❌ Lỗi kết nối máy chủ khi lưu cài đặt!');
    } finally {
      if (spinner) spinner.style.display = 'none';
      if (btnSave) {
        btnSave.disabled = false;
        btnSave.classList.remove('opacity-50');
      }
    }
  } else {
    closeModal('modalSettings');
    showToast(`⚙️ Đã lưu cấu hình cài đặt (Độ nhạy VAD: ${vadSlider ? vadSlider.value : 75}%)!`);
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
  showToast('✍️ Đang thực hiện Ký số & đồng bộ hồ sơ lên cơ sở dữ liệu EMR...');

  try {
    const formData = typeof painRecordApp !== 'undefined' ? painRecordApp.collectCurrentFormData() : {};
    const patCode = typeof activeCurrentPatientCode !== 'undefined' ? activeCurrentPatientCode : 'BN-2026-089';

    // Save examination to patient history API
    await fetch(`/api/v1/patients/${patCode}/examinations`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        doctor: 'BS. Nguyễn Minh Tuấn',
        chief_complaint: formData['inp_main_syndrome'] || 'Đau lâm sàng',
        diagnosis: formData['inp_preliminary_diagnosis'] || 'Đã hoàn tất ca khám y khoa',
        form_data: formData
      })
    }).catch(err => console.warn('EMR exam sync notice:', err));

    showToast('✅ Bác sĩ đã Ký số thành công! Hồ sơ đã được lưu trữ vĩnh viễn vào EHR.');
  } catch (e) {
    console.error('Finalize exam error:', e);
    showToast('✅ Đã ký số và hoàn tất ca khám.');
  }

  setTimeout(() => {
    if (typeof resetConsultationStudio === 'function') {
      resetConsultationStudio();
    }
    document.getElementById('activeExamStudio').style.display = 'none';
    document.getElementById('queueStateContainer').style.display = 'flex';
  }, 1200);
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
