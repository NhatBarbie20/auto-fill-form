/**
 * Doctor Portal - Schedule & Appointment Booking Controller (Dynamic SQLite Sync)
 */

let selectedApptPatientCode = null;

function renderScheduleTable(appointments) {
  const tbody = document.getElementById('scheduleTableBody');
  if (!tbody) return;

  if (!appointments || appointments.length === 0) {
    tbody.innerHTML = `
      <tr>
        <td colspan="7" class="px-4 py-8 text-center text-on-surface-variant text-xs">
          <span class="material-symbols-outlined text-2xl text-outline mb-1">event_busy</span>
          <div>Không có lịch hẹn nào phù hợp với bộ lọc hiện tại.</div>
        </td>
      </tr>
    `;
    return;
  }

  tbody.innerHTML = appointments.map(a => {
    const patName = a.patient_name || 'Bệnh Nhân';
    const patMeta = `${a.patient_age || 40}T • ${a.patient_gender || 'Nam'} • ${a.patient_phone || ''}`;
    const isConfirmed = a.status === 'confirmed';
    const isPending = a.status === 'pending';
    const isDone = a.status === 'done';
    const isCancelled = a.status === 'cancelled';

    let statusBadge = `<span class="bg-primary-fixed/60 text-primary text-[10px] font-bold px-2 py-0.5 rounded-full inline-block">Đã xác nhận</span>`;
    if (isPending) {
      statusBadge = `<span class="bg-amber-100 text-amber-800 text-[10px] font-bold px-2 py-0.5 rounded-full inline-block">Chờ xác nhận</span>`;
    } else if (isDone) {
      statusBadge = `<span class="bg-emerald-100 text-emerald-800 text-[10px] font-bold px-2 py-0.5 rounded-full inline-block">Đã khám</span>`;
    } else if (isCancelled) {
      statusBadge = `<span class="bg-error-container/30 text-error text-[10px] font-bold px-2 py-0.5 rounded-full inline-block">Đã hủy</span>`;
    }

    return `
      <tr class="hover:bg-surface-container-low transition-colors" data-date="${a.appt_date}" data-status="${a.status}" data-spec="${a.specialty}">
        <td class="px-4 py-3 font-mono font-bold text-primary">
          <div>${a.appt_time}</div>
          <div class="text-[10px] text-on-surface-variant font-normal">${a.appt_date}</div>
        </td>
        <td class="px-4 py-3">
          <div class="font-bold text-on-surface text-sm">${escapeHtml(patName)}</div>
          <div class="text-[10px] text-on-surface-variant">${a.patient_id} • ${patMeta}</div>
        </td>
        <td class="px-4 py-3 text-on-surface-variant">${escapeHtml(a.reason || 'Khám định kỳ')}</td>
        <td class="px-4 py-3 font-medium text-on-surface">
          <div>${escapeHtml(a.doctor_name || (typeof getCurrentDoctorName === 'function' ? getCurrentDoctorName() : 'Bác sĩ điều trị'))}</div>
          <div class="text-[10px] text-primary font-bold uppercase">${a.specialty || 'respiratory'}</div>
        </td>
        <td class="px-4 py-3 font-bold text-primary font-mono">${a.fee || '150.000 ₫'}</td>
        <td class="px-4 py-3">${statusBadge}</td>
        <td class="px-4 py-3 text-right">
          <div class="flex items-center justify-end gap-1.5">
            ${!isDone && !isCancelled ? `
              <button onclick="quickAddPatientToQueue('${a.patient_id}')" class="bg-primary hover:bg-primary-container text-on-primary px-2.5 py-1 rounded-lg text-xs font-bold transition-all flex items-center gap-1 shadow-2xs" title="Đưa ngay vào hàng đợi khám">
                <span class="material-symbols-outlined text-xs">login</span>
                <span>Tiếp Đón</span>
              </button>
              <button onclick="cancelAppointmentItem('${a.id}')" class="text-error hover:bg-error-container/30 p-1 rounded-lg transition-colors" title="Hủy lịch hẹn">
                <span class="material-symbols-outlined text-sm">cancel</span>
              </button>
            ` : `
              <button onclick="openPatientExamHistory('${a.patient_id}')" class="text-on-surface-variant hover:text-primary p-1.5 rounded-lg hover:bg-surface-container" title="Xem hồ sơ">
                <span class="material-symbols-outlined text-base">visibility</span>
              </button>
            `}
          </div>
        </td>
      </tr>
    `;
  }).join('');
}
window.renderScheduleTable = renderScheduleTable;

