/**
 * Doctor Portal - Consultation History Controller
 */
function openPatientExamHistory(code) {
      const p = patientDatabase[code];
      if (!p) return;
      activeHistoryPatientCode = code;

      document.getElementById('histModalPatCode').textContent = p.code;
      document.getElementById('histModalPatName').textContent = p.name;
      document.getElementById('histModalPatMeta').textContent = `${p.age} • ${p.gender} • ${p.phone}`;
      document.getElementById('histModalBlood').textContent = p.blood || '--';
      
      const allergyEl = document.getElementById('histModalAllergy');
      allergyEl.textContent = p.allergy || 'Không có';
      if (p.allergy && p.allergy !== 'Không có') {
        allergyEl.className = 'text-error font-bold';
      } else {
        allergyEl.className = 'text-on-surface font-semibold';
      }

      document.getElementById('histModalAddress').textContent = p.city || p.address || 'Việt Nam';

      const historyList = patientHistoryDatabase[code] || [
        {
          id: `EMR-${p.code.replace('BN-', '')}-01`,
          date: 'Hôm nay',
          doctor: 'BS. Nguyễn Minh Tuấn',
          reason: p.reason || 'Khám tổng quát',
          symptoms: p.symptoms || 'Triệu chứng khởi phát',
          diagnosis: 'Z00 - Khám sức khỏe tổng quát',
          icd: 'Z00',
          bp: p.bp || '120/80 mmHg',
          hr: p.hr || '78 bpm',
          spo2: p.spo2 || '98%',
          temp: p.temp || '36.8 °C',
          meds: 'Theo chỉ định bác sĩ',
          fee: p.fee || '150.000 ₫',
          audioDuration: '03:45',
          status: 'Đã Ký Số'
        }
      ];

      document.getElementById('histModalCountBadge').textContent = `${historyList.length} Lượt khám lưu trữ`;

      const container = document.getElementById('histModalTimelineContainer');
      container.innerHTML = historyList.map((h, idx) => `
        <div class="relative pl-7 group">
          <!-- Dot indicator -->
          <div class="absolute left-2 top-2 w-3.5 h-3.5 rounded-full border-2 border-primary bg-surface-container-lowest flex items-center justify-center -translate-x-1/2 group-hover:scale-125 transition-transform z-10">
            <div class="w-1.5 h-1.5 rounded-full bg-primary"></div>
          </div>

          <!-- Visit Card -->
          <div class="bg-surface-container-low/70 hover:bg-surface-container-low border border-outline-variant rounded-xl p-4 space-y-3 transition-all shadow-2xs">
            
            <!-- Row 1: EMR Meta & Status & Fee -->
            <div class="flex flex-wrap justify-between items-center gap-2 border-b border-outline-variant/60 pb-2">
              <div class="flex items-center gap-2">
                <span class="font-mono font-bold text-primary text-xs">${h.id}</span>
                <span class="text-on-surface-variant text-[11px] font-medium">• ${h.date}</span>
                <span class="bg-primary-fixed/60 text-primary text-[10px] font-bold px-2 py-0.5 rounded-full flex items-center gap-0.5">
                  <span class="material-symbols-outlined text-xs">verified</span>
                  ${h.status}
                </span>
              </div>
              <span class="text-xs font-bold text-primary font-mono">${h.fee}</span>
            </div>

            <!-- Row 2: Diagnosis & Reason -->
            <div class="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs">
              <div>
                <span class="text-on-surface-variant text-[11px] block">Lý do khám & Triệu chứng:</span>
                <span class="font-semibold text-on-surface">${h.reason}</span>
                <div class="text-[11px] text-on-surface-variant italic mt-0.5">${h.symptoms}</div>
              </div>
              <div>
                <span class="text-on-surface-variant text-[11px] block">Chẩn đoán xác định (ICD-10):</span>
                <span class="font-bold text-on-surface flex items-center gap-1.5">
                  <span>${h.diagnosis}</span>
                </span>
                <div class="text-[11px] text-primary font-medium mt-0.5">Bác sĩ: ${h.doctor}</div>
              </div>
            </div>

            <!-- Row 3: Vitals strip -->
            <div class="bg-surface-container-lowest px-3 py-1.5 rounded-lg border border-outline-variant/60 flex flex-wrap items-center gap-3 text-[11px] font-mono">
              <div><span class="text-outline">HA:</span> <strong>${h.bp}</strong></div>
              <div><span class="text-outline">Tim:</span> <strong>${h.hr}</strong></div>
              <div><span class="text-outline">SpO2:</span> <strong>${h.spo2}</strong></div>
              <div><span class="text-outline">Nhiệt:</span> <strong>${h.temp}</strong></div>
            </div>

            <!-- Row 4: Audio Playback Widget (Nghe lại ghi âm ca khám) -->
            <div class="bg-surface-container-lowest p-2.5 rounded-xl border border-outline-variant/80 flex flex-col sm:flex-row sm:items-center justify-between gap-2.5">
              <div class="flex items-center gap-2.5">
                <button type="button" onclick="toggleHistoryAudio('audio_${h.id}')" class="w-8 h-8 rounded-full bg-primary text-on-primary flex items-center justify-center hover:bg-primary-container shadow-xs shrink-0 transition-transform active:scale-95">
                  <span id="icon_audio_${h.id}" class="material-symbols-outlined text-sm">play_arrow</span>
                </button>
                <div>
                  <div class="font-bold text-on-surface text-[11px] flex items-center gap-1.5">
                    <span>Ghi âm phiên khám (${h.audioDuration || '04:20'})</span>
                    <span class="text-[9px] bg-surface-container-high px-1.5 py-0.5 rounded text-primary font-mono font-bold">16kHz WAV</span>
                  </div>
                  <div class="text-[10px] text-on-surface-variant">Hội thoại bác sĩ & bệnh nhân trích xuất AI</div>
                </div>
              </div>

              <!-- Audio Waveform Visualization Simulation -->
              <div class="flex items-center gap-1 h-5 px-2.5 py-1 bg-surface-container-low rounded-lg shrink-0">
                <span class="w-1 h-2.5 bg-primary/60 rounded-full"></span>
                <span class="w-1 h-4 bg-primary rounded-full"></span>
                <span class="w-1 h-2 bg-primary/40 rounded-full"></span>
                <span class="w-1 h-4 bg-primary/80 rounded-full"></span>
                <span class="w-1 h-5 bg-primary rounded-full"></span>
                <span class="w-1 h-3 bg-primary/70 rounded-full"></span>
                <span class="w-1 h-1.5 bg-primary/40 rounded-full"></span>
                <span class="w-1 h-3.5 bg-primary/80 rounded-full"></span>
                <span class="text-[10px] font-mono font-bold text-primary ml-1.5" id="timer_audio_${h.id}">00:00 / ${h.audioDuration || '04:20'}</span>
              </div>
            </div>

            <!-- Row 5: Actions (Xem Form 19 Trang, In PDF, Đơn thuốc) -->
            <div class="flex flex-wrap justify-between items-center gap-2 pt-1 border-t border-outline-variant/60">
              <div class="text-[11px] text-on-surface-variant">
                <span class="font-semibold text-on-surface">Đơn thuốc:</span> ${h.meds}
              </div>
              <div class="flex items-center gap-2">
                <!-- Nút Xem Form Bệnh Án 19 Trang -->
                <button type="button" onclick="viewHistoricalPainForm('${h.id}', '${code}')" class="px-3 py-1.5 bg-primary text-on-primary hover:bg-primary-container rounded-lg text-xs font-bold transition-all shadow-xs flex items-center gap-1.5 active:scale-95">
                  <span class="material-symbols-outlined text-sm">clinical_notes</span>
                  <span>Xem Form Bệnh Án (19 Trang)</span>
                </button>

                <!-- Nút In / PDF -->
                <button type="button" onclick="showToast('📄 Đang trích xuất Bệnh án điện tử EMR ${h.id} đã ký số...')" class="px-3 py-1.5 border border-outline hover:border-primary text-on-surface text-xs font-bold rounded-lg transition-all flex items-center gap-1 hover:bg-surface-container">
                  <span class="material-symbols-outlined text-sm">print</span>
                  <span>In / PDF</span>
                </button>
              </div>
            </div>

          </div>
        </div>
      `).join('');

      document.getElementById('modalPatientExamHistory').style.display = 'flex';
    }

    // Audio Playback Simulation for Consultation History
    let activeAudioId = null;
    let audioTimerInterval = null;
    let audioSeconds = 0;

    function toggleHistoryAudio(audioId) {
      const icon = document.getElementById(`icon_${audioId}`);
      const timer = document.getElementById(`timer_${audioId}`);

      if (activeAudioId === audioId) {
        // Stop audio
        clearInterval(audioTimerInterval);
        activeAudioId = null;
        if (icon) icon.textContent = 'play_arrow';
        showToast('⏸️ Đã tạm dừng phát ghi âm hội thoại.');
      } else {
        // Reset old if any
        if (activeAudioId) {
          const oldIcon = document.getElementById(`icon_${activeAudioId}`);
          if (oldIcon) oldIcon.textContent = 'play_arrow';
          clearInterval(audioTimerInterval);
        }

        activeAudioId = audioId;
        audioSeconds = 0;
        if (icon) icon.textContent = 'pause';
        showToast('▶️ Đang phát đoạn ghi âm phiên khám lâm sàng...');

        audioTimerInterval = setInterval(() => {
          audioSeconds++;
          const mins = String(Math.floor(audioSeconds / 60)).padStart(2, '0');
          const secs = String(audioSeconds % 60).padStart(2, '0');
          if (timer) timer.textContent = `${mins}:${secs} / 04:20`;
          if (audioSeconds >= 260) {
            clearInterval(audioTimerInterval);
            if (icon) icon.textContent = 'play_arrow';
            activeAudioId = null;
            showToast('✅ Đã phát xong đoạn ghi âm hội thoại.');
          }
        }, 1000);
      }
    }

    // View Historical 19-Page Form
    function viewHistoricalPainForm(emrId, patCode) {
      const p = patientDatabase[patCode] || {};
      const historyList = patientHistoryDatabase[patCode] || [];
      const visit = historyList.find(h => h.id === emrId) || historyList[0] || {};

      document.getElementById('histFormModalEmrId').textContent = emrId;
      document.getElementById('histFormModalPatName').textContent = p.name || 'Bệnh Nhân';
      document.getElementById('histFormModalPatMeta').textContent = `${p.age || '48 tuổi'} • ${p.gender || 'Nam'} • Khám ngày ${visit.date || 'Gần đây'}`;

      document.getElementById('hfv_name').textContent = p.name || 'Lê Văn A';
      document.getElementById('hfv_age_gender').textContent = `${p.age || '48 tuổi'} • ${p.gender || 'Nam'}`;
      document.getElementById('hfv_bhyt').textContent = p.bhyt || 'DN-4-01-23-4567890';
      document.getElementById('hfv_phone').textContent = p.phone || '0912.345.678';
      document.getElementById('hfv_address').textContent = p.address || 'Hà Nội';
      document.getElementById('hfv_reason').textContent = visit.reason || p.reason || 'Khám sức khỏe tổng quát';

      document.getElementById('hfv_bp').textContent = visit.bp || p.bp || '120/80 mmHg';
      document.getElementById('hfv_hr').textContent = visit.hr || p.hr || '78 BPM';
      document.getElementById('hfv_spo2').textContent = visit.spo2 || p.spo2 || '98 %';
      document.getElementById('hfv_temp').textContent = visit.temp || p.temp || '36.8 °C';

      document.getElementById('hfv_diag').textContent = visit.diagnosis || 'J20 - Viêm phế quản cấp';

      // Show Tab 1 by default
      switchHistFormTab('t1');

      document.getElementById('modalHistoricalFormViewer').style.display = 'flex';
      showToast(`📋 Đang mở chi tiết Form Bệnh Án Đau 19 Trang: ${emrId}`);
    }

    function switchHistFormTab(tabKey) {
      document.querySelectorAll('.hist-tab-content').forEach(el => el.style.display = 'none');
      document.querySelectorAll('.hist-form-tab').forEach(b => {
        b.className = 'hist-form-tab px-3 py-1 rounded-lg font-medium text-on-surface-variant hover:bg-surface-container shrink-0';
      });

      const targetSec = document.getElementById(`hist_sec_${tabKey}`);
      if (targetSec) targetSec.style.display = 'block';

      const targetBtn = document.getElementById(`tab_btn_${tabKey}`);
      if (targetBtn) {
        targetBtn.className = 'hist-form-tab px-3 py-1 rounded-lg font-bold text-primary bg-surface-container-lowest border border-primary/30 shadow-2xs shrink-0';
      }
    }

    function startExamFromHistoryModal() {
      closeModal('modalPatientExamHistory');
      const p = patientDatabase[activeHistoryPatientCode];
      if (!p) return;

      quickAddPatientToQueue(p.code);
      startExamPatient(p.code, p.name, `${p.age} • ${p.gender}`, p.allergy, p.bp, p.hr, p.reason, p.symptoms, p.spo2, p.temp, p.fee);
    }

    function applyHistoryFilters() {
      const q = (document.getElementById('historyFilterSearch').value || '').toLowerCase().trim();
      const icd = document.getElementById('histFilterICD').value;
      const status = document.getElementById('histFilterStatus').value;

      const rows = document.querySelectorAll('#historyTableBody tr');
      rows.forEach(r => {
        const text = r.textContent.toLowerCase();
        const rIcd = r.getAttribute('data-icd') || '';
        const rStatus = r.getAttribute('data-status') || '';

        const matchQ = !q || text.includes(q);
        const matchIcd = icd === 'all' || rIcd === icd;
        const matchStatus = status === 'all' || rStatus === status;

        r.style.display = (matchQ && matchIcd && matchStatus) ? '' : 'none';
      });
    }
