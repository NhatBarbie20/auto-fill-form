/**
 * MediAI Doctor Portal - Exact Preview-Aligned 19-Page Vinmec Pain Record Interactive Renderer
 * Matches 100% of Document Flow, Field Sequence, Min/Max Ratings & Bilingual Labels from Official Vinmec Preview
 */

class PainRecordRenderer {
  constructor(containerId = 'formContentArea', navContainerId = 'pageNavList', maxPages = 19, instanceName = 'painRecordApp', onChangeCallback = null) {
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
        const match = courseCard.id ? courseCard.id.match(/card_course_(\d+)/) : null;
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
        this.calculateDN4Score(true);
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
  }

  async init() {
    this.container = document.getElementById(this.containerId) || document.getElementById('formContentArea') || document.getElementById('painRecordFormContent');
    this.navContainer = document.getElementById(this.navContainerId) || document.getElementById('pageNavList') || document.getElementById('pageJumpNav');

    try {
      const res = await fetch('/api/pain-record/schema');
      if (res.ok) {
        this.schema = await res.json();
      }
    } catch (e) {
      // Offline / standalone preview mode: schema is optional since renderPageContent has full built-in templates
      console.warn('Schema endpoint not available, rendering from built-in template definitions:', e);
    }

    try {
      this.renderNavigation();
      this.renderAllPages();
      this.setupScrollSpy();
      this.initScoreListeners();
      this.setupResizers();
      this.renderCriticalFieldsSuggestions();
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
      }
    } catch (e) {
      console.error('Failed to render pain record pages:', e);
      if (this.container) {
        this.container.innerHTML = `<div class="p-6 text-error text-center font-bold">❌ Không thể tải dữ liệu Bệnh Án Đau: ${e.message}</div>`;
      }
    }
  }

  renderNavigation() {
    if (!this.navContainer) return;
    this.navContainer.innerHTML = '';

    const titles = [
      "Trang 1: Bệnh án đau, thông tin người bệnh",
      "Trang 2: Tiền sử bệnh, thuốc, cơn đau",
      "Trang 3: Bệnh sử đau, miêu tả cơn đau",
      "Trang 4: Cuộc sống hàng ngày, chất lượng sống",
      "Trang 5: Đo cường độ đau thang điểm VAS",
      "Trang 6: Đánh giá đặc tính cơn đau",
      "Trang 7: Diễn tiến đau, thước đo, sơ đồ đau",
      "Trang 8: Bảng câu hỏi DN4 đau thần kinh",
      "Trang 9: Tiêu chuẩn chẩn đoán CRPS Budapest",
      "Trang 10: Thang trầm cảm Beck phần 1 A-G",
      "Trang 11: Thang trầm cảm Beck phần 2 H-M",
      "Trang 12: Khám cảm giác thần kinh toàn thân",
      "Trang 13: Khám cảm giác toàn thân mặt nghiêng",
      "Trang 14: Khám cảm giác cục bộ mặt, tay, vùng kín",
      "Trang 15: Quan sát lâm sàng, lịch sử điều trị",
      "Trang 16: Tổng hợp kết quả, căn nguyên",
      "Trang 17: Điều trị can thiệp, cam kết thủ thuật",
      "Trang 18: Chẩn đoán định hướng, kế hoạch",
      "Trang 19: Theo dõi định kỳ, tái khám"
    ];

    const totalPages = Math.min(titles.length, this.maxPages || 19);
    for (let i = 1; i <= totalPages; i++) {
      const btn = document.createElement('button');
      btn.id = `nav_page_btn_${i}`;
      btn.className = `w-full text-left p-2 rounded-lg text-xs font-semibold flex items-center gap-2 transition-all hover:bg-surface-container ${i === 1 ? 'bg-primary text-on-primary font-bold shadow-xs' : 'text-on-surface-variant'}`;
      btn.setAttribute('data-page', i);
      btn.innerHTML = `
        <span class="w-5 h-5 rounded-md flex items-center justify-center font-bold text-[10px] shrink-0 ${i === 1 ? 'bg-white/20 text-white' : 'bg-surface-container text-primary'}">
          ${i}
        </span>
        <span class="truncate font-medium text-[11px] flex-1">${titles[i - 1]}</span>
        <span class="toc-warning-dot hidden" title="Có thông tin quan trọng chưa điền"></span>
      `;
      btn.onclick = () => this.scrollToPage(i);
      this.navContainer.appendChild(btn);
    }
  }

  scrollToPage(pageNum) {
    this.currentPage = pageNum;
    this.updateActiveNavButton(pageNum);

    const targetEl = this.container
      ? (this.container.querySelector(`[data-page="${pageNum}"]`) || this.container.querySelector(`#page_section_${pageNum}`))
      : document.getElementById(`page_section_${pageNum}`);

    if (targetEl) {
      targetEl.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }

    // Tự động đóng modal Mục lục (Bottom Sheet) nếu đang mở trên Mobile
    const mSheetTOC = document.getElementById('mSheetTOC');
    if (mSheetTOC && mSheetTOC.classList.contains('show')) {
      mSheetTOC.classList.remove('show');
    }

    // Nếu đang ở chế độ Xem trước Bản in A4, cuộn iframe trực tiếp đến trang tương ứng
    const iframe = document.getElementById('previewA4Iframe') || document.getElementById('previewA4IframeMobile') || document.getElementById('histPdfFrame');
    if (iframe && iframe.contentWindow) {
      try {
        const doc = iframe.contentDocument || iframe.contentWindow.document;
        const sheet = doc.getElementById(`sheet_page_${pageNum}`);
        if (sheet) {
          sheet.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }
      } catch (e) {
        // cross-origin safety
      }
    }
  }

  updateActiveNavButton(pageNum) {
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
      }
      if (mobileTOCLabel) {
        const titles = [
          "Trang 1: Bệnh án đau & Thông tin người bệnh",
          "Trang 2: Tiền sử bệnh, Thuốc & Cơn đau",
          "Trang 3: Bệnh sử đau & Miêu tả cơn đau",
          "Trang 4: Cuộc sống hàng ngày & Chất lượng sống",
          "Trang 5: Đo cường độ đau (Thang điểm VAS)",
          "Trang 6: Đánh giá các đặc tính cơn đau",
          "Trang 7: Diễn tiến đau, Thước đo & Body Map",
          "Trang 8: Bảng câu hỏi DN4 (Đau thần kinh)",
          "Trang 9: Tiêu chuẩn chẩn đoán CRPS Budapest",
          "Trang 10: Thang trầm cảm Beck (Phần 1: A-G)",
          "Trang 11: Thang trầm cảm Beck (Phần 2: H-M)",
          "Trang 12: Khám cảm giác thần kinh toàn thân",
          "Trang 13: Khám cảm giác toàn thân mặt nghiêng",
          "Trang 14: Khám cảm giác cục bộ (Mặt, Tay, Vùng kín)",
          "Trang 15: Quan sát lâm sàng & Lịch sử điều trị",
          "Trang 16: Tổng hợp kết quả & Căn nguyên",
          "Trang 17: Điều trị có xâm lấn & Cam kết thủ thuật",
          "Trang 18: Chẩn đoán định hướng & Kế hoạch",
          "Trang 19: Theo dõi định kỳ (Tái khám)"
        ];
        if (titles[pageNum - 1]) {
          mobileTOCLabel.textContent = titles[pageNum - 1];
        }
      }
    }
  }

  setupScrollSpy() {
    if (!this.container) return;
    const pageSections = this.container.querySelectorAll('.page-block-container');
    
    this.observer = new IntersectionObserver((entries) => {
      entries.forEach(entry => {
        if (entry.isIntersecting) {
          const pageNum = parseInt(entry.target.getAttribute('data-page'));
          if (pageNum && pageNum !== this.currentPage) {
            this.updateActiveNavButton(pageNum);
          }
        }
      });
    }, {
      root: this.container,
      threshold: 0.2
    });

    pageSections.forEach(sec => this.observer.observe(sec));
  }

  // ==========================================
  // DOCUMENT-FLOW RENDERING HELPERS
  // ==========================================

  docRow(labelVi, labelEn, fieldId, pageNum, widthPct = 100, isBold = true, isLong = false) {
    const boldOpen = isBold ? '<strong>' : '';
    const boldClose = isBold ? '</strong>' : '';
    const enPart = labelEn ? ` <em>${labelEn}</em>:` : ':';

    return `
      <div class="doc-field-row" style="width: ${widthPct}%;" id="wrapper_${fieldId}">
        <span class="doc-field-label">${boldOpen}${labelVi}${boldClose}/${enPart}</span>
        <div class="doc-field-input-wrap">
          ${isLong ? 
            `<textarea id="inp_${fieldId}" data-page="${pageNum}" class="doc-input-textarea" rows="2"></textarea>` :
            `<input type="text" id="inp_${fieldId}" data-page="${pageNum}" class="doc-input-line" />`
          }
        </div>
      </div>
    `;
  }

  docFlexRow(rowsHtml) {
    return `<div class="doc-flex-row">${rowsHtml}</div>`;
  }

  docSectionTitle(titleVi, titleEn, marginTop = "mt-4") {
    return `<div class="doc-section-header ${marginTop}">${titleVi}/ <em>${titleEn}</em></div>`;
  }

  docCheckbox(labelVi, labelEn, fieldId, pageNum) {
    return `
      <label class="doc-chk-label" id="wrapper_${fieldId}">
        <input type="checkbox" id="chk_${fieldId}" data-page="${pageNum}" class="doc-chk-box"/>
        <span class="doc-chk-text"><strong>${labelVi}</strong>/ <em>${labelEn}</em></span>
      </label>
    `;
  }

  // ==========================================
  // RENDER ALL 19 PAGES (1:1 WITH PREVIEW FORM)
  // ==========================================

  renderAllPages() {
    if (!this.container) return;
    this.container.innerHTML = '';

    if (this.instanceName === 'painRecordApp') {
      const headerCard = document.createElement('div');
      headerCard.id = 'painRecordFormHeader';
      headerCard.className = 'bg-primary/5 border border-primary/20 rounded-xl p-4 flex flex-wrap items-center justify-between gap-3';
      headerCard.innerHTML = `
        <div>
          <div class="text-[10px] font-bold uppercase tracking-wider text-primary">VM - BS - V1 - 012 • CHUYÊN KHOA ĐIỀU TRỊ ĐAU (PAIN CLINIC)</div>
          <h2 class="text-base font-bold text-on-surface mt-0.5">BỆNH ÁN ĐAU TOÀN DIỆN</h2>
        </div>
        <button type="button" onclick="window.painRecordApp && window.painRecordApp.fillDemoSample()" class="px-3 py-1.5 rounded-lg bg-surface-container-lowest border border-outline-variant text-[11px] font-bold text-primary hover:bg-primary/10 transition-colors cursor-pointer">
          Điền nhanh dữ liệu mẫu
        </button>
      `;
      this.container.appendChild(headerCard);
    }

    const totalPages = this.maxPages || 19;
    for (let p = 1; p <= totalPages; p++) {
      const sheet = document.createElement('div');
      sheet.className = 'page-block-container font-sans select-text';
      sheet.id = `page_section_${p}`;
      sheet.setAttribute('data-page', p);

      sheet.innerHTML = this.renderPageContent(p);
      this.container.appendChild(sheet);
    }

    this.initPage7RulerGrid();
    this.calculateP6Score();
    this.calculateDN4Score();
    this.calculateBeckScore();
  }

  renderPageContent(p) {
    let h = '';

    // ================= TRANG 1 =================
    if (p === 1) {
      h += `
        <div class="page-block-header">
          <h2>Trang 1: Bệnh án đau, thông tin người bệnh</h2>
          <span class="page-tag">PAIN RECORD & PATIENT INFO</span>
        </div>

        <div class="section-subheading">THÔNG TIN KHÁM BAN ĐẦU <em>INITIAL VISIT RECORD</em></div>
        <div class="form-group">
          <label class="form-label">Bác sỹ điều trị đau <em>Pain Clinic Physician</em></label>
          <input type="text" class="form-input" id="inp_physician_name" name="physician_name">
        </div>
        <div class="form-group">
          <label class="form-label">Người bệnh <em>Patient</em></label>
          <input type="text" class="form-input" id="inp_patient_name" name="patient_name">
        </div>
        <div class="form-group">
          <label class="form-label">Mã người bệnh <em>PID</em></label>
          <input type="text" class="form-input" id="inp_pid" name="pid">
        </div>
        <div class="form-group">
          <label class="form-label">Hội chứng chính <em>Main syndrome</em></label>
          <input type="text" class="form-input" id="inp_main_syndrome" name="main_syndrome">
        </div>
        <div class="fields-grid-2">
          <div class="form-group">
            <label class="form-label">Ngày khám đầu <em>Date of first Visit</em></label>
            <input type="text" class="form-input" id="inp_date_of_first_visit" name="date_of_first_visit">
          </div>
          <div class="form-group">
            <label class="form-label">Điều dưỡng <em>Nurse</em></label>
            <input type="text" class="form-input" id="inp_nurse_name" name="nurse_name">
          </div>
        </div>

        <div class="section-subheading">THÔNG TIN NGƯỜI BỆNH <em>PATIENT INFORMATION</em></div>
        <div class="fields-grid-3">
          <div class="form-group">
            <label class="form-label">Ngày sinh <em>Date of Birth</em></label>
            <input type="text" class="form-input" id="inp_dob" name="dob">
          </div>
          <div class="form-group">
            <label class="form-label">Tuổi <em>Age</em></label>
            <input type="text" class="form-input" id="inp_age" name="age">
          </div>
          <div class="form-group">
            <label class="form-label">Giới tính <em>Gender</em></label>
            <select class="form-select" id="inp_gender" name="gender">
              <option value="Nam">Nam (Male)</option>
              <option value="Nữ">Nữ (Female)</option>
              <option value="Khác">Khác (Other)</option>
            </select>
          </div>
        </div>

        <div class="form-group">
          <label class="form-label">Địa chỉ <em>Address</em></label>
          <input type="text" class="form-input" id="inp_address" name="address">
        </div>

        <div class="fields-grid-2">
          <div class="form-group">
            <label class="form-label">Đất nước <em>Country</em></label>
            <input type="text" class="form-input" id="inp_country" name="country">
          </div>
          <div class="form-group">
            <label class="form-label">Quốc tịch <em>Nationality</em></label>
            <input type="text" class="form-input" id="inp_nationality" name="nationality">
          </div>
          <div class="form-group">
            <label class="form-label">Email</label>
            <input type="email" class="form-input" id="inp_email" name="email">
          </div>
          <div class="form-group">
            <label class="form-label">ĐT nhà <em>Home No</em></label>
            <input type="text" class="form-input" id="inp_home_phone" name="home_phone">
          </div>
          <div class="form-group">
            <label class="form-label">ĐT nơi làm việc <em>Work No</em></label>
            <input type="text" class="form-input" id="inp_work_phone" name="work_phone">
          </div>
          <div class="form-group">
            <label class="form-label">Di động <em>Mobile No</em></label>
            <input type="text" class="form-input" id="inp_mobile_phone" name="mobile_phone">
          </div>
        </div>

        <div class="form-group">
          <label class="form-label">Nghề nghiệp <em>Job</em></label>
          <input type="text" class="form-input" id="inp_job" name="job">
        </div>

        <div class="form-group">
          <label class="form-label">Bạn đã khám bác sĩ bao giờ chưa <em>Have you seen/ seeing a doctor?</em></label>
          <input type="text" class="form-input" id="inp_seen_doctor_before" name="seen_doctor_before">
        </div>
        <div class="form-group">
          <label class="form-label">Nếu có, tên và chuyên ngành của bác sĩ <em>If yes, Name of Doctor and Specialty</em></label>
          <input type="text" class="form-input" id="inp_doctor_name_specialty" name="doctor_name_specialty">
        </div>
        <div class="form-group">
          <label class="form-label">Tình trạng hôn nhân <em>Marital Status</em></label>
          <input type="text" class="form-input" id="inp_marital_status" name="marital_status">
        </div>
        <div class="form-group">
          <label class="form-label">Bạn có bao nhiêu người con <em>How many kids do you have?</em></label>
          <input type="text" class="form-input" id="inp_num_kids" name="num_kids">
        </div>
        <div class="form-group">
          <label class="form-label">Bạn có đang công tác không <em>Are you working?</em></label>
          <input type="text" class="form-input" id="inp_is_working" name="is_working">
        </div>
        <div class="form-group">
          <label class="form-label">Nghề nghiệp <em>Occupation</em></label>
          <input type="text" class="form-input" id="inp_occupation" name="occupation">
        </div>
        <div class="form-group">
          <label class="form-label">Nếu không còn công tác, bạn đã ngừng công tác vì lý do đau hay bệnh lý nào không <em>If not working, did you stop because of your pain/illness?</em></label>
          <input type="text" class="form-input" id="inp_stop_working_due_to_pain" name="stop_working_due_to_pain">
        </div>
        <div class="form-group">
          <label class="form-label">Bạn có bệnh lý mạn tính nào không <em>Do you have any chronic diseases?</em></label>
          <input type="text" class="form-input" id="inp_chronic_diseases" name="chronic_diseases">
        </div>
        <div class="form-group">
          <label class="form-label">Bạn có bị khuyết tật không <em>Any physical disability?</em></label>
          <input type="text" class="form-input" id="inp_physical_disability" name="physical_disability">
        </div>
      `;
    }

    // ================= TRANG 2 =================
    else if (p === 2) {
      h += `
        <div class="page-block-header">
          <h2>Trang 2: Tiền sử bệnh, thuốc, cơn đau</h2>
          <span class="page-tag">ANTECEDENTS / ASSOCIATED DISEASES</span>
        </div>

        <div class="section-subheading">DỊ ỨNG <em>ALLERGIES</em></div>
        <div class="form-group">
          <label class="form-label">Bạn có bị dị ứng không? (Thuốc, nhựa cao su, i-ốt...) <em>Do you have any allergies? (Medicines, latex, iodine...)</em></label>
          <input type="text" class="form-input" id="inp_allergies" name="allergies">
        </div>

        <div class="section-subheading">PHẪU THUẬT <em>SURGERY</em></div>
        <div class="form-group">
          <label class="form-label">Những can thiệp phẫu thuật bạn đã từng làm, thời gian nào? <em>List the surgical interventions you had in the past with the date?</em></label>
          <input type="text" class="form-input" id="inp_past_surgical_interventions" name="past_surgical_interventions">
        </div>
        <div class="form-group">
          <label class="form-label">Biến chứng trong và sau phẫu thuật <em>Any complication during or after surgery</em></label>
          <input type="text" class="form-input" id="inp_surgical_complications" name="surgical_complications">
        </div>

        <div class="section-subheading">THUỐC <em>MEDICAL</em></div>
        <div class="form-group">
          <label class="form-label">Liệt kê những bệnh lý khác đã từng mắc phải ngoài những bệnh lý từ nhỏ (trầm cảm, bệnh khác ...) <em>List the different diseases you have had outside of childhood illnesses: (depression, others...)</em></label>
          <textarea class="form-textarea" id="inp_non_childhood_diseases" name="non_childhood_diseases"></textarea>
        </div>
        <div class="form-group">
          <label class="form-label">Liệt kê tất cả các bệnh lý đang điều trị (hen, tiểu đường, tăng huyết áp ...) <em>List all the illnesses/disease you are treated for :(asthma, diabetes, hypertension...)</em></label>
          <textarea class="form-textarea" id="inp_current_treated_diseases" name="current_treated_diseases"></textarea>
        </div>

        <div class="section-subheading">ĐIỀU TRỊ <em>TREATMENTS</em></div>
        <div class="form-group">
          <label class="form-label">Tên thuốc và liều dùng <em>List and dosage</em></label>
          <textarea class="form-textarea" id="inp_medications_and_dosage" name="medications_and_dosage"></textarea>
        </div>

        <div class="form-group">
          <label class="form-label">Bạn có đang dùng thuốc chống đông không? (Đường uống hay tiêm) <em>Are you under anti coagulants? (Oral or injectable)</em></label>
          <input type="text" class="form-input" id="inp_under_anticoagulants" name="under_anticoagulants">
        </div>
        <div class="fields-grid-2">
          <div class="form-group">
            <label class="form-label">Thuốc <em>Medication</em></label>
            <input type="text" class="form-input" id="inp_anticoagulant_name" name="anticoagulant_name">
          </div>
          <div class="form-group">
            <label class="form-label">Liều dùng <em>Dosage</em></label>
            <input type="text" class="form-input" id="inp_anticoagulant_dosage" name="anticoagulant_dosage">
          </div>
        </div>
        <div class="form-group">
          <label class="form-label">Lý do điều trị <em>Reason of this treatment</em></label>
          <input type="text" class="form-input" id="inp_anticoagulant_reason" name="anticoagulant_reason">
        </div>

        <div class="form-group">
          <label class="form-label">Bạn có đang dùng thuốc chống ngưng tập tiểu cầu không? <em>Are you under anti platelet?</em></label>
          <input type="text" class="form-input" id="inp_under_antiplatelet" name="under_antiplatelet">
        </div>
        <div class="fields-grid-2">
          <div class="form-group">
            <label class="form-label">Thuốc <em>Medication</em></label>
            <input type="text" class="form-input" id="inp_antiplatelet_name" name="antiplatelet_name">
          </div>
          <div class="form-group">
            <label class="form-label">Liều dùng <em>Dosage</em></label>
            <input type="text" class="form-input" id="inp_antiplatelet_dosage" name="antiplatelet_dosage">
          </div>
        </div>
        <div class="form-group">
          <label class="form-label">Lý do điều trị <em>Reason of this treatment</em></label>
          <input type="text" class="form-input" id="inp_antiplatelet_reason" name="antiplatelet_reason">
        </div>

        <div class="section-subheading">CƠN ĐAU <em>PAIN</em></div>
        <div class="form-group">
          <label class="form-label">Theo bạn, những nguyên nhân dẫn đến cơn đau của bạn là gì ? <em>List according to you the cause(s) of your pain?</em></label>
          <textarea class="form-textarea" id="inp_patient_causes" name="patient_causes"></textarea>
        </div>
        <div class="form-group">
          <label class="form-label">Liệt kê các phương pháp điều trị đau hiệu quả bạn từng sử dụng, thời gian và hiệu quả <em>List all the treatments you have benefited for you pain with date and effect</em></label>
          <textarea class="form-textarea" id="inp_benefited_treatments" name="benefited_treatments"></textarea>
        </div>
        <div class="form-group">
          <label class="form-label">Liệt kê những xét nghiệm cận lâm sàng bạn từng làm liên quan đến cơn đau (MRI, CT, máu ...) và kết quả <em>List all explorations (MRI, scanner, blood tests...) and results</em></label>
          <textarea class="form-textarea" id="inp_explorations_and_results" name="explorations_and_results"></textarea>
        </div>
      `;
    }

    // ================= TRANG 3 =================
    else if (p === 3) {
      h += `
        <div class="page-block-header">
          <h2>Trang 3: Bệnh sử đau, miêu tả cơn đau</h2>
          <span class="page-tag">HISTORY OF THE PAIN & DESCRIPTION</span>
        </div>

        <div class="section-subheading">BỆNH SỬ ĐAU <em>HISTORY OF THE PAIN</em></div>
        <div class="fields-grid-2">
          <div class="form-group">
            <label class="form-label">Ngày bắt đầu <em>Start Date</em></label>
            <input type="text" class="form-input" id="inp_start_date" name="start_date">
          </div>
          <div class="form-group">
            <label class="form-label">Ngày bắt đầu tăng đau <em>Aggravation Date</em></label>
            <input type="text" class="form-input" id="inp_aggravation_date" name="aggravation_date">
          </div>
          <div class="form-group">
            <label class="form-label">Vị trí ban đầu <em>Primary Location</em></label>
            <input type="text" class="form-input" id="inp_primary_location" name="primary_location">
          </div>
          <div class="form-group">
            <label class="form-label">Vị trí lan tỏa <em>Extension</em></label>
            <input type="text" class="form-input" id="inp_extension" name="extension">
          </div>
        </div>

        <div class="form-group">
          <label class="form-label">Kiểu khởi phát <em>Onset</em></label>
          <div class="checkbox-pill-grid grid-col-4">
            <label class="checkbox-pill"><input type="checkbox" id="chk_suddenly" name="suddenly"><span class="custom-box">✔</span> Đột ngột / <em>Suddenly</em></label>
            <label class="checkbox-pill"><input type="checkbox" id="chk_spontaneously" name="spontaneously"><span class="custom-box">✔</span> Tự phát / <em>Spontaneously</em></label>
            <label class="checkbox-pill"><input type="checkbox" id="chk_progressive" name="progressive"><span class="custom-box">✔</span> Từ từ / <em>Progressive</em></label>
            <label class="checkbox-pill"><input type="checkbox" id="chk_trigger" name="trigger"><span class="custom-box">✔</span> Nhói / <em>Trigger</em></label>
          </div>
        </div>

        <div class="form-group">
          <label class="form-label">Sự tiến triển <em>Evolution</em></label>
          <textarea class="form-textarea" id="inp_evolution" name="evolution"></textarea>
        </div>

        <div class="section-subheading">MIÊU TẢ CƠN ĐAU HIỆN TẠI - TỪ DÀNH CHO NGƯỜI BỆNH <em>TERMS USED BY THE PATIENT (12 DESCRIPTORS)</em></div>
        <div class="checkbox-pill-grid grid-col-3">
          <label class="checkbox-pill"><input type="checkbox" id="chk_beating" name="beating"><span class="custom-box">✔</span> Đau như cú đấm / <em>Beating</em></label>
          <label class="checkbox-pill"><input type="checkbox" id="chk_crushed" name="crushed"><span class="custom-box">✔</span> Đau thắt / <em>Crushed</em></label>
          <label class="checkbox-pill"><input type="checkbox" id="chk_burning" name="burning"><span class="custom-box">✔</span> Đau bỏng rát / <em>Burning</em></label>
          <label class="checkbox-pill"><input type="checkbox" id="chk_tingling" name="tingling"><span class="custom-box">✔</span> Đau râm ran / <em>Tingling</em></label>
          <label class="checkbox-pill"><input type="checkbox" id="chk_stabbing" name="stabbing"><span class="custom-box">✔</span> Đau như dao đâm / <em>Stabbing</em></label>
          <label class="checkbox-pill"><input type="checkbox" id="chk_radiating" name="radiating"><span class="custom-box">✔</span> Đau lan tỏa / <em>Radiating</em></label>
          <label class="checkbox-pill"><input type="checkbox" id="chk_cramps" name="cramps"><span class="custom-box">✔</span> Đau như chuột rút / <em>Cramps</em></label>
          <label class="checkbox-pill"><input type="checkbox" id="chk_electric_shock" name="electric_shock"><span class="custom-box">✔</span> Cảm giác điện giật / <em>Electric shock</em></label>
          <label class="checkbox-pill"><input type="checkbox" id="chk_scratching" name="scratching"><span class="custom-box">✔</span> Ngứa / <em>Scratching</em></label>
          <label class="checkbox-pill"><input type="checkbox" id="chk_clenching" name="clenching"><span class="custom-box">✔</span> Đau thắt / <em>Clenching</em></label>
          <label class="checkbox-pill"><input type="checkbox" id="chk_slenderness" name="slenderness"><span class="custom-box">✔</span> Đau âm ỉ / <em>Slenderness</em></label>
          <label class="checkbox-pill"><input type="checkbox" id="chk_pins_and_needles" name="pins_and_needles"><span class="custom-box">✔</span> Đau như kim châm / <em>Pins and needles</em></label>
        </div>

        <div class="section-subheading">SỰ XUẤT HIỆN VÀ CƯỜNG ĐỘ ĐAU <em>TERMS OF APPEARANCE AND INTENSITY (0-10)</em></div>
        <div class="space-y-2">
          <div class="form-group">
            <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
              <label class="checkbox-pill"><input type="checkbox" id="chk_continuous_pain" name="continuous_pain"><span class="custom-box">✔</span> Đau liên tục / <em>Continuous pain</em></label>
              <div style="display:flex; gap:6px; align-items:center;" class="text-xs">
                <span>Nhỏ nhất:</span><input type="text" style="width:50px;" class="form-input" id="inp_continuous_pain_min" name="continuous_pain_min">
                <span>Lớn nhất:</span><input type="text" style="width:50px;" class="form-input" id="inp_continuous_pain_max" name="continuous_pain_max">
              </div>
            </div>
          </div>
          <div class="form-group">
            <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
              <label class="checkbox-pill"><input type="checkbox" id="chk_intermittent_pain" name="intermittent_pain"><span class="custom-box">✔</span> Đau từng hồi / <em>Intermittent pain</em></label>
              <div style="display:flex; gap:6px; align-items:center;" class="text-xs">
                <span>Nhỏ nhất:</span><input type="text" style="width:50px;" class="form-input" id="inp_intermittent_pain_min" name="intermittent_pain_min">
                <span>Lớn nhất:</span><input type="text" style="width:50px;" class="form-input" id="inp_intermittent_pain_max" name="intermittent_pain_max">
              </div>
            </div>
          </div>
          <div class="form-group">
            <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
              <label class="checkbox-pill"><input type="checkbox" id="chk_pain_by_crisis" name="pain_by_crisis"><span class="custom-box">✔</span> Đau theo cơn / <em>Pain by crisis</em></label>
              <div style="display:flex; gap:6px; align-items:center;" class="text-xs">
                <span>Nhỏ nhất:</span><input type="text" style="width:50px;" class="form-input" id="inp_pain_by_crisis_min" name="pain_by_crisis_min">
                <span>Lớn nhất:</span><input type="text" style="width:50px;" class="form-input" id="inp_pain_by_crisis_max" name="pain_by_crisis_max">
              </div>
            </div>
          </div>
        </div>

        <div class="form-group" style="margin-top:6px;">
          <label class="form-label">Đau do kích thích - Nguyên nhân <em>Provocated pain - Cause</em></label>
          <input type="text" class="form-input" id="inp_provocated_cause" name="provocated_cause">
        </div>
        <div class="form-group">
          <label class="form-label">Cơn đau tự phát - Ban ngày <em>Spontaneous pain - Day time</em></label>
          <input type="text" class="form-input" id="inp_spontaneous_daytime" name="spontaneous_daytime">
        </div>
        <div class="form-group">
          <label class="form-label">Loại hoạt động <em>Type of activity</em></label>
          <input type="text" class="form-input" id="inp_type_of_activity" name="type_of_activity">
        </div>

        <div class="section-subheading">YẾU TỐ LÀM TĂNG ĐAU <em>FACTORS AGGRAVATING PAIN (16 ITEMS)</em></div>
        <div class="checkbox-pill-grid grid-col-4">
          <label class="checkbox-pill"><input type="checkbox" id="chk_mechanical" name="mechanical"><span class="custom-box">✔</span> Cơ học / <em>Mechanical</em></label>
          <label class="checkbox-pill"><input type="checkbox" id="chk_movement" name="movement"><span class="custom-box">✔</span> Cử động / <em>Movement</em></label>
          <label class="checkbox-pill"><input type="checkbox" id="chk_walking" name="walking"><span class="custom-box">✔</span> Đi bộ / <em>Walking</em></label>
          <label class="checkbox-pill"><input type="checkbox" id="chk_distance" name="distance"><span class="custom-box">✔</span> Khoảng cách / <em>Distance</em></label>
          <label class="checkbox-pill"><input type="checkbox" id="chk_positional" name="positional"><span class="custom-box">✔</span> Tư thế / <em>Positional</em></label>
          <label class="checkbox-pill"><input type="checkbox" id="chk_standing" name="standing"><span class="custom-box">✔</span> Đứng / <em>Standing</em></label>
          <label class="checkbox-pill"><input type="checkbox" id="chk_lying" name="lying"><span class="custom-box">✔</span> Nằm / <em>Lying</em></label>
          <label class="checkbox-pill"><input type="checkbox" id="chk_sitting" name="sitting"><span class="custom-box">✔</span> Ngồi / <em>Sitting</em></label>
          <label class="checkbox-pill"><input type="checkbox" id="chk_skin_contact" name="skin_contact"><span class="custom-box">✔</span> Tiếp xúc da / <em>Skin contact</em></label>
          <label class="checkbox-pill"><input type="checkbox" id="chk_simple_contact" name="simple_contact"><span class="custom-box">✔</span> Tiếp xúc đơn thuần / <em>Simple contact</em></label>
          <label class="checkbox-pill"><input type="checkbox" id="chk_local_cold" name="local_cold"><span class="custom-box">✔</span> Tiếp xúc lạnh / <em>Local cold</em></label>
          <label class="checkbox-pill"><input type="checkbox" id="chk_local_heat" name="local_heat"><span class="custom-box">✔</span> Tiếp xúc nóng / <em>Local heat</em></label>
          <label class="checkbox-pill"><input type="checkbox" id="chk_other_factors" name="other_factors"><span class="custom-box">✔</span> Các yếu tố khác / <em>Other factors</em></label>
          <label class="checkbox-pill"><input type="checkbox" id="chk_fatigue" name="fatigue"><span class="custom-box">✔</span> Mệt mỏi / <em>Fatigue</em></label>
          <label class="checkbox-pill"><input type="checkbox" id="chk_stress" name="stress"><span class="custom-box">✔</span> Căng thẳng / <em>Stress</em></label>
          <label class="checkbox-pill"><input type="checkbox" id="chk_others" name="others"><span class="custom-box">✔</span> Khác / <em>Others</em></label>
        </div>
      `;
    }

    // ================= TRANG 4 =================
    else if (p === 4) {
      const itemsP4 = [
        ["Sinh hoạt gia đình", "Family activities", "family_activities"],
        ["Sinh hoạt cá nhân", "Personal leisure activities", "personal_leisure"],
        ["Hoạt động xã hội và các mối quan hệ", "Social and relational activities", "social_relations"],
        ["Công việc", "Work", "work"],
        ["Tính cách (dễ bị kích động)", "Character (irritability)", "character_irritability"],
        ["Chức năng nhận thức (sự tập trung)", "Cognitive functions (concentration)", "cognitive_concentration"],
        ["Giấc ngủ", "Sleep", "sleep"],
        ["Tâm trạng", "Mood", "mood"],
        ["Có suy giảm chức năng nào của cơ thể không", "Is there a loss of body function", "loss_of_body_function"],
        ["Có mất tự chủ không (không thể lái xe?)", "Is there a loss of autonomy (cannot drive?)", "loss_of_autonomy"],
        ["Có mất khả năng tham gia các hoạt động xã hội không?", "Is there a loss of participation in social life?", "loss_of_social_participation"],
        ["Môi trường của người bệnh", "Environment of the patient", "patient_environment"],
        ["Điều kiện làm việc có làm cơn đau trầm trọng hơn không?", "Does working conditions have an influence on aggravating pain?", "work_conditions_aggravate"],
        ["Điều trị đau có được bồi thường về tài chính không?", "Is there any financial procedure compensation with the pain", "financial_compensation"]
      ];

      h += `
        <div class="page-block-header">
          <h2>Trang 4: Cuộc sống hàng ngày, chất lượng sống</h2>
          <span class="page-tag">DAILY LIFE IMPACT (14 ITEMS)</span>
        </div>

        <div class="section-subheading">TÁC ĐỘNG CỦA CƠN ĐAU LÊN <em>IMPACT OF PAIN ON</em></div>
        
        <div class="space-y-2">
          ${itemsP4.map(([vi, en, id]) => `
            <div class="form-group" id="wrapper_${id}">
              <label class="form-label">${vi} <em>${en}</em></label>
              <div style="display:flex; gap:8px;">
                <input type="text" class="form-input flex-grow" id="inp_${id}" name="${id}">
                <label class="checkbox-pill shrink-0" style="white-space:nowrap;">
                  <input type="checkbox" id="chk_${id}" name="chk_${id}">
                  <span class="custom-box">✔</span> Có
                </label>
              </div>
            </div>
          `).join('')}
        </div>
      `;
    }

    // ================= TRANG 5 =================
    else if (p === 5) {
      h += `
        <div class="page-block-header">
          <h2>Trang 5: Đo cường độ đau thang điểm VAS</h2>
          <span class="page-tag">MEASURING THE INTENSITY OF PAIN</span>
        </div>

        <!-- THƯỚC ĐO VAS HỘP HƯỚNG DẪN Y NGUYÊN NỘI DUNG -->
        <div class="section-subheading">
          <span>Thước đo/ <em>Scale 1</em>: Thang điểm cường độ đau dạng nhìn (VAS)/ <em>Visual Analog Scale (VAS)</em></span>
        </div>

        <div class="vas-instruction-box">
          <div>Chúng tôi khuyên bạn nên sử dụng thang điểm để giúp bạn đo mức độ đau</div>
          <em>We advise you to use a pain thermometer to help you measure the intensity of the pain:</em>
          
          <div style="margin-top:4px;">Cường độ đau có thể xác định bằng đường thẳng như ví dụ dưới đây</div>
          <em>Pain intensity can be defined with a line like the one in the example below:</em>
          
          <div style="margin-top:4px;">Một đầu thể hiện «mức đau cao nhất có thể», điểm đau càng lệch về đầu này cơn đau càng nhiều</div>
          <em>One extremity shows the «maximum imaginable pain», more the line is near to the end, your pain is worse.</em>
          
          <div style="margin-top:4px;">Một đầu khác thể hiện mức «không đau», nếu điểm đau càng lệch về đầu này cơn đau càng ít</div>
          <em>The other extremity shows that there is «no pain», if the line is near to the start, it means you do not feel any pain.</em>

          <!-- Line with 2 extremities -->
          <div class="vas-line-example">
            <div><strong>Không đau</strong><br><em style="margin-bottom:0;">No pain</em></div>
            <div class="vas-line-track">
              <span class="vas-line-pointer" id="vasLinePointer">✕ (<span id="vasLineVal">8</span>)</span>
            </div>
            <div style="text-align:right;"><strong>Mức đau cao nhất có thể</strong><br><em style="margin-bottom:0;">Maximum imaginable pain</em></div>
          </div>
        </div>

        <!-- 1. CƠN ĐAU HIỆN TẠI -->
        <div class="vas-rating-card">
          <div class="vas-rating-header">
            <div class="vas-rating-title">
              <strong>1. Bạn cảm thấy cơn đau hiện tại như thế nào?</strong><br>
              <em>How would you assess your pain now, at this moment?</em>
            </div>
            <div class="vas-rating-badge" id="badge_vas_current">8 / 10</div>
          </div>
          <div class="vas-btn-grid" id="grid_vas_current">
            ${[0,1,2,3,4,5,6,7,8,9,10].map(v => `
              <button type="button" class="vas-num-btn ${v === 8 ? 'active' : ''}" data-val="${v}" onclick="${this.instanceName}.selectVasLevel('vas_current', ${v})">${v}</button>
            `).join('')}
          </div>
          <div class="vas-scale-legend">
            <span>Không đau / <em>None</em></span>
            <span>Đau nhiều nhất / <em>Max</em></span>
          </div>
          <input type="hidden" id="inp_vas_current" name="vas_current" value="8">
          <input type="hidden" id="inp_vas_score" name="vas_score" value="8">
          <input type="hidden" id="inp_vas_now" name="vas_now" value="8">
        </div>

        <!-- 2. ĐAU NHẤT TRONG 4 TUẦN -->
        <div class="vas-rating-card">
          <div class="vas-rating-header">
            <div class="vas-rating-title">
              <strong>2. Cơn đau nhiều nhất trong 4 tuần qua như thế nào?</strong><br>
              <em>How strong was the strongest pain during the past 4 weeks?</em>
            </div>
            <div class="vas-rating-badge" id="badge_vas_max">9 / 10</div>
          </div>
          <div class="vas-btn-grid" id="grid_vas_max">
            ${[0,1,2,3,4,5,6,7,8,9,10].map(v => `
              <button type="button" class="vas-num-btn ${v === 9 ? 'active' : ''}" data-val="${v}" onclick="${this.instanceName}.selectVasLevel('vas_max', ${v})">${v}</button>
            `).join('')}
          </div>
          <div class="vas-scale-legend">
            <span>Không đau / <em>None</em></span>
            <span>Đau nhiều nhất / <em>Max</em></span>
          </div>
          <input type="hidden" id="inp_vas_max" name="vas_max" value="9">
          <input type="hidden" id="inp_vas_strongest_4weeks" name="vas_strongest_4weeks" value="9">
        </div>

        <!-- 3. TRUNG BÌNH TRONG 4 TUẦN -->
        <div class="vas-rating-card">
          <div class="vas-rating-header">
            <div class="vas-rating-title">
              <strong>3. Trung bình các cơn đau trong 4 tuần qua như thế nào?</strong><br>
              <em>How strong was the pain during the past 4 weeks on average?</em>
            </div>
            <div class="vas-rating-badge" id="badge_vas_min">4 / 10</div>
          </div>
          <div class="vas-btn-grid" id="grid_vas_min">
            ${[0,1,2,3,4,5,6,7,8,9,10].map(v => `
              <button type="button" class="vas-num-btn ${v === 4 ? 'active' : ''}" data-val="${v}" onclick="${this.instanceName}.selectVasLevel('vas_min', ${v})">${v}</button>
            `).join('')}
          </div>
          <div class="vas-scale-legend">
            <span>Không đau / <em>None</em></span>
            <span>Đau nhiều nhất / <em>Max</em></span>
          </div>
          <input type="hidden" id="inp_vas_min" name="vas_min" value="4">
          <input type="hidden" id="inp_vas_average_4weeks" name="vas_average_4weeks" value="4">
        </div>
      `;
    }

    // ================= TRANG 6 =================
    else if (p === 6) {
      const qP6 = [
        [1, "1. Bạn có đau bỏng rát (đau nhức) tại vị trí đánh dấu không?", "Do you suffer from a burning sensation (e.g., stinging nettles) in the marked areas?"],
        [2, "2. Bạn có cảm giác râm ran ở vị trí đau không (như kiến bò hay tê điện)?", "Do you have a tingling or prickling sensation in the area of your pain (like crawling ants or electrical tingling)?"],
        [3, "3. Đau khi dùng miếng vải hay khăn chạm nhẹ vào vùng đau?", "Is light touching with a cloth or towel painful?"],
        [4, "4. Bạn có cơn đau đột ngột nào như điện giật ở khu vực đau không?", "Do you have sudden pain attacks in the area of your pain, like electric shocks?"],
        [5, "5. Khu vực bị đau cảm thấy nóng hay lạnh khi tắm?", "Is cold or heat (bath water) in this area occasionally painful?"],
        [6, "6. Bạn có bị tê bì tại vị trí đánh dấu không?", "Do you suffer from a sensation of numbness in the areas that you marked?"],
        [7, "7. Bạn có bị tức nhẹ tại vị trí đau không (khi ấn ngón tay, khi chạm vào điểm đau kích thích)?", "Does slight pressure in this area, e.g., with a finger, trigger pain?"]
      ];

      const optsP6 = [
        [0, "Không bao giờ", "Never"],
        [1, "Không rõ", "Hardly noticed"],
        [2, "Ít khi", "Slightly"],
        [3, "Thường xuyên", "Moderately"],
        [4, "Nhiều", "Strongly"],
        [5, "Rất nhiều", "Very strongly"]
      ];

      h += `
        <div class="page-block-header">
          <h2>Trang 6: Đánh giá đặc tính cơn đau</h2>
          <span class="page-tag">PAIN CHARACTERISTICS EVALUATION (7 QUESTIONS)</span>
        </div>

        <div style="font-size:12px; color:var(--text-muted); margin-bottom:6px;">
          Chọn mức độ tương ứng theo từng hàng từ 0 (Không bao giờ) đến 5 (Rất nhiều):
        </div>

        ${qP6.map(([qNum, vi, en]) => `
          <div class="p6-question-card" id="wrapper_p6_q${qNum}">
            <div class="p6-question-title">
              ${vi}
              <em>${en}</em>
            </div>
            <div class="p6-options-grid" id="grid_p6_q${qNum}">
              ${optsP6.map(([lvl, lvi, len]) => `
                <div class="p6-option-btn" data-val="${lvl}" onclick="${this.instanceName}.selectP6Option(${qNum}, ${lvl})">
                  <div class="opt-tick">✔</div>
                  <div class="opt-level">${lvl}</div>
                  <div class="opt-text-vi">${lvi}</div>
                  <div class="opt-text-en">${len}</div>
                </div>
              `).join('')}
            </div>
            <input type="hidden" id="inp_p6_q${qNum}" name="p6_q${qNum}" value="">
          </div>
        `).join('')}

        <div class="section-subheading">BÁC SỸ ĐIỀN <em>TO BE FILLED OUT BY THE PHYSICIAN</em></div>
        <div class="p6-score-calc-box">
          <div style="display:flex; gap:12px; flex-wrap:wrap; font-size:12px; font-family:'JetBrains Mono', monospace;">
            <span id="p6_mult_0">0 × 0 = 0</span>
            <span id="p6_mult_1">0 × 1 = 0</span>
            <span id="p6_mult_2">0 × 2 = 0</span>
            <span id="p6_mult_3">0 × 3 = 0</span>
            <span id="p6_mult_4">0 × 4 = 0</span>
            <span id="p6_mult_5">0 × 5 = 0</span>
          </div>
          <div style="display:flex; align-items:center; gap:8px;">
            <label class="form-label" style="margin-bottom:0; color:var(--text-main); font-weight:700;">Điểm/Score:</label>
            <input type="text" class="form-input" style="width:75px; text-align:center; font-weight:800; font-family:'JetBrains Mono', monospace; color:var(--vinmec-blue); font-size:15px;" id="inp_p6_score" name="p6_score">
          </div>
        </div>
      `;
    }

    // ================= TRANG 7: DIỄN TIẾN ĐAU, THƯỚC 0-38 & SƠ ĐỒ CƠ THỂ =================
    else if (p === 7) {
      h += `
        <div class="page-block-header">
          <h2>Trang 7: Diễn tiến đau, thước đo, sơ đồ đau</h2>
          <span class="page-tag">PAIN COURSE & RULER SCALE 0-38</span>
        </div>

        <!-- 1. CHỌN MẪU HÌNH ẢNH DIỄN TIẾN CƠN ĐAU (RADIO SELECTION) -->
        <div class="section-subheading">CHỌN MẪU HÌNH ẢNH DIỄN TIẾN CƠN ĐAU <em>COURSE OF PAIN</em></div>
        <div class="p7-course-grid">
          <!-- Mẫu 1 -->
          <div class="p7-course-card" id="card_course_1" onclick="${this.instanceName}.selectPainCourse(1)">
            <div class="p7-card-header">
              <span class="p7-card-badge">+0</span>
              <input type="checkbox" id="chk_course_1" name="course_1" style="display:none;">
            </div>
            <div class="p7-card-img-wrap">
              <img src="/api/image/pain_course_1" alt="Sóng nhẹ (+0)">
            </div>
            <div class="p7-card-desc">
              <strong>Đau từng cơn nhẹ</strong> trên nền liên tục
              <em>Persistent pain with slight fluctuations</em>
            </div>
          </div>

          <!-- Mẫu 2 -->
          <div class="p7-course-card" id="card_course_2" onclick="${this.instanceName}.selectPainCourse(2)">
            <div class="p7-card-header">
              <span class="p7-card-badge">-1</span>
              <input type="checkbox" id="chk_course_2" name="course_2" style="display:none;">
            </div>
            <div class="p7-card-img-wrap">
              <img src="/api/image/pain_course_2" alt="Sóng nhọn (-1)">
            </div>
            <div class="p7-card-desc">
              <strong>Đau từng cơn rõ rệt</strong> trên nền liên tục
              <em>Persistent pain with pain attacks</em>
            </div>
          </div>

          <!-- Mẫu 3 -->
          <div class="p7-course-card" id="card_course_3" onclick="${this.instanceName}.selectPainCourse(3)">
            <div class="p7-card-header">
              <span class="p7-card-badge">+1</span>
              <input type="checkbox" id="chk_course_3" name="course_3" style="display:none;">
            </div>
            <div class="p7-card-img-wrap">
              <img src="/api/image/pain_course_3" alt="Cột rời (+1)">
            </div>
            <div class="p7-card-desc">
              <strong>Đau từng cơn rõ rệt</strong> trên nền không đau
              <em>Pain attacks without pain between them</em>
            </div>
          </div>

          <!-- Mẫu 4 -->
          <div class="p7-course-card" id="card_course_4" onclick="${this.instanceName}.selectPainCourse(4)">
            <div class="p7-card-header">
              <span class="p7-card-badge">+1</span>
              <input type="checkbox" id="chk_course_4" name="course_4" style="display:none;">
            </div>
            <div class="p7-card-img-wrap">
              <img src="/api/image/pain_course_4" alt="Sóng dao động (+1)">
            </div>
            <div class="p7-card-desc">
              <strong>Đau tăng giảm liên tục</strong>
              <em>Pain attacks with pain between</em>
            </div>
          </div>
        </div>
        <input type="hidden" id="inp_pain_course_option" name="pain_course_option" value="">

        <!-- 2. THƯỚC ĐO PHÂN LOẠI 0 - 38 DẠNG THANH TRƯỢT GỌN TRÊN 1 HÀNG -->
        <div class="section-subheading" style="margin-top:16px;">THƯỚC ĐO THANG ĐIỂM 0 - 38 (THANH TRƯỢT) <em>RULER SCALE 0 - 38 (SLIDER)</em></div>
        <div class="p7-ruler-scale-card">
          <!-- Tiêu đề 3 nhóm chẩn đoán -->
          <div class="p7-scale-categories" style="grid-template-columns: 12fr 16fr 10fr;">
            <div class="p7-cat-pill p7-cat-nociceptive">
              <div>Đau cảm thụ</div>
              <em>Nociceptive (0 - 12)</em>
            </div>
            <div class="p7-cat-pill p7-cat-unclear">
              <div>Chưa xác định</div>
              <em>Unclear (12 - 28)</em>
            </div>
            <div class="p7-cat-pill p7-cat-neuropathic">
              <div>Đau thần kinh</div>
              <em>Neuropathic (29 - 38)</em>
            </div>
          </div>

          <!-- Thanh kéo trượt gọn gàng trên 1 hàng ngang -->
          <div class="p7-slider-container">
            <input type="range" min="0" max="38" value="0" class="p7-range-slider" id="p7_range_slider" oninput="${this.instanceName}.onPainSliderInput(this.value)">
            <div class="p7-slider-ticks-bar">
              <span class="tick-major">0</span>
              <span>6</span>
              <span class="tick-major">12</span>
              <span>20</span>
              <span class="tick-major">28</span>
              <span>34</span>
              <span class="tick-major">38</span>
            </div>
          </div>

          <!-- Chú thích 3 vùng -->
          <div class="p7-scale-footers" style="grid-template-columns: 12fr 16fr 10fr;">
            <div class="p7-footer-zone">
              <strong>Không có yếu tố đau thần kinh (&lt; 15%)</strong>
              <em>A neuropathic pain component is unlikely</em>
            </div>
            <div class="p7-footer-zone">
              <strong>Kết quả không rõ ràng</strong>. Có thể có đau thần kinh
              <em>Result is ambiguous, however neuropathic pain can be present</em>
            </div>
            <div class="p7-footer-zone">
              <strong>Có yếu tố đau thần kinh (&gt; 90%)</strong>
              <em>A neuropathic pain component is likely</em>
            </div>
          </div>

          <!-- Khung hiển thị & nhập điểm số -->
          <div class="p7-scale-result-bar">
            <div style="font-size:12px; color:var(--text-main);">
              Phân loại: <strong id="p7_scale_level_text" style="color:var(--text-muted, #64748b);">Chưa đánh giá / Unrated</strong>
            </div>
            <div style="display:flex; align-items:center; gap:8px;">
              <label class="form-label" style="margin-bottom:0; font-weight:700;">Điểm số (0 - 38):</label>
              <input type="number" min="0" max="38" class="form-input" style="width:75px; text-align:center; font-family:'JetBrains Mono', monospace; font-size:15px; font-weight:800; color:#0284c7;" id="inp_pain_scale_score" name="pain_scale_score" value="" oninput="${this.instanceName}.selectPainScaleScore(this.value)">
            </div>
          </div>
        </div>

        <!-- 3. HÌNH ẢNH SƠ ĐỒ CƠ THỂ -->
        <div class="section-subheading" style="margin-top:16px;">SƠ ĐỒ HÌNH VẼ CƠ THỂ NGƯỜI <em>BODY MAP (ANTERIOR / POSTERIOR)</em></div>
        <div class="medical-image-box">
          <img src="/api/image/body_map_page7" alt="Sơ đồ cơ thể người (Mặt trước / Mặt sau)">
        </div>
      `;
    }

    // ================= TRANG 8: BẢNG CÂU HỎI DN4 =================
    else if (p === 8) {
      h += `
        <div class="page-block-header">
          <h2>Trang 8: Bảng câu hỏi DN4 đau thần kinh</h2>
          <span class="page-tag">QUESTIONNAIRE DN4 (10 ITEMS)</span>
        </div>

        <!-- PHẦN 1 -->
        <div class="section-subheading">I. THU THẬP THÔNG TIN NGƯỜI BỆNH <em>PATIENT INTERROGATION</em></div>
        
        <div style="font-size:11.5px; font-weight:700; color:var(--text-main); margin-bottom:4px;">
          CÂU 1: Cơn đau có một hoặc nhiều đặc điểm sau? <em>Characteristics</em>
        </div>
        <div class="checkbox-pill-grid grid-col-3" style="margin-bottom:10px;">
          <label class="checkbox-pill"><input type="checkbox" id="chk_dn4_burning" name="dn4_burning" onchange="${this.instanceName}.calculateDN4Score(true)"><span class="custom-box">✔</span> Nóng rát / <em>Burning</em></label>
          <label class="checkbox-pill"><input type="checkbox" id="chk_dn4_painful_cold" name="dn4_painful_cold" onchange="${this.instanceName}.calculateDN4Score(true)"><span class="custom-box">✔</span> Đau buốt lạnh / <em>Painful cold</em></label>
          <label class="checkbox-pill"><input type="checkbox" id="chk_dn4_electric_shocks" name="dn4_electric_shocks" onchange="${this.instanceName}.calculateDN4Score(true)"><span class="custom-box">✔</span> Điện giật / <em>Electric shock</em></label>
        </div>

        <div style="font-size:11.5px; font-weight:700; color:var(--text-main); margin-bottom:4px;">
          CÂU 2: Cùng vị trí có liên quan đến các cảm giác sau? <em>Related symptoms</em>
        </div>
        <div class="checkbox-pill-grid grid-col-4" style="margin-bottom:14px;">
          <label class="checkbox-pill"><input type="checkbox" id="chk_dn4_pins_needles" name="dn4_pins_needles" onchange="${this.instanceName}.calculateDN4Score(true)"><span class="custom-box">✔</span> Kim châm / <em>Pins & needles</em></label>
          <label class="checkbox-pill"><input type="checkbox" id="chk_dn4_tingling" name="dn4_tingling" onchange="${this.instanceName}.calculateDN4Score(true)"><span class="custom-box">✔</span> Râm ran / <em>Tingling</em></label>
          <label class="checkbox-pill"><input type="checkbox" id="chk_dn4_numbness" name="dn4_numbness" onchange="${this.instanceName}.calculateDN4Score(true)"><span class="custom-box">✔</span> Tê bì / <em>Numbness</em></label>
          <label class="checkbox-pill"><input type="checkbox" id="chk_dn4_itching" name="dn4_itching" onchange="${this.instanceName}.calculateDN4Score(true)"><span class="custom-box">✔</span> Ngứa / <em>Itching</em></label>
        </div>

        <!-- PHẦN 2 -->
        <div class="section-subheading">II. KIỂM TRA NGƯỜI BỆNH: BÁC SĨ ĐÁNH GIÁ <em>EXAMINATION OF THE PATIENT: FEEL BY THE PHYSICIAN</em></div>
        
        <div style="font-size:11.5px; font-weight:700; color:var(--text-main); margin-bottom:4px;">
          CÂU 3: Khám cảm giác tại vùng đau <em>Hypoesthesia in pain area</em>
        </div>
        <div class="checkbox-pill-grid grid-col-2" style="margin-bottom:10px;">
          <label class="checkbox-pill"><input type="checkbox" id="chk_dn4_hypoesthesia_touch" name="dn4_hypoesthesia_touch" onchange="${this.instanceName}.calculateDN4Score(true)"><span class="custom-box">✔</span> Mất cảm giác tiếp xúc <em>(Hypoesthesia to touch)</em></label>
          <label class="checkbox-pill"><input type="checkbox" id="chk_dn4_hypoesthesia_prick" name="dn4_hypoesthesia_prick" onchange="${this.instanceName}.calculateDN4Score(true)"><span class="custom-box">✔</span> Mất cảm giác chích kim <em>(Hypoesthesia to pinprick)</em></label>
        </div>

        <div style="font-size:11.5px; font-weight:700; color:var(--text-main); margin-bottom:4px;">
          CÂU 4: Cọ xát nhẹ gây tăng cảm giác đau <em>Allodynia / Brushing</em>
        </div>
        <div class="checkbox-pill-grid grid-col-1">
          <label class="checkbox-pill"><input type="checkbox" id="chk_dn4_brushing" name="dn4_brushing" onchange="${this.instanceName}.calculateDN4Score(true)"><span class="custom-box">✔</span> Đau tăng lên khi cọ xát nhẹ <em>(Pain caused or increased by brushing / rubbing)</em></label>
        </div>

        <div style="display:flex; justify-content:space-between; align-items:center; margin-top:12px; padding:10px 14px; background:#e0f2fe; border:1px solid #bae6fd; border-radius:var(--radius-md);">
          <span style="font-weight:700; font-size:13px; color:var(--text-main);">Tổng điểm DN4 (Nếu >= 4/10 điểm: Có yếu tố đau thần kinh):</span>
          <div class="vas-rating-badge" style="font-size:18px;">
            <span id="dn4ScoreSummary">0</span> / 10
          </div>
        </div>
        <input type="hidden" id="inp_dn4_score" name="dn4_score" value="0">
      `;
    }

    // ================= TRANG 9: TIÊU CHUẨN BUDAPEST CRPS =================
    else if (p === 9) {
      h += `
        <div class="page-block-header">
          <h2>Trang 9: Tiêu chuẩn chẩn đoán CRPS Budapest</h2>
          <span class="page-tag">BUDAPEST CRITERIA FOR CRPS</span>
        </div>

        <div class="section-subheading">1. CẢM GIÁC <em>SENSORY</em></div>
        <div class="checkbox-pill-grid grid-col-2">
          <label class="checkbox-pill"><input type="checkbox" id="chk_crps_allodynia" name="crps_allodynia"><span class="custom-box">✔</span> Loạn cảm đau / <em>Allodynia</em></label>
          <label class="checkbox-pill"><input type="checkbox" id="chk_crps_hyperalgesia" name="crps_hyperalgesia"><span class="custom-box">✔</span> Tăng cảm giác đau (châm kim) / <em>Hyperalgesia</em></label>
        </div>

        <div class="section-subheading">2. VẬN MẠCH <em>VASOMOTOR</em></div>
        <div class="checkbox-pill-grid grid-col-2">
          <label class="checkbox-pill"><input type="checkbox" id="chk_crps_skin_temp_diff" name="crps_skin_temp_diff"><span class="custom-box">✔</span> Nhiệt độ da khác nhau (>1°C) / <em>Skin temp diff</em></label>
          <label class="checkbox-pill"><input type="checkbox" id="chk_crps_skin_colour_diff" name="crps_skin_colour_diff"><span class="custom-box">✔</span> Khác biệt màu da ở các bên cơ thể / <em>Colouration diff</em></label>
        </div>

        <div class="section-subheading">3. BÀI TIẾT MỒ HÔI / PHÙ NỀ <em>SUDOMOTOR / OEDEMA</em></div>
        <div class="checkbox-pill-grid grid-col-2">
          <label class="checkbox-pill"><input type="checkbox" id="chk_crps_swelling_asymmetry" name="crps_swelling_asymmetry"><span class="custom-box">✔</span> Hai bên cơ thể sưng nề khác nhau / <em>Swelling asymmetry</em></label>
          <label class="checkbox-pill"><input type="checkbox" id="chk_crps_sweating_asymmetry" name="crps_sweating_asymmetry"><span class="custom-box">✔</span> Hai bên toát mồ hôi khác nhau / <em>Sweating asymmetry</em></label>
        </div>

        <div class="section-subheading">4. VẬN ĐỘNG / DINH DƯỠNG <em>MOTOR / TROPHIC</em></div>
        <div class="checkbox-pill-grid grid-col-3">
          <label class="checkbox-pill"><input type="checkbox" id="chk_crps_decreased_movement" name="crps_decreased_movement"><span class="custom-box">✔</span> Hạn chế vận động / <em>Decreased ROM</em></label>
          <label class="checkbox-pill"><input type="checkbox" id="chk_crps_motor_symptoms" name="crps_motor_symptoms"><span class="custom-box">✔</span> Triệu chứng vận động / <em>Motor symptoms</em></label>
          <label class="checkbox-pill"><input type="checkbox" id="chk_crps_trophic_changes" name="crps_trophic_changes"><span class="custom-box">✔</span> Thay đổi tóc, da, móng / <em>Trophic changes</em></label>
        </div>

        <div class="section-subheading">KẾT LUẬN TIÊU CHUẨN BUDAPEST <em>BUDAPEST CRITERIA RESULT</em></div>
        <div class="checkbox-pill-grid grid-col-2">
          <label class="checkbox-pill"><input type="checkbox" id="chk_budapest_yes" name="budapest_yes"><span class="custom-box">✔</span> <strong>CÓ / YES</strong> (Đạt tiêu chuẩn CRPS)</label>
          <label class="checkbox-pill"><input type="checkbox" id="chk_budapest_no" name="budapest_no"><span class="custom-box">✔</span> <strong>KHÔNG / NO</strong> (Chưa đạt tiêu chuẩn)</label>
        </div>
      `;
    }

    // ================= TRANG 10: THANG TRẦM CẢM BECK (NHÓM A - G) =================
    else if (p === 10) {
      const groups = [
        { id: 'a', letter: 'A', nameVi: 'Tâm trạng buồn', nameEn: 'Sadness', opts: [
          { l: 0, vi: 'Tôi không cảm thấy buồn', en: 'I don\'t feel sad' },
          { l: 1, vi: 'Tôi cảm thấy buồn', en: 'I feel sad' },
          { l: 2, vi: 'Tôi luôn cảm thấy buồn và không thể loại bỏ nó', en: 'I always feel sad and I can\'t sort it out' },
          { l: 3, vi: 'Tôi rất buồn và không vui, tôi không thể chịu đựng được nó', en: 'I am so sad and unhappy and I can\'t bear it' }
        ]},
        { id: 'b', letter: 'B', nameVi: 'Bi quan về tương lai', nameEn: 'Pessimism', opts: [
          { l: 0, vi: 'Tôi không thấy bi quan về tương lai', en: 'I don\'t feel pessimistic about the future' },
          { l: 1, vi: 'Tôi có cảm giác không tốt về tương lai', en: 'I have a bad feeling about the future' },
          { l: 2, vi: 'Tôi không có hy vọng gì về tương lai', en: 'I don\'t have any hope about my future' },
          { l: 3, vi: 'Tôi không có hy vọng gì về tương lai và tình trạng này sẽ không khá hơn', en: 'I feel there is no hope and things will not improve' }
        ]},
        { id: 'c', letter: 'C', nameVi: 'Cảm giác thất bại', nameEn: 'Sense of failure', opts: [
          { l: 0, vi: 'Tôi không có cảm giác thất bại trong cuộc sống của mình', en: 'I have no sense of failure in my life' },
          { l: 1, vi: 'Tôi có cảm giác cuộc sống của mình có nhiều thứ hơn những người khác', en: 'I feel I have failed more than the average person' },
          { l: 2, vi: 'Khi tôi nhìn lại quá khứ, tất cả những gì tôi thấy là sự thất bại', en: 'As I look back, all I see is a lot of failures' },
          { l: 3, vi: 'Tôi cảm thấy rằng mình đã thất bại trong chính cuộc sống của mình', en: 'I feel that I am a complete failure as a person' }
        ]},
        { id: 'd', letter: 'D', nameVi: 'Sự thỏa mãn', nameEn: 'Lack of satisfaction', opts: [
          { l: 0, vi: 'Tôi không cảm thấy thỏa mãn chút nào', en: 'I don\'t feel particularly dissatisfied' },
          { l: 1, vi: 'Tôi không biết làm thế nào để thích nghi với hoàn cảnh', en: 'I don\'t enjoy things the way I used to' },
          { l: 2, vi: 'Tôi không thấy thỏa mãn với bất cứ điều gì', en: 'I don\'t get real satisfaction out of anything anymore' },
          { l: 3, vi: 'Tôi thấy không vui với tất cả mọi thứ', en: 'I am dissatisfied or bored with everything' }
        ]},
        { id: 'e', letter: 'E', nameVi: 'Cảm giác tội lỗi', nameEn: 'Guilt feelings', opts: [
          { l: 0, vi: 'Tôi không cảm thấy tội lỗi', en: 'I don\'t feel particularly guilty' },
          { l: 1, vi: 'Tôi cảm thấy rất tệ ở mọi lúc', en: 'I feel guilty a good part of the time' },
          { l: 2, vi: 'Tôi cảm thấy tội lỗi', en: 'I feel quite guilty most of the time' },
          { l: 3, vi: 'Tôi thấy rất tệ và tôi nghĩ rằng tôi không xứng đáng', en: 'I feel guilty all of the time' }
        ]},
        { id: 'f', letter: 'F', nameVi: 'Thất vọng về bản thân', nameEn: 'Self-dislike', opts: [
          { l: 0, vi: 'Tôi không thất vọng về bản thân mình', en: 'I am not disappointed with myself' },
          { l: 1, vi: 'Tôi thất vọng về bản thân mình', en: 'I am disappointed in myself' },
          { l: 2, vi: 'Tôi cảm thấy ghê tởm bản thân mình', en: 'I am disgusted with myself' },
          { l: 3, vi: 'Tôi ghét bản thân mình', en: 'I hate myself' }
        ]},
        { id: 'g', letter: 'G', nameVi: 'Ý nghĩ tự hại', nameEn: 'Self-harm thoughts', opts: [
          { l: 0, vi: 'Tôi không nghĩ rằng sẽ làm tổn thương bản thân', en: 'I don\'t think to hurt myself' },
          { l: 1, vi: 'Tôi nghĩ rằng cái chết sẽ giải thoát cho tôi', en: 'I feel I would be better off dead' },
          { l: 2, vi: 'Tôi có những kế hoạch tỉ mỉ để tự tử', en: 'I have definite plans about committing suicide' },
          { l: 3, vi: 'Nếu có thể, tôi sẽ tự tử', en: 'If I can, I will kill myself' }
        ]}
      ];

      let beckHtml = '';
      groups.forEach(g => {
        let optItems = '';
        g.opts.forEach(o => {
          optItems += `
            <div class="beck-option-item" id="beck_card_${g.id}_${o.l}" data-group="${g.id}" data-val="${o.l}" onclick="${this.instanceName}.selectBeckOption('${g.id}', ${o.l})">
              <input type="radio" name="radio_beck_${g.id}" id="radio_beck_${g.id}_${o.l}" value="${o.l}" class="beck-radio-input" style="pointer-events:none;">
              <span class="beck-option-num">${o.l}</span>
              <div class="beck-option-content">${o.vi}<em>${o.en}</em></div>
            </div>
          `;
        });
        beckHtml += `
          <div class="beck-group-card" id="beck_card_${g.id}">
            <div class="beck-group-title">${g.letter}. ${g.nameVi} <em>${g.nameEn}</em></div>
            <div class="beck-options-list">${optItems}</div>
            <input type="hidden" id="inp_beck_group_${g.id}" name="beck_group_${g.id}" value="">
          </div>
        `;
      });

      h += `
        <div class="page-block-header">
          <h2>Trang 10: Thang trầm cảm Beck phần 1 A-G</h2>
          <span class="page-tag">BECK BDI PART 1 (GROUPS A - G)</span>
        </div>
        <div class="section-subheading">BẢNG ĐÁNH GIÁ TRẦM CẢM BECK (NHÓM A - G) <em>BECK DEPRESSION INVENTORY (PART 1)</em></div>
        ${beckHtml}
      `;
    }

    // ================= TRANG 11: THANG TRẦM CẢM BECK (NHÓM H - M) =================
    else if (p === 11) {
      const groups = [
        { id: 'h', letter: 'H', nameVi: 'Hứng thú với người khác', nameEn: 'Social withdrawal', opts: [
          { l: 0, vi: 'Tôi vẫn thích những người khác', en: 'I am still interested in other people' },
          { l: 1, vi: 'Hiện nay tôi ít hứng thú với những người khác', en: 'I am less interested in other people than I used to be' },
          { l: 2, vi: 'Tôi mất hết cảm giác với người khác và không cảm thấy gì về họ', en: 'I have lost most of my interest in other people' },
          { l: 3, vi: 'Tôi mất hết cảm giác với những người khác và tôi không quan tâm về nó', en: 'I have lost all of my interest in other people' }
        ]},
        { id: 'i', letter: 'I', nameVi: 'Khả năng ra quyết định', nameEn: 'Indecisiveness', opts: [
          { l: 0, vi: 'Tôi vẫn có thể đưa ra quyết định', en: 'I am still capable to take decisions' },
          { l: 1, vi: 'Tôi đang cố tránh đưa ra quyết định', en: 'I put off making decisions more than I used to' },
          { l: 2, vi: 'Thật khó để đưa ra quyết định', en: 'I have greater difficulty in making decisions than before' },
          { l: 3, vi: 'Tôi không thể đưa ra quyết định nữa', en: 'I can\'t make decisions at all anymore' }
        ]},
        { id: 'j', letter: 'J', nameVi: 'Hình ảnh ngoại hình', nameEn: 'Body image change', opts: [
          { l: 0, vi: 'Tôi không cảm thấy mình xấu xí', en: 'I don\'t have the feeling that I look ugly' },
          { l: 1, vi: 'Tôi sợ già / sợ trở nên kém hấp dẫn', en: 'I am worried that I am looking old or unattractive' },
          { l: 2, vi: 'Tôi cảm thấy có gì đó về ngoại hình khiến tôi trở nên thật xấu xí', en: 'I feel there are permanent changes in my appearance making me look ugly' },
          { l: 3, vi: 'Tôi cảm thấy mình trông thật tệ hại', en: 'I believe that I look ugly' }
        ]},
        { id: 'k', letter: 'K', nameVi: 'Khả năng làm việc', nameEn: 'Work difficulty', opts: [
          { l: 0, vi: 'Tôi làm việc dễ dàng như trước', en: 'I work as easy as before' },
          { l: 1, vi: 'Tôi cần một chút nỗ lực để bắt đầu làm việc', en: 'It takes extra effort to get started at doing something' },
          { l: 2, vi: 'Tôi cần rất nhiều nỗ lực mà không làm được gì', en: 'I have to push myself very hard to do anything' },
          { l: 3, vi: 'Tôi không thể làm gì kể cả việc nhỏ nhất', en: 'I can\'t do any work at all' }
        ]},
        { id: 'l', letter: 'L', nameVi: 'Mức độ mệt mỏi', nameEn: 'Fatigability', opts: [
          { l: 0, vi: 'Tôi không mệt mỏi như mọi khi', en: 'I am not so tired like usual' },
          { l: 1, vi: 'Tôi thấy mệt mỏi rất dễ dàng', en: 'I get tired more easily than I used to' },
          { l: 2, vi: 'Không làm gì cũng khiến tôi mệt mỏi', en: 'I get tired from doing almost anything' },
          { l: 3, vi: 'Tôi không thể làm bất cứ công việc gì vì quá mệt', en: 'I am too tired to do anything' }
        ]},
        { id: 'm', letter: 'M', nameVi: 'Cảm giác ngon miệng', nameEn: 'Loss of appetite', opts: [
          { l: 0, vi: 'Tôi ăn ngon miệng bình thường', en: 'I have a good appetite' },
          { l: 1, vi: 'Tôi không thấy ngon miệng như mọi khi', en: 'My appetite is not as good as it used to be' },
          { l: 2, vi: 'Bữa ăn của tôi tệ hơn trước rất nhiều', en: 'My appetite is much worse now' },
          { l: 3, vi: 'Tôi không cảm thấy ngon miệng chút nào', en: 'I have no appetite at all anymore' }
        ]}
      ];

      let beckHtml = '';
      groups.forEach(g => {
        let optItems = '';
        g.opts.forEach(o => {
          optItems += `
            <div class="beck-option-item" id="beck_card_${g.id}_${o.l}" data-group="${g.id}" data-val="${o.l}" onclick="${this.instanceName}.selectBeckOption('${g.id}', ${o.l})">
              <input type="radio" name="radio_beck_${g.id}" id="radio_beck_${g.id}_${o.l}" value="${o.l}" class="beck-radio-input" style="pointer-events:none;">
              <span class="beck-option-num">${o.l}</span>
              <div class="beck-option-content">${o.vi}<em>${o.en}</em></div>
            </div>
          `;
        });
        beckHtml += `
          <div class="beck-group-card" id="beck_card_${g.id}">
            <div class="beck-group-title">${g.letter}. ${g.nameVi} <em>${g.nameEn}</em></div>
            <div class="beck-options-list">${optItems}</div>
            <input type="hidden" id="inp_beck_group_${g.id}" name="beck_group_${g.id}" value="">
          </div>
        `;
      });

      h += `
        <div class="page-block-header">
          <h2>Trang 11: Thang trầm cảm Beck phần 2 H-M</h2>
          <span class="page-tag">BECK BDI PART 2 (GROUPS H - M)</span>
        </div>
        <div class="section-subheading">BẢNG ĐÁNH GIÁ TRẦM CẢM BECK (NHÓM H - M) <em>BECK DEPRESSION INVENTORY (PART 2)</em></div>
        ${beckHtml}

        <!-- KẾT QUẢ TÍNH ĐIỂM BECK -->
        <div class="section-subheading">KẾT QUẢ ĐÁNH GIÁ <em>RESULTS</em></div>
        <div class="beck-score-bar">
          <div>
            <div style="font-weight:700; font-size:13.5px; color:var(--text-main, #0f172a);">Tổng điểm Beck <em>(BDI Score)</em></div>
            <div style="font-size:11.5px; color:var(--text-muted, #64748b); margin-top:2px;">
              0–3: Không có biểu hiện &nbsp;|&nbsp; 4–7: Nhẹ &nbsp;|&nbsp; 8–15: Vừa &nbsp;|&nbsp; ≥16: Nặng
            </div>
          </div>
          <div class="vas-rating-badge" style="font-size:16px; min-width:70px; text-align:center; font-family:'JetBrains Mono',monospace;" id="beckScoreDisplay">-- / 39</div>
        </div>
        <div class="fields-grid-2" style="margin-top:10px;">
          <div class="form-group">
            <label class="form-label">Tổng điểm Beck (0 - 39) <em>BDI Score</em></label>
            <input type="text" class="form-input" style="font-family:'JetBrains Mono',monospace; font-weight:700; color:var(--vinmec-blue, #0284c7);" id="inp_beck_score" name="beck_score" value="" oninput="if (typeof onFormChange === 'function') onFormChange()">
          </div>
          <div class="form-group">
            <label class="form-label">Phân mức trầm cảm <em>Beck Level</em></label>
            <input type="text" class="form-input" id="inp_beck_level" name="beck_level" value="" oninput="if (typeof onFormChange === 'function') onFormChange()">
          </div>
        </div>
      `;
    }

    // ================= TRANG 12: SƠ ĐỒ DERMATOME CẢM GIÁC TOÀN THÂN =================
    else if (p === 12) {
      h += `
        <div class="page-block-header">
          <h2>Trang 12: Khám cảm giác thần kinh toàn thân</h2>
          <span class="page-tag">DERMATOME SENSORY MAP (ANTERIOR / POSTERIOR)</span>
        </div>

        <div class="fields-grid-3">
          <div class="form-group">
            <label class="form-label">Bác sỹ điều trị <em>Physician</em></label>
            <input type="text" class="form-input" id="inp_p12_physician" name="physician_name">
          </div>
          <div class="form-group">
            <label class="form-label">Ngày <em>Date</em></label>
            <input type="text" class="form-input" id="inp_p12_date" name="date_of_first_visit">
          </div>
          <div class="form-group">
            <label class="form-label">Giờ <em>Time</em></label>
            <input type="text" class="form-input" id="inp_exam_time_p12" name="exam_time_p12">
          </div>
        </div>

        <div class="section-subheading" style="margin-top:14px;">HÌNH ẢNH SƠ ĐỒ DERMATOME MẶT TRƯỚC VÀ SAU <em>DERMATOME PROFILE</em></div>
        <div class="medical-image-box">
          <img src="/api/image/dermatome_page12" alt="Sơ đồ Dermatome cảm giác toàn thân Mặt trước và Mặt sau">
        </div>
      `;
    }

    // ================= TRANG 13: SƠ ĐỒ TOÀN THÂN TƯ THẾ NGHIÊNG =================
    else if (p === 13) {
      h += `
        <div class="page-block-header">
          <h2>Trang 13: Khám cảm giác toàn thân mặt nghiêng</h2>
          <span class="page-tag">FULL BODY SENSORY PROFILE (LATERAL VIEW)</span>
        </div>

        <div style="font-size:11.5px; color:var(--text-muted); margin-bottom:6px;">
          Sơ đồ y khoa khám cảm giác tư thế nghiêng Trái / Phải theo chuẩn Vinmec.
        </div>

        <div class="section-subheading" style="margin-top:10px;">HÌNH ẢNH SƠ ĐỒ CẢM GIÁC TƯ THẾ NGHIÊNG <em>LATERAL VIEW</em></div>
        <div class="medical-image-box">
          <img src="/api/image/lateral_page13" alt="Sơ đồ cảm giác toàn thân tư thế nghiêng">
        </div>
      `;
    }

    // ================= TRANG 14: SƠ ĐỒ KHÁM CẢM GIÁC CỤC BỘ =================
    else if (p === 14) {
      h += `
        <div class="page-block-header">
          <h2>Trang 14: Khám cảm giác cục bộ mặt, tay, vùng kín</h2>
          <span class="page-tag">FOCAL SENSORY MAPS (FACE, HANDS, PERINEAL)</span>
        </div>

        <div style="font-size:11.5px; color:var(--text-muted); margin-bottom:6px;">
          Sơ đồ khám cảm giác cục bộ chi tiết: Mặt, Bàn tay và Tầng sinh môn.
        </div>

        <div class="section-subheading" style="margin-top:10px;">HÌNH ẢNH SƠ ĐỒ KHÁM CẢM GIÁC CỤC BỘ <em>FOCAL SENSORY EXAMINATION MAPS</em></div>
        <div class="medical-image-box">
          <img src="/api/image/focal_page14" alt="Sơ đồ khám cảm giác Mặt, Bàn tay và Tầng sinh môn">
        </div>
      `;
    }

    // ================= TRANG 15: QUAN SÁT & BẢNG ĐIỀU TRỊ 8 HÀNG =================
    else if (p === 15) {
      h += `
        <div class="page-block-header">
          <h2>Trang 15: Quan sát lâm sàng, lịch sử điều trị</h2>
          <span class="page-tag">OBSERVATION & TREATMENT LOG (TABLE FORMAT)</span>
        </div>

        <div class="section-subheading">OBSERVATION / THÔNG TIN QUAN SÁT</div>
        <div class="form-group">
          <textarea class="form-textarea" style="min-height:75px;" id="inp_clinical_synthesis" name="clinical_synthesis"></textarea>
        </div>

        <div class="section-subheading" style="margin-top:14px;">BẢNG ĐIỀU TRỊ <em>TREATMENTS TABLE (8 ROWS)</em></div>
        <div class="treatment-table-wrap">
          <table class="treatment-editor-table">
            <thead>
              <tr>
                <th style="width:5%;">#</th>
                <th style="width:28%;">Điều trị <em>Treatments</em></th>
                <th style="width:16%;">Ngày <em>Date</em></th>
                <th style="width:15%;">Thời gian <em>Duration</em></th>
                <th style="width:18%;">Khả năng thích ứng <em>Tolerability</em></th>
                <th style="width:18%;">Tác dụng <em>Effect</em></th>
              </tr>
            </thead>
            <tbody>
              <!-- Hàng 1 -->
              <tr>
                <td style="text-align:center; font-weight:700; color:#0284c7;">1</td>
                <td><input type="text" id="inp_treatment_name_1" name="treatment_name_1"></td>
                <td><input type="text" id="inp_treatment_date_1" name="treatment_date_1"></td>
                <td><input type="text" id="inp_treatment_duration_1" name="treatment_duration_1"></td>
                <td><input type="text" id="inp_treatment_tolerability_1" name="treatment_tolerability_1"></td>
                <td><input type="text" id="inp_treatment_effect_1" name="treatment_effect_1"></td>
              </tr>
              <!-- Hàng 2 -->
              <tr>
                <td style="text-align:center; font-weight:700; color:#0284c7;">2</td>
                <td><input type="text" id="inp_treatment_name_2" name="treatment_name_2"></td>
                <td><input type="text" id="inp_treatment_date_2" name="treatment_date_2"></td>
                <td><input type="text" id="inp_treatment_duration_2" name="treatment_duration_2"></td>
                <td><input type="text" id="inp_treatment_tolerability_2" name="treatment_tolerability_2"></td>
                <td><input type="text" id="inp_treatment_effect_2" name="treatment_effect_2"></td>
              </tr>
              <!-- Hàng 3 -->
              <tr>
                <td style="text-align:center; font-weight:700; color:#0284c7;">3</td>
                <td><input type="text" id="inp_treatment_name_3" name="treatment_name_3"></td>
                <td><input type="text" id="inp_treatment_date_3" name="treatment_date_3"></td>
                <td><input type="text" id="inp_treatment_duration_3" name="treatment_duration_3"></td>
                <td><input type="text" id="inp_treatment_tolerability_3" name="treatment_tolerability_3"></td>
                <td><input type="text" id="inp_treatment_effect_3" name="treatment_effect_3"></td>
              </tr>
              <!-- Hàng 4 -->
              <tr>
                <td style="text-align:center; font-weight:700; color:#0284c7;">4</td>
                <td><input type="text" id="inp_treatment_name_4" name="treatment_name_4"></td>
                <td><input type="text" id="inp_treatment_date_4" name="treatment_date_4"></td>
                <td><input type="text" id="inp_treatment_duration_4" name="treatment_duration_4"></td>
                <td><input type="text" id="inp_treatment_tolerability_4" name="treatment_tolerability_4"></td>
                <td><input type="text" id="inp_treatment_effect_4" name="treatment_effect_4"></td>
              </tr>
              <!-- Hàng 5 -->
              <tr>
                <td style="text-align:center; font-weight:700; color:#0284c7;">5</td>
                <td><input type="text" id="inp_treatment_name_5" name="treatment_name_5"></td>
                <td><input type="text" id="inp_treatment_date_5" name="treatment_date_5"></td>
                <td><input type="text" id="inp_treatment_duration_5" name="treatment_duration_5"></td>
                <td><input type="text" id="inp_treatment_tolerability_5" name="treatment_tolerability_5"></td>
                <td><input type="text" id="inp_treatment_effect_5" name="treatment_effect_5"></td>
              </tr>
              <!-- Hàng 6 -->
              <tr>
                <td style="text-align:center; font-weight:700; color:#0284c7;">6</td>
                <td><input type="text" id="inp_treatment_name_6" name="treatment_name_6"></td>
                <td><input type="text" id="inp_treatment_date_6" name="treatment_date_6"></td>
                <td><input type="text" id="inp_treatment_duration_6" name="treatment_duration_6"></td>
                <td><input type="text" id="inp_treatment_tolerability_6" name="treatment_tolerability_6"></td>
                <td><input type="text" id="inp_treatment_effect_6" name="treatment_effect_6"></td>
              </tr>
              <!-- Hàng 7 -->
              <tr>
                <td style="text-align:center; font-weight:700; color:#0284c7;">7</td>
                <td><input type="text" id="inp_treatment_name_7" name="treatment_name_7"></td>
                <td><input type="text" id="inp_treatment_date_7" name="treatment_date_7"></td>
                <td><input type="text" id="inp_treatment_duration_7" name="treatment_duration_7"></td>
                <td><input type="text" id="inp_treatment_tolerability_7" name="treatment_tolerability_7"></td>
                <td><input type="text" id="inp_treatment_effect_7" name="treatment_effect_7"></td>
              </tr>
              <!-- Hàng 8 -->
              <tr>
                <td style="text-align:center; font-weight:700; color:#0284c7;">8</td>
                <td><input type="text" id="inp_treatment_name_8" name="treatment_name_8"></td>
                <td><input type="text" id="inp_treatment_date_8" name="treatment_date_8"></td>
                <td><input type="text" id="inp_treatment_duration_8" name="treatment_duration_8"></td>
                <td><input type="text" id="inp_treatment_tolerability_8" name="treatment_tolerability_8"></td>
                <td><input type="text" id="inp_treatment_effect_8" name="treatment_effect_8"></td>
              </tr>
            </tbody>
          </table>
        </div>
      `;
    }

    // ================= TRANG 16 =================
    else if (p === 16) {
      h += `
        <div class="page-block-header">
          <h2>Trang 16: Tổng hợp kết quả, căn nguyên</h2>
          <span class="page-tag">SYNTHESIS & ETIOLOGY</span>
        </div>

        <div class="form-group">
          <label class="form-label">Chẩn đoán mức độ tổn thương dựa trên đo lường <em>Topographic diagnostic of the lesion level</em></label>
          <input type="text" class="form-input" id="inp_topographic_diagnostic" name="main_syndrome">
        </div>
        <div class="form-group">
          <label class="form-label">Chẩn đoán căn nguyên <em>Diagnostic Etiology</em></label>
          <input type="text" class="form-input" id="inp_diagnostic_etiology" name="diagnostic_etiology">
        </div>
        <div class="form-group">
          <label class="form-label">Đau khó chịu nhất hoặc vị trí đau xác định là <em>The most annoying pain or target pain</em></label>
          <input type="text" class="form-input" id="inp_target_pain_location" name="primary_location">
        </div>

        <div class="section-subheading">YẾU TỐ CĂN NGUYÊN <em>ETIOLOGICAL FACTORS (7 ITEMS)</em></div>
        <div class="form-group">
          <label class="form-label">Nhiễm trùng <em>Infectious</em></label>
          <input type="text" class="form-input" id="inp_etio_infectious" name="etio_infectious">
        </div>
        <div class="form-group">
          <label class="form-label">Chấn thương <em>Traumatic</em></label>
          <input type="text" class="form-input" id="inp_etio_traumatic" name="etio_traumatic">
        </div>
        <div class="form-group">
          <label class="form-label">Mạch máu <em>Vascular</em></label>
          <input type="text" class="form-input" id="inp_etio_vascular" name="etio_vascular">
        </div>
        <div class="form-group">
          <label class="form-label">Chuyển hóa <em>Metabolic</em></label>
          <input type="text" class="form-input" id="inp_etio_metabolic" name="etio_metabolic">
        </div>
        <div class="form-group">
          <label class="form-label">Viêm nhiễm <em>Inflammatory</em></label>
          <input type="text" class="form-input" id="inp_etio_inflammatory" name="etio_inflammatory">
        </div>
        <div class="form-group">
          <label class="form-label">Nhiễm độc <em>Toxic</em></label>
          <input type="text" class="form-input" id="inp_etio_toxic" name="etio_toxic">
        </div>
        <div class="form-group">
          <label class="form-label">Khác <em>Other</em></label>
          <input type="text" class="form-input" id="inp_etio_other" name="etio_other">
        </div>
      `;
    }

    // ================= TRANG 17: ĐIỀU TRỊ CÓ XÂM LẤN & CAM KẾT =================
    else if (p === 17) {
      h += `
        <div class="page-block-header">
          <h2>Trang 17: Điều trị can thiệp, cam kết thủ thuật</h2>
          <span class="page-tag">INVASIVE TREATMENT & CONSENT</span>
        </div>

        <div style="font-size:11.5px; color:var(--text-muted); margin-bottom:8px;">
          Nếu thủ thuật có xâm lấn được đề xuất / <em>If an invasive procedure is proposed</em>
        </div>

        <div class="fields-grid-2">
          <div class="form-group">
            <label class="form-label">Loại thủ thuật <em>Type of procedure</em></label>
            <input type="text" class="form-input" id="inp_procedure_type" name="procedure_type">
          </div>
          <div class="form-group">
            <label class="form-label">Mức độ <em>Level</em></label>
            <input type="text" class="form-input" id="inp_procedure_level" name="procedure_level">
          </div>
          <div class="form-group">
            <label class="form-label">Loại block <em>Type of block</em></label>
            <input type="text" class="form-input" id="inp_block_type" name="block_type">
          </div>
          <div class="form-group">
            <label class="form-label">Side (Bên thực hiện)</label>
            <input type="text" class="form-input" id="inp_procedure_side" name="procedure_side">
          </div>
          <div class="form-group">
            <label class="form-label">Mã ICD 10 <em>ICD 10 Code</em></label>
            <input type="text" class="form-input" id="inp_icd10_code" name="icd10_code">
          </div>
          <div class="form-group">
            <label class="form-label">Mã CPT <em>CPT Code</em></label>
            <input type="text" class="form-input" id="inp_cpt_code" name="cpt_code">
          </div>
          <div class="form-group">
            <label class="form-label">Ngày thực hiện <em>Date</em></label>
            <input type="text" class="form-input" id="inp_procedure_date" name="procedure_date">
          </div>
          <div class="form-group">
            <label class="form-label">Giờ thực hiện <em>Time</em></label>
            <input type="text" class="form-input" id="inp_procedure_time" name="procedure_time">
          </div>
        </div>

        <div class="section-subheading" style="margin-top:14px;">TƯ VẤN THÔNG TIN & QUYỀN LỢI NGƯỜI BỆNH <em>ORAL / WRITTEN INFORMATION</em></div>
        <div class="checkbox-pill-grid grid-col-2">
          <label class="checkbox-pill">
            <input type="checkbox" id="chk_oral_benefits_risks" name="oral_benefits_risks">
            <span class="custom-box">✔</span>
            <div>
              <strong>Thông tin về lợi ích và nguy cơ đã giải thích</strong>
              <div style="font-size:9.5px; color:var(--text-muted);"><em>Oral Information Benefits risks</em></div>
            </div>
          </label>
          <label class="checkbox-pill">
            <input type="checkbox" id="chk_admission_instructions" name="admission_instructions">
            <span class="custom-box">✔</span>
            <div>
              <strong>Hướng dẫn người bệnh về thủ tục nhập viện</strong>
              <div style="font-size:9.5px; color:var(--text-muted);"><em>Patient instructions for the admission</em></div>
            </div>
          </label>
          <label class="checkbox-pill">
            <input type="checkbox" id="chk_price_information" name="price_information">
            <span class="custom-box">✔</span>
            <div>
              <strong>Hướng dẫn người bệnh về giá viện phí</strong>
              <div style="font-size:9.5px; color:var(--text-muted);"><em>Information concerning price</em></div>
            </div>
          </label>
          <label class="checkbox-pill">
            <input type="checkbox" id="chk_written_information" name="written_information">
            <span class="custom-box">✔</span>
            <div>
              <strong>Thông tin đã được ghi chép hồ sơ</strong>
              <div style="font-size:9.5px; color:var(--text-muted);"><em>Written information</em></div>
            </div>
          </label>
        </div>

        <!-- BANNER CAM KẾT NỔI BẬT THEO ĐÚNG BẢN IN PDF -->
        <div class="p17-consent-banner">
          <div class="consent-vn">PHIẾU CAM KẾT ĐƯỢC KÝ VÀO NGÀY LÀM THỦ THUẬT</div>
          <div class="consent-en">CONSENT WILL BE SIGN THE DAY OF THE PROCEDURE</div>
        </div>

        <div class="section-subheading">BÁO CÁO THỦ THUẬT <em>PROCEDURE REPORT</em></div>
        <div class="form-group">
          <textarea class="form-textarea" style="min-height:85px;" id="inp_procedure_report" name="procedure_report"></textarea>
        </div>
      `;
    }

    // ================= TRANG 18 =================
    else if (p === 18) {
      h += `
        <div class="page-block-header">
          <h2>Trang 18: Chẩn đoán định hướng, kế hoạch</h2>
          <span class="page-tag">DIAGNOSTIC ORIENTATION & STRATEGY</span>
        </div>

        <div class="section-subheading">ĐAU TK NGOẠI BIÊN <em>PERIPHERAL NEUROPATHIC PAIN</em></div>
        <div class="checkbox-pill-grid grid-col-3">
          <label class="checkbox-pill"><input type="checkbox" id="chk_neuro_superficial_skin" name="neuro_superficial_skin"><span class="custom-box">✔</span> TK dưới da / <em>Superficial skin</em></label>
          <label class="checkbox-pill"><input type="checkbox" id="chk_neuro_troncular" name="neuro_troncular"><span class="custom-box">✔</span> Trục TK / <em>Troncular</em></label>
          <label class="checkbox-pill"><input type="checkbox" id="chk_neuro_radicular" name="neuro_radicular"><span class="custom-box">✔</span> Rễ TK / <em>Radicular</em></label>
        </div>

        <div class="section-subheading">ĐAU TK TRUNG ƯƠNG <em>CENTRAL NEUROPATHIC PAIN</em></div>
        <div class="checkbox-pill-grid grid-col-2">
          <label class="checkbox-pill"><input type="checkbox" id="chk_neuro_medullar" name="neuro_medullar"><span class="custom-box">✔</span> Tủy sống / <em>Medullar</em></label>
          <label class="checkbox-pill"><input type="checkbox" id="chk_neuro_supra_medullar" name="neuro_supra_medullar"><span class="custom-box">✔</span> Cạnh tủy sống / <em>Supra-medullar</em></label>
        </div>

        <div class="section-subheading">TỔNG HỢP & ĐÁNH GIÁ YÊU CẦU <em>SYNTHESIS & PATIENT REQUEST</em></div>
        <div class="form-group">
          <label class="form-label">Ưu tiên của người bệnh là gì? <em>What is the patient priority?</em></label>
          <input type="text" class="form-input" id="inp_diag_patient_priority" name="diag_patient_priority">
        </div>
        <div class="form-group">
          <label class="form-label">Mức độ cải thiện chung mà người bệnh có thể chấp nhận? Tỷ lệ cải thiện <em>Percentage of amelioration</em></label>
          <input type="text" class="form-input" id="inp_diag_amelioration_rate" name="diag_amelioration_rate">
        </div>
        <div class="form-group">
          <label class="form-label">Thái độ của NB đối với các phương pháp điều trị đặc biệt? <em>Attitude regarding specific treatment</em></label>
          <input type="text" class="form-input" id="inp_diag_specific_attitude" name="diag_specific_attitude">
        </div>
        <div class="form-group">
          <label class="form-label">Đề xuất kế hoạch <em>Strategy proposed / Treatment plan</em></label>
          <textarea class="form-textarea" style="min-height:75px;" id="inp_treatment_plan" name="treatment_plan"></textarea>
        </div>
        <div class="form-group">
          <label class="form-label">Lợi ích <em>Benefits</em></label>
          <input type="text" class="form-input" id="inp_diag_benefits" name="diag_benefits">
        </div>
        <div class="form-group">
          <label class="form-label">Tỷ lệ thành công <em>Success rate</em></label>
          <input type="text" class="form-input" id="inp_diag_success_rate" name="diag_success_rate">
        </div>
        <div class="form-group">
          <label class="form-label">Nguy cơ <em>Risks</em></label>
          <input type="text" class="form-input" id="inp_diag_risks" name="diag_risks">
        </div>

        <div class="section-subheading">NGƯỜI BỆNH ĐỒNG Ý <em>PATIENT ACCEPTANCE</em></div>
        <div class="checkbox-pill-grid grid-col-2">
          <label class="checkbox-pill"><input type="checkbox" id="chk_patient_acceptance_yes" name="patient_acceptance_yes"><span class="custom-box">✔</span> <strong>CÓ / YES</strong></label>
          <label class="checkbox-pill"><input type="checkbox" id="chk_patient_acceptance_no" name="patient_acceptance_no"><span class="custom-box">✔</span> <strong>KHÔNG / NO</strong></label>
        </div>

        <div class="fields-grid-2" style="margin-top:8px;">
          <div class="form-group">
            <label class="form-label">Ngày ký <em>Date</em></label>
            <input type="text" class="form-input" id="inp_doctor_signature_date" name="doctor_signature_date">
          </div>
          <div class="form-group">
            <label class="form-label">Bác sỹ điều trị ký tên <em>Doctor Signature</em></label>
            <input type="text" class="form-input" id="inp_doctor_sign_name" name="doctor_sign_name">
          </div>
        </div>
      `;
    }

    // ================= TRANG 19 =================
    else if (p === 19) {
      h += `
        <div class="page-block-header">
          <h2>Trang 19: Theo dõi định kỳ, tái khám</h2>
          <span class="page-tag">FOLLOW-UP / RE-EXAMINATION</span>
        </div>

        <div class="section-subheading">THEO DÕI <em>FOLLOW UP (6 VISITS)</em></div>
        <div style="display:flex; flex-direction:column; gap:8px;">
          ${[1, 2, 3, 4, 5, 6].map(num => `
            <div style="background:#ffffff; border:1px solid var(--border-color); border-radius:var(--radius-sm); padding:8px 10px;">
              <div style="font-weight:700; font-size:11px; color:#0284c7; margin-bottom:6px; display:flex; align-items:center; gap:6px;">
                <span style="background:#e0f2fe; color:#0369a1; padding:1px 6px; border-radius:3px; font-size:9.5px; font-family:'JetBrains Mono',monospace; font-weight:800;">#0${num}</span>
                <span>Lần khám ${num} <em>/ Visit #${num}</em></span>
              </div>
              <div class="fields-grid-2">
                <div class="form-group">
                  <label class="form-label">Ngày <em>Date</em></label>
                  <input type="text" class="form-input" id="inp_followup_${num}_date" name="followup_${num}_date">
                </div>
                <div class="form-group">
                  <label class="form-label">Bác sỹ điều trị <em>Physician</em></label>
                  <input type="text" class="form-input" id="inp_followup_${num}_physician" name="followup_${num}_physician">
                </div>
              </div>
              <div class="fields-grid-2">
                <div class="form-group">
                  <label class="form-label">Bước tiếp theo <em>Next step</em></label>
                  <input type="text" class="form-input" id="inp_followup_${num}_next_step" name="followup_${num}_next_step">
                </div>
                <div class="form-group">
                  <label class="form-label">Lần khám tiếp theo <em>Next appointment</em></label>
                  <input type="text" class="form-input" id="inp_followup_${num}_next_app" name="followup_${num}_next_app">
                </div>
              </div>
            </div>
          `).join('')}
        </div>
      `;
    }

    return h;
  }

  // ==========================================
  // SCORE HANDLERS & 2-WAY BINDINGS
  // ==========================================

  initScoreListeners() {
    this.calculateP6Score();
    this.calculateDN4Score();
    this.calculateBeckScore();
  }

  // --- TRANG 5: VAS RATING METHODS ---
  selectVasLevel(id, val) {
    const rawId = id.replace(/^inp_/, '');
    const v = parseInt(val) || 0;

    // Support both ID sets
    const inputIds = [
      `inp_${rawId}`, rawId,
      rawId === 'vas_current' ? 'inp_vas_now' : '',
      rawId === 'vas_current' ? 'inp_vas_score' : '',
      rawId === 'vas_now' ? 'inp_vas_current' : '',
      rawId === 'vas_now' ? 'inp_vas_score' : '',
      rawId === 'vas_score' ? 'inp_vas_current' : '',
      rawId === 'vas_score' ? 'inp_vas_now' : '',
      rawId === 'vas_max' ? 'inp_vas_strongest_4weeks' : '',
      rawId === 'vas_strongest_4weeks' ? 'inp_vas_max' : '',
      rawId === 'vas_min' ? 'inp_vas_average_4weeks' : '',
      rawId === 'vas_average_4weeks' ? 'inp_vas_min' : ''
    ].filter(Boolean);

    inputIds.forEach(inputId => {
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

    this.notifyChange();
  }

  updateVASDisplay(barId, val) {
    this.selectVasLevel(barId, val);
  }

  // --- TRANG 6: PAIN CHARACTERISTICS 6-COL OPTIONS & MULTIPLIER ---
  selectP6Option(qIdx, level) {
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
  }

  // --- TRANG 7: PAIN COURSE & 0-38 RULER SCALE ---
  initPage7RulerGrid() {
    // Slider đã tích hợp native vào HTML, hàm này giữ tương thích
  }

  selectPainCourse(courseNum) {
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
  }

  // --- TRANG 8: DN4 QUESTIONNAIRE ---
  calculateDN4Score(triggerChange = false) {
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
    if (triggerChange) {
      this.notifyChange();
    }
    return score;
  }

  // --- TRANG 10 & 11: BECK DEPRESSION INVENTORY ---
  selectBeckOption(groupId, level) {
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
  }

  // ==========================================
  // DATA EXTRACTION & FORM AUTO-FILL
  // ==========================================

  collectCurrentFormData() {
    const data = {};
    const root = this.container || document.getElementById(this.containerId) || document;

    // 1. Text inputs, Number inputs, Hidden inputs, Date, Time, Textareas, Selects
    root.querySelectorAll('input[type="text"], input[type="number"], input[type="hidden"], input[type="date"], input[type="time"], input[type="email"], select, textarea').forEach(el => {
      if (el.id || el.name) {
        const val = el.value.trim();
        const key = el.name || el.id;
        const rawKey = key.replace(/^(inp_|chk_)/, '');
        data[key] = val;
        data[rawKey] = val;
        if (el.id) data[el.id] = val;
      }
    });

    // 2. Checkboxes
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
    });

    // 3. Radios
    root.querySelectorAll('input[type="radio"]:checked').forEach(el => {
      if (el.name) {
        data[el.name] = el.value;
      }
    });

    // 4. Computed scores & Key aliases
    data['vas_score'] = parseInt(root.querySelector('#inp_vas_current')?.value || root.querySelector('#inp_vas_score')?.value || root.querySelector('#inp_vas_now')?.value || 8);
    data['vas_now'] = data['vas_score'];
    data['vas_current'] = data['vas_score'];
    data['vas_max'] = parseInt(root.querySelector('#inp_vas_max')?.value || root.querySelector('#inp_vas_strongest_4weeks')?.value || 9);
    data['vas_strongest_4weeks'] = data['vas_max'];
    data['vas_min'] = parseInt(root.querySelector('#inp_vas_min')?.value || root.querySelector('#inp_vas_average_4weeks')?.value || 4);
    data['vas_average_4weeks'] = data['vas_min'];

    data['p6_score'] = parseInt(root.querySelector('#inp_p6_score')?.value || 0);
    const painScaleVal = root.querySelector('#inp_pain_scale_score')?.value;
    data['pain_scale_score'] = (painScaleVal !== "" && painScaleVal !== undefined && painScaleVal !== null) ? parseInt(painScaleVal) : '';
    data['dn4_score'] = this.calculateDN4Score(false);
    data['beck_score'] = this.calculateBeckScore();

    return data;
  }

  populateFormData(formData, isReadOnly = false) {
    if (!formData || typeof formData !== 'object') return;
    const root = this.container || document.getElementById(this.containerId) || document;

    // 1. Inputs, Textareas, Selects
    root.querySelectorAll('input[type="text"], input[type="number"], input[type="hidden"], input[type="date"], input[type="time"], input[type="email"], textarea, select').forEach(el => {
      const id = el.id || '';
      const name = el.name || '';
      const rawId = id.replace(/^(inp_|chk_)/, '');
      const rawName = name.replace(/^(inp_|chk_)/, '');

      let val = undefined;
      for (const k of [id, name, rawId, rawName]) {
        if (k && formData[k] !== undefined && formData[k] !== null) {
          val = formData[k];
          break;
        }
      }

      if (val !== undefined) {
        el.value = val;
      }
      if (isReadOnly) {
        if (el.tagName === 'SELECT') {
          el.disabled = true;
        } else if (el.type !== 'hidden') {
          el.readOnly = true;
          el.classList.add('bg-surface-container-low/40');
        }
      } else {
        if (el.tagName === 'SELECT') {
          el.disabled = false;
        } else if (el.type !== 'hidden') {
          el.readOnly = false;
          el.classList.remove('bg-surface-container-low/40');
        }
      }
    });

    // 2. Checkboxes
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
      }
      if (isReadOnly) {
        el.disabled = true;
      } else {
        el.disabled = false;
      }
    });

    // 3. Radios
    root.querySelectorAll('input[type="radio"]').forEach(el => {
      if (el.name && formData[el.name] !== undefined) {
        el.checked = (el.value === String(formData[el.name]));
      }
      if (isReadOnly) {
        el.disabled = true;
      } else {
        el.disabled = false;
      }
    });

    // 4. VAS Scores & Sliders
    const vasVal = formData.vas_score || formData.inp_vas_now || formData.vas_now || formData.inp_vas_current || formData.vas_current;
    if (vasVal !== undefined && !isNaN(parseInt(vasVal))) {
      this.selectVasLevel('vas_current', parseInt(vasVal));
    }
    const vasMax = formData.vas_max || formData.inp_vas_max;
    if (vasMax !== undefined && !isNaN(parseInt(vasMax))) {
      this.selectVasLevel('vas_max', parseInt(vasMax));
    }
    const vasMin = formData.vas_min || formData.inp_vas_min;
    if (vasMin !== undefined && !isNaN(parseInt(vasMin))) {
      this.selectVasLevel('vas_min', parseInt(vasMin));
    }

    // 5. P6 options
    for (let q = 1; q <= 7; q++) {
      const p6Val = formData[`p6_q${q}`];
      if (p6Val !== undefined && !isNaN(parseInt(p6Val))) {
        this.selectP6Option(q, parseInt(p6Val));
      }
    }

    // 6. Pain Scale Score
    if (formData.pain_scale_score !== undefined && formData.pain_scale_score !== '') {
      this.selectPainScaleScore(formData.pain_scale_score);
    }

    // 7. Course pain
    for (let c = 1; c <= 4; c++) {
      if (formData[`course_${c}`] || formData.pain_course === c) {
        this.selectPainCourse(c);
      }
    }

    // 8. Beck Depression Scores
    ['a', 'b', 'c', 'd', 'e', 'f', 'g', 'h', 'i', 'j', 'k', 'l', 'm', 'n', 'o', 'p', 'q', 'r', 's', 't', 'u'].forEach(grp => {
      const bVal = formData[`beck_${grp}`] ?? formData[`beck_group_${grp}`];
      if (bVal !== undefined && !isNaN(parseInt(bVal))) {
        this.selectBeckOption(grp, parseInt(bVal));
      }
    });

    // 9. Recalculate computed scores
    this.calculateP6Score();
    this.calculateDN4Score();
    this.calculateBeckScore();
  }

  /**
   * Ghi các cập nhật lên biểu mẫu, trừ ô bác sĩ đã sửa tay. Trả về những cập nhật đã ghi.
   * `force`: bác sĩ chủ động yêu cầu qua khung chat nên được ghi cả lên ô đã sửa.
   */
  applyFormUpdates(updates, { force = false } = {}) {
    if (!updates || !Array.isArray(updates)) return [];

    const ALIAS_MAP = {
      // Trang 6 aliases
      'burning_sensation': 'p6_q1',
      'tingling_sensation': 'p6_q2',
      'light_touch_cloth': 'p6_q3',
      'sudden_electric_shocks': 'p6_q4',
      'cold_heat_bath_water': 'p6_q5',
      'numbness_sensation': 'p6_q6',
      'slight_pressure_trigger': 'p6_q7',
      
      // Trang 8 DN4 aliases
      'dn4_electric_shock': 'dn4_electric_shocks',
      'dn4_pins_and_needles': 'dn4_pins_needles',
      'dn4_tact_hypoesthesia': 'dn4_hypoesthesia_touch',
      'dn4_prick_hypoesthesia': 'dn4_hypoesthesia_prick',
      'dn4_rubbing': 'dn4_brushing',

      // Trang 15 Treatments aliases
      'treatment_1': 'treatment_name_1',
      'treatment_2': 'treatment_name_2',
      'treatment_3': 'treatment_name_3',
      'treatment_4': 'treatment_name_4',
      'treatment_5': 'treatment_name_5',
      'treatment_6': 'treatment_name_6',
      'treatment_7': 'treatment_name_7',
      'treatment_8': 'treatment_name_8',
      'observation_content': 'clinical_synthesis',

      // Trang 16, 17 & 18 Diagnostic & Procedure aliases (alias -> real clean DOM ID)
      'neuro_trunk': 'neuro_troncular',
      'central_medullary': 'neuro_medullar',
      'central_brain': 'neuro_supra_medullar',
      'patient_agreed': 'patient_acceptance_yes',
      'patient_acceptance': 'patient_acceptance_yes',
      'diag_strategy': 'treatment_plan',
      'target_pain': 'target_pain_location',
      'etiological_factors': 'etio_other',
      'etiology_factors': 'etio_other'
    };

    const domKey = (fieldId) => {
      const id = fieldId.replace(/^(inp_|chk_)/, '');
      return ALIAS_MAP[id] || id;
    };
    if (!force && this === window.painRecordApp && window.FieldLock) {
      updates = window.FieldLock.filter(updates, domKey);
      if (!updates.length) return updates;
    }

    const updatedPages = new Set();

    updates.forEach(up => {
      let rawId = (up.field_id || '').replace(/^(inp_|chk_)/, '');
      const cleanId = ALIAS_MAP[rawId] || rawId;
      const inputEl = document.getElementById(`inp_${cleanId}`) || document.getElementById(cleanId);
      const chkEl = document.getElementById(`chk_${cleanId}`) || document.getElementById(cleanId);

      const markElementPage = (el) => {
        if (!el) return;
        const pageAttr = el.getAttribute('data-page');
        if (pageAttr) {
          updatedPages.add(parseInt(pageAttr, 10));
        } else {
          const section = el.closest('.page-block-container') || el.closest('[id^="page_section_"]');
          if (section) {
            const m = section.id.match(/\d+/);
            if (m) updatedPages.add(parseInt(m[0], 10));
          }
        }
      };

      // 1. DIỄN TIẾN CƠN ĐAU TRANG 7 (Ưu tiên xử lý trước nhánh checkbox chung)
      if (cleanId.startsWith('course_') || cleanId === 'pain_course_option') {
        let cNum = 0;
        if (cleanId.startsWith('course_')) {
          cNum = parseInt(cleanId.replace('course_', ''));
        } else {
          cNum = parseInt(up.value !== undefined ? up.value : (up.level !== undefined ? up.level : 0));
        }
        if (cNum >= 1 && cNum <= 4) {
          this.selectPainCourse(cNum);
          const card = document.getElementById(`card_course_${cNum}`);
          if (card) {
            this.triggerGlow(card);
            markElementPage(card);
          }
          updatedPages.add(7);
        }
      } else if (up.type === 'checkbox' || typeof up.checked === 'boolean') {
        if (chkEl) {
          chkEl.checked = !!up.checked;
          this.triggerGlow(chkEl);
          markElementPage(chkEl);
        }
      } else if (up.type === 'vas' || cleanId.startsWith('vas_')) {
        this.isVasExplicitlySet = true;
        const val = up.value !== undefined ? parseInt(up.value) : (up.level !== undefined ? parseInt(up.level) : 0);
        this.selectVasLevel(cleanId, val);
        const vasGrid = document.getElementById(`grid_${cleanId}`) || document.getElementById('grid_vas_current');
        if (vasGrid) {
          this.triggerGlow(vasGrid);
          markElementPage(vasGrid);
        }
        updatedPages.add(5);
      } else if (cleanId.startsWith('p6_q')) {
        const qNum = parseInt(cleanId.replace('p6_q', ''));
        const val = parseInt(up.value !== undefined ? up.value : (up.level !== undefined ? up.level : 0));
        if (qNum >= 1 && qNum <= 7) {
          this.selectP6Option(qNum, val);
          const rowEl = document.getElementById(`grid_p6_q${qNum}`) || document.getElementById(`inp_p6_q${qNum}`);
          if (rowEl) {
            this.triggerGlow(rowEl);
            markElementPage(rowEl);
          }
          updatedPages.add(6);
        }
      } else if (cleanId === 'pain_scale_score' || cleanId === 'pain_scale') {
        this.selectPainScaleScore(up.value !== undefined ? up.value : up.level);
        const rulerEl = document.getElementById('painRulerSlider') || document.getElementById('inp_pain_scale_score') || document.querySelector('.p7-ruler-container');
        if (rulerEl) {
          this.triggerGlow(rulerEl);
          markElementPage(rulerEl);
        }
        updatedPages.add(7);
      } else if (up.type === 'beck_score' || up.group_id) {
        const grp = (up.group_id || cleanId.replace(/^(beck_group_|beck_)/, '')).toLowerCase();
        const scoreVal = parseInt(up.score !== undefined ? up.score : (up.value !== undefined ? up.value : (up.level !== undefined ? up.level : 0)));
        this.selectBeckOption(grp, scoreVal);
        const card = document.getElementById(`beck_card_${grp}`) || document.getElementById(`beck_group_card_${grp}`);
        if (card) {
          this.triggerGlow(card);
          markElementPage(card);
        }
        updatedPages.add(grp <= 'g' ? 10 : 11);
      } else if (cleanId.startsWith('beck_group_') || (cleanId.startsWith('beck_') && cleanId.length === 6)) {
        const grp = cleanId.replace(/^(beck_group_|beck_)/, '').toLowerCase();
        const val = parseInt(up.value !== undefined ? up.value : (up.level !== undefined ? up.level : 0));
        this.selectBeckOption(grp, val);
        const card = document.getElementById(`beck_card_${grp}`) || document.getElementById(`beck_group_card_${grp}`);
        if (card) {
          this.triggerGlow(card);
          markElementPage(card);
        }
        updatedPages.add(grp <= 'g' ? 10 : 11);
      } else {
        if (inputEl) {
          inputEl.value = up.value !== undefined ? up.value : (up.level !== undefined ? up.level : '');
          this.triggerGlow(inputEl);
          markElementPage(inputEl);
        }
      }
    });

    this.calculateP6Score();
    this.calculateDN4Score();
    this.calculateBeckScore();

    if (this === window.painRecordApp && window.FieldEvidence) {
      window.FieldEvidence.register(updates, domKey);
    }

    // Auto-scroll to the first page with updates (trừ khi bác sĩ đang xem bằng chứng của một ô)
    const isReviewing = Boolean(window.FieldEvidence && window.FieldEvidence.isHolding());
    if (updatedPages.size > 0 && !isReviewing) {
      const sortedPages = Array.from(updatedPages).filter(p => !isNaN(p) && p >= 1 && p <= 19).sort((a, b) => a - b);
      if (sortedPages.length > 0) {
        const firstPage = sortedPages[0];
        // Switch to form mode if on A4 preview
        if (typeof switchExamRightPaneMode === 'function') {
          switchExamRightPaneMode('form');
        }
        setTimeout(() => {
          this.scrollToPage(firstPage);
        }, 100);
      }
    }

    if (typeof window.onFormChange === 'function') {
      window.onFormChange();
    }
    this.renderCriticalFieldsSuggestions();
    return updates;
  }

  triggerGlow(element) {
    if (!element) return;
    let target = element;
    if (element.classList && (
        element.classList.contains('p7-course-card') || 
        element.classList.contains('beck-group-card') || 
        element.classList.contains('form-group') ||
        element.classList.contains('checkbox-pill') ||
        element.classList.contains('vas-grid') ||
        element.classList.contains('p6-grid-options') ||
        element.classList.contains('p7-ruler-container'))) {
      target = element;
    } else {
      const parentWrapper = (typeof element.closest === 'function') ? (
        element.closest('.p7-course-card') || 
        element.closest('.beck-group-card') || 
        element.closest('.form-group') || 
        element.closest('.checkbox-pill') ||
        element.closest('.vas-grid') ||
        element.closest('.p6-grid-options') ||
        element.closest('.p7-ruler-container')
      ) : null;
      target = parentWrapper || element;
    }
    target.classList.add('ai-glow-active');
    setTimeout(() => target.classList.remove('ai-glow-active'), 2500);
  }

  // ==========================================
  // INTERACTIVE WORKFLOW METHODS
  // ==========================================

  toggleTOC() {
    const tocSidebar = document.getElementById('tocSidebar');
    const tocResizer = document.getElementById('tocResizer');
    const btnOpenTOC = document.getElementById('btnOpenTOC');
    this.isTOCOpen = !this.isTOCOpen;
    if (tocSidebar) {
      tocSidebar.style.display = this.isTOCOpen ? 'flex' : 'none';
    }
    if (tocResizer) {
      tocResizer.style.display = this.isTOCOpen ? 'flex' : 'none';
    }
    if (btnOpenTOC) {
      btnOpenTOC.style.display = this.isTOCOpen ? 'none' : 'flex';
    }
  }

  filterTOC(query) {
    const q = (query || '').toLowerCase().trim();
    if (!this.navContainer) return;
    const btns = this.navContainer.querySelectorAll('button');
    btns.forEach(btn => {
      const text = btn.textContent.toLowerCase();
      btn.style.display = (!q || text.includes(q)) ? 'flex' : 'none';
    });
  }

  clearAllFormData(skipToast = false) {
    // Xóa trắng biểu mẫu của ca đang khám → bỏ luôn trang tổng hợp K-SOAP cũ
    if (this === window.painRecordApp && window.KsoapPanel) window.KsoapPanel.clear();
    if (this === window.painRecordApp && window.FieldEvidence) window.FieldEvidence.clear();
    if (this === window.painRecordApp && window.FieldLock) window.FieldLock.clear();
    document.querySelectorAll('#formContentArea input[type="text"], #formContentArea input[type="number"], #formContentArea input[type="date"], #formContentArea input[type="time"], #formContentArea input[type="email"], #formContentArea textarea').forEach(el => {
      el.value = '';
    });
    document.querySelectorAll('#formContentArea input[type="checkbox"]').forEach(el => {
      el.checked = false;
    });
    document.querySelectorAll('#formContentArea input[type="radio"]').forEach(el => {
      el.checked = false;
    });
    document.querySelectorAll('#formContentArea select').forEach(el => {
      el.selectedIndex = 0;
    });
    this.selectVasLevel('vas_current', 0);
    this.selectVasLevel('vas_max', 0);
    this.selectVasLevel('vas_min', 0);
    for (let i = 1; i <= 7; i++) {
      const inp = document.getElementById(`inp_p6_q${i}`) || document.getElementById(`p6_q${i}`);
      if (inp) inp.value = '';
      const grid = document.getElementById(`grid_p6_q${i}`);
      if (grid) grid.querySelectorAll('.p6-option-btn').forEach(btn => {
        btn.classList.remove('active');
        btn.classList.remove('selected');
      });
    }
    this.calculateP6Score();
    const hiddenCourse = document.getElementById('inp_pain_course_option');
    if (hiddenCourse) hiddenCourse.value = '';
    this.selectPainScaleScore('');
    for (let i = 1; i <= 4; i++) {
      const card = document.getElementById(`card_course_${i}`);
      if (card) {
        card.classList.remove('active');
        card.classList.remove('selected');
      }
      const chk = document.getElementById(`chk_course_${i}`);
      if (chk) chk.checked = false;
    }
    this.beckScores = {};
    ['a', 'b', 'c', 'd', 'e', 'f', 'g', 'h', 'i', 'j', 'k', 'l', 'm'].forEach(grp => {
      const sel = document.getElementById(`inp_beck_group_${grp}`);
      if (sel) sel.value = '';
      for (let l = 0; l <= 3; l++) {
        const card = document.getElementById(`beck_card_${grp}_${l}`);
        if (card) {
          card.classList.remove('active');
          card.classList.remove('selected');
        }
        const radio = document.getElementById(`radio_beck_${grp}_${l}`);
        if (radio) radio.checked = false;
      }
    });
    this.isVasExplicitlySet = false;
    this.calculateDN4Score();
    this.calculateBeckScore();
    this.renderCriticalFieldsSuggestions();
    if (!skipToast && typeof showToast === 'function') {
      showToast('🧹 Đã xóa trắng toàn bộ dữ liệu 19 trang Bệnh án đau.');
    }
  }

  resetForm() {
    if (!confirm('Bạn có chắc chắn muốn xóa trắng toàn bộ dữ liệu 19 trang để nhập mới?')) return;
    this.clearAllFormData(false);
  }

  async fillDemoSample() {
    try {
      const res = await fetch('/api/v1/forms/30_benh_an_dau/schema');
      if (!res.ok) {
        if (typeof showToast === 'function') showToast('Không tải được dữ liệu mẫu Bệnh án Đau Toàn Diện.');
        return;
      }
      const payload = await res.json();
      const sample = (payload && payload.sample) ? payload.sample : {};
      if (!Object.keys(sample).length) {
        if (typeof showToast === 'function') showToast('Biểu mẫu này chưa có dữ liệu mẫu.');
        return;
      }

      this.clearAllFormData(true);
      if (sample.vas_current !== undefined || sample.vas_now !== undefined) {
        this.isVasExplicitlySet = true;
      }
      this.populateFormData(sample, false);

      if (sample.ksoap_summary && window.KsoapPanel && typeof window.KsoapPanel.set === 'function') {
        window.KsoapPanel.set(sample.ksoap_summary);
      }
      if (typeof window.markSessionDirty === 'function') {
        window.markSessionDirty();
      }
      this.renderCriticalFieldsSuggestions();

      if (typeof currentRightPaneMode !== 'undefined' && currentRightPaneMode === 'a4' && typeof renderLiveA4Preview === 'function') {
        renderLiveA4Preview();
      } else if (this.container) {
        this.container.scrollTo({ top: 0, behavior: 'smooth' });
      }

      if (typeof showToast === 'function') {
        showToast('✨ Đã điền dữ liệu mẫu cho Bệnh án Đau Toàn Diện (19 trang).');
      }
    } catch (err) {
      console.error('fillDemoSample error:', err);
      if (typeof showToast === 'function') showToast('Lỗi khi nạp dữ liệu mẫu Bệnh án Đau Toàn Diện.');
    }
  }

  autoFillFromEncounter(code, name, ageGender, allergy, bp, hr, reason, symptoms, spo2, temp, fee, nurse = '') {
    const updates = [];
    if (code) updates.push({ field_id: "pid", value: code, type: "text" });
    if (name) updates.push({ field_id: "patient_name", value: name, type: "text" });
    if (reason) updates.push({ field_id: "main_syndrome", value: reason, type: "text" });
    
    // Parse age and gender
    if (ageGender) {
      const parts = ageGender.split('•').map(s => s.trim());
      parts.forEach(p => {
        if (p.includes('tuổi')) {
          const cleanAge = p.replace(/\D/g, '');
          if (cleanAge) updates.push({ field_id: "age", value: cleanAge, type: "text" });
        } else if (p.toLowerCase() === 'nam' || p.toLowerCase() === 'nữ') {
          updates.push({ field_id: "gender", value: p, type: "text" });
        }
      });
    }
    
    if (allergy && allergy !== 'Không' && allergy !== 'Không có') {
      updates.push({ field_id: "allergies", value: allergy, type: "text" });
    }
    
    const todayStr = new Date().toISOString().split('T')[0];
    updates.push({ field_id: "date_of_first_visit", value: todayStr, type: "text" });
    const activeDocName = (typeof getCurrentDoctorName === 'function') ? getCurrentDoctorName() :
      ((window.CURRENT_DOCTOR && window.CURRENT_DOCTOR.full_name) || 'BS. Nguyễn Minh Tuấn');
    updates.push({ field_id: "physician_name", value: activeDocName, type: "text" });
    if (nurse) {
      updates.push({ field_id: "nurse_name", value: nurse, type: "text" });
    }

    this.applyFormUpdates(updates);
  }

  async sendClinicalChat() {
    const inputEl = document.getElementById('chatExamInput');
    const transcriptEl = document.getElementById('transcriptArea');
    const liveIndicator = document.getElementById('liveProcessingIndicator');
    if (!inputEl) return;
    const text = inputEl.value.trim();
    if (!text) return;

    if (typeof markSessionDirty === 'function') {
      markSessionDirty();
    }

    const hint = document.getElementById('initialTranscriptHint');
    if (hint) hint.style.display = 'none';

    // Append user message
    let chatTurnId = null;
    if (transcriptEl) {
      const bubble = document.createElement('div');
      bubble.className = 'flex justify-end';
      bubble.innerHTML = `
        <div class="bg-primary text-on-primary rounded-2xl rounded-tr-xs px-3.5 py-2 text-xs max-w-[85%] shadow-xs">
          <div class="font-bold text-[10px] text-white/80 pb-0.5">Speaker 1</div>
          <div>${this.escapeHtml(text)}</div>
        </div>
      `;
      transcriptEl.appendChild(bubble);
      transcriptEl.scrollTop = transcriptEl.scrollHeight;
      if (window.FieldEvidence) chatTurnId = window.FieldEvidence.tagChat(bubble);
    }
    inputEl.value = '';

    if (liveIndicator) liveIndicator.style.display = 'flex';
    if (typeof window.showFloatingFillingStatus === 'function') {
      window.showFloatingFillingStatus('Đang điền thông tin...');
    }

    try {
      const currentData = this.collectCurrentFormData();
      const res = await fetch('/api/pain-record/extract', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          message: text,
          current_form_data: currentData
        })
      });

      if (res.ok) {
        const result = await res.json();
        if (transcriptEl) {
          const aiBubble = document.createElement('div');
          aiBubble.className = 'flex justify-start';
          aiBubble.innerHTML = `
            <div class="bg-surface-container text-on-surface rounded-2xl rounded-tl-xs px-3.5 py-2 text-xs max-w-[88%] shadow-xs border border-outline-variant/60">
              <div class="font-bold text-[10px] text-primary flex items-center gap-1 pb-0.5">
                <span class="material-symbols-outlined text-xs">smart_toy</span>
                <span>MediAI Trợ Lý</span>
              </div>
              <div>${this.escapeHtml(result.message || 'Đã phân tích và điền tự động dữ liệu vào hồ sơ!')}</div>
            </div>
          `;
          transcriptEl.appendChild(aiBubble);
          transcriptEl.scrollTop = transcriptEl.scrollHeight;
        }

        if (result.updates && Array.isArray(result.updates)) {
          if (chatTurnId) result.updates.forEach(u => { u.source_turn_ids = [chatTurnId]; });
          this.applyFormUpdates(result.updates, { force: true });
          if (typeof showToast === 'function') {
            showToast(`✨ AI đã tự động điền ${result.updates.length} trường thông tin lâm sàng!`);
          }
        }

        if (typeof window.hideFloatingFillingStatus === 'function') {
          const count = (result.updates && result.updates.length > 0)
            ? `Đã điền xong ${result.updates.length} thông tin!`
            : 'Đã điền xong thông tin!';
          window.hideFloatingFillingStatus(count);
        }
      } else {
        if (typeof window.hideFloatingFillingStatus === 'function') {
          window.hideFloatingFillingStatus('⚠️ Không thể điền thông tin');
        }
        if (typeof showToast === 'function') {
          showToast('⚠️ Không thể kết nối AI điền biểu mẫu.');
        }
      }
    } catch (err) {
      console.error('Chat error:', err);
      if (typeof window.hideFloatingFillingStatus === 'function') {
        window.hideFloatingFillingStatus('⚠️ Lỗi gửi tin nhắn đến AI');
      }
      if (typeof showToast === 'function') {
        showToast('⚠️ Lỗi gửi tin nhắn đến AI.');
      }
    } finally {
      if (liveIndicator) liveIndicator.style.display = 'none';
    }
  }

  exportJSON() {
    const data = this.collectCurrentFormData();
    const jsonStr = JSON.stringify(data, null, 2);
    const blob = new Blob([jsonStr], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `benh_an_dau_${data['inp_pid'] || 'BN-2026-089'}.json`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
    if (typeof showToast === 'function') {
      showToast('📥 Đã tải xuống toàn bộ dữ liệu 19 trang dạng JSON.');
    }
  }

  escapeHtml(str) {
    return (str || '').replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#039;");
  }

  // ==========================================
  // CRITICAL FIELDS MISSING SUGGESTIONS
  // ==========================================

  getMissingCriticalFields() {
    const missing = [];
    const CRITICAL_FIELDS = [
      {
        id: 'patient_name',
        label: 'Họ tên',
        page: 1,
        targetId: 'inp_patient_name',
        isFilled: () => {
          const el = document.getElementById('inp_patient_name');
          return el && el.value.trim().length > 0;
        }
      },
      {
        id: 'age_dob',
        label: 'Tuổi / Ngày sinh',
        page: 1,
        targetId: 'inp_age',
        isFilled: () => {
          const ageEl = document.getElementById('inp_age');
          const dobEl = document.getElementById('inp_dob');
          return (ageEl && ageEl.value.trim().length > 0) || (dobEl && dobEl.value.trim().length > 0);
        }
      },
      {
        id: 'gender',
        label: 'Giới tính',
        page: 1,
        targetId: 'inp_gender',
        isFilled: () => {
          const el = document.getElementById('inp_gender');
          return el && el.value && el.value.trim().length > 0;
        }
      },
      {
        id: 'main_syndrome',
        label: 'Hội chứng chính',
        page: 1,
        targetId: 'inp_main_syndrome',
        isFilled: () => {
          const el = document.getElementById('inp_main_syndrome');
          return el && el.value.trim().length > 0;
        }
      },
      {
        id: 'allergies',
        label: 'Tiền sử dị ứng',
        page: 2,
        targetId: 'inp_allergies',
        isFilled: () => {
          const el = document.getElementById('inp_allergies');
          return el && el.value.trim().length > 0;
        }
      },
      {
        id: 'primary_location',
        label: 'Vị trí đau',
        page: 3,
        targetId: 'inp_primary_location',
        isFilled: () => {
          const el = document.getElementById('inp_primary_location') || document.getElementById('inp_target_pain_location');
          return el && el.value.trim().length > 0;
        }
      },
      {
        id: 'vas_current',
        label: 'Thang điểm VAS',
        page: 5,
        targetId: 'grid_vas_current',
        isFilled: () => {
          return !!this.isVasExplicitlySet;
        }
      },
      {
        id: 'treatment_plan',
        label: 'Kế hoạch điều trị',
        page: 18,
        targetId: 'inp_treatment_plan',
        isFilled: () => {
          const planEl = document.getElementById('inp_treatment_plan');
          const etioEl = document.getElementById('inp_diagnostic_etiology');
          return (planEl && planEl.value.trim().length > 0) || (etioEl && etioEl.value.trim().length > 0);
        }
      }
    ];

    CRITICAL_FIELDS.forEach(f => {
      try {
        if (!f.isFilled()) {
          missing.push({
            id: f.id,
            label: f.label,
            page: f.page,
            targetId: f.targetId
          });
        }
      } catch (err) {
        console.warn('Check critical field error:', f.id, err);
      }
    });

    return missing;
  }

  renderCriticalFieldsSuggestions() {
    const missing = this.getMissingCriticalFields();
    const missingPages = new Set(missing.map(m => m.page));

    // 1. Cập nhật chấm cảnh báo trên mục lục 19 trang
    const navRoot = this.navContainer || (this.navContainerId ? document.getElementById(this.navContainerId) : null) || document;
    for (let p = 1; p <= (this.maxPages || 19); p++) {
      const btn = navRoot.querySelector(`[data-page="${p}"]`) || navRoot.querySelector(`#nav_page_btn_${p}`);
      if (btn) {
        const dot = btn.querySelector('.toc-warning-dot');
        if (dot) {
          if (missingPages.has(p)) {
            dot.classList.remove('hidden');
          } else {
            dot.classList.add('hidden');
          }
        }
      }
    }

    // 2. Cập nhật thanh gợi ý trên Form TopBar (compact dropdown)
    if (typeof window.renderMissingFieldsDropdown === 'function') {
      window.renderMissingFieldsDropdown(
        missing.map(m => ({ id: m.targetId, label: m.label, page: m.page })),
        this.instanceName || 'painRecordApp'
      );
      return;
    }
    const bar = document.getElementById('missingFieldsSuggestionBar');
    if (!bar) return; // Safety guard cho Mobile và Standalone Preview

    if (missing.length === 0) {
      bar.innerHTML = `
        <div class="suggestion-chip-success flex items-center gap-1 text-[11px] font-semibold px-2.5 py-0.5 rounded-full transition-all">
          <span class="material-symbols-outlined text-xs">check_circle</span>
          <span>Đã đủ thông tin cốt lõi</span>
        </div>
      `;
    } else {
      let chipsHtml = `
        <div class="flex items-center gap-1 text-[11px] font-bold text-amber-800 shrink-0">
          <span class="material-symbols-outlined text-sm text-amber-600 animate-pulse">tips_and_updates</span>
          <span>Còn thiếu (${missing.length}):</span>
        </div>
      `;
      chipsHtml += missing.map(m => `
        <button type="button" onclick="painRecordApp.focusCriticalField('${m.targetId}', ${m.page})" class="suggestion-chip" title="Bấm để chuyển tới Trang ${m.page} và điền ${m.label}">
          <span>${m.label}</span>
          <span class="text-[9px] text-amber-600 font-bold opacity-75">P.${m.page} ↗</span>
        </button>
      `).join('');

      bar.innerHTML = chipsHtml;
    }
  }

  focusCriticalField(targetId, page) {
    this.scrollToPage(page);
    setTimeout(() => {
      const el = document.getElementById(targetId);
      if (el) {
        if (typeof el.focus === 'function') {
          el.focus();
        }
        const parentWrapper = el.closest('.form-group') || el.closest('.vas-rating-card') || el.parentElement || el;
        parentWrapper.classList.add('field-pulse-highlight');
        setTimeout(() => {
          parentWrapper.classList.remove('field-pulse-highlight');
        }, 2200);
      }
    }, 180);
  }

  setupResizers() {
    // Resizers handled in view
  }
}

