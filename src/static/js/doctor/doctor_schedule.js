/**
 * Doctor Portal - Schedule & Appointment Booking Controller
 */
function openNewAppointmentModal() {
      selectedApptPatientCode = null;
      document.getElementById('inp_appt_search_pat').value = '';
      document.getElementById('apptPatientDropdown').style.display = 'none';
      document.getElementById('apptPatientNotFoundAlert').style.display = 'none';
      document.getElementById('apptSelectedPatCard').style.display = 'none';
      document.getElementById('inp_appt_date').value = '2026-08-22';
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
              <div class="font-bold text-on-surface text-xs">${p.name}</div>
              <div class="text-[10px] text-on-surface-variant">${p.age || '45T'} • ${p.gender || 'Nam'} • ${p.phone || 'Chưa có SĐT'}</div>
            </div>
          </div>
          <div class="text-right">
            <span class="font-mono text-[10px] font-bold text-primary">${p.code}</span>
            <div class="text-[9px] text-outline">${p.city || 'Hà Nội'}</div>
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
      document.getElementById('apptSelPatMeta').textContent = `${p.code} • ${p.age || '48 tuổi'} • ${p.gender || 'Nam'} • ${p.phone || '0912.345.678'}`;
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
      showToast('📋 Đang mở form tiếp nhận tạo hồ sơ bệnh nhân mới...');
    }

    function submitNewAppointment() {
      if (!selectedApptPatientCode) {
        alert('Vui lòng tìm kiếm và chọn bệnh nhân cho lịch hẹn khám!');
        document.getElementById('inp_appt_search_pat').focus();
        return;
      }

      const p = patientDatabase[selectedApptPatientCode] || {};
      const dateVal = document.getElementById('inp_appt_date').value || '2026-08-22';
      const timeVal = document.getElementById('inp_appt_time').value;
      const specVal = document.getElementById('inp_appt_spec').value;
      const doctorVal = document.getElementById('inp_appt_doctor').value;
      const feeVal = document.getElementById('inp_appt_fee').value || '150.000 ₫';
      const statusVal = document.getElementById('inp_appt_status').value || 'confirmed';
      const reasonVal = document.getElementById('inp_appt_reason').value.trim() || 'Khám & tư vấn theo lịch hẹn';

      const specNames = {
        respiratory: 'Nội Hô Hấp',
        neuro: 'Nội Thần Kinh',
        endocrine: 'Nội Tiết / Tiểu Đường',
        cardio: 'Tim Mạch',
        musculoskeletal: 'Cơ Xương Khớp'
      };

      const dateParts = dateVal.split('-');
      const formattedDate = dateParts.length === 3 ? `${dateParts[2]}/${dateParts[1]}/${dateParts[0]}` : dateVal;
      const isToday = dateVal === '2026-08-22';
      const isTomorrow = dateVal === '2026-08-23';
      const dateDisplay = isToday ? `${formattedDate} (Hôm nay)` : isTomorrow ? `${formattedDate} (Ngày mai)` : formattedDate;

      const apptId = `new_${nextApptIdNum++}`;
      const tbody = document.getElementById('scheduleTableBody');

      const tr = document.createElement('tr');
      tr.id = `appt_row_${apptId}`;
      tr.className = 'hover:bg-surface-container-low transition-colors sched-row';
      tr.setAttribute('data-date', dateVal);
      tr.setAttribute('data-status', statusVal);
      tr.setAttribute('data-spec', specVal);

      tr.innerHTML = `
        <td class="px-4 py-3">
          <div class="font-bold text-primary text-xs flex items-center gap-1">
            <span class="material-symbols-outlined text-sm">schedule</span>
            <span id="appt_time_${apptId}">${timeVal}</span>
          </div>
          <div class="text-[11px] text-on-surface-variant font-medium mt-0.5 flex items-center gap-1 font-mono">
            <span class="material-symbols-outlined text-xs">calendar_today</span>
            <span id="appt_date_${apptId}">${dateDisplay}</span>
          </div>
        </td>
        <td class="px-4 py-3">
          <div class="flex items-center gap-2.5">
            <div class="w-7 h-7 rounded-full bg-primary-fixed text-primary flex items-center justify-center font-bold text-xs shrink-0">${(p.name || 'B').charAt(0)}</div>
            <div>
              <div class="font-bold text-on-surface text-sm">${p.name || 'Bệnh Nhân'}</div>
              <div class="text-[10px] text-on-surface-variant font-mono">${p.code || ''} • ${p.age || '45T'} • ${p.gender || 'Nam'} • ${p.phone || ''}</div>
            </div>
          </div>
        </td>
        <td class="px-4 py-3">
          <span class="inline-flex items-center gap-1 bg-primary-fixed/50 text-primary text-[11px] font-bold px-2 py-0.5 rounded-md mb-1">
            <span class="material-symbols-outlined text-xs">stethoscope</span>
            ${specNames[specVal] || 'Khám Chuyên Khoa'}
          </span>
          <div class="text-xs font-semibold text-on-surface">${reasonVal}</div>
        </td>
        <td class="px-4 py-3">
          <div class="font-semibold text-on-surface text-xs">${doctorVal}</div>
          <div class="text-[11px] text-on-surface-variant">Phòng khám 204</div>
        </td>
        <td class="px-4 py-3">
          <span class="font-mono font-bold text-primary text-xs">${feeVal}</span>
        </td>
        <td class="px-4 py-3 text-center" id="appt_status_cell_${apptId}">
          ${statusVal === 'confirmed' ? `
            <span class="bg-primary-fixed text-primary text-[11px] font-bold px-2.5 py-1 rounded-full inline-flex items-center gap-1">
              <span class="w-1.5 h-1.5 rounded-full bg-primary"></span>
              Đã Xác Nhận
            </span>
          ` : `
            <span class="bg-amber-100 text-amber-900 border border-amber-300 text-[11px] font-bold px-2.5 py-1 rounded-full inline-flex items-center gap-1">
              <span class="w-1.5 h-1.5 rounded-full bg-amber-600"></span>
              Chờ Xác Nhận
            </span>
          `}
        </td>
        <td class="px-4 py-3 text-right">
          <div class="flex items-center justify-end gap-1.5">
            <button onclick="rescheduleAppointment('${apptId}')" class="p-1.5 rounded-lg border border-outline-variant hover:border-primary text-on-surface hover:text-primary hover:bg-surface-container transition-all" title="Dời lịch hẹn khám">
              <span class="material-symbols-outlined text-base">event_repeat</span>
            </button>
            <button onclick="cancelAppointment('${apptId}')" class="p-1.5 rounded-lg border border-outline-variant hover:border-amber-600 text-on-surface hover:text-amber-600 hover:bg-amber-50 transition-all" title="Hủy lịch hẹn này">
              <span class="material-symbols-outlined text-base">event_busy</span>
            </button>
            <button onclick="deleteAppointment('${apptId}')" class="p-1.5 rounded-lg border border-outline-variant hover:border-error text-on-surface hover:text-error hover:bg-error-container/30 transition-all" title="Xóa bỏ lịch hẹn">
              <span class="material-symbols-outlined text-base">delete</span>
            </button>
          </div>
        </td>
      `;

      tbody.prepend(tr);
      closeModal('modalNewAppt');
      showToast(`📅 Đã đặt lịch hẹn thành công cho ${p.name} vào ${formattedDate} (${timeVal})!`);
      applyScheduleFilters();
    }

    // Reschedule Appointment
    function rescheduleAppointment(id) {
      const row = document.getElementById(`appt_row_${id}`);
      if (!row) return;

      const dateAttr = row.getAttribute('data-date') || '2026-08-22';
      const timeSpan = document.getElementById(`appt_time_${id}`);
      const timeText = timeSpan ? timeSpan.textContent.trim() : '09:00 - 09:30';

      document.getElementById('reschedApptId').value = id;
      document.getElementById('resched_date').value = dateAttr;
      document.getElementById('resched_time').value = timeText;
      document.getElementById('modalRescheduleAppt').style.display = 'flex';
    }

    function saveRescheduledAppointment() {
      const id = document.getElementById('reschedApptId').value;
      const row = document.getElementById(`appt_row_${id}`);
      if (!row) return;

      const newDate = document.getElementById('resched_date').value || '2026-08-22';
      const newTime = document.getElementById('resched_time').value;

      row.setAttribute('data-date', newDate);
      const timeSpan = document.getElementById(`appt_time_${id}`);
      const dateSpan = document.getElementById(`appt_date_${id}`);

      if (timeSpan) timeSpan.textContent = newTime;

      const dateParts = newDate.split('-');
      const formattedDate = dateParts.length === 3 ? `${dateParts[2]}/${dateParts[1]}/${dateParts[0]}` : newDate;
      const isToday = newDate === '2026-08-22';
      const isTomorrow = newDate === '2026-08-23';
      const dateDisplay = isToday ? `${formattedDate} (Hôm nay)` : isTomorrow ? `${formattedDate} (Ngày mai)` : formattedDate;

      if (dateSpan) dateSpan.textContent = dateDisplay;

      closeModal('modalRescheduleAppt');
      showToast(`✅ Đã dời lịch hẹn sang ngày ${formattedDate} (${newTime}) thành công!`);
      applyScheduleFilters();
    }

    // Cancel Appointment (Chuyển sang Đã Hủy)
    function cancelAppointment(id) {
      const row = document.getElementById(`appt_row_${id}`);
      if (!row) return;

      if (!confirm('Bạn có chắc chắn muốn hủy lịch hẹn khám này không?')) return;

      row.setAttribute('data-status', 'cancelled');
      const statusCell = document.getElementById(`appt_status_cell_${id}`);
      if (statusCell) {
        statusCell.innerHTML = `
          <span class="bg-surface-container text-on-surface-variant text-[11px] font-medium px-2.5 py-1 rounded-full inline-flex items-center gap-1 line-through">
            <span class="w-1.5 h-1.5 rounded-full bg-outline"></span>
            Đã Hủy
          </span>
        `;
      }
      showToast('❌ Đã chuyển trạng thái lịch hẹn sang "Đã Hủy".');
      applyScheduleFilters();
    }

    // Delete Appointment (Xóa vĩnh viễn dòng)
    function deleteAppointment(id) {
      const row = document.getElementById(`appt_row_${id}`);
      if (!row) return;

      if (!confirm('Bạn có chắc muốn xóa vĩnh viễn lịch hẹn này khỏi danh sách?')) return;

      row.remove();
      showToast('🗑️ Đã xóa vĩnh viễn lịch hẹn khỏi danh sách.');
    }

    // Date Filters Quick Switch
    function onQuickDateChange() {
      const quick = document.getElementById('schedFilterDateQuick').value;
      const datePicker = document.getElementById('schedFilterDate');

      if (quick === 'all') {
        datePicker.value = '';
      } else if (quick === 'custom') {
        datePicker.focus();
      } else {
        datePicker.value = quick;
      }
      applyScheduleFilters();
    }

    function onCustomDateChange() {
      const datePicker = document.getElementById('schedFilterDate');
      const quickSelect = document.getElementById('schedFilterDateQuick');
      const val = datePicker.value;

      if (val === '2026-08-22') quickSelect.value = '2026-08-22';
      else if (val === '2026-08-23') quickSelect.value = '2026-08-23';
      else if (val === '2026-08-25') quickSelect.value = '2026-08-25';
      else if (!val) quickSelect.value = 'all';
      else quickSelect.value = 'custom';

      applyScheduleFilters();
    }

    function resetScheduleFilters() {
      document.getElementById('schedFilterSearch').value = '';
      document.getElementById('schedFilterDateQuick').value = 'all';
      document.getElementById('schedFilterDate').value = '';
      document.getElementById('schedFilterStatus').value = 'all';
      document.getElementById('schedFilterSpec').value = 'all';
      applyScheduleFilters();
      showToast('🔄 Đã đặt lại toàn bộ bộ lọc lịch hẹn.');
    }

function applyScheduleFilters() {
      const q = (document.getElementById('schedFilterSearch').value || '').toLowerCase().trim();
      const dateVal = document.getElementById('schedFilterDate').value;
      const status = document.getElementById('schedFilterStatus').value;
      const spec = document.getElementById('schedFilterSpec').value;

      const rows = document.querySelectorAll('#scheduleTableBody .sched-row');
      rows.forEach(r => {
        const text = r.textContent.toLowerCase();
        const rDate = r.getAttribute('data-date') || '';
        const rStatus = r.getAttribute('data-status') || '';
        const rSpec = r.getAttribute('data-spec') || '';

        const matchQ = !q || text.includes(q);
        const matchDate = !dateVal || rDate === dateVal;
        const matchStatus = status === 'all' || rStatus === status;
        const matchSpec = spec === 'all' || rSpec === spec;

        r.style.display = (matchQ && matchDate && matchStatus && matchSpec) ? '' : 'none';
      });
    }
