import sys
import re

file_path = 'src/static/js/pain_record_renderer.js'
with open(file_path, 'r', encoding='utf-8') as f:
    code = f.read()

# 1. Update Constructor
old_ctor = """  constructor(containerId = 'formContentArea', navContainerId = 'pageNavList', maxPages = 19) {
    this.containerId = containerId;
    this.navContainerId = navContainerId;
    this.maxPages = maxPages || 19;
    this.container = document.getElementById(containerId) || document.getElementById('formContentArea') || document.getElementById('painRecordFormContent');
    this.navContainer = document.getElementById(navContainerId) || document.getElementById('pageNavList') || document.getElementById('pageJumpNav');
    this.schema = null;
    this.currentPage = 1;
    this.beckScores = {};
    this.ratingLevels = {};
    this.observer = null;
    this.isTOCOpen = true;
    this.isVasExplicitlySet = false;
  }"""

new_ctor = """  constructor(containerId = 'formContentArea', navContainerId = 'pageNavList', maxPages = 19, instanceName = 'painRecordApp', onChangeCallback = null) {
    this.containerId = containerId;
    this.navContainerId = navContainerId;
    this.maxPages = maxPages || 19;
    this.instanceName = instanceName || 'painRecordApp';
    this.onChangeCallback = onChangeCallback;
    this.container = document.getElementById(containerId) || document.getElementById('formContentArea') || document.getElementById('painRecordFormContent');
    this.navContainer = document.getElementById(navContainerId) || document.getElementById('pageNavList') || document.getElementById('pageJumpNav');
    this.schema = null;
    this.currentPage = 1;
    this.beckScores = {};
    this.ratingLevels = {};
    this.observer = null;
    this.isTOCOpen = true;
    this.isVasExplicitlySet = false;
  }

  getScopedEl(id) {
    if (!id) return null;
    if (this.container) {
      const cleanId = id.replace(/^[#]/, '');
      const scoped = this.container.querySelector(`#${cleanId}`);
      if (scoped) return scoped;
      const named = this.container.querySelector(`[name="${cleanId}"]`);
      if (named) return named;
    }
    return document.getElementById(id);
  }

  notifyChange() {
    if (typeof this.onChangeCallback === 'function') {
      try { this.onChangeCallback(); } catch (e) { console.warn('onChangeCallback error:', e); }
    } else if (this.instanceName === 'painRecordApp' && typeof window.onFormChange === 'function') {
      window.onFormChange();
    }
  }

  setupInteractiveDelegation() {
    if (!this.container || this.container.dataset.interactiveBound) return;
    this.container.dataset.interactiveBound = 'true';

    // 1. Click delegation (VAS, P6, P7 waveforms, Beck options)
    this.container.addEventListener('click', (e) => {
      // a. VAS button
      const vasBtn = e.target.closest('.vas-num-btn');
      if (vasBtn) {
        const grid = vasBtn.closest('.vas-btn-grid');
        const gridId = grid ? grid.id : '';
        const barId = gridId.replace(/^grid_/, '') || 'vas_current';
        const val = parseInt(vasBtn.getAttribute('data-val'));
        if (!isNaN(val)) {
          this.selectVasLevel(barId, val);
        }
        return;
      }

      // b. P6 option button
      const p6Btn = e.target.closest('.p6-option-btn');
      if (p6Btn) {
        const card = p6Btn.closest('.p6-question-card');
        const cardId = card ? card.id : '';
        const qNum = parseInt(cardId.replace(/^wrapper_p6_q/, ''));
        const val = parseInt(p6Btn.getAttribute('data-val'));
        if (!isNaN(qNum) && !isNaN(val)) {
          this.selectP6Option(qNum, val);
        }
        return;
      }

      // c. P7 course card
      const courseCard = e.target.closest('.p7-course-card');
      if (courseCard) {
        const match = courseCard.id ? courseCard.id.match(/card_course_(\\d+)/) : null;
        if (match) {
          this.selectPainCourse(parseInt(match[1]));
        }
        return;
      }

      // d. Beck option item
      const beckItem = e.target.closest('.beck-option-item');
      if (beckItem) {
        const grp = beckItem.getAttribute('data-group');
        const val = parseInt(beckItem.getAttribute('data-val'));
        if (grp && !isNaN(val)) {
          this.selectBeckOption(grp, val);
        }
        return;
      }
    });

    // 2. Change delegation (DN4 recalculate, Budapest Có/Không, Patient acceptance Có/Không)
    this.container.addEventListener('change', (e) => {
      const target = e.target;
      if (!target || target.tagName !== 'INPUT') return;

      // a. DN4 checkboxes
      if (target.id && target.id.startsWith('chk_dn4_')) {
        this.calculateDN4Score();
        return;
      }

      // b. Budapest CRPS Có / Không mutual exclusion
      if (target.id === 'chk_budapest_yes' && target.checked) {
        const noChk = this.getScopedEl('chk_budapest_no');
        if (noChk) noChk.checked = false;
        this.notifyChange();
      } else if (target.id === 'chk_budapest_no' && target.checked) {
        const yesChk = this.getScopedEl('chk_budapest_yes');
        if (yesChk) yesChk.checked = false;
        this.notifyChange();
      }

      // c. Patient acceptance Có / Không mutual exclusion (Trang 18)
      if (target.id === 'chk_patient_acceptance_yes' && target.checked) {
        const noChk = this.getScopedEl('chk_patient_acceptance_no');
        if (noChk) noChk.checked = false;
        this.notifyChange();
      } else if (target.id === 'chk_patient_acceptance_no' && target.checked) {
        const yesChk = this.getScopedEl('chk_patient_acceptance_yes');
        if (yesChk) yesChk.checked = false;
        this.notifyChange();
      }
    });
  }"""