// Global App Export & Auto Instance
window.PainRecordRenderer = PainRecordRenderer;
window.CRITICAL_FIELDS_CONFIG = [
  { id: 'patient_name', label: 'Họ tên', page: 1, targetId: 'inp_patient_name' },
  { id: 'age_dob', label: 'Tuổi / Ngày sinh', page: 1, targetId: 'inp_age', fallbackId: 'inp_dob' },
  { id: 'gender', label: 'Giới tính', page: 1, targetId: 'inp_gender' },
  { id: 'main_syndrome', label: 'Hội chứng chính', page: 1, targetId: 'inp_main_syndrome' },
  { id: 'allergies', label: 'Tiền sử dị ứng', page: 2, targetId: 'inp_allergies' },
  { id: 'primary_location', label: 'Vị trí đau', page: 3, targetId: 'inp_primary_location' },
  { id: 'vas_current', label: 'Thang điểm VAS', page: 5, targetId: 'grid_vas_current', isVas: true },
  { id: 'treatment_plan', label: 'Kế hoạch điều trị', page: 18, targetId: 'inp_treatment_plan' }
];

if (typeof window.painRecordApp === 'undefined') {
  window.painRecordApp = new PainRecordRenderer('formContentArea', 'pageNavList', 19);
}

document.addEventListener('DOMContentLoaded', () => {
  if (document.getElementById('formContentArea') && window.painRecordApp) {
    window.painRecordApp.init();
  }
});
