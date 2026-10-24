import React, { useState, useMemo, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Upload, Sparkles, FileText, ShieldCheck, Dna, Activity,
  CheckCircle2, AlertCircle, RefreshCw, User, BookOpen, Award, FileCheck, Database,
  Sliders, ChevronDown, ChevronUp, Copy, Download, Clipboard, Check, Info, FileSpreadsheet, Layers, Cpu, Search
} from 'lucide-react';

import PageLayout from '../components/PageLayout';
import Card, { CardHeader, CardBody } from '../components/common/Card';
import Button from '../components/common/Button';
import Badge from '../components/common/Badge';
import ConfidenceGauge from '../components/ConfidenceGauge';
import NucleotideViewer from '../components/NucleotideViewer';
import ProbabilityChart from '../components/ProbabilityChart';
import SHAPAttributionViewer from '../components/SHAPAttributionViewer';
import AnalysisProgressModal from '../components/AnalysisProgressModal';
import SupportingEvidenceSummary from '../components/Predict/SupportingEvidenceSummary';
import { useToast } from '../context/ToastContext';
import { parseAndCleanSequence, parseSequenceFile } from '../utils/sequenceFileParser';
import { fileBelongsToPatient } from '../utils/patientSequenceOwnership';

import { predictSequenceExtended, downloadPredictionReport, fetchHealth, fetchModelMetrics, fetchPatientById } from '../api/client';

function generateSampleId() {
  return `SAM-${Math.floor(100000 + Math.random() * 900000)}`;
}