if old_ctor in code:
    code = code.replace(old_ctor, new_ctor, 1)
    print("[OK] Replaced constructor and added helpers.")
else:
    print("[ERROR] old_ctor not found!")
    sys.exit(1)

# 2. Update init() to setupInteractiveDelegation and notifyChange
old_init_listeners = """      this.renderCriticalFieldsSuggestions();

      if (this.container) {
        this.container.addEventListener('input', () => {
          this.renderCriticalFieldsSuggestions();
          if (typeof window.onFormChange === 'function') window.onFormChange();
        });
        this.container.addEventListener('change', () => {
          this.renderCriticalFieldsSuggestions();
          if (typeof window.onFormChange === 'function') window.onFormChange();
        });
      }"""

new_init_listeners = """      this.renderCriticalFieldsSuggestions();
      this.setupInteractiveDelegation();

      if (this.container) {
        this.container.addEventListener('input', () => {
          this.renderCriticalFieldsSuggestions();
          this.notifyChange();
        });
        this.container.addEventListener('change', () => {
          this.renderCriticalFieldsSuggestions();
          this.notifyChange();
        });
      }"""

if old_init_listeners in code:
    code = code.replace(old_init_listeners, new_init_listeners, 1)
    print("[OK] Updated init() listeners.")
else:
    print("[ERROR] old_init_listeners not found!")
    sys.exit(1)

# 3. Update scrollToPage & updateActiveNavButton
old_nav_updates = """  updateActiveNavButton(pageNum) {
    this.currentPage = pageNum;
    const navRoot = this.navContainer || (this.navContainerId ? document.getElementById(this.navContainerId) : null) || document;
    for (let i = 1; i <= (this.maxPages || 19); i++) {
      const btn = navRoot.querySelector(`[data-page="${i}"]`) || navRoot.querySelector(`#nav_page_btn_${i}`);
      if (btn) {
        const badge = btn.querySelector('span');
        if (i === pageNum) {
          btn.className = 'w-full text-left p-2 rounded-lg text-xs font-bold flex items-center gap-2 transition-all bg-primary text-on-primary shadow-xs';
          if (badge) badge.className = 'w-5 h-5 rounded-md flex items-center justify-center font-bold text-[10px] shrink-0 bg-white/20 text-white';
          btn.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        } else {
          btn.className = 'w-full text-left p-2 rounded-lg text-xs font-semibold flex items-center gap-2 transition-all hover:bg-surface-container text-on-surface-variant';
          if (badge) badge.className = 'w-5 h-5 rounded-md flex items-center justify-center font-bold text-[10px] shrink-0 bg-surface-container text-primary';
        }
      }
    }

    const currentTitleEl = document.getElementById('activePageTitleHeader');
    const pageIndicator = document.getElementById('pageIndicatorBadge');
    const mobileTOCLabel = document.getElementById('mTOCLabel');
    if (currentTitleEl) {
      currentTitleEl.innerHTML = `Đang xem: <span class="text-primary font-bold">Trang ${pageNum} / ${this.maxPages}</span>`;
    }
    if (pageIndicator) {
      pageIndicator.textContent = `P.${pageNum} / ${this.maxPages}`;
    }"""

new_nav_updates = """  updateActiveNavButton(pageNum) {
    this.currentPage = pageNum;
    const navRoot = this.navContainer || (this.navContainerId ? document.getElementById(this.navContainerId) : null);
    if (navRoot) {
      for (let i = 1; i <= (this.maxPages || 19); i++) {
        const btn = navRoot.querySelector(`[data-page="${i}"]`) || navRoot.querySelector(`#nav_page_btn_${i}`);
        if (btn) {
          const badge = btn.querySelector('span');
          if (i === pageNum) {
            btn.className = 'w-full text-left p-2 rounded-lg text-xs font-bold flex items-center gap-2 transition-all bg-primary text-on-primary shadow-xs';
            if (badge) badge.className = 'w-5 h-5 rounded-md flex items-center justify-center font-bold text-[10px] shrink-0 bg-white/20 text-white';
            btn.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
          } else {
            btn.className = 'w-full text-left p-2 rounded-lg text-xs font-semibold flex items-center gap-2 transition-all hover:bg-surface-container text-on-surface-variant';
            if (badge) badge.className = 'w-5 h-5 rounded-md flex items-center justify-center font-bold text-[10px] shrink-0 bg-surface-container text-primary';
          }
        }
      }
    }

    if (this.instanceName === 'painRecordApp') {
      const currentTitleEl = document.getElementById('activePageTitleHeader');
      const pageIndicator = document.getElementById('pageIndicatorBadge');
      const mobileTOCLabel = document.getElementById('mTOCLabel');
      if (currentTitleEl) {
        currentTitleEl.innerHTML = `Đang xem: <span class="text-primary font-bold">Trang ${pageNum} / ${this.maxPages}</span>`;
      }
      if (pageIndicator) {
        pageIndicator.textContent = `P.${pageNum} / ${this.maxPages}`;
      }"""

