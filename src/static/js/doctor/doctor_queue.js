/**
 * Doctor Portal - Queue & Patient Intake Management (Dynamic SQLite Sync)
 */

function updateQueueKPIs(kpi) {
  if (!kpi) return;
  const kpiWaiting = document.getElementById('kpiQueueCount');
  const kpiInProgress = document.getElementById('kpiQueueInProgress');
  const kpiCompleted = document.getElementById('kpiQueueCompleted');

  if (kpiWaiting) kpiWaiting.innerHTML = `${kpi.waiting ?? 0} <span class="text-xs text-on-surface-variant font-normal">BN</span>`;
  if (kpiInProgress) kpiInProgress.innerHTML = `${kpi.in_progress ?? 0} <span class="text-xs text-on-surface-variant font-normal">BN</span>`;
  if (kpiCompleted) kpiCompleted.innerHTML = `${kpi.completed ?? 0} <span class="text-xs text-on-surface-variant font-normal">BN</span>`;
}
window.updateQueueKPIs = updateQueueKPIs;

function renderQueueTable(items, kpi) {
  const tbody = document.getElementById('queueTableBody');
  if (!tbody) return;

  if (kpi) {
    updateQueueKPIs(kpi);
  }

  if (!items || items.length === 0) {
    tbody.innerHTML = `
      <tr>
        <td colspan="7" class="px-5 py-8 text-center text-on-surface-variant text-xs">
          <span class="material-symbols-outlined text-2xl text-outline mb-1">hourglass_empty</span>
          <div>Hiện tại không có bệnh nhân nào trong hàng đợi.</div>
        </td>
      </tr>
    `;
    return;
  }

  const statusOrder = { 'in_progress': 1, 'waiting': 2, 'completed': 3 };
  const sortedItems = [...items].sort((a, b) => {
    const pA = statusOrder[a.status] || 99;
    const pB = statusOrder[b.status] || 99;
    if (pA !== pB) return pA - pB;
    if (a.status === 'completed' && b.status === 'completed') {
      return (b.updated_at || '').localeCompare(a.updated_at || '');
    }
    return (a.queue_order || 0) - (b.queue_order || 0);
  });

  tbody.innerHTML = sortedItems.map((item, idx) => {
    const stt = item.queue_order < 10 ? `0${item.queue_order}` : item.queue_order;
    const patName = item.patient_name || 'Bệnh Nhân';
    const patAge = item.patient_age ? `${item.patient_age} tuổi` : '';
    const patGender = item.patient_gender || '';
    const patPhone = item.patient_phone || '';
    const patAllergy = item.patient_allergy || 'Không có';
    const patVitals = item.vitals || {};
    const bp = patVitals.bp || '--';
    const hr = patVitals.hr || '--';
    const spo2 = patVitals.spo2 || '--';
    const temp = patVitals.temp || '--';
    const isWalkIn = item.type === 'walk_in' || Boolean(item.is_walk_in);
    const hasAllergy = patAllergy && patAllergy !== 'Không có' && patAllergy !== 'Không';
    const intakeType = isWalkIn ? 'walk_in' : 'complete';

    const isWaiting = item.status === 'waiting';
    const isInProgress = item.status === 'in_progress';
    const isCompleted = item.status === 'completed';

    let statusBadge = `<span class="bg-primary-fixed text-primary text-[11px] font-bold px-2.5 py-1 rounded-full inline-block">Đang chờ</span>`;
    if (isInProgress) {
      statusBadge = `<span class="bg-amber-100 text-amber-800 text-[11px] font-bold px-2.5 py-1 rounded-full inline-block animate-pulse">Đang khám</span>`;
    } else if (isCompleted) {
      statusBadge = `<span class="bg-emerald-100 text-emerald-800 text-[11px] font-bold px-2.5 py-1 rounded-full inline-block">Hoàn tất</span>`;
    }

    return `
      <tr class="hover:bg-surface-container-low transition-colors" data-status="${item.status}" data-intake="${intakeType}" data-allergy="${hasAllergy ? 'allergy' : 'no_allergy'}">
        <td class="px-5 py-3 font-bold ${isWaiting ? 'text-primary' : isInProgress ? 'text-amber-700' : 'text-on-surface-variant'}">#${stt}</td>
        <td class="px-5 py-3">
          <div class="font-bold text-on-surface text-sm flex items-center gap-1.5">
            <span>${escapeHtml(patName)}</span>
            ${isWalkIn ? `
              <span class="bg-amber-100 text-amber-800 text-[10px] font-bold px-1.5 py-0.2 rounded border border-amber-200 shrink-0" title="Bệnh nhân vãng lai, khám ngay">
                Khám nhanh
              </span>
            ` : ''}
          </div>
          <div class="text-[11px] text-on-surface-variant">${patAge} • ${patGender} • ${patPhone}</div>
        </td>
        <td class="px-5 py-3 font-mono font-semibold text-on-surface">${item.patient_id}</td>
        <td class="px-5 py-3 text-on-surface-variant">${escapeHtml(item.reason || 'Khám lâm sàng')}</td>
        <td class="px-5 py-3 font-bold text-primary font-mono">${item.fee || '150.000 ₫'}</td>
        <td class="px-5 py-3">${statusBadge}</td>
        <td class="px-5 py-3 text-right">
          <div class="flex items-center justify-end gap-2">
            <button onclick="openPatientFullProfile('${item.patient_id}')" class="text-on-surface-variant hover:text-primary p-1.5 rounded hover:bg-surface-container" title="Xem hồ sơ toàn diện">
              <span class="material-symbols-outlined text-base">visibility</span>
            </button>
            ${!isCompleted ? `
              <button onclick="onStartExamFromQueue(${item.id}, '${item.patient_id}', '${escapeHtml(patName)}', '${patAge} • ${patGender}', '${escapeHtml(patAllergy)}', '${bp}', '${hr}', '${escapeHtml(item.reason || '')}', '', '${spo2}', '${temp}', '${item.fee || '150.000 ₫'}')" class="bg-primary text-on-primary hover:bg-primary-container px-3.5 py-1.5 rounded-lg text-xs font-bold transition-all flex items-center gap-1 shadow-xs">
                <span class="material-symbols-outlined text-xs">stethoscope</span>
                Vào Khám
              </button>
            ` : `
              <button onclick="openPatientExamHistory('${item.patient_id}')" class="bg-surface-container text-on-surface-variant hover:text-primary px-3 py-1.5 rounded-lg text-xs font-semibold flex items-center gap-1">
                <span class="material-symbols-outlined text-xs">history_edu</span>
                Đã Khám
              </button>
            `}
          </div>
        </td>
      </tr>
    `;
  }).join('');
}
window.renderQueueTable = renderQueueTable;

