/**
 * Doctor Portal - Patient Directory & Medical Profile (Dynamic SQLite Sync)
 */

function renderPatientsTable(patients) {
  const tbody = document.getElementById('patientsViewTableBody');
  if (!tbody) return;

  if (!patients || patients.length === 0) {
    tbody.innerHTML = `
      <tr>
        <td colspan="7" class="px-4 py-8 text-center text-on-surface-variant text-xs">
          <span class="material-symbols-outlined text-2xl text-outline mb-1">person_off</span>
          <div>Không tìm thấy hồ sơ bệnh nhân nào.</div>
        </td>
      </tr>
    `;
    return;
  }

  tbody.innerHTML = patients.map(p => {
    const allergy = p.allergies || p.allergy || 'Không có';
    const hasAllergy = allergy !== 'Không có';
    const ageStr = `${p.age || 40} tuổi`;
    const vitals = p.vitals || {};
    const bp = vitals.bp || '120/80';
    const hr = vitals.hr || '78';
    const spo2 = vitals.spo2 || '98 %';
    const encountersCount = (p.encounters_count !== undefined && p.encounters_count !== null) ? Number(p.encounters_count) : 0;

    return `
      <tr class="hover:bg-surface-container-low transition-colors" data-gender="${p.gender}" data-allergy="${hasAllergy ? 'yes' : 'no'}">
        <td class="px-4 py-3 font-mono font-bold text-primary">${p.id}</td>
        <td class="px-4 py-3">
          <div class="font-bold text-on-surface text-sm flex items-center gap-1.5">
            <span>${escapeHtml(p.name)}</span>
            ${p.profile_status === 'walk_in_pending' ? `
              <span class="bg-amber-100 text-amber-800 text-[10px] font-bold px-1.5 py-0.2 rounded border border-amber-200 shrink-0" title="Hồ sơ tạo từ ca Khám Nhanh, cần bổ sung thông tin hành chính">
                Chờ bổ sung TT
              </span>
            ` : ''}
          </div>
          <div class="text-[10px] text-on-surface-variant font-mono">CCCD/BHYT: ${escapeHtml(p.cccd || p.insurance_code || 'Chưa cập nhật')}</div>
        </td>
        <td class="px-4 py-3 text-on-surface-variant font-medium">${ageStr} • ${p.gender}</td>
        <td class="px-4 py-3 text-on-surface-variant font-mono font-medium">${p.phone || 'Chưa có SĐT'}</td>
        <td class="px-4 py-3">
          ${hasAllergy ? `
            <span class="inline-flex items-center gap-1 text-[11px] font-bold text-error bg-error-container/30 px-2 py-0.5 rounded-md">
              <span class="material-symbols-outlined text-xs">warning</span>
              ${escapeHtml(allergy)}
            </span>
          ` : `<span class="text-[11px] text-on-surface-variant">Không có</span>`}
        </td>
        <td class="px-4 py-3 text-center">
          <button onclick="openPatientExamHistory('${p.id}')" class="inline-flex items-center gap-1.5 px-3 py-1.5 bg-primary-fixed/60 hover:bg-primary text-primary hover:text-on-primary rounded-lg text-xs font-bold transition-all shadow-2xs cursor-pointer group" title="Bấm để xem lịch sử khám, form bệnh án 19 trang, file ghi âm...">
            <span class="material-symbols-outlined text-sm group-hover:scale-110 transition-transform">history_edu</span>
            <span>${encountersCount} lần khám</span>
            <span class="material-symbols-outlined text-xs">arrow_forward</span>
          </button>
        </td>
        <td class="px-4 py-3 text-right">
          <div class="flex items-center justify-end gap-1.5">
            <button onclick="openPatientFullProfile('${p.id}')" class="text-on-surface-variant hover:text-primary p-1.5 rounded-lg hover:bg-surface-container transition-colors" title="Xem & chỉnh sửa hồ sơ toàn diện">
              <span class="material-symbols-outlined text-base">visibility</span>
            </button>
            <button onclick="quickAddPatientToQueue('${p.id}')" class="bg-surface-container hover:bg-primary hover:text-on-primary text-primary px-2.5 py-1 rounded-lg text-xs font-bold transition-colors flex items-center gap-1 shadow-2xs" title="Đưa vào hàng đợi khám hôm nay">
              <span class="material-symbols-outlined text-xs">add</span>
              <span>+ Khám</span>
            </button>
          </div>
        </td>
      </tr>
    `;
  }).join('');
}
window.renderPatientsTable = renderPatientsTable;