if old_nav_updates in code:
    code = code.replace(old_nav_updates, new_nav_updates, 1)
    print("[OK] Scoped updateActiveNavButton.")
else:
    print("[ERROR] old_nav_updates not found!")
    sys.exit(1)

# 4. Update Page 4 Checkbox Name: name="chk_${id}"
old_p4 = """                <input type="text" class="form-input flex-grow" id="inp_${id}" name="${id}">
                <label class="checkbox-pill shrink-0" style="white-space:nowrap;">
                  <input type="checkbox" id="chk_${id}" name="${id}">
                  <span class="custom-box">✔</span> Có
                </label>"""

new_p4 = """                <input type="text" class="form-input flex-grow" id="inp_${id}" name="${id}">
                <label class="checkbox-pill shrink-0" style="white-space:nowrap;">
                  <input type="checkbox" id="chk_${id}" name="chk_${id}">
                  <span class="custom-box">✔</span> Có
                </label>"""

if old_p4 in code:
    code = code.replace(old_p4, new_p4, 1)
    print("[OK] Updated Page 4 checkbox name to chk_${id}.")
else:
    print("[ERROR] old_p4 not found!")
    sys.exit(1)

# 5. Update inline onclick references to use this.instanceName
code = re.sub(r'onclick="painRecordApp\.selectVasLevel\(', 'onclick="${this.instanceName}.selectVasLevel(', code)
code = re.sub(r'onclick="painRecordApp\.selectP6Option\(', 'onclick="${this.instanceName}.selectP6Option(', code)
code = re.sub(r'onclick="painRecordApp\.selectPainCourse\(', 'onclick="${this.instanceName}.selectPainCourse(', code)
code = re.sub(r'onchange="painRecordApp\.calculateDN4Score\(\)"', 'onchange="${this.instanceName}.calculateDN4Score()"', code)
code = re.sub(r'onclick="painRecordApp\.selectBeckOption\(', 'onclick="${this.instanceName}.selectBeckOption(', code)
code = re.sub(r'oninput="painRecordApp\.onPainSliderInput\(', 'oninput="${this.instanceName}.onPainSliderInput(', code)
code = re.sub(r'oninput="painRecordApp\.selectPainScaleScore\(', 'oninput="${this.instanceName}.selectPainScaleScore(', code)
print("[OK] Replaced inline painRecordApp references with ${this.instanceName}.")

# 6. Update selectVasLevel to scoped queries
old_vas = """    inputIds.forEach(inputId => {
      const el = document.getElementById(inputId);
      if (el) el.value = v;
    });

    const badgeIds = [
      `badge_${rawId}`,
      rawId === 'vas_current' || rawId === 'vas_now' || rawId === 'vas_score' ? 'badge_vas_current' : '',
      rawId === 'vas_current' || rawId === 'vas_now' || rawId === 'vas_score' ? 'badge_vas_now' : '',
      rawId === 'vas_max' || rawId === 'vas_strongest_4weeks' ? 'badge_vas_max' : '',
      rawId === 'vas_max' || rawId === 'vas_strongest_4weeks' ? 'badge_vas_strongest_4weeks' : '',
      rawId === 'vas_min' || rawId === 'vas_average_4weeks' ? 'badge_vas_min' : '',
      rawId === 'vas_min' || rawId === 'vas_average_4weeks' ? 'badge_vas_average_4weeks' : ''
    ].filter(Boolean);

    badgeIds.forEach(bId => {
      const bEl = document.getElementById(bId);
      if (bEl) bEl.textContent = `${v} / 10`;
    });

    const gridIds = [
      `grid_${rawId}`,
      rawId === 'vas_current' || rawId === 'vas_now' || rawId === 'vas_score' ? 'grid_vas_current' : '',
      rawId === 'vas_current' || rawId === 'vas_now' || rawId === 'vas_score' ? 'grid_vas_now' : '',
      rawId === 'vas_max' || rawId === 'vas_strongest_4weeks' ? 'grid_vas_max' : '',
      rawId === 'vas_max' || rawId === 'vas_strongest_4weeks' ? 'grid_vas_strongest_4weeks' : '',
      rawId === 'vas_min' || rawId === 'vas_average_4weeks' ? 'grid_vas_min' : '',
      rawId === 'vas_min' || rawId === 'vas_average_4weeks' ? 'grid_vas_average_4weeks' : ''
    ].filter(Boolean);

    gridIds.forEach(gId => {
      const gEl = document.getElementById(gId);
      if (gEl) {
        gEl.querySelectorAll('.vas-num-btn').forEach(btn => {
          if (parseInt(btn.getAttribute('data-val')) === v) {
            btn.classList.add('active');
          } else {
            btn.classList.remove('active');
          }
        });
      }
    });

    if (rawId === 'vas_current' || rawId === 'vas_now' || rawId === 'vas_score') {
      this.isVasExplicitlySet = true;
      const ptr = document.getElementById('vasLinePointer') || document.getElementById('vasPointer');
      if (ptr) {
        ptr.style.left = `${Math.min(100, Math.max(0, v * 10))}%`;
      }
      const valDisplay = document.getElementById('vasLineVal') || document.getElementById('line_vas_score_display');
      if (valDisplay) valDisplay.textContent = v;
    }

    if (typeof window.onFormChange === 'function') {
      window.onFormChange();
    }"""

