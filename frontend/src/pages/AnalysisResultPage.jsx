import React, { useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { Award, Download, ArrowLeft } from 'lucide-react';

import PageLayout from '../components/PageLayout';
import Card, { CardHeader } from '../components/common/Card';
import Button from '../components/common/Button';
import Badge from '../components/common/Badge';
import ConfidenceGauge from '../components/ConfidenceGauge';
import SHAPAttributionViewer from '../components/SHAPAttributionViewer';
import SupportingEvidenceSummary from '../components/Predict/SupportingEvidenceSummary';
import { useToast } from '../context/ToastContext';
import { downloadPredictionReport } from '../api/client';

export default function AnalysisResultPage() {
  const location = useLocation();
  const navigate = useNavigate();
  const { showSuccess, showError } = useToast();
  const [isDownloadingPdf, setIsDownloadingPdf] = useState(false);

  const state = location.state;
  if (!state || !state.result) {
    return (
      <PageLayout title="Analysis Results" subtitle="No analysis data found">
        <div className="flex flex-col items-center justify-center space-y-4 mt-20">
          <p className="text-slate-400">No active analysis session found.</p>
          <Button variant="outline" onClick={() => navigate('/analysis')}>
            Start New Analysis
          </Button>
        </div>
      </PageLayout>
    );
  }

  const { result, selectedModel, sampleId, patientId, patientName, patientDetails, cleanedSeq } = state;

  const handleDownloadReport = async () => {
    const reportTab = window.open('', '_blank');
    setIsDownloadingPdf(true);
    try {
      const blob = await downloadPredictionReport(cleanedSeq, {
        model: selectedModel,
        patientId: patientDetails?.patient_id || patientId || '',
        analysisId: result.analysis_id || '',
      });
      const url = window.URL.createObjectURL(new Blob([blob], { type: 'application/pdf' }));
      if (reportTab) {
        reportTab.opener = null;
        reportTab.location.replace(url);
        showSuccess('Clinical PDF Report opened in a new tab.');
      } else {
        const link = document.createElement('a');
        link.href = url;
        link.setAttribute('download', `GenomeAI_Report_${sampleId}.pdf`);
        document.body.appendChild(link);
        link.click();
        link.remove();
        showSuccess('Clinical PDF Report downloaded successfully.');
      }
      window.setTimeout(() => window.URL.revokeObjectURL(url), 60_000);
    } catch (err) {
      reportTab?.close();
      showError(err.response?.data?.detail?.message || err.message || 'Failed to generate PDF report.');
    } finally {
      setIsDownloadingPdf(false);
    }
  };

  return (
    <PageLayout
      title="Analysis Results"
      subtitle={`Detailed diagnostic findings for Sample ${sampleId}`}
      action={
        <Button variant="outline" icon={ArrowLeft} onClick={() => navigate('/analysis')}>
          Back to Workbench
        </Button>
      }
    >
      <div className="max-w-5xl mx-auto space-y-6">
        {/* Prediction Outcome Card */}
        <Card gradient glow className="border-emerald-500/40">
          <CardHeader
            title="Primary Model Prediction"
            subtitle={`Inference completed using ${selectedModel.toUpperCase()} Neural Model`}
            icon={Award}
            action={
              <Button variant="cyan" size="sm" icon={Download} onClick={handleDownloadReport} isLoading={isDownloadingPdf}>
                Download PDF Report
              </Button>
            }
          />

          <div className="grid grid-cols-1 md:grid-cols-3 gap-6 items-center">
            <div className="md:col-span-2 space-y-3">
              <span className="text-xs font-semibold text-slate-400 uppercase tracking-wider">Top Predicted Class</span>
              <h2 className="text-2xl sm:text-3xl font-black text-slate-100 gradient-text-emerald">
                {result.predicted_disease}
              </h2>

              <div className="flex items-center gap-3 pt-1">
                <Badge variant="success" size="md">
                  Model confidence score: {result.confidence}%
                </Badge>
                <Badge variant="neutral" size="md">
                  Level: {result.confidence_level}
                </Badge>
                <Badge variant="cyan" size="md">
                  Model: {result.model || selectedModel.toUpperCase()}
                </Badge>
              </div>
            </div>

            <div className="flex justify-center">
              <ConfidenceGauge score={result.confidence / 100} level={result.confidence_level} />
            </div>
          </div>
        </Card>

        <SHAPAttributionViewer
          sequence={cleanedSeq}
          prediction={result.predicted_disease}
          model={result.model || selectedModel}
          analysisId={result.analysis_id}
        />

        {/* Genomic Evidence Verification */}
        <SupportingEvidenceSummary
          evidenceData={result.evidence}
          predictionResult={result}
          blastData={result.blast}
          sequence={cleanedSeq}
        />
      </div>
    </PageLayout>
  );
}