function openNewAppointmentModal() {
  selectedApptPatientCode = null;
  document.getElementById('inp_appt_search_pat').value = '';
  document.getElementById('apptPatientDropdown').style.display = 'none';
  document.getElementById('apptPatientNotFoundAlert').style.display = 'none';
  document.getElementById('apptSelectedPatCard').style.display = 'none';
  document.getElementById('inp_appt_date').value = new Date().toISOString().substring(0, 10);
  document.getElementById('inp_appt_reason').value = '';
  document.getElementById('modalNewAppt').style.display = 'flex';
  setTimeout(() => document.getElementById('inp_appt_search_pat').focus(), 80);
}

function onSearchApptPatient(query) {
  const q = query.trim().toLowerCase();
  const dropdown = document.getElementById('apptPatientDropdown');
  const notFoundAlert = document.getElementById('apptPatientNotFoundAlert');
  const notFoundText = document.getElementById('apptNotFoundText');

  if (!q) {
    dropdown.style.display = 'none';
    notFoundAlert.style.display = 'none';
    return;
  }

  const matches = Object.values(patientDatabase).filter(p => 
    (p.name && p.name.toLowerCase().includes(q)) || 
    (p.phone && p.phone.includes(q)) || 
    (p.code && p.code.toLowerCase().includes(q))
  );

  if (matches.length === 0) {
    dropdown.style.display = 'none';
    notFoundText.textContent = `Không tìm thấy bệnh nhân nào khớp với "${query}" trong hệ thống!`;
    notFoundAlert.style.display = 'block';
    return;
  }

  notFoundAlert.style.display = 'none';
  dropdown.innerHTML = matches.map(p => `
    <div onclick="selectApptPatient('${p.code}')" class="p-2.5 hover:bg-surface-container flex items-center justify-between cursor-pointer transition-colors">
      <div class="flex items-center gap-2.5">
        <div class="w-7 h-7 rounded-full bg-primary-fixed text-primary flex items-center justify-center font-bold text-xs shrink-0">${(p.name || 'B').charAt(0)}</div>
        <div>
          <div class="font-bold text-on-surface text-xs">${escapeHtml(p.name)}</div>
          <div class="text-[10px] text-on-surface-variant">${p.age || '45T'} • ${p.gender || 'Nam'} • ${p.phone || 'Chưa có SĐT'}</div>
        </div>
      </div>
      <div class="text-right">
        <span class="font-mono text-[10px] font-bold text-primary">${p.code}</span>
        <div class="text-[9px] text-outline">${escapeHtml(p.city || 'Hà Nội')}</div>
      </div>
    </div>
  `).join('');
  dropdown.style.display = 'block';
}

function selectApptPatient(code) {
  const p = patientDatabase[code];
  if (!p) return;

  selectedApptPatientCode = code;
  document.getElementById('apptPatientDropdown').style.display = 'none';
  document.getElementById('apptPatientNotFoundAlert').style.display = 'none';
  document.getElementById('inp_appt_search_pat').value = '';

  document.getElementById('apptSelPatAvatar').textContent = (p.name || 'B').charAt(0);
  document.getElementById('apptSelPatName').textContent = p.name;
  document.getElementById('apptSelPatMeta').textContent = `${p.code} • ${p.age || '48 tuổi'} • ${p.gender || 'Nam'} • ${p.phone || ''}`;
  document.getElementById('apptSelectedPatCard').style.display = 'flex';
}

function clearSelectedApptPatient() {
  selectedApptPatientCode = null;
  document.getElementById('apptSelectedPatCard').style.display = 'none';
  document.getElementById('inp_appt_search_pat').focus();
}