new_vas = """    inputIds.forEach(inputId => {
      const el = this.getScopedEl(inputId);
      if (el) el.value = v;
    });

    const badgeIds = [
      `badge_${rawId}`,
      rawId === 'vas_current' || rawId === 'vas_now' || rawId === 'vas_score' ? 'badge_vas_current' : '',
      rawId === 'vas_current' || rawId === 'vas_now' || rawId === 'vas_score' ? 'badge_vas_now' : '',
      rawId === 'vas_max' || rawId === 'vas_strongest_4weeks' ? 'badge_vas_max' : '',
      rawId === 'vas_max' || rawId === 'vas_strongest_4weeks' ? 'badge_vas_strongest_4weeks' : '',
      rawId === 'vas_min' || rawId === 'vas_average_4weeks' ? 'badge_vas_min' : '',
      rawId === 'vas_min' || rawId === 'vas_average_4weeks' ? 'badge_vas_average_4weeks' : ''
    ].filter(Boolean);

    badgeIds.forEach(bId => {
      const bEl = this.getScopedEl(bId);
      if (bEl) bEl.textContent = `${v} / 10`;
    });

    const gridIds = [
      `grid_${rawId}`,
      rawId === 'vas_current' || rawId === 'vas_now' || rawId === 'vas_score' ? 'grid_vas_current' : '',
      rawId === 'vas_current' || rawId === 'vas_now' || rawId === 'vas_score' ? 'grid_vas_now' : '',
      rawId === 'vas_max' || rawId === 'vas_strongest_4weeks' ? 'grid_vas_max' : '',
      rawId === 'vas_max' || rawId === 'vas_strongest_4weeks' ? 'grid_vas_strongest_4weeks' : '',
      rawId === 'vas_min' || rawId === 'vas_average_4weeks' ? 'grid_vas_min' : '',
      rawId === 'vas_min' || rawId === 'vas_average_4weeks' ? 'grid_vas_average_4weeks' : ''
    ].filter(Boolean);

    gridIds.forEach(gId => {
      const gEl = this.getScopedEl(gId);
      if (gEl) {
        gEl.querySelectorAll('.vas-num-btn').forEach(btn => {
          if (parseInt(btn.getAttribute('data-val')) === v) {
            btn.classList.add('active');
          } else {
            btn.classList.remove('active');
          }
        });
      }
    });

    if (rawId === 'vas_current' || rawId === 'vas_now' || rawId === 'vas_score') {
      this.isVasExplicitlySet = true;
      const ptr = this.getScopedEl('vasLinePointer') || this.getScopedEl('vasPointer');
      if (ptr) {
        ptr.style.left = `${Math.min(100, Math.max(0, v * 10))}%`;
      }
      const valDisplay = this.getScopedEl('vasLineVal') || this.getScopedEl('line_vas_score_display');
      if (valDisplay) valDisplay.textContent = v;
    }

    this.notifyChange();"""

if old_vas in code:
    code = code.replace(old_vas, new_vas, 1)
    print("[OK] Updated selectVasLevel with scoped queries.")
else:
    print("[ERROR] old_vas not found!")
    sys.exit(1)

# 7. Update selectP6Option & calculateP6Score
old_p6 = """  selectP6Option(qIdx, level) {
    const inputEl = document.getElementById(`inp_p6_q${qIdx}`) || document.getElementById(`p6_q${qIdx}`);
    if (inputEl) {
      inputEl.value = level;
    }

    const gridEl = document.getElementById(`grid_p6_q${qIdx}`);
    if (gridEl) {
      gridEl.querySelectorAll('.p6-option-btn').forEach(btn => {
        if (parseInt(btn.getAttribute('data-val')) === parseInt(level)) {
          btn.classList.add('active');
          btn.classList.add('selected');
        } else {
          btn.classList.remove('active');
          btn.classList.remove('selected');
        }
      });
    }

    this.calculateP6Score();

    if (typeof window.onFormChange === 'function') {
      window.onFormChange();
    }
  }

  calculateP6Score() {
    const counts = [0, 0, 0, 0, 0, 0];
    for (let i = 1; i <= 7; i++) {
      const el = document.getElementById(`inp_p6_q${i}`) || document.getElementById(`p6_q${i}`);
      if (el && el.value !== "") {
        const val = parseInt(el.value);
        if (val >= 0 && val <= 5) {
          counts[val]++;
        }
      }
    }

    let totalScore = 0;
    for (let c = 0; c <= 5; c++) {
      const multVal = counts[c] * c;
      totalScore += multVal;
      const multEl = document.getElementById(`p6_mult_${c}`);
      if (multEl) {
        multEl.textContent = `${counts[c]} × ${c} = ${multVal}`;
      }
    }

    const scoreInput = document.getElementById('inp_p6_score') || document.getElementById('p6_score');
    if (scoreInput) {
      scoreInput.value = totalScore;
    }
    return totalScore;
  }"""

