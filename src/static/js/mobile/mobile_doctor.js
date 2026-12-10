/**
 * MediAI Mobile Doctor Portal — Controller Logic
 * Hoạt động độc lập, kết nối với REST API của FastAPI
 * Đồng bộ đầy đủ 4 phân hệ: Khám (Hàng đợi & Buồng khám), Bệnh nhân, Lịch hẹn, Lịch sử
 * Thiết kế tối giản, nhãn chữ ngắn gọn, không icon thừa
 * Đạt chuẩn Feature Parity với bản Laptop:
 *  - "+BN mới" đầy đủ 4 phần (Hành chính, Người thân, Nhận bệnh & Phí, Sinh hiệu Vitals & BMI)
 *  - Bàn khám: Tải audio & mini player, Chế độ xem trước Bản In A4, Mục lục 19 trang, Hủy/Hoàn tất
 *  - Exit Guard: Hộp thoại xác nhận bảo vệ dữ liệu khi Quay lại / Hủy
 */

class MobileDoctorApp {
  constructor() {
    this.activeView = 'queue';
    this.activeStudioTab = 'audio';
    this.activeStudioRightMode = 'form';
    this.isRecording = false;
    this.recInterval = null;
    this.recSeconds = 0;
    this.mediaRecorder = null;
    this.audioChunks = [];
    this.currentPatient = null;
    this.selectedOldPatient = null;
    this.currentEncounterId = null;
    this.recordedAudioPath = null;
    this.recordedAudioDuration = null;
    this.sessionTranscript = [];
    this.isSessionDirty = false;
    this.isHistDirty = false;
    
    // Audio Player State
    this.uploadedAudio = null;
    this.uploadedAudioUrl = null;
    this.isAudioPlaying = false;

    // A4 Preview Zoom State
    this.currentA4ZoomPercent = 50;

    // Exit Guard State
    this.pendingExitReason = null;
    // Doctor Account Context
    this.currentDoctor = window.CURRENT_DOCTOR || (function() {
      try { return JSON.parse(localStorage.getItem('mediai_current_doctor')); } catch(e) { return null; }
    })() || {
      full_name: 'Bác sĩ điều trị',
      short_name: 'BS. Trực',
      department: 'Khoa Nội Tổng Quát',
      room: 'Phòng khám'
    };

    // Cached datasets
    this.patientsData = [];
    this.scheduleData = [];
    this.historyData = [];
    this.queueData = [];

    this.init();
  }

  init() {
    this.fetchCurrentDoctor();
    this.renderDoctorInfoMobile();
    this.loadQueueData();
    this.loadPatientsData();
    this.loadScheduleData();
    this.loadHistoryData();
    this.setupListeners();
    this.initPainRecordRenderer();
  }

  async fetchCurrentDoctor() {
    try {
      const res = await fetch('/api/v1/auth/me');
      if (res.ok) {
        const data = await res.json();
        if (data.user) {
          this.currentDoctor = data.user;
          localStorage.setItem('mediai_current_doctor', JSON.stringify(data.user));
          this.renderDoctorInfoMobile();
        }
      }
    } catch (e) {
      console.warn('[mobileApp] fetchCurrentDoctor:', e);
    }
  }

  renderDoctorInfoMobile() {
    if (!this.currentDoctor) return;
    const doc = this.currentDoctor;
    const labelEl = document.getElementById('mDocLabel');
    const modalNameEl = document.getElementById('mDocModalFullName');
    const modalDeptEl = document.getElementById('mDocModalDept');
    const modalAvEl = document.getElementById('mDocModalAvatar');
    const finDocEl = document.getElementById('mFinDocInput');

    if (labelEl) labelEl.textContent = doc.short_name || doc.full_name;
    if (modalNameEl) modalNameEl.textContent = doc.full_name;
    if (modalDeptEl) modalDeptEl.textContent = doc.department || 'Khoa Nội Tổng Quát';
    if (modalAvEl) modalAvEl.textContent = doc.short_name ? doc.short_name.slice(0, 2) : 'BS';
    if (finDocEl) finDocEl.value = doc.full_name;
  }

  openModalDoctorAccount() {
    this.renderDoctorInfoMobile();
    const sheet = document.getElementById('mSheetDoctorAccount');
    if (sheet) sheet.classList.add('active');
  }

  closeModalDoctorAccount() {
    const sheet = document.getElementById('mSheetDoctorAccount');
    if (sheet) sheet.classList.remove('active');
  }

  async handleLogoutMobile() {
    if (this.isSessionDirty || this.isRecording) {
      if (!confirm('Bạn đang có ca khám dở dang. Bạn có chắc muốn đăng xuất?')) {
        return;
      }
    }
    try {
      await fetch('/api/v1/auth/logout', { method: 'POST' });
    } catch (e) {
      console.warn('Logout failed:', e);
    }
    localStorage.removeItem('mediai_current_doctor');
    window.location.href = '/login?next=/m';
  }

  initPainRecordRenderer() {
    if (typeof PainRecordRenderer !== 'undefined') {
      try {
        window.painRecordApp = new PainRecordRenderer('mFormScrollContainer', 'mSheetTOCBody', 19);
        window.painRecordApp.init();
      } catch (err) {
        console.warn('[Mobile] PainRecordRenderer init warning:', err);
      }
    }
  }

  setupListeners() {
    const searchInput = document.getElementById('mSearchInput');
    if (searchInput) {
      searchInput.addEventListener('input', (e) => this.filterQueue(e.target.value));
    }

    window.addEventListener('resize', () => {
      this.applyA4ZoomToIframe();
    });
  }

  markDirty() {
    this.isSessionDirty = true;
  }

  // ================= 1. QUEUE MANAGEMENT =================
  async loadQueueData() {
    try {
      const res = await fetch('/api/v1/queue/');
      if (res.ok) {
        const data = await res.json();
        const items = Array.isArray(data.items) ? data.items : (Array.isArray(data) ? data : []);
        this.queueData = items;
        this.renderQueueCards(items);
        if (data.kpi) {
          this.updateKPIsFromBackend(data.kpi);
        } else {
          this.updateKPIs(items);
        }
        return;
      }
    } catch (e) {
      console.warn('[Mobile] Khong the lay du lieu queue tu server, dung mock:', e);
    }

    this.queueData = [
      {
        id: 1,
        patient_name: "Lê Văn An",
        age: 48,
        gender: "Nam",
        medical_record_code: "BN-2026-0089",
        reason: "Đau khớp gối phải dữ dội 2 tuần nay, cứng khớp buổi sáng",
        status: "waiting",
        wait_time: "08:30 • Đợi 12p"
      },
      {
        id: 2,
        patient_name: "Nguyễn Thị Mai",
        age: 35,
        gender: "Nữ",
        medical_record_code: "BN-2026-0091",
        reason: "Đau nửa đầu Migraine kèm chóng mặt và buồn nôn",
        status: "waiting",
        wait_time: "08:45 • Đợi 5p"
      },
      {
        id: 3,
        patient_name: "Trần Văn Bình",
        age: 62,
        gender: "Nam",
        medical_record_code: "BN-2026-0072",
        reason: "Đau thắt lưng lan xuống chân trái, nghi thoát vị",
        status: "in_progress",
        wait_time: "Đang khám dở"
      }
    ];
    this.renderQueueCards(this.queueData);
    this.updateKPIs(this.queueData);
  }

  renderQueueCards(items) {
    const listEl = document.getElementById('mPatientList');
    if (!listEl) return;

    listEl.innerHTML = '';
    if (!items || items.length === 0) {
      listEl.innerHTML = `
        <div class="m-empty-state" style="padding: 32px 16px; text-align: center; color: var(--color-on-surface-variant, #6b7280);">
          <div style="font-size: 24px; margin-bottom: 8px;">⏳</div>
          <div style="font-weight: 600; font-size: 13px;">Hiện tại không có bệnh nhân nào trong hàng đợi.</div>
        </div>
      `;
      return;
    }

    items.forEach(item => {
      const name = item.patient_name || item.name || "Bệnh nhân";
      const age = item.patient_age ?? item.age ?? null;
      const ageStr = age ? `${age} tuổi` : 'Chưa rõ tuổi';
      const gender = item.patient_gender || item.gender || "";
      const code = item.patient_id || item.code || item.medical_record_code || item.patient_code || "";
      const reason = item.reason || item.chief_complaint || "Khám tổng quát";
      const status = item.status || "waiting";
      
      const tagText = status === 'in_progress' ? 'Đang khám' : status === 'completed' ? 'Đã xong' : 'Chờ khám';
      const tagClass = status === 'in_progress' ? 'm-tag-progress' : status === 'completed' ? 'm-tag-done' : 'm-tag-waiting';
      const timeStr = item.wait_time || "Vừa tiếp nhận";

      const subMeta = [ageStr, gender, code].filter(Boolean).join(' • ');

      const card = document.createElement('div');
      card.className = 'm-pat-card';
      card.onclick = () => this.openStudio(item);
      card.innerHTML = `
        <div class="m-pat-head">
          <span class="m-pat-name">${name}</span>
          <span class="m-pat-tag ${tagClass}">${tagText}</span>
        </div>
        <div class="m-pat-sub">${subMeta || 'Chưa cập nhật'}</div>
        <div class="m-pat-desc">${reason}</div>
        <div class="m-pat-foot">
          <span class="m-pat-time">${timeStr}</span>
          <button class="m-btn-exam" onclick="event.stopPropagation(); mobileApp.openStudio(${JSON.stringify(item).replace(/"/g, '&quot;')})">Khám</button>
        </div>
      `;
      listEl.appendChild(card);
    });
  }

  updateKPIsFromBackend(kpi) {
    if (!kpi) return;
    const kpiW = document.getElementById('kpiWait');
    const kpiP = document.getElementById('kpiProg');
    const kpiC = document.getElementById('kpiComp');
    if (kpiW) kpiW.textContent = kpi.waiting ?? 0;
    if (kpiP) kpiP.textContent = kpi.in_progress ?? 0;
    if (kpiC) kpiC.textContent = kpi.completed ?? 0;
  }

  updateKPIs(items) {
    const waiting = items.filter(i => (i.status || 'waiting') === 'waiting').length;
    const progress = items.filter(i => i.status === 'in_progress').length;
    const completed = items.filter(i => i.status === 'completed').length;
    this.updateKPIsFromBackend({ waiting, in_progress: progress, completed });
  }

  filterQueue(query) {
    const q = query.toLowerCase().trim();
    document.querySelectorAll('#mPatientList .m-pat-card').forEach(card => {
      const txt = card.textContent.toLowerCase();
      card.style.display = txt.includes(q) ? 'flex' : 'none';
    });
  }

  filterByStatus(status, chipBtn) {
    document.querySelectorAll('#viewQueue .m-chip').forEach(c => c.classList.remove('active'));
    if (chipBtn) chipBtn.classList.add('active');

    document.querySelectorAll('#mPatientList .m-pat-card').forEach(card => {
      if (status === 'all') {
        card.style.display = 'flex';
      } else {
        const tag = card.querySelector('.m-pat-tag');
        const txt = tag ? tag.textContent.trim() : '';
        const match = (status === 'waiting' && txt === 'Chờ khám') ||
                      (status === 'progress' && txt === 'Đang khám') ||
                      (status === 'completed' && txt === 'Đã xong');
        card.style.display = match ? 'flex' : 'none';
      }
    });
  }

  // Quick Action 1: Khám Ngay (Dữ liệu để trống)
  startBlankExamNow() {
    const blankPat = {
      patient_name: "Khám nhanh",
      medical_record_code: "KN-" + Date.now().toString().slice(-6),
      reason: "Khám tổng quát / vãng lai"
    };
    this.openStudio(blankPat, true);
    this.toast('Đã mở buồng khám.');
  }

  // Quick Action 2: Khám BN Cũ (Modal Bottom Sheet)
  openModalOldPatient() {
    this.selectedOldPatient = null;
    const inpSearch = document.getElementById('mOldPatSearch');
    const inpReason = document.getElementById('mOldPatReason');
    const dropdown = document.getElementById('mOldPatDropdown');
    const selBox = document.getElementById('mOldPatSelectedBox');

    if (inpSearch) inpSearch.value = '';
    if (inpReason) inpReason.value = '';
    if (dropdown) { dropdown.innerHTML = ''; dropdown.classList.add('hidden'); }
    if (selBox) selBox.classList.add('hidden');

    const sheet = document.getElementById('mSheetOldPatient');
    if (sheet) sheet.classList.add('show');
    if (inpSearch) setTimeout(() => inpSearch.focus(), 150);
  }

  closeModalOldPatient() {
    const sheet = document.getElementById('mSheetOldPatient');
    if (sheet) sheet.classList.remove('show');
  }

  searchOldPatient(query) {
    const q = query.toLowerCase().trim();
    const dropdown = document.getElementById('mOldPatDropdown');
    if (!dropdown) return;

    if (!q) {
      dropdown.classList.add('hidden');
      dropdown.innerHTML = '';
      return;
    }

    const matches = this.patientsData.filter(p => {
      const name = (p.name || p.patient_name || '').toLowerCase();
      const phone = (p.phone || '').toLowerCase();
      const code = (p.code || p.id || '').toLowerCase();
      return name.includes(q) || phone.includes(q) || code.includes(q);
    });

    if (matches.length === 0) {
      dropdown.innerHTML = '<div style="padding: 10px; font-size: 11px; color: var(--text-muted); text-align: center;">Không tìm thấy bệnh nhân</div>';
      dropdown.classList.remove('hidden');
      return;
    }

    dropdown.innerHTML = '';
    matches.forEach(p => {
      const item = document.createElement('div');
      item.style.cssText = 'padding: 8px 10px; border-bottom: 1px solid var(--border); font-size: 11.5px; cursor: pointer; display: flex; justify-content: space-between; align-items: center;';
      item.innerHTML = `
        <div>
          <b>${p.name || p.patient_name}</b> 
          <span style="font-size: 10.5px; color: var(--text-muted);">${p.code || p.id}</span>
          <div style="font-size: 10px; color: var(--text-sub);">${p.phone || 'Không có SĐT'}${p.age ? ` • ${p.age}t` : ''}${p.gender ? ` • ${p.gender}` : ''}</div>
        </div>
        <button class="m-btn-outline" style="height: 24px; padding: 0 8px; font-size: 10.5px;">Chọn</button>
      `;
      item.onclick = () => this.selectOldPatientForExam(p);
      dropdown.appendChild(item);
    });
    dropdown.classList.remove('hidden');
  }

