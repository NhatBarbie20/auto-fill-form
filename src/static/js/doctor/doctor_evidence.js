/**
 * Bằng chứng của từng ô: bấm vào ô AI đã điền thì cuộn hội thoại tới câu thoại làm căn cứ.
 * Hai bộ render biểu mẫu gọi `register()` sau khi điền; việc bấm chuột xử lý tập trung tại đây.
 */
(function () {
  const HOLD_MS = 10000; // Đang xem bằng chứng thì tạm không tự cuộn xuống câu mới nhất

  const sources = new Map(); // khóa ô -> { ids: [mã câu], value: giá trị AI đã điền }
  let shownKey = null;       // ô đang được tô bằng chứng
  let holdUntil = 0;
  let chatSeq = 0;

  const form = () => document.getElementById('formContentArea');
  const byId = (id) => form()?.querySelector(`#${CSS.escape(id)}`) || null;
  const toast = (msg) => { if (typeof showToast === 'function') showToast(msg); };

  /** Đưa các tên gọi khác nhau của cùng một ô về một khóa. */
  function normalize(id) {
    const beck = id.match(/^beck_(?:group_)?([a-z])$/i);
    if (beck) return `beck_group_${beck[1].toLowerCase()}`;
    if (/^course_\d$/.test(id)) return 'pain_course_option';
    if (id === 'vas_now' || id === 'vas_score') return 'vas_current';
    if (id === 'pain_scale') return 'pain_scale_score';
    return id;
  }

  function controlOf(key) {
    return form()?.querySelector(`[data-field-id="${CSS.escape(key)}"]`) || byId(`inp_${key}`) || byId(`chk_${key}`) || byId(key);
  }

  function valueOf(el) {
    if (!el) return '';
    return el.type === 'checkbox' ? (el.checked ? '1' : '') : String(el.value ?? '').trim();
  }

  /** Ghi nhớ câu nguồn. `keyOf` đổi field_id thành tên ô thật trên giao diện. */
  function register(updates, keyOf = (id) => id) {
    updates.forEach((up) => {
      if (!up.field_id) return;
      const key = normalize(keyOf(up.field_id));
      sources.set(key, { ids: up.source_turn_ids || [], value: valueOf(controlOf(key)) });
    });
  }

  /** Thêm tiền tố để mã câu của các nguồn khác nhau (ghi trực tiếp, từng tệp tải lên) không lẫn vào nhau. */
  function scope(updates, prefix) {
    updates.forEach((up) => { up.source_turn_ids = (up.source_turn_ids || []).map((id) => `${prefix}:${id}`); });
    return updates;
  }

  /** Nội dung bác sĩ gõ vào khung chat cũng là bằng chứng: gắn mã cho bong bóng đó. */
  function tagChat(bubble) {
    const id = `chat:${++chatSeq}`;
    bubble.firstElementChild.lastElementChild.dataset.turnId = id;
    return id;
  }

  /** Ô nào vừa được bấm, và trước khi bấm ô đó đã có dữ liệu chưa. */
  function fieldFrom(target) {
    const option = target.closest('.vas-num-btn, .p6-option-btn, .p7-course-card, .beck-option-item');
    if (option) {
      let key = 'pain_course_option';
      if (option.dataset.group) key = `beck_group_${option.dataset.group}`;
      else if (!option.matches('.p7-course-card')) key = option.closest('[id^="grid_"]')?.id.slice(5) || '';
      return { key: normalize(key), filled: option.classList.contains('active') };
    }
    const el = target.closest('input, textarea, select');
    if (!el) return null;
    const key = el.id === 'p7_range_slider' ? 'pain_scale_score' : el.dataset.fieldId || el.id.replace(/^(inp_|chk_)/, '');
    const checkbox = el.type === 'checkbox';
    // Khi sự kiện click tới đây, trình duyệt đã đảo trạng thái ô tích
    return { key: normalize(key), checkbox, filled: checkbox ? !el.checked : valueOf(el) !== '' };
  }

  function clearHighlight() {
    document.querySelectorAll('.evidence-turn').forEach((el) => el.classList.remove('evidence-turn'));
    shownKey = null;
    holdUntil = 0;
  }

  function show(key, ids) {
    const area = document.getElementById('transcriptArea');
    const turns = ids.map((id) => area?.querySelector(`[data-turn-id="${CSS.escape(id)}"]`)).filter(Boolean);
    clearHighlight();
    if (!turns.length) return false;
    turns.forEach((el) => el.classList.add('evidence-turn'));
    shownKey = key;
    holdUntil = Date.now() + HOLD_MS;
    // Chỉ cuộn khung hội thoại, không làm xê dịch biểu mẫu
    const top = turns[0].getBoundingClientRect().top - area.getBoundingClientRect().top + area.scrollTop;
    area.scrollTo({ top: Math.max(0, top - area.clientHeight / 3), behavior: 'smooth' });
    return true;
  }

  document.addEventListener('click', (e) => {
    if (!(e.target instanceof Element) || !form()?.contains(e.target)) return;
    const field = fieldFrom(e.target);
    if (!field) return;
    const source = field.filled ? sources.get(field.key) : null;
    if (!source) return clearHighlight(); // Ô trống hoặc không do AI điền

    // Ô tích: lần bấm đầu chỉ xem bằng chứng, lần thứ hai mới đổi, để không vô tình bỏ tích
    if (field.checkbox && shownKey === field.key) return clearHighlight();

    if (!show(field.key, source.ids)) {
      toast('Chưa xác định được câu thoại làm bằng chứng cho ô này.');
      return;
    }
    if (field.checkbox) {
      e.preventDefault();
      toast('Đã tô sáng câu bằng chứng. Bấm lần nữa nếu muốn bỏ tích.');
    } else if (valueOf(controlOf(field.key)) !== source.value) {
      toast('Ô này đã được sửa sau khi AI điền. Câu được tô là căn cứ của giá trị cũ.');
    }
  }, true);

  window.FieldEvidence = {
    register,
    scope,
    tagChat,
    isHolding: () => Date.now() < holdUntil,
    clear() { sources.clear(); clearHighlight(); }
  };
})();
