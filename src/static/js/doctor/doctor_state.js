/**
 * Doctor Portal - State & Data Synchronization Manager (SQLite REST API Client)
 */

let isExamMicOn = false;
let isCollapsed = false;
let nextPatientIdNum = 95;
let queueCount = 0;
let currentIntakeSource = 'queue';
let currentActiveProfileCode = 'BN-2026-089';
let selectedExistingPatientCode = null;
let activeHistoryPatientCode = 'BN-2026-089';

// Global HTML Escaper utility
function escapeHtml(str) {
  if (str === null || str === undefined) return '';
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#039;');
}
window.escapeHtml = escapeHtml;

// In-memory Cache Stores (Được đồng bộ tự động từ Backend SQLite)
let patientDatabase = {};
let patientHistoryDatabase = {};
let queueDatabase = [];
let appointmentsDatabase = [];

/**
 * ==============================================================================
 * CENTRAL DATA MANAGER (API SYNCHRONIZATION)
 * ==============================================================================
 */
const DataManager = {
  currentDoctor: window.CURRENT_DOCTOR || (function() {
    try { return JSON.parse(localStorage.getItem('mediai_current_doctor')); } catch(e) { return null; }
  })() || {
    full_name: 'Bác sĩ điều trị',
    short_name: 'BS. Trực',
    department: 'Khoa Nội Tổng Quát',
    room: 'Phòng khám'
  },

  async fetchCurrentDoctor() {
    try {
      const res = await fetch('/api/v1/auth/me');
      if (res.ok) {
        const data = await res.json();
        if (data.user) {
          this.currentDoctor = data.user;
          localStorage.setItem('mediai_current_doctor', JSON.stringify(data.user));
          this.renderDoctorHeader();
        }
      }
    } catch (e) {
      console.warn('[DataManager] fetchCurrentDoctor:', e);
    }
  },

  renderDoctorHeader() {
    const doc = this.currentDoctor;
    if (!doc) return;
    const nameEl = document.getElementById('sidebarDoctorName');
    const deptEl = document.getElementById('sidebarDoctorDept');
    const avEl = document.getElementById('sidebarDoctorAvatar');
    const boxEl = document.getElementById('sidebarDoctorBox');

    if (nameEl) nameEl.textContent = doc.full_name;
    if (deptEl) deptEl.textContent = doc.department || 'Khoa Nội Tổng Quát';
    if (boxEl) boxEl.title = doc.full_name;
    if (avEl) avEl.textContent = doc.short_name ? doc.short_name.slice(0, 2) : 'BS';
  },

  // 1. Tải danh sách bệnh nhân EMR (mặc định chỉ tải hồ sơ đầy đủ)
  async fetchPatients(search = '', gender = 'all', allergy = 'all', profileStatus = 'complete') {
    try {
      const params = new URLSearchParams();
      if (search) params.append('search', search);
      if (gender && gender !== 'all') params.append('gender', gender);
      if (allergy && allergy !== 'all') params.append('allergy', allergy);
      if (profileStatus) params.append('profile_status', profileStatus);

      const res = await fetch(`/api/v1/patients/?${params.toString()}`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const list = await res.json();

      // Cập nhật vào cache
      list.forEach(p => {
        patientDatabase[p.id] = {
          code: p.id,
          name: p.name,
          gender: p.gender,
          profile_status: p.profile_status || 'complete',
          dob: p.dob,
          age: `${p.age || 40} tuổi`,
          phone: p.phone,
          cccd: p.cccd,
          email: p.email,
          blood: p.blood_type || 'O+',
          bhyt: p.insurance_code,
          job: p.job,
          ethnic: p.ethnic || 'Kinh',
          country: p.country || 'Việt Nam',
          city: p.city || 'Hà Nội',
          ward: p.ward,
          address: p.address,
          relName: p.rel_name,
          relPhone: p.rel_phone,
          relRelation: p.rel_relation || 'Vợ/Chồng',
          relDob: p.rel_dob,
          relGender: p.rel_gender || 'Nữ',
          relAddress: p.rel_address,
          fee: '150.000 ₫',
          reason: 'Khám sức khỏe tổng quát',
          symptoms: '',
          allergy: p.allergies || 'Không có',
          bp: p.vitals?.bp || '120/80',
          hr: p.vitals?.hr || '78 bpm',
          spo2: p.vitals?.spo2 || '98 %',
          temp: p.vitals?.temp || '36.8 °C',
          height: p.vitals?.height || '170',
          weight: p.vitals?.weight || '65',
          bmi: p.vitals?.bmi || '22.5 - Bình thường',
          encounters_count: p.encounters_count || 0
        };
      });

      return list;
    } catch (err) {
      console.warn('[DataManager] fetchPatients error:', err);
      return [];
    }
  },

  // 2. Tải danh sách Hàng Đợi Khám hôm nay
  async fetchQueue() {
    try {
      const res = await fetch('/api/v1/queue/');
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      queueDatabase = data.items || [];
      queueCount = data.kpi?.waiting || 0;
      return data;
    } catch (err) {
      console.warn('[DataManager] fetchQueue error:', err);
      return { kpi: { waiting: 0, in_progress: 0, completed: 0, avg_time: '8.5' }, items: [] };
    }
  },

  // 3. Tải lịch sử ca khám EMR
  async fetchEncounters(patientId = null, icd10 = 'all', status = 'all') {
    try {
      const params = new URLSearchParams();
      if (patientId) params.append('patient_id', patientId);
      if (icd10 && icd10 !== 'all') params.append('icd10', icd10);
      if (status && status !== 'all') params.append('status', status);

      const res = await fetch(`/api/v1/encounters/?${params.toString()}`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const list = await res.json();

      // Gom theo bệnh nhân để phục vụ modal lịch sử
      list.forEach(e => {
        const pId = e.patient_id;
        if (!patientHistoryDatabase[pId]) {
          patientHistoryDatabase[pId] = [];
        }
        const existingIdx = patientHistoryDatabase[pId].findIndex(x => x.id === e.id);
        const item = {
          id: e.id,
          date: e.visit_date ? e.visit_date.replace('T', ' ').substring(0, 16) : 'Hôm nay',
          doctor: e.doctor_name || 'BS. Nguyễn Minh Tuấn',
          reason: e.reason || 'Khám lâm sàng',
          symptoms: e.symptoms || '',
          diagnosis: e.diagnosis || 'Hoàn tất ca khám',
          icd: e.icd10 || 'Z00',
          bp: e.vitals_parsed?.bp || '120/80 mmHg',
          hr: e.vitals_parsed?.hr || '78 bpm',
          spo2: e.vitals_parsed?.spo2 || '98%',
          temp: e.vitals_parsed?.temp || '36.8 °C',
          meds: e.medications || 'Theo chỉ định bác sĩ',
          fee: e.fee || '150.000 ₫',
          audioDuration: e.audio_duration || '00:00',
          audioPath: e.audio_path,
          status: e.status === 'signed' ? 'Đã ký số' : 'Bản nháp'
        };
        if (existingIdx >= 0) {
          patientHistoryDatabase[pId][existingIdx] = item;
        } else {
          patientHistoryDatabase[pId].push(item);
        }
      });

      return list;
    } catch (err) {
      console.warn('[DataManager] fetchEncounters error:', err);
      return [];
    }
  },

  // 4. Tải lịch hẹn
  async fetchAppointments(date = 'all', status = 'all', specialty = 'all') {
    try {
      const params = new URLSearchParams();
      if (date && date !== 'all') params.append('date', date);
      if (status && status !== 'all') params.append('status', status);
      if (specialty && specialty !== 'all') params.append('specialty', specialty);

      const res = await fetch(`/api/v1/appointments/?${params.toString()}`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const list = await res.json();
      appointmentsDatabase = list;
      return list;
    } catch (err) {
      console.warn('[DataManager] fetchAppointments error:', err);
      return [];
    }
  },

  // 5. Khởi tạo toàn bộ dữ liệu ban đầu
  async loadAllInitialData(retryCount = 0) {
    console.log(`[DataManager] 🚀 Đang đồng bộ toàn bộ dữ liệu từ CSDL SQLite (lần ${retryCount + 1})...`);
    try {
      const [patientsData, queueData, encountersData, apptsData] = await Promise.all([
        this.fetchPatients(),
        this.fetchQueue(),
        this.fetchEncounters(),
        this.fetchAppointments()
      ]);

      const hasData = (queueData && queueData.items && queueData.items.length > 0) || (patientsData && patientsData.length > 0);

      // Nếu fetch rỗng trong 3 lần đầu (server có thể đang bận khởi tạo/nạp model AI)
      if (!hasData && retryCount < 3) {
        console.warn(`[DataManager] ⏳ Server có thể đang khởi động model, tự động thử lại sau 2.5s... (lần ${retryCount + 1}/3)`);
        setTimeout(() => this.loadAllInitialData(retryCount + 1), 2500);
        return;
      }

      // Render các view nếu hàm render tương ứng đã sẵn sàng
      if (typeof window.renderQueueTable === 'function') {
        window.renderQueueTable(queueData.items, queueData.kpi);
      }
      if (typeof window.renderPatientsTable === 'function') {
        window.renderPatientsTable(patientsData);
      }
      if (typeof window.renderHistoryTable === 'function') {
        window.renderHistoryTable(encountersData);
      }
      if (typeof window.renderScheduleTable === 'function') {
        window.renderScheduleTable(apptsData);
      }

      // Cập nhật thông tin bác sĩ lên header/sidebar
      this.renderDoctorHeader();

      console.log(`[DataManager] ✅ Đồng bộ thành công: ${patientsData.length} bệnh nhân, ${queueData.items.length} lượt đợi, ${encountersData.length} ca khám, ${apptsData.length} lịch hẹn.`);
    } catch (err) {
      console.error('[DataManager] ❌ Lỗi khởi tạo dữ liệu:', err);
      if (retryCount < 3) {
        setTimeout(() => this.loadAllInitialData(retryCount + 1), 2500);
      } else {
        const tbody = document.getElementById('queueTableBody');
        if (tbody) {
          tbody.innerHTML = `
            <tr>
              <td colspan="7" class="px-5 py-6 text-center text-rose-500 text-xs">
                <span class="material-symbols-outlined text-2xl text-rose-500 mb-1">error</span>
                <div class="font-bold">Không thể kết nối với máy chủ MediAI.</div>
                <div class="text-[11px] text-on-surface-variant mt-1">Vui lòng đảm bảo server 'python main.py' đã khởi động xong.</div>
                <button onclick="DataManager.loadAllInitialData(0)" class="mt-2.5 px-3 py-1 bg-primary text-on-primary rounded-lg text-xs font-bold hover:bg-primary-container cursor-pointer">
                  Thử lại ngay
                </button>
              </td>
            </tr>
          `;
        }
      }
    }
  }
};

function getCurrentDoctorName() {
  if (window.DataManager && window.DataManager.currentDoctor && window.DataManager.currentDoctor.full_name) {
    return window.DataManager.currentDoctor.full_name;
  }
  const local = localStorage.getItem('mediai_current_doctor');
  if (local) {
    try {
      const parsed = JSON.parse(local);
      if (parsed.full_name) return parsed.full_name;
    } catch (e) {}
  }
  return 'BS. Nguyễn Minh Tuấn';
}
window.getCurrentDoctorName = getCurrentDoctorName;

window.DataManager = DataManager;
window.patientDatabase = patientDatabase;
window.patientHistoryDatabase = patientHistoryDatabase;

