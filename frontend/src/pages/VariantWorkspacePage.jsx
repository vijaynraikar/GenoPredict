import React, { useState, useRef, useMemo, useEffect } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  UploadCloud,
  CheckCircle2,
  AlertTriangle,
  XCircle,
  Search,
  ChevronDown,
  ChevronUp,
  Dna,
  Info,
  RefreshCw,
  FileCheck,
  Sparkles,
  ShieldAlert,
  ArrowRight,
  Database,
  Sliders,
  Star,
  ExternalLink,
  Tag,
  Check,
  AlertCircle,
  Award,
  Play,
  RotateCw,
  User,
  Save,
  FileText,
} from 'lucide-react';

import AppLayout from '../layouts/AppLayout';
import {
  uploadAndValidateVcf,
  fetchDemoVcf,
  annotateVariants,
  fetchPatients,
  saveVcfCase,
} from '../api/client';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';

// ---------------------------------------------------------------------------
// Helpers & Visual Sub-Components
// ---------------------------------------------------------------------------

function ClinVarStars({ stars = 0, reviewStatus = '' }) {
  const safeStars = Math.min(4, Math.max(0, Number(stars) || 0));
  return (
    <div
      className="inline-flex items-center gap-0.5"
      title={`${safeStars} of 4 ClinVar Review Stars: ${reviewStatus || 'Unspecified'}`}
    >
      {[0, 1, 2, 3].map((starIdx) => (
        <Star
          key={starIdx}
          className={`w-3 h-3 ${
            starIdx < safeStars
              ? 'fill-amber-400 text-amber-500'
              : 'fill-stone-200 text-stone-300'
          }`}
        />
      ))}
      <span className="text-[10px] font-semibold text-slate-500 ml-1">
        {safeStars}/4
      </span>
    </div>
  );
}

function PriorityBadge({ category }) {
  switch (category) {
    case 'REVIEW_HIGH':
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-rose-50 text-rose-800 border border-rose-300 shadow-xs">
          <span className="w-1.5 h-1.5 rounded-full bg-rose-600 animate-pulse" />
          High Review
        </span>
      );
    case 'REVIEW_STANDARD':
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-sky-50 text-sky-800 border border-sky-300 shadow-xs">
          <span className="w-1.5 h-1.5 rounded-full bg-sky-600" />
          Standard
        </span>
      );
    case 'REVIEW_UNCERTAIN':
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-amber-50 text-amber-800 border border-amber-300 shadow-xs">
          <span className="w-1.5 h-1.5 rounded-full bg-amber-500" />
          Uncertain Review
        </span>
      );
    case 'REVIEW_UNANNOTATED':
    default:
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[10px] font-medium bg-stone-100 text-slate-600 border border-stone-200">
          <span className="w-1.5 h-1.5 rounded-full bg-slate-400" />
          Unannotated
        </span>
      );
  }
}

function CompletenessBadge({ completeness }) {
  switch (completeness) {
    case 'COMPLETE':
      return (
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-bold bg-emerald-50 text-emerald-800 border border-emerald-300">
          <CheckCircle2 className="w-3 h-3 text-emerald-600" />
          Evidence Complete
        </span>
      );
    case 'CONFLICTING':
      return (
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-bold bg-amber-50 text-amber-800 border border-amber-300">
          <AlertTriangle className="w-3 h-3 text-amber-600" />
          Conflicting Evidence
        </span>
      );
    case 'PARTIAL':
      return (
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-bold bg-blue-50 text-blue-800 border border-blue-300">
          <Info className="w-3 h-3 text-blue-600" />
          Partial Evidence
        </span>
      );
    case 'INSUFFICIENT':
    default:
      return (
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-medium bg-stone-100 text-slate-600 border border-stone-200">
          Insufficient Evidence
        </span>
      );
  }
}