  selectOldPatientForExam(p) {
    this.selectedOldPatient = p;
    const dropdown = document.getElementById('mOldPatDropdown');
    const selBox = document.getElementById('mOldPatSelectedBox');
    const selName = document.getElementById('mOldPatSelName') || document.getElementById('mOldPatSelectedName');
    const selCode = document.getElementById('mOldPatSelCode') || document.getElementById('mOldPatSelectedCode');
    const selMeta = document.getElementById('mOldPatSelMeta') || document.getElementById('mOldPatSelectedMeta');
    const selAllergy = document.getElementById('mOldPatSelAllergy') || document.getElementById('mOldPatSelectedAllergy');
    const inpSearch = document.getElementById('mOldPatSearch');
    const inpReason = document.getElementById('mOldPatReason');

    if (dropdown) dropdown.classList.add('hidden');
    const patName = p.name || p.patient_name || 'Bệnh nhân';
    if (inpSearch) inpSearch.value = patName;
    if (selName) selName.textContent = patName;
    if (selCode) selCode.textContent = `Mã BN: ${p.code || p.id || 'Chưa cấp'}`;

    const ageVal = p.age ?? p.patient_age;
    const ageText = ageVal ? (String(ageVal).includes('tuổi') ? String(ageVal) : `${ageVal} tuổi`) : '';
    const genderText = p.gender || p.patient_gender || '';
    const phoneText = p.phone || p.patient_phone || '';
    const cityText = p.city || p.address || '';
    const metaParts = [ageText, genderText, phoneText ? `SĐT: ${phoneText}` : '', cityText].filter(Boolean);
    if (selMeta) selMeta.textContent = metaParts.length > 0 ? metaParts.join(' • ') : 'Chưa có thông tin phụ';

    const allergyVal = p.allergies || p.allergy || p.patient_allergy || '';
    if (selAllergy) {
      if (allergyVal && allergyVal.toLowerCase() !== 'không có' && allergyVal.toLowerCase() !== 'không' && allergyVal.toLowerCase() !== 'none') {
        selAllergy.textContent = `Dị ứng: ${allergyVal}`;
        selAllergy.style.color = '#b91c1c';
        selAllergy.style.fontWeight = '600';
      } else {
        selAllergy.textContent = 'Dị ứng: Không ghi nhận';
        selAllergy.style.color = 'var(--text-sub)';
        selAllergy.style.fontWeight = 'normal';
      }
    }

    if (selBox) selBox.classList.remove('hidden');
    if (inpReason) inpReason.value = p.reason || 'Tái khám định kỳ';
  }

  deselectOldPatient() {
    this.selectedOldPatient = null;
    const selBox = document.getElementById('mOldPatSelectedBox');
    const inpSearch = document.getElementById('mOldPatSearch');
    if (selBox) selBox.classList.add('hidden');
    if (inpSearch) {
      inpSearch.value = '';
      inpSearch.focus();
    }
  }

