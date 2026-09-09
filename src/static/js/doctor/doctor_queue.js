/**
 * Doctor Portal - Queue & Patient Intake Management
 */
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

      const matches = Object.values(patientDatabase).filter(p => 
        p.name.toLowerCase().includes(q) || 
        p.phone.includes(q) || 
        p.code.toLowerCase().includes(q)
      );

      if (matches.length === 0) {
        dropdown.innerHTML = `
          <div class="p-3 text-center text-on-surface-variant text-[11px]">
            <div>Không tìm thấy bệnh nhân nào khớp với "${escapeHtml(query)}"</div>
            <button type="button" onclick="routeToNewPatientIntake()" class="mt-1 text-primary font-bold hover:underline">
              + Tạo hồ sơ bệnh nhân mới tại Quản lý bệnh nhân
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
              <div class="font-bold text-on-surface text-xs">${p.name}</div>
              <div class="text-[10px] text-on-surface-variant">${p.age} • ${p.gender} • ${p.phone}</div>
            </div>
          </div>
          <div class="text-right">
            <span class="font-mono text-[10px] font-bold text-primary">${p.code}</span>
            <div class="text-[9px] text-outline">${p.city}</div>
          </div>
        </div>
      `).join('');
      dropdown.style.display = 'block';
    }

    function selectExistingPatient(code) {
      const p = patientDatabase[code];
      if (!p) return;

      selectedExistingPatientCode = code;
      document.getElementById('existingPatientResultsDropdown').style.display = 'none';
      document.getElementById('inp_search_existing_pat').value = p.name;
      
      const card = document.getElementById('selectedPatientCard');
      document.getElementById('selPatAvatar').textContent = p.name.charAt(0);
      document.getElementById('selPatName').textContent = p.name;
      document.getElementById('selPatMeta').textContent = `${p.code} • ${p.age} • ${p.gender} • ${p.phone} (${p.city})`;
      card.style.display = 'block';

      if (p.reason) document.getElementById('inp_enc_reason').value = p.reason;
      if (p.fee) document.getElementById('inp_enc_fee').value = p.fee;
    }

    function submitExistingPatientEncounter(startImmediately = false) {
      if (!selectedExistingPatientCode || !patientDatabase[selectedExistingPatientCode]) {
        alert('Vui lòng tìm kiếm và chọn một bệnh nhân từ danh sách!');
        document.getElementById('inp_search_existing_pat').focus();
        return;
      }

      const p = patientDatabase[selectedExistingPatientCode];
      const reason = document.getElementById('inp_enc_reason').value.trim() || p.reason || 'Khám tổng quát';
      const fee = document.getElementById('inp_enc_fee').value || p.fee || '150.000 ₫';

      // Add to queue table
      addPatientEncounterToQueue(p.code, p.name, p.age, p.gender, p.phone, p.allergy, p.bp, p.hr, reason, p.symptoms, p.spo2, p.temp, fee);
      closeModal('modalAddEncounterPrompt');

      if (startImmediately) {
        showToast(`🩺 Đang vào thẳng phòng khám với bệnh nhân: ${p.name}`);
        startExamPatient(p.code, p.name, `${p.age} • ${p.gender}`, p.allergy, p.bp, p.hr, reason, p.symptoms, p.spo2, p.temp, fee);
      } else {
        showToast(`✅ Đã thêm bệnh nhân ${p.name} vào Hàng Đợi khám hôm nay!`);
      }
    }

    function routeToNewPatientIntake() {
      closeModal('modalAddEncounterPrompt');
      switchDoctorView('patients');
      openComprehensiveIntakeModal('patients');
      showToast('📋 Đã chuyển sang Quản Lý Bệnh Nhân để tạo hồ sơ mới.');
    }

    // Quick Add Patient to Queue (1-click from Patient Management table)
    function quickAddPatientToQueue(code) {
      const p = patientDatabase[code];
      if (!p) return;

      addPatientEncounterToQueue(p.code, p.name, p.age, p.gender, p.phone, p.allergy, p.bp, p.hr, p.reason, p.symptoms, p.spo2, p.temp, p.fee);
      showToast(`➕ Đã thêm bệnh nhân ${p.name} vào Hàng Đợi phòng khám!`);
      switchDoctorView('queue_exam');
    }

    function addPatientEncounterToQueue(code, name, age, gender, phone, allergy, bp, hr, reason, symptoms, spo2, temp, fee) {
      const queueTbody = document.getElementById('queueTableBody');
      const rowCount = queueTbody.querySelectorAll('tr').length + 1;
      const stt = rowCount < 10 ? `0${rowCount}` : rowCount;

      const trQueue = document.createElement('tr');
      trQueue.className = 'hover:bg-surface-container-low transition-colors';
      trQueue.setAttribute('data-status', 'waiting');
      trQueue.setAttribute('data-type', 'general');
      trQueue.setAttribute('data-gender', gender);
      trQueue.innerHTML = `
        <td class="px-5 py-3 font-bold text-primary">#${stt}</td>
        <td class="px-5 py-3">
          <div class="font-bold text-on-surface text-sm">${name}</div>
          <div class="text-[11px] text-on-surface-variant">${age} • ${gender} • ${phone}</div>
        </td>
        <td class="px-5 py-3 font-mono font-semibold text-on-surface">${code}</td>
        <td class="px-5 py-3 text-on-surface-variant">${reason}</td>
        <td class="px-5 py-3 font-bold text-primary font-mono">${fee}</td>
        <td class="px-5 py-3">
          <span class="bg-primary-fixed text-primary text-[11px] font-bold px-2.5 py-1 rounded-full inline-block">
            Đang Chờ
          </span>
        </td>
        <td class="px-5 py-3 text-right">
          <div class="flex items-center justify-end gap-2">
            <button onclick="openPatientFullProfile('${code}')" class="text-on-surface-variant hover:text-primary p-1.5 rounded hover:bg-surface-container" title="Xem hồ sơ toàn diện">
              <span class="material-symbols-outlined text-base">visibility</span>
            </button>
            <button onclick="startExamPatient('${code}', '${name}', '${age} • ${gender}', '${allergy}', '${bp}', '${hr}', '${reason}', '${symptoms}', '${spo2}', '${temp}', '${fee}')" class="bg-primary text-on-primary hover:bg-primary-container px-3.5 py-1.5 rounded-lg text-xs font-bold transition-all flex items-center gap-1 shadow-xs">
              <span class="material-symbols-outlined text-xs" data-icon="stethoscope">stethoscope</span>
              Vào Khám
            </button>
          </div>
        </td>
      `;
      queueTbody.appendChild(trQueue);

      queueCount++;
      document.getElementById('kpiQueueCount').innerHTML = `${queueCount} <span class="text-xs text-on-surface-variant font-normal">BN</span>`;
    }

    // Open Comprehensive Modal from Queue Header (Stays on current view without tab redirect)
    function openComprehensiveIntakeFromQueue() {
      openComprehensiveIntakeModal('queue');
    }

    // Open Comprehensive Modal (Used for both Queue and Patient views)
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

    // Submit Comprehensive Intake Form (Supports 'save_only', 'queue', 'exam_now')
    function submitComprehensiveIntake(mode = 'queue') {
      const name = document.getElementById('inp_pat_name').value.trim();
      if (!name || name.length < 2) {
        alert('Họ và tên bắt buộc và phải chứa ít nhất 2 ký tự!');
        document.getElementById('inp_pat_name').focus();
        return;
      }

      const gender = document.querySelector('input[name="inp_pat_gender"]:checked')?.value || 'Nam';
      const phone = document.getElementById('inp_pat_phone').value.trim() || 'Chưa có SĐT';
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
      const symptoms = document.getElementById('inp_exam_symptoms').value.trim() || 'Triệu chứng khởi phát nhẹ';
      const allergy = document.getElementById('inp_exam_allergy').value.trim() || 'Không có';
      
      const bpSys = document.getElementById('inp_vit_bp_sys').value || '120';
      const bpDia = document.getElementById('inp_vit_bp_dia').value || '80';
      const bp = `${bpSys}/${bpDia}`;
      const hr = (document.getElementById('inp_vit_hr').value || '78') + ' bpm';
      const spo2 = (document.getElementById('inp_vit_spo2').value || '98') + ' %';
      const temp = (document.getElementById('inp_vit_temp').value || '36.8') + ' °C';
      const height = document.getElementById('inp_vit_height').value || '170';
      const weight = document.getElementById('inp_vit_weight').value || '65';
      const bmi = document.getElementById('inp_vit_bmi').value || '22.5 (Bình thường)';

      const code = `BN-2026-0${nextPatientIdNum++}`;

      // Save to client-side database
      patientDatabase[code] = {
        code, name, gender, dob: dobVal, age: ageStr, phone, cccd, email, blood, bhyt, job, ethnic, country, city, ward, address,
        relName, relPhone, relRelation, relDob, relGender, relAddress,
        fee, reason, symptoms, allergy, bp, hr, spo2, temp, height, weight, bmi
      };

      // 1. Always add to Patients Management Table
      const patTbody = document.getElementById('patientsViewTableBody');
      const trPat = document.createElement('tr');
      trPat.className = 'hover:bg-surface-container-low transition-colors';
      trPat.setAttribute('data-gender', gender);
      trPat.setAttribute('data-allergy', allergy !== 'Không có' ? 'yes' : 'no');
      trPat.innerHTML = `
        <td class="px-4 py-3 font-mono font-bold text-primary">${code}</td>
        <td class="px-4 py-3">
          <div class="font-bold text-on-surface text-sm">${name}</div>
          <div class="text-[10px] text-on-surface-variant font-mono">CCCD/BHYT: ${cccd || bhyt || 'Chưa cập nhật'}</div>
        </td>
        <td class="px-4 py-3 text-on-surface-variant font-medium">${ageStr} • ${gender}</td>
        <td class="px-4 py-3 text-on-surface-variant font-mono font-medium">${phone}</td>
        <td class="px-4 py-3">
          ${allergy !== 'Không có' ? `
            <span class="inline-flex items-center gap-1 text-[11px] font-bold text-error bg-error-container/30 px-2 py-0.5 rounded-md">
              <span class="material-symbols-outlined text-xs">warning</span>
              ${allergy}
            </span>
          ` : `<span class="text-[11px] text-on-surface-variant">Không có</span>`}
        </td>
        <td class="px-4 py-3 text-center">
          <button onclick="openPatientExamHistory('${code}')" class="inline-flex items-center gap-1.5 px-3 py-1.5 bg-primary-fixed/60 hover:bg-primary text-primary hover:text-on-primary rounded-lg text-xs font-bold transition-all shadow-2xs cursor-pointer group" title="Bấm để xem lịch sử khám, form bệnh án 19 trang, file ghi âm...">
            <span class="material-symbols-outlined text-sm group-hover:scale-110 transition-transform">history_edu</span>
            <span>1 lần khám</span>
            <span class="material-symbols-outlined text-xs">arrow_forward</span>
          </button>
        </td>
        <td class="px-4 py-3 text-right">
          <div class="flex items-center justify-end gap-1.5">
            <button onclick="openPatientFullProfile('${code}')" class="text-on-surface-variant hover:text-primary p-1.5 rounded-lg hover:bg-surface-container transition-colors" title="Xem hồ sơ toàn diện">
              <span class="material-symbols-outlined text-base">visibility</span>
            </button>
            <button onclick="quickAddPatientToQueue('${code}')" class="bg-surface-container hover:bg-primary hover:text-on-primary text-primary px-2.5 py-1 rounded-lg text-xs font-bold transition-colors flex items-center gap-1 shadow-2xs" title="Đưa vào hàng đợi khám hôm nay">
              <span class="material-symbols-outlined text-xs">add</span>
              <span>+ Khám</span>
            </button>
          </div>
        </td>
      `;
      patTbody.appendChild(trPat);

      closeModal('modalComprehensiveIntake');

      if (mode === 'save_only') {
        showToast(`💾 Đã lưu hồ sơ bệnh nhân ${name} vào Quản Lý Bệnh Nhân!`);
      } else if (mode === 'queue') {
        addPatientEncounterToQueue(code, name, ageStr, gender, phone, allergy, bp, hr, reason, symptoms, spo2, temp, fee);
        switchDoctorView('queue_exam');
        showToast(`➕ Đã lưu hồ sơ và thêm bệnh nhân ${name} vào Hàng Đợi khám!`);
      } else if (mode === 'exam_now') {
        addPatientEncounterToQueue(code, name, ageStr, gender, phone, allergy, bp, hr, reason, symptoms, spo2, temp, fee);
        showToast(`🩺 Đã chuyển thẳng vào ca khám: ${name}`);
        startExamPatient(code, name, `${ageStr} • ${gender}`, allergy, bp, hr, reason, symptoms, spo2, temp, fee);
      }
    }

    // Open Full Patient Profile Modal (Con Mắt 👁️)