function CnnExploratorySequenceCard({ cnnAnalysis, rec }) {
  const [showFullWindow, setShowFullWindow] = useState(false);
  const [copiedType, setCopiedType] = useState(null);

  const handleCopy = (text, type) => {
    if (!text) return;
    navigator.clipboard?.writeText(text);
    setCopiedType(type);
    setTimeout(() => setCopiedType(null), 2000);
  };

  const isEligible = cnnAnalysis?.is_eligible;
  const refSeq = cnnAnalysis?.window_metadata?.reference_sequence || rec?.extracted_sequence;
  const altSeq = cnnAnalysis?.window_metadata?.alternate_sequence || rec?.alternate_sequence;
  const offset = cnnAnalysis?.window_metadata?.mutation_offset ?? 100;
  const lenRef = rec?.ref?.length || 1;
  const lenAlt = rec?.alt?.length || 1;

  const winStart = cnnAnalysis?.window_metadata?.window_start;
  const winEnd = cnnAnalysis?.window_metadata?.window_end;
  const coordsLabel = winStart && winEnd ? `chr${rec?.chrom}:${winStart.toLocaleString()}-${winEnd.toLocaleString()}` : `201 bp receptive window`;

  const comp = cnnAnalysis?.comparison;
  const refPred = cnnAnalysis?.reference_prediction;
  const altPred = cnnAnalysis?.alternate_prediction;

  return (
    <div className="bg-stone-50 border border-stone-300/80 rounded-xl p-4 sm:p-5 space-y-4">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-3 border-b border-stone-200 pb-3">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h4 className="text-sm font-bold text-slate-900 flex items-center gap-2">
              <Dna className="w-4 h-4 text-emerald-700" />
              Exploratory CNN Sequence Context Analysis
            </h4>
            <span className="px-2 py-0.5 rounded text-[10px] font-mono font-bold bg-stone-200 text-slate-800 border border-stone-300">
              10-Class ResCNN (201-nt Window)
            </span>
            {isEligible && comp ? (
              comp.top_class_changed ? (
                <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-amber-100 text-amber-900 border border-amber-300 flex items-center gap-1">
                  <AlertTriangle className="w-3 h-3 text-amber-600" />
                  Top Motif Shift: {comp.reference_top_class} → {comp.alternate_top_class}
                </span>
              ) : (
                <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-100 text-emerald-800 border border-emerald-300 flex items-center gap-1">
                  <CheckCircle2 className="w-3 h-3 text-emerald-600" />
                  Concordant Motif: {comp.reference_top_class}
                </span>
              )
            ) : (
              <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-stone-200 text-slate-600">
                {cnnAnalysis?.status || 'Sequence Not Run'}
              </span>
            )}
          </div>
          <p className="text-xs text-slate-600 mt-1">
            Paired 201-nucleotide reference and alternate genomic sequence inference evaluating localized motif shift.
          </p>
        </div>

        <div className="text-[11px] font-mono text-slate-500 bg-white border border-stone-200 rounded-lg px-2.5 py-1 shrink-0">
          Receptive Field: 201 bp
        </div>
      </div>

      {/* Honest Clinical & Scientific Disclaimer Notice */}
      <div className="bg-amber-50/90 border border-amber-300 rounded-xl p-3.5 text-xs text-amber-950 flex items-start gap-2.5 shadow-xs">
        <AlertTriangle className="w-4 h-4 text-amber-700 shrink-0 mt-0.5" />
        <div className="leading-relaxed text-[11px]">
          <span className="font-bold text-amber-950">Exploratory Sequence Pattern Sensitivity: </span>
          The underlying 1D-CNN (GenomeAI_Optimized_SE_ResCNN) was trained for genomic sequence classification across 10 disease/healthy sequence categories, <strong>not specifically for variant pathogenicity effect</strong>. Score differences reflect sequence-level motif sensitivity and do <strong>not</strong> constitute clinical pathogenicity, ACMG criteria, calibrated disease probabilities, or medical diagnosis.
        </div>
      </div>

      {isEligible ? (
        <div className="space-y-4">
          {/* Dual Sequence Visualizer */}
          <div className="bg-white border border-stone-200 rounded-xl p-3.5 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-stone-100 pb-2">
              <div className="flex items-center gap-2">
                <span className="text-[11px] font-bold uppercase tracking-wider text-slate-600">
                  Paired 201-nt Sequences ({coordsLabel})
                </span>
                <span className="text-[10px] text-slate-400 font-mono">
                  Offset: {offset} bp
                </span>
              </div>
              <button
                type="button"
                onClick={() => setShowFullWindow(!showFullWindow)}
                className="text-xs font-semibold text-emerald-700 hover:text-emerald-800 underline cursor-pointer"
              >
                {showFullWindow ? 'Show Focused Center (41 nt)' : 'Show Full 201-nt Window'}
              </button>
            </div>

            {/* Reference Window */}
            <div className="space-y-1">
              <div className="flex items-center justify-between text-xs">
                <span className="font-bold text-slate-700 font-sans flex items-center gap-1.5">
                  <span className="w-2 h-2 rounded-full bg-slate-500" />
                  Reference Sequence (GRCh38 Verified):
                </span>
                <button
                  type="button"
                  onClick={() => handleCopy(refSeq, 'ref')}
                  className="text-[11px] text-slate-500 hover:text-slate-800 cursor-pointer font-mono"
                >
                  {copiedType === 'ref' ? '✓ Copied' : 'Copy 201 bp'}
                </button>
              </div>
              <div className="bg-stone-900 text-stone-100 p-2.5 rounded-lg font-mono text-[11px] overflow-x-auto leading-relaxed select-all">
                {showFullWindow ? (
                  <>
                    <span className="text-stone-400">{refSeq?.slice(0, offset)}</span>
                    <span className="bg-amber-500 text-black px-1 rounded font-bold">{refSeq?.slice(offset, offset + lenRef)}</span>
                    <span className="text-stone-400">{refSeq?.slice(offset + lenRef)}</span>
                  </>
                ) : (
                  <>
                    <span className="text-stone-500">...</span>
                    <span className="text-stone-400">{refSeq?.slice(Math.max(0, offset - 20), offset)}</span>
                    <span className="bg-amber-500 text-black px-1.5 py-0.5 rounded font-bold">{refSeq?.slice(offset, offset + lenRef)}</span>
                    <span className="text-stone-400">{refSeq?.slice(offset + lenRef, offset + lenRef + 20)}</span>
                    <span className="text-stone-500">...</span>
                  </>
                )}
              </div>
            </div>

            {/* Alternate Window */}
            <div className="space-y-1">
              <div className="flex items-center justify-between text-xs">
                <span className="font-bold text-slate-700 font-sans flex items-center gap-1.5">
                  <span className="w-2 h-2 rounded-full bg-emerald-600" />
                  Alternate Sequence (Variant Applied):
                </span>
                <button
                  type="button"
                  onClick={() => handleCopy(altSeq, 'alt')}
                  className="text-[11px] text-slate-500 hover:text-slate-800 cursor-pointer font-mono"
                >
                  {copiedType === 'alt' ? '✓ Copied' : 'Copy 201 bp'}
                </button>
              </div>
              <div className="bg-stone-900 text-stone-100 p-2.5 rounded-lg font-mono text-[11px] overflow-x-auto leading-relaxed select-all">
                {showFullWindow ? (
                  <>
                    <span className="text-stone-400">{altSeq?.slice(0, offset)}</span>
                    <span className="bg-emerald-400 text-black px-1 rounded font-bold">{altSeq?.slice(offset, offset + lenAlt)}</span>
                    <span className="text-stone-400">{altSeq?.slice(offset + lenAlt)}</span>
                  </>
                ) : (
                  <>
                    <span className="text-stone-500">...</span>
                    <span className="text-stone-400">{altSeq?.slice(Math.max(0, offset - 20), offset)}</span>
                    <span className="bg-emerald-400 text-black px-1.5 py-0.5 rounded font-bold">{altSeq?.slice(offset, offset + lenAlt)}</span>
                    <span className="text-stone-400">{altSeq?.slice(offset + lenAlt, offset + lenAlt + 20)}</span>
                    <span className="text-stone-500">...</span>
                  </>
                )}
              </div>
            </div>
          </div>

          {/* Model Prediction Comparison Cards */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            {/* Ref Top Prediction */}
            <div className="bg-white border border-stone-200 rounded-lg p-3 space-y-1.5">
              <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400 block">
                Reference Window Output
              </span>
              <div className="font-bold text-slate-900 text-sm">
                {refPred?.predicted_disease || 'Unknown'}
              </div>
              <div className="flex items-center justify-between text-xs text-slate-600">
                <span>Output Score:</span>
                <span className="font-mono font-semibold">{((refPred?.confidence || 0) * 100).toFixed(2)}%</span>
              </div>
              <div className="w-full bg-stone-100 h-1.5 rounded-full overflow-hidden">
                <div
                  className="bg-slate-600 h-full rounded-full transition-all"
                  style={{ width: `${Math.min(100, Math.max(0, (refPred?.confidence || 0) * 100))}%` }}
                />
              </div>
            </div>

            {/* Alt Top Prediction */}
            <div className="bg-white border border-stone-200 rounded-lg p-3 space-y-1.5">
              <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400 block">
                Alternate Window Output
              </span>
              <div className="font-bold text-slate-900 text-sm">
                {altPred?.predicted_disease || 'Unknown'}
              </div>
              <div className="flex items-center justify-between text-xs text-slate-600">
                <span>Output Score:</span>
                <span className="font-mono font-semibold">{((altPred?.confidence || 0) * 100).toFixed(2)}%</span>
              </div>
              <div className="w-full bg-stone-100 h-1.5 rounded-full overflow-hidden">
                <div
                  className={`h-full rounded-full transition-all ${comp?.top_class_changed ? 'bg-amber-600' : 'bg-emerald-600'}`}
                  style={{ width: `${Math.min(100, Math.max(0, (altPred?.confidence || 0) * 100))}%` }}
                />
              </div>
            </div>

            {/* Total Divergence Metrics */}
            <div className="bg-white border border-stone-200 rounded-lg p-3 space-y-1.5">
              <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400 block">
                Sequence Motif Divergence
              </span>
              <div className="font-bold text-slate-900 text-sm font-mono">
                Δ = {comp?.total_divergence ?? '0.000'}
              </div>
              <div className="text-[11px] text-slate-500 leading-tight">
                Max Shift: <span className="font-semibold text-slate-800">{comp?.max_positive_shift?.disease}</span> ({comp?.max_positive_shift?.delta > 0 ? '+' : ''}{comp?.max_positive_shift?.delta})
              </div>
              <div className="text-[10px] text-slate-400 font-mono">
                Method: delta = P_alt - P_ref
              </div>
            </div>
          </div>

          {/* 10-Class Score Differences Table */}
          {comp?.class_deltas && (
            <div className="bg-white border border-stone-200 rounded-xl p-3.5 space-y-2">
              <div className="flex items-center justify-between border-b border-stone-100 pb-2">
                <span className="text-[11px] font-bold uppercase tracking-wider text-slate-600">
                  10-Class Motif Score Differences (Δ = P_alt - P_ref)
                </span>
                <span className="text-[10px] text-slate-400 font-mono">
                  Preserved 10-Class ResCNN Taxonomy
                </span>
              </div>
              <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-2 text-xs">
                {Object.entries(comp.class_deltas).map(([disease, deltaVal]) => {
                  const isPos = deltaVal > 0.0005;
                  const isNeg = deltaVal < -0.0005;
                  return (
                    <div
                      key={disease}
                      className="p-2 rounded-lg bg-stone-50 border border-stone-200/80 flex flex-col justify-between"
                    >
                      <span className="text-[11px] font-medium text-slate-700 truncate block" title={disease}>
                        {disease}
                      </span>
                      <div className="flex items-center justify-between mt-1">
                        <span
                          className={`font-mono font-bold text-xs ${
                            isPos
                              ? 'text-emerald-700'
                              : isNeg
                              ? 'text-rose-700'
                              : 'text-slate-500'
                          }`}
                        >
                          {deltaVal > 0 ? `+${deltaVal.toFixed(4)}` : deltaVal.toFixed(4)}
                        </span>
                        <span
                          className={`text-[9px] font-bold px-1.5 py-0.2 rounded ${
                            isPos
                              ? 'bg-emerald-100 text-emerald-800'
                              : isNeg
                              ? 'bg-rose-100 text-rose-800'
                              : 'bg-stone-200 text-slate-600'
                          }`}
                        >
                          {isPos ? '↑ Shift' : isNeg ? '↓ Shift' : '—'}
                        </span>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}
        </div>
      ) : (
        <div className="bg-stone-100/90 border border-stone-200 rounded-xl p-4 text-xs text-slate-700 space-y-2">
          <div className="flex items-center gap-2 font-bold text-slate-900">
            <Info className="w-4 h-4 text-slate-500" />
            Sequence Receptive Field Eligibility Status: {cnnAnalysis?.status || 'Ineligible'}
          </div>
          <p className="text-slate-600 leading-relaxed font-mono text-[11px]">
            {cnnAnalysis?.error || cnnAnalysis?.reason || rec?.reference_message || 'Variant does not satisfy 201-nucleotide sequence window constraints.'}
          </p>
          <p className="text-[10px] text-slate-500 border-t border-stone-200 pt-1.5">
            Integrity Guard: In accordance with clinical bioinformatics policies, no exploratory scores are fabricated or simulated when reference sequence verification fails.
          </p>
        </div>
      )}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Main Component
// ---------------------------------------------------------------------------


export default function VariantWorkspacePage() {
  const { showSuccess, showError } = useToast();
  const { isAuthenticated: isAuth } = useAuth();
  const fileInputRef = useRef(null);
  const [searchParams] = useSearchParams();

  // Patient database integration state
  const [patients, setPatients] = useState([]);
  const [loadingPatients, setLoadingPatients] = useState(false);
  const [selectedPatientId, setSelectedPatientId] = useState(searchParams.get('patientId') || '');
  const [selectedPatient, setSelectedPatient] = useState(null);

  // Upload & processing state
  const [isDragging, setIsDragging] = useState(false);
  const [loading, setLoading] = useState(false);
  const [checkReference, setCheckReference] = useState(true);
  const [validationResult, setValidationResult] = useState(null);
  const [errorDetails, setErrorDetails] = useState(null);
  const [vcfContent, setVcfContent] = useState('');
  const [vcfFilename, setVcfFilename] = useState('');

  // Evidence Annotation and Prioritization State
  const [annotationsMap, setAnnotationsMap] = useState({});
  const [isAnnotating, setIsAnnotating] = useState(false);
  const [annotationProgress, setAnnotationProgress] = useState(null);
  const [annotationError, setAnnotationError] = useState(null);
  const [selectedPriority, setSelectedPriority] = useState('ALL');
  const [selectedBatchIndex, setSelectedBatchIndex] = useState(0);

  // Case Persistence State
  const [savedCaseId, setSavedCaseId] = useState(null);
  const [isSavingCase, setIsSavingCase] = useState(false);
  const [saveCaseError, setSaveCaseError] = useState(null);

  // Table filtering, sorting, and search
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedType, setSelectedType] = useState('ALL');
  const [selectedRefStatus, setSelectedRefStatus] = useState('ALL');
  const [selectedFilterStatus, setSelectedFilterStatus] = useState('ALL');
  const [selectedSort, setSelectedSort] = useState('DEFAULT');
  const [expandedRecordKey, setExpandedRecordKey] = useState(null);

  // Constants
  const BATCH_SIZE = 100;
  const totalRecordCount = validationResult?.records?.length || 0;
  const totalBatches = Math.max(1, Math.ceil(totalRecordCount / BATCH_SIZE));
  const hasAnyAnnotations = Object.keys(annotationsMap).length > 0;

  // Load patients from lab database
  useEffect(() => {
    let mounted = true;
    if (!isAuth) return;
    setLoadingPatients(true);
    fetchPatients({ limit: 50 })
      .then((res) => {
        if (mounted && res && res.patients) {
          setPatients(res.patients);
          const paramId = searchParams.get('patientId') || selectedPatientId;
          if (paramId) {
            const found = res.patients.find((p) => p.patient_id === paramId);
            if (found) {
              setSelectedPatient(found);
              setSelectedPatientId(found.patient_id);
            }
          }
        }
      })
      .catch((err) => {
        console.warn('Failed to load patients for workspace:', err);
      })
      .finally(() => {
        if (mounted) setLoadingPatients(false);
      });
    return () => {
      mounted = false;
    };
  }, [isAuth, searchParams]);

  const handleSelectPatient = (patientId) => {
    setSelectedPatientId(patientId);
    const p = patients.find((item) => item.patient_id === patientId);
    setSelectedPatient(p || null);
    handleReset();
  };

  // Stable record key generator for 1-to-1 association
  const getRecordKey = (rec, idx) => {
    return `${rec.chrom}:${rec.pos}:${rec.ref}:${rec.alt}:${rec.multiallelic_index ?? 0}:${idx}`;
  };

  // -------------------------------------------------------------------------
  // File drag & drop handlers
  // -------------------------------------------------------------------------
  const handleDragOver = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(true);
  };

  const handleDragLeave = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);
  };

  const handleDrop = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);

    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      handleFileSelected(e.dataTransfer.files[0]);
    }
  };

  const handleFileInputChange = (e) => {
    if (e.target.files && e.target.files.length > 0) {
      handleFileSelected(e.target.files[0]);
    }
  };

  const handleFileSelected = async (file) => {
    if (loading || isAnnotating) return;

    if (!selectedPatient) {
      const err = 'Please select a Patient ID from your laboratory records before uploading a VCF file.';
      setErrorDetails({ message: err, code: 'NO_PATIENT_SELECTED' });
      showError(err);
      return;
    }

    const fn = file.name.toLowerCase();
    if (!fn.endsWith('.vcf') && !fn.endsWith('.vcf.gz') && !fn.endsWith('.gz')) {
      const err = 'Unsupported file format. Please upload a standard .vcf or gzip-compressed .vcf.gz file.';
      setErrorDetails({ message: err, code: 'UNSUPPORTED_FORMAT' });
      showError(err);
      return;
    }

    if (file.size > 10 * 1024 * 1024) {
      const err = `File size (${(file.size / (1024 * 1024)).toFixed(1)} MB) exceeds the 10 MB workspace intake limit.`;
      setErrorDetails({ message: err, code: 'FILE_TOO_LARGE' });
      showError(err);
      return;
    }

    if (!isAuth) {
      const authMsg = 'Laboratory authentication required. Please sign in to your LIS account to upload datasets.';
      setErrorDetails({ message: authMsg, code: 'UNAUTHORIZED', isAuthError: true });
      showError(authMsg);
      return;
    }

    setLoading(true);
    setErrorDetails(null);
    setAnnotationsMap({});
    setAnnotationError(null);
    setSavedCaseId(null);
    setSaveCaseError(null);
    setSelectedBatchIndex(0);

    try {
      // Try to read content as text for safe persistence
      try {
        const text = await file.text();
        setVcfContent(text);
      } catch (readErr) {
        setVcfContent('');
      }
      setVcfFilename(file.name);

      const res = await uploadAndValidateVcf(file, { checkReference });
      setValidationResult(res);
      setExpandedRecordKey(null);
      showSuccess(`Successfully parsed ${res.valid_records_count} variant records from ${file.name} for patient ${selectedPatient.full_name}.`);
    } catch (err) {
      if (err.response?.status === 401) {
        const authMsg = 'Laboratory authentication required. Please sign in to your LIS account.';
        setErrorDetails({ message: authMsg, code: 'UNAUTHORIZED', isAuthError: true });
        showError(authMsg);
        return;
      }
      const msg =
        err.response?.data?.detail?.message ||
        err.response?.data?.message ||
        err.message ||
        'Failed to process and validate VCF file.';
      const code = err.response?.data?.detail?.code || 'VALIDATION_ERROR';
      setErrorDetails({ message: msg, code, isAuthError: false });
      showError(msg);
    } finally {
      setLoading(false);
      if (fileInputRef.current) fileInputRef.current.value = '';
    }
  };

  const handleLoadDemoDataset = async () => {
    if (loading || isAnnotating) return;
    if (!isAuth) {
      const authMsg = 'Laboratory authentication required. Please sign in to your LIS account to load datasets.';
      setErrorDetails({ message: authMsg, code: 'UNAUTHORIZED', isAuthError: true });
      showError(authMsg);
      return;
    }

    if (!selectedPatient) {
      const err = 'Please select a Patient ID before loading a demonstration dataset.';
      setErrorDetails({ message: err, code: 'NO_PATIENT_SELECTED' });
      showError(err);
      return;
    }

    // Critical requirement: If selected patient has no matching demo VCF, do not silently substitute another patient's file!
    if (!selectedPatient.default_vcf_name) {
      const err = `Patient ${selectedPatient.full_name} (${selectedPatient.patient_id}) does not have a linked demonstration VCF in the laboratory database. An explicit VCF file upload is required.`;
      setErrorDetails({ message: err, code: 'NO_DEMO_VCF_FOR_PATIENT' });
      showError(err);
      return;
    }

    setLoading(true);
    setErrorDetails(null);
    setAnnotationsMap({});
    setAnnotationError(null);
    setSavedCaseId(null);
    setSaveCaseError(null);
    setSelectedBatchIndex(0);

    try {
      const demoData = await fetchDemoVcf(selectedPatient.default_vcf_name);
      setVcfContent(demoData.content);
      setVcfFilename(demoData.filename || selectedPatient.default_vcf_name);

      const demoBlob = new Blob([demoData.content], { type: 'text/plain' });
      const demoFile = new File([demoBlob], demoData.filename || selectedPatient.default_vcf_name, {
        type: 'text/plain',
      });

      const res = await uploadAndValidateVcf(demoFile, { checkReference: true });
      setValidationResult(res);
      setExpandedRecordKey(null);
      showSuccess(`Loaded linked demonstration panel (${demoData.filename}) for patient ${selectedPatient.full_name}.`);
    } catch (err) {
      if (err.response?.status === 401) {
        const authMsg = 'Laboratory authentication required. Please sign in to your LIS account to load datasets.';
        setErrorDetails({ message: authMsg, code: 'UNAUTHORIZED', isAuthError: true });
        showError(authMsg);
        return;
      }
      const msg =
        err.response?.data?.detail?.message ||
        err.response?.data?.message ||
        `Could not load demonstration dataset '${selectedPatient.default_vcf_name}'.`;
      setErrorDetails({ message: msg, code: 'DEMO_LOAD_ERROR', isAuthError: false });
      showError(msg);
    } finally {
      setLoading(false);
    }
  };

  const handleReset = () => {
    setValidationResult(null);
    setErrorDetails(null);
    setAnnotationsMap({});
    setIsAnnotating(false);
    setAnnotationProgress(null);
    setAnnotationError(null);
    setVcfContent('');
    setVcfFilename('');
    setSavedCaseId(null);
    setIsSavingCase(false);
    setSaveCaseError(null);
    setSelectedPriority('ALL');
    setSelectedBatchIndex(0);
    setSearchQuery('');
    setSelectedType('ALL');
    setSelectedRefStatus('ALL');
    setSelectedFilterStatus('ALL');
    setSelectedSort('DEFAULT');
    setExpandedRecordKey(null);
  };

  // -------------------------------------------------------------------------
  // Annotation & Prioritization Handlers
  // -------------------------------------------------------------------------
  const handleAnnotateBatch = async (batchIdx = 0) => {
    if (isAnnotating || loading) return;
    if (!validationResult || !validationResult.records || validationResult.records.length === 0) {
      showError('No variant records available to annotate.');
      return;
    }

    if (!isAuth) {
      const authMsg = 'Laboratory authentication required. Please sign in to annotate variants.';
      setAnnotationError({ message: authMsg, code: 'UNAUTHORIZED', isAuthError: true });
      showError(authMsg);
      return;
    }

    const safeBatchIdx = Math.max(0, Math.min(batchIdx, totalBatches - 1));
    const start = safeBatchIdx * BATCH_SIZE;
    const end = Math.min(start + BATCH_SIZE, validationResult.records.length);
    const batchRecords = validationResult.records.slice(start, end);

    if (batchRecords.length === 0) return;

    setIsAnnotating(true);
    setAnnotationError(null);
    setAnnotationProgress({
      message: `Querying NCBI ClinVar & Gene APIs for records ${start + 1}–${end} of ${validationResult.records.length}...`,
      current: start + 1,
      total: validationResult.records.length,
    });

    try {
      const payload = batchRecords.map((rec, i) => {
        const globalIdx = start + i;
        return {
          variant_id: rec.variant_id || (rec.id && rec.id !== '.' ? rec.id : `var_${globalIdx + 1}`),
          chrom: String(rec.chrom),
          pos: Number(rec.pos),
          ref: String(rec.ref),
          alt: String(rec.alt),
          id: rec.id || '.',
          qual: rec.qual !== null && rec.qual !== undefined ? Number(rec.qual) : null,
          filter: String(rec.filter || 'PASS'),
          variant_type: String(rec.variant_type || 'UNKNOWN'),
          reference_status: String(rec.ref_genome_status || rec.reference_status || 'UNCHECKED'),
          is_multiallelic: Boolean(rec.is_multiallelic),
          multiallelic_index: rec.multiallelic_index !== undefined ? rec.multiallelic_index : null,
          info: rec.info || {},
          assembly: validationResult.assembly || 'GRCh38',
        };
      });

      const res = await annotateVariants(payload, {
        assembly: validationResult.assembly || 'GRCh38',
      });

      if (res && res.results) {
        setAnnotationsMap((prev) => {
          const next = { ...prev };
          res.results.forEach((item) => {
            const globalIdx = start + item.input_index;
            const originalRecord = validationResult.records[globalIdx];
            if (originalRecord) {
              const key = getRecordKey(originalRecord, globalIdx);
              next[key] = item;
            }
          });
          return next;
        });

        const totalEvaluated = Array.isArray(res.results)
          ? res.results.length
          : (res.total_variants ?? batchRecords.length);
        const hasBreakdown =
          typeof res.annotated_count === 'number' &&
          typeof res.partial_count === 'number';

        const breakdownText = hasBreakdown
          ? ` (${res.annotated_count} complete, ${res.partial_count} partial, ${res.unannotated_count ?? 0} unannotated)`
          : '';

        showSuccess(`Evaluated ${totalEvaluated} variant${totalEvaluated === 1 ? '' : 's'} in batch ${batchIdx + 1}${breakdownText}.`);
      }
    } catch (err) {
      if (err.response?.status === 401) {
        const authMsg = 'Laboratory authentication required. Please sign in to your LIS account.';
        setAnnotationError({ message: authMsg, code: 'UNAUTHORIZED', isAuthError: true });
        showError(authMsg);
      } else if (err.response?.status === 413) {
        const msg = err.response?.data?.detail?.message || 'Variant batch payload exceeds the 2 MB intake limit.';
        setAnnotationError({ message: msg, code: 'PAYLOAD_TOO_LARGE' });
        showError(msg);
      } else {
        const msg =
          err.response?.data?.detail?.message ||
          err.response?.data?.message ||
          err.message ||
          'Failed to annotate variant records.';
        const code = err.response?.data?.detail?.code || 'ANNOTATION_ERROR';
        setAnnotationError({ message: msg, code });
        showError(msg);
      }
    } finally {
      setIsAnnotating(false);
      setAnnotationProgress(null);
    }
  };

  const handleAnnotateAllBatches = async () => {
    if (isAnnotating || loading) return;
    if (!validationResult || !validationResult.records || validationResult.records.length === 0) return;
    if (!isAuth) {
      const authMsg = 'Laboratory authentication required. Please sign in to annotate variants.';
      setAnnotationError({ message: authMsg, code: 'UNAUTHORIZED', isAuthError: true });
      showError(authMsg);
      return;
    }

    setIsAnnotating(true);
    setAnnotationError(null);

    let totalEvaluatedSoFar = 0;
    let totalCompleteSoFar = 0;
    let totalPartialSoFar = 0;
    let totalUnannotatedSoFar = 0;
    let hasBreakdown = false;

    try {
      for (let b = 0; b < totalBatches; b++) {
        const start = b * BATCH_SIZE;
        const end = Math.min(start + BATCH_SIZE, validationResult.records.length);
        const batchRecords = validationResult.records.slice(start, end);

        setAnnotationProgress({
          message: `Evaluating batch ${b + 1} of ${totalBatches} (records ${start + 1}–${end})...`,
          current: start + 1,
          total: validationResult.records.length,
        });

        const payload = batchRecords.map((rec, i) => {
          const globalIdx = start + i;
          return {
            variant_id: rec.variant_id || (rec.id && rec.id !== '.' ? rec.id : `var_${globalIdx + 1}`),
            chrom: String(rec.chrom),
            pos: Number(rec.pos),
            ref: String(rec.ref),
            alt: String(rec.alt),
            id: rec.id || '.',
            qual: rec.qual !== null && rec.qual !== undefined ? Number(rec.qual) : null,
            filter: String(rec.filter || 'PASS'),
            variant_type: String(rec.variant_type || 'UNKNOWN'),
            reference_status: String(rec.ref_genome_status || rec.reference_status || 'UNCHECKED'),
            is_multiallelic: Boolean(rec.is_multiallelic),
            multiallelic_index: rec.multiallelic_index !== undefined ? rec.multiallelic_index : null,
            info: rec.info || {},
            assembly: validationResult.assembly || 'GRCh38',
          };
        });

        const res = await annotateVariants(payload, {
          assembly: validationResult.assembly || 'GRCh38',
        });

        if (res && res.results) {
          const batchEvaluated = Array.isArray(res.results)
            ? res.results.length
            : (res.total_variants ?? batchRecords.length);
          totalEvaluatedSoFar += batchEvaluated;

          if (typeof res.annotated_count === 'number') {
            totalCompleteSoFar += res.annotated_count;
            hasBreakdown = true;
          }
          if (typeof res.partial_count === 'number') {
            totalPartialSoFar += res.partial_count;
            hasBreakdown = true;
          }
          if (typeof res.unannotated_count === 'number') {
            totalUnannotatedSoFar += res.unannotated_count;
          }

          setAnnotationsMap((prev) => {
            const next = { ...prev };
            res.results.forEach((item) => {
              const globalIdx = start + item.input_index;
              const originalRecord = validationResult.records[globalIdx];
              if (originalRecord) {
                const key = getRecordKey(originalRecord, globalIdx);
                next[key] = item;
              }
            });
            return next;
          });
        }
      }

      const breakdownText = hasBreakdown
        ? ` (${totalCompleteSoFar} complete, ${totalPartialSoFar} partial, ${totalUnannotatedSoFar} unannotated)`
        : '';
      showSuccess(`Finished evaluating ${totalEvaluatedSoFar} variants across ${totalBatches} batches${breakdownText}.`);
    } catch (err) {
      // Preserve already completed batch results if a later batch fails
      const msg =
        err.response?.data?.detail?.message ||
        err.response?.data?.message ||
        err.message ||
        'Annotation process halted due to an error.';
      const code = err.response?.data?.detail?.code || 'ANNOTATION_ERROR';
      const preservedMsg = totalEvaluatedSoFar > 0
        ? ` (Preserved ${totalEvaluatedSoFar} evaluated records from completed batches)`
        : '';
      setAnnotationError({ message: `${msg}${preservedMsg}`, code });
      showError(`${msg}${preservedMsg}`);
    } finally {
      setIsAnnotating(false);
      setAnnotationProgress(null);
    }
  };

  // -------------------------------------------------------------------------
  // Filtering & Search
  // -------------------------------------------------------------------------
  const recordsWithIndex = useMemo(() => {
    if (!validationResult || !validationResult.records) return [];
    return validationResult.records.map((r, i) => ({
      ...r,
      _globalIndex: i,
    }));
  }, [validationResult]);

  const filteredRecords = useMemo(() => {
    if (!recordsWithIndex || recordsWithIndex.length === 0) return [];

    const filtered = recordsWithIndex.filter((rec) => {
      const globalIdx = rec._globalIndex;
      const key = getRecordKey(rec, globalIdx);
      const annRes = annotationsMap[key];

      // Search query across genomic and annotated attributes
      if (searchQuery.trim()) {
        const q = searchQuery.toLowerCase().trim();
        const chromWithChr = `chr${rec.chrom}`.toLowerCase();
        const chromMatch = rec.chrom.toLowerCase().includes(q) || chromWithChr.includes(q);
        const posMatch = String(rec.pos).includes(q);
        const locusRaw = `${rec.chrom}:${rec.pos}`.toLowerCase();
        const locusChr = `chr${rec.chrom}:${rec.pos}`.toLowerCase();
        const locusMatch = locusRaw.includes(q) || locusChr.includes(q);
        const idMatch = (rec.id || '').toLowerCase().includes(q);
        const refMatch = rec.ref.toLowerCase().includes(q);
        const altMatch = rec.alt.toLowerCase().includes(q);
        const geneFromInfo = rec.info?.GENE ? String(rec.info.GENE).toLowerCase().includes(q) : false;
        const infoMatch = rec.info ? Object.values(rec.info).some((v) => String(v).toLowerCase().includes(q)) : false;

        // Annotated attributes
        const annGeneSymbol = annRes?.annotation?.gene?.symbol?.toLowerCase()?.includes(q) || false;
        const annGeneName = annRes?.annotation?.gene?.name?.toLowerCase()?.includes(q) || false;
        const annConsequence = annRes?.annotation?.consequence?.molecular_consequence?.toLowerCase()?.includes(q) || false;
        const annHgvs = annRes?.annotation?.consequence?.hgvs?.toLowerCase()?.includes(q) || false;
        const annClinVarSig = annRes?.annotation?.clinvar?.clinical_significance?.toLowerCase()?.includes(q) || false;
        const annPriorityLabel = annRes?.prioritization?.priority_label?.toLowerCase()?.includes(q) || false;

        if (
          !chromMatch &&
          !posMatch &&
          !locusMatch &&
          !idMatch &&
          !refMatch &&
          !altMatch &&
          !geneFromInfo &&
          !infoMatch &&
          !annGeneSymbol &&
          !annGeneName &&
          !annConsequence &&
          !annHgvs &&
          !annClinVarSig &&
          !annPriorityLabel
        ) {
          return false;
        }
      }

      // Variant Type filter
      if (selectedType !== 'ALL') {
        if (selectedType === 'INDEL') {
          if (!['INDEL', 'INSERTION', 'DELETION'].includes(rec.variant_type)) {
            return false;
          }
        } else if (rec.variant_type !== selectedType) {
          return false;
        }
      }

      // Reference Status filter
      const refStatus = rec.ref_genome_status || rec.reference_status;
      if (selectedRefStatus !== 'ALL') {
        if (selectedRefStatus === 'NOT_CHECKED' || selectedRefStatus === 'UNCHECKED') {
          if (refStatus !== 'NOT_CHECKED' && refStatus !== 'UNCHECKED') return false;
        } else if (refStatus !== selectedRefStatus) {
          return false;
        }
      }

      // Quality Filter status (PASS vs non-PASS)
      if (selectedFilterStatus === 'PASS' && rec.filter !== 'PASS') {
        return false;
      }
      if (selectedFilterStatus === 'FAIL' && rec.filter === 'PASS') {
        return false;
      }

      // Priority Category filter
      if (selectedPriority !== 'ALL') {
        const cat = annRes?.prioritization?.priority_category || 'UNANNOTATED';
        if (selectedPriority === 'REVIEW_UNANNOTATED') {
          if (cat !== 'REVIEW_UNANNOTATED' && cat !== 'UNANNOTATED') return false;
        } else if (cat !== selectedPriority) {
          return false;
        }
      }

      return true;
    });

    if (selectedSort === 'POSITION_ASC') {
      return [...filtered].sort((a, b) => Number(a.pos) - Number(b.pos));
    }
    if (selectedSort === 'POSITION_DESC') {
      return [...filtered].sort((a, b) => Number(b.pos) - Number(a.pos));
    }
    if (selectedSort === 'PRIORITY') {
      const prioOrder = { REVIEW_HIGH: 4, REVIEW_STANDARD: 3, REVIEW_UNCERTAIN: 2, REVIEW_UNANNOTATED: 1, UNANNOTATED: 1 };
      return [...filtered].sort((a, b) => {
        const keyA = getRecordKey(a, a._globalIndex);
        const keyB = getRecordKey(b, b._globalIndex);
        const prioA = annotationsMap[keyA]?.prioritization?.priority_category || 'UNANNOTATED';
        const prioB = annotationsMap[keyB]?.prioritization?.priority_category || 'UNANNOTATED';
        return (prioOrder[prioB] || 0) - (prioOrder[prioA] || 0);
      });
    }
    if (selectedSort === 'GENE') {
      return [...filtered].sort((a, b) => {
        const keyA = getRecordKey(a, a._globalIndex);
        const keyB = getRecordKey(b, b._globalIndex);
        const geneA = annotationsMap[keyA]?.annotation?.gene?.symbol || a.info?.GENE || '';
        const geneB = annotationsMap[keyB]?.annotation?.gene?.symbol || b.info?.GENE || '';
        return String(geneA).localeCompare(String(geneB));
      });
    }

    return filtered;
  }, [recordsWithIndex, searchQuery, selectedType, selectedRefStatus, selectedFilterStatus, selectedPriority, selectedSort, annotationsMap]);

  // Statistics calculation
  const stats = useMemo(() => {
    if (!validationResult) return null;
    const isRefAvailable = Boolean(validationResult.reference_genome_available);
    const total = validationResult.records.length;
    const matchedRef = isRefAvailable
      ? validationResult.records.filter((r) => (r.ref_genome_status || r.reference_status) === 'MATCH').length
      : 'N/A';
    const mismatchedRef = isRefAvailable
      ? validationResult.records.filter((r) => (r.ref_genome_status || r.reference_status) === 'MISMATCH').length
      : 'N/A';
    const cnnSuitable = validationResult.records.filter((r) => Boolean(r.cnn_suitable ?? r.is_supported_for_cnn)).length;

    return {
      total,
      snv: validationResult.snv_count,
      indel: validationResult.indel_count,
      matchedRef,
      mismatchedRef,
      cnnSuitable,
      isRefAvailable,
    };
  }, [validationResult]);

  const annotationStats = useMemo(() => {
    const totalEvaluated = Object.keys(annotationsMap).length;
    if (totalEvaluated === 0) return null;

    let high = 0;
    let standard = 0;
    let uncertain = 0;
    let unannotated = 0;
    let completeCount = 0;
    let partialCount = 0;
    let conflictsCount = 0;

    Object.values(annotationsMap).forEach((item) => {
      const cat = item.prioritization?.priority_category;
      if (cat === 'REVIEW_HIGH') high += 1;
      else if (cat === 'REVIEW_STANDARD') standard += 1;
      else if (cat === 'REVIEW_UNCERTAIN') uncertain += 1;
      else unannotated += 1;

      const annStatus = item.annotation?.annotation_status;
      if (annStatus === 'ANNOTATED') completeCount += 1;
      else if (annStatus === 'PARTIAL') partialCount += 1;

      if (item.conflicts && item.conflicts.length > 0) {
        conflictsCount += 1;
      }
    });

    return {
      totalEvaluated,
      completeCount,
      partialCount,
      high,
      standard,
      uncertain,
      unannotated,
      conflictsCount,
    };
  }, [annotationsMap]);

  // -------------------------------------------------------------------------
  // Case Persistence Handler
  // -------------------------------------------------------------------------
  const handleSaveCase = async () => {
    if (isSavingCase) return;
    if (!validationResult) {
      showError('No VCF analysis records available to persist.');
      return;
    }
    if (!selectedPatient) {
      showError('Please select a patient record to associate with this case.');
      return;
    }
    if (!isAuth) {
      showError('Laboratory authentication required to persist cases.');
      return;
    }

    setIsSavingCase(true);
    setSaveCaseError(null);

    try {
      const totalVariants = validationResult.records?.length || 0;
      const annotatedCount = Object.keys(annotationsMap).length;
      const isPartial = annotatedCount > 0 && annotatedCount < totalVariants;
      const analysisStatus = annotatedCount === 0
        ? 'in_progress'
        : isPartial
        ? 'partial'
        : 'completed';

      const results = (validationResult.records || []).map((rec, idx) => {
        const key = getRecordKey(rec, idx);
        const ann = annotationsMap[key];
        return {
          variant_id: rec.variant_id || (rec.id && rec.id !== '.' ? rec.id : `var_${idx + 1}`),
          chrom: String(rec.chrom),
          pos: Number(rec.pos),
          ref: String(rec.ref),
          alt: String(rec.alt),
          id: rec.id || '.',
          filter: String(rec.filter || 'PASS'),
          variant_type: String(rec.variant_type || 'UNKNOWN'),
          reference_status: String(rec.ref_genome_status || rec.reference_status || 'UNCHECKED'),
          annotation: ann?.annotation || null,
          prioritization: ann?.prioritization || null,
          conflicts: ann?.conflicts || [],
          manual_review_flags: ann?.manual_review_flags || (rec.filter !== 'PASS' ? ['QC_FAIL'] : []),
        };
      });

      const highCount = results.filter((r) => r.prioritization?.priority_category === 'REVIEW_HIGH').length;
      const standardCount = results.filter((r) => r.prioritization?.priority_category === 'REVIEW_STANDARD').length;
      const uncertainCount = results.filter((r) => r.prioritization?.priority_category === 'REVIEW_UNCERTAIN').length;

      const summaryCounts = {
        total_variants: totalVariants,
        annotated_variants: annotatedCount,
        snv_count: validationResult.snv_count,
        indel_count: validationResult.indel_count,
        high_priority: highCount,
        standard_priority: standardCount,
        uncertain_priority: uncertainCount,
        conflicts_count: results.filter((r) => r.conflicts && r.conflicts.length > 0).length,
      };

      const manualReviewFlags = [];
      if (highCount > 0) manualReviewFlags.push('HIGH_PRIORITY_VARIANTS_DETECTED');
      if (results.some((r) => r.conflicts && r.conflicts.length > 0)) manualReviewFlags.push('CLINVAR_SUBMITTER_CONFLICTS');
      if (results.some((r) => r.reference_status === 'MISMATCH')) manualReviewFlags.push('REFERENCE_ALLELE_MISMATCH');
      if (isPartial) manualReviewFlags.push('PARTIAL_ANNOTATION_RUN');

      const snapshot = {
        patient_id: selectedPatient.patient_id,
        patient_name: selectedPatient.full_name,
        age: selectedPatient.age,
        gender: selectedPatient.gender,
        clinical_indication: selectedPatient.clinical_indication,
        accession_number: selectedPatient.accession_number,
        symptoms: selectedPatient.symptoms || [],
        summary: `${analysisStatus.toUpperCase()} analysis for ${selectedPatient.full_name} (${selectedPatient.patient_id}): ${totalVariants} variants processed, ${highCount} high priority flags.`,
      };

      const payload = {
        patient_id: selectedPatient.patient_id,
        vcf_filename: vcfFilename || validationResult.filename || 'sample.vcf',
        vcf_content: vcfContent || null,
        reference_assembly: validationResult.assembly || 'GRCh38',
        validation_status: 'VALID',
        analysis_status: analysisStatus,
        is_partial: isPartial,
        total_variants: totalVariants,
        summary_counts: summaryCounts,
        results: results,
        evidence_sources: ['NCBI ClinVar (ClinVar API v2.3)', 'NCBI Gene Database', 'GRCh38.p14 Reference FASTA'],
        manual_review_flags: manualReviewFlags,
        clinical_notes: `Initiated via Laboratory LIS. Indication: ${selectedPatient.clinical_indication || 'Research Discovery'}.`,
        snapshot: snapshot,
        report_version: '2.0.0',
      };

      const savedRes = await saveVcfCase(payload);
      setSavedCaseId(savedRes.case_id);
      showSuccess(`Persistent Case ${savedRes.case_id} saved successfully! Opening report...`);

      // Open saved report in a separate browser tab
      window.open(`/report/${savedRes.case_id}`, '_blank');
    } catch (err) {
      if (err.response?.status === 401) {
        const authMsg = 'Laboratory authentication required. Please sign in to save cases.';
        setSaveCaseError(authMsg);
        showError(authMsg);
        return;
      }
      const msg =
        err.response?.data?.detail?.message ||
        err.response?.data?.detail ||
        err.response?.data?.message ||
        err.message ||
        'Failed to persist case to laboratory database.';
      setSaveCaseError(msg);
      showError(msg);
    } finally {
      setIsSavingCase(false);
    }
  };

  return (
    <AppLayout
      title="Variant Interpretation Workspace"
      subtitle="Standard VCF (4.2/4.3) ingestion, GRCh38 sequence concordance validation, and clinical research triage."
      action={
        validationResult && (
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={handleSaveCase}
              disabled={isSavingCase}
              className="px-4 py-2 text-xs font-bold text-white bg-emerald-700 hover:bg-emerald-600 border border-emerald-600 rounded-xl transition-colors flex items-center gap-2 cursor-pointer shadow-sm disabled:opacity-50"
            >
              {isSavingCase ? (
                <>
                  <RotateCw className="w-3.5 h-3.5 animate-spin" />
                  Saving Case...
                </>
              ) : (
                <>
                  <Save className="w-3.5 h-3.5" />
                  {savedCaseId ? 'Update Saved Case' : 'Save Case & Generate Report'}
                </>
              )}
            </button>
            <button
              type="button"
              onClick={handleReset}
              className="px-3.5 py-2 text-xs font-semibold text-slate-300 hover:text-white bg-slate-800/80 hover:bg-slate-700/80 border border-slate-700/60 rounded-xl transition-colors flex items-center gap-2 cursor-pointer shadow-sm"
            >
              <RefreshCw className="w-3.5 h-3.5" />
              Upload New VCF
            </button>
          </div>
        )
      }
    >
      <div className="space-y-6">
        {/* Research Disclaimer Notice */}
        <div className="bg-emerald-950/30 border border-emerald-800/40 rounded-xl p-3.5 sm:p-4 text-xs sm:text-sm text-emerald-200/90 flex items-start gap-3 shadow-sm">
          <Info className="w-5 h-5 text-emerald-400 shrink-0 mt-0.5" />
          <div className="leading-relaxed space-y-1">
            <span className="font-semibold text-emerald-300">Bioinformatics Research Protocol Notice: </span>
            This workspace parses and cross-validates genomic variant data against the GRCh38 reference assembly and NCBI clinical evidence sources. Prioritization rules are intended exclusively for research discovery and evidence triage, and do not constitute clinical variant classifications or medical diagnoses.
          </div>
        </div>

        {/* Laboratory Authentication Required Notice */}
        {!isAuth && (
          <div className="bg-amber-950/40 border border-amber-800/50 rounded-xl p-4 text-xs text-amber-200/90 flex flex-col sm:flex-row sm:items-center justify-between gap-3 shadow-sm">
            <div className="flex items-start sm:items-center gap-2.5">
              <ShieldAlert className="w-5 h-5 text-amber-400 shrink-0 mt-0.5 sm:mt-0" />
              <div>
                <span className="font-bold text-amber-300">Laboratory Authentication Required: </span>
                <span>Sign in to your LIS account to intake custom VCFs, annotate records, or load clinical demonstration panels.</span>
              </div>
            </div>
            <Link
              to="/login?redirect=/variants"
              className="px-3.5 py-1.5 bg-emerald-600 hover:bg-emerald-500 text-white font-semibold rounded-lg text-xs shrink-0 transition-colors flex items-center gap-1.5 shadow-sm self-start sm:self-auto cursor-pointer"
            >
              Sign In to LIS <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </div>
        )}

        {/* Workflow Progress Stages */}
        <div className="bg-white border border-stone-200/90 rounded-2xl p-4 shadow-sm">
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
            <div className={`flex items-center gap-2.5 p-2 rounded-xl transition-colors ${selectedPatient ? 'bg-emerald-50 text-emerald-900 border border-emerald-200' : 'bg-stone-50 text-slate-700 border border-stone-200'}`}>
              <div className={`w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold ${selectedPatient ? 'bg-emerald-600 text-white' : 'bg-stone-300 text-slate-700'}`}>
                {selectedPatient ? <Check className="w-3.5 h-3.5" /> : '1'}
              </div>
              <div className="min-w-0">
                <span className="text-[10px] uppercase font-bold tracking-wider block opacity-70">Step 1</span>
                <span className="text-xs font-bold truncate block">
                  {selectedPatient ? selectedPatient.patient_id : 'Select Patient'}
                </span>
              </div>
            </div>

            <div className={`flex items-center gap-2.5 p-2 rounded-xl transition-colors ${validationResult ? 'bg-emerald-50 text-emerald-900 border border-emerald-200' : selectedPatient ? 'bg-amber-50 text-amber-900 border border-amber-200' : 'bg-stone-50 text-slate-500 border border-stone-200'}`}>
              <div className={`w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold ${validationResult ? 'bg-emerald-600 text-white' : selectedPatient ? 'bg-amber-500 text-white' : 'bg-stone-300 text-slate-700'}`}>
                {validationResult ? <Check className="w-3.5 h-3.5" /> : '2'}
              </div>
              <div className="min-w-0">
                <span className="text-[10px] uppercase font-bold tracking-wider block opacity-70">Step 2</span>
                <span className="text-xs font-bold truncate block">
                  {validationResult ? `${validationResult.valid_records_count} Records` : 'VCF Intake'}
                </span>
              </div>
            </div>

            <div className={`flex items-center gap-2.5 p-2 rounded-xl transition-colors ${hasAnyAnnotations ? 'bg-emerald-50 text-emerald-900 border border-emerald-200' : validationResult ? 'bg-amber-50 text-amber-900 border border-amber-200' : 'bg-stone-50 text-slate-500 border border-stone-200'}`}>
              <div className={`w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold ${hasAnyAnnotations ? 'bg-emerald-600 text-white' : validationResult ? 'bg-amber-500 text-white' : 'bg-stone-300 text-slate-700'}`}>
                {hasAnyAnnotations ? <Check className="w-3.5 h-3.5" /> : '3'}
              </div>
              <div className="min-w-0">
                <span className="text-[10px] uppercase font-bold tracking-wider block opacity-70">Step 3</span>
                <span className="text-xs font-bold truncate block">
                  {hasAnyAnnotations ? `${Object.keys(annotationsMap).length} Prioritized` : 'Prioritize (R1-R10)'}
                </span>
              </div>
            </div>

            <div className={`flex items-center gap-2.5 p-2 rounded-xl transition-colors ${savedCaseId ? 'bg-emerald-50 text-emerald-900 border border-emerald-200' : hasAnyAnnotations ? 'bg-sky-50 text-sky-900 border border-sky-200' : 'bg-stone-50 text-slate-500 border border-stone-200'}`}>
              <div className={`w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold ${savedCaseId ? 'bg-emerald-600 text-white' : hasAnyAnnotations ? 'bg-sky-600 text-white' : 'bg-stone-300 text-slate-700'}`}>
                {savedCaseId ? <Check className="w-3.5 h-3.5" /> : '4'}
              </div>
              <div className="min-w-0">
                <span className="text-[10px] uppercase font-bold tracking-wider block opacity-70">Step 4</span>
                <span className="text-xs font-bold truncate block">
                  {savedCaseId ? savedCaseId : 'Persist & Report'}
                </span>
              </div>
            </div>
          </div>
        </div>

        {/* Step 1: Patient Selection Card */}
        <div className="bg-white text-slate-800 rounded-2xl border border-stone-200/90 shadow-sm p-6 space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-stone-100 pb-4">
            <div>
              <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
                <User className="w-5 h-5 text-emerald-700" />
                Step 1: Patient Identification & Clinical Context
              </h2>
              <p className="text-xs text-slate-600 mt-0.5">
                Select an existing patient from your laboratory database to link with this analysis session.
              </p>
            </div>
            {selectedPatient && (
              <button
                type="button"
                onClick={() => {
                  setSelectedPatient(null);
                  setSelectedPatientId('');
                  handleReset();
                }}
                className="text-xs font-semibold text-slate-600 hover:text-slate-900 bg-stone-100 hover:bg-stone-200 px-3 py-1.5 rounded-lg transition-colors cursor-pointer self-start sm:self-auto"
              >
                Change Patient
              </button>
            )}
          </div>

          {!selectedPatient ? (
            <div className="space-y-3">
              <label className="text-xs font-semibold text-slate-700 block">
                Select Laboratory Patient:
              </label>
              <div className="flex flex-col sm:flex-row gap-3">
                <select
                  value={selectedPatientId}
                  onChange={(e) => handleSelectPatient(e.target.value)}
                  disabled={loadingPatients || patients.length === 0}
                  className="flex-1 bg-stone-50 border border-stone-300 rounded-xl px-3.5 py-2.5 text-xs sm:text-sm font-medium text-slate-800 focus:outline-none focus:ring-2 focus:ring-emerald-600 focus:bg-white cursor-pointer"
                >
                  <option value="">-- Choose a patient from your laboratory ({patients.length} records available) --</option>
                  {patients.map((p) => (
                    <option key={p.patient_id} value={p.patient_id}>
                      {p.patient_id} — {p.full_name} ({p.clinical_indication || 'Research Discovery'}) [Acc: {p.accession_number}]
                    </option>
                  ))}
                </select>
                <Link
                  to="/patients"
                  className="px-4 py-2.5 text-xs font-semibold text-emerald-800 bg-emerald-50 hover:bg-emerald-100 border border-emerald-300 rounded-xl transition-colors flex items-center justify-center gap-1.5 shrink-0"
                >
                  Browse Directory <ArrowRight className="w-3.5 h-3.5" />
                </Link>
              </div>
              <p className="text-[11px] text-slate-500">
                To guarantee diagnostic audit integrity, manual entry of arbitrary patient names is prohibited. All cases link directly to verified laboratory patient IDs.
              </p>
            </div>
          ) : (
            <div className="bg-stone-50/80 border border-stone-200 rounded-xl p-4 grid grid-cols-2 sm:grid-cols-4 gap-4">
              <div>
                <span className="text-[10px] font-bold text-slate-500 uppercase tracking-wider block">Patient ID</span>
                <span className="text-sm font-bold text-emerald-800 font-mono mt-0.5 block whitespace-nowrap max-sm:whitespace-normal max-sm:break-all">{selectedPatient.patient_id}</span>
                <span className="text-[11px] text-slate-600 mt-0.5 block">{selectedPatient.full_name}</span>
              </div>
              <div>
                <span className="text-[10px] font-bold text-slate-500 uppercase tracking-wider block">Demographics</span>
                <span className="text-sm font-semibold text-slate-800 mt-0.5 block">
                  {selectedPatient.age ? `${selectedPatient.age} yrs` : 'Age: Not recorded'}, {selectedPatient.gender || 'Not recorded'}
                </span>
                <span className="text-[11px] text-slate-500 font-mono mt-0.5 block">Acc: {selectedPatient.accession_number}</span>
              </div>
              <div className="col-span-2 sm:col-span-2">
                <span className="text-[10px] font-bold text-slate-500 uppercase tracking-wider block">Clinical Indication</span>
                <span className="text-xs font-semibold text-slate-900 mt-0.5 block leading-relaxed">
                  {selectedPatient.clinical_indication || 'Research Discovery / Undefined'}
                </span>
                {selectedPatient.default_vcf_name ? (
                  <span className="inline-flex items-center gap-1 text-[10px] text-emerald-700 bg-emerald-100/70 border border-emerald-200 px-2 py-0.5 rounded mt-1">
                    <Sparkles className="w-3 h-3 text-emerald-600" />
                    Verified demo panel available: {selectedPatient.default_vcf_name}
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1 text-[10px] text-amber-700 bg-amber-100/70 border border-amber-200 px-2 py-0.5 rounded mt-1">
                    <Info className="w-3 h-3 text-amber-600" />
                    No synthetic demo panel linked — explicit file upload required
                  </span>
                )}
              </div>
            </div>
          )}
        </div>

        {/* Persistent Case Success Banner */}
        {savedCaseId && (
          <div className="bg-emerald-900 text-white rounded-2xl p-5 shadow-lg border border-emerald-700 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div className="flex items-start sm:items-center gap-3.5">
              <div className="w-10 h-10 rounded-xl bg-emerald-800 border border-emerald-600 flex items-center justify-center shrink-0">
                <CheckCircle2 className="w-6 h-6 text-emerald-300" />
              </div>
              <div className="space-y-0.5">
                <div className="flex items-center gap-2">
                  <span className="text-xs uppercase font-bold tracking-wider text-emerald-300">Analysis Case Persisted</span>
                  <span className="px-2 py-0.5 bg-emerald-800 text-emerald-200 rounded text-xs font-mono font-bold">
                    {savedCaseId}
                  </span>
                </div>
                <p className="text-xs text-emerald-100">
                  Case record and snapshot permanently saved in laboratory database for patient {selectedPatient?.full_name} ({selectedPatient?.patient_id}).
                </p>
              </div>
            </div>

            <div className="flex items-center gap-2.5 shrink-0">
              <button
                type="button"
                onClick={() => window.open(`/report/${savedCaseId}`, '_blank')}
                className="px-4 py-2 bg-white text-emerald-950 hover:bg-emerald-50 font-bold text-xs rounded-xl shadow transition-colors flex items-center gap-2 cursor-pointer"
              >
                <FileText className="w-4 h-4 text-emerald-800" />
                Open Report (New Tab)
                <ExternalLink className="w-3.5 h-3.5 opacity-60" />
              </button>
              <Link
                to="/cases"
                className="px-3.5 py-2 bg-emerald-800 hover:bg-emerald-700 text-white text-xs font-semibold rounded-xl border border-emerald-600 transition-colors flex items-center gap-1.5"
              >
                Case History
              </Link>
            </div>
          </div>
        )}

        {/* Persistence Error Alert */}
        {saveCaseError && (
          <div className="bg-rose-50 border border-rose-300 rounded-2xl p-4 text-rose-900 text-xs flex items-start gap-3 shadow-sm">
            <XCircle className="w-5 h-5 text-rose-600 shrink-0 mt-0.5" />
            <div className="space-y-1">
              <span className="font-bold">Failed to Save Case to Database</span>
              <p className="text-rose-700 leading-relaxed font-mono">{saveCaseError}</p>
            </div>
          </div>
        )}

        {/* Upload & Intake Area */}
        {!validationResult && (
          <div className="bg-white text-slate-800 rounded-2xl border border-stone-200/90 shadow-sm p-6 sm:p-8 space-y-6">
            <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-stone-200 pb-5">
              <div>
                <h2 className="text-lg font-bold text-slate-900 tracking-tight flex items-center gap-2">
                  <FileCheck className="w-5 h-5 text-emerald-700" />
                  Step 2: Variant Call Format (VCF) Data Intake
                </h2>
                <p className="text-xs sm:text-sm text-slate-600 mt-1">
                  Upload raw or gzipped variant calls (.vcf, .vcf.gz) from your laboratory pipeline for automated validation.
                </p>
              </div>

              {/* Reference Check Option Toggle */}
              <div className="flex items-center gap-3 bg-stone-50 border border-stone-200 rounded-xl px-4 py-2.5 shrink-0">
                <label className="text-xs font-semibold text-slate-700 cursor-pointer flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={checkReference}
                    onChange={(e) => setCheckReference(e.target.checked)}
                    className="w-4 h-4 text-emerald-700 border-stone-300 rounded focus:ring-emerald-600"
                  />
                  <span>GRCh38 Reference Check</span>
                </label>
                <span className="text-[11px] text-emerald-800 font-mono bg-emerald-100/80 px-2 py-0.5 rounded-md font-medium">
                  NCBI GRCh38.p14
                </span>
              </div>
            </div>

            {/* Drag & Drop Box */}
            <div
              onDragOver={handleDragOver}
              onDragLeave={handleDragLeave}
              onDrop={handleDrop}
              onClick={() => {
                if (!selectedPatient) {
                  showError('Please select a patient in Step 1 before uploading files.');
                  return;
                }
                fileInputRef.current?.click();
              }}
              className={`border-2 border-dashed rounded-xl p-8 sm:p-12 text-center transition-all cursor-pointer flex flex-col items-center justify-center gap-4 ${
                !selectedPatient
                  ? 'border-stone-200 bg-stone-50/40 opacity-75 cursor-not-allowed'
                  : isDragging
                  ? 'border-emerald-600 bg-emerald-50/60 scale-[1.005]'
                  : 'border-stone-300 hover:border-emerald-700 bg-stone-50/60 hover:bg-stone-50'
              }`}
            >
              <input
                ref={fileInputRef}
                type="file"
                accept=".vcf,.gz"
                onChange={handleFileInputChange}
                disabled={!selectedPatient}
                className="hidden"
              />

              <div className="w-14 h-14 rounded-2xl bg-emerald-100/70 border border-emerald-200 flex items-center justify-center text-emerald-800 shadow-sm">
                <UploadCloud className="w-7 h-7" />
              </div>

              <div className="space-y-1">
                {selectedPatient ? (
                  <>
                    <p className="text-sm sm:text-base font-semibold text-slate-900">
                      Drag and drop VCF file for <span className="text-emerald-700 font-bold">{selectedPatient.full_name}</span>, or{' '}
                      <span className="text-emerald-700 hover:text-emerald-800 underline underline-offset-2">browse files</span>
                    </p>
                    <p className="text-xs text-slate-500">
                      Standard format support: VCF 4.2 / 4.3 plain text (.vcf) or gzip compressed (.vcf.gz)
                    </p>
                  </>
                ) : (
                  <>
                    <p className="text-sm sm:text-base font-semibold text-slate-600">
                      Please select a Patient record in Step 1 above to enable VCF intake.
                    </p>
                    <p className="text-xs text-slate-400">
                      All genomic analysis records are linked to verified laboratory patient IDs.
                    </p>
                  </>
                )}
              </div>

              {/* Intake Constraints Badges */}
              <div className="flex flex-wrap items-center justify-center gap-2 pt-2">
                <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-medium bg-stone-200/70 text-slate-700 border border-stone-300/80">
                  <Database className="w-3.5 h-3.5 text-slate-500" />
                  Max file size: 10 MB
                </span>
                <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-medium bg-stone-200/70 text-slate-700 border border-stone-300/80">
                  <Sliders className="w-3.5 h-3.5 text-slate-500" />
                  Max records: 1,000 variants
                </span>
                <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-medium bg-stone-200/70 text-slate-700 border border-stone-300/80">
                  <Dna className="w-3.5 h-3.5 text-slate-500" />
                  Assembly: GRCh38
                </span>
              </div>
            </div>

            {/* Demonstration Dataset Section */}
            <div className="flex flex-col sm:flex-row items-center justify-between gap-3 pt-2 text-xs text-slate-600 bg-stone-100/70 p-4 rounded-xl border border-stone-200">
              <div className="flex items-center gap-2">
                <Sparkles className="w-4 h-4 text-emerald-700 shrink-0" />
                {selectedPatient ? (
                  selectedPatient.default_vcf_name ? (
                    <span>
                      Demonstration Panel: Load verified panel{' '}
                      <span className="font-mono font-semibold text-slate-800">{selectedPatient.default_vcf_name}</span> for {selectedPatient.full_name}.
                    </span>
                  ) : (
                    <span className="text-amber-800 font-medium">
                      No demonstration VCF is pre-linked for patient {selectedPatient.full_name} ({selectedPatient.patient_id}). Please upload an explicit VCF file above.
                    </span>
                  )
                ) : (
                  <span>Select a patient above to check demonstration datasets or upload custom VCFs.</span>
                )}
              </div>

              {selectedPatient && selectedPatient.default_vcf_name && (
                <button
                  type="button"
                  onClick={handleLoadDemoDataset}
                  disabled={loading}
                  className="px-4 py-2 text-xs font-semibold text-emerald-800 bg-emerald-100/90 hover:bg-emerald-200/80 border border-emerald-300 rounded-lg transition-colors cursor-pointer shrink-0 disabled:opacity-50"
                >
                  {loading ? 'Validating Demo...' : `Load ${selectedPatient.default_vcf_name}`}
                </button>
              )}
            </div>
          </div>
        )}

        {/* Loading Progress State for Ingestion */}
        {loading && (
          <div className="bg-white text-slate-900 rounded-2xl border border-stone-200 p-8 shadow-sm flex flex-col items-center justify-center gap-4 text-center">
            <div className="w-10 h-10 border-3 border-emerald-700 border-t-transparent rounded-full animate-spin" />
            <div className="space-y-1">
              <h3 className="text-base font-bold text-slate-900">Ingesting and Validating Genomic Records</h3>
              <p className="text-xs text-slate-600 max-w-md">
                Enforcing file limits, checking VCF 4.2/4.3 syntax, splitting multiallelic sites, and cross-referencing reference alleles against the GRCh38 assembly...
              </p>
            </div>
          </div>
        )}

        {/* Ingestion Error Alert Display */}
        {errorDetails && (
          <div className="bg-rose-50 border border-rose-300 rounded-2xl p-5 text-rose-900 shadow-sm space-y-3">
            <div className="flex items-start gap-3">
              <XCircle className="w-5 h-5 text-rose-600 shrink-0 mt-0.5" />
              <div className="flex-1 space-y-1">
                <div className="flex items-center gap-2">
                  <h3 className="text-sm font-bold text-rose-900">VCF Ingestion Error</h3>
                  <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-rose-200 text-rose-800 font-semibold">
                    {errorDetails.code}
                  </span>
                </div>
                <p className="text-xs text-rose-700 leading-relaxed font-mono whitespace-pre-wrap">
                  {errorDetails.message}
                </p>
                {errorDetails.isAuthError && (
                  <div className="pt-2">
                    <Link
                      to="/login?redirect=/variants"
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-rose-700 hover:bg-rose-800 text-white text-xs font-semibold rounded-lg shadow-sm transition-colors cursor-pointer"
                    >
                      Sign In to Laboratory LIS <ArrowRight className="w-3.5 h-3.5" />
                    </Link>
                  </div>
                )}
              </div>
            </div>
          </div>
        )}

        {/* Results Workspace View */}
        {validationResult && (
          <div className="space-y-6">
            {/* Header Summary Cards */}
            <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
              <div className="bg-white border border-stone-200/90 rounded-xl p-3.5 shadow-sm">
                <span className="text-[11px] font-bold text-slate-500 uppercase tracking-wider block">Total Variants</span>
                <span className="text-2xl font-black text-slate-900 mt-1 block">
                  {stats?.total ?? validationResult.valid_records_count}
                </span>
                <span className="text-[10px] text-slate-500 truncate block mt-0.5">{validationResult.filename}</span>
              </div>

              <div className="bg-white border border-stone-200/90 rounded-xl p-3.5 shadow-sm">
                <span className="text-[11px] font-bold text-slate-500 uppercase tracking-wider block">Single Nucleotide</span>
                <span className="text-2xl font-black text-emerald-700 mt-1 block">{validationResult.snv_count}</span>
                <span className="text-[10px] text-slate-500 block mt-0.5">SNVs parsed</span>
              </div>

              <div className="bg-white border border-stone-200/90 rounded-xl p-3.5 shadow-sm">
                <span className="text-[11px] font-bold text-slate-500 uppercase tracking-wider block">Indels & Complex</span>
                <span className="text-2xl font-black text-slate-700 mt-1 block">{validationResult.indel_count}</span>
                <span className="text-[10px] text-slate-500 block mt-0.5">Insertions / Deletions</span>
              </div>

              <div className="bg-white border border-stone-200/90 rounded-xl p-3.5 shadow-sm">
                <span className="text-[11px] font-bold text-slate-500 uppercase tracking-wider block">GRCh38 Matched</span>
                <span className="text-2xl font-black text-emerald-800 mt-1 block">{stats?.matchedRef}</span>
                <span className="text-[10px] text-emerald-700 block mt-0.5">
                  {stats?.isRefAvailable ? 'Ref alleles match' : 'FASTA unavailable'}
                </span>
              </div>

              <div className="bg-white border border-stone-200/90 rounded-xl p-3.5 shadow-sm">
                <span className="text-[11px] font-bold text-slate-500 uppercase tracking-wider block">Ref Mismatches</span>
                <span className={`text-2xl font-black mt-1 block ${typeof stats?.mismatchedRef === 'number' && stats.mismatchedRef > 0 ? 'text-amber-600' : 'text-slate-500'}`}>
                  {stats?.mismatchedRef}
                </span>
                <span className="text-[10px] text-slate-500 block mt-0.5">
                  {stats?.isRefAvailable ? 'Possible assembly shift' : 'FASTA unavailable'}
                </span>
              </div>

              <div className="bg-white border border-stone-200/90 rounded-xl p-3.5 shadow-sm">
                <span className="text-[11px] font-bold text-slate-500 uppercase tracking-wider block">CNN 201-bp Window</span>
                <span className="text-2xl font-black text-emerald-700 mt-1 block">{stats?.cnnSuitable}</span>
                <span className="text-[10px] text-slate-500 block mt-0.5">Candidate SNVs</span>
              </div>
            </div>

            {/* Warnings list if any */}
            {validationResult.warnings && validationResult.warnings.length > 0 && (
              <div className="bg-amber-50 border border-amber-200 rounded-xl p-4 text-amber-900 text-xs space-y-1">
                <div className="font-bold flex items-center gap-1.5 text-amber-950">
                  <AlertTriangle className="w-4 h-4 text-amber-600" />
                  Parser Warnings ({validationResult.warnings.length})
                </div>
                <ul className="list-disc list-inside space-y-0.5 text-amber-800 pl-1">
                  {validationResult.warnings.map((w, idx) => (
                    <li key={idx} className="font-mono text-[11px]">{w}</li>
                  ))}
                </ul>
              </div>
            )}

            {/* Evidence Annotation & Prioritization Action Card */}
            <div className="bg-white text-slate-900 rounded-2xl border border-stone-200/90 shadow-sm p-5 sm:p-6 space-y-4">
              <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 border-b border-stone-100 pb-4">
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
                      <Award className="w-5 h-5 text-emerald-700" />
                      Evidence Annotation & Deterministic Prioritization
                    </h3>
                    <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-emerald-100 text-emerald-800 font-semibold">
                      API v2.3 Active
                    </span>
                  </div>
                  <p className="text-xs text-slate-600 max-w-2xl leading-relaxed">
                    Cross-reference parsed variant records against NCBI ClinVar, NCBI Gene, and curated datasets with deterministic rule-based prioritization (R1–R10).
                    Strict 100-variant / 2 MB batch limits are safeguarded.
                  </p>
                </div>

                {/* Action Buttons & Batch Controls */}
                <div className="flex flex-wrap items-center gap-2.5 shrink-0">
                  {totalBatches > 1 ? (
                    <div className="flex flex-wrap items-center gap-2">
                      {/* Batch Selector Dropdown */}
                      <div className="flex items-center gap-1.5 bg-stone-50 border border-stone-200 rounded-xl px-2.5 py-1.5 text-xs">
                        <span className="text-slate-500 font-medium">Batch:</span>
                        <select
                          value={Math.min(selectedBatchIndex, Math.max(0, totalBatches - 1))}
                          onChange={(e) => setSelectedBatchIndex(Number(e.target.value))}
                          disabled={isAnnotating}
                          className="bg-transparent font-semibold text-slate-800 focus:outline-none cursor-pointer"
                        >
                          {Array.from({ length: totalBatches }).map((_, bIdx) => (
                            <option key={bIdx} value={bIdx}>
                              Batch {bIdx + 1} ({bIdx * BATCH_SIZE + 1}–{Math.min((bIdx + 1) * BATCH_SIZE, totalRecordCount)})
                            </option>
                          ))}
                        </select>
                      </div>

                      <button
                        type="button"
                        onClick={() => handleAnnotateBatch(selectedBatchIndex)}
                        disabled={isAnnotating}
                        className="px-4 py-2 bg-emerald-700 hover:bg-emerald-800 text-white font-semibold text-xs rounded-xl shadow-sm transition-colors flex items-center gap-2 cursor-pointer disabled:opacity-50"
                      >
                        {isAnnotating ? (
                          <>
                            <RotateCw className="w-3.5 h-3.5 animate-spin" />
                            Annotating...
                          </>
                        ) : (
                          <>
                            <Play className="w-3.5 h-3.5 fill-white" />
                            Annotate Batch {selectedBatchIndex + 1}
                          </>
                        )}
                      </button>

                      <button
                        type="button"
                        onClick={handleAnnotateAllBatches}
                        disabled={isAnnotating}
                        className="px-3.5 py-2 bg-stone-100 hover:bg-stone-200 text-slate-800 font-semibold text-xs border border-stone-300 rounded-xl transition-colors flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
                      >
                        Annotate All ({totalRecordCount})
                      </button>

                      <button
                        type="button"
                        onClick={handleSaveCase}
                        disabled={isSavingCase || isAnnotating}
                        className="px-3.5 py-2 bg-emerald-800 hover:bg-emerald-900 text-white font-semibold text-xs rounded-xl shadow-sm transition-colors flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
                      >
                        <Save className="w-3.5 h-3.5" />
                        {savedCaseId ? 'Update Case' : 'Save & Report'}
                      </button>
                    </div>
                  ) : (
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        onClick={() => handleAnnotateBatch(0)}
                        disabled={isAnnotating}
                        className="px-5 py-2.5 bg-emerald-700 hover:bg-emerald-800 text-white font-semibold text-xs sm:text-sm rounded-xl shadow-sm transition-colors flex items-center gap-2 cursor-pointer disabled:opacity-50"
                      >
                        {isAnnotating ? (
                          <>
                            <RotateCw className="w-4 h-4 animate-spin" />
                            Annotating & Prioritizing...
                          </>
                        ) : (
                          <>
                            <Play className="w-4 h-4 fill-white" />
                            {hasAnyAnnotations ? 'Re-Annotate & Prioritize' : `Annotate & Prioritize (${totalRecordCount} Variants)`}
                          </>
                        )}
                      </button>

                      <button
                        type="button"
                        onClick={handleSaveCase}
                        disabled={isSavingCase || isAnnotating}
                        className="px-4 py-2.5 bg-emerald-800 hover:bg-emerald-900 text-white font-semibold text-xs sm:text-sm rounded-xl shadow-sm transition-colors flex items-center gap-2 cursor-pointer disabled:opacity-50"
                      >
                        <Save className="w-4 h-4" />
                        {savedCaseId ? 'Update Case' : 'Save & Report'}
                      </button>
                    </div>
                  )}
                </div>
              </div>

              {/* Progress Bar during Annotation */}
              {isAnnotating && annotationProgress && (
                <div className="bg-emerald-50 border border-emerald-200 rounded-xl p-3.5 flex items-center gap-3 text-xs text-emerald-900 animate-pulse">
                  <RotateCw className="w-4 h-4 text-emerald-700 animate-spin shrink-0" />
                  <span className="font-semibold">{annotationProgress.message}</span>
                </div>
              )}

              {/* Annotation Error Alert if any */}
              {annotationError && (
                <div className="bg-rose-50 border border-rose-300 rounded-xl p-4 text-rose-900 text-xs flex items-start gap-2.5">
                  <XCircle className="w-4 h-4 text-rose-600 shrink-0 mt-0.5" />
                  <div className="space-y-1">
                    <div className="font-bold flex items-center gap-2">
                      <span>Annotation Request Error</span>
                      {annotationError.code && (
                        <span className="font-mono text-[10px] bg-rose-200 text-rose-800 px-1.5 py-0.5 rounded font-semibold">
                          {annotationError.code}
                        </span>
                      )}
                    </div>
                    <p className="text-rose-700 leading-relaxed font-mono">{annotationError.message}</p>
                    {annotationError.isAuthError && (
                      <Link
                        to="/login?redirect=/variants"
                        className="inline-flex items-center gap-1 mt-1 text-emerald-700 font-bold hover:underline"
                      >
                        Sign in to LIS <ArrowRight className="w-3 h-3" />
                      </Link>
                    )}
                  </div>
                </div>
              )}

              {/* Annotation Metrics Summary (When results exist) */}
              {annotationStats && (
                <div className="grid grid-cols-2 sm:grid-cols-5 gap-2.5 pt-1">
                  <div className="bg-stone-50 border border-stone-200 rounded-lg p-2.5 text-center">
                    <span className="text-[10px] uppercase font-bold text-slate-500 block">Evaluated</span>
                    <span className="text-lg font-black text-slate-900">{annotationStats.totalEvaluated}</span>
                    <span className="text-[10px] text-slate-500 block">
                      {annotationStats.completeCount} complete, {annotationStats.partialCount} partial
                    </span>
                  </div>

                  <div className="bg-rose-50/70 border border-rose-200 rounded-lg p-2.5 text-center">
                    <span className="text-[10px] uppercase font-bold text-rose-700 block">High Priority</span>
                    <span className="text-lg font-black text-rose-900">{annotationStats.high}</span>
                    <span className="text-[10px] text-rose-600 block">Pathogenic triage</span>
                  </div>

                  <div className="bg-sky-50/70 border border-sky-200 rounded-lg p-2.5 text-center">
                    <span className="text-[10px] uppercase font-bold text-sky-700 block">Standard</span>
                    <span className="text-lg font-black text-sky-900">{annotationStats.standard}</span>
                    <span className="text-[10px] text-sky-600 block">Benign / benign-like</span>
                  </div>

                  <div className="bg-amber-50/70 border border-amber-200 rounded-lg p-2.5 text-center">
                    <span className="text-[10px] uppercase font-bold text-amber-700 block">Uncertain</span>
                    <span className="text-lg font-black text-amber-900">{annotationStats.uncertain}</span>
                    <span className="text-[10px] text-amber-600 block">VUS / Low-qual / Alt</span>
                  </div>

                  <div className="bg-stone-50 border border-stone-200 rounded-lg p-2.5 text-center">
                    <span className="text-[10px] uppercase font-bold text-slate-500 block">Conflicts Flagged</span>
                    <span className={`text-lg font-black ${annotationStats.conflictsCount > 0 ? 'text-amber-700' : 'text-slate-700'}`}>
                      {annotationStats.conflictsCount}
                    </span>
                    <span className="text-[10px] text-slate-500 block">Submitter conflicts</span>
                  </div>
                </div>
              )}
            </div>

            {/* Filter and Search Bar */}
            <div className="bg-white text-slate-900 rounded-2xl border border-stone-200/90 shadow-sm p-4 space-y-4">
              <div className="flex flex-col md:flex-row items-stretch md:items-center justify-between gap-3">
                {/* Search query input */}
                <div className="relative flex-1">
                  <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                  <input
                    type="text"
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    placeholder="Search by Chromosome, Position, Gene (e.g. BRCA1, CFTR), ID (rsID), or Consequence..."
                    className="w-full pl-10 pr-4 py-2 text-xs sm:text-sm bg-stone-50 border border-stone-200 rounded-xl text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-emerald-600 focus:bg-white"
                  />
                  {searchQuery && (
                    <button
                      onClick={() => setSearchQuery('')}
                      className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600 text-xs font-semibold"
                    >
                      Clear
                    </button>
                  )}
                </div>

                {/* Filters */}
                <div className="flex flex-wrap items-center gap-2 text-xs">
                  {/* Priority Category Filter */}
                  <div className="flex items-center gap-1.5 bg-stone-50 border border-stone-200 rounded-xl px-2.5 py-1.5">
                    <span className="text-slate-500 font-medium">Priority:</span>
                    <select
                      value={selectedPriority}
                      onChange={(e) => setSelectedPriority(e.target.value)}
                      className="bg-transparent font-semibold text-slate-800 focus:outline-none cursor-pointer"
                    >
                      <option value="ALL">All Priorities</option>
                      <option value="REVIEW_HIGH">High Review</option>
                      <option value="REVIEW_STANDARD">Standard Review</option>
                      <option value="REVIEW_UNCERTAIN">Uncertain Review</option>
                      <option value="REVIEW_UNANNOTATED">Unannotated</option>
                    </select>
                  </div>

                  {/* Type Filter */}
                  <div className="flex items-center gap-1.5 bg-stone-50 border border-stone-200 rounded-xl px-2.5 py-1.5">
                    <span className="text-slate-500 font-medium">Type:</span>
                    <select
                      value={selectedType}
                      onChange={(e) => setSelectedType(e.target.value)}
                      className="bg-transparent font-semibold text-slate-800 focus:outline-none cursor-pointer"
                    >
                      <option value="ALL">All Types</option>
                      <option value="SNV">SNV</option>
                      <option value="INSERTION">Insertion</option>
                      <option value="DELETION">Deletion</option>
                      <option value="INDEL">Indel</option>
                      <option value="COMPLEX">Complex</option>
                    </select>
                  </div>

                  {/* Reference Status Filter */}
                  <div className="flex items-center gap-1.5 bg-stone-50 border border-stone-200 rounded-xl px-2.5 py-1.5">
                    <span className="text-slate-500 font-medium">Ref Check:</span>
                    <select
                      value={selectedRefStatus}
                      onChange={(e) => setSelectedRefStatus(e.target.value)}
                      className="bg-transparent font-semibold text-slate-800 focus:outline-none cursor-pointer"
                    >
                      <option value="ALL">All Ref</option>
                      <option value="MATCH">Matched</option>
                      <option value="MISMATCH">Mismatch</option>
                      <option value="NOT_CHECKED">Unchecked</option>
                      <option value="UNAVAILABLE">Unavailable</option>
                    </select>
                  </div>

                  {/* Filter Status */}
                  <div className="flex items-center gap-1.5 bg-stone-50 border border-stone-200 rounded-xl px-2.5 py-1.5">
                    <span className="text-slate-500 font-medium">Quality Filter:</span>
                    <select
                      value={selectedFilterStatus}
                      onChange={(e) => setSelectedFilterStatus(e.target.value)}
                      className="bg-transparent font-semibold text-slate-800 focus:outline-none cursor-pointer"
                    >
                      <option value="ALL">All Filters</option>
                      <option value="PASS">PASS only</option>
                      <option value="FAIL">Non-PASS</option>
                    </select>
                  </div>

                  {/* Sort Selector */}
                  <div className="flex items-center gap-1.5 bg-stone-50 border border-stone-200 rounded-xl px-2.5 py-1.5">
                    <span className="text-slate-500 font-medium">Sort:</span>
                    <select
                      value={selectedSort}
                      onChange={(e) => setSelectedSort(e.target.value)}
                      className="bg-transparent font-semibold text-slate-800 focus:outline-none cursor-pointer"
                    >
                      <option value="DEFAULT">Original VCF Order</option>
                      <option value="POSITION_ASC">Position (Ascending)</option>
                      <option value="POSITION_DESC">Position (Descending)</option>
                      <option value="PRIORITY">Priority (High to Low)</option>
                      <option value="GENE">Gene (A–Z)</option>
                    </select>
                  </div>
                </div>
              </div>

              {/* Active Results Count */}
              <div className="flex items-center justify-between text-xs text-slate-500 pt-1 border-t border-stone-100">
                <span>
                  Showing <strong className="text-slate-800">{filteredRecords.length}</strong> of{' '}
                  <strong className="text-slate-800">{validationResult.records.length}</strong> variants
                </span>
                <span className="font-mono text-[11px]">
                  Format: {validationResult.file_format} | Ref Genome: {validationResult.reference_genome_available ? 'GRCh38 Active' : 'GRCh38 FASTA Unavailable'}
                </span>
              </div>
            </div>

            {/* Results Table */}
            <div className="bg-white text-slate-900 rounded-2xl border border-stone-200/90 shadow-sm overflow-hidden">
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse text-xs">
                  <thead>
                    <tr className="bg-stone-50/90 border-b border-stone-200 text-slate-600 font-bold uppercase tracking-wider text-[11px]">
                      <th className="py-3 px-3 w-10 text-center">#</th>
                      <th className="py-3 px-3">Locus (GRCh38)</th>
                      <th className="py-3 px-3">Variant ID</th>
                      <th className="py-3 px-3">Alleles</th>
                      <th className="py-3 px-3">Type</th>
                      <th className="py-3 px-3">FILTER</th>
                      <th className="py-3 px-3">Gene / Consequence</th>
                      <th className="py-3 px-3">ClinVar & Review</th>
                      <th className="py-3 px-3">Priority</th>
                      <th className="py-3 px-3 text-center">Details</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-stone-100 font-mono">
                    {filteredRecords.length === 0 ? (
                      <tr>
                        <td colSpan={10} className="py-12 text-center text-slate-500 font-sans text-xs">
                          No variants matched your search or active filter criteria.
                        </td>
                      </tr>
                    ) : (
                      filteredRecords.map((rec, idx) => {
                        const globalIdx = rec._globalIndex;
                        const key = getRecordKey(rec, globalIdx);
                        const isExpanded = expandedRecordKey === key;
                        const annItem = annotationsMap[key];

                        return (
                          <React.Fragment key={`${rec.chrom}-${rec.pos}-${rec.ref}-${rec.alt}-${globalIdx}`}>
                            <tr
                              onClick={() => setExpandedRecordKey(isExpanded ? null : key)}
                              className={`transition-colors cursor-pointer ${
                                isExpanded ? 'bg-stone-100/90' : 'hover:bg-stone-50/80'
                              }`}
                            >
                              <td className="py-3 px-3 text-center text-slate-400 font-sans text-[11px]">
                                {globalIdx + 1}
                              </td>

                              {/* Locus */}
                              <td className="py-3 px-3 font-semibold text-slate-900 whitespace-nowrap">
                                chr{rec.chrom}:{rec.pos.toLocaleString()}
                              </td>

                              {/* ID */}
                              <td className="py-3 px-3 text-slate-600">
                                {rec.id && rec.id !== '.' ? (
                                  <span className="font-semibold text-emerald-800">{rec.id}</span>
                                ) : (
                                  <span className="text-slate-400">.</span>
                                )}
                              </td>

                              {/* Alleles */}
                              <td className="py-3 px-3 whitespace-nowrap">
                                <span className="px-2 py-0.5 rounded bg-stone-100 border border-stone-200 text-slate-800 font-bold">
                                  {rec.ref}
                                </span>
                                <span className="mx-1 text-slate-400 font-sans">→</span>
                                <span className="px-2 py-0.5 rounded bg-emerald-50 border border-emerald-200 text-emerald-800 font-bold">
                                  {rec.alt}
                                </span>
                                {rec.is_multiallelic && rec.multiallelic_index !== null && (
                                  <span className="ml-1.5 px-1.5 py-0.5 rounded text-[9px] font-bold bg-amber-100 text-amber-800 border border-amber-300">
                                    {`Alt ${rec.multiallelic_index + 1}/${rec.alt_alleles?.length || 2}`}
                                  </span>
                                )}
                              </td>

                              {/* Variant Type */}
                              <td className="py-3 px-3 font-sans">
                                <span className="px-2 py-0.5 text-[10px] font-bold rounded-md bg-stone-100 text-slate-700 uppercase">
                                  {rec.variant_type}
                                </span>
                              </td>

                              {/* FILTER */}
                              <td className="py-3 px-3 font-sans">
                                {rec.filter === 'PASS' ? (
                                  <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-100 text-emerald-800">
                                    <CheckCircle2 className="w-3 h-3" />
                                    PASS
                                  </span>
                                ) : (
                                  <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-amber-100 text-amber-800">
                                    <AlertTriangle className="w-3 h-3" />
                                    {rec.filter}
                                  </span>
                                )}
                              </td>

                              {/* Gene / Consequence */}
                              <td className="py-3 px-3 font-sans">
                                {annItem?.annotation?.gene?.symbol ? (
                                  <div>
                                    <span className="font-bold text-slate-900 block leading-tight">
                                      {annItem.annotation.gene.symbol}
                                    </span>
                                    <span className="text-[10px] text-slate-500 block truncate max-w-[130px]">
                                      {annItem.annotation.consequence?.molecular_consequence || '—'}
                                    </span>
                                  </div>
                                ) : rec.info?.GENE ? (
                                  <div>
                                    <span className="font-semibold text-slate-700 block leading-tight">
                                      {rec.info.GENE}
                                    </span>
                                    <span className="text-[10px] text-slate-400">INFO tag</span>
                                  </div>
                                ) : (
                                  <span className="text-slate-400 font-sans text-[11px]">—</span>
                                )}
                              </td>

                              {/* ClinVar & Review */}
                              <td className="py-3 px-3 font-sans">
                                {annItem?.annotation?.clinvar ? (
                                  <div className="space-y-0.5">
                                    <span
                                      className={`font-bold block text-[11px] leading-tight ${
                                        annItem.annotation.clinvar.clinical_significance?.toLowerCase().includes('pathogenic')
                                          ? 'text-rose-700'
                                          : annItem.annotation.clinvar.clinical_significance?.toLowerCase().includes('benign')
                                          ? 'text-sky-800'
                                          : 'text-slate-800'
                                      }`}
                                    >
                                      {annItem.annotation.clinvar.clinical_significance || 'Resolved'}
                                    </span>
                                    <ClinVarStars
                                      stars={annItem.annotation.clinvar.review_stars}
                                      reviewStatus={annItem.annotation.clinvar.review_status}
                                    />
                                  </div>
                                ) : annItem ? (
                                  <span className="text-slate-400 font-sans text-[11px]">No ClinVar match</span>
                                ) : (
                                  <span className="text-slate-400 font-sans text-[11px]">—</span>
                                )}
                              </td>

                              {/* Priority */}
                              <td className="py-3 px-3 font-sans">
                                {annItem ? (
                                  <PriorityBadge category={annItem.prioritization?.priority_category} />
                                ) : (
                                  <span className="text-slate-400 font-sans text-[11px]">Not Run</span>
                                )}
                              </td>

                              {/* Detail Toggle */}
                              <td className="py-3 px-3 text-center">
                                <button
                                  type="button"
                                  className="p-1 rounded hover:bg-stone-200 text-slate-500"
                                >
                                  {isExpanded ? (
                                    <ChevronUp className="w-4 h-4 text-emerald-800" />
                                  ) : (
                                    <ChevronDown className="w-4 h-4" />
                                  )}
                                </button>
                              </td>
                            </tr>

                            {/* Expanded Detail Card */}
                            {isExpanded && (
                              <tr className="bg-stone-50 border-y border-stone-200">
                                <td colSpan={10} className="p-4 sm:p-6 font-sans">
                                  <div className="bg-white border border-stone-200 rounded-xl p-4 sm:p-5 shadow-xs space-y-5">
                                    {/* Inspection Locus Line */}
                                    <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-stone-100 pb-3">
                                      <div className="flex flex-wrap items-center gap-2">
                                        <span className="text-xs font-bold uppercase tracking-wider text-slate-500">
                                          Variant Inspection:
                                        </span>
                                        <span className="text-sm font-bold text-slate-900 font-mono">
                                          chr{rec.chrom}:{rec.pos} {rec.ref} &gt; {rec.alt}
                                        </span>
                                        {rec.id && rec.id !== '.' && (
                                          <span className="text-xs font-semibold px-2 py-0.5 rounded bg-emerald-100 text-emerald-800 font-mono">
                                            {rec.id}
                                          </span>
                                        )}
                                        {rec.is_multiallelic && (
                                          <span className="text-xs font-semibold px-2 py-0.5 rounded bg-amber-100 text-amber-800">
                                            Multiallelic Site (Allele {(rec.multiallelic_index ?? 0) + 1} of {rec.alt_alleles?.length || 2}: {rec.alt})
                                          </span>
                                        )}
                                      </div>
                                      <div className="text-xs text-slate-500 font-mono">
                                        VCF Line Number: {rec.line_number}
                                      </div>
                                    </div>

                                    {/* Evidence Annotation & Prioritization Details (When Available) */}
                                    {annItem ? (
                                      <div className="bg-stone-50/80 border border-stone-300/80 rounded-xl p-4 sm:p-5 space-y-4">
                                        {/* Header with Title and Prominent Badges */}
                                        <div className="flex flex-col md:flex-row md:items-center justify-between gap-3 border-b border-stone-200 pb-3">
                                          <div>
                                            <div className="flex flex-wrap items-center gap-2.5">
                                              <h4 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                                                <Award className="w-4 h-4 text-emerald-700" />
                                                Evidence Annotation & Research Prioritization
                                              </h4>
                                              <PriorityBadge category={annItem.prioritization?.priority_category} />
                                              <CompletenessBadge completeness={annItem.evidence_completeness || annItem.prioritization?.evidence_completeness} />
                                            </div>
                                            <p className="text-xs text-slate-700 mt-1 font-medium">
                                              {annItem.prioritization?.priority_label}
                                            </p>
                                          </div>

                                          <div className="text-[11px] font-mono text-slate-500 bg-white border border-stone-200 rounded-lg px-2.5 py-1 shrink-0 self-start md:self-auto">
                                            Rule v{annItem.prioritization?.rule_version || '2.2.0'}
                                          </div>
                                        </div>

                                        {/* Prominent Manual Review Notice */}
                                        <div className="bg-amber-50 border border-amber-300 rounded-xl p-3.5 text-xs text-amber-900 flex items-start gap-2.5 shadow-xs">
                                          <AlertTriangle className="w-4 h-4 text-amber-700 shrink-0 mt-0.5" />
                                          <div className="leading-relaxed">
                                            <span className="font-bold text-amber-950">Professional Laboratory Manual Review Required: </span>
                                            Automated prioritization is an exploratory research-triage aid and does not constitute clinical variant classification, medical diagnosis, or treatment guidance. All genomic findings must be independently validated by a qualified medical geneticist or clinical pathologist.
                                          </div>
                                        </div>

                                        {/* Prioritization Reasons & Supporting Evidence */}
                                        <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
                                          <div className="bg-white border border-stone-200 rounded-lg p-3.5 space-y-2">
                                            <span className="text-[11px] font-bold uppercase tracking-wider text-slate-500 block">
                                              Priority Rationale
                                            </span>
                                            <ul className="space-y-1.5 text-xs text-slate-800">
                                              {annItem.prioritization?.priority_reasons?.map((reason, rIdx) => (
                                                <li key={rIdx} className="flex items-start gap-2">
                                                  <span className="w-1.5 h-1.5 rounded-full bg-emerald-700 mt-1.5 shrink-0" />
                                                  <span className="leading-relaxed">{reason}</span>
                                                </li>
                                              ))}
                                            </ul>
                                          </div>

                                          <div className="bg-white border border-stone-200 rounded-lg p-3.5 space-y-2">
                                            <span className="text-[11px] font-bold uppercase tracking-wider text-slate-500 block">
                                              Supporting Evidence
                                            </span>
                                            {annItem.prioritization?.supporting_evidence && annItem.prioritization.supporting_evidence.length > 0 ? (
                                              <ul className="space-y-1.5 text-xs text-slate-700">
                                                {annItem.prioritization.supporting_evidence.map((ev, eIdx) => (
                                                  <li key={eIdx} className="flex items-start gap-2">
                                                    <Check className="w-3.5 h-3.5 text-emerald-600 mt-0.5 shrink-0" />
                                                    <span>{typeof ev === 'string' ? ev : JSON.stringify(ev)}</span>
                                                  </li>
                                                ))}
                                              </ul>
                                            ) : (
                                              <span className="text-xs text-slate-400 italic">No positive supporting evidence found.</span>
                                            )}
                                          </div>
                                        </div>

                                        {/* ClinVar & NCBI Evidence Grid */}
                                        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                                          {/* ClinVar Evidence Card */}
                                          <div className="bg-white border border-stone-200 rounded-lg p-3.5 space-y-2">
                                            <div className="flex items-center justify-between border-b border-stone-100 pb-2">
                                              <span className="text-xs font-bold text-slate-800 flex items-center gap-1.5">
                                                <Database className="w-3.5 h-3.5 text-emerald-700" />
                                                NCBI ClinVar
                                              </span>
                                              {annItem.annotation?.clinvar?.variation_id && (
                                                <a
                                                  href={`https://www.ncbi.nlm.nih.gov/clinvar/variation/${annItem.annotation.clinvar.variation_id}/`}
                                                  target="_blank"
                                                  rel="noopener noreferrer"
                                                  className="text-[11px] font-semibold text-emerald-700 hover:text-emerald-800 flex items-center gap-1 hover:underline"
                                                >
                                                  VCV {annItem.annotation.clinvar.variation_id}
                                                  <ExternalLink className="w-3 h-3" />
                                                </a>
                                              )}
                                            </div>

                                            {annItem.annotation?.clinvar ? (
                                              <div className="space-y-2 text-xs">
                                                <div>
                                                  <span className="text-[10px] uppercase font-bold text-slate-400 block">Clinical Significance</span>
                                                  <span className="font-bold text-slate-900 text-sm">
                                                    {annItem.annotation.clinvar.clinical_significance || 'Not Provided'}
                                                  </span>
                                                </div>

                                                <div>
                                                  <span className="text-[10px] uppercase font-bold text-slate-400 block">Review Status & Stars</span>
                                                  <ClinVarStars
                                                    stars={annItem.annotation.clinvar.review_stars}
                                                    reviewStatus={annItem.annotation.clinvar.review_status}
                                                  />
                                                  <span className="text-[11px] text-slate-600 block mt-0.5">
                                                    {annItem.annotation.clinvar.review_status}
                                                  </span>
                                                </div>

                                                {annItem.annotation.clinvar.all_traits && annItem.annotation.clinvar.all_traits.length > 0 && (
                                                  <div>
                                                    <span className="text-[10px] uppercase font-bold text-slate-400 block">Associated Conditions</span>
                                                    <div className="flex flex-wrap gap-1 mt-1">
                                                      {annItem.annotation.clinvar.all_traits.map((trait, tIdx) => (
                                                        <span
                                                          key={tIdx}
                                                          className="px-2 py-0.5 rounded text-[10px] font-medium bg-stone-100 text-slate-700 border border-stone-200"
                                                        >
                                                          {trait}
                                                        </span>
                                                      ))}
                                                    </div>
                                                  </div>
                                                )}

                                                {annItem.annotation.clinvar.last_evaluated && (
                                                  <div className="text-[10px] text-slate-500 font-mono">
                                                    Last Evaluated: {annItem.annotation.clinvar.last_evaluated}
                                                  </div>
                                                )}
                                              </div>
                                            ) : (
                                              <div className="text-xs text-slate-500 py-3">
                                                {annItem.annotation?.annotation_status === 'UNSUPPORTED' ? (
                                                  <span className="text-amber-800">Unsupported variant representation.</span>
                                                ) : annItem.annotation?.annotation_status === 'FAILED' ? (
                                                  <span className="text-rose-700">Lookup service encountered an error.</span>
                                                ) : (
                                                  <span className="text-slate-500">No matching record found in NCBI ClinVar for this exact allele.</span>
                                                )}
                                              </div>
                                            )}
                                          </div>

                                          {/* NCBI Gene Metadata Card */}
                                          <div className="bg-white border border-stone-200 rounded-lg p-3.5 space-y-2">
                                            <div className="flex items-center justify-between border-b border-stone-100 pb-2">
                                              <span className="text-xs font-bold text-slate-800 flex items-center gap-1.5">
                                                <Dna className="w-3.5 h-3.5 text-emerald-700" />
                                                NCBI Gene
                                              </span>
                                              {annItem.annotation?.gene?.ncbi_gene_id && (
                                                <a
                                                  href={`https://www.ncbi.nlm.nih.gov/gene/${annItem.annotation.gene.ncbi_gene_id}`}
                                                  target="_blank"
                                                  rel="noopener noreferrer"
                                                  className="text-[11px] font-semibold text-emerald-700 hover:text-emerald-800 flex items-center gap-1 hover:underline"
                                                >
                                                  Gene ID {annItem.annotation.gene.ncbi_gene_id}
                                                  <ExternalLink className="w-3 h-3" />
                                                </a>
                                              )}
                                            </div>

                                            {annItem.annotation?.gene ? (
                                              <div className="space-y-2 text-xs">
                                                <div>
                                                  <span className="text-[10px] uppercase font-bold text-slate-400 block">Gene Symbol</span>
                                                  <span className="font-bold text-slate-900 text-sm">
                                                    {annItem.annotation.gene.symbol}
                                                  </span>
                                                </div>
                                                <div>
                                                  <span className="text-[10px] uppercase font-bold text-slate-400 block">Official Full Name</span>
                                                  <span className="text-slate-700 font-medium leading-relaxed block">
                                                    {annItem.annotation.gene.name || 'Gene name unlisted'}
                                                  </span>
                                                </div>
                                                <div className="text-[10px] text-slate-500 font-mono">
                                                  Source: {annItem.annotation.gene.source || 'NCBI Gene API'}
                                                </div>
                                              </div>
                                            ) : (
                                              <div className="text-xs text-slate-500 py-3">
                                                No gene locus mapped for this variant.
                                              </div>
                                            )}
                                          </div>

                                          {/* Molecular Consequence Card */}
                                          <div className="bg-white border border-stone-200 rounded-lg p-3.5 space-y-2">
                                            <div className="flex items-center justify-between border-b border-stone-100 pb-2">
                                              <span className="text-xs font-bold text-slate-800 flex items-center gap-1.5">
                                                <Tag className="w-3.5 h-3.5 text-emerald-700" />
                                                Molecular Consequence
                                              </span>
                                            </div>

                                            {annItem.annotation?.consequence ? (
                                              <div className="space-y-2 text-xs">
                                                <div>
                                                  <span className="text-[10px] uppercase font-bold text-slate-400 block">Consequence Term</span>
                                                  <span className="inline-block px-2.5 py-1 rounded-md text-xs font-bold bg-stone-100 text-slate-800 border border-stone-200 font-mono mt-0.5">
                                                    {annItem.annotation.consequence.molecular_consequence}
                                                  </span>
                                                </div>
                                                {annItem.annotation.consequence.hgvs && (
                                                  <div>
                                                    <span className="text-[10px] uppercase font-bold text-slate-400 block">HGVS Notation</span>
                                                    <span className="font-mono text-slate-800 font-semibold text-[11px] break-all block mt-0.5">
                                                      {annItem.annotation.consequence.hgvs}
                                                    </span>
                                                  </div>
                                                )}
                                                <div className="text-[10px] text-slate-500 font-mono">
                                                  Source: {annItem.annotation.consequence.source || 'NCBI ClinVar'}
                                                </div>
                                              </div>
                                            ) : (
                                              <div className="text-xs text-slate-500 py-3">
                                                No molecular consequence term assigned.
                                              </div>
                                            )}
                                          </div>
                                        </div>

                                        {/* Conflicts Alert Box if any */}
                                        {annItem.conflicts && annItem.conflicts.length > 0 && (
                                          <div className="bg-amber-50 border border-amber-300 rounded-xl p-4 text-xs text-amber-900 space-y-2">
                                            <div className="font-bold flex items-center gap-2 text-amber-950">
                                              <AlertTriangle className="w-4 h-4 text-amber-700" />
                                              Clinical Classification Discrepancies & Conflicts ({annItem.conflicts.length})
                                            </div>
                                            <ul className="list-disc list-inside space-y-1 text-amber-900 pl-1">
                                              {annItem.conflicts.map((c, cIdx) => (
                                                <li key={cIdx} className="leading-relaxed">{c}</li>
                                              ))}
                                            </ul>
                                            <p className="text-[11px] text-amber-800 pt-1 border-t border-amber-200">
                                              Discrepant assertions between submitters or databases cannot be resolved automatically; multidisciplinary clinical case review is required.
                                            </p>
                                          </div>
                                        )}

                                        {/* Quality Warnings if any */}
                                        {annItem.quality_warnings && annItem.quality_warnings.length > 0 && (
                                          <div className="bg-stone-100 border border-stone-300 rounded-xl p-3.5 text-xs text-slate-800 space-y-1">
                                            <div className="font-bold flex items-center gap-2 text-slate-900">
                                              <AlertCircle className="w-4 h-4 text-slate-600" />
                                              Quality & Sequencing Filtering Caveats
                                            </div>
                                            <ul className="list-disc list-inside space-y-0.5 text-slate-700 pl-1">
                                              {annItem.quality_warnings.map((qw, qIdx) => (
                                                <li key={qIdx} className="leading-relaxed font-mono text-[11px]">{qw}</li>
                                              ))}
                                            </ul>
                                          </div>
                                        )}

                                        {/* Limitations List */}
                                        {annItem.limitations && annItem.limitations.length > 0 && (
                                          <div className="text-xs text-slate-600 bg-white border border-stone-200 rounded-lg p-3 space-y-1">
                                            <span className="font-bold text-slate-700 block text-[11px] uppercase tracking-wider">
                                              Methodology & Evidence Limitations
                                            </span>
                                            <ul className="list-disc list-inside space-y-0.5 text-slate-600 pl-1">
                                              {annItem.limitations.map((lim, lIdx) => (
                                                <li key={lIdx} className="leading-relaxed">{lim}</li>
                                              ))}
                                            </ul>
                                          </div>
                                        )}

                                        {/* Source Provenance Table */}
                                        {annItem.sources && annItem.sources.length > 0 && (
                                          <div className="space-y-1.5 pt-2 border-t border-stone-200">
                                            <span className="text-[11px] font-bold uppercase tracking-wider text-slate-500 block">
                                              Evidence Sources & Retrieval Audit Log
                                            </span>
                                            <div className="overflow-x-auto">
                                              <table className="w-full text-left text-xs font-mono border-collapse">
                                                <thead>
                                                  <tr className="border-b border-stone-200 text-slate-500 text-[10px] uppercase font-sans">
                                                    <th className="py-1 px-2">Source</th>
                                                    <th className="py-1 px-2">Status</th>
                                                    <th className="py-1 px-2">Details</th>
                                                    <th className="py-1 px-2">Timestamp</th>
                                                  </tr>
                                                </thead>
                                                <tbody className="divide-y divide-stone-100 text-[11px]">
                                                  {annItem.sources.map((src, sIdx) => (
                                                    <tr key={sIdx}>
                                                      <td className="py-1.5 px-2 font-semibold text-slate-800">{src.name}</td>
                                                      <td className="py-1.5 px-2">
                                                        <span className={`px-1.5 py-0.5 rounded text-[10px] font-bold ${
                                                          src.status === 'RECORD_FOUND' || src.status === 'HIT'
                                                            ? 'bg-emerald-100 text-emerald-800'
                                                            : src.status === 'TIMEOUT' || src.status === 'ERROR'
                                                            ? 'bg-rose-100 text-rose-800'
                                                            : src.status === 'UNRESOLVED_MATCH'
                                                            ? 'bg-amber-100 text-amber-800'
                                                            : 'bg-stone-100 text-slate-600'
                                                        }`}>
                                                          {src.status}
                                                        </span>
                                                      </td>
                                                      <td className="py-1.5 px-2 text-slate-600 truncate max-w-xs">{src.details || '—'}</td>
                                                      <td className="py-1.5 px-2 text-slate-400">{src.retrieval_timestamp ? new Date(src.retrieval_timestamp).toLocaleTimeString() : '—'}</td>
                                                    </tr>
                                                  ))}
                                                </tbody>
                                              </table>
                                            </div>
                                          </div>
                                        )}
                                      </div>
                                    ) : (
                                      <div className="bg-stone-50 border border-dashed border-stone-300 rounded-xl p-4 text-center text-xs text-slate-600 space-y-1.5">
                                        <Sparkles className="w-5 h-5 text-emerald-700 mx-auto" />
                                        <p className="font-semibold text-slate-800">This variant has not yet been annotated or prioritized.</p>
                                        <p className="text-slate-500">
                                          Execute the "Annotate & Prioritize" action above to retrieve ClinVar, NCBI Gene, and deterministic priority rules.
                                        </p>
                                      </div>
                                    )}

                                    {/* Exploratory CNN Sequence Context Analysis */}
                                    <CnnExploratorySequenceCard
                                      cnnAnalysis={rec.cnn_analysis || annItem?.cnn_analysis}
                                      rec={rec}
                                    />

                                    {/* INFO Tag Breakdown */}
                                    <div className="space-y-2">
                                      <span className="text-xs font-bold text-slate-700 uppercase tracking-wider block">
                                        Parsed INFO Attributes
                                      </span>
                                      {rec.info && Object.keys(rec.info).length > 0 ? (
                                        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-2">
                                          {Object.entries(rec.info).map(([key, value]) => (
                                            <div
                                              key={key}
                                              className="bg-stone-50 border border-stone-200 rounded-lg p-2 text-xs"
                                            >
                                              <span className="text-[10px] font-bold text-slate-500 uppercase block font-mono">
                                                {key}
                                              </span>
                                              <span className="font-mono text-slate-900 font-semibold break-all">
                                                {String(value)}
                                              </span>
                                            </div>
                                          ))}
                                        </div>
                                      ) : (
                                        <span className="text-xs text-slate-400 italic">No INFO tags present.</span>
                                      )}
                                    </div>

                                    {/* Sample Genotypes */}
                                    {rec.samples && (Array.isArray(rec.samples) ? rec.samples.length > 0 : Object.keys(rec.samples).length > 0) && (
                                      <div className="space-y-2 pt-2 border-t border-stone-100">
                                        <span className="text-xs font-bold text-slate-700 uppercase tracking-wider block">
                                          Sample Call Data ({Array.isArray(rec.samples) ? rec.samples.length : Object.keys(rec.samples).length} sample)
                                        </span>
                                        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2">
                                          {(Array.isArray(rec.samples)
                                            ? rec.samples.map((s, sIdx) => [s.sample_name || `SAMPLE_${sIdx + 1}`, s])
                                            : Object.entries(rec.samples)
                                          ).map(([sampleName, fields]) => (
                                            <div
                                              key={sampleName}
                                              className="bg-stone-50 border border-stone-200 rounded-lg p-2.5 text-xs space-y-1"
                                            >
                                              <div className="font-bold text-slate-800 font-mono flex items-center justify-between">
                                                <span>{sampleName}</span>
                                                <div className="flex items-center gap-1.5">
                                                  {fields.carries_allele !== undefined && (
                                                    <span className={`px-1.5 py-0.5 rounded font-sans text-[10px] font-bold ${
                                                      fields.carries_allele
                                                        ? 'bg-emerald-100 text-emerald-800'
                                                        : 'bg-stone-200/80 text-slate-600'
                                                    }`}>
                                                      {fields.carries_allele ? 'Carries Allele' : 'Non-carrier'}
                                                    </span>
                                                  )}
                                                  {fields.GT && (
                                                    <span className="px-1.5 py-0.5 rounded bg-emerald-50 text-emerald-800 font-mono text-[11px] border border-emerald-200">
                                                      GT: {fields.GT}
                                                    </span>
                                                  )}
                                                </div>
                                              </div>
                                              <div className="text-[11px] font-mono text-slate-600 flex flex-wrap gap-2">
                                                {Object.entries(fields)
                                                  .filter(([k]) => !['sample_name', 'GT', 'carries_allele', 'target_allele_index'].includes(k))
                                                  .map(([k, v]) => (
                                                    <span key={k}>
                                                      {k}={String(v)}
                                                    </span>
                                                  ))}
                                              </div>
                                            </div>
                                          ))}
                                        </div>
                                      </div>
                                    )}

                                  </div>
                                </td>
                              </tr>
                            )}
                          </React.Fragment>
                        );
                      })
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )}
      </div>
    </AppLayout>
  );
}