new_p6 = """  selectP6Option(qIdx, level) {
    const inputEl = this.getScopedEl(`inp_p6_q${qIdx}`) || this.getScopedEl(`p6_q${qIdx}`);
    if (inputEl) {
      inputEl.value = level;
    }

    const gridEl = this.getScopedEl(`grid_p6_q${qIdx}`);
    if (gridEl) {
      gridEl.querySelectorAll('.p6-option-btn').forEach(btn => {
        if (parseInt(btn.getAttribute('data-val')) === parseInt(level)) {
          btn.classList.add('active');
          btn.classList.add('selected');
        } else {
          btn.classList.remove('active');
          btn.classList.remove('selected');
        }
      });
    }

    this.calculateP6Score();
    this.notifyChange();
  }

  calculateP6Score() {
    const counts = [0, 0, 0, 0, 0, 0];
    for (let i = 1; i <= 7; i++) {
      const el = this.getScopedEl(`inp_p6_q${i}`) || this.getScopedEl(`p6_q${i}`);
      if (el && el.value !== "") {
        const val = parseInt(el.value);
        if (val >= 0 && val <= 5) {
          counts[val]++;
        }
      }
    }

    let totalScore = 0;
    for (let c = 0; c <= 5; c++) {
      const multVal = counts[c] * c;
      totalScore += multVal;
      const multEl = this.getScopedEl(`p6_mult_${c}`);
      if (multEl) {
        multEl.textContent = `${counts[c]} × ${c} = ${multVal}`;
      }
    }

    const scoreInput = this.getScopedEl('inp_p6_score') || this.getScopedEl('p6_score');
    if (scoreInput) {
      scoreInput.value = totalScore;
    }
    return totalScore;
  }"""

if old_p6 in code:
    code = code.replace(old_p6, new_p6, 1)
    print("[OK] Updated selectP6Option & calculateP6Score.")
else:
    print("[ERROR] old_p6 not found!")
    sys.exit(1)

# 8. Update selectPainCourse & selectPainScaleScore
old_course = """  selectPainCourse(courseNum) {
    const hiddenOpt = document.getElementById('inp_pain_course_option');
    if (hiddenOpt) hiddenOpt.value = courseNum;

    for (let i = 1; i <= 4; i++) {
      const card = document.getElementById(`card_course_${i}`);
      const chk = document.getElementById(`chk_course_${i}`);
      const isSelected = (i === courseNum);

      if (chk) chk.checked = isSelected;
      if (card) {
        if (isSelected) {
          card.classList.add('active');
          card.classList.add('selected');
        } else {
          card.classList.remove('active');
          card.classList.remove('selected');
        }
      }
    }

    if (typeof window.onFormChange === 'function') {
      window.onFormChange();
    }
  }

  onPainSliderInput(val) {
    this.selectPainScaleScore(val);
  }

  selectPainScaleScore(val) {
    if (val === '' || val === null || val === undefined) {
      const input = document.getElementById('inp_pain_scale_score');
      if (input) input.value = '';
      const slider = document.getElementById('p7_range_slider');
      if (slider) slider.value = 0;
      const textEl = document.getElementById('p7_scale_level_text');
      if (textEl) {
        textEl.textContent = 'Chưa đánh giá / Unrated';
        textEl.style.color = 'var(--text-muted, #64748b)';
      }
      if (typeof window.onFormChange === 'function') {
        window.onFormChange();
      }
      return;
    }

    const num = Math.min(38, Math.max(0, parseInt(val) || 0));
    
    const input = document.getElementById('inp_pain_scale_score');
    if (input && parseInt(input.value) !== num) {
      input.value = num;
    }

    const slider = document.getElementById('p7_range_slider');
    if (slider && parseInt(slider.value) !== num) {
      slider.value = num;
    }

    // Update classification text & color theo chuẩn chia: 0-12 (Cảm thụ), 12-28 (Chưa xác định), 29-38 (Thần kinh)
    const textEl = document.getElementById('p7_scale_level_text');
    if (textEl) {
      if (num <= 12) {
        textEl.textContent = 'Đau cảm thụ / Nociceptive (0 - 12) (< 15% yếu tố đau TK)';
        textEl.style.color = '#16a34a';
      } else if (num <= 28) {
        textEl.textContent = 'Chưa xác định / Unclear (12 - 28) (Kết quả không rõ ràng)';
        textEl.style.color = '#d97706';
      } else {
        textEl.textContent = 'Đau thần kinh / Neuropathic (29 - 38) (> 90% có yếu tố đau TK)';
        textEl.style.color = '#dc2626';
      }
    }

    if (typeof window.onFormChange === 'function') {
      window.onFormChange();
    }
  }"""

