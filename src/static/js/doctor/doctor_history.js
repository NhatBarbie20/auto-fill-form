/**
 * Doctor Portal - Consultation History Controller (Dynamic SQLite Sync & Real Audio Playback)
 */

let currentAudioPlayer = null;
let currentPlayingAudioId = null;

function renderHistoryTable(encounters) {
  const tbody = document.getElementById('historyTableBody');
  if (!tbody) return;

  if (!encounters || encounters.length === 0) {
    tbody.innerHTML = `
      <tr>
        <td colspan="7" class="px-4 py-8 text-center text-on-surface-variant text-xs">
          <span class="material-symbols-outlined text-2xl text-outline mb-1">history_toggle_off</span>
          <div>Chưa có hồ sơ ca khám nào trong lịch sử.</div>
        </td>
      </tr>
    `;
    return;
  }

  tbody.innerHTML = encounters.map(e => {
    const isSigned = e.status === 'signed';
    const patName = e.patient_name || 'Bệnh Nhân';
    const patMeta = `${e.patient_age || 40} tuổi • ${e.patient_gender || 'Nam'}`;
    const dateStr = e.visit_date ? e.visit_date.replace('T', ' ').substring(0, 16) : 'Hôm nay';
    const icdGroup = (e.icd10 || '').startsWith('J') ? 'respiratory' :
                     (e.icd10 || '').startsWith('I') ? 'cardio' :
                     (e.icd10 || '').startsWith('E') ? 'endocrine' : 'other';

    return `
      <tr class="hover:bg-surface-container-low transition-colors" data-icd="${icdGroup}" data-status="${e.status}">
        <td class="px-4 py-3 font-mono font-bold text-primary">${e.id}</td>
        <td class="px-4 py-3 text-on-surface-variant font-mono">${dateStr}</td>
        <td class="px-4 py-3">
          <div class="font-bold text-on-surface text-sm flex items-center gap-1.5">
            <span>${escapeHtml(patName)}</span>
            ${e.is_walk_in ? `
              <span class="bg-amber-100 text-amber-800 text-[10px] font-bold px-1.5 py-0.2 rounded border border-amber-200 shrink-0" title="Ca Khám Ngay / Vãng Lai">
                Khám Nhanh
              </span>
            ` : ''}
          </div>
          <div class="text-[10px] text-on-surface-variant flex items-center gap-1">
            <span>${e.patient_id} • ${patMeta}</span>
            ${e.is_walk_in ? `
              <button onclick="openRelinkEncounterModal('${e.id}', '${escapeHtml(patName)}')" class="text-primary hover:underline text-[10px] font-semibold ml-1 cursor-pointer" title="Ghép ca này vào hồ sơ bệnh nhân cũ">
                [Ghép hồ sơ]
              </button>
            ` : ''}
          </div>
        </td>
        <td class="px-4 py-3 font-semibold text-on-surface">
          ${escapeHtml(e.diagnosis || 'Khám lâm sàng')}
          <span class="text-[10px] text-primary font-mono ml-1">(${e.icd10 || 'Z00'})</span>
        </td>
        <td class="px-4 py-3 text-on-surface-variant">${escapeHtml(e.doctor_name || 'BS. Nguyễn Minh Tuấn')}</td>
        <td class="px-4 py-3">
          ${isSigned ? `
            <span class="bg-primary-fixed/60 text-primary text-[10px] font-bold px-2 py-0.5 rounded-full inline-flex items-center gap-0.5">
              <span class="material-symbols-outlined text-xs">verified</span>
              Đã Ký Số
            </span>
          ` : `
            <span class="bg-amber-100 text-amber-800 text-[10px] font-bold px-2 py-0.5 rounded-full inline-flex items-center gap-0.5">
              <span class="material-symbols-outlined text-xs">edit_note</span>
              Bản Nháp
            </span>
          `}
        </td>
        <td class="px-4 py-3 text-right">
          <div class="flex items-center justify-end gap-1.5">
            <button onclick="viewHistoricalPainForm('${e.id}', '${e.patient_id}')" class="px-2.5 py-1 bg-primary text-on-primary hover:bg-primary-container rounded-lg text-xs font-bold transition-all shadow-xs flex items-center gap-1">
              <span class="material-symbols-outlined text-xs">clinical_notes</span>
              <span>Xem Form</span>
            </button>
            <button onclick="openPatientExamHistory('${e.patient_id}')" class="text-on-surface-variant hover:text-primary p-1.5 rounded hover:bg-surface-container" title="Xem chi tiết lịch sử ca khám">
              <span class="material-symbols-outlined text-base">visibility</span>
            </button>
          </div>
        </td>
      </tr>
    `;
  }).join('');
}
window.renderHistoryTable = renderHistoryTable;