function onStartExamFromQueue(queueId, code, name, ageGender, allergy, bp, hr, reason, symptoms, spo2, temp, fee) {
  if (queueId) {
    fetch(`/api/v1/queue/${queueId}/status`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ status: 'in_progress' })
    }).then(async () => {
      if (window.DataManager) {
        const queueData = await window.DataManager.fetchQueue();
        if (queueData && queueData.kpi) updateQueueKPIs(queueData.kpi);
      }
    }).catch(e => console.warn('Queue status update notice:', e));
  }
  startExamPatient(code, name, ageGender, allergy, bp, hr, reason, symptoms, spo2, temp, fee);
}
window.onStartExamFromQueue = onStartExamFromQueue;

function openAddEncounterModal() {
  selectedExistingPatientCode = null;
  document.getElementById('inp_search_existing_pat').value = '';
  document.getElementById('existingPatientResultsDropdown').style.display = 'none';
  document.getElementById('selectedPatientCard').style.display = 'none';
  document.getElementById('modalAddEncounterPrompt').style.display = 'flex';
  setTimeout(() => document.getElementById('inp_search_existing_pat').focus(), 80);
}

function onSearchExistingPatient(query) {
  const q = query.trim().toLowerCase();
  const dropdown = document.getElementById('existingPatientResultsDropdown');
  if (!q) {
    dropdown.style.display = 'none';
    return;
  }

  // Chỉ tìm kiếm bệnh nhân đã có hồ sơ đầy đủ (complete)
  const matches = Object.values(patientDatabase).filter(p => 
    (p.profile_status === 'complete' || !p.profile_status) &&
    (p.name.toLowerCase().includes(q) || 
     (p.phone && p.phone.includes(q)) || 
     (p.code && p.code.toLowerCase().includes(q)) ||
     (p.cccd && p.cccd.includes(q)))
  );

  if (matches.length === 0) {
    dropdown.innerHTML = `
      <div class="p-3 text-center text-on-surface-variant text-[11px]">
        <div>Không tìm thấy bệnh nhân có hồ sơ đầy đủ khớp với "${escapeHtml(query)}"</div>
        <button type="button" onclick="routeToNewPatientIntake()" class="mt-1 text-primary font-bold hover:underline">
          + Tiếp nhận bệnh nhân mới để tạo hồ sơ đầy đủ
        </button>
      </div>
    `;
    dropdown.style.display = 'block';
    return;
  }

  dropdown.innerHTML = matches.map(p => `
    <div onclick="selectExistingPatient('${p.code}')" class="p-2.5 hover:bg-surface-container flex items-center justify-between cursor-pointer transition-colors">
      <div class="flex items-center gap-2">
        <div class="w-7 h-7 rounded-full bg-primary-fixed text-primary flex items-center justify-center font-bold text-xs">${p.name.charAt(0)}</div>
        <div>
          <div class="font-bold text-on-surface text-xs">${escapeHtml(p.name)}</div>
          <div class="text-[10px] text-on-surface-variant">${p.age} • ${p.gender} • ${p.phone}</div>
        </div>
      </div>
      <div class="text-right">
        <span class="font-mono text-[10px] font-bold text-primary">${p.code}</span>
        <div class="text-[9px] text-outline">${escapeHtml(p.city || '')}</div>
      </div>
    </div>
  `).join('');
  dropdown.style.display = 'block';
}

