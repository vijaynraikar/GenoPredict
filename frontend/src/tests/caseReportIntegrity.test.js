import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import esbuild from 'esbuild';
import React from 'react';
import ReactDOMServer from 'react-dom/server';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

async function renderVcfReportPageWithData(mockCaseData) {
  const result = await esbuild.build({
    entryPoints: [path.resolve(__dirname, '../pages/VcfCaseReportPage.jsx')],
    bundle: true,
    write: false,
    format: 'cjs',
    platform: 'node',
    jsx: 'automatic',
    define: { 'import.meta.env': '{}' },
    external: [
      'react',
      'react-dom',
      'react-dom/server',
      'react-router-dom',
      'lucide-react',
      'axios',
      '../api/client',
      '../layouts/AppLayout',
      '../context/ToastContext',
    ],
  });

  let bundledCode = result.outputFiles[0].text;

  const m = { exports: {} };
  const mockRequire = (mod) => {
    if (mod === 'react') {
      return {
        ...React,
        useState: (initial) => {
          // If initializing caseData or loading state, inject mock data
          if (initial === null && mockCaseData) {
            return [mockCaseData, () => {}];
          }
          if (initial === true && mockCaseData) {
            return [false, () => {}]; // loading = false
          }
          return React.useState(initial);
        },
      };
    }
    if (mod === 'react/jsx-runtime') {
      return {
        jsx: (type, props, key) => React.createElement(type, { ...props, key }),
        jsxs: (type, props, key) => React.createElement(type, { ...props, key }),
        Fragment: React.Fragment,
      };
    }
    if (mod === 'react-router-dom') {
      return {
        useNavigate: () => () => {},
        useParams: () => ({ caseId: mockCaseData?.case_id || 'CASE-2026-0162' }),
        Link: ({ children }) => children,
      };
    }
    if (mod.includes('ToastContext')) {
      return { useToast: () => ({ showSuccess: () => {}, showError: () => {} }) };
    }
    if (mod.includes('AppLayout')) {
      return ({ children }) => React.createElement('div', { id: 'app-layout' }, children);
    }
    if (mod === 'lucide-react') {
      return new Proxy({}, { get: (t, p) => () => React.createElement('span', { 'data-icon': p }) });
    }
    if (mod.includes('client')) {
      return {
        fetchVcfCaseById: async () => ({ case: mockCaseData }),
        fetchCaseVcfContent: async () => '##fileformat=VCFv4.2',
      };
    }
    return {};
  };

  const fn = new Function('module', 'exports', 'require', '__dirname', '__filename', bundledCode);
  fn(m, m.exports, mockRequire, __dirname, path.resolve(__dirname, '../pages/VcfCaseReportPage.jsx'));

  const VcfCaseReportPage = m.exports.default;
  const element = React.createElement(VcfCaseReportPage);
  return ReactDOMServer.renderToString(element);
}