async function openPatientExamHistory(code) {
  activeHistoryPatientCode = code;

  // Lấy thông tin bệnh nhân
  let p = patientDatabase[code];
  if (!p) {
    try {
      const res = await fetch(`/api/v1/patients/${code}`);
      if (res.ok) p = await res.json();
    } catch (_) {}
  }
  p = p || { code: code, name: 'Bệnh Nhân', age: '40 tuổi', gender: 'Nam' };

  document.getElementById('histModalPatCode').textContent = p.code || code;
  document.getElementById('histModalPatName').textContent = p.name || 'Bệnh Nhân';
  document.getElementById('histModalPatMeta').textContent = `${p.age || '40 tuổi'} • ${p.gender || 'Nam'} • ${p.phone || ''}`;
  document.getElementById('histModalBlood').textContent = p.blood || p.blood_type || '--';
  
  const allergyEl = document.getElementById('histModalAllergy');
  const allergyVal = p.allergy || p.allergies || 'Không có';
  allergyEl.textContent = allergyVal;
  allergyEl.className = (allergyVal && allergyVal !== 'Không có') ? 'text-error font-bold' : 'text-on-surface font-semibold';

  document.getElementById('histModalAddress').textContent = p.city || p.address || 'Việt Nam';

  // Lấy lịch sử ca khám của bệnh nhân từ server
  let historyList = [];
  try {
    historyList = await DataManager.fetchEncounters(code);
  } catch (e) {
    historyList = patientHistoryDatabase[code] || [];
  }

  document.getElementById('histModalCountBadge').textContent = `${historyList.length} Lượt khám lưu trữ`;

  const container = document.getElementById('histModalTimelineContainer');
  if (!historyList || historyList.length === 0) {
    container.innerHTML = `
      <div class="p-6 text-center text-on-surface-variant text-xs">
        <span class="material-symbols-outlined text-2xl text-outline mb-1">info</span>
        <div>Chưa có dữ liệu ca khám nào được lưu trữ cho bệnh nhân này.</div>
      </div>
    `;
    document.getElementById('modalPatientExamHistory').style.display = 'flex';
    return;
  }

  container.innerHTML = historyList.map((h, idx) => {
    const audioUrl = `/api/v1/encounters/${h.id}/audio`;
    const audioDuration = h.audio_duration || h.audioDuration || '03:45';
    const hasAudio = Boolean(h.audio_path || h.audioPath);

    return `
      <div class="relative pl-7 group">
        <div class="absolute left-2 top-2 w-3.5 h-3.5 rounded-full border-2 border-primary bg-surface-container-lowest flex items-center justify-center -translate-x-1/2 group-hover:scale-125 transition-transform z-10">
          <div class="w-1.5 h-1.5 rounded-full bg-primary"></div>
        </div>

        <div class="bg-surface-container-low/70 hover:bg-surface-container-low border border-outline-variant rounded-xl p-4 space-y-3 transition-all shadow-2xs">
          
          <div class="flex flex-wrap justify-between items-center gap-2 border-b border-outline-variant/60 pb-2">
            <div class="flex items-center gap-2">
              <span class="font-mono font-bold text-primary text-xs">${h.id}</span>
              <span class="text-on-surface-variant text-[11px] font-medium">• ${h.visit_date ? h.visit_date.replace('T', ' ').substring(0, 16) : h.date}</span>
              <span class="bg-primary-fixed/60 text-primary text-[10px] font-bold px-2 py-0.5 rounded-full flex items-center gap-0.5">
                <span class="material-symbols-outlined text-xs">verified</span>
                ${h.status === 'signed' ? 'Đã Ký Số' : 'Bản Nháp'}
              </span>
            </div>
            <span class="text-xs font-bold text-primary font-mono">${h.fee || '150.000 ₫'}</span>
          </div>

          <div class="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs">
            <div>
              <span class="text-on-surface-variant text-[11px] block">Lý do khám:</span>
              <span class="font-semibold text-on-surface">${escapeHtml(h.reason || 'Khám lâm sàng')}</span>
              ${h.symptoms ? `<div class="text-[11px] text-on-surface-variant italic mt-0.5">${escapeHtml(h.symptoms)}</div>` : ''}
            </div>
            <div>
              <span class="text-on-surface-variant text-[11px] block">Chẩn đoán (ICD-10):</span>
              <span class="font-bold text-on-surface flex items-center gap-1.5">
                <span>${escapeHtml(h.diagnosis || 'Hoàn tất ca khám')}</span>
              </span>
              <div class="text-[11px] text-primary font-medium mt-0.5">Bác sĩ: ${escapeHtml(h.doctor_name || h.doctor || 'BS. Nguyễn Minh Tuấn')}</div>
            </div>
          </div>

          <div class="bg-surface-container-lowest px-3 py-1.5 rounded-lg border border-outline-variant/60 flex flex-wrap items-center gap-3 text-[11px] font-mono">
            <div><span class="text-outline">HA:</span> <strong>${h.vitals_parsed?.bp || h.bp || '120/80'}</strong></div>
            <div><span class="text-outline">Tim:</span> <strong>${h.vitals_parsed?.hr || h.hr || '78'}</strong></div>
            <div><span class="text-outline">SpO2:</span> <strong>${h.vitals_parsed?.spo2 || h.spo2 || '98%'}</strong></div>
            <div><span class="text-outline">Nhiệt:</span> <strong>${h.vitals_parsed?.temp || h.temp || '36.8°C'}</strong></div>
          </div>

          <!-- Real Audio Playback Widget -->
          <div class="bg-surface-container-lowest p-2.5 rounded-xl border border-outline-variant/80 flex flex-col sm:flex-row sm:items-center justify-between gap-2.5">
            <div class="flex items-center gap-2.5">
              <button type="button" onclick="toggleRealHistoryAudio('audio_${h.id}', '${audioUrl}')" class="w-8 h-8 rounded-full bg-primary text-on-primary flex items-center justify-center hover:bg-primary-container shadow-xs shrink-0 transition-transform active:scale-95 cursor-pointer">
                <span id="icon_audio_${h.id}" class="material-symbols-outlined text-sm">play_arrow</span>
              </button>
              <div>
                <div class="font-bold text-on-surface text-[11px] flex items-center gap-1.5">
                  <span>Ghi âm phiên khám (${audioDuration})</span>
                  <span class="text-[9px] bg-surface-container-high px-1.5 py-0.5 rounded text-primary font-mono font-bold">16kHz WAV</span>
                </div>
                <div class="text-[10px] text-on-surface-variant">Phát trực tiếp từ file âm thanh thực tế</div>
              </div>
            </div>

            <div class="flex items-center gap-1.5 h-5 px-2.5 py-1 bg-surface-container-low rounded-lg shrink-0">
              <span class="text-[10px] font-mono font-bold text-primary" id="timer_audio_${h.id}">00:00 / ${audioDuration}</span>
            </div>
          </div>

          <div class="flex flex-wrap justify-between items-center gap-2 pt-1 border-t border-outline-variant/60">
            <div class="text-[11px] text-on-surface-variant">
              <span class="font-semibold text-on-surface">Đơn thuốc:</span> ${escapeHtml(h.medications || h.meds || 'Theo chỉ định bác sĩ')}
            </div>
            <div class="flex items-center gap-2">
              <button type="button" onclick="viewHistoricalPainForm('${h.id}', '${code}')" class="px-3 py-1.5 bg-primary text-on-primary hover:bg-primary-container rounded-lg text-xs font-bold transition-all shadow-xs flex items-center gap-1.5 active:scale-95 cursor-pointer">
                <span class="material-symbols-outlined text-sm">clinical_notes</span>
                <span>Xem Form Bệnh Án (19 Trang)</span>
              </button>
            </div>
          </div>

        </div>
      </div>
    `;
  }).join('');

  document.getElementById('modalPatientExamHistory').style.display = 'flex';
}

