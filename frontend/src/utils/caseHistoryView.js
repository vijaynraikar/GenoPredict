export function resolveCaseHistoryView(caseItem) {
  if (!caseItem?.saved_result_available) return { type: 'unavailable' };

  if (caseItem.workflow_type === 'cnn') {
    const analysis = caseItem.cnn_analysis;
    if (
      !analysis?.analysis_id ||
      !analysis.predicted_disease ||
      !Number.isFinite(Number(analysis.confidence))
    ) {
      return { type: 'unavailable' };
    }
    return { type: 'cnn', analysis };
  }

  return caseItem.workflow_type === 'vcf' ? { type: 'vcf' } : { type: 'unavailable' };
}