function selectExistingPatient(code) {
  const p = patientDatabase[code];
  if (!p) return;

  selectedExistingPatientCode = code;
  const dropdown = document.getElementById('existingPatientResultsDropdown');
  if (dropdown) dropdown.style.display = 'none';

  const inpSearch = document.getElementById('inp_search_existing_pat');
  const patName = p.name || p.patient_name || 'Bệnh nhân';
  if (inpSearch) inpSearch.value = patName;
  
  const card = document.getElementById('selectedPatientCard');
  const selAvatar = document.getElementById('selPatAvatar');
  const selName = document.getElementById('selPatName');
  const selMeta = document.getElementById('selPatMeta');
  const selAllergy = document.getElementById('selPatAllergy');

  if (selAvatar) selAvatar.textContent = patName.charAt(0);
  if (selName) selName.textContent = patName;
  
  const ageVal = p.age ?? p.patient_age;
  const ageDisplay = ageVal ? (String(ageVal).includes('tuổi') ? String(ageVal) : `${ageVal} tuổi`) : '';
  const codeVal = p.code || p.id || code;
  const genderVal = p.gender || p.patient_gender || '';
  const phoneVal = p.phone || p.patient_phone || '';
  const cityVal = p.city || p.address || '';
  const metaParts = [codeVal, ageDisplay, genderVal, phoneVal ? `SĐT: ${phoneVal}` : '', cityVal].filter(Boolean);
  if (selMeta) selMeta.textContent = metaParts.join(' • ');

  const allergyVal = p.allergy || p.allergies || p.patient_allergy || '';
  if (selAllergy) {
    if (allergyVal && allergyVal.toLowerCase() !== 'không có' && allergyVal.toLowerCase() !== 'không' && allergyVal.toLowerCase() !== 'none') {
      selAllergy.textContent = `Dị ứng: ${allergyVal}`;
      selAllergy.className = 'text-[10px] text-error font-bold border-t border-outline-variant/50 pt-1.5';
    } else {
      selAllergy.textContent = 'Dị ứng: Không ghi nhận';
      selAllergy.className = 'text-[10px] text-on-surface-variant border-t border-outline-variant/50 pt-1.5';
    }
  }

  if (card) card.style.display = 'block';

  if (p.reason) {
    const inpReason = document.getElementById('inp_enc_reason');
    if (inpReason) inpReason.value = p.reason;
  }
  if (p.fee) {
    const inpFee = document.getElementById('inp_enc_fee');
    if (inpFee) inpFee.value = p.fee;
  }
}