function routeToNewPatientFromAppt() {
  closeModal('modalNewAppt');
  openComprehensiveIntakeModal('queue');
  showToast('Đang mở biểu mẫu tiếp nhận bệnh nhân mới...');
}

async function submitNewAppointment() {
  if (!selectedApptPatientCode) {
    alert('Vui lòng tìm kiếm và chọn bệnh nhân cho lịch hẹn khám!');
    document.getElementById('inp_appt_search_pat').focus();
    return;
  }

  const payload = {
    patient_id: selectedApptPatientCode,
    appt_date: document.getElementById('inp_appt_date').value || new Date().toISOString().substring(0, 10),
    appt_time: document.getElementById('inp_appt_time').value || '09:00',
    specialty: document.getElementById('inp_appt_spec').value || 'respiratory',
    doctor_name: document.getElementById('inp_appt_doctor')?.value || (typeof getCurrentDoctorName === 'function' ? getCurrentDoctorName() : 'Bác sĩ điều trị'),
    fee: document.getElementById('inp_appt_fee').value || '150.000 ₫',
    status: document.getElementById('inp_appt_status').value || 'confirmed',
    reason: document.getElementById('inp_appt_reason').value.trim() || 'Khám định kỳ',
    notes: document.getElementById('inp_appt_note').value.trim() || ''
  };

  try {
    const res = await fetch('/api/v1/appointments/', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);

    closeModal('modalNewAppt');

    // Tải lại lịch hẹn từ CSDL
    const updatedList = await DataManager.fetchAppointments();
    renderScheduleTable(updatedList);

    showToast('Đã lưu lịch hẹn khám.');
  } catch (err) {
    console.error('Lỗi tạo lịch hẹn:', err);
    showToast('Lỗi khi lưu lịch hẹn vào cơ sở dữ liệu.');
  }
}

async function cancelAppointmentItem(apptId) {
  if (!confirm(`Bạn có chắc muốn hủy lịch hẹn ${apptId}?`)) return;

  try {
    const res = await fetch(`/api/v1/appointments/${apptId}`, { method: 'DELETE' });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);

    const updatedList = await DataManager.fetchAppointments();
    renderScheduleTable(updatedList);
    showToast(`Đã hủy lịch hẹn ${apptId}.`);
  } catch (err) {
    console.error('Lỗi hủy lịch hẹn:', err);
    showToast('Lỗi khi hủy lịch hẹn.');
  }
}
window.cancelAppointmentItem = cancelAppointmentItem;

function onQuickDateChange() {
  const quick = document.getElementById('schedFilterDateQuick').value;
  const custom = document.getElementById('schedFilterDate');
  if (quick === 'custom') {
    custom.focus();
    return;
  }
  if (quick === 'all') {
    custom.value = '';
  } else {
    custom.value = quick;
  }
  applyScheduleFilters();
}

function onCustomDateChange() {
  document.getElementById('schedFilterDateQuick').value = 'custom';
  applyScheduleFilters();
}

function applyScheduleFilters() {
  const q = (document.getElementById('schedFilterSearch').value || '').toLowerCase().trim();
  const dateVal = document.getElementById('schedFilterDate').value;
  const statusVal = document.getElementById('schedFilterStatus').value;
  const specVal = document.getElementById('schedFilterSpec').value;

  const rows = document.querySelectorAll('#scheduleTableBody tr');
  rows.forEach(r => {
    const text = r.textContent.toLowerCase();
    const rDate = r.getAttribute('data-date') || '';
    const rStatus = r.getAttribute('data-status') || '';
    const rSpec = r.getAttribute('data-spec') || '';

    const matchQ = !q || text.includes(q);
    const matchDate = !dateVal || rDate === dateVal;
    const matchStatus = statusVal === 'all' || rStatus === statusVal;
    const matchSpec = specVal === 'all' || rSpec === specVal;

    r.style.display = (matchQ && matchDate && matchStatus && matchSpec) ? '' : 'none';
  });
}
