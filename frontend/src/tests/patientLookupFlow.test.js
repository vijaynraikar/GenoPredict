import test from 'node:test';
import assert from 'node:assert/strict';

import {
  formatDobString,
  extractTimelineDate,
  extractTimelineDoctor,
  formatSymptoms,
  formatFamilyHistory,
  mapPatientData,
  canProceedToAnalysisGuard,
} from '../utils/patientDataMapper.js';

test('1. formatDobString correctly handles DOB and age formatting', () => {
  assert.equal(formatDobString('2012-05-14', 12), '14 May 2012 (12 years)');
  assert.equal(formatDobString(null, 42), '42 years');
  assert.equal(formatDobString('1990-01-01', null), '01 Jan 1990');
  assert.equal(formatDobString(null, null), 'Not specified');
});

test('2. formatSymptoms formats array and string symptoms', () => {
  assert.equal(
    formatSymptoms(['Muscle weakness', 'Gowers sign']),
    'Muscle weakness, Gowers sign'
  );
  assert.equal(formatSymptoms('Refractory hypercholesterolemia'), 'Refractory hypercholesterolemia');
  assert.equal(formatSymptoms(null), 'None documented');
});

test('3. formatFamilyHistory formats structured object and strings', () => {
  const structured = {
    maternal: 'Mother with breast cancer',
    paternal: 'No early-onset disease',
  };
  const formatted = formatFamilyHistory(structured);
  assert.ok(formatted.includes('Maternal: Mother with breast cancer'));
  assert.ok(formatted.includes('Paternal: No early-onset disease'));

  assert.equal(formatFamilyHistory('None reported'), 'None reported');
  assert.equal(formatFamilyHistory(null), 'None documented');
});

test('4. extractTimelineDate finds sample collection and sequencing dates', () => {
  const timeline = [
    { stage: 'Sample Collection', date: '2024-10-12', note: 'Venous blood' },
    { stage: 'Sequencing', date: '2024-10-15', note: 'NovaSeq 6000' },
  ];

  const collection = extractTimelineDate(timeline, ['collection', 'sample']);
  assert.equal(collection, '12 Oct 2024');

  const sequencing = extractTimelineDate(timeline, ['sequencing', 'ngs']);
  assert.equal(sequencing, '15 Oct 2024');

  assert.equal(extractTimelineDate(timeline, ['nonexistent']), null);
});

test('5. extractTimelineDoctor extracts physician names from timeline notes', () => {
  const timeline = [
    { stage: 'Sample Collection', note: 'Specimen collected by Dr. Priya Nair at clinic' },
  ];
  assert.equal(extractTimelineDoctor(timeline), 'Dr. Priya Nair');
  assert.equal(extractTimelineDoctor([]), null);
});

test('6. mapPatientData extracts all 10 clinical fields for PAT-001 and PAT-003', () => {
  const pat001 = {
    patient_id: 'PAT-001',
    full_name: 'Aarav Sharma',
    dob: '2012-05-14',
    age: 12,
    gender: 'Male',
    clinical_indication: 'Suspected muscular disorder',
    symptoms: ['Progressive muscle weakness', 'Gowers sign'],
    family_history: { maternal: 'Maternal uncle affected' },
    timeline: [
      { stage: 'Sample Collection', date: '2024-10-12', note: 'By Dr. Priya Nair' },
      { stage: 'Sequencing', date: '2024-10-15', note: 'Illumina panel' },
    ],
  };

  const mapped001 = mapPatientData(pat001);
  assert.equal(mapped001.patient_id, 'PAT-001');
  assert.equal(mapped001.full_name, 'Aarav Sharma');
  assert.equal(mapped001.dob_display, '14 May 2012 (12 years)');
  assert.equal(mapped001.gender, 'Male');
  assert.equal(mapped001.reason_for_testing, 'Suspected muscular disorder');
  assert.equal(mapped001.symptoms, 'Progressive muscle weakness, Gowers sign');
  assert.ok(mapped001.family_history.includes('Maternal: Maternal uncle affected'));
  assert.equal(mapped001.referring_doctor, 'Dr. Priya Nair');
  assert.equal(mapped001.sample_collected, '12 Oct 2024');
  assert.equal(mapped001.sequencing_date, '15 Oct 2024');

  // Then fetch PAT-003
  const pat003 = {
    patient_id: 'PAT-003',
    full_name: 'Zara Chen',
    dob: '2018-09-20',
    age: 8,
    gender: 'Female',
    clinical_indication: 'Congenital myopathy evaluation',
    symptoms: ['Hypotonia', 'Facial weakness'],
    family_history: { paternal: 'Paternal cousin cardiomyopathy' },
    timeline: [
      { stage: 'Sample Collection', date: '2024-11-01', note: 'Collected by Dr. Arthur Dent' },
      { stage: 'Sequencing', date: '2024-11-05', note: 'Exome panel' },
    ],
  };

  const mapped003 = mapPatientData(pat003);
  assert.equal(mapped003.patient_id, 'PAT-003');
  assert.equal(mapped003.full_name, 'Zara Chen');
  assert.equal(mapped003.gender, 'Female');
  assert.equal(mapped003.referring_doctor, 'Dr. Arthur Dent');
  assert.equal(mapped003.sample_collected, '01 Nov 2024');
  assert.equal(mapped003.sequencing_date, '05 Nov 2024');
  // Stale data from PAT-001 is completely absent
  assert.notEqual(mapped003.full_name, mapped001.full_name);
  assert.notEqual(mapped003.symptoms, mapped001.symptoms);
});