new_course = """  selectPainCourse(courseNum) {
    const hiddenOpt = this.getScopedEl('inp_pain_course_option');
    if (hiddenOpt) hiddenOpt.value = courseNum;

    for (let i = 1; i <= 4; i++) {
      const card = this.getScopedEl(`card_course_${i}`);
      const chk = this.getScopedEl(`chk_course_${i}`);
      const isSelected = (i === courseNum);

      if (chk) chk.checked = isSelected;
      if (card) {
        if (isSelected) {
          card.classList.add('active');
          card.classList.add('selected');
        } else {
          card.classList.remove('active');
          card.classList.remove('selected');
        }
      }
    }

    this.notifyChange();
  }

  onPainSliderInput(val) {
    this.selectPainScaleScore(val);
  }

  selectPainScaleScore(val) {
    if (val === '' || val === null || val === undefined) {
      const input = this.getScopedEl('inp_pain_scale_score');
      if (input) input.value = '';
      const slider = this.getScopedEl('p7_range_slider');
      if (slider) slider.value = 0;
      const textEl = this.getScopedEl('p7_scale_level_text');
      if (textEl) {
        textEl.textContent = 'Chưa đánh giá / Unrated';
        textEl.style.color = 'var(--text-muted, #64748b)';
      }
      this.notifyChange();
      return;
    }

    const num = Math.min(38, Math.max(0, parseInt(val) || 0));
    
    const input = this.getScopedEl('inp_pain_scale_score');
    if (input && parseInt(input.value) !== num) {
      input.value = num;
    }

    const slider = this.getScopedEl('p7_range_slider');
    if (slider && parseInt(slider.value) !== num) {
      slider.value = num;
    }

    // Update classification text & color theo chuẩn chia: 0-12 (Cảm thụ), 12-28 (Chưa xác định), 29-38 (Thần kinh)
    const textEl = this.getScopedEl('p7_scale_level_text');
    if (textEl) {
      if (num <= 12) {
        textEl.textContent = 'Đau cảm thụ / Nociceptive (0 - 12) (< 15% yếu tố đau TK)';
        textEl.style.color = '#16a34a';
      } else if (num <= 28) {
        textEl.textContent = 'Chưa xác định / Unclear (12 - 28) (Kết quả không rõ ràng)';
        textEl.style.color = '#d97706';
      } else {
        textEl.textContent = 'Đau thần kinh / Neuropathic (29 - 38) (> 90% có yếu tố đau TK)';
        textEl.style.color = '#dc2626';
      }
    }

    this.notifyChange();
  }"""

if old_course in code:
    code = code.replace(old_course, new_course, 1)
    print("[OK] Updated selectPainCourse & selectPainScaleScore.")
else:
    print("[ERROR] old_course not found!")
    sys.exit(1)

# 9. Update calculateDN4Score
old_dn4 = """  calculateDN4Score() {
    const dn4Ids = [
      'dn4_burning', 'dn4_painful_cold', 'dn4_electric_shocks',
      'dn4_pins_needles', 'dn4_tingling', 'dn4_numbness', 'dn4_itching',
      'dn4_hypoesthesia_touch', 'dn4_hypoesthesia_prick', 'dn4_brushing'
    ];
    let score = 0;
    dn4Ids.forEach(id => {
      const chk = document.getElementById(`chk_${id}`) || document.getElementById(id);
      if (chk && chk.checked) score++;
    });
    const scoreSummary = document.getElementById('dn4ScoreSummary') || document.getElementById('val_dn4_score');
    if (scoreSummary) scoreSummary.textContent = score;
    const inpEl = document.getElementById('inp_dn4_score') || document.getElementById('dn4_score');
    if (inpEl) inpEl.value = score;
    return score;
  }"""

new_dn4 = """  calculateDN4Score() {
    const dn4Ids = [
      'dn4_burning', 'dn4_painful_cold', 'dn4_electric_shocks',
      'dn4_pins_needles', 'dn4_tingling', 'dn4_numbness', 'dn4_itching',
      'dn4_hypoesthesia_touch', 'dn4_hypoesthesia_prick', 'dn4_brushing'
    ];
    let score = 0;
    dn4Ids.forEach(id => {
      const chk = this.getScopedEl(`chk_${id}`) || this.getScopedEl(id);
      if (chk && chk.checked) score++;
    });
    const scoreSummary = this.getScopedEl('dn4ScoreSummary') || this.getScopedEl('val_dn4_score');
    if (scoreSummary) scoreSummary.textContent = score;
    const inpEl = this.getScopedEl('inp_dn4_score') || this.getScopedEl('dn4_score');
    if (inpEl) inpEl.value = score;
    this.notifyChange();
    return score;
  }"""

if old_dn4 in code:
    code = code.replace(old_dn4, new_dn4, 1)
    print("[OK] Updated calculateDN4Score.")
else:
    print("[ERROR] old_dn4 not found!")
    sys.exit(1)

