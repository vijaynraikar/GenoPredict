import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const PATIENT_ID_REGEX = /^PAT-\d{4}-\d{4}$/;
const CASE_ID_REGEX = /^CASE-\d{4}-\d{4}$/;

test('1. Standard Patient ID format conforms strictly to PAT-YYYY-NNNN', () => {
  const validIds = ['PAT-2026-0001', 'PAT-2026-0002', 'PAT-2026-0003', 'PAT-2026-0150'];
  for (const id of validIds) {
    assert.match(id, PATIENT_ID_REGEX);
  }

  const invalidIds = ['PAT-001', 'PAT-003', 'PAT-ACT-1234', 'CASE-2026-0001', 'PAT-26-0001', 'PAT-2026-1'];
  for (const id of invalidIds) {
    assert.doesNotMatch(id, PATIENT_ID_REGEX);
  }
});

test('2. Case IDs and Patient IDs are strictly distinguished', () => {
  const patientId = 'PAT-2026-0001';
  const caseId = 'CASE-2026-0001';

  assert.match(patientId, PATIENT_ID_REGEX);
  assert.doesNotMatch(patientId, CASE_ID_REGEX);

  assert.match(caseId, CASE_ID_REGEX);
  assert.doesNotMatch(caseId, PATIENT_ID_REGEX);
});

test('3. PatientDatabasePage enforces non-breaking display with responsive wrapping classes', () => {
  const pagePath = path.resolve(__dirname, '../pages/PatientDatabasePage.jsx');
  const code = fs.readFileSync(pagePath, 'utf8');

  // Must include responsive non-breaking classes to avoid unexpected hyphen line breaks
  assert.ok(code.includes('whitespace-nowrap max-sm:whitespace-normal max-sm:break-all'));
  // Must use backend auto-generated preview
  assert.ok(code.includes('fetchNextPatientIdPreview'));
  assert.ok(!code.includes('placeholder="e.g. PAT-006"'));
});

test('4. CaseHistoryPage displays Case ID and Patient ID in separate, clearly labeled columns', () => {
  const pagePath = path.resolve(__dirname, '../pages/CaseHistoryPage.jsx');
  const code = fs.readFileSync(pagePath, 'utf8');

  assert.ok(code.includes('<th className="py-3 px-4 font-medium">Case ID</th>'));
  assert.ok(code.includes('<th className="py-3 px-4 font-medium">Patient ID</th>'));
  assert.ok(code.includes('whitespace-nowrap max-sm:whitespace-normal max-sm:break-all'));
});

test('5. VcfCaseReportPage and NewAnalysisPage use responsive non-breaking classes for Patient IDs', () => {
  const vcfReportPath = path.resolve(__dirname, '../pages/VcfCaseReportPage.jsx');
  const vcfCode = fs.readFileSync(vcfReportPath, 'utf8');
  assert.ok(vcfCode.includes('whitespace-nowrap max-sm:whitespace-normal max-sm:break-all'));

  const newAnalysisPath = path.resolve(__dirname, '../pages/NewAnalysisPage.jsx');
  const newAnalysisCode = fs.readFileSync(newAnalysisPath, 'utf8');
  assert.ok(newAnalysisCode.includes('whitespace-nowrap max-sm:whitespace-normal max-sm:break-all'));
});