test('1. Case Report displays authoritative Eleanor Vance patient details and never hardcodes Aarav Sharma', async () => {
  const caseData = {
    case_id: 'CASE-2026-0162',
    patient_id: 'PAT-2026-0001',
    clinical_indication: 'Hereditary Breast and Ovarian Cancer (HBOC) panel evaluation',
    vcf_filename: 'demo_hereditary_cancer.vcf',
    analysis_status: 'completed',
    validation_status: 'VALID',
    review_required: true,
    discrepancy_flags: [
      "INDICATION_MISMATCH: Neuromuscular gene DMD variant present in case with indication 'Hereditary Breast and Ovarian Cancer (HBOC) panel evaluation'.",
      "MISSING_COORDINATES: Variant DMD c.3284C>T lacks genomic coordinates.",
    ],
    patient: {
      patient_id: 'PAT-2026-0001',
      full_name: 'Eleanor Vance',
      dob: '1984-06-15',
      age: 42,
      gender: 'Female',
      clinical_indication: 'Hereditary Breast and Ovarian Cancer (HBOC) panel evaluation',
      symptoms: ['palpable 1.8cm mass right upper outer quadrant', 'localized breast tenderness'],
      family_history: { maternal: 'Ovarian cancer at 49', aunt: 'DCIS breast at 41' },
      accession_number: 'ACC-2026-0104',
      sample_id: 'SMP-2026-0891',
    },
    results: [
      {
        gene: 'DMD',
        variant: 'c.3284C>T (p.Arg1095*)',
        hgvs_c: 'c.3284C>T',
        hgvs_p: 'p.Arg1095*',
        acmg_classification: 'Pathogenic',
        priority_tier: 'Tier 1 - High Priority',
        priority_score: 95,
        chromosome: null,
        position: null,
        ref: null,
        alt: null,
        cnn_analysis: {
          status: 'MISSING_COORDINATES',
          is_eligible: false,
          reason: 'Genomic coordinates (chromosome, position, REF/ALT alleles) are missing or unresolved in the variant record. A 201-nt sequence window cannot be constructed on GRCh38.',
        },
      },
    ],
  };

  const html = await renderVcfReportPageWithData(caseData);

  // Authoritative patient metadata
  assert.ok(html.includes('Eleanor Vance'), 'Must display Eleanor Vance');
  assert.ok(html.includes('42 years / Female'), 'Must display 42 years / Female in header');
  assert.ok(html.includes('15 Jun 1984 (42 years)'), 'Must display formatted DOB 15 Jun 1984 (42 years)');
  assert.ok(html.includes('Hereditary Breast and Ovarian Cancer (HBOC) panel evaluation'), 'Must display HBOC indication');
  assert.ok(html.includes('palpable 1.8cm mass'), 'Must display authoritative symptoms');

  // Hardcoded 12-year-old male values MUST NOT be present
  assert.ok(!html.includes('Aarav Sharma'), 'Must not display Aarav Sharma');
  assert.ok(!html.includes('12 Jan 2012'), 'Must not display hardcoded DOB 12 Jan 2012');
  assert.ok(!html.includes('Male 46,XY'), 'Must not display hardcoded Male 46,XY');

  // Discrepancy alert must be rendered
  assert.ok(html.includes('Clinical Discrepancy Notice'), 'Must render discrepancy alert banner');
  assert.ok(html.includes('Mandatory Review status') || html.includes('Review Required'), 'Must flag review state');

  // Candidate disease table must not fabricate RYR1 or TTN
  assert.ok(!html.includes('RYR1'), 'Must not render unverified RYR1 variant');
  assert.ok(!html.includes('TTN'), 'Must not render unverified TTN variant');
  assert.ok(!html.includes('98.4%'), 'Must not render fabricated 98.4% match confidence');

  // CNN section must show ineligible state with clear explanation
  assert.ok(html.includes('Ineligible (Missing Coordinates)'), 'Must show Ineligible (Missing Coordinates) badge');
  assert.ok(html.includes('(Locus Unresolved)') || html.includes('Unresolved (Missing)'), 'Must indicate unresolved locus in table');
});

test('2. Case Report handles clean HBOC case without discrepancy alert', async () => {
  const cleanCaseData = {
    case_id: 'CASE-2026-0199',
    patient_id: 'PAT-2026-0001',
    clinical_indication: 'Hereditary Breast and Ovarian Cancer (HBOC) panel evaluation',
    vcf_filename: 'demo_hereditary_cancer.vcf',
    analysis_status: 'completed',
    validation_status: 'VALID',
    review_required: false,
    discrepancy_flags: [],
    patient: {
      patient_id: 'PAT-2026-0001',
      full_name: 'Eleanor Vance',
      dob: '1984-06-15',
      age: 42,
      gender: 'Female',
      clinical_indication: 'Hereditary Breast and Ovarian Cancer (HBOC) panel evaluation',
      symptoms: ['palpable 1.8cm mass'],
      family_history: 'Maternal ovarian cancer',
    },
    results: [
      {
        gene: 'BRCA1',
        variant: 'c.5266dupC (p.Gln1756Profs*74)',
        chromosome: 'chr17',
        position: 43044295,
        ref: 'C',
        alt: 'CC',
        acmg_classification: 'Pathogenic',
        priority_tier: 'Tier 1 - High Priority',
        cnn_analysis: {
          status: 'SUCCESS',
          is_eligible: true,
          divergence_score: 0.72,
          reference_prediction: { predicted_disease: 'Breast and Ovarian Cancer', confidence: 0.85 },
          alternate_prediction: { predicted_disease: 'Breast and Ovarian Cancer', confidence: 0.88 },
          comparison: { top_class_changed: false },
        },
      },
    ],
  };

  const html = await renderVcfReportPageWithData(cleanCaseData);

  assert.ok(html.includes('Eleanor Vance'));
  assert.ok(html.includes('BRCA1'));
  // When review_required is false, no banner should be displayed
  assert.ok(!html.includes('Clinical Discrepancy Notice'), 'Must not show discrepancy banner on clean case');
  assert.ok(html.includes('Stable Motif'), 'Must show Stable Motif badge for eligible variant');
});