function toggleRealHistoryAudio(audioId, audioSrc) {
  const icon = document.getElementById(`icon_${audioId}`);
  const timer = document.getElementById(`timer_${audioId}`);

  if (currentPlayingAudioId === audioId && currentAudioPlayer) {
    if (currentAudioPlayer.paused) {
      currentAudioPlayer.play();
      if (icon) icon.textContent = 'pause';
      showToast('▶️ Đang phát tiếp ghi âm ca khám...');
    } else {
      currentAudioPlayer.pause();
      if (icon) icon.textContent = 'play_arrow';
      showToast('⏸️ Đã tạm dừng ghi âm ca khám.');
    }
    return;
  }

  // Dừng bài cũ nếu đang phát
  if (currentAudioPlayer) {
    currentAudioPlayer.pause();
    currentAudioPlayer = null;
    if (currentPlayingAudioId) {
      const oldIcon = document.getElementById(`icon_${currentPlayingAudioId}`);
      if (oldIcon) oldIcon.textContent = 'play_arrow';
    }
  }

  currentPlayingAudioId = audioId;
  currentAudioPlayer = new Audio(audioSrc);

  currentAudioPlayer.onloadedmetadata = () => {
    const total = formatAudioDuration(currentAudioPlayer.duration);
    if (timer) timer.textContent = `00:00 / ${total}`;
  };

  currentAudioPlayer.ontimeupdate = () => {
    if (timer && currentAudioPlayer) {
      const cur = formatAudioDuration(currentAudioPlayer.currentTime);
      const total = formatAudioDuration(currentAudioPlayer.duration || 0);
      timer.textContent = `${cur} / ${total}`;
    }
  };

  currentAudioPlayer.onended = () => {
    if (icon) icon.textContent = 'play_arrow';
    currentPlayingAudioId = null;
    currentAudioPlayer = null;
    showToast('✅ Đã phát xong đoạn ghi âm hội thoại.');
  };

  currentAudioPlayer.onerror = () => {
    if (icon) icon.textContent = 'play_arrow';
    currentPlayingAudioId = null;
    currentAudioPlayer = null;
    showToast('⚠️ Không tìm thấy file ghi âm cho ca khám này.');
  };

  currentAudioPlayer.play().then(() => {
    if (icon) icon.textContent = 'pause';
    showToast('▶️ Đang phát đoạn ghi âm thực tế của phiên khám...');
  }).catch(e => {
    console.warn('Play error:', e);
    showToast('⚠️ Chưa có file âm thanh ghi âm thực tế cho ca khám này.');
  });
}
window.toggleRealHistoryAudio = toggleRealHistoryAudio;
window.toggleHistoryAudio = toggleRealHistoryAudio;