test('7. State Machine: Editing Patient ID invalidates verification and clears card details', () => {
  let patientIdInput = 'PAT-001';
  let isVerified = true;
  let verifiedPatientId = 'PAT-001';
  let patientDetails = { patient_id: 'PAT-001', full_name: 'Aarav Sharma' };

  function canProceed() {
    return Boolean(
      isVerified &&
      patientDetails &&
      patientIdInput.trim() &&
      patientIdInput.trim().toUpperCase() === verifiedPatientId.toUpperCase()
    );
  }

  assert.equal(canProceed(), true);

  // User edits input to 'PAT-003' without clicking Fetch Details
  const handlePatientIdChange = (newVal) => {
    patientIdInput = newVal;
    const trimmed = newVal.trim();
    if (isVerified || verifiedPatientId) {
      if (trimmed.toUpperCase() !== verifiedPatientId.toUpperCase()) {
        isVerified = false;
        patientDetails = null;
      }
    }
  };

  handlePatientIdChange('PAT-003');

  assert.equal(isVerified, false);
  assert.equal(patientDetails, null);
  assert.equal(canProceed(), false, 'Analysis must be blocked when ID is edited');
});

test('8. State Machine: Handling nonexistent patient (404) clears details and presents error message', async () => {
  let isVerified = true;
  let verifiedPatientId = 'PAT-001';
  let patientDetails = { patient_id: 'PAT-001', full_name: 'Aarav Sharma' };
  let patientError = null;

  // Mock API returning 404
  const mockApiLookup = async (id) => {
    const error = new Error('Patient not found');
    error.response = { status: 404, data: { detail: `Patient '${id}' not found` } };
    throw error;
  };

  const handleFetchPatient = async (id) => {
    try {
      await mockApiLookup(id);
    } catch (err) {
      patientDetails = null;
      isVerified = false;
      verifiedPatientId = '';
      patientError = `Patient '${id}' not found in database.`;
    }
  };

  await handleFetchPatient('PAT-UNKNOWN-999');

  assert.equal(isVerified, false);
  assert.equal(patientDetails, null, 'Previous patient details must NOT be retained');
  assert.equal(patientError, "Patient 'PAT-UNKNOWN-999' not found in database.");
});

test('9. State Machine: Returned Patient ID mismatch is detected and rejected safely', () => {
  const requestedId = 'PAT-003';
  const apiReturnedPatient = { patient_id: 'PAT-001', full_name: 'Aarav Sharma' };

  let patientDetails = null;
  let isVerified = false;
  let patientError = null;

  if (apiReturnedPatient.patient_id.trim().toLowerCase() !== requestedId.toLowerCase()) {
    patientDetails = null;
    isVerified = false;
    patientError = `Security mismatch: Returned Patient ID (${apiReturnedPatient.patient_id}) does not match requested ID (${requestedId}).`;
  }

  assert.equal(isVerified, false);
  assert.equal(patientDetails, null);
  assert.ok(patientError.includes('Security mismatch'));
});

test('10. State Machine: Asynchronous race condition / out-of-order responses discard stale requests', async () => {
  let activeRequestId = 0;
  let currentPatientDetails = null;

  const runRequest = async (id, delayMs, payload) => {
    const reqId = ++activeRequestId;
    await new Promise((resolve) => setTimeout(resolve, delayMs));

    // Stale check
    if (activeRequestId !== reqId) {
      return; // Discard stale response
    }
    currentPatientDetails = payload;
  };

  // User launches request 1 for PAT-001 (slow network, 50ms)
  const req1 = runRequest('PAT-001', 50, { patient_id: 'PAT-001', full_name: 'Aarav Sharma' });
  // User quickly changes to PAT-003 and launches request 2 (fast network, 10ms)
  const req2 = runRequest('PAT-003', 10, { patient_id: 'PAT-003', full_name: 'Zara Chen' });

  await Promise.all([req1, req2]);

  // Request 1 finished last, but was discarded because req2 bumped activeRequestId!
  assert.equal(currentPatientDetails.patient_id, 'PAT-003');
  assert.equal(currentPatientDetails.full_name, 'Zara Chen');
});