async function openPatientFullProfile(code) {
  currentActiveProfileCode = code;

  let p = patientDatabase[code];
  // Nếu chưa có trong cache, fetch từ server
  if (!p) {
    try {
      const res = await fetch(`/api/v1/patients/${code}`);
      if (res.ok) {
        const data = await res.json();
        p = data;
      }
    } catch (e) {}
  }

  p = p || { code: code, name: 'Bệnh Nhân', gender: 'Nam' };

  document.getElementById('prof_badge_code').textContent = p.code || code;
  document.getElementById('prof_pat_name').value = p.name || '';
  document.getElementById('prof_pat_gender').value = p.gender || 'Nam';
  document.getElementById('prof_pat_phone').value = p.phone || '';
  document.getElementById('prof_pat_dob').value = p.dob || '1986-05-14';
  document.getElementById('prof_pat_cccd').value = p.cccd || '';
  document.getElementById('prof_pat_email').value = p.email || '';
  document.getElementById('prof_pat_blood').value = p.blood || p.blood_type || 'O+';
  document.getElementById('prof_pat_bhyt').value = p.bhyt || p.insurance_code || '';
  document.getElementById('prof_pat_job').value = p.job || '';
  document.getElementById('prof_pat_ethnic').value = p.ethnic || 'Kinh';
  document.getElementById('prof_pat_country').value = p.country || 'Việt Nam';
  document.getElementById('prof_pat_city').value = p.city || 'Hà Nội';
  document.getElementById('prof_pat_ward').value = p.ward || '';
  document.getElementById('prof_pat_address').value = p.address || '';

  document.getElementById('prof_rel_name').value = p.relName || p.rel_name || '';
  document.getElementById('prof_rel_phone').value = p.relPhone || p.rel_phone || '';
  document.getElementById('prof_rel_relation').value = p.relRelation || p.rel_relation || 'Vợ/Chồng';
  document.getElementById('prof_rel_dob').value = p.relDob || p.rel_dob || '';
  document.getElementById('prof_rel_gender').value = p.relGender || p.rel_gender || 'Nữ';
  document.getElementById('prof_rel_address').value = p.relAddress || p.rel_address || '';

  document.getElementById('prof_exam_fee').value = p.fee || '150.000 ₫';
  document.getElementById('prof_exam_reason').value = p.reason || 'Khám sức khỏe tổng quát';
  document.getElementById('prof_exam_symptoms').value = p.symptoms || '';
  document.getElementById('prof_exam_allergy').value = p.allergy || p.allergies || 'Không có';
  document.getElementById('prof_vit_bp').value = p.bp || '120/80';
  document.getElementById('prof_vit_hr').value = p.hr || '78 bpm';
  document.getElementById('prof_vit_spo2').value = p.spo2 || '98 %';
  document.getElementById('prof_vit_temp').value = p.temp || '36.8 °C';
  document.getElementById('prof_vit_height').value = p.height || '170';
  document.getElementById('prof_vit_weight').value = p.weight || '65';

  document.getElementById('modalPatientFullProfile').style.display = 'flex';
}

async function savePatientProfileChanges() {
  const code = currentActiveProfileCode;
  if (!code) return;

  const payload = {
    id: code,
    name: document.getElementById('prof_pat_name').value.trim(),
    gender: document.getElementById('prof_pat_gender').value.trim(),
    phone: document.getElementById('prof_pat_phone').value.trim(),
    dob: document.getElementById('prof_pat_dob').value,
    cccd: document.getElementById('prof_pat_cccd').value.trim(),
    email: document.getElementById('prof_pat_email').value.trim(),
    blood_type: document.getElementById('prof_pat_blood').value,
    insurance_code: document.getElementById('prof_pat_bhyt').value.trim(),
    job: document.getElementById('prof_pat_job').value.trim(),
    city: document.getElementById('prof_pat_city').value,
    ward: document.getElementById('prof_pat_ward').value,
    address: document.getElementById('prof_pat_address').value,
    rel_name: document.getElementById('prof_rel_name').value.trim(),
    rel_phone: document.getElementById('prof_rel_phone').value.trim(),
    rel_relation: document.getElementById('prof_rel_relation').value,
    rel_dob: document.getElementById('prof_rel_dob').value,
    rel_gender: document.getElementById('prof_rel_gender').value,
    rel_address: document.getElementById('prof_rel_address').value,
    allergies: document.getElementById('prof_exam_allergy').value.trim()
  };

  try {
    const res = await fetch(`/api/v1/patients/${code}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);

    // Cập nhật lại danh sách bệnh nhân
    const updatedList = await DataManager.fetchPatients();
    renderPatientsTable(updatedList);

    closeModal('modalPatientFullProfile');
    showToast(`Đã lưu thay đổi hồ sơ bệnh nhân ${payload.name}.`);
  } catch (err) {
    console.error('Lỗi cập nhật hồ sơ bệnh nhân:', err);
    showToast('Lỗi khi lưu cập nhật vào cơ sở dữ liệu.');
  }
}

function startExamFromProfile() {
  const code = currentActiveProfileCode;
  const p = patientDatabase[code];
  closeModal('modalPatientFullProfile');

  if (p) {
    startExamPatient(p.code, p.name, `${p.age || '40 tuổi'} • ${p.gender}`, p.allergy, p.bp, p.hr, p.reason, p.symptoms, p.spo2, p.temp, p.fee);
  }
}

function applyPatientFilters() {
  const q = (document.getElementById('patientFilterInput').value || '').toLowerCase().trim();
  const allergy = document.getElementById('patFilterAllergy').value;
  const gender = document.getElementById('patFilterGender').value;

  const rows = document.querySelectorAll('#patientsViewTableBody tr');
  rows.forEach(r => {
    const text = r.textContent.toLowerCase();
    const rGender = r.getAttribute('data-gender') || '';
    const rAllergy = r.getAttribute('data-allergy') || '';

    const matchQ = !q || text.includes(q);
    const matchGender = gender === 'all' || rGender === gender;
    let matchAllergy = true;
    if (allergy === 'allergy') matchAllergy = rAllergy === 'yes';
    if (allergy === 'no_allergy') matchAllergy = rAllergy === 'no';

    r.style.display = (matchQ && matchGender && matchAllergy) ? '' : 'none';
  });
}
