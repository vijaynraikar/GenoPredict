import test from 'node:test';
import assert from 'node:assert/strict';
import { fileBelongsToPatient } from '../utils/patientSequenceOwnership.js';

test('an uploaded file remains valid only for the patient that selected it', () => {
  const uploadedForPatientA = 'PAT-2026-0001';
  assert.equal(fileBelongsToPatient(uploadedForPatientA, 'PAT-2026-0001'), true);
  assert.equal(fileBelongsToPatient(uploadedForPatientA, 'PAT-2026-0002'), false);
  assert.equal(fileBelongsToPatient(uploadedForPatientA, ''), false);
  assert.equal(fileBelongsToPatient('', 'PAT-2026-0001'), false);
});