function formatAudioDuration(secs) {
  if (isNaN(secs) || secs < 0) return '00:00';
  const m = Math.floor(secs / 60);
  const s = Math.floor(secs % 60);
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
}

async function viewHistoricalPainForm(emrId, patCode) {
  try {
    const res = await fetch(`/api/v1/encounters/${emrId}`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const encounter = await res.json();

    document.getElementById('histFormModalEmrId').textContent = emrId;
    document.getElementById('histFormModalPatName').textContent = encounter.patient_name || 'Bệnh Nhân';
    document.getElementById('histFormModalPatMeta').textContent = `${encounter.patient_age || '40 tuổi'} • ${encounter.patient_gender || 'Nam'} • Khám ngày ${encounter.visit_date ? encounter.visit_date.substring(0, 10) : 'Gần đây'}`;

    document.getElementById('hfv_name').textContent = encounter.patient_name || 'Bệnh Nhân';
    document.getElementById('hfv_age_gender').textContent = `${encounter.patient_age || '40 tuổi'} • ${encounter.patient_gender || 'Nam'}`;
    document.getElementById('hfv_bhyt').textContent = encounter.patient_bhyt || 'Chưa cập nhật';
    document.getElementById('hfv_phone').textContent = encounter.patient_phone || 'Chưa có';
    document.getElementById('hfv_address').textContent = encounter.patient_address || 'Việt Nam';
    document.getElementById('hfv_reason').textContent = encounter.reason || 'Khám sức khỏe';

    const vitals = encounter.vitals_parsed || {};
    document.getElementById('hfv_bp').textContent = vitals.bp || '120/80 mmHg';
    document.getElementById('hfv_hr').textContent = vitals.hr || '78 BPM';
    document.getElementById('hfv_spo2').textContent = vitals.spo2 || '98 %';
    document.getElementById('hfv_temp').textContent = vitals.temp || '36.8 °C';

    document.getElementById('hfv_diag').textContent = encounter.diagnosis || 'Hoàn tất ca khám';

    switchHistFormTab('t1');
    document.getElementById('modalHistoricalFormViewer').style.display = 'flex';
    showToast(`📋 Đang mở chi tiết Form Bệnh Án Đau 19 Trang: ${emrId}`);
  } catch (err) {
    console.error('Lỗi tải form lịch sử:', err);
    showToast('⚠️ Không thể tải dữ liệu form bệnh án lịch sử.');
  }
}

function switchHistFormTab(tabKey) {
  document.querySelectorAll('.hist-tab-content').forEach(el => el.style.display = 'none');
  document.querySelectorAll('.hist-form-tab').forEach(b => {
    b.className = 'hist-form-tab px-3 py-1 rounded-lg font-medium text-on-surface-variant hover:bg-surface-container shrink-0';
  });

  const targetSec = document.getElementById(`hist_sec_${tabKey}`);
  if (targetSec) targetSec.style.display = 'block';

  const targetBtn = document.getElementById(`tab_btn_${tabKey}`);
  if (targetBtn) {
    targetBtn.className = 'hist-form-tab px-3 py-1 rounded-lg font-bold text-primary bg-surface-container-lowest border border-primary/30 shadow-2xs shrink-0';
  }
}

function startExamFromHistoryModal() {
  closeModal('modalPatientExamHistory');
  const p = patientDatabase[activeHistoryPatientCode];
  if (!p) return;

  quickAddPatientToQueue(p.code);
  startExamPatient(p.code, p.name, `${p.age} • ${p.gender}`, p.allergy, p.bp, p.hr, p.reason, p.symptoms, p.spo2, p.temp, p.fee);
}

function applyHistoryFilters() {
  const q = (document.getElementById('historyFilterSearch').value || '').toLowerCase().trim();
  const icd = document.getElementById('histFilterICD').value;
  const status = document.getElementById('histFilterStatus').value;

  const rows = document.querySelectorAll('#historyTableBody tr');
  rows.forEach(r => {
    const text = r.textContent.toLowerCase();
    const rIcd = r.getAttribute('data-icd') || '';
    const rStatus = r.getAttribute('data-status') || '';

    const matchQ = !q || text.includes(q);
    const matchIcd = icd === 'all' || rIcd === icd;
    const matchStatus = status === 'all' || rStatus === status;

    r.style.display = (matchQ && matchIcd && matchStatus) ? '' : 'none';
  });
}

// ================= RECONCILE / RELINK WALK-IN ENCOUNTERS =================
let currentRelinkEncounterId = null;

function openRelinkEncounterModal(encounterId, currentPatName) {
  currentRelinkEncounterId = encounterId;
  const encEl = document.getElementById('relinkModalEncId');
  const nameEl = document.getElementById('relinkModalCurrentName');
  const searchInp = document.getElementById('relinkPatientSearchInput');
  const selectedPid = document.getElementById('relinkSelectedPatientId');
  const btn = document.getElementById('btnConfirmRelink');

  if (encEl) encEl.textContent = encounterId;
  if (nameEl) nameEl.textContent = currentPatName;
  if (searchInp) searchInp.value = '';
  if (selectedPid) selectedPid.value = '';
  if (btn) btn.disabled = true;

  // Render initial list from patientDatabase
  renderRelinkPatientResults('');

  const modal = document.getElementById('modalRelinkEncounter');
  if (modal) modal.style.display = 'flex';
}

function searchPatientsForRelink(query) {
  renderRelinkPatientResults(query);
}

function renderRelinkPatientResults(query) {
  const container = document.getElementById('relinkPatientResultsList');
  if (!container) return;

  const q = (query || '').toLowerCase().trim();
  const allPatients = (typeof patientDatabase !== 'undefined') ? Object.values(patientDatabase) : [];
  
  const filtered = allPatients.filter(p => {
    if (!q) return true;
    return (p.name && p.name.toLowerCase().includes(q)) ||
           (p.phone && p.phone.includes(q)) ||
           (p.code && p.code.toLowerCase().includes(q));
  }).slice(0, 8);

  if (filtered.length === 0) {
    container.innerHTML = '<div class="p-3 text-center text-outline text-xs">Không tìm thấy bệnh nhân phù hợp.</div>';
    return;
  }

  const selectedPid = document.getElementById('relinkSelectedPatientId')?.value;

  container.innerHTML = filtered.map(p => {
    const isSelected = selectedPid === p.code;
    return `
      <div onclick="selectPatientForRelink('${p.code}', '${escapeHtml(p.name)}')" class="p-2.5 hover:bg-surface-container flex items-center justify-between cursor-pointer transition-colors ${isSelected ? 'bg-primary/10 border-l-4 border-primary' : ''}">
        <div>
          <div class="font-bold text-on-surface text-xs">${escapeHtml(p.name)} <span class="font-mono text-[10px] text-primary">(${p.code})</span></div>
          <div class="text-[10px] text-on-surface-variant">${p.gender || ''} ${p.age ? '• ' + p.age : ''} ${p.phone ? '• SĐT: ' + p.phone : ''}</div>
        </div>
        ${isSelected ? '<span class="material-symbols-outlined text-primary text-sm">check_circle</span>' : ''}
      </div>
    `;
  }).join('');
}

function selectPatientForRelink(patientId, patientName) {
  const selectedPid = document.getElementById('relinkSelectedPatientId');
  const btn = document.getElementById('btnConfirmRelink');
  if (selectedPid) selectedPid.value = patientId;
  if (btn) btn.disabled = false;

  renderRelinkPatientResults(document.getElementById('relinkPatientSearchInput')?.value || '');
  showToast(`🎯 Đã chọn ghép vào: ${patientName} (${patientId})`);
}

async function confirmRelinkEncounter() {
  const targetPid = document.getElementById('relinkSelectedPatientId')?.value;
  if (!currentRelinkEncounterId || !targetPid) return;

  closeModal('modalRelinkEncounter');
  showToast(`🔄 Đang chuyển và ghép ca khám vào hồ sơ ${targetPid}...`);

  try {
    const res = await fetch(`/api/v1/encounters/${currentRelinkEncounterId}/relink`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ target_patient_id: targetPid })
    });

    if (res.ok) {
      showToast(`✅ Đã ghép thành công ca khám vào hồ sơ ${targetPid}!`);
      if (window.DataManager) {
        await window.DataManager.loadAllInitialData();
      }
    } else {
      const err = await res.json();
      showToast(`⚠️ Không thể ghép ca: ${err.detail || 'Lỗi hệ thống'}`);
    }
  } catch (e) {
    console.error('Relink error:', e);
    showToast('⚠️ Lỗi kết nối khi ghép ca khám.');
  }
}

window.openRelinkEncounterModal = openRelinkEncounterModal;
window.searchPatientsForRelink = searchPatientsForRelink;
window.selectPatientForRelink = selectPatientForRelink;
window.confirmRelinkEncounter = confirmRelinkEncounter;

