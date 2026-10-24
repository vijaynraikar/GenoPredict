import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import React from 'react';
import ReactDOMServer from 'react-dom/server';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

test('Patient Details Card layout and alignment verification', () => {
  const pagePath = path.resolve(__dirname, '../pages/NewAnalysisPage.jsx');
  const code = fs.readFileSync(pagePath, 'utf8');

  // 1. Two-column responsive grid container
  assert.ok(
    code.includes('grid grid-cols-1 md:grid-cols-2 gap-y-4 gap-x-6 lg:gap-x-10 text-xs'),
    'Should have responsive two-column grid container'
  );

  // 2. Fixed label column with 1fr flexible value column
  assert.ok(
    code.includes('grid grid-cols-[125px_1fr] sm:grid-cols-[135px_1fr] gap-x-3 items-start'),
    'Should have fixed-width label grid with top alignment'
  );

  // 3. Left column fields: Name, Patient ID, Date of Birth, Sex, Reason for Testing
  const leftColIndex = code.indexOf('Left Column: Name, Patient ID, Date of Birth, Sex, Reason for Testing');
  assert.ok(leftColIndex > -1, 'Left column must be defined with required fields');

  // 4. Right column fields: Symptoms, Family History, Referring Doctor, Sample Collected, Sequencing Date
  const rightColIndex = code.indexOf('Right Column: Symptoms, Family History, Referring Doctor, Sample Collected, Sequencing Date');
  assert.ok(rightColIndex > -1, 'Right column must be defined with required fields');
  assert.ok(rightColIndex > leftColIndex, 'Right column must follow left column in grid');

  // 5. Invariant: Patient ID non-breaking responsive classes
  assert.ok(
    code.includes('whitespace-nowrap max-sm:whitespace-normal max-sm:break-all'),
    'Patient ID must maintain responsive non-breaking classes'
  );

  // 6. Header elements: Patient Details, (Retrieved from database), Verified, Edit only if needed
  assert.ok(code.includes('Patient Details'), 'Header must include Patient Details');
  assert.ok(code.includes('(Retrieved from database)'), 'Header must include (Retrieved from database)');
  assert.ok(code.includes('Verified'), 'Header must include Verified badge');
  assert.ok(code.includes('Edit only if needed'), 'Header must include Edit only if needed action');
});
