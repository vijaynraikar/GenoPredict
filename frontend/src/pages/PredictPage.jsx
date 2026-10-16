import React, { useState, useMemo, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Upload, Sparkles, FileText, ShieldCheck, Dna, Activity,
  CheckCircle2, AlertCircle, RefreshCw, User, BookOpen, Award, FileCheck, Database,
  Sliders, ChevronDown, ChevronUp, Copy, Trash2, Download, Clipboard, Check, Info, FileSpreadsheet, Layers, Cpu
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

import { predictSequenceExtended, downloadPredictionReport, fetchHealth, fetchModelMetrics } from '../api/client';

const SAMPLE_201_SEQUENCE =
  'A'.repeat(50) + 'T'.repeat(50) + 'G'.repeat(50) + 'C'.repeat(50) + 'A';

const PRESET_SAMPLES = [
  {
    name: 'BRCA2 (Hereditary Breast)',
    seq: 'TGTGTTTCTGACATAATTTCATTGAGCGCAAATATATCTGAAACTTCTAGCAATAAAACTAGTAGTGCAGATACCCAAAAAGTGGCCATTATTGAACTTAGAGATGGGTGGTATGCTGTTAAGGCCCAGTTAGATCCTCCCCTCTTAGCTGTCTTAAAGAATGGCAGACTGACAGTTGGTCAGAAGATTATTCTTCATGGA',
  },
  {
    name: 'PALB2 (Breast Cancer)',
    seq: 'GTGCCAGGCAAATAGTAATTGTTAACTTTCATCATCATCATCATCATCAAACACATCTTGATTTACCTTTCACTTGAATAAATAATTTTTCGTGCTGTTATTTGTGTGAGGTGACTTCTTCCTTGGACCTGTTAACAATCGACAGGCTAGAAGTTGGCAAAAGTGGTTCACAATGATCTGATGCTGGGGTGCAGGCTGATG',
  },
  {
    name: 'TP53 (Lung Cancer)',
    seq: 'GAGGCAAGCAGAGGCTGGGGCACAGCAGGCCAGTGTGCAGGGTGGCAAGTGGCTCCTGACCTGGAGTCTTCCAGTGTGATGATGGTGAGGATGGGCCTCCAGTTCATGCCGCCCATGCAGGAACTGTTACACATGTAGTTGTAGTGGATGGTGGTACAGTCAGAGCCAACCTAGGAGATAACACAGGCCCAAGATGAGGCC',
  },
  {
    name: 'PSEN2 (Alzheimer\'s)',
    seq: 'GGCCGGGAGCATCAGCCCTTTGCCTTCTCCCTCAGCATCTACACGCCATTCACTGAGGACACACCCTCGGTGGGCCAGCGCCTCCTCAACTCCGTGCTGATCACCCTCATCATGATCAGCGTCATCGTGGTTATGACCATCTTCTTGGTGGTGCTCTACAAGTACCGCTGCTACAAGGTGAGGCCCTGGCCCTGCCCTCCA',
  },
  {
    name: 'LRRK2 (Parkinson\'s)',
    seq: 'CATTCAAGTGAATGTCACGGAAAGCAAATATCAACAGGAATGTGAGCAGGCCCAGTTTGAAAGCAAACACAAGAGGGTTTTGTGTCTTTCCCTCCAGGCTGGCGCTTCTTCTTCCCCTGTGATTCTCGTTGGCACACATTTGGATGTTTCTGATGAGAAGCAACGCAAAGCCTGCATGAGTAAAATCACCAAGGAACTCCT',
  },
  {
    name: 'FLT3 (Leukemia)',
    seq: 'TACCATGATAACGACACAACACAAAATAGCCGTATAAAAATAAGTAGGAAATAGCAGCCTCACATTGCCCCTGACAACATAGTTGGAATCACTCATGATAACTCGAGCCAATCCAAAGTCACATATCTTCACCACTTTCCCGTGGGTGACAAGCACGTTCCTGGCGGCCAGGTCTCTGTGAACACACTGTCAAGAATGACA',
  },
  {
    name: 'KCNJ11 (Type 2 Diabetes)',
    seq: 'GGTCTCAGCCCTGCGGTGGGCTTGGGCAGTCTTCATGAAGATGCAGCCAAGCATGATGGCGTTGATCATGAGCCCCACGATGTTCTGCACGATGAGGATCGGGATGGCCAGTGGGCACTCCTCAGTCACCATGCGCCCCCCAAAGCCAATAGTCACTTGGACCTCAATGGAGAAAAGGAAGGCAGACGAGAAGGAGTGGAT',
  },
  {
    name: 'APC (Colorectal Cancer)',
    seq: 'TGTAGTTCATTATCATCTTTGTCATCAGCTGAAGATGAAATAGGATGTAATCAGACGACACAGGAAGCAGATTCTGCTAATACCCTGCAAATAGCAGAAAAAAAAGAAAAGATTGGAACTAGGTCAGCTGAAGATCCTGTGAGCGAAGTTCCAGCAGTGTCACAGCACCCTAGAACCAAATCCAGCAGACTGCAGGGTTCT',
  },
  {
    name: 'BARD1 (Normal / Healthy)',
    seq: 'AAACAAAACTAGTCTAATTCATTTCTTAATTCTCTCAAATCCAACACTTACATTCAAATTTTAGAATCCAGCATCCATTGAGAATCCCAAGCATACACTTTAAGGTACTTTGAACTGCATCACCAGGAACAACAACATGAGTTACTAAAATACAAAAAAAGCAGTAAGAGAAAGAAAGATACAAGCCAAAGTATTTCTTTG',
  },
];

function parseAndCleanSequence(text) {
  if (!text) return { rawHeader: '', cleanedSequence: '' };
  let rawStr = String(text);
  const lines = rawStr.split(/\r?\n/);
  const headerLine = lines.find((l) => l.startsWith('>')) || '';
  const seqLines = lines.filter((l) => !l.startsWith('>'));
  let cleanedSequence = seqLines
    .join('')
    .replace(/\b(LOCUS|DEFINITION|ACCESSION|VERSION|KEYWORDS|SOURCE|ORGANISM|FEATURES|ORIGIN|\/\/)\b.*/gi, '')
    .replace(/\d+/g, '')
    .replace(/\s+/g, '')
    .toUpperCase()
    .replace(/[^ATGCN]/g, '');
  return { rawHeader: headerLine, cleanedSequence };
}

function generateSampleId() {
  return `SAM-${Math.floor(100000 + Math.random() * 900000)}`;
}

export default function PredictPage() {
  const navigate = useNavigate();
  const { showSuccess, showError, showInfo } = useToast();

  // Form State
  const [sampleId, setSampleId] = useState(generateSampleId);
  const [patientId, setPatientId] = useState('');
  const [sequence, setSequence] = useState('');
  const [fastaHeader, setFastaHeader] = useState('');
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

  const handleFileUpload = (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = (event) => {
      const content = event.target?.result;
      if (typeof content === 'string') {
        setSequence(content);
        showSuccess(`Loaded sequence file: ${file.name}`);
      }
    };
    reader.readAsText(file);
  };

  const handleRunPrediction = async () => {
    if (!validation.isValid) {
      showError(validation.message);
      return;
    }
    setIsAnalyzing(true);
    try {
      const res = await predictSequenceExtended(cleanedSeq, { model: selectedModel });
      if (res && res.success) {
        showSuccess(`Inference complete!`);
        navigate('/analysis-result', { 
          state: { 
            result: res.result, 
            selectedModel, 
            sampleId, 
            patientId, 
            cleanedSeq 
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
        patientName: patientId || 'Anonymous Patient',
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

  return (
    <PageLayout
      title="Genomic Sequence Analysis"
      subtitle="Input raw DNA sequence or upload FASTA file for multi-model neural disease risk prediction"
    >
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left Column: Sequence Input Workbench */}
        <div className="lg:col-span-2 space-y-6">
          <Card gradient glow>
            <CardHeader
              title="DNA Sequence Workbench"
              subtitle="Enter 201+ bp nucleotide sequence or load pre-tested genomic sample"
              icon={Dna}
              action={
                <label className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-xs font-bold text-emerald-400 border border-slate-700 cursor-pointer transition-colors">
                  <Upload className="w-4 h-4" />
                  <span>Upload FASTA</span>
                  <input type="file" accept=".fasta,.fa,.txt,.fna" onChange={handleFileUpload} className="hidden" />
                </label>
              }
            />

            <div className="space-y-4">
              {/* Presets Row */}
              <div className="flex items-center gap-2 flex-wrap text-xs">
                <span className="text-slate-400 font-semibold">Presets:</span>
                {PRESET_SAMPLES.map((preset, idx) => (
                  <button
                    key={idx}
                    onClick={() => {
                      setSequence(preset.seq);
                      showInfo(`Loaded ${preset.name}`);
                    }}
                    className="px-2.5 py-1 rounded-lg bg-slate-800/80 hover:bg-emerald-500/20 hover:text-emerald-300 text-slate-300 border border-slate-700/80 transition-colors text-[11px] font-medium cursor-pointer"
                  >
                    {preset.name}
                  </button>
                ))}
              </div>

              {/* Sequence Textarea */}
              <div className="relative">
                <textarea
                  value={sequence}
                  onChange={(e) => setSequence(e.target.value)}
                  placeholder="Paste raw nucleotide sequence (A, T, G, C, N) or FASTA format (>header)..."
                  rows={6}
                  className="w-full p-4 rounded-xl bg-slate-950/80 border border-slate-800 text-slate-100 font-mono text-xs focus:outline-none focus:border-emerald-500/50 focus:ring-1 focus:ring-emerald-500/50 transition-all resize-none"
                />

                {sequence && (
                  <button
                    onClick={() => setSequence('')}
                    className="absolute top-3 right-3 p-1.5 rounded-lg bg-slate-800/80 text-slate-400 hover:text-slate-200 transition-colors"
                    title="Clear sequence"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                )}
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
                isDisabled={!validation.isValid}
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

        {/* Right Column: Sample Metadata */}
        <div className="space-y-6">
          <Card>
            <CardHeader title="Sample Metadata" subtitle="Patient and clinical specimen identifiers" icon={User} />

            <div className="space-y-3 text-xs">
              <div>
                <label className="block text-slate-400 mb-1 font-semibold">Specimen ID</label>
                <input
                  type="text"
                  value={sampleId}
                  onChange={(e) => setSampleId(e.target.value)}
                  className="w-full p-2.5 rounded-xl bg-slate-950/80 border border-slate-800 text-slate-100 font-mono text-xs focus:outline-none focus:border-emerald-500/50"
                />
              </div>

              <div>
                <label className="block text-slate-400 mb-1 font-semibold">Patient Name / Identifier</label>
                <input
                  type="text"
                  value={patientId}
                  onChange={(e) => setPatientId(e.target.value)}
                  placeholder="e.g. Jane Doe (PT-9812)"
                  className="w-full p-2.5 rounded-xl bg-slate-950/80 border border-slate-800 text-slate-100 text-xs focus:outline-none focus:border-emerald-500/50"
                />
              </div>
            </div>
          </Card>
        </div>
      </div>

      <AnalysisProgressModal isOpen={isAnalyzing} onClose={() => setIsAnalyzing(false)} />
    </PageLayout>
  );
}