# 10. Update selectBeckOption & calculateBeckScore
old_beck = """  selectBeckOption(groupId, level) {
    const hiddenInp = document.getElementById(`inp_beck_group_${groupId}`);
    if (hiddenInp) hiddenInp.value = level;

    // Cập nhật giao diện 4 thẻ tùy chọn trong nhóm
    for (let l = 0; l <= 3; l++) {
      const card = document.getElementById(`beck_card_${groupId}_${l}`);
      if (card) {
        if (l === level) {
          card.classList.add('active');
          card.classList.add('selected');
        } else {
          card.classList.remove('active');
          card.classList.remove('selected');
        }
      }
      const radio = document.getElementById(`radio_beck_${groupId}_${l}`);
      if (radio) {
        radio.checked = (l === level);
      }
    }

    this.beckScores[groupId] = level;
    this.calculateBeckScore();

    // Trigger form change for real-time live preview synchronization
    if (typeof window.onFormChange === 'function') {
      window.onFormChange();
    }
  }

  selectBeckSelect(groupId, val) {
    this.selectBeckOption(groupId, parseInt(val) || 0);
  }

  calculateBeckScore() {
    let total = 0;
    let hasAnswer = false;
    ['a', 'b', 'c', 'd', 'e', 'f', 'g', 'h', 'i', 'j', 'k', 'l', 'm'].forEach(grp => {
      const hiddenInp = document.getElementById(`inp_beck_group_${grp}`);
      if (hiddenInp && hiddenInp.value !== "") {
        total += parseInt(hiddenInp.value) || 0;
        hasAnswer = true;
      } else if (this.beckScores[grp] !== undefined && this.beckScores[grp] !== "") {
        total += parseInt(this.beckScores[grp]) || 0;
        hasAnswer = true;
      }
    });

    const displayEl = document.getElementById('inp_beck_score_display');
    const valEl = document.getElementById('val_beck_score');
    const inpEl = document.getElementById('inp_beck_score');
    const sevEl = document.getElementById('beck_severity_text');
    const levelInp = document.getElementById('inp_beck_level');
    const scoreDisplay = document.getElementById('beckScoreDisplay');

    if (!hasAnswer) {
      if (displayEl) displayEl.textContent = '--';
      if (valEl) valEl.textContent = '--';
      if (inpEl) inpEl.value = '';
      if (sevEl) sevEl.textContent = 'Chưa đánh giá thang điểm Beck';
      if (levelInp) levelInp.value = '';
      if (scoreDisplay) scoreDisplay.textContent = '-- / 39';
      return '';
    }

    if (displayEl) displayEl.textContent = total;
    if (valEl) valEl.textContent = total;
    if (inpEl) inpEl.value = total;

    let levelText = "Đánh giá: Không có biểu hiện trầm cảm hoặc ở mức tối thiểu (0 - 3 điểm)";
    let rawLevel = "Không có biểu hiện trầm cảm hoặc ở mức tối thiểu";

    if (total <= 3) {
      levelText = "Đánh giá: Không có biểu hiện trầm cảm hoặc ở mức tối thiểu (0 - 3 điểm)";
      rawLevel = "Không có biểu hiện trầm cảm hoặc ở mức tối thiểu";
    } else if (total <= 7) {
      levelText = "Đánh giá: Trầm cảm mức độ nhẹ (4 - 7 điểm)";
      rawLevel = "Trầm cảm mức độ nhẹ";
    } else if (total <= 15) {
      levelText = "Đánh giá: Trầm cảm mức độ vừa (8 - 15 điểm)";
      rawLevel = "Trầm cảm mức độ vừa";
    } else {
      levelText = "Đánh giá: Trầm cảm mức độ nặng (≥ 16 điểm)";
      rawLevel = "Trầm cảm mức độ nặng";
    }

    if (sevEl) sevEl.textContent = levelText;
    if (levelInp) levelInp.value = rawLevel;

    // Cập nhật badge tổng điểm (thiết kế mới, trang 11)
    if (scoreDisplay) scoreDisplay.textContent = `${total} / 39`;

    return total;
  }"""

new_beck = """  selectBeckOption(groupId, level) {
    const hiddenInp = this.getScopedEl(`inp_beck_group_${groupId}`);
    if (hiddenInp) hiddenInp.value = level;

    // Cập nhật giao diện 4 thẻ tùy chọn trong nhóm
    for (let l = 0; l <= 3; l++) {
      const card = this.getScopedEl(`beck_card_${groupId}_${l}`);
      if (card) {
        if (l === level) {
          card.classList.add('active');
          card.classList.add('selected');
        } else {
          card.classList.remove('active');
          card.classList.remove('selected');
        }
      }
      const radio = this.getScopedEl(`radio_beck_${groupId}_${l}`);
      if (radio) {
        radio.checked = (l === level);
      }
    }

    this.beckScores[groupId] = level;
    this.calculateBeckScore();
    this.notifyChange();
  }

  selectBeckSelect(groupId, val) {
    this.selectBeckOption(groupId, parseInt(val) || 0);
  }

  calculateBeckScore() {
    let total = 0;
    let hasAnswer = false;
    ['a', 'b', 'c', 'd', 'e', 'f', 'g', 'h', 'i', 'j', 'k', 'l', 'm'].forEach(grp => {
      const hiddenInp = this.getScopedEl(`inp_beck_group_${grp}`);
      if (hiddenInp && hiddenInp.value !== "") {
        total += parseInt(hiddenInp.value) || 0;
        hasAnswer = true;
      } else if (this.beckScores[grp] !== undefined && this.beckScores[grp] !== "") {
        total += parseInt(this.beckScores[grp]) || 0;
        hasAnswer = true;
      }
    });

    const displayEl = this.getScopedEl('inp_beck_score_display');
    const valEl = this.getScopedEl('val_beck_score');
    const inpEl = this.getScopedEl('inp_beck_score');
    const sevEl = this.getScopedEl('beck_severity_text');
    const levelInp = this.getScopedEl('inp_beck_level');
    const scoreDisplay = this.getScopedEl('beckScoreDisplay');

    if (!hasAnswer) {
      if (displayEl) displayEl.textContent = '--';
      if (valEl) valEl.textContent = '--';
      if (inpEl) inpEl.value = '';
      if (sevEl) sevEl.textContent = 'Chưa đánh giá thang điểm Beck';
      if (levelInp) levelInp.value = '';
      if (scoreDisplay) scoreDisplay.textContent = '-- / 39';
      return '';
    }

    if (displayEl) displayEl.textContent = total;
    if (valEl) valEl.textContent = total;
    if (inpEl) inpEl.value = total;

    let levelText = "Đánh giá: Không có biểu hiện trầm cảm hoặc ở mức tối thiểu (0 - 3 điểm)";
    let rawLevel = "Không có biểu hiện trầm cảm hoặc ở mức tối thiểu";

    if (total <= 3) {
      levelText = "Đánh giá: Không có biểu hiện trầm cảm hoặc ở mức tối thiểu (0 - 3 điểm)";
      rawLevel = "Không có biểu hiện trầm cảm hoặc ở mức tối thiểu";
    } else if (total <= 7) {
      levelText = "Đánh giá: Trầm cảm mức độ nhẹ (4 - 7 điểm)";
      rawLevel = "Trầm cảm mức độ nhẹ";
    } else if (total <= 15) {
      levelText = "Đánh giá: Trầm cảm mức độ vừa (8 - 15 điểm)";
      rawLevel = "Trầm cảm mức độ vừa";
    } else {
      levelText = "Đánh giá: Trầm cảm mức độ nặng (≥ 16 điểm)";
      rawLevel = "Trầm cảm mức độ nặng";
    }

    if (sevEl) sevEl.textContent = levelText;
    if (levelInp) levelInp.value = rawLevel;

    // Cập nhật badge tổng điểm (thiết kế mới, trang 11)
    if (scoreDisplay) scoreDisplay.textContent = `${total} / 39`;

    return total;
  }"""