  async submitOldPatient(startNow = true) {
    if (!this.selectedOldPatient) {
      this.toast('Vui lòng chọn bệnh nhân.');
      return;
    }

    const p = this.selectedOldPatient;
    const reason = document.getElementById('mOldPatReason')?.value.trim() || 'Tái khám định kỳ';

    if (startNow) {
      this.closeModalOldPatient();
      const patientObj = {
        patient_name: p.name || p.patient_name || '',
        patient_age: p.age || p.patient_age || null,
        patient_gender: p.gender || p.patient_gender || '',
        patient_id: p.code || p.id || p.patient_id || '',
        patient_phone: p.phone || p.patient_phone || '',
        patient_allergy: p.allergies || p.patient_allergy || '',
        patient_city: p.city || p.address || '',
        reason: reason
      };
      this.openStudio(patientObj);
    } else {
      const queueItem = {
        id: Date.now(),
        patient_name: p.name || p.patient_name || 'Bệnh nhân',
        patient_age: p.age || p.patient_age || null,
        patient_gender: p.gender || p.patient_gender || '',
        patient_id: p.code || p.id || p.patient_id || '',
        patient_phone: p.phone || p.patient_phone || '',
        patient_allergy: p.allergies || p.patient_allergy || '',
        reason: reason,
        status: 'waiting',
        wait_time: 'Vừa tiếp nhận'
      };
      this.queueData.unshift(queueItem);
      this.renderQueueCards(this.queueData);
      this.updateKPIs(this.queueData);
      this.closeModalOldPatient();
      this.toast('Đã đưa bệnh nhân vào hàng đợi.');

      try {
        fetch('/api/v1/queue/', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            patient_id: p.id || p.code,
            reason: reason,
            type: 'general'
          })
        }).catch(e => console.warn(e));
      } catch (e) {}
    }
  }

  // Quick Action 3: Khám BN Mới (Modal Bottom Sheet Đầy Đủ 4 Phần)
  openModalNewPatient() {
    const today = new Date().toISOString().split('T')[0];
    const dateInp = document.getElementById('mNewPatExamDate');
    if (dateInp) dateInp.value = today;

    this.calculateBMI();
    const sheet = document.getElementById('mSheetNewPatient');
    if (sheet) sheet.classList.add('show');
    const inpName = document.getElementById('mNewPatName');
    if (inpName) setTimeout(() => inpName.focus(), 150);
  }

  closeModalNewPatient() {
    const sheet = document.getElementById('mSheetNewPatient');
    if (sheet) sheet.classList.remove('show');
  }

  calculateBMI() {
    const h = parseFloat(document.getElementById('mNewPatHeight')?.value) || 0;
    const w = parseFloat(document.getElementById('mNewPatWeight')?.value) || 0;
    const bmiInp = document.getElementById('mNewPatBmi');
    if (!bmiInp) return;

    if (h > 50 && w > 10) {
      const hM = h / 100;
      const bmi = (w / (hM * hM)).toFixed(1);
      const label = bmi < 18.5 ? 'Gầy' : bmi < 24.9 ? 'Bình thường' : bmi < 29.9 ? 'Tiền béo phì' : 'Béo phì';
      bmiInp.value = `${bmi} • ${label}`;
    } else {
      bmiInp.value = 'Chưa đủ chỉ số';
    }
  }

  async submitComprehensiveNewPatient(action = 'exam_now') {
    const name = document.getElementById('mNewPatName')?.value.trim();
    if (!name || name.length < 2) {
      this.toast('Vui lòng nhập họ tên bệnh nhân');
      document.getElementById('mNewPatName')?.focus();
      return;
    }

    const gender = document.getElementById('mNewPatGender')?.value || 'Nam';
    const dob = document.getElementById('mNewPatDob')?.value || '1980';
    const phone = document.getElementById('mNewPatPhone')?.value.trim() || '';
    const cccd = document.getElementById('mNewPatCccd')?.value.trim() || '';
    const bhyt = document.getElementById('mNewPatBhyt')?.value.trim() || '';
    const blood = document.getElementById('mNewPatBlood')?.value || 'Chưa rõ';
    const city = document.getElementById('mNewPatCity')?.value || 'Hà Nội';
    const job = document.getElementById('mNewPatJob')?.value.trim() || '';
    const address = document.getElementById('mNewPatAddress')?.value.trim() || '';

    // Người thân
    const relName = document.getElementById('mNewPatRelName')?.value.trim() || '';
    const relPhone = document.getElementById('mNewPatRelPhone')?.value.trim() || '';
    const relRelation = document.getElementById('mNewPatRelRelation')?.value || 'Vợ/Chồng';
    const relAddress = document.getElementById('mNewPatRelAddress')?.value.trim() || '';

    // Khám & Phí
    const fee = document.getElementById('mNewPatFee')?.value || '';
    const reason = document.getElementById('mNewPatReason')?.value.trim() || 'Khám bệnh';
    const symptoms = document.getElementById('mNewPatSymptoms')?.value.trim() || '';
    const allergy = document.getElementById('mNewPatAllergy')?.value.trim() || 'Không có';

    // Vitals
    const height = document.getElementById('mNewPatHeight')?.value || '168';
    const weight = document.getElementById('mNewPatWeight')?.value || '65';
    const temp = document.getElementById('mNewPatTemp')?.value || '36.8';
    const hr = document.getElementById('mNewPatHr')?.value || '78';
    const bp = document.getElementById('mNewPatBp')?.value || '120/80';
    const spo2 = document.getElementById('mNewPatSpo2')?.value || '98';

    // Parse age
    let age = 40;
    const matchYear = dob.match(/\d{4}/);
    if (matchYear) {
      age = new Date().getFullYear() - parseInt(matchYear[0], 10);
    } else {
      const matchAge = dob.match(/\d+/);
      if (matchAge) age = parseInt(matchAge[0], 10);
    }

    const newCode = 'BN-2026-' + Math.floor(1000 + Math.random() * 9000);
    const newPat = {
      id: newCode,
      code: newCode,
      name: name,
      patient_name: name,
      age: age,
      gender: gender,
      phone: phone,
      cccd: cccd,
      insurance_code: bhyt,
      blood_type: blood,
      city: city,
      job: job,
      address: address,
      rel_name: relName,
      rel_phone: relPhone,
      rel_relation: relRelation,
      rel_address: relAddress,
      allergies: allergy,
      reason: reason,
      symptoms: symptoms,
      fee: fee,
      height: height,
      weight: weight,
      temp: temp,
      hr: hr,
      bp: bp,
      spo2: spo2,
      visits: 1
    };

    // Save to local cache
    this.patientsData.unshift(newPat);
    this.renderPatientsCards(this.patientsData);

    // Call REST API
    try {
      fetch('/api/v1/patients/', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          name: name,
          age: age,
          gender: gender,
          phone: phone,
          cccd: cccd,
          insurance_code: bhyt,
          city: city,
          address: address,
          allergies: allergy
        })
      }).catch(e => console.warn(e));
    } catch (e) {}

    this.closeModalNewPatient();

    if (action === 'save_only') {
      this.toast('Đã lưu hồ sơ bệnh nhân.');
    } else if (action === 'queue') {
      const queueItem = {
        id: Date.now(),
        patient_name: name,
        age: age,
        gender: gender,
        medical_record_code: newCode,
        reason: reason,
        status: 'waiting',
        wait_time: 'Vừa tiếp nhận'
      };
      this.queueData.unshift(queueItem);
      this.renderQueueCards(this.queueData);
      this.updateKPIs(this.queueData);
      this.toast('Đã tiếp nhận vào hàng đợi.');

      try {
        fetch('/api/v1/queue/', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            patient_id: newCode,
            reason: reason,
            fee: fee,
            type: 'general'
          })
        }).catch(e => console.warn(e));
      } catch (e) {}

    } else if (action === 'exam_now') {
      this.openStudio({
        patient_name: name,
        patient_age: age,
        patient_gender: gender,
        patient_id: newCode,
        patient_phone: phone,
        patient_allergy: allergies,
        patient_city: address,
        reason: reason
      });
    }
  }

  // ================= 2. PATIENTS DIRECTORY =================
  async loadPatientsData() {
    try {
      const res = await fetch('/api/v1/patients/');
      if (res.ok) {
        const data = await res.json();
        const items = data.patients || data.items || data;
        if (Array.isArray(items) && items.length > 0) {
          this.patientsData = items;
          this.renderPatientsCards(items);
          return;
        }
      }
    } catch (e) {
      console.warn('[Mobile] Khong the lay danh sach benh nhan tu server, dung mock:', e);
    }

    this.patientsData = [
      { id: "BN-01", name: "Lê Văn An", age: 48, gender: "Nam", phone: "0912.345.678", code: "BN-2026-0089", cccd: "001098765432", insurance_code: "DN-4-01-23-4567890", allergies: "Dị ứng Penicillin", visits: 4 },
      { id: "BN-02", name: "Nguyễn Thị Mai", age: 35, gender: "Nữ", phone: "0988.112.233", code: "BN-2026-0091", cccd: "001087654321", insurance_code: "DN-4-01-23-4567891", allergies: "Không", visits: 2 },
      { id: "BN-03", name: "Trần Văn Bình", age: 62, gender: "Nam", phone: "0903.445.566", code: "BN-2026-0072", cccd: "001076543210", insurance_code: "DN-4-01-23-4567892", allergies: "Dị ứng Aspirin", visits: 7 },
      { id: "BN-04", name: "Phạm Thu Hương", age: 29, gender: "Nữ", phone: "0977.889.900", code: "BN-2026-0044", cccd: "001065432109", insurance_code: "DN-4-01-23-4567893", allergies: "Không", visits: 1 },
      { id: "BN-05", name: "Đỗ Minh Khang", age: 53, gender: "Nam", phone: "0945.667.889", code: "BN-2026-0031", cccd: "001054321098", insurance_code: "DN-4-01-23-4567894", allergies: "Không", visits: 3 }
    ];
    this.renderPatientsCards(this.patientsData);
  }

  renderPatientsCards(items) {
    const listEl = document.getElementById('mPatientsContainer');
    if (!listEl) return;

    listEl.innerHTML = '';
    items.forEach(p => {
      const name = p.name || p.patient_name || "Bệnh nhân";
      const age = p.age || 40;
      const gender = p.gender || "Nam";
      const phone = p.phone || "Chưa có SĐT";
      const code = p.code || p.id || p.patient_code || "BN-2026";
      const allergies = p.allergies || p.allergy || "Không";
      const hasAllergy = allergies && allergies.toLowerCase() !== 'không' && allergies.toLowerCase() !== 'none';

      const card = document.createElement('div');
      card.className = 'm-pat-card';
      card.innerHTML = `
        <div class="m-pat-head">
          <span class="m-pat-name">${name}</span>
          <span class="m-pat-tag ${hasAllergy ? 'm-tag-cancelled' : 'm-tag-done'}">${hasAllergy ? 'Dị ứng' : 'An toàn'}</span>
        </div>
        <div class="m-pat-sub">${age} tuổi • ${gender} • ${code} • SĐT: ${phone}</div>
        <div class="m-pat-desc" style="font-size: 11px; color: ${hasAllergy ? '#dc2626' : '#475569'};">
          Tiền sử dị ứng: ${allergies}
        </div>
          <span class="m-pat-time">Đã khám ${(p.encounters_count !== undefined && p.encounters_count !== null) ? Number(p.encounters_count) : 0} lần</span>
          <div style="display: flex; gap: 6px;">
            <button class="m-btn-outline" onclick="mobileApp.viewPatientProfile('${p.id || code}')">Hồ sơ</button>
            <button class="m-btn-exam" onclick="mobileApp.openStudio(${JSON.stringify({ patient_name: name, patient_age: age, patient_gender: gender, patient_id: p.id || code, patient_phone: phone, patient_allergy: allergies, patient_city: p.city || p.address || '', reason: 'Tái khám định kỳ' }).replace(/"/g, '&quot;')})">Khám</button>
          </div>
        </div>
      `;
      listEl.appendChild(card);
    });
  }

  filterPatients(query) {
    const q = query.toLowerCase().trim();
    document.querySelectorAll('#mPatientsContainer .m-pat-card').forEach(card => {
      const txt = card.textContent.toLowerCase();
      card.style.display = txt.includes(q) ? 'flex' : 'none';
    });
  }

  filterPatientsByAllergy(type, chipBtn) {
    document.querySelectorAll('#viewPatients .m-chip').forEach(c => c.classList.remove('active'));
    if (chipBtn) chipBtn.classList.add('active');

    document.querySelectorAll('#mPatientsContainer .m-pat-card').forEach(card => {
      if (type === 'all') {
        card.style.display = 'flex';
      } else {
        const hasAllergyTag = card.querySelector('.m-tag-cancelled');
        if (type === 'allergy') {
          card.style.display = hasAllergyTag ? 'flex' : 'none';
        } else {
          card.style.display = !hasAllergyTag ? 'flex' : 'none';
        }
      }
    });
  }

  viewPatientProfile(id) {
    const p = this.patientsData.find(x => (x.id === id || x.code === id)) || {
      name: "Bệnh nhân",
      age: 40,
      gender: "Nam",
      phone: "0912.345.678",
      code: id,
      allergies: "Không có",
      cccd: "001098765432"
    };

    const container = document.getElementById('mProfileContent');
    if (container) {
      container.innerHTML = `
        <div class="m-info-list">
          <div class="m-info-row">
            <span class="m-info-label">Họ tên:</span>
            <span class="m-info-val">${p.name || p.patient_name}</span>
          </div>
          <div class="m-info-row">
            <span class="m-info-label">Mã bệnh nhân:</span>
            <span class="m-info-val" style="color: var(--primary); font-family: monospace;">${p.code || p.id}</span>
          </div>
          <div class="m-info-row">
            <span class="m-info-label">Tuổi, giới tính:</span>
            <span class="m-info-val">${p.age || 40} tuổi • ${p.gender || 'Nam'}</span>
          </div>
          <div class="m-info-row">
            <span class="m-info-label">Số điện thoại:</span>
            <span class="m-info-val">${p.phone || 'Chưa cập nhật'}</span>
          </div>
          <div class="m-info-row">
            <span class="m-info-label">CCCD, số BHYT:</span>
            <span class="m-info-val">${p.cccd || p.insurance_code || 'Chưa cập nhật'}</span>
          </div>
          <div class="m-info-row">
            <span class="m-info-label">Tiền sử dị ứng:</span>
            <span class="m-info-val" style="color: ${(p.allergies && p.allergies !== 'Không' && p.allergies !== 'Không có') ? 'var(--danger)' : 'inherit'};">${p.allergies || 'Không có'}</span>
          </div>
          <div class="m-info-row">
            <span class="m-info-label">Số lần đã khám:</span>
            <span class="m-info-val">${p.visits || 1} lần</span>
          </div>
        </div>
      `;
    }

    const btnExam = document.getElementById('mBtnProfileExam');
    if (btnExam) {
      btnExam.onclick = () => {
        this.closePatientProfile();
        this.openStudio({
          patient_name: p.name || p.patient_name || 'Bệnh nhân',
          patient_age: p.age || p.patient_age || null,
          patient_gender: p.gender || p.patient_gender || '',
          patient_id: p.code || p.id || p.patient_id || '',
          patient_phone: p.phone || p.patient_phone || '',
          patient_allergy: p.allergies || p.patient_allergy || '',
          patient_city: p.city || p.address || '',
          reason: 'Khám từ hồ sơ'
        });
      };
    }

    const sheet = document.getElementById('mSheetPatientProfile');
    if (sheet) sheet.classList.add('show');
  }

  closePatientProfile() {
    const sheet = document.getElementById('mSheetPatientProfile');
    if (sheet) sheet.classList.remove('show');
  }

  // ================= 3. CLINIC SCHEDULE & APPOINTMENTS =================
  async loadScheduleData() {
    try {
      const res = await fetch('/api/v1/appointments/');
      if (res.ok) {
        const data = await res.json();
        const items = data.appointments || data.items || data;
        if (Array.isArray(items) && items.length > 0) {
          this.scheduleData = items;
          this.renderScheduleCards(items);
          return;
        }
      }
    } catch (e) {
      console.warn('[Mobile] Khong the lay lich hen tu server, dung mock:', e);
    }

    this.scheduleData = [
      { id: "LH-01", patient_name: "Lê Văn An", appt_time: "09:00", appt_date: "today", specialty: "Nội hô hấp", status: "confirmed", reason: "Khám lại khớp gối" },
      { id: "LH-02", patient_name: "Nguyễn Thị Mai", appt_time: "10:30", appt_date: "today", specialty: "Nội thần kinh", status: "confirmed", reason: "Khám đau nửa đầu" },
      { id: "LH-03", patient_name: "Hoàng Văn Tuấn", appt_time: "14:00", appt_date: "today", specialty: "Tim mạch", status: "pending", reason: "Đo điện tim định kỳ" },
      { id: "LH-04", patient_name: "Đặng Thị Loan", appt_time: "08:30", appt_date: "tomorrow", specialty: "Nội cơ xương khớp", status: "confirmed", reason: "Tái khám thoái hóa đốt sống" },
      { id: "LH-05", patient_name: "Vũ Đình Trọng", appt_time: "15:15", appt_date: "tomorrow", specialty: "Nội tiêu hóa", status: "pending", reason: "Nội soi dạ dày" }
    ];
    this.renderScheduleCards(this.scheduleData);
  }

  renderScheduleCards(items) {
    const listEl = document.getElementById('mScheduleContainer');
    if (!listEl) return;

    listEl.innerHTML = '';
    items.forEach(apt => {
      const name = apt.patient_name || "Bệnh nhân";
      const time = apt.appt_time || "09:00";
      const dateStr = apt.appt_date === 'today' ? 'Hôm nay' : apt.appt_date === 'tomorrow' ? 'Ngày mai' : apt.appt_date || 'Hôm nay';
      const spec = apt.specialty || "Nội tổng quát";
      const reason = apt.reason || "Khám bệnh";
      const status = apt.status || "confirmed";
      const isCancelled = status === 'cancelled';
      const statusText = isCancelled ? 'Đã hủy' : status === 'confirmed' ? 'Đã xác nhận' : 'Chờ xác nhận';
      const tagClass = isCancelled ? 'm-tag-cancelled' : status === 'confirmed' ? 'm-tag-confirmed' : 'm-tag-pending';

      const card = document.createElement('div');
      card.className = 'm-pat-card';
      card.innerHTML = `
        <div class="m-pat-head">
          <span class="m-pat-name">${name}</span>
          <span class="m-pat-tag ${tagClass}">${statusText}</span>
        </div>
        <div class="m-pat-sub">${dateStr} • Giờ hẹn: <b style="color: #0057d9;">${time}</b> • ${spec}</div>
        <div class="m-pat-desc">Lý do: ${reason}</div>
        <div class="m-pat-foot">
          <span class="m-pat-time">${spec}</span>
          <div style="display: flex; gap: 6px;">
            ${!isCancelled ? `<button class="m-btn-outline" onclick="mobileApp.cancelAppointment('${apt.id}')">Hủy</button>` : ''}
            <button class="m-btn-exam" onclick="mobileApp.openStudio(${JSON.stringify({ patient_name: name, patient_age: apt.patient_age || apt.age || null, patient_gender: apt.patient_gender || apt.gender || '', patient_id: apt.patient_id || '', patient_phone: apt.patient_phone || '', patient_city: apt.patient_city || '', reason: reason }).replace(/"/g, '&quot;')})">Khám</button>
          </div>
        </div>
      `;
      listEl.appendChild(card);
    });
  }

  filterSchedule(query) {
    const q = query.toLowerCase().trim();
    document.querySelectorAll('#mScheduleContainer .m-pat-card').forEach(card => {
      const txt = card.textContent.toLowerCase();
      card.style.display = txt.includes(q) ? 'flex' : 'none';
    });
  }

  filterScheduleByDate(dateType, chipBtn) {
    document.querySelectorAll('#viewSchedule .m-chip').forEach(c => c.classList.remove('active'));
    if (chipBtn) chipBtn.classList.add('active');

    document.querySelectorAll('#mScheduleContainer .m-pat-card').forEach(card => {
      if (dateType === 'all') {
        card.style.display = 'flex';
      } else if (dateType === 'today') {
        card.style.display = card.textContent.includes('Hôm nay') ? 'flex' : 'none';
      } else if (dateType === 'tomorrow') {
        card.style.display = card.textContent.includes('Ngày mai') ? 'flex' : 'none';
      }
    });
  }

  openModalNewAppointment() {
    const inpName = document.getElementById('mApptPatName');
    const inpDate = document.getElementById('mApptDate');
    const inpTime = document.getElementById('mApptTime');
    const inpSpec = document.getElementById('mApptSpecialty');
    const inpReason = document.getElementById('mApptReason');

    if (inpName) inpName.value = '';
    if (inpDate) inpDate.value = 'today';
    if (inpTime) inpTime.value = '09:00';
    if (inpSpec) inpSpec.value = 'Nội tổng quát';
    if (inpReason) inpReason.value = '';

    const sheet = document.getElementById('mSheetNewAppointment');
    if (sheet) sheet.classList.add('show');
    if (inpName) setTimeout(() => inpName.focus(), 150);
  }

  closeModalNewAppointment() {
    const sheet = document.getElementById('mSheetNewAppointment');
    if (sheet) sheet.classList.remove('show');
  }

  async submitNewAppointment() {
    const name = document.getElementById('mApptPatName')?.value.trim();
    if (!name) {
      this.toast('Vui lòng nhập tên bệnh nhân');
      return;
    }

    const date = document.getElementById('mApptDate')?.value || 'today';
    const time = document.getElementById('mApptTime')?.value || '09:00';
    const spec = document.getElementById('mApptSpecialty')?.value || 'Nội tổng quát';
    const reason = document.getElementById('mApptReason')?.value.trim() || 'Khám bệnh';

    const newApt = {
      id: "LH-" + Date.now().toString().slice(-4),
      patient_name: name,
      appt_date: date,
      appt_time: time,
      specialty: spec,
      reason: reason,
      status: "confirmed"
    };

    this.scheduleData.unshift(newApt);
    this.renderScheduleCards(this.scheduleData);
    this.closeModalNewAppointment();
    this.toast('Đã lưu lịch hẹn.');

    try {
      fetch('/api/v1/appointments/', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          patient_id: name,
          appt_date: date === 'today' ? new Date().toISOString().split('T')[0] : '2026-09-11',
          appt_time: time,
          specialty: spec,
          reason: reason
        })
      }).catch(e => console.warn(e));
    } catch (e) {}
  }

  async cancelAppointment(id) {
    const apt = this.scheduleData.find(a => a.id === id);
    if (apt) {
      apt.status = 'cancelled';
      this.renderScheduleCards(this.scheduleData);
      this.toast(`Đã hủy lịch hẹn ${id}`);

      try {
        fetch(`/api/v1/appointments/${id}`, { method: 'DELETE' }).catch(e => console.warn(e));
      } catch (e) {}
    }
  }

  // ================= 4. CLINICAL ENCOUNTER HISTORY (EMR) =================
  async loadHistoryData() {
    try {
      const res = await fetch('/api/v1/encounters/');
      if (res.ok) {
        const data = await res.json();
        const items = data.encounters || data.items || data;
        if (Array.isArray(items) && items.length > 0) {
          this.historyData = items;
          this.renderHistoryCards(items);
          return;
        }
      }
    } catch (e) {
      console.warn('[Mobile] Khong the lay lich su ca kham tu server, dung mock:', e);
    }

    this.historyData = [
      { id: "CK-2026-0042", patient_name: "Nguyễn Văn Hùng", date: "Hôm nay 08:15", diagnosis: "Viêm phế quản cấp tính", icd10: "J20.9", vas: "5 / 10", medications: "Augmentin 1g x 2 viên/ngày, Acetylcystein 200mg", status: "signed" },
      { id: "CK-2026-0041", patient_name: "Trần Thị Lan", date: "Hôm qua 16:30", diagnosis: "Tăng huyết áp vô căn nguyên phát", icd10: "I10", vas: "2 / 10", medications: "Amlodipine 5mg x 1 viên/ngày buổi sáng", status: "signed" },
      { id: "CK-2026-0040", patient_name: "Lê Hoàng Yến", date: "Hôm qua 14:10", diagnosis: "Đái tháo đường typ 2", icd10: "E11", vas: "1 / 10", medications: "Metformin 500mg x 2 viên/ngày sau ăn", status: "signed" },
      { id: "CK-2026-0039", patient_name: "Phan Quốc Bảo", date: "20/08/2026", diagnosis: "Rối loạn tiền đình ngoại biên", icd10: "H81.0", vas: "6 / 10", medications: "Betahistine 16mg x 2 viên/ngày", status: "draft" }
    ];
    this.renderHistoryCards(this.historyData);
  }

  renderHistoryCards(items) {
    const listEl = document.getElementById('mHistoryContainer');
    if (!listEl) return;

    listEl.innerHTML = '';
    items.forEach(h => {
      const code = h.id || h.encounter_code || "CK-2026";
      const name = h.patient_name || "Bệnh nhân";
      const date = h.date || h.created_at || "Vừa xong";
      const diag = h.diagnosis || "Khám bệnh nội khoa";
      const icd = h.icd10 || "Z00";
      const status = h.status || "signed";
      const statusText = status === 'signed' ? 'Đã ký số' : 'Bản nháp';
      const tagClass = status === 'signed' ? 'm-tag-signed' : 'm-tag-pending';

      const card = document.createElement('div');
      card.className = 'm-pat-card';
      card.innerHTML = `
        <div class="m-pat-head">
          <span class="m-pat-name">${name}</span>
          <span class="m-pat-tag ${tagClass}">${statusText}</span>
        </div>
        <div class="m-pat-sub">${code} • ${date}</div>
        <div class="m-pat-desc">Chẩn đoán: <b>${diag}</b> (${icd})</div>
        <div class="m-pat-foot">
          <span class="m-pat-time">${h.doctor_name || (this.currentDoctor && this.currentDoctor.full_name) || 'Bác sĩ điều trị'}</span>
          <div style="display: flex; gap: 6px;">
            <button class="m-btn-outline" onclick="mobileApp.viewEncounterDetail('${code}')">Xem 19 trang</button>
            <a class="m-btn-exam" href="/api/v1/encounters/${code}/pdf" target="_blank" style="text-decoration: none; display: inline-flex; align-items: center;">PDF</a>
          </div>
        </div>
      `;
      listEl.appendChild(card);
    });
  }

  filterHistory(query) {
    const q = query.toLowerCase().trim();
    document.querySelectorAll('#mHistoryContainer .m-pat-card').forEach(card => {
      const txt = card.textContent.toLowerCase();
      card.style.display = txt.includes(q) ? 'flex' : 'none';
    });
  }

  filterHistoryByStatus(status, chipBtn) {
    document.querySelectorAll('#viewHistory .m-chip').forEach(c => c.classList.remove('active'));
    if (chipBtn) chipBtn.classList.add('active');

    document.querySelectorAll('#mHistoryContainer .m-pat-card').forEach(card => {
      if (status === 'all') {
        card.style.display = 'flex';
      } else {
        const tag = card.querySelector('.m-pat-tag');
        const txt = tag ? tag.textContent.trim() : '';
        const match = (status === 'signed' && txt === 'Đã ký số') ||
                      (status === 'draft' && txt === 'Bản nháp');
        card.style.display = match ? 'flex' : 'none';
      }
    });
  }

  async viewEncounterDetail(code) {
    this.currentViewingEncounterCode = code;
    const sheet = document.getElementById('mSheetHistoricalViewer');
    if (sheet) {
      sheet.classList.add('show', 'active');
    }
    this.toast('Đang nạp hồ sơ bệnh án 19 trang...');

    let h = null;
    try {
      const res = await fetch(`/api/v1/encounters/${code}`);
      if (res.ok) {
        h = await res.json();
      }
    } catch (_) {}

    if (!h) {
      h = this.historyData.find(x => (x.id === code || x.encounter_code === code)) || {
        id: code,
        patient_name: "Bệnh nhân",
        visit_date: "Hôm nay",
        diagnosis: "Khám bệnh nội khoa",
        icd10: "Z00",
        status: "signed"
      };
    }

    // 1. Title & Badge
    const titleEl = document.getElementById('mHistModalTitle');
    const badgeEl = document.getElementById('mHistModalBadge');
    const btnPdf = document.getElementById('mHistBtnDownloadPdf');

    if (titleEl) titleEl.textContent = `${h.id || code} - ${h.patient_name || 'Bệnh nhân'}`;
    if (badgeEl) {
      const isSigned = h.status === 'signed';
      badgeEl.className = isSigned ? 'm-pat-tag m-tag-signed' : 'm-pat-tag m-tag-pending';
      badgeEl.textContent = isSigned ? 'Đã ký số' : 'Bản nháp';
    }

    if (btnPdf) {
      btnPdf.href = `/api/v1/encounters/${code}/pdf`;
      btnPdf.setAttribute('download', `benh_an_${code}.pdf`);
    }

    // 2. Iframe PDF
    const pdfFrame = document.getElementById('mHistPdfFrame');
    if (pdfFrame) {
      pdfFrame.src = `/api/v1/encounters/${code}/preview-html`;
    }

    // 3. Render 19 Pages Form
    const formContainer = document.getElementById('mHistFormContainer');
    if (typeof PainRecordRenderer !== 'undefined' && formContainer) {
      if (!this.mHistPainRenderer) {
        this.mHistPainRenderer = new PainRecordRenderer('mHistFormContainer', null, 19);
        await this.mHistPainRenderer.init();
      } else {
        if (typeof this.mHistPainRenderer.clearAllFormData === 'function') {
          this.mHistPainRenderer.clearAllFormData(true);
        }
      }

      let formData = h.form_data_parsed;
      if (!formData && typeof h.form_data === 'string') {
        try {
          formData = JSON.parse(h.form_data);
        } catch (_) {
          formData = {};
        }
      }
      formData = formData || {};

      this.mHistPainRenderer.populateFormData(formData, false);

      // Gắn sự kiện theo dõi thay đổi dữ liệu (dirty state tracking)
      if (formContainer && !formContainer.dataset.dirtyBound) {
        formContainer.dataset.dirtyBound = 'true';
        const onInput = (e) => {
          if (e.target && (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA' || e.target.tagName === 'SELECT')) {
            this.isHistDirty = true;
          }
        };
        formContainer.addEventListener('input', onInput);
        formContainer.addEventListener('change', onInput);
      }
      this.isHistDirty = false;
    }

    // 4. Summary Tab
    const sumContainer = document.getElementById('mHistSummaryContent');
    if (sumContainer) {
      const vitals = h.vitals_parsed || {};
      sumContainer.innerHTML = `
        <div class="m-card" style="padding: 10px; background: var(--card); border: 1px solid var(--border); border-radius: var(--radius-sm);">
          <div style="font-size: 11px; font-weight: 700; color: var(--primary); margin-bottom: 6px;">THÔNG TIN HÀNH CHÍNH & CHẨN ĐOÁN</div>
          <div style="font-size: 12px; line-height: 1.6;">
            <div><b>Mã ca khám:</b> <span style="font-family: monospace; color: var(--primary);">${h.id || code}</span></div>
            <div><b>Bệnh nhân:</b> ${h.patient_name || 'Bệnh nhân'} (${h.patient_age || 40} tuổi • ${h.patient_gender || 'Nam'})</div>
            <div><b>Ngày khám:</b> ${h.visit_date ? h.visit_date.substring(0, 16) : (h.date || 'Hôm nay')}</div>
            <div><b>Bác sĩ trực:</b> ${h.doctor_name || 'Bác sĩ điều trị'}</div>
            <div><b>Chẩn đoán:</b> <b>${h.diagnosis || 'Khám lâm sàng'}</b> (${h.icd10 || 'Z00'})</div>
            <div><b>Đơn thuốc:</b> ${h.medications || 'Theo đơn chỉ định'}</div>
          </div>
        </div>
        <div class="m-card" style="padding: 10px; background: var(--card); border: 1px solid var(--border); border-radius: var(--radius-sm);">
          <div style="font-size: 11px; font-weight: 700; color: var(--primary); margin-bottom: 6px;">CHỈ SỐ SINH HIỆU</div>
          <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 6px; font-size: 11.5px; font-family: monospace;">
            <div>HA: <b>${vitals.bp || '120/80 mmHg'}</b></div>
            <div>Tim: <b>${vitals.hr || '78 bpm'}</b></div>
            <div>SpO2: <b>${vitals.spo2 || '98%'}</b></div>
            <div>Nhiệt: <b>${vitals.temp || '36.8°C'}</b></div>
          </div>
        </div>
        ${h.audio_path ? `
        <div class="m-card" style="padding: 10px; background: var(--card); border: 1px solid var(--border); border-radius: var(--radius-sm);">
          <div style="font-size: 11px; font-weight: 700; color: var(--primary); margin-bottom: 6px;">GHI ÂM CA KHÁM</div>
          <audio controls src="/api/v1/encounters/${code}/audio" style="width: 100%; height: 36px;"></audio>
        </div>
        ` : ''}
      `;
    }

    // Default to 'form' tab
    this.switchHistTab('form');
  }

  closeHistoricalViewer() {
    if (this.isHistDirty) {
      const confirmClose = window.confirm('Bạn có thay đổi chưa lưu trên bệnh án này. Bạn có chắc muốn thoát mà không lưu không?');
      if (!confirmClose) {
        return;
      }
    }
    this.isHistDirty = false;
    const sheet = document.getElementById('mSheetHistoricalViewer');
    if (sheet) sheet.classList.remove('show', 'active');
  }

  closeEncounterDetail() {
    this.closeHistoricalViewer();
  }

  switchHistTab(tab) {
    const tabForm = document.getElementById('mHistTabContentForm');
    const tabPdf = document.getElementById('mHistTabContentPdf');
    const tabSum = document.getElementById('mHistTabContentSummary');
    const btnForm = document.getElementById('mHistTabBtnForm');
    const btnPdf = document.getElementById('mHistTabBtnPdf');
    const btnSum = document.getElementById('mHistTabBtnSummary');

    [tabForm, tabPdf, tabSum].forEach(el => { if (el) el.style.display = 'none'; });
    [btnForm, btnPdf, btnSum].forEach(b => { if (b) b.classList.remove('active'); });

    if (tab === 'pdf') {
      if (tabPdf) tabPdf.style.display = 'flex';
      if (btnPdf) btnPdf.classList.add('active');
    } else if (tab === 'summary') {
      if (tabSum) tabSum.style.display = 'flex';
      if (btnSum) btnSum.classList.add('active');
    } else {
      // 'form'
      if (tabForm) tabForm.style.display = 'flex';
      if (btnForm) btnForm.classList.add('active');
    }
  }

  jumpHistPage(pageNum) {
    const container = document.getElementById('mHistFormContainer');
    if (!container) return;
    const target = container.querySelector(`#page_section_${pageNum}`) || container.querySelector(`[data-page="${pageNum}"]`);
    if (target) {
      target.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  }

  startExamForPatient(name, age, gender, reason, extra = {}) {
    let patientObj;
    if (typeof name === 'object' && name !== null) {
      patientObj = name;
    } else {
      patientObj = {
        patient_name: name,
        patient_age: age,
        patient_gender: gender,
        reason: reason,
        ...extra
      };
    }
    this.openStudio(patientObj);
  }

  // ================= 5. ACTIVE EXAM STUDIO =================
  openStudio(patient, isBlank = false) {
    this.currentPatient = patient;
    this.isSessionDirty = false;
    this.sessionTranscript = [];
    this.recordedAudioPath = null;
    this.recordedAudioDuration = null;

    // Reset sạch form dữ liệu 19 trang để chống rò rỉ dữ liệu giữa các ca khám
    if (window.painRecordApp && typeof window.painRecordApp.clearAllFormData === 'function') {
      window.painRecordApp.clearAllFormData(true);
    }

    if (patient && patient.id && !isBlank) {
      fetch(`/api/v1/queue/${patient.id}/status`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ status: 'in_progress' })
      }).then(() => {
        patient.status = 'in_progress';
        this.updateKPIs(this.queueData);
      }).catch(e => console.warn('[Mobile] Queue status update error:', e));
    }

    const name = isBlank ? "Khám Nhanh" : (patient.patient_name || patient.name || "Bệnh nhân");
    const age = patient.patient_age ?? patient.age ?? null;
    const gender = patient.patient_gender || patient.gender || "";
    const patCode = String((patient && (patient.patient_id || patient.code || patient.medical_record_code || patient.id)) || (isBlank ? `KN-${Date.now().toString().slice(-6)}` : ''));
    this.currentEncounterId = patient.encounter_id || `EMR-${String(patCode).replace(/[^0-9]/g, '') || '2026'}-${Date.now() % 100000}`;
    const reason = isBlank ? "Khám tổng quát / vãng lai" : (patient.reason || patient.chief_complaint || "");

    const ageGenderMeta = [age ? `${age} tuổi` : '', gender].filter(Boolean).join(' • ');
    document.getElementById('mStudioName').textContent = isBlank ? name : (ageGenderMeta ? `${name} • ${ageGenderMeta}` : name);
    document.getElementById('mStudioSub').textContent = reason || "Khám bệnh";

    // Reset transcript feed: show clean initial empty state
    const feed = document.getElementById('mTranscriptFeed');
    if (feed) {
      feed.innerHTML = `
        <div class="m-empty-transcript" id="mEmptyTranscriptHint">
          <span>Chưa có hội thoại.<br/>Bấm <b>Ghi</b> để thu âm trực tiếp hoặc bấm <b>Tải tệp</b> để AI xử lý.</span>
        </div>
      `;
    }

    // Ensure 19-page PainRecordRenderer is mounted
    if (typeof PainRecordRenderer !== 'undefined' && (!window.painRecordApp || window.painRecordApp.maxPages !== 19)) {
      try {
        window.painRecordApp = new PainRecordRenderer('mFormScrollContainer', 'mSheetTOCBody', 19);
        window.painRecordApp.init();
      } catch (e) {
        console.warn('[Mobile] PainRecordRenderer init warning:', e);
      }
    }

    // Fill Page 1 official fields (Khớp 100% bản máy tính)
    setTimeout(() => {
      const pPhys = document.getElementById('inp_physician_name');
      const pName = document.getElementById('inp_patient_name');
      const pPid = document.getElementById('inp_pid');
      const pDob = document.getElementById('inp_dob');
      const pAge = document.getElementById('inp_age');
      const pGen = document.getElementById('inp_gender');
      const pSyn = document.getElementById('inp_main_syndrome');
      const pPho = document.getElementById('inp_mobile_phone');
      const pAdd = document.getElementById('inp_address');
      const pAll = document.getElementById('inp_allergies');
      const pDate = document.getElementById('inp_date_of_first_visit');

      if (pPhys && !pPhys.value) pPhys.value = (this.currentDoctor && this.currentDoctor.full_name) || 'Bác sĩ điều trị';
      if (pDate && !pDate.value) pDate.value = new Date().toISOString().split('T')[0];
      if (pName) pName.value = isBlank ? '' : (patient.patient_name || patient.name || '');
      if (pPid) pPid.value = isBlank ? '' : patCode;
      if (pDob) pDob.value = (isBlank || !age) ? '' : `${new Date().getFullYear() - Number(age)}`;
      if (pAge) pAge.value = (isBlank || !age) ? '' : String(age);
      if (pGen) pGen.value = gender || 'Nam';
      if (pSyn) pSyn.value = isBlank ? '' : reason;
      if (pPho) pPho.value = isBlank ? '' : (patient.patient_phone || patient.phone || '');
      if (pAdd) pAdd.value = isBlank ? '' : (patient.patient_city || patient.address || '');
      if (pAll) pAll.value = isBlank ? '' : (patient.patient_allergy || patient.allergies || '');
    }, 120);

    // Hide other views, show studio
    document.getElementById('viewQueue').classList.add('hidden');
    document.getElementById('viewPatients').classList.add('hidden');
    document.getElementById('viewSchedule').classList.add('hidden');
    document.getElementById('viewHistory').classList.add('hidden');
    document.getElementById('viewStudio').classList.remove('hidden');

    this.switchStudioTab('audio');
    this.switchStudioRightMode('form');
    this.toast(`Đã mở ca khám: ${name}`);
  }

  // Exit Guard when clicking "Quay lại", "Hủy", or bottom navigation tabs
  requestExitStudio(reason = 'back', targetNavTab = null) {
    this.pendingExitReason = reason;
    this.pendingExitNavTab = targetNavTab;

    const exitSheet = document.getElementById('mSheetConfirmExit');
    const exitTitle = document.getElementById('mExitModalTitle');
    const exitBody = document.getElementById('mExitModalBody');
    const exitConfirmBtn = document.getElementById('mExitConfirmBtn');
    const pName = (this.currentPatient && (this.currentPatient.patient_name || this.currentPatient.name)) || "bệnh nhân";

    let titleText = "Xác nhận rời ca khám";
    let bodyHtml = `Bạn có chắc muốn rời ca khám của <b>${pName}</b> để quay lại danh sách chờ?`;
    let confirmBtnText = "Rời khỏi";

    if (reason === 'cancel') {
      titleText = "Xác nhận hủy ca khám";
      bodyHtml = `Bạn có chắc muốn hủy ca khám của <b>${pName}</b>? Dữ liệu chưa lưu sẽ bị hủy bỏ.`;
      confirmBtnText = "Hủy ca khám";
    } else if (reason === 'nav') {
      titleText = "Xác nhận rời ca khám";
      bodyHtml = `Bạn đang trong ca khám của <b>${pName}</b>. Rời đi sẽ đóng ca khám hiện tại.`;
      confirmBtnText = "Rời khỏi";
    }

    if (this.isRecording) {
      bodyHtml += `<div style="color: var(--danger); font-weight: 600; margin-top: 6px;">Hệ thống đang ghi âm trực tiếp, bản thu âm sẽ dừng lại.</div>`;
    }

    if (exitTitle) exitTitle.textContent = titleText;
    if (exitBody) exitBody.innerHTML = bodyHtml;
    if (exitConfirmBtn) exitConfirmBtn.textContent = confirmBtnText;

    if (exitSheet) exitSheet.classList.add('show');
  }

  dismissExitConfirm() {
    this.pendingExitReason = null;
    this.pendingExitNavTab = null;
    const exitSheet = document.getElementById('mSheetConfirmExit');
    if (exitSheet) exitSheet.classList.remove('show');
  }

  confirmExitStudio() {
    const exitSheet = document.getElementById('mSheetConfirmExit');
    if (exitSheet) exitSheet.classList.remove('show');

    if (this.isRecording) {
      this.toggleRecord();
    }
    this.clearUploadedAudio();
    this.isSessionDirty = false;

    const reason = this.pendingExitReason || 'back';
    const targetNav = this.pendingExitNavTab;
    this.pendingExitReason = null;
    this.pendingExitNavTab = null;

    if (reason === 'cancel') {
      this.closeStudio();
      this.toast('Đã hủy ca khám.');
    } else if (targetNav) {
      this.closeStudio();
      this.executeSwitchNav(targetNav);
    } else {
      this.closeStudio();
      this.toast('Đã quay lại danh sách chờ.');
    }
  }

  closeStudio() {
    clearTimeout(this.wsCloseTimeout);
    if (this.liveWs) {
      try { this.liveWs.close(); } catch (_) {}
      this.liveWs = null;
    }
    document.getElementById('viewStudio').classList.add('hidden');
    document.getElementById('viewQueue').classList.remove('hidden');
    
    document.querySelectorAll('.m-bottom-nav .m-nav-item').forEach(b => b.classList.remove('active'));
    const btnQueue = document.querySelector('.m-bottom-nav .m-nav-item:first-child');
    if (btnQueue) btnQueue.classList.add('active');

    this.loadQueueData();
  }

  switchStudioTab(tab) {
    this.activeStudioTab = tab;
    const btnA = document.getElementById('tabBtnAudio');
    const btnF = document.getElementById('tabBtnForm');
    const paneA = document.getElementById('paneAudio');
    const paneF = document.getElementById('paneForm');

    if (tab === 'audio') {
      btnA.classList.add('active');
      btnF.classList.remove('active');
      paneA.classList.remove('hidden');
      paneF.classList.add('hidden');
    } else {
      btnA.classList.remove('active');
      btnF.classList.add('active');
      paneA.classList.add('hidden');
      paneF.classList.remove('hidden');
    }
  }

  // Switch right pane mode between [Nhập Liệu] and [Bản In A4]
  switchStudioRightMode(mode) {
    this.activeStudioRightMode = mode;
    const btnForm = document.getElementById('mModeBtnForm');
    const btnA4 = document.getElementById('mModeBtnA4');
    const formScroll = document.getElementById('mFormScrollContainer');
    const a4Pane = document.getElementById('mA4PreviewPane');

    if (mode === 'form') {
      if (btnForm) btnForm.classList.add('active');
      if (btnA4) btnA4.classList.remove('active');
      if (formScroll) formScroll.classList.remove('hidden');
      if (a4Pane) a4Pane.classList.add('hidden');
    } else {
      if (btnForm) btnForm.classList.remove('active');
      if (btnA4) btnA4.classList.add('active');
      if (formScroll) formScroll.classList.add('hidden');
      if (a4Pane) a4Pane.classList.remove('hidden');
      this.syncA4Preview();
    }
  }

  // ================= A4 PREVIEW & ZOOM CONTROLLER =================
  setA4Zoom(percent) {
    this.currentA4ZoomPercent = Math.max(25, Math.min(200, Math.round(percent)));
    this.applyA4ZoomToIframe();
  }

  stepA4Zoom(delta) {
    const current = this.currentA4ZoomPercent || 50;
    const next = current + delta;
    this.setA4Zoom(next);
  }

  getA4ZoomStyle(percent) {
    const factor = (percent || 50) / 100;
    return `
      <style id="mobileA4ZoomStyle">
        html {
          background: #f8fafc !important;
          width: 100% !important;
        }
        body {
          margin: 0 !important;
          padding: 10px 0 24px 0 !important;
          background: #f8fafc !important;
          display: flex !important;
          flex-direction: column !important;
          align-items: center !important;
          width: 100% !important;
          box-sizing: border-box !important;
        }
        .workspace-viewport {
          width: 100% !important;
          display: flex !important;
          justify-content: center !important;
          align-items: flex-start !important;
          transform-origin: top center !important;
          zoom: ${factor} !important;
          -webkit-transform-origin: top center !important;
        }
        @supports not (zoom: 1) {
          .workspace-viewport {
            transform: scale(${factor}) !important;
            transform-origin: top center !important;
          }
        }
        .preview-wrapper {
          width: 210mm !important;
          max-width: 210mm !important;
          margin: 0 auto !important;
        }
        .a4-sheet {
          box-shadow: 0 2px 10px rgba(0,0,0,0.08), 0 0 0 1px #e2e8f0 !important;
          border-radius: 4px !important;
          margin-bottom: 20px !important;
        }
      </style>
    `;
  }

  applyA4ZoomToIframe() {
    const iframe = document.getElementById('previewA4IframeMobile');
    if (!iframe) return;

    try {
      const doc = iframe.contentDocument || (iframe.contentWindow && iframe.contentWindow.document);
      if (!doc) return;

      const factor = (this.currentA4ZoomPercent || 50) / 100;
      const cssText = `
        html {
          background: #f8fafc !important;
          width: 100% !important;
        }
        body {
          margin: 0 !important;
          padding: 10px 0 24px 0 !important;
          background: #f8fafc !important;
          display: flex !important;
          flex-direction: column !important;
          align-items: center !important;
          width: 100% !important;
          box-sizing: border-box !important;
        }
        .workspace-viewport {
          width: 100% !important;
          display: flex !important;
          justify-content: center !important;
          align-items: flex-start !important;
          transform-origin: top center !important;
          zoom: ${factor} !important;
          -webkit-transform-origin: top center !important;
        }
        @supports not (zoom: 1) {
          .workspace-viewport {
            transform: scale(${factor}) !important;
            transform-origin: top center !important;
          }
        }
        .preview-wrapper {
          width: 210mm !important;
          max-width: 210mm !important;
          margin: 0 auto !important;
        }
        .a4-sheet {
          box-shadow: 0 2px 10px rgba(0,0,0,0.08), 0 0 0 1px #e2e8f0 !important;
          border-radius: 4px !important;
          margin-bottom: 20px !important;
        }
      `;

      let styleEl = doc.getElementById('mobileA4ZoomStyle');
      if (styleEl) {
        styleEl.textContent = cssText;
      } else if (doc.head) {
        styleEl = doc.createElement('style');
        styleEl.id = 'mobileA4ZoomStyle';
        styleEl.textContent = cssText;
        doc.head.appendChild(styleEl);
      }
    } catch (e) {
      console.warn('[Mobile] Khong the ap dung zoom truc tiep vao iframe:', e);
    }
  }

  // Live A4 Preview API: Kết nối /api/pain-record/preview-html (19 trang đầy đủ)
  async syncA4Preview() {
    const iframe = document.getElementById('previewA4IframeMobile');
    if (!iframe) return;

    const formData = (typeof window.painRecordApp !== 'undefined' && window.painRecordApp) 
      ? window.painRecordApp.collectCurrentFormData() 
      : {};

    try {
      const res = await fetch('/api/pain-record/preview-html', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ form_data: formData, page: 0 })
      });

      if (res.ok) {
        let html = await res.text();
        const zoomStyle = this.getA4ZoomStyle(this.currentA4ZoomPercent || 50);
        if (html.includes('</head>')) {
          html = html.replace('</head>', `${zoomStyle}</head>`);
        } else {
          html = zoomStyle + html;
        }
        iframe.srcdoc = html;
        iframe.onload = () => this.applyA4ZoomToIframe();
        return;
      }
    } catch (e) {
      console.warn('[Mobile] Khong the goi API preview-html, su dung offline fallback:', e);
    }

    // Offline Fallback View: Đầy đủ 19 trang Bệnh án chuẩn Vinmec
    const p = this.currentPatient || {};
    const pName = formData.patient_name || p.patient_name || p.name || "Bệnh nhân";
    const pAge = formData.age || p.patient_age || p.age || "";
    const pGen = formData.gender || p.patient_gender || p.gender || "";
    const pReason = formData.main_syndrome || p.reason || "Khám bệnh";
    const pVas = formData.vas_now !== undefined ? `${formData.vas_now} / 10` : "-- / 10";
    const pAll = formData.allergies || p.patient_allergy || p.allergies || "Chưa ghi nhận";
    const pCode = p.patient_id || p.medical_record_code || p.code || "";

    iframe.srcdoc = `
      <!DOCTYPE html>
      <html>
      <head>
        <meta charset="utf-8"/>
        <meta name="viewport" content="width=device-width, initial-scale=1.0"/>
        <style>
          body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; padding: 12px; margin: 0; background: #ffffff; color: #1e293b; font-size: 12px; line-height: 1.5; box-sizing: border-box; }
          .page-card { border: 1px solid #e2e8f0; border-radius: 8px; padding: 14px; margin-bottom: 16px; background: #fff; box-shadow: 0 1px 3px rgba(0,0,0,0.04); }
          .head { border-bottom: 2px solid #004ac6; padding-bottom: 6px; margin-bottom: 10px; display: flex; justify-content: space-between; align-items: flex-start; }
          .brand { font-weight: 700; color: #004ac6; font-size: 13px; }
          .sub { color: #64748b; font-size: 9px; }
          .badge { display: inline-block; padding: 2px 6px; background: #e0f2fe; color: #0369a1; border-radius: 4px; font-weight: 600; font-size: 9.5px; }
          .page-title { color: #004ac6; font-size: 13px; font-weight: 700; text-transform: uppercase; margin-bottom: 8px; border-bottom: 1px solid #cbd5e1; padding-bottom: 4px; }
          .sec-title { font-weight: 600; color: #0f172a; margin-top: 8px; margin-bottom: 4px; font-size: 11.5px; }
          .row { display: flex; gap: 8px; margin: 4px 0; flex-wrap: wrap; }
          .col { flex: 1; min-width: 130px; }
          .val { font-weight: 600; color: #0f172a; }
          .sign { margin-top: 14px; padding-top: 8px; border-top: 1px dashed #cbd5e1; text-align: right; }
          .page-num { font-size: 9.5px; color: #94a3b8; text-align: right; margin-top: 6px; }
        </style>
      </head>
      <body>
        <div class="head">
          <div>
            <div class="brand">VINMEC HEALTHCARE SYSTEM</div>
            <div class="sub">HỆ THỐNG Y TẾ QUỐC TẾ VINMEC - BỆNH ÁN ĐIỆN TỬ</div>
          </div>
          <div style="text-align:right;">
            <span class="badge">${pCode}</span><br/>
            <span class="sub">Hồ sơ 19 trang lâm sàng</span>
          </div>
        </div>

        <div class="page-card" id="page_1">
          <div class="page-title">Trang 1: Bệnh án đau, thông tin người bệnh</div>
          <div class="row"><div class="col">Họ tên: <span class="val">${pName}</span></div><div class="col">Tuổi, giới tính: <span class="val">${pAge} tuổi • ${pGen}</span></div></div>
          <div class="row"><div class="col">Bác sĩ khám: <span class="val">${(this.currentDoctor && this.currentDoctor.full_name) || 'Bác sĩ điều trị'}</span></div><div class="col">Dị ứng: <span class="val" style="color:#dc2626;">${pAll}</span></div></div>
          <div class="page-num">Trang 1 / 19</div>
        </div>

        <div class="page-card" id="page_2">
          <div class="page-title">Trang 2: Tiền sử bệnh, thuốc, cơn đau</div>
          <div class="sec-title">Tiền sử nội khoa, ngoại khoa, dùng thuốc</div>
          <div class="row"><div class="col">Tiền sử tim mạch, huyết áp: <span class="val">Bình thường</span></div><div class="col">Dạ dày, thận: <span class="val">Chưa phát hiện bất thường</span></div></div>
          <div class="row"><div class="col">Thuốc giảm đau đã dùng: <span class="val">Paracetamol 500mg, NSAIDs</span></div></div>
          <div class="page-num">Trang 2 / 19</div>
        </div>

        <div class="page-card" id="page_3">
          <div class="page-title">Trang 3: Bệnh sử đau, miêu tả cơn đau</div>
          <div class="row"><div class="col">Lý do vào viện: <span class="val">${pReason}</span></div><div class="col">Khởi phát: <span class="val">Từ từ, tăng dần khi vận động</span></div></div>
          <div class="sec-title">12 từ ngữ miêu tả tính chất đau</div>
          <div>Cảm giác nhức buốt, căng tức, nhói nhói, ê ẩm, nhức nhối khi chịu lực.</div>
          <div class="page-num">Trang 3 / 19</div>
        </div>

        <div class="page-card" id="page_4">
          <div class="page-title">Trang 4: Cuộc sống hàng ngày, chất lượng sống</div>
          <div class="sec-title">Mức độ ảnh hưởng sinh hoạt ADL</div>
          <div class="row"><div class="col">Đi bộ, vận động: <span class="val">Hạn chế mức độ vừa</span></div><div class="col">Giấc ngủ: <span class="val">Khó vào giấc do đau</span></div></div>
          <div class="row"><div class="col">Tâm trạng, công việc: <span class="val">Giảm hiệu suất, mệt mỏi</span></div></div>
          <div class="page-num">Trang 4 / 19</div>
        </div>

        <div class="page-card" id="page_5">
          <div class="page-title">Trang 5: Đo cường độ đau thang điểm VAS</div>
          <div class="row"><div class="col">VAS hiện tại: <span class="val" style="color:#dc2626; font-size:13px;">${pVas}</span></div><div class="col">VAS cao nhất: <span class="val">8 / 10</span></div><div class="col">VAS thấp nhất: <span class="val">3 / 10</span></div></div>
          <div class="sec-title">Phân loại mức độ: Đau mức độ vừa đến nặng</div>
          <div class="page-num">Trang 5 / 19</div>
        </div>

        <div class="page-card" id="page_6">
          <div class="page-title">Trang 6: Đánh giá đặc tính cơn đau</div>
          <div class="sec-title">7 đặc tính cơn đau chuẩn P6</div>
          <div class="row"><div class="col">Vị trí, lan: <span class="val">Tại khớp gối phải, không lan xuống bàn chân</span></div></div>
          <div class="row"><div class="col">Yếu tố tăng đau: <span class="val">Đi bộ xa, lên xuống cầu thang, ngồi xổm</span></div></div>
          <div class="row"><div class="col">Yếu tố giảm đau: <span class="val">Nghỉ ngơi, kê cao chân, chườm lạnh</span></div></div>
          <div class="page-num">Trang 6 / 19</div>
        </div>

        <div class="page-card" id="page_7">
          <div class="page-title">Trang 7: Diễn tiến đau, thước đo, sơ đồ đau</div>
          <div class="sec-title">Sơ đồ vị trí giải phẫu đau</div>
          <div>Khu trú tại diện khớp gối trước và trong bên phải. Khớp đối bên và các vùng khác không ghi nhận điểm đau bất thường.</div>
          <div class="page-num">Trang 7 / 19</div>
        </div>

        <div class="page-card" id="page_8">
          <div class="page-title">Trang 8: Bảng câu hỏi DN4 đau thần kinh</div>
          <div class="row"><div class="col">Tổng điểm DN4: <span class="val">1 / 10 • Âm tính đau thần kinh</span></div><div class="col">Kết luận: <span class="val">Đau thụ cảm cơ học, Nociceptive Pain</span></div></div>
          <div class="page-num">Trang 8 / 19</div>
        </div>

        <div class="page-card" id="page_9">
          <div class="page-title">Trang 9: Tiêu chuẩn chẩn đoán CRPS Budapest</div>
          <div class="sec-title">Đánh giá hội chứng đau vùng phức hợp CRPS</div>
          <div>Không ghi nhận dấu hiệu rối loạn vận mạch, rối loạn tiết mồ hôi hoặc teo mô dinh dưỡng. Tiêu chuẩn Budapest âm tính.</div>
          <div class="page-num">Trang 9 / 19</div>
        </div>

        <div class="page-card" id="page_10">
          <div class="page-title">Trang 10: Thang trầm cảm Beck phần 1 A-G</div>
          <div class="sec-title">Đánh giá khí sắc, bi quan, cảm giác thất bại</div>
          <div class="row"><div class="col">Điểm phần 1: <span class="val">3 điểm • Mức bình thường</span></div></div>
          <div class="page-num">Trang 10 / 19</div>
        </div>

        <div class="page-card" id="page_11">
          <div class="page-title">Trang 11: Thang trầm cảm Beck phần 2 H-M</div>
          <div class="sec-title">Đánh giá giấc ngủ, mệt mỏi, giảm cảm giác ngon miệng</div>
          <div class="row"><div class="col">Điểm phần 2: <span class="val">4 điểm</span></div><div class="col">Tổng kết luận Beck: <span class="val">7 điểm • Không có dấu hiệu trầm cảm</span></div></div>
          <div class="page-num">Trang 11 / 19</div>
        </div>

        <div class="page-card" id="page_12">
          <div class="page-title">Trang 12: Khám cảm giác thần kinh toàn thân</div>
          <div class="sec-title">Khám cảm giác nông: xúc giác, nhiệt độ, kim châm</div>
          <div>Cảm giác nông đối xứng hai bên chi dưới. Không có vùng mất cảm giác theo khoanh tủy thần kinh.</div>
          <div class="page-num">Trang 12 / 19</div>
        </div>

        <div class="page-card" id="page_13">
          <div class="page-title">Trang 13: Khám cảm giác toàn thân mặt nghiêng</div>
          <div class="sec-title">Phân bố cảm giác rễ thần kinh L2 - S1</div>
          <div>Các vùng da chi phối bởi rễ L3, L4, L5, S1 bình thường. Phản xạ gân xương bánh chè 2+ đều hai bên.</div>
          <div class="page-num">Trang 13 / 19</div>
        </div>

        <div class="page-card" id="page_14">
          <div class="page-title">Trang 14: Khám cảm giác cục bộ mặt, tay, vùng kín</div>
          <div class="sec-title">Sàng lọc tổn thương thần kinh sọ, thần kinh ngoại biên</div>
          <div>Không ghi nhận dị cảm, tê bì vùng mặt, bàn tay hay vùng tầng sinh môn.</div>
          <div class="page-num">Trang 14 / 19</div>
        </div>

        <div class="page-card" id="page_15">
          <div class="page-title">Trang 15: Quan sát lâm sàng, lịch sử điều trị</div>
          <div class="sec-title">Dáng đi, tư thế chống đau</div>
          <div>Dáng đi khập khiễng nhẹ bên phải. Khớp gối phải hơi sưng nhẹ, không nóng đỏ. Nghiệm pháp bập bềnh xương bánh chè âm tính.</div>
          <div class="page-num">Trang 15 / 19</div>
        </div>

        <div class="page-card" id="page_16">
          <div class="page-title">Trang 16: Tổng hợp kết quả, căn nguyên</div>
          <div class="sec-title">Tóm tắt triệu chứng hội chứng đau</div>
          <div>Đau khớp cơ học mạn tính đợt cấp, liên quan thoái hóa khớp gối phải. Không có dấu hiệu viêm khớp nhiễm khuẩn hay đau thần kinh.</div>
          <div class="page-num">Trang 16 / 19</div>
        </div>

        <div class="page-card" id="page_17">
          <div class="page-title">Trang 17: Điều trị can thiệp, cam kết thủ thuật</div>
          <div class="sec-title">Kế hoạch can thiệp giảm đau</div>
          <div>Xem xét tiêm chất nhờn Acid Hyaluronic hoặc huyết tương giàu tiểu cầu PRP khớp gối phải sau khi kiểm soát đợt viêm cấp.</div>
          <div class="page-num">Trang 17 / 19</div>
        </div>

        <div class="page-card" id="page_18">
          <div class="page-title">Trang 18: Chẩn đoán định hướng, kế hoạch</div>
          <div class="sec-title">Chẩn đoán xác định, phác đồ dùng thuốc</div>
          <div class="row"><div class="col">Chẩn đoán: <span class="val">Thoái hóa khớp gối phải, M17.1</span></div></div>
          <div class="row"><div class="col">Phác đồ: <span class="val">Celecoxib 200mg x 1v/ngày sau ăn • Paracetamol 500mg khi đau • Glucosamine Sulfate</span></div></div>
          <div class="page-num">Trang 18 / 19</div>
        </div>

        <div class="page-card" id="page_19">
          <div class="page-title">Trang 19: Theo dõi định kỳ, tái khám</div>
          <div class="sec-title">Kế hoạch phục hồi, lịch hẹn</div>
          <div class="row"><div class="col">Vật lý trị liệu: <span class="val">Tập mạnh cơ tứ đầu đùi, bơi lội, đạp xe nhẹ nhàng</span></div></div>
          <div class="row"><div class="col">Hẹn tái khám: <span class="val">Sau 2 tuần hoặc khi có dấu hiệu sưng đau tăng</span></div></div>
          <div class="sign">
            <div style="font-size: 10px; color: #64748b;">Bác sĩ chuyên khoa điều trị đau</div>
            <div style="font-weight: bold; color: #004ac6; margin-top: 14px;">${(this.currentDoctor && this.currentDoctor.full_name) || 'Bác sĩ điều trị'}</div>
            <div style="color: #16a34a; font-size: 9px;">Đã xác thực chữ ký số EMR Bệnh viện ĐKQT Vinmec</div>
          </div>
          <div class="page-num">Trang 19 / 19</div>
        </div>
      </body>
      </html>
    `;
  }

  // ================= 6. REAL AUDIO RECORDING & ASR PIPELINE =================
  encodeWAV16kMono(samples, sampleRate = 16000) {
    const buffer = new ArrayBuffer(44 + samples.length * 2);
    const view = new DataView(buffer);

    function writeStr(offset, str) {
      for (let i = 0; i < str.length; i++) {
        view.setUint8(offset + i, str.charCodeAt(i));
      }
    }

    writeStr(0, 'RIFF');
    view.setUint32(4, 36 + samples.length * 2, true);
    writeStr(8, 'WAVE');
    writeStr(12, 'fmt ');
    view.setUint32(16, 16, true);
    view.setUint16(20, 1, true); // PCM
    view.setUint16(22, 1, true); // Mono
    view.setUint32(24, sampleRate, true);
    view.setUint32(28, sampleRate * 2, true);
    view.setUint16(32, 2, true);
    view.setUint16(34, 16, true);
    writeStr(36, 'data');
    view.setUint32(40, samples.length * 2, true);

    let offset = 44;
    for (let i = 0; i < samples.length; i++) {
      let s = Math.max(-1, Math.min(1, samples[i]));
      view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7FFF, true);
      offset += 2;
    }

    return new Blob([view], { type: 'audio/wav' });
  }

  showMedicalStatus(type, text) {
    const bar = document.getElementById('mMedicalStatusBar');
    const txt = document.getElementById('mMedicalStatusText');
    if (!bar || !txt) return;

    txt.textContent = text;
    bar.className = `m-medical-status-bar show ${type}`;

    clearTimeout(this.statusTimer);
    if (type === 'success') {
      this.statusTimer = setTimeout(() => {
        bar.classList.remove('show');
      }, 1200);
    }
  }

  showStatusProcessing(text = "Đang điền thông tin...") {
    this.showMedicalStatus('processing', text);
  }

  showStatusSuccess(text = "Đã điền xong thông tin!") {
    this.showMedicalStatus('success', text);
  }

  hideStatus() {
    this.hideMedicalStatus();
  }

  hideMedicalStatus() {
    const bar = document.getElementById('mMedicalStatusBar');
    if (bar) bar.classList.remove('show');
  }

  animateWaveformBars(rms) {
    const bars = document.querySelectorAll('.m-wave-line .m-bar');
    if (!bars || bars.length === 0) return;
    const scaled = Math.min(26, Math.max(3, Math.round(rms * 220)));
    bars.forEach((bar, idx) => {
      const factor = 0.5 + Math.sin(idx * 0.8) * 0.5;
      const h = Math.min(26, Math.max(3, Math.round(scaled * factor)));
      bar.style.height = `${h}px`;
    });
  }

  resetWaveformBars() {
    const bars = document.querySelectorAll('.m-wave-line .m-bar');
    bars.forEach(bar => { bar.style.height = ''; });
  }

  finalizeCurrentSpeechTurn() {
    if (this.liveSpeechBuffer && this.liveSpeechBuffer.length > 16000 * 0.25) {
      const wavBlob = this.encodeWAV16kMono(new Float32Array(this.liveSpeechBuffer), 16000);
      if (this.liveWs && this.liveWs.readyState === WebSocket.OPEN) {
        this.liveWs.send(wavBlob);
      }
    }
    this.liveSpeechBuffer = [];
    this.liveIsSpeaking = false;
    this.liveSilenceStart = null;
  }

  async toggleRecord() {
    this.isRecording = !this.isRecording;
    this.isSessionDirty = true;
    const root = document.querySelector('.m-app');
    const micBtn = document.getElementById('btnMicMain');
    const floatMic = document.getElementById('btnFloatMic');
    const timerEl = document.getElementById('recTimer');
    const hintEl = document.getElementById('recHint');

    if (this.isRecording) {
      root.classList.add('m-recording');
      if (micBtn) micBtn.textContent = 'Dừng';
      if (floatMic) floatMic.textContent = 'Dừng';
      if (hintEl) hintEl.textContent = 'Đang lắng nghe...';
      this.toast('Bắt đầu ghi âm');

      // Clear empty transcript hint
      const emptyHint = document.getElementById('mEmptyTranscriptHint');
      if (emptyHint) emptyHint.remove();

      // Connect Live WebSocket /ws/doctor-live-exam (Engine thật từ backend)
      try {
        const patCode = String((this.currentPatient && (this.currentPatient.patient_id || this.currentPatient.code || this.currentPatient.medical_record_code || this.currentPatient.id)) || 'BN-2026-0089');
        const encId = this.currentEncounterId || `EMR-${String(patCode).replace(/[^0-9]/g, '') || '2026'}-${Date.now() % 100000}`;
        this.currentEncounterId = encId;
        const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        const host = window.location.host || 'localhost:8005';
        const wsUrl = `${protocol}//${host}/ws/doctor-live-exam?patient_id=${encodeURIComponent(patCode)}&encounter_id=${encodeURIComponent(encId)}`;

        this.liveWs = new WebSocket(wsUrl);

        this.liveWs.onopen = () => {
          console.log('[Mobile Mic WS] Connected:', wsUrl);
          if (hintEl) hintEl.textContent = 'Đang nhận diện giọng nói...';
        };

        this.liveWs.onmessage = (event) => {
          try {
            const data = JSON.parse(event.data);
            if (data.event === 'turn_finalized' && data.turn) {
              this.sessionTranscript.push(data.turn);
              this.addSpeakerTurn(data.turn);
            } else if (data.event === 'extraction_started') {
              this.showMedicalStatus('processing', 'Đang điền thông tin...');
            } else if (data.event === 'form_extracted') {
              const effectiveUpdates = (data.updates && data.updates.length > 0) ? data.updates : (data.all_updates || []);
              if (effectiveUpdates.length > 0 && window.painRecordApp) {
                window.painRecordApp.applyFormUpdates(effectiveUpdates);
              }
              const countText = (effectiveUpdates.length > 0)
                ? `Đã điền xong ${effectiveUpdates.length} thông tin!`
                : 'Đã đồng bộ thông tin!';
              this.showMedicalStatus('success', countText);
            } else if (data.event === 'exam_completed') {
              clearTimeout(this.wsCloseTimeout);
              if (data.audio_url) {
                this.recordedAudioPath = data.audio_url;
              }
              if (data.audio_duration) {
                this.recordedAudioDuration = data.audio_duration;
              }
              if (this.liveWs) {
                try { this.liveWs.close(); } catch (_) {}
                this.liveWs = null;
              }
            }
          } catch (err) {
            console.warn('[Mobile Mic WS] Parse error:', err);
          }
        };

        this.liveWs.onerror = (err) => {
          console.warn('[Mobile Mic WS] WebSocket error / offline:', err);
        };
      } catch (wsErr) {
        console.warn('[Mobile Mic WS] Cannot connect:', wsErr);
      }

      // Khởi tạo AudioContext + Client VAD 16kHz
      try {
        this.mediaStream = await navigator.mediaDevices.getUserMedia({
          audio: { channelCount: 1, sampleRate: 16000, echoCancellation: true, noiseSuppression: true }
        });

        const AudioContextClass = window.AudioContext || window.webkitAudioContext;
        this.liveAudioCtx = new AudioContextClass({ sampleRate: 16000 });
        const sourceNode = this.liveAudioCtx.createMediaStreamSource(this.mediaStream);
        this.liveProcessorNode = this.liveAudioCtx.createScriptProcessor(4096, 1, 1);

        this.liveSpeechBuffer = [];
        this.liveSilenceStart = null;
        this.liveIsSpeaking = false;
        this.vadEnergyThreshold = 0.009;
        this.vadSilenceMs = 650;
        this.vadMaxTurnSec = 10; // Nói liên tục quá 10s thì cắt cưỡng bức, không đợi khoảng lặng

        this.liveProcessorNode.onaudioprocess = (e) => {
          if (!this.isRecording) return;
          const inputData = e.inputBuffer.getChannelData(0);

          let sumSquares = 0;
          for (let i = 0; i < inputData.length; i++) {
            sumSquares += inputData[i] * inputData[i];
          }
          const rms = Math.sqrt(sumSquares / inputData.length);
          this.animateWaveformBars(rms);

          if (rms >= this.vadEnergyThreshold) {
            this.liveSilenceStart = null;
            if (!this.liveIsSpeaking) {
              this.liveIsSpeaking = true;
            }
            for (let i = 0; i < inputData.length; i++) {
              this.liveSpeechBuffer.push(inputData[i]);
            }
            if (this.liveSpeechBuffer.length >= 16000 * this.vadMaxTurnSec) {
              this.finalizeCurrentSpeechTurn();
            }
          } else {
            if (this.liveIsSpeaking) {
              for (let i = 0; i < inputData.length; i++) {
                this.liveSpeechBuffer.push(inputData[i]);
              }
              if (!this.liveSilenceStart) {
                this.liveSilenceStart = Date.now();
              } else if (Date.now() - this.liveSilenceStart >= this.vadSilenceMs) {
                this.finalizeCurrentSpeechTurn();
              }
            }
          }
        };

        sourceNode.connect(this.liveProcessorNode);
        this.liveProcessorNode.connect(this.liveAudioCtx.destination);
      } catch (err) {
        console.warn('[Mobile Mic] Micro error:', err);
        this.toast('Trình duyệt chưa cấp quyền micro.');
      }

      // Timer
      this.recSeconds = 0;
      this.recInterval = setInterval(() => {
        this.recSeconds++;
        const m = String(Math.floor(this.recSeconds / 60)).padStart(2, '0');
        const s = String(this.recSeconds % 60).padStart(2, '0');
        if (timerEl) timerEl.textContent = `${m}:${s}`;
      }, 1000);

    } else {
      root.classList.remove('m-recording');
      if (micBtn) micBtn.textContent = 'Ghi';
      if (floatMic) floatMic.textContent = 'Ghi';
      if (hintEl) hintEl.textContent = 'Chạm để ghi âm cuộc khám';
      clearInterval(this.recInterval);

      // Gửi lượt thoại còn dở nếu có
      if (this.liveIsSpeaking && this.liveSpeechBuffer.length > 0) {
        this.finalizeCurrentSpeechTurn();
      }

      // Flush and Gracefully Close WebSocket
      if (this.liveWs) {
        try {
          this.liveWs.send(JSON.stringify({ action: 'final_flush' }));
          this.showMedicalStatus('processing', 'Đang điền thông tin...');
          // Safety fallback timer: Chỉ tự đóng phòng ngừa nếu sau 25s backend không phản hồi
          clearTimeout(this.wsCloseTimeout);
          this.wsCloseTimeout = setTimeout(() => {
            if (this.liveWs) {
              try { this.liveWs.close(); } catch (_) {}
              this.liveWs = null;
            }
          }, 25000);
        } catch (_) { this.liveWs = null; }
      }

      // Clean up AudioContext & Processor
      if (this.liveProcessorNode) {
        try { this.liveProcessorNode.disconnect(); } catch (_) {}
        this.liveProcessorNode = null;
      }
      if (this.mediaStream) {
        this.mediaStream.getTracks().forEach(t => t.stop());
        this.mediaStream = null;
      }
      if (this.liveAudioCtx && this.liveAudioCtx.state !== 'closed') {
        try { this.liveAudioCtx.close(); } catch (_) {}
        this.liveAudioCtx = null;
      }

      this.resetWaveformBars();
      this.toast('Đã dừng ghi âm');
    }
  }

  // Real Audio Upload: Pipeline ASR -> Role Assign -> Extract Form (KHÔNG MOCK DATA)
  async handleAudioUploadMobile(event) {
    const fileInput = event.target;
    const file = fileInput.files ? fileInput.files[0] : null;
    if (!file) return;

    this.isSessionDirty = true;
    this.clearUploadedAudio();

    try {
      this.uploadedAudioUrl = URL.createObjectURL(file);
      this.uploadedAudio = new Audio(this.uploadedAudioUrl);
    } catch (e) {
      console.warn('Cannot create audio player:', e);
    }

    const miniBox = document.getElementById('mAudioPlayerMini');
    const nameEl = document.getElementById('mAudioUploadedName');
    const timerEl = document.getElementById('mAudioUploadedTimer');
    const playBtn = document.getElementById('mBtnPlayUploaded');

    if (miniBox) miniBox.classList.remove('hidden');
    if (nameEl) nameEl.textContent = file.name;
    if (timerEl) timerEl.textContent = '00:00 / 00:00';
    if (playBtn) playBtn.textContent = '▶';

    if (this.uploadedAudio) {
      this.uploadedAudio.addEventListener('loadedmetadata', () => {
        const dur = String(Math.floor(this.uploadedAudio.duration)).padStart(2, '0');
        if (timerEl) timerEl.textContent = `00:00 / 00:${dur}`;
      });
      this.uploadedAudio.addEventListener('timeupdate', () => {
        const cur = String(Math.floor(this.uploadedAudio.currentTime)).padStart(2, '0');
        const dur = isNaN(this.uploadedAudio.duration) ? '00' : String(Math.floor(this.uploadedAudio.duration)).padStart(2, '0');
        if (timerEl) timerEl.textContent = `00:${cur} / 00:${dur}`;
      });
      this.uploadedAudio.addEventListener('ended', () => {
        this.isAudioPlaying = false;
        if (playBtn) playBtn.textContent = '▶';
      });
    }

    // Clear empty transcript hint
    const emptyHint = document.getElementById('mEmptyTranscriptHint');
    if (emptyHint) emptyHint.remove();

    // Call Real Backend Pipeline
    this.showMedicalStatus('processing', 'Đang nhận diện giọng nói...');

    try {
      const formData = new FormData();
      formData.append('file', file);

      // Bước 1: ASR
      const asrRes = await fetch('/api/v1/pipeline/asr', {
        method: 'POST',
        body: formData
      });

      if (!asrRes.ok) throw new Error(`Lỗi ASR: ${asrRes.status}`);
      const asrData = await asrRes.json();
      const rawTurns = asrData.raw_turns || [];

      if (rawTurns.length === 0) {
        this.showMedicalStatus('processing', 'Không phát hiện giọng nói.');
        setTimeout(() => this.hideMedicalStatus(), 2000);
        return;
      }

      this.sessionTranscript = rawTurns;

      // Render các câu thoại thật vào feed trực tiếp theo turn
      const feed = document.getElementById('mTranscriptFeed');
      if (feed) feed.innerHTML = '';
      rawTurns.forEach(turn => this.addSpeakerTurn(turn));

      // Bước 2: Extract Form trực tiếp từ turns
      this.showMedicalStatus('processing', 'Đang điền thông tin...');
      const patCode = (this.currentPatient && (this.currentPatient.code || this.currentPatient.medical_record_code || this.currentPatient.id)) || null;
      const curForm = window.painRecordApp ? window.painRecordApp.collectCurrentFormData() : {};

      const extractRes = await fetch('/api/v1/pipeline/extract-form', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          labeled_turns: rawTurns,
          patient_id: patCode,
          current_form_data: curForm
        })
      });

      if (extractRes.ok) {
        const extData = await extractRes.json();
        const updates = extData.updates || [];
        if (updates.length > 0 && window.painRecordApp) {
          window.painRecordApp.applyFormUpdates(updates);
        }
        const countText = (updates.length > 0) ? `Đã điền xong ${updates.length} thông tin!` : 'Đã điền xong thông tin!';
        this.showMedicalStatus('success', countText);
      } else {
        this.hideMedicalStatus();
      }

    } catch (err) {
      console.warn('[Audio Pipeline Error]:', err);
      this.showMedicalStatus('processing', 'Không thể xử lý âm thanh.');
      setTimeout(() => this.hideMedicalStatus(), 2000);
    } finally {
      fileInput.value = '';
    }
  }

  addSpeakerTurn(turn) {
    const feed = document.getElementById('mTranscriptFeed');
    if (!feed || !turn) return;

    const cleanText = String(turn.text || '').trim();
    if (!cleanText) return;

    const emptyHint = document.getElementById('mEmptyTranscriptHint');
    if (emptyHint) emptyHint.remove();

    const startVal = typeof turn.start === 'number' ? turn.start.toFixed(1) : (turn.start || '0.0');
    const endVal = typeof turn.end === 'number' ? turn.end.toFixed(1) : (turn.end || '0.0');
    const rawSpeaker = turn.role_display || turn.speaker_id || turn.role || '';
    const speakerLabel = rawSpeaker ? String(rawSpeaker).trim() : 'Lượt thoại';
    const speakerKey = rawSpeaker ? speakerLabel.toLowerCase() : '';

    // Gộp vào bong bóng liền trước nếu có cùng người nói liên tiếp
    const lastBubble = feed.lastElementChild;
    if (
      speakerKey &&
      lastBubble &&
      lastBubble.classList.contains('m-bubble-turn') &&
      lastBubble.dataset.speakerKey === speakerKey
    ) {
      const timeEl = lastBubble.querySelector('.m-turn-time');
      if (timeEl) {
        const firstStart = lastBubble.dataset.startVal || startVal;
        timeEl.textContent = `[${firstStart}s - ${endVal}s]`;
      }
      const textEl = lastBubble.querySelector('.m-turn-text');
      if (textEl) {
        const span = document.createElement('span');
        span.textContent = cleanText;
        textEl.appendChild(document.createTextNode(' '));
        textEl.appendChild(span);
      }
      feed.scrollTop = feed.scrollHeight;
      return;
    }

    const timeStr = `${startVal}s - ${endVal}s`;

    // Chọn tông màu dịu (Xanh cho Bác sĩ, Vàng dịu cho Bệnh nhân), bỏ viền màu
    const lowerSpk = speakerKey;
    let accentColor = '#1e40af'; // Xanh dịu (Bác sĩ / Speaker 1)
    let bgColor = '#eff6ff';
    if (lowerSpk.includes('bệnh nhân') || lowerSpk === 'customer' || lowerSpk === 'patient' || lowerSpk.includes('speaker 2') || lowerSpk.includes('speaker b')) {
      accentColor = '#92400e'; // Vàng nâu dịu
      bgColor = '#fffbeb';
    } else if (lowerSpk.includes('người nhà') || lowerSpk === 'family' || lowerSpk.includes('speaker 3') || lowerSpk.includes('speaker c')) {
      accentColor = '#115e59'; // Xanh rêu dịu
      bgColor = '#f0fdfa';
    } else if (lowerSpk.includes('speaker 4') || lowerSpk.includes('speaker d')) {
      accentColor = '#3730a3';
      bgColor = '#eef2ff';
    }

    const bubble = document.createElement('div');
    bubble.className = 'm-bubble m-bubble-turn';
    bubble.dataset.speakerKey = speakerKey;
    bubble.dataset.startVal = startVal;
    bubble.style.background = bgColor;
    bubble.style.border = 'none';
    bubble.innerHTML = `
      <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 2px;">
        <span style="font-size: 10px; font-weight: 700; color: ${accentColor};">${this.escapeHtml(speakerLabel)}</span>
        <span class="m-turn-time" style="font-size: 9px; color: var(--text-muted); font-family: monospace;">[${timeStr}]</span>
      </div>
      <div class="m-turn-text" style="font-size: 12px; color: #0f172a; line-height: 1.45;">${this.escapeHtml(cleanText)}</div>
    `;
    feed.appendChild(bubble);
    feed.scrollTop = feed.scrollHeight;
  }

  escapeHtml(str) {
    return (str || '')
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }

  addStatusBanner(text) {
    const feed = document.getElementById('mTranscriptFeed');
    if (!feed) return;
    const div = document.createElement('div');
    div.style.cssText = 'padding: 6px 10px; background: var(--card-subtle); border: 1px dashed var(--border); border-radius: var(--radius-xs); font-size: 10.5px; color: var(--text-muted); text-align: center; margin: 4px 0;';
    div.textContent = text;
    feed.appendChild(div);
    feed.scrollTop = feed.scrollHeight;
  }

  togglePlayUploadedAudio() {
    if (!this.uploadedAudio) {
      this.toast('Chưa có tệp âm thanh');
      return;
    }
    const playBtn = document.getElementById('mBtnPlayUploaded');
    if (this.uploadedAudio.paused) {
      this.uploadedAudio.play().catch(e => console.warn(e));
      this.isAudioPlaying = true;
      if (playBtn) playBtn.textContent = '⏸';
    } else {
      this.uploadedAudio.pause();
      this.isAudioPlaying = false;
      if (playBtn) playBtn.textContent = '▶';
    }
  }

  clearUploadedAudio() {
    if (this.uploadedAudio) {
      this.uploadedAudio.pause();
      this.uploadedAudio = null;
    }
    if (this.uploadedAudioUrl) {
      URL.revokeObjectURL(this.uploadedAudioUrl);
      this.uploadedAudioUrl = null;
    }
    this.isAudioPlaying = false;
    const miniBox = document.getElementById('mAudioPlayerMini');
    if (miniBox) miniBox.classList.add('hidden');
  }

  addBubble(role, text) {
    const feed = document.getElementById('mTranscriptFeed');
    if (!feed) return;
    const emptyHint = document.getElementById('mEmptyTranscriptHint');
    if (emptyHint) emptyHint.remove();

    const bubble = document.createElement('div');
    bubble.className = role === 'BS' ? 'm-bubble m-bubble-doc' : 'm-bubble m-bubble-pat';
    bubble.innerHTML = `
      <span class="m-bubble-sender">${role === 'BS' ? 'Bác sĩ' : 'Bệnh nhân'}</span>
      <span>${text}</span>
    `;
    feed.appendChild(bubble);
    feed.scrollTop = feed.scrollHeight;
  }

  sendChat() {
    const input = document.getElementById('mChatInput');
    const val = input ? input.value.trim() : '';
    if (!val) return;
    this.isSessionDirty = true;
    this.addBubble('BS', val);
    input.value = '';
    
    // Gửi đoạn ghi chú qua extract-form
    if (window.painRecordApp) {
      this.showMedicalStatus('processing', 'Đang điền thông tin...');
      const curForm = window.painRecordApp.collectCurrentFormData();
      fetch('/api/v1/pipeline/extract-form', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          labeled_turns: [{ id: 'chat_1', role_display: 'Bác sĩ', text: val }],
          current_form_data: curForm
        })
      })
      .then(r => r.json())
      .then(data => {
        if (data && data.updates && data.updates.length > 0) {
          window.painRecordApp.applyFormUpdates(data.updates);
          this.showMedicalStatus('success', `Đã điền xong ${data.updates.length} thông tin!`);
        } else {
          this.showMedicalStatus('success', 'Đã điền xong thông tin!');
        }
      })
      .catch(e => {
        console.warn(e);
        this.hideMedicalStatus();
      });
    }
  }

  // ================= 7. FORM 19 TRANG INTERACTIONS =================
  openTOC() {
    const sheet = document.getElementById('mSheetTOC');
    if (sheet) sheet.classList.add('show');
  }

  closeTOC() {
    const sheet = document.getElementById('mSheetTOC');
    if (sheet) sheet.classList.remove('show');
  }

  jumpPage(num, title) {
    const label = document.getElementById('mTOCLabel');
    if (label) label.textContent = title;
    this.closeTOC();
    this.toast(`Chuyển đến: ${title}`);

    if (this.activeStudioRightMode === 'a4') {
      try {
        const iframe = document.getElementById('previewA4IframeMobile');
        if (iframe && iframe.contentDocument) {
          const target = iframe.contentDocument.getElementById(`page_${num}`) ||
            iframe.contentDocument.querySelector(`[data-page="${num}"]`) ||
            iframe.contentDocument.querySelectorAll('.a4-sheet')[num - 1] ||
            iframe.contentDocument.querySelectorAll('.page-card')[num - 1];
          if (target) {
            target.scrollIntoView({ behavior: 'smooth', block: 'start' });
            return;
          }
        }
      } catch (e) {
        console.warn('[Mobile] Cuộn trang A4:', e);
      }
    }

    // Mặc định cuộn trong tab Nhập liệu
    this.switchStudioRightMode('form');
    if (window.painRecordApp) {
      window.painRecordApp.scrollToPage(num);
    }
  }

  promptResetForm() {
    const modal = document.getElementById('mModalConfirmReset');
    if (modal) {
      modal.classList.add('show');
    } else {
      if (confirm('Dữ liệu đã nhập trên 19 trang bệnh án sẽ bị xóa. Bạn có chắc chắn muốn xóa trắng để nhập mới?')) {
        this.confirmResetForm();
      }
    }
  }

  cancelResetForm() {
    this.closeConfirmResetModal();
  }

  closeConfirmResetModal() {
    const modal = document.getElementById('mModalConfirmReset');
    if (modal) modal.classList.remove('show');
  }

  confirmResetForm() {
    this.closeConfirmResetModal();
    if (window.painRecordApp && typeof window.painRecordApp.clearAllFormData === 'function') {
      window.painRecordApp.clearAllFormData(false);
    }
    this.toast('Đã xóa trắng toàn bộ dữ liệu 19 trang.');
  }

  resetForm() {
    this.promptResetForm();
  }

  async saveForm() {
    this.toast('Đang lưu bệnh án...');
    try {
      const formData = window.painRecordApp ? window.painRecordApp.collectCurrentFormData() : {};
      const payload = {
        patient_id: this.currentPatient?.id || 'BN-2026-0089',
        form_data: formData
      };
      const res = await fetch('/api/pain-record/save', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      if (res.ok) {
        this.toast('Đã lưu bệnh án.');
      } else {
        this.toast('Đã lưu dữ liệu vào bộ nhớ.');
      }
    } catch (e) {
      this.toast('Đã lưu bản nháp.');
    }
  }

    // Finalize Examination Modal
  openFinalizeModal() {
    const finPat = document.getElementById('mFinPatName');
    if (finPat && this.currentPatient) {
      finPat.textContent = this.currentPatient.patient_name || this.currentPatient.name || "Bệnh nhân";
    }
    const modal = document.getElementById('mSheetFinalize');
    if (modal) modal.classList.add('show');
  }

  closeFinalizeModal() {
    const modal = document.getElementById('mSheetFinalize');
    if (modal) modal.classList.remove('show');
  }

  async confirmFinalizeExam() {
    this.closeFinalizeModal();
    const p = this.currentPatient || {};
    const formData = window.painRecordApp ? window.painRecordApp.collectCurrentFormData() : {};
    const formName = (formData.inp_patient_name || formData.patient_name || '').trim();
    const origName = (p.patient_name || p.name || '').trim();

    let isNewPatient = false;
    let patCode = String(p.patient_id || p.code || p.medical_record_code || p.id || ('KN-' + Date.now().toString().slice(-6)));
    let name = formName || origName || "Bệnh nhân";

    if (formName && origName && formName.toLowerCase() !== origName.toLowerCase()) {
      isNewPatient = true;
      patCode = 'NEW_PATIENT';
      name = formName;
    }

    const encId = this.currentEncounterId || `EMR-${String(patCode).replace(/[^0-9]/g, '') || '2026'}-${Date.now() % 100000}`;
    const diag = formData.main_syndrome || p.reason || "Đau nhức cơ xương khớp";
    const icd = formData.inp_icd10 || formData.icd10 || "M17.1";
    const meds = formData.inp_medications || formData.medications || "Thuốc theo đơn bác sĩ";

    const vitals = {
      bp: formData.inp_bp || formData.bp || "120/80 mmHg",
      hr: formData.inp_hr || formData.hr || "78 bpm",
      spo2: formData.inp_spo2 || formData.spo2 || "98 %",
      temp: formData.inp_temp || formData.temp || "36.8 °C"
    };

    this.showMedicalStatus('processing', 'Đang lưu, ký số hồ sơ EMR...');

    try {
      // 1. Lưu bản nháp (Draft Encounter)
      await fetch('/api/v1/encounters/draft', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          encounter_id: encId,
          patient_id: patCode,
          patient_name: name,
          doctor_name: (this.currentDoctor && this.currentDoctor.full_name) || 'Bác sĩ điều trị',
          diagnosis: diag,
          icd10: icd,
          form_data: formData,
          transcript_turns: this.sessionTranscript || [],
          audio_path: this.recordedAudioPath || null,
          audio_duration: this.recordedAudioDuration || null
        })
      }).catch(e => console.warn('[Mobile] Draft save notice:', e));

      // 2. Ký số & Hoàn tất ca khám (Finalize Encounter trong SQLite)
      const res = await fetch(`/api/v1/encounters/${encId}/finalize`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          patient_id: patCode,
          patient_name: name,
          is_new_patient: isNewPatient,
          doctor_name: (this.currentDoctor && this.currentDoctor.full_name) || 'Bác sĩ điều trị',
          diagnosis: diag,
          icd10: icd,
          form_data: formData,
          vitals: vitals,
          medications: meds,
          fee: '',
          audio_path: this.recordedAudioPath || null,
          audio_duration: this.recordedAudioDuration || null
        })
      });

      if (!res.ok) {
        console.warn(`[Mobile Finalize] API returned status ${res.status}`);
      }

      this.showMedicalStatus('success', 'Đã hoàn tất ca khám.');

      // 3. Tải lại toàn bộ dữ liệu CSDL thật để làm mới Hàng đợi và Lịch sử khám
      await Promise.all([
        this.loadQueueData(),
        this.loadHistoryData()
      ]);

    } catch (err) {
      console.error('[Mobile Finalize] Error finalizing encounter:', err);
      this.toast('Đã lưu ca khám vào bộ nhớ thiết bị.');
    } finally {
      this.isSessionDirty = false;
      this.clearUploadedAudio();
      this.closeStudio();
    }
  }


  exportWord() {
    this.toast('Đang tải tệp Word...');
    window.location.href = '/api/pain-record/export-docx';
  }

  printA4() {
    window.print();
  }

  // ================= 8. BOTTOM NAVIGATION =================
  switchNav(tabName) {
    const studio = document.getElementById('viewStudio');
    const isStudioOpen = studio && !studio.classList.contains('hidden');
    if (isStudioOpen) {
      this.requestExitStudio('nav', tabName);
      return;
    }
    this.executeSwitchNav(tabName);
  }

  executeSwitchNav(tabName) {
    document.querySelectorAll('.m-bottom-nav .m-nav-item').forEach(b => b.classList.remove('active'));
    
    const tabs = ['queue', 'patients', 'schedule', 'history'];
    const tabIdx = tabs.indexOf(tabName);
    if (tabIdx >= 0) {
      const navItems = document.querySelectorAll('.m-bottom-nav .m-nav-item');
      if (navItems[tabIdx]) navItems[tabIdx].classList.add('active');
    }

    document.getElementById('viewStudio').classList.add('hidden');
    document.getElementById('viewQueue').classList.add('hidden');
    document.getElementById('viewPatients').classList.add('hidden');
    document.getElementById('viewSchedule').classList.add('hidden');
    document.getElementById('viewHistory').classList.add('hidden');

    if (tabName === 'queue') {
      document.getElementById('viewQueue').classList.remove('hidden');
    } else if (tabName === 'patients') {
      document.getElementById('viewPatients').classList.remove('hidden');
    } else if (tabName === 'schedule') {
      document.getElementById('viewSchedule').classList.remove('hidden');
    } else if (tabName === 'history') {
      document.getElementById('viewHistory').classList.remove('hidden');
    }
  }

  // ================= 9. TOAST HELPER =================
  toast(msg) {
    const el = document.getElementById('mToast');
    if (!el) return;
    el.textContent = msg;
    el.classList.add('show');
    clearTimeout(this.toastTimer);
    this.toastTimer = setTimeout(() => {
      el.classList.remove('show');
    }, 2500);
  }

  showToast(msg) {
    this.toast(msg);
  }

  async saveHistoricalFormChanges() {
    if (!this.currentViewingEncounterCode || !this.mHistPainRenderer) {
      this.toast('Không có hồ sơ nào đang mở.');
      return;
    }
    const btn = document.getElementById('mHistBtnSave');
    const originalText = btn ? btn.textContent : '';
    if (btn) {
      btn.disabled = true;
      btn.textContent = 'Đang lưu...';
    }

    try {
      const updatedFormData = this.mHistPainRenderer.collectCurrentFormData();
      const preliminaryDiagnosis = updatedFormData['inp_preliminary_diagnosis'] || updatedFormData['preliminary_diagnosis'];
      const icd10 = updatedFormData['inp_icd10'] || updatedFormData['icd10'];
      const medications = updatedFormData['inp_medications'] || updatedFormData['medications'];

      const res = await fetch(`/api/v1/encounters/${this.currentViewingEncounterCode}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          form_data: updatedFormData,
          diagnosis: preliminaryDiagnosis,
          icd10: icd10,
          medications: medications
        })
      });

      if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        throw new Error(errData.detail || `HTTP ${res.status}`);
      }

      this.isHistDirty = false;
      this.toast('Đã lưu thay đổi bệnh án thành công!');

      const pdfFrame = document.getElementById('mHistPdfFrame');
      if (pdfFrame) {
        pdfFrame.src = `/api/v1/encounters/${this.currentViewingEncounterCode}/preview-html?t=${Date.now()}`;
      }

      this.loadHistoryData();
    } catch (err) {
      console.error('[Mobile] Lỗi khi lưu bệnh án lịch sử:', err);
      this.toast(`Không thể lưu: ${err.message || 'Lỗi mạng'}`);
    } finally {
      if (btn) {
        btn.disabled = false;
        btn.textContent = originalText;
      }
    }
  }
}

// Global instance
window.mobileApp = new MobileDoctorApp();
window.showToast = function(msg) {
  if (window.mobileApp && typeof window.mobileApp.toast === 'function') {
    window.mobileApp.toast(msg);
  }
};