function applyQueueFilters() {
  const q = (document.getElementById('queueSearchInput').value || '').toLowerCase().trim();
  const status = document.getElementById('queueFilterStatus').value;
  const type = document.getElementById('queueFilterType').value;
  const gender = document.getElementById('queueFilterGender').value;

  const rows = document.querySelectorAll('#queueTableBody tr');
  let visibleCount = 0;

  rows.forEach(r => {
    const text = r.textContent.toLowerCase();
    const rStatus = r.getAttribute('data-status') || '';
    const rType = r.getAttribute('data-type') || '';
    const rGender = r.getAttribute('data-gender') || '';

    const matchQ = !q || text.includes(q);
    const matchStatus = status === 'all' || rStatus === status;
    const matchType = type === 'all' || rType === type;
    const matchGender = gender === 'all' || rGender === gender;

    if (matchQ && matchStatus && matchType && matchGender) {
      r.style.display = '';
      visibleCount++;
    } else {
      r.style.display = 'none';
    }
  });

  const kpiEl = document.getElementById('kpiQueueCount');
  if (kpiEl && status === 'all') {
    kpiEl.innerHTML = `${visibleCount} <span class="text-xs text-on-surface-variant font-normal">BN</span>`;
  }
}

function resetQueueFilters() {
  const qInput = document.getElementById('queueSearchInput');
  const sStatus = document.getElementById('queueFilterStatus');
  const sType = document.getElementById('queueFilterType');
  const sGender = document.getElementById('queueFilterGender');

  if (qInput) qInput.value = '';
  if (sStatus) sStatus.value = 'all';
  if (sType) sType.value = 'all';
  if (sGender) sGender.value = 'all';

  applyQueueFilters();
  showToast('🔄 Đã đặt lại toàn bộ bộ lọc hàng đợi.');
}
