import test from 'node:test';
import assert from 'node:assert/strict';
import { resolveCaseHistoryView } from '../utils/caseHistoryView.js';

test('a CNN case opens only its saved, identified CNN analysis', () => {
  const analysis = {
    analysis_id: 'ANL-ABC123',
    predicted_disease: 'Healthy',
    confidence: 65.45,
    all_predictions: [{ disease: 'Healthy', probability: 65.45 }],
  };
  assert.deepEqual(
    resolveCaseHistoryView({ workflow_type: 'cnn', saved_result_available: true, cnn_analysis: analysis }),
    { type: 'cnn', analysis },
  );
});

test('a saved VCF case retains its VCF report destination', () => {
  assert.deepEqual(
    resolveCaseHistoryView({ workflow_type: 'vcf', saved_result_available: true }),
    { type: 'vcf' },
  );
});

test('missing or incomplete saved results are unavailable', () => {
  assert.deepEqual(resolveCaseHistoryView({ workflow_type: 'vcf', saved_result_available: false }), { type: 'unavailable' });
  assert.deepEqual(resolveCaseHistoryView({ workflow_type: 'cnn', saved_result_available: true, cnn_analysis: null }), { type: 'unavailable' });
});
