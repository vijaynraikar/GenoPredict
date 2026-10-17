import React, { useState, useRef, useMemo } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  UploadCloud,
  FileText,
  CheckCircle2,
  AlertTriangle,
  XCircle,
  Search,
  Filter,
  ChevronDown,
  ChevronUp,
  Dna,
  Info,
  RefreshCw,
  FileCheck,
  Layers,
  Sparkles,
  ShieldAlert,
  ArrowRight,
  Database,
  Sliders,
  HelpCircle,
} from 'lucide-react';


import AppLayout from '../layouts/AppLayout';
import { uploadAndValidateVcf, fetchDemoVcf } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';

export default function VariantWorkspacePage() {
  const { showSuccess, showError, showInfo } = useToast();
  const { isAuthenticated: isAuth, user } = useAuth();
  const fileInputRef = useRef(null);

  // Upload & processing state
  const [isDragging, setIsDragging] = useState(false);
  const [loading, setLoading] = useState(false);
  const [checkReference, setCheckReference] = useState(true);
  const [validationResult, setValidationResult] = useState(null);
  const [errorDetails, setErrorDetails] = useState(null);

  // Table filtering and search
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedType, setSelectedType] = useState('ALL');
  const [selectedRefStatus, setSelectedRefStatus] = useState('ALL');
  const [selectedFilterStatus, setSelectedFilterStatus] = useState('ALL');
  const [expandedRowIndex, setExpandedRowIndex] = useState(null);

  // File drag & drop handlers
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

    try {
      const res = await uploadAndValidateVcf(file, { checkReference });
      setValidationResult(res);
      setExpandedRowIndex(null);
      showSuccess(`Successfully parsed ${res.valid_records_count} variant records from ${file.name}.`);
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
    if (!isAuth) {
      const authMsg = 'Laboratory authentication required. Please sign in to your LIS account to load datasets.';
      setErrorDetails({ message: authMsg, code: 'UNAUTHORIZED', isAuthError: true });
      showError(authMsg);
      return;
    }

    setLoading(true);
    setErrorDetails(null);

    try {
      const demoData = await fetchDemoVcf();
      // Create a File object from demo VCF content
      const demoBlob = new Blob([demoData.content], { type: 'text/plain' });
      const demoFile = new File([demoBlob], demoData.filename || 'clinical_demo_panel.vcf', {
        type: 'text/plain',
      });

      const res = await uploadAndValidateVcf(demoFile, { checkReference: true });
      setValidationResult(res);
      setExpandedRowIndex(null);
      showSuccess('Loaded clinical demonstration panel with GRCh38 reference validation.');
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
        'Could not load clinical demonstration dataset.';
      setErrorDetails({ message: msg, code: 'DEMO_LOAD_ERROR', isAuthError: false });
      showError(msg);
    } finally {
      setLoading(false);
    }
  };

  const handleReset = () => {
    setValidationResult(null);
    setErrorDetails(null);
    setSearchQuery('');
    setSelectedType('ALL');
    setSelectedRefStatus('ALL');
    setSelectedFilterStatus('ALL');
    setExpandedRowIndex(null);
  };

  // Filtered and searched records
  const filteredRecords = useMemo(() => {
    if (!validationResult || !validationResult.records) return [];

    return validationResult.records.filter((rec) => {
      // Search query across chrom, pos, locus, id, gene, alleles, and INFO attributes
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
        const geneMatch = rec.info?.GENE ? String(rec.info.GENE).toLowerCase().includes(q) : false;
        const infoMatch = rec.info ? Object.values(rec.info).some((v) => String(v).toLowerCase().includes(q)) : false;

        if (!chromMatch && !posMatch && !locusMatch && !idMatch && !refMatch && !altMatch && !geneMatch && !infoMatch) {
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

      return true;
    });
  }, [validationResult, searchQuery, selectedType, selectedRefStatus, selectedFilterStatus]);

  // Statistics calculation
  const stats = useMemo(() => {
    if (!validationResult) return null;
    const total = validationResult.records.length;
    const matchedRef = validationResult.records.filter((r) => (r.ref_genome_status || r.reference_status) === 'MATCH').length;
    const mismatchedRef = validationResult.records.filter((r) => (r.ref_genome_status || r.reference_status) === 'MISMATCH').length;
    const cnnSuitable = validationResult.records.filter((r) => Boolean(r.cnn_suitable ?? r.is_supported_for_cnn)).length;

    return {
      total,
      snv: validationResult.snv_count,
      indel: validationResult.indel_count,
      matchedRef,
      mismatchedRef,
      cnnSuitable,
    };
  }, [validationResult]);

  return (
    <AppLayout
      title="Variant Interpretation Workspace"
      subtitle="Standard VCF (4.2/4.3) ingestion, GRCh38 sequence concordance validation, and laboratory variant triage."
      action={
        validationResult && (
          <div className="flex items-center gap-3">
            <button
              onClick={handleReset}
              className="px-3.5 py-1.5 text-xs font-semibold text-slate-300 hover:text-white bg-slate-800/80 hover:bg-slate-700/80 border border-slate-700/60 rounded-lg transition-colors flex items-center gap-2 cursor-pointer shadow-sm"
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
            This workspace parses and cross-validates genomic variant data against the GRCh38 reference assembly. Deep learning pattern detection scores are intended exclusively for research discovery and evidence triage, and do not constitute clinical variant classifications or medical diagnoses.
          </div>
        </div>

        {/* Laboratory Authentication Required Notice for unauthenticated sessions */}
        {!isAuth && (
          <div className="bg-amber-950/40 border border-amber-800/50 rounded-xl p-4 text-xs text-amber-200/90 flex flex-col sm:flex-row sm:items-center justify-between gap-3 shadow-sm">
            <div className="flex items-start sm:items-center gap-2.5">
              <ShieldAlert className="w-5 h-5 text-amber-400 shrink-0 mt-0.5 sm:mt-0" />
              <div>
                <span className="font-bold text-amber-300">Laboratory Authentication Required: </span>
                <span>Sign in to your LIS account to intake custom VCFs or load clinical demonstration panels.</span>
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

        {/* Upload & Intake Area (Shown when no data or alongside for replacement) */}
        {!validationResult && (
          <div className="bg-white text-slate-800 rounded-2xl border border-stone-200/90 shadow-sm p-6 sm:p-8 space-y-6">
            <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-stone-200 pb-5">
              <div>
                <h2 className="text-lg font-bold text-slate-900 tracking-tight flex items-center gap-2">
                  <FileCheck className="w-5 h-5 text-emerald-700" />
                  Variant Call Format (VCF) Data Intake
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
              onClick={() => fileInputRef.current?.click()}
              className={`border-2 border-dashed rounded-xl p-8 sm:p-12 text-center transition-all cursor-pointer flex flex-col items-center justify-center gap-4 ${
                isDragging
                  ? 'border-emerald-600 bg-emerald-50/60 scale-[1.005]'
                  : 'border-stone-300 hover:border-emerald-700 bg-stone-50/60 hover:bg-stone-50'
              }`}
            >
              <input
                ref={fileInputRef}
                type="file"
                accept=".vcf,.gz"
                onChange={handleFileInputChange}
                className="hidden"
              />

              <div className="w-14 h-14 rounded-2xl bg-emerald-100/70 border border-emerald-200 flex items-center justify-center text-emerald-800 shadow-sm">
                <UploadCloud className="w-7 h-7" />
              </div>

              <div className="space-y-1">
                <p className="text-sm sm:text-base font-semibold text-slate-900">
                  Drag and drop your VCF file here, or{' '}
                  <span className="text-emerald-700 hover:text-emerald-800 underline underline-offset-2">browse files</span>
                </p>
                <p className="text-xs text-slate-500">
                  Standard format support: VCF 4.2 / 4.3 plain text (.vcf) or gzip compressed (.vcf.gz)
                </p>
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

            {/* Quick Demo Option */}
            <div className="flex flex-col sm:flex-row items-center justify-between gap-3 pt-2 text-xs text-slate-600 bg-stone-100/70 p-4 rounded-xl border border-stone-200">
              <div className="flex items-center gap-2">
                <Sparkles className="w-4 h-4 text-emerald-700" />
                <span>Need a sample dataset? Test the workspace with our verified clinical oncology demonstration panel.</span>
              </div>
              <button
                type="button"
                onClick={handleLoadDemoDataset}
                disabled={loading}
                className="px-4 py-2 text-xs font-semibold text-emerald-800 bg-emerald-100/90 hover:bg-emerald-200/80 border border-emerald-300 rounded-lg transition-colors cursor-pointer shrink-0 disabled:opacity-50"
              >
                {loading ? 'Validating Demo...' : 'Load Clinical Demo VCF'}
              </button>
            </div>
          </div>
        )}

        {/* Loading Progress State */}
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

        {/* Error Alert Display */}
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
                <span className="text-[10px] text-emerald-700 block mt-0.5">Ref alleles match</span>
              </div>

              <div className="bg-white border border-stone-200/90 rounded-xl p-3.5 shadow-sm">
                <span className="text-[11px] font-bold text-slate-500 uppercase tracking-wider block">Ref Mismatches</span>
                <span className={`text-2xl font-black mt-1 block ${stats?.mismatchedRef > 0 ? 'text-amber-600' : 'text-slate-500'}`}>
                  {stats?.mismatchedRef}
                </span>
                <span className="text-[10px] text-slate-500 block mt-0.5">Possible assembly shift</span>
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
                    placeholder="Search by Chromosome, Position, Gene (e.g. BRCA1, CFTR), or ID (rsID)..."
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
                </div>
              </div>

              {/* Active Results Count */}
              <div className="flex items-center justify-between text-xs text-slate-500 pt-1 border-t border-stone-100">
                <span>
                  Showing <strong className="text-slate-800">{filteredRecords.length}</strong> of{' '}
                  <strong className="text-slate-800">{validationResult.records.length}</strong> variants
                </span>
                <span className="font-mono text-[11px]">
                  Format: {validationResult.file_format} | Ref Genome: {validationResult.reference_genome_available ? 'GRCh38 Active' : 'Offline'}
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
                      <th className="py-3 px-3">Alleles (REF → ALT)</th>
                      <th className="py-3 px-3">Type</th>
                      <th className="py-3 px-3">QUAL</th>
                      <th className="py-3 px-3">FILTER</th>
                      <th className="py-3 px-3">GRCh38 Ref</th>
                      <th className="py-3 px-3">CNN Readiness</th>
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
                        const isExpanded = expandedRowIndex === idx;
                        return (
                          <React.Fragment key={`${rec.chrom}-${rec.pos}-${rec.ref}-${rec.alt}-${idx}`}>
                            <tr
                              onClick={() => setExpandedRowIndex(isExpanded ? null : idx)}
                              className={`transition-colors cursor-pointer ${
                                isExpanded ? 'bg-stone-100/90' : 'hover:bg-stone-50/80'
                              }`}
                            >
                              <td className="py-3 px-3 text-center text-slate-400 font-sans text-[11px]">
                                {idx + 1}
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

                              {/* QUAL */}
                              <td className="py-3 px-3 text-slate-700">
                                {rec.qual !== null ? rec.qual.toFixed(1) : '.'}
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

                              {/* Reference Match Status */}
                              <td className="py-3 px-3 font-sans">
                                {(rec.ref_genome_status === 'MATCH' || rec.reference_status === 'MATCH') && (
                                  <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-emerald-800">
                                    <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
                                    Matched
                                  </span>
                                )}
                                {(rec.ref_genome_status === 'MISMATCH' || rec.reference_status === 'MISMATCH') && (
                                  <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-rose-700">
                                    <XCircle className="w-3.5 h-3.5 text-rose-500" />
                                    Mismatch
                                  </span>
                                )}
                                {(rec.ref_genome_status === 'UNAVAILABLE' || rec.reference_status === 'UNAVAILABLE') && (
                                  <span className="text-[11px] text-slate-500">Unavailable</span>
                                )}
                                {(rec.ref_genome_status === 'NOT_CHECKED' || rec.ref_genome_status === 'UNCHECKED' || rec.reference_status === 'NOT_CHECKED' || rec.reference_status === 'UNCHECKED') && (
                                  <span className="text-[11px] text-slate-400">Unchecked</span>
                                )}
                              </td>

                              {/* CNN Readiness */}
                              <td className="py-3 px-3 font-sans">
                                {(rec.cnn_suitable ?? rec.is_supported_for_cnn) ? (
                                  <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
                                    201-bp Ready
                                  </span>
                                ) : (
                                  <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-medium bg-stone-100 text-slate-500">
                                    Ineligible
                                  </span>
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
                                  <div className="bg-white border border-stone-200 rounded-xl p-4 sm:p-5 shadow-xs space-y-4">
                                    <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-stone-100 pb-3">
                                      <div className="flex items-center gap-2">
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

                                    {/* Reference & Model Readiness Notes */}
                                    <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                                      <div className="bg-stone-50 border border-stone-200 rounded-lg p-3 space-y-1">
                                        <div className="font-bold text-slate-700 flex items-center gap-1.5">
                                          <Database className="w-3.5 h-3.5 text-slate-500" />
                                          GRCh38 Reference Sequence Verification
                                        </div>
                                        <p className="text-slate-600 leading-relaxed">
                                          {rec.ref_genome_message || rec.reference_message}
                                        </p>
                                      </div>

                                      <div className="bg-stone-50 border border-stone-200 rounded-lg p-3 space-y-1">
                                        <div className="font-bold text-slate-700 flex items-center gap-1.5">
                                          <Dna className="w-3.5 h-3.5 text-emerald-700" />
                                          Research CNN Pipeline Compatibility
                                        </div>
                                        <p className="text-slate-600 leading-relaxed">
                                          {rec.cnn_suitability_message || ((rec.cnn_suitable ?? rec.is_supported_for_cnn) ? 'Single nucleotide variant eligible for 201-bp window sequence pattern detection.' : 'Ineligible for 201-bp CNN pipeline (CNN pattern detection restricted to single nucleotide substitutions).')}
                                        </p>
                                      </div>
                                    </div>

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