function deselectExistingPatient() {
  selectedExistingPatientCode = null;
  const card = document.getElementById('selectedPatientCard');
  const inpSearch = document.getElementById('inp_search_existing_pat');
  if (card) card.style.display = 'none';
  if (inpSearch) {
    inpSearch.value = '';
    inpSearch.focus();
  }
}
window.deselectExistingPatient = deselectExistingPatient;

async function submitExistingPatientEncounter(startImmediately = false) {
  if (!selectedExistingPatientCode || !patientDatabase[selectedExistingPatientCode]) {
    alert('Vui lòng tìm kiếm và chọn một bệnh nhân từ danh sách!');
    document.getElementById('inp_search_existing_pat').focus();
    return;
  }

  const p = patientDatabase[selectedExistingPatientCode];
  const reason = document.getElementById('inp_enc_reason').value.trim() || p.reason || 'Khám tổng quát';
  const fee = document.getElementById('inp_enc_fee').value || p.fee || '150.000 ₫';

  // Lưu vào SQLite qua API
  try {
    const res = await fetch('/api/v1/queue/', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        patient_id: p.code,
        reason: reason,
        fee: fee,
        type: 'general'
      })
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);

    closeModal('modalAddEncounterPrompt');

    // Tải lại hàng đợi từ server
    const queueData = await DataManager.fetchQueue();
    renderQueueTable(queueData.items, queueData.kpi);

    if (startImmediately) {
      showToast(`Đang vào phòng khám với bệnh nhân ${p.name}`);
      startExamPatient(p.code, p.name, `${p.age} • ${p.gender}`, p.allergy, p.bp, p.hr, reason, p.symptoms, p.spo2, p.temp, fee);
    } else {
      showToast(`Đã thêm bệnh nhân ${p.name} vào hàng đợi.`);
    }
  } catch (err) {
    console.error('Lỗi thêm hàng đợi:', err);
    showToast('Không thể thêm bệnh nhân vào hàng đợi.');
  }
}

function routeToNewPatientIntake() {
  closeModal('modalAddEncounterPrompt');
  switchDoctorView('patients');
  openComprehensiveIntakeModal('patients');
  showToast('Đã chuyển sang quản lý bệnh nhân để tạo hồ sơ mới.');
}

async function quickAddPatientToQueue(code) {
  const p = patientDatabase[code];
  if (!p) return;

  try {
    const res = await fetch('/api/v1/queue/', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        patient_id: p.code,
        reason: p.reason || 'Khám lâm sàng',
        fee: p.fee || '150.000 ₫',
        type: 'general'
      })
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);

    const queueData = await DataManager.fetchQueue();
    renderQueueTable(queueData.items, queueData.kpi);

    showToast(`Đã thêm bệnh nhân ${p.name} vào hàng đợi.`);
    switchDoctorView('queue_exam');
  } catch (err) {
    console.error('Quick add to queue error:', err);
    showToast('Lỗi khi thêm vào hàng đợi.');
  }
}

function openComprehensiveIntakeFromQueue() {
  openComprehensiveIntakeModal('queue');
}

