/**
 * Doctor Portal - Patient Directory & Medical Profile
 */
function openPatientFullProfile(code) {
      currentActiveProfileCode = code;
      const p = patientDatabase[code] || {
        code: code,
        name: 'Bệnh Nhân',
        gender: 'Nam',
        dob: '1986-05-14',
        phone: '0912.xxx.xxx',
        cccd: '001284xxxxxx',
        email: 'benhnhan@email.com',
        blood: 'O+',
        bhyt: 'DN-4-01-23-4567890',
        job: 'Tự do',
        ethnic: 'Kinh',
        country: 'Việt Nam',
        city: 'Hà Nội',
        ward: 'Phường Dịch Vọng Hậu',
        address: 'Số 18 Trần Thái Tông',
        relName: 'Người Thân',
        relPhone: '0988.xxx.xxx',
        relRelation: 'Vợ/Chồng',
        relDob: '1988-01-01',
        relGender: 'Nữ',
        relAddress: 'Cùng địa chỉ',
        fee: '150.000 ₫',
        reason: 'Khám sức khỏe tổng quát',
        symptoms: 'Triệu chứng khởi phát',
        allergy: 'Không có',
        bp: '125/80',
        hr: '78 bpm',
        spo2: '98 %',
        temp: '36.8 °C',
        height: '170',
        weight: '65'
      };

      document.getElementById('prof_badge_code').textContent = p.code;
      document.getElementById('prof_pat_name').value = p.name || '';
      document.getElementById('prof_pat_gender').value = p.gender || 'Nam';
      document.getElementById('prof_pat_phone').value = p.phone || '';
      document.getElementById('prof_pat_dob').value = p.dob || '1986-05-14';
      document.getElementById('prof_pat_cccd').value = p.cccd || '';
      document.getElementById('prof_pat_email').value = p.email || '';
      document.getElementById('prof_pat_blood').value = p.blood || 'O+';
      document.getElementById('prof_pat_bhyt').value = p.bhyt || '';
      document.getElementById('prof_pat_job').value = p.job || '';
      document.getElementById('prof_pat_ethnic').value = p.ethnic || 'Kinh';
      document.getElementById('prof_pat_country').value = p.country || 'Việt Nam';
      document.getElementById('prof_pat_city').value = p.city || 'Hà Nội';
      document.getElementById('prof_pat_ward').value = p.ward || '';
      document.getElementById('prof_pat_address').value = p.address || '';

      document.getElementById('prof_rel_name').value = p.relName || '';
      document.getElementById('prof_rel_phone').value = p.relPhone || '';
      document.getElementById('prof_rel_relation').value = p.relRelation || 'Vợ/Chồng';
      document.getElementById('prof_rel_dob').value = p.relDob || '';
      document.getElementById('prof_rel_gender').value = p.relGender || 'Nữ';
      document.getElementById('prof_rel_address').value = p.relAddress || '';

      document.getElementById('prof_exam_fee').value = p.fee || '150.000 ₫';
      document.getElementById('prof_exam_reason').value = p.reason || '';
      document.getElementById('prof_exam_symptoms').value = p.symptoms || '';
      document.getElementById('prof_exam_allergy').value = p.allergy || 'Không có';
      document.getElementById('prof_vit_bp').value = p.bp || '120/80';
      document.getElementById('prof_vit_hr').value = p.hr || '78 bpm';
      document.getElementById('prof_vit_spo2').value = p.spo2 || '98 %';
      document.getElementById('prof_vit_temp').value = p.temp || '36.8 °C';
      document.getElementById('prof_vit_height').value = p.height || '170';
      document.getElementById('prof_vit_weight').value = p.weight || '65';

      document.getElementById('modalPatientFullProfile').style.display = 'flex';
    }

    function savePatientProfileChanges() {
      const code = currentActiveProfileCode;
      if (!code || !patientDatabase[code]) {
        patientDatabase[code] = {};
      }

      patientDatabase[code].name = document.getElementById('prof_pat_name').value.trim();
      patientDatabase[code].gender = document.getElementById('prof_pat_gender').value.trim();
      patientDatabase[code].phone = document.getElementById('prof_pat_phone').value.trim();
      patientDatabase[code].dob = document.getElementById('prof_pat_dob').value;
      patientDatabase[code].cccd = document.getElementById('prof_pat_cccd').value.trim();
      patientDatabase[code].email = document.getElementById('prof_pat_email').value.trim();
      patientDatabase[code].blood = document.getElementById('prof_pat_blood').value;
      patientDatabase[code].bhyt = document.getElementById('prof_pat_bhyt').value.trim();
      patientDatabase[code].job = document.getElementById('prof_pat_job').value.trim();
      patientDatabase[code].city = document.getElementById('prof_pat_city').value;
      patientDatabase[code].ward = document.getElementById('prof_pat_ward').value;
      patientDatabase[code].address = document.getElementById('prof_pat_address').value;
      patientDatabase[code].reason = document.getElementById('prof_exam_reason').value.trim();
      patientDatabase[code].fee = document.getElementById('prof_exam_fee').value;
      patientDatabase[code].allergy = document.getElementById('prof_exam_allergy').value.trim();

      showToast(`💾 Đã lưu cập nhật hồ sơ bệnh nhân ${patientDatabase[code].name} thành công!`);
    }

    function startExamFromProfile() {
      const code = currentActiveProfileCode;
      const p = patientDatabase[code];
      closeModal('modalPatientFullProfile');

      if (p) {
        startExamPatient(p.code, p.name, `${p.age || '40 tuổi'} • ${p.gender}`, p.allergy, p.bp, p.hr, p.reason, p.symptoms, p.spo2, p.temp, p.fee);
      }
    }

    // Start Exam on Patient & Auto-fill Pain Record form (19 Trang)
