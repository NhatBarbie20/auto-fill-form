/**
 * Doctor Portal - State & Seed Database
 */
let isExamMicOn = false;
    let isCollapsed = false;
    let nextPatientIdNum = 92;
    let queueCount = 3;
    let currentIntakeSource = 'queue';
    let currentActiveProfileCode = 'BN-2026-089';
    let selectedExistingPatientCode = null;

    // Comprehensive Patient Database Store (Seed Data)
    const patientDatabase = {
      'BN-2026-089': {
        code: 'BN-2026-089',
        name: 'Lê Văn A',
        gender: 'Nam',
        dob: '1978-05-14',
        age: '48 tuổi',
        phone: '0912.345.678',
        cccd: '001078012345',
        email: 'vana.le@email.com',
        blood: 'O+',
        bhyt: 'DN-4-01-23-4567890',
        job: 'Kỹ sư xây dựng',
        ethnic: 'Kinh',
        country: 'Việt Nam',
        city: 'Hà Nội',
        ward: 'Phường Dịch Vọng Hậu, Q. Cầu Giấy',
        address: 'Số 18, ngõ 86 đường Trần Thái Tông',
        relName: 'Nguyễn Thị Bích',
        relPhone: '0988.234.567',
        relRelation: 'Vợ/Chồng',
        relDob: '1980-08-20',
        relGender: 'Nữ',
        relAddress: 'Số 18, ngõ 86 đường Trần Thái Tông, Hà Nội',
        fee: '150.000 ₫',
        reason: 'Tức ngực, ho dai dẳng 3 ngày nay',
        symptoms: 'Tức ngực nhẹ khi hít sâu, ho khan từng cơn, không sốt',
        allergy: 'Penicillin',
        bp: '130/85',
        hr: '88 bpm',
        spo2: '98 %',
        temp: '36.8 °C',
        height: '172',
        weight: '68',
        bmi: '23.0 (Bình thường)'
      },
      'BN-2026-090': {
        code: 'BN-2026-090',
        name: 'Trần Thị Mai',
        gender: 'Nữ',
        dob: '1990-11-03',
        age: '36 tuổi',
        phone: '0988.112.233',
        cccd: '079190009876',
        email: 'maitran.90@email.com',
        blood: 'A+',
        bhyt: 'GD-4-79-22-1234567',
        job: 'Giáo viên',
        ethnic: 'Kinh',
        country: 'Việt Nam',
        city: 'TP. Hồ Chí Minh',
        ward: 'Phường Bến Nghé, Quận 1',
        address: 'Số 45 Lê Lợi, Phường Bến Nghé',
        relName: 'Trần Văn Bình',
        relPhone: '0903.456.789',
        relRelation: 'Bố/Mẹ',
        relDob: '1962-02-15',
        relGender: 'Nam',
        relAddress: 'Số 45 Lê Lợi, Quận 1, TP.HCM',
        fee: '150.000 ₫',
        reason: 'Đau đầu, chóng mặt từng cơn',
        symptoms: 'Đau nửa đầu bên phải nhói theo nhịp mạch, hoa mắt khi đứng dậy',
        allergy: 'Không có',
        bp: '115/75',
        hr: '76 bpm',
        spo2: '99 %',
        temp: '36.5 °C',
        height: '160',
        weight: '52',
        bmi: '20.3 (Bình thường)'
      },
      'BN-2026-091': {
        code: 'BN-2026-091',
        name: 'Nguyễn Hoàng Long',
        gender: 'Nam',
        dob: '1974-09-22',
        age: '52 tuổi',
        phone: '0903.998.877',
        cccd: '048074005566',
        email: 'long.nguyen@email.com',
        blood: 'B+',
        bhyt: 'HT-2-48-21-9876543',
        job: 'Kinh doanh tự do',
        ethnic: 'Kinh',
        country: 'Việt Nam',
        city: 'Đà Nẵng',
        ward: 'Phường Hải Châu 1, Q. Hải Châu',
        address: '120 Bạch Đằng, Hải Châu',
        relName: 'Lê Thị Thu',
        relPhone: '0918.776.655',
        relRelation: 'Vợ/Chồng',
        relDob: '1976-12-10',
        relGender: 'Nữ',
        relAddress: '120 Bạch Đằng, Hải Châu, Đà Nẵng',
        fee: '200.000 ₫',
        reason: 'Đau nhức thắt lưng lan xuống chân phải',
        symptoms: 'Đau buốt vùng cột sống thắt lưng L4-L5, tê bì mu bàn chân khi đi lại',
        allergy: 'Aspirin',
        bp: '135/88',
        hr: '82 bpm',
        spo2: '98 %',
        temp: '36.7 °C',
        height: '168',
        weight: '74',
        bmi: '26.2 (Béo phì)'
      }
    };

    // Comprehensive Patient Past Clinical History Database (EMR Records)
    const patientHistoryDatabase = {
      'BN-2026-089': [
        {
          id: 'EMR-2026-068',
          date: '14/05/2026 09:15',
          doctor: 'BS. Nguyễn Minh Tuấn (CK Nội Hô Hấp)',
          reason: 'Ho có đờm, rát họng kéo dài sau cảm lạnh',
          symptoms: 'Ho từng cơn nhiều về đêm, đờm trắng trong, rát sau xương ức',
          diagnosis: 'J20 - Viêm phế quản cấp tính',
          icd: 'J20',
          bp: '125/80 mmHg',
          hr: '84 bpm',
          spo2: '98%',
          temp: '37.1 °C',
          meds: 'Augmentin 1g (14 viên) • Acemuc 200mg (20 gói) • Paracetamol 500mg (10 viên)',
          fee: '150.000 ₫',
          status: 'Đã Ký Số'
        },
        {
          id: 'EMR-2026-012',
          date: '10/01/2026 14:30',
          doctor: 'BS. Trần Thu Hà (CK Nội Tổng Quát)',
          reason: 'Khám sức khỏe định kỳ đầu năm',
          symptoms: 'Không có triệu chứng bất thường, thể trạng ổn định',
          diagnosis: 'Z00.0 - Khám kiểm tra sức khỏe tổng quát',
          icd: 'Z00.0',
          bp: '120/80 mmHg',
          hr: '78 bpm',
          spo2: '99%',
          temp: '36.6 °C',
          meds: 'Multivitamin tổng hợp (30 viên)',
          fee: '150.000 ₫',
          status: 'Đã Ký Số'
        }
      ],
      'BN-2026-090': [
        {
          id: 'EMR-2026-074',
          date: '02/06/2026 10:00',
          doctor: 'BS. Trần Thu Hà (CK Nội Thần Kinh)',
          reason: 'Đau đầu căng thẳng, mất ngủ nhẹ',
          symptoms: 'Đau âm ỉ hai bên thái dương, ngủ chập chờn, mỏi vai gáy',
          diagnosis: 'G44.2 - Đau đầu do căng thẳng (Tension headache)',
          icd: 'G44.2',
          bp: '110/70 mmHg',
          hr: '74 bpm',
          spo2: '99%',
          temp: '36.5 °C',
          meds: 'Magnesium B6 (20 viên) • Ginkgo Biloba 120mg (30 viên)',
          fee: '150.000 ₫',
          status: 'Đã Ký Số'
        }
      ],
      'BN-2026-091': [
        {
          id: 'EMR-2026-079',
          date: '19/08/2026 10:15',
          doctor: 'BS. Lê Quang Hùng (CK Nội Tiết)',
          reason: 'Tái khám định kỳ tiểu đường Type 2',
          symptoms: 'Đường huyết đói 6.8 mmol/L, HbA1c 6.9%, không tê bì chân tay',
          diagnosis: 'E11 - Đái tháo đường Type 2 không phụ thuộc Insulin',
          icd: 'E11',
          bp: '130/82 mmHg',
          hr: '80 bpm',
          spo2: '98%',
          temp: '36.7 °C',
          meds: 'Metformin 850mg (60 viên) • Gliclazide MR 60mg (30 viên)',
          fee: '200.000 ₫',
          status: 'Đã Ký Số'
        },
        {
          id: 'EMR-2026-051',
          date: '20/05/2026 08:45',
          doctor: 'BS. Lê Quang Hùng (CK Nội Tiết)',
          reason: 'Kiểm tra đường huyết và chức năng gan thận',
          symptoms: 'Khát nước nhẹ, tiểu đêm 1 lần, huyết áp ổn định',
          diagnosis: 'E11.9 - Đái tháo đường Type 2 không có biến chứng',
          icd: 'E11.9',
          bp: '135/85 mmHg',
          hr: '82 bpm',
          spo2: '97%',
          temp: '36.8 °C',
          meds: 'Metformin 850mg (60 viên)',
          fee: '200.000 ₫',
          status: 'Đã Ký Số'
        },
        {
          id: 'EMR-2026-023',
          date: '15/02/2026 15:20',
          doctor: 'BS. Nguyễn Minh Tuấn (CK Cơ Xương Khớp)',
          reason: 'Đau mỏi cột sống thắt lưng sau bê vác nặng',
          symptoms: 'Căng cứng cơ cạnh sống lưng, cúi gập hạn chế',
          diagnosis: 'M54.5 - Đau lưng dưới (Low back pain)',
          icd: 'M54.5',
          bp: '130/80 mmHg',
          hr: '76 bpm',
          spo2: '98%',
          temp: '36.6 °C',
          meds: 'Meloxicam 7.5mg (10 viên) • Myonal 50mg (20 viên)',
          fee: '150.000 ₫',
          status: 'Đã Ký Số'
        }
      ]
    };

    let activeHistoryPatientCode = 'BN-2026-089';

    // Open Patient Clinical Exam History Modal (Includes Audio Player & 19-Page Form Review)
