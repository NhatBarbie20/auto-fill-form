/**
 * Khóa ô bác sĩ đã sửa tay: từ lúc đó AI không được ghi đè, chỉ báo khi nghe ra giá trị khác.
 * Dùng chung cho desktop và mobile. Khóa hết hiệu lực khi xóa trắng biểu mẫu hoặc sang ca mới.
 */
(function () {
  const OPTIONS = '.vas-num-btn, .p6-option-btn, .p7-course-card, .beck-option-item';
  // Hai ô loại trừ nhau: bác sĩ chọn ô này thì ô kia cũng đã được quyết định
  const PAIRS = [['budapest_yes', 'budapest_no'], ['patient_acceptance_yes', 'patient_acceptance_no']];

  const locked = new Set();
  const notified = new Set(); // "ô=giá trị" đã báo, để không nhắc lại mỗi đợt điền

  const root = () => document.getElementById('formContentArea') || document.getElementById('mFormScrollContainer');
  const byId = (id) => root()?.querySelector(`#${CSS.escape(id)}`) || null;

  /** Đưa các tên gọi khác nhau của cùng một ô về một khóa. */
  function normalize(id) {
    const beck = id.match(/^beck_(?:group_)?([a-z])$/i);
    if (beck) return `beck_group_${beck[1].toLowerCase()}`;
    if (/^course_\d$/.test(id)) return 'pain_course_option';
    if (id === 'vas_now' || id === 'vas_score') return 'vas_current';
    if (id === 'pain_scale') return 'pain_scale_score';
    return id;
  }

  /** Ô chứa phần tử vừa thao tác: `{ key, option?, el? }`, hoặc null nếu không phải ô nhập liệu. */
  function fieldOf(target) {
    if (!(target instanceof Element) || !root()?.contains(target)) return null;
    const option = target.closest(OPTIONS);
    if (option) {
      let key = 'pain_course_option';
      if (option.dataset.group) key = `beck_group_${option.dataset.group}`;
      else if (!option.matches('.p7-course-card')) key = option.closest('[id^="grid_"]')?.id.slice(5) || '';
      return key ? { key: normalize(key), option } : null;
    }
    const el = target.closest('input, textarea, select');
    if (!el) return null;
    const key = el.id === 'p7_range_slider' ? 'pain_scale_score' : el.dataset.fieldId || el.id.replace(/^(inp_|chk_)/, '');
    return key ? { key: normalize(key), el } : null;
  }

  function controlOf(key) {
    return root()?.querySelector(`[data-field-id="${CSS.escape(key)}"]`) || byId(`inp_${key}`) || byId(`chk_${key}`) || byId(key);
  }

  function valueOf(el) {
    if (!el) return '';
    return el.type === 'checkbox' ? (el.checked ? '1' : '') : String(el.value ?? '').trim();
  }

  function lock(...keys) {
    keys.forEach((key) => {
      locked.add(key);
      PAIRS.filter((pair) => pair.includes(key)).forEach((pair) => pair.forEach((k) => locked.add(k)));
    });
  }

  function notify(message) {
    if (typeof window.showToast === 'function') window.showToast(message);
    else if (window.mobileApp) window.mobileApp.toast(message);
  }

  /** Bỏ các cập nhật nhắm vào ô đã khóa. `keyOf` đổi field_id thành tên ô thật trên giao diện. */
  function filter(updates, keyOf = (id) => id) {
    const differing = [];
    const allowed = updates.filter((up) => {
      const id = keyOf(up.field_id || up.group_id || '');
      const key = normalize(id);
      if (!locked.has(key)) return true;

      const isCheckbox = up.type === 'checkbox' || typeof up.checked === 'boolean';
      const course = id.match(/^course_(\d)$/);
      const proposed = course ? course[1] : isCheckbox ? (up.checked ? '1' : '') : String(up.value ?? up.level ?? '').trim();
      const tag = `${key}=${proposed}`;
      if (proposed.toLowerCase() !== valueOf(controlOf(key)).toLowerCase() && !notified.has(tag)) {
        notified.add(tag);
        differing.push({ isCheckbox, proposed });
      }
      return false;
    });
    if (differing.length === 1 && !differing[0].isCheckbox) {
      const text = differing[0].proposed;
      notify(`Giữ nguyên ô bạn đã sửa. AI đề xuất: "${text.length > 60 ? `${text.slice(0, 60)}…` : text}"`);
    } else if (differing.length) {
      notify(`Giữ nguyên ${differing.length} ô bạn đã sửa, dù AI đề xuất giá trị khác.`);
    }
    return allowed;
  }

  // Chỉ thao tác thật của người dùng mới khóa ô, không tính lúc code tự điền
  const onEdit = (e) => {
    const field = e.isTrusted && fieldOf(e.target);
    if (field && field.el) lock(field.key);
  };
  document.addEventListener('input', onEdit, true);
  document.addEventListener('change', onEdit, true);
  document.addEventListener('click', (e) => {
    const field = e.isTrusted && fieldOf(e.target);
    if (field && field.option && !field.option.classList.contains('active')) lock(field.key);
  }, true);

  window.FieldLock = {
    normalize, fieldOf, controlOf, valueOf, lock, filter,
    clear() { locked.clear(); notified.clear(); }
  };
})();