function openComprehensiveIntakeModal(source = 'queue') {
  currentIntakeSource = source;
  const title = document.getElementById('intakeModalTitle');
  title.textContent = source === 'queue' ? 'Tiếp Đón Bệnh Nhân & Thêm Ca Khám Mới' : 'Thêm Hồ Sơ Bệnh Nhân Mới';

  // Reset form
  document.getElementById('inp_pat_name').value = '';
  document.getElementById('inp_pat_phone').value = '';
  document.getElementById('inp_pat_cccd').value = '';
  document.getElementById('inp_pat_email').value = '';
  document.getElementById('inp_pat_bhyt').value = '';
  document.getElementById('inp_pat_job').value = '';
  document.getElementById('inp_exam_reason').value = '';
  document.getElementById('inp_exam_symptoms').value = '';
  document.getElementById('inp_exam_note').value = '';
  document.getElementById('inp_exam_allergy').value = '';

  document.getElementById('modalComprehensiveIntake').style.display = 'flex';
  setTimeout(() => document.getElementById('inp_pat_name').focus(), 60);
}

async function submitComprehensiveIntake(mode = 'queue') {
  const name = document.getElementById('inp_pat_name').value.trim();
  if (!name || name.length < 2) {
    alert('Họ và tên bắt buộc và phải chứa ít nhất 2 ký tự!');
    document.getElementById('inp_pat_name').focus();
    return;
  }

  const gender = document.querySelector('input[name="inp_pat_gender"]:checked')?.value || 'Nam';
  const phone = document.getElementById('inp_pat_phone').value.trim() || '';
  const dobVal = document.getElementById('inp_pat_dob').value || '1986-05-14';
  const birthYear = parseInt(dobVal.split('-')[0]) || 1986;
  const age = new Date().getFullYear() - birthYear;
  const ageStr = `${age} tuổi`;

  const cccd = document.getElementById('inp_pat_cccd').value.trim();
  const email = document.getElementById('inp_pat_email').value.trim();
  const blood = document.getElementById('inp_pat_blood').value;
  const bhyt = document.getElementById('inp_pat_bhyt').value.trim();
  const job = document.getElementById('inp_pat_job').value.trim();
  const ethnic = document.getElementById('inp_pat_ethnic').value;
  const country = document.getElementById('inp_pat_country').value;
  const city = document.getElementById('inp_pat_city').value;
  const ward = document.getElementById('inp_pat_ward').value;
  const address = document.getElementById('inp_pat_address').value;

  const relName = document.getElementById('inp_rel_name').value;
  const relPhone = document.getElementById('inp_rel_phone').value;
  const relRelation = document.getElementById('inp_rel_relation').value;
  const relDob = document.getElementById('inp_rel_dob').value;
  const relGender = document.getElementById('inp_rel_gender').value;
  const relAddress = document.getElementById('inp_rel_address').value;

  const fee = document.getElementById('inp_exam_fee').value || '150.000 ₫';
  const reason = document.getElementById('inp_exam_reason').value.trim() || 'Khám sức khỏe tổng quát';
  const symptoms = document.getElementById('inp_exam_symptoms').value.trim() || '';
  const allergy = document.getElementById('inp_exam_allergy').value.trim() || 'Không có';
  
  const bpSys = document.getElementById('inp_vit_bp_sys').value || '120';
  const bpDia = document.getElementById('inp_vit_bp_dia').value || '80';
  const bp = `${bpSys}/${bpDia}`;
  const hr = (document.getElementById('inp_vit_hr').value || '78') + ' bpm';
  const spo2 = (document.getElementById('inp_vit_spo2').value || '98') + ' %';
  const temp = (document.getElementById('inp_vit_temp').value || '36.8') + ' °C';
  const height = document.getElementById('inp_vit_height').value || '170';
  const weight = document.getElementById('inp_vit_weight').value || '65';
  const bmi = document.getElementById('inp_vit_bmi').value || '22.5 - Bình thường';

  const code = `BN-2026-0${nextPatientIdNum++}`;

  const payload = {
    id: code,
    name, gender, dob: dobVal, age, phone, cccd, email, blood_type: blood, insurance_code: bhyt,
    job, ethnic, country, city, ward, address,
    rel_name: relName, rel_phone: relPhone, rel_relation: relRelation, rel_dob: relDob,
    rel_gender: relGender, rel_address: relAddress,
    allergies: allergy,
    vitals: { bp, hr, spo2, temp, height, weight, bmi },
    status: 'waiting'
  };

  try {
    // 1. Lưu hồ sơ bệnh nhân vào SQLite
    const patRes = await fetch('/api/v1/patients/', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
    if (!patRes.ok) throw new Error(`HTTP ${patRes.status}`);
    const patResult = await patRes.json();
    const savedPatient = patResult.patient;

    // 2. Nếu là mode queue hoặc exam_now -> Thêm vào hàng đợi SQLite
    if (mode === 'queue' || mode === 'exam_now') {
      await fetch('/api/v1/queue/', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          patient_id: code,
          reason: reason,
          fee: fee,
          type: 'general'
        })
      });
    }

    closeModal('modalComprehensiveIntake');

    // Đồng bộ lại dữ liệu toàn hệ thống
    await DataManager.loadAllInitialData();

    if (mode === 'save_only') {
      showToast(`Đã lưu hồ sơ bệnh nhân ${name}.`);
    } else if (mode === 'queue') {
      switchDoctorView('queue_exam');
      showToast(`Đã lưu hồ sơ, thêm bệnh nhân ${name} vào hàng đợi.`);
    } else if (mode === 'exam_now') {
      showToast(`Đã chuyển vào ca khám: ${name}`);
      startExamPatient(code, name, `${ageStr} • ${gender}`, allergy, bp, hr, reason, symptoms, spo2, temp, fee);
    }
  } catch (err) {
    console.error('Lỗi tạo hồ sơ tiếp đón:', err);
    showToast('Không thể lưu bệnh nhân vào cơ sở dữ liệu.');
  }
}