export default function PredictPage() {
  const navigate = useNavigate();
  const { showSuccess, showError } = useToast();

  // Form State
  const [sampleId, setSampleId] = useState('');
  const [patientId, setPatientId] = useState('');
  const [patientDetails, setPatientDetails] = useState(null);
  const [verifiedPatientId, setVerifiedPatientId] = useState('');
  const [isFetchingPatient, setIsFetchingPatient] = useState(false);
  const [patientLookupError, setPatientLookupError] = useState('');
  const patientLookupRequestRef = useRef(0);
  const fileUploadRequestRef = useRef(0);
  const sequenceFileInputRef = useRef(null);
  const [sequence, setSequence] = useState('');
  const [fastaHeader, setFastaHeader] = useState('');
  const [selectedFileName, setSelectedFileName] = useState('');
  const [fileOwnerPatientId, setFileOwnerPatientId] = useState('');
  const [selectedModel, setSelectedModel] = useState('cnn');
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [modelMetrics, setModelMetrics] = useState(null);

  // Analysis Result State
  const [result, setResult] = useState(null);
  const [isDownloadingPdf, setIsDownloadingPdf] = useState(false);

  useEffect(() => {
    fetchModelMetrics()
      .then((res) => {
        if (res && res.available !== false && res.accuracy) {
          setModelMetrics(res);
        }
      })
      .catch(() => setModelMetrics(null));
  }, []);

  // Sequence Validation Engine
  const parsed = useMemo(() => parseAndCleanSequence(sequence), [sequence]);
  const cleanedSeq = parsed.cleanedSequence;
  const sequenceLength = cleanedSeq.length;

  const sequenceStats = useMemo(() => {
    if (!cleanedSeq) return null;
    let a = 0, t = 0, g = 0, c = 0, n = 0;
    for (let char of cleanedSeq) {
      if (char === 'A') a++;
      else if (char === 'T') t++;
      else if (char === 'G') g++;
      else if (char === 'C') c++;
      else n++;
    }
    const total = cleanedSeq.length || 1;
    const gcPercentage = Math.round(((g + c) / total) * 1000) / 10;
    return { a, t, g, c, n, total, gcPercentage };
  }, [cleanedSeq]);

  const validation = useMemo(() => {
    if (!cleanedSeq) {
      return { isValid: false, message: 'Please enter or upload a DNA sequence.', code: 'EMPTY' };
    }
    const invalidChars = [];
    for (let i = 0; i < cleanedSeq.length; i++) {
      const char = cleanedSeq[i];
      if (!['A', 'T', 'G', 'C', 'N'].includes(char)) {
        if (!invalidChars.includes(char)) invalidChars.push(char);
      }
    }
    if (invalidChars.length > 0) {
      return {
        isValid: false,
        message: `Sequence contains invalid characters: [ ${invalidChars.join(', ')} ]. Only A, T, G, C, N allowed.`,
        code: 'INVALID_CHARS',
      };
    }
    if (sequenceLength < 201) {
      return {
        isValid: false,
        message: `Sequence length (${sequenceLength} bp) is less than required minimum 201 bp.`,
        code: 'TOO_SHORT',
      };
    }
    return { isValid: true, message: `Sequence verified (${sequenceLength} bp). Ready for inference.`, code: 'OK' };
  }, [cleanedSeq, sequenceLength]);

  const handlePatientIdChange = (event) => {
    const nextId = event.target.value;
    setPatientId(nextId);
    setPatientLookupError('');
    if (nextId.trim().toUpperCase() !== verifiedPatientId.toUpperCase()) {
      patientLookupRequestRef.current += 1;
      fileUploadRequestRef.current += 1;
      setPatientDetails(null);
      setVerifiedPatientId('');
      setSampleId('');
      setSequence('');
      setFastaHeader('');
      setSelectedFileName('');
      setFileOwnerPatientId('');
      if (sequenceFileInputRef.current) sequenceFileInputRef.current.value = '';
      setResult(null);
      setIsFetchingPatient(false);
    }
  };

  const handleFetchPatient = async () => {
    const requestedId = patientId.trim();
    if (!requestedId) {
      setPatientLookupError('Enter a Patient ID to look up the existing record.');
      showError('Enter a Patient ID to look up the existing record.');
      return;
    }

    const requestId = ++patientLookupRequestRef.current;
    fileUploadRequestRef.current += 1;
    setIsFetchingPatient(true);
    setPatientLookupError('');
    setPatientDetails(null);
    setVerifiedPatientId('');
    setSampleId('');
    setSequence('');
    setFastaHeader('');
    setSelectedFileName('');
    setFileOwnerPatientId('');
    if (sequenceFileInputRef.current) sequenceFileInputRef.current.value = '';
    setResult(null);

    try {
      const response = await fetchPatientById(requestedId);
      if (patientLookupRequestRef.current !== requestId) return;
      const patient = response?.patient;
      if (!patient?.patient_id || patient.patient_id.trim().toUpperCase() !== requestedId.toUpperCase()) {
        throw new Error('The returned patient record did not match the requested Patient ID.');
      }
      setPatientDetails(patient);
      setPatientId(patient.patient_id);
      setVerifiedPatientId(patient.patient_id);
      setSampleId(patient.sample_id || patient.accession_number || generateSampleId());
      showSuccess(`Loaded patient record for ${patient.patient_id}. Upload the DNA sequence file next.`);
    } catch (error) {
      if (patientLookupRequestRef.current !== requestId) return;
      const status = error.response?.status;
      const detail = error.response?.data?.detail;
      const message = status === 404
        ? `Patient '${requestedId}' was not found in the database.`
        : (typeof detail === 'string' ? detail : detail?.message) || error.message || 'Could not load this patient record.';
      setPatientLookupError(message);
      setPatientDetails(null);
      setVerifiedPatientId('');
      setSampleId('');
      showError(message);
    } finally {
      if (patientLookupRequestRef.current === requestId) setIsFetchingPatient(false);
    }
  };

  const handleFileUpload = (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    if (!verifiedPatientId || verifiedPatientId.toUpperCase() !== patientId.trim().toUpperCase()) {
      showError('Fetch and verify a patient record before selecting a DNA sequence file.');
      e.target.value = '';
      return;
    }
    setSequence('');
    setFastaHeader('');
    setSelectedFileName('');
    setFileOwnerPatientId('');
    const filePatientId = verifiedPatientId;
    const lookupRevision = patientLookupRequestRef.current;
    const uploadRequestId = ++fileUploadRequestRef.current;
    const extension = file.name.split('.').pop()?.toLowerCase();
    if (!['fasta', 'fa', 'fna', 'txt'].includes(extension)) {
      showError('Choose a FASTA (.fasta, .fa, .fna) or plain text (.txt) DNA sequence file.');
      e.target.value = '';
      return;
    }
    const reader = new FileReader();
    reader.onload = (event) => {
      if (
        patientLookupRequestRef.current !== lookupRevision ||
        fileUploadRequestRef.current !== uploadRequestId
      ) return;
      const content = event.target?.result;
      if (typeof content !== 'string') {
        showError('The selected sequence file could not be read as text.');
        return;
      }
      let parsedFile;
      try {
        parsedFile = parseSequenceFile(content);
      } catch (parseError) {
        showError(parseError.message);
        e.target.value = '';
        return;
      }
      const { rawHeader, cleanedSequence } = parsedFile;
      setSequence(cleanedSequence);
      setFastaHeader(rawHeader);
      setSelectedFileName(file.name);
      setFileOwnerPatientId(filePatientId);
      showSuccess(`Loaded and validated ${file.name} (${cleanedSequence.length} bp).`);
    };
    reader.onerror = () => {
      if (fileUploadRequestRef.current === uploadRequestId) {
        showError('The selected sequence file could not be read.');
      }
    };
    reader.readAsText(file);
  };

  const handleRunPrediction = async () => {
    if (!patientDetails || !verifiedPatientId || verifiedPatientId.toUpperCase() !== patientId.trim().toUpperCase()) {
      showError('Fetch and verify the patient record before running an analysis.');
      return;
    }
    if (!selectedFileName || !fileBelongsToPatient(fileOwnerPatientId, verifiedPatientId)) {
      showError('Upload a DNA sequence file for this patient before running an analysis.');
      return;
    }
    if (!validation.isValid) {
      showError(validation.message);
      return;
    }
    setIsAnalyzing(true);
    try {
      const res = await predictSequenceExtended(cleanedSeq, {
        model: selectedModel,
        patientId: verifiedPatientId,
        sampleId,
        fileName: selectedFileName,
      });
      if (res && res.success) {
        showSuccess(`Inference complete!`);
        navigate('/analysis-result', { 
          state: { 
            result: res.result, 
            selectedModel, 
            sampleId, 
            patientId: verifiedPatientId,
            patientName: patientDetails.full_name,
            patientDetails,
            cleanedSeq,
            uploadedFileName: selectedFileName,
          } 
        });
      } else {
        const errMsg = res?.detail?.message || (typeof res?.detail === 'string' ? res.detail : 'Prediction failed.');
        showError(errMsg);
      }
    } catch (err) {
      const detail = err.response?.data?.detail;
      const errMsg = typeof detail === 'string' ? detail : (detail?.message || err.message || 'Error processing sequence.');
      showError(errMsg);
    } finally {
      setIsAnalyzing(false);
    }
  };

  const handleDownloadReport = async () => {
    if (!result) return;
    setIsDownloadingPdf(true);
    try {
      const blob = await downloadPredictionReport(cleanedSeq, {
        model: selectedModel,
        patientId: verifiedPatientId || '',
      });
      const url = window.URL.createObjectURL(new Blob([blob], { type: 'application/pdf' }));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `GenomeAI_Report_${sampleId}.pdf`);
      document.body.appendChild(link);
      link.click();
      link.remove();
      showSuccess('Clinical PDF Report downloaded successfully!');
    } catch (err) {
      showError(err.response?.data?.detail?.message || err.message || 'Failed to generate PDF report.');
    } finally {
      setIsDownloadingPdf(false);
    }
  };

  const patientInfo = patientDetails
    ? [
        ['Patient ID', patientDetails.patient_id],
        ['Patient name', patientDetails.full_name],
        ['Date of birth', patientDetails.dob],
        ['Age', patientDetails.age !== null && patientDetails.age !== undefined ? `${patientDetails.age} years` : null],
        ['Sex', patientDetails.gender],
        ['Existing sample ID', patientDetails.sample_id],
      ].filter(([, value]) => value !== null && value !== undefined && String(value).trim() !== '')
    : [];

  return (
    <PageLayout
      title="Genomic Sequence Analysis"
      subtitle="Look up a patient, review the existing details, then upload a DNA sequence file for prediction"
    >
      <div className="space-y-6">
        <Card>
          <CardHeader title="Patient Lookup" subtitle="Fetch an existing patient record before selecting a DNA sequence file" icon={Search} />
          <div className="flex flex-col gap-3 sm:flex-row">
            <input
              type="text"
              value={patientId}
              disabled={isFetchingPatient || isAnalyzing}
              onChange={handlePatientIdChange}
              onKeyDown={(event) => event.key === 'Enter' && handleFetchPatient()}
              placeholder="Enter Patient ID"
              aria-label="Patient ID"
              className="min-w-0 flex-1 rounded-xl border border-slate-800 bg-slate-950/80 p-3 font-mono text-sm text-slate-100 focus:border-emerald-500/50 focus:outline-none"
            />
            <Button
              variant="cyan"
              icon={Search}
              onClick={handleFetchPatient}
              isLoading={isFetchingPatient}
              isDisabled={isFetchingPatient || !patientId.trim()}
            >
              Fetch Patient
            </Button>
          </div>
          {patientLookupError && <p role="alert" className="mt-3 text-xs text-rose-300">{patientLookupError}</p>}
          {verifiedPatientId && <p className="mt-3 text-xs text-emerald-300">Patient record verified. You can now upload a DNA sequence file.</p>}
        </Card>

        {patientDetails && (
          <Card>
            <CardHeader title="Patient Details" subtitle="Existing details retrieved from the patient database" icon={User} />
            <div className="grid grid-cols-1 gap-3 text-sm sm:grid-cols-2 lg:grid-cols-4">
              {patientInfo.map(([label, value]) => (
                <div key={label} className="min-w-0 rounded-xl border border-slate-800 bg-slate-950/50 p-3">
                  <div className="text-xs font-semibold text-slate-400">{label}</div>
                  <div className="mt-1 break-words text-slate-100">{value}</div>
                </div>
              ))}
            </div>
          </Card>
        )}

        {patientDetails && verifiedPatientId && (
        <div className="space-y-6">
          <Card gradient glow>
            <CardHeader
              title="DNA Sequence Workbench"
              subtitle="Upload one sequence containing at least 201 bases (A, T, G, C, or N)"
              icon={Dna}
              action={
                <label className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-xs font-bold text-emerald-400 border border-slate-700 cursor-pointer transition-colors">
                  <Upload className="w-4 h-4" />
                  <span>Upload sequence</span>
                  <input ref={sequenceFileInputRef} type="file" accept=".fasta,.fa,.fna,.txt,text/plain" onChange={handleFileUpload} disabled={isAnalyzing} className="hidden" />
                </label>
              }
            />

            <div className="space-y-4">
              <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-4 text-sm text-slate-300">
                {selectedFileName ? (
                  <span><strong className="text-slate-100">Selected file:</strong> {selectedFileName}</span>
                ) : (
                  <span>Select a .fasta, .fa, .fna, or .txt file to begin.</span>
                )}
                {fastaHeader && <div className="mt-2 font-mono text-xs text-slate-400">{fastaHeader}</div>}
              </div>

              {/* Validation & Stats Bar */}
              <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 p-3 rounded-xl bg-slate-950/60 border border-slate-800/80 text-xs">
                <div className="flex items-center gap-2">
                  {validation.isValid ? (
                    <Badge variant="success" icon={CheckCircle2}>
                      {validation.message}
                    </Badge>
                  ) : (
                    <Badge variant="warning" icon={AlertCircle}>
                      {validation.message}
                    </Badge>
                  )}
                </div>

                {sequenceStats && (
                  <div className="flex items-center gap-3 text-slate-300 text-[11px] font-mono">
                    <span>A: <strong className="text-emerald-400">{sequenceStats.a}</strong></span>
                    <span>T: <strong className="text-cyan-400">{sequenceStats.t}</strong></span>
                    <span>G: <strong className="text-purple-400">{sequenceStats.g}</strong></span>
                    <span>C: <strong className="text-amber-400">{sequenceStats.c}</strong></span>
                    <span>GC: <strong className="text-emerald-300">{sequenceStats.gcPercentage}%</strong></span>
                  </div>
                )}
              </div>

              {/* Action Button */}
              <Button
                variant="gradient"
                size="lg"
                icon={Sparkles}
                onClick={handleRunPrediction}
                isLoading={isAnalyzing}
                isDisabled={!validation.isValid || !selectedFileName || !fileBelongsToPatient(fileOwnerPatientId, verifiedPatientId) || isAnalyzing}
                className="w-full justify-center text-sm"
              >
                Run Multi-Model Genomic Prediction
              </Button>
            </div>
          </Card>

          {/* Nucleotide Tokenizer Viewer */}
          {cleanedSeq && (
            <Card>
              <CardHeader title="Nucleotide Base Sequence Viewer" subtitle="Color-coded 201-bp window sequence token breakdown" icon={Layers} />
              <NucleotideViewer sequence={cleanedSeq} />
            </Card>
          )}


        </div>
        )}
      </div>

      <AnalysisProgressModal isOpen={isAnalyzing} onClose={() => setIsAnalyzing(false)} />
    </PageLayout>
  );
}