if old_beck in code:
    code = code.replace(old_beck, new_beck, 1)
    print("[OK] Updated selectBeckOption & calculateBeckScore.")
else:
    print("[ERROR] old_beck not found!")
    sys.exit(1)

# 11. Update collectCurrentFormData
old_collect = """    // 2. Checkboxes
    root.querySelectorAll('input[type="checkbox"]').forEach(el => {
      if (el.id || el.name) {
        const key = el.name || el.id;
        const rawKey = key.replace(/^(inp_|chk_)/, '');
        data[key] = el.checked;
        data[rawKey] = el.checked;
        if (el.id) data[el.id] = el.checked;
      }
    });"""

new_collect = """    // 2. Checkboxes
    root.querySelectorAll('input[type="checkbox"]').forEach(el => {
      if (el.id || el.name) {
        const key = el.name || el.id;
        const rawKey = key.replace(/^(inp_|chk_)/, '');
        data[key] = el.checked;
        // Chỉ gán data[rawKey] = el.checked nếu rawKey chưa có giá trị chuỗi (tránh đè text input Trang 4)
        if (data[rawKey] === undefined || typeof data[rawKey] === 'boolean') {
          data[rawKey] = el.checked;
        }
        if (el.id) data[el.id] = el.checked;
      }
    });"""

if old_collect in code:
    code = code.replace(old_collect, new_collect, 1)
    print("[OK] Updated collectCurrentFormData.")
else:
    print("[ERROR] old_collect not found!")
    sys.exit(1)

# 12. Update populateFormData for checkboxes to not mistake long strings for booleans
old_pop_chk = """    // 2. Checkboxes
    root.querySelectorAll('input[type="checkbox"]').forEach(el => {
      const id = el.id || '';
      const name = el.name || '';
      const rawId = id.replace(/^(inp_|chk_)/, '');
      const rawName = name.replace(/^(inp_|chk_)/, '');

      let checked = undefined;
      for (const k of [id, name, rawId, rawName]) {
        if (k && formData[k] !== undefined && formData[k] !== null) {
          checked = formData[k];
          break;
        }
      }

      if (checked !== undefined) {
        el.checked = (checked === true || checked === 'true' || checked === 1 || checked === '1' || checked === 'on');
      }"""

new_pop_chk = """    // 2. Checkboxes
    root.querySelectorAll('input[type="checkbox"]').forEach(el => {
      const id = el.id || '';
      const name = el.name || '';
      const rawId = id.replace(/^(inp_|chk_)/, '');
      const rawName = name.replace(/^(inp_|chk_)/, '');

      let checked = undefined;
      for (const k of [`chk_${rawId}`, id, name, rawId, rawName]) {
        if (k && formData[k] !== undefined && formData[k] !== null) {
          const valK = formData[k];
          if (typeof valK === 'boolean' || valK === 'true' || valK === 'false' || valK === 1 || valK === 0 || valK === '1' || valK === '0' || valK === 'on') {
            checked = valK;
            break;
          }
        }
      }

      if (checked !== undefined) {
        el.checked = (checked === true || checked === 'true' || checked === 1 || checked === '1' || checked === 'on');
      }"""

if old_pop_chk in code:
    code = code.replace(old_pop_chk, new_pop_chk, 1)
    print("[OK] Updated populateFormData checkboxes.")
else:
    print("[ERROR] old_pop_chk not found!")
    sys.exit(1)

with open(file_path, 'w', encoding='utf-8') as f:
    f.write(code)

print("\nSUCCESS: All patches successfully applied to pain_record_renderer.js!")