function applyQueueFilters() {
  const q = (document.getElementById('queueSearchInput')?.value || '').toLowerCase().trim();
  const status = document.getElementById('queueFilterStatus')?.value || 'all';
  const intake = document.getElementById('queueFilterIntakeType')?.value || 'all';
  const allergy = document.getElementById('queueFilterAllergy')?.value || 'all';

  const rows = document.querySelectorAll('#queueTableBody tr');
  let visibleCount = 0;

  rows.forEach(r => {
    // Bỏ qua hàng thông báo trạng thái rỗng hoặc loading
    if (r.querySelector('td[colspan]')) return;

    const text = r.textContent.toLowerCase();
    const rStatus = r.getAttribute('data-status') || '';
    const rIntake = r.getAttribute('data-intake') || 'complete';
    const rAllergy = r.getAttribute('data-allergy') || 'no_allergy';

    const matchQ = !q || text.includes(q);
    const matchStatus = status === 'all' || rStatus === status ||
                        (status === 'in_progress' && rStatus === 'in_progress') ||
                        (status === 'completed' && rStatus === 'completed');
    const matchIntake = intake === 'all' || rIntake === intake;
    const matchAllergy = allergy === 'all' || rAllergy === allergy;

    if (matchQ && matchStatus && matchIntake && matchAllergy) {
      r.style.display = '';
      visibleCount++;
    } else {
      r.style.display = 'none';
    }
  });
}

function resetQueueFilters() {
  const qInput = document.getElementById('queueSearchInput');
  const sStatus = document.getElementById('queueFilterStatus');
  const sIntake = document.getElementById('queueFilterIntakeType');
  const sAllergy = document.getElementById('queueFilterAllergy');

  if (qInput) qInput.value = '';
  if (sStatus) sStatus.value = 'all';
  if (sIntake) sIntake.value = 'all';
  if (sAllergy) sAllergy.value = 'all';

  applyQueueFilters();
  showToast('Đã đặt lại toàn bộ bộ lọc hàng đợi.');
}
