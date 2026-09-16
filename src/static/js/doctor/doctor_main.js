/**
 * Doctor Portal - Main Entrypoint & Global Router
 */
function switchDoctorView(viewKey) {
  const studio = document.getElementById('activeExamStudio');
  const isStudioActive = studio && studio.style.display !== 'none';

  // Navigation Guard: Nếu đang trong phòng khám và chuyển sang view khác
  if (isStudioActive && viewKey !== 'queue_exam') {
    if (typeof requestExitExamStudio === 'function') {
      requestExitExamStudio('switch_tab', () => {
        _doSwitchDoctorView(viewKey);
      });
      return;
    }
  }

  _doSwitchDoctorView(viewKey);
}

function _doSwitchDoctorView(viewKey) {
  document.querySelectorAll('.nav-tab-btn').forEach(btn => {
    btn.classList.remove('active');
  });

  if (viewKey === 'queue_exam') document.getElementById('nav_queue')?.classList.add('active');
  if (viewKey === 'patients') document.getElementById('nav_patients')?.classList.add('active');
  if (viewKey === 'schedule') document.getElementById('nav_schedule')?.classList.add('active');
  if (viewKey === 'history') document.getElementById('nav_history')?.classList.add('active');

  const vQueue = document.getElementById('view_queue_exam');
  const vPatients = document.getElementById('view_patients');
  const vSchedule = document.getElementById('view_schedule');
  const vHistory = document.getElementById('view_history');

  if (vQueue) vQueue.style.display = viewKey === 'queue_exam' ? 'flex' : 'none';
  if (vPatients) vPatients.style.display = viewKey === 'patients' ? 'flex' : 'none';
  if (vSchedule) vSchedule.style.display = viewKey === 'schedule' ? 'flex' : 'none';
  if (vHistory) vHistory.style.display = viewKey === 'history' ? 'flex' : 'none';
}

// Browser Tab Close / Reload Guard
window.addEventListener('beforeunload', (e) => {
  const studio = document.getElementById('activeExamStudio');
  const isStudioActive = studio && studio.style.display !== 'none';
  const hasLiveMic = typeof isExamRecording !== 'undefined' && isExamRecording;
  const isDirty = typeof isCurrentSessionDirty !== 'undefined' && isCurrentSessionDirty;

  if (isStudioActive && (isDirty || hasLiveMic)) {
    e.preventDefault();
    e.returnValue = 'Bạn có ca khám chưa hoàn tất hoặc đang ghi âm. Bạn có chắc muốn rời đi?';
    return e.returnValue;
  }
});

// Global Sidebar Collapse / Expand Function
function toggleSidebarMenu(event = null, forcedState = null) {
  if (event && typeof event.stopPropagation === 'function') {
    event.stopPropagation();
  }

  isCollapsed = (forcedState !== null) ? forcedState : !isCollapsed;
  const sidebar = document.getElementById('sidebar');
  const mainContent = document.getElementById('main-content');
  const toggleIcon = document.getElementById('toggle-sidebar-icon');
  const toggleBtn = document.getElementById('toggle-sidebar');

  if (sidebar && mainContent) {
    if (isCollapsed) {
      sidebar.classList.add('sidebar-collapsed');
      mainContent.classList.add('sidebar-collapsed');
      if (toggleIcon) toggleIcon.textContent = 'menu';
      if (toggleBtn) toggleBtn.title = 'Mở rộng menu';
    } else {
      sidebar.classList.remove('sidebar-collapsed');
      mainContent.classList.remove('sidebar-collapsed');
      if (toggleIcon) toggleIcon.textContent = 'menu_open';
      if (toggleBtn) toggleBtn.title = 'Thu gọn menu';
    }
  }
}
window.toggleSidebarMenu = toggleSidebarMenu;

// Header Click Listener for easy expanding when collapsed
document.addEventListener('DOMContentLoaded', () => {
  const sidebarHeader = document.getElementById('sidebarHeader');
  if (sidebarHeader) {
    sidebarHeader.addEventListener('click', (e) => {
      // If the click came from the toggle button, do nothing (button handles it directly)
      if (e.target.closest('#toggle-sidebar')) {
        return;
      }

      // If collapsed and user clicked header background/logo, expand it
      if (isCollapsed) {
        toggleSidebarMenu(e, false);
      }
    });
  }

  // Initialize Pain Record App on Document Ready
  if (typeof painRecordApp !== 'undefined') {
    painRecordApp.init();
  }

  // Khởi tạo và đồng bộ toàn bộ dữ liệu từ CSDL SQLite
  if (window.DataManager && typeof window.DataManager.loadAllInitialData === 'function') {
    window.DataManager.loadAllInitialData();
  }
});

// Global Doctor Logout Handler
async function handleDoctorLogout() {
  const isDirty = typeof isCurrentSessionDirty !== 'undefined' && isCurrentSessionDirty;
  if (isDirty) {
    if (!confirm('Bạn đang có ca khám chưa hoàn tất. Bạn có chắc chắn muốn đăng xuất không?')) {
      return;
    }
  }

  try {
    await fetch('/api/v1/auth/logout', { method: 'POST' });
  } catch (e) {
    console.warn('Logout request error:', e);
  }
  localStorage.removeItem('mediai_current_doctor');
  window.location.href = '/login';
}
window.handleDoctorLogout = handleDoctorLogout;

