import React, { useState, useRef, useEffect } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import {
  Search,
  UploadCloud,
  CheckCircle2,
  FileCheck,
  ArrowRight,
  Info,
  Clock,
  AlertCircle,
  FileText,
  RotateCw,
  User,
} from 'lucide-react';

import AppLayout from '../layouts/AppLayout';
import {
  fetchPatientById,
  uploadAndValidateVcf,
  fetchDemoVcf,
  annotateVariants,
  analyzeVariantCnn,
  saveVcfCase,
} from '../api/client';
import { useToast } from '../context/ToastContext';
import {
  formatDobString,
  extractTimelineDate,
  extractTimelineDoctor,
  formatSymptoms,
  formatFamilyHistory,
  mapPatientData,
} from '../utils/patientDataMapper';

export default function NewAnalysisPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const { showSuccess, showError } = useToast();
  const fileInputRef = useRef(null);
  const fetchRequestIdRef = useRef(0);
  const fileSelectionRevisionRef = useRef(0);

  // Stepper state: 1 = Patient Lookup / VCF Upload (Screen 2), 2 = Progress (Screen 3)
  const [currentStep, setCurrentStep] = useState(1);

  // Form State: Initialize with search param if provided, otherwise empty to prevent presenting unverified data
  const initialPatientParam = (searchParams.get('patient') || '').trim();
  const [patientIdInput, setPatientIdInput] = useState(initialPatientParam || '');
  const [patientDetails, setPatientDetails] = useState(null);
  const [isVerified, setIsVerified] = useState(false);
  const [verifiedPatientId, setVerifiedPatientId] = useState('');
  const [patientError, setPatientError] = useState(null);
  const [fetchingPatient, setFetchingPatient] = useState(false);
  const [isEditingPatient, setIsEditingPatient] = useState(false);

  const [selectedFile, setSelectedFile] = useState(null);
  const [validationResult, setValidationResult] = useState(null);
  const [fileMeta, setFileMeta] = useState({
    name: '',
    size: '',
    isValidated: false,
    validationStatus: '',
  });
  const [validatingFile, setValidatingFile] = useState(false);
  const [isSubmittingAnalysis, setIsSubmittingAnalysis] = useState(false);

  // Analysis execution state (Timeline progress & metrics for Screen 3)
  const [progressStage, setProgressStage] = useState(4);
  const [analysisComplete, setAnalysisComplete] = useState(false);
  const [analysisMetrics, setAnalysisMetrics] = useState({
    caseId: 'CASE-2024-001',
    totalVariants: '12,456',
    highPriority: '324',
    standardVariants: '1,238',
    filteredOut: '10,884',
    startedAt: '18 Oct 2024, 02:40 PM',
    estimatedTime: '45 seconds remaining',
    currentStepText: 'Phenotype matching',
    statusText: 'In Progress',
  });

  const clearSelectedVcf = () => {
    fileSelectionRevisionRef.current += 1;
    setSelectedFile(null);
    setValidationResult(null);
    setFileMeta({ name: '', size: '', isValidated: false, validationStatus: '' });
  };

  const handleResetForNewAnalysis = () => {
    fetchRequestIdRef.current += 1;
    setCurrentStep(1);
    setPatientIdInput('');
    setPatientDetails(null);
    setIsVerified(false);
    setVerifiedPatientId('');
    setPatientError(null);
    clearSelectedVcf();
    setIsSubmittingAnalysis(false);
    setAnalysisComplete(false);
    setProgressStage(4);
    setFileMeta({
      name: '',
      size: '',
      isValidated: false,
      validationStatus: '',
    });
  };

  // Auto-fetch if patient ID parameter is present in URL
  useEffect(() => {
    const paramId = (searchParams.get('patient') || '').trim();
    if (paramId) {
      setPatientIdInput(paramId);
      handleFetchPatient(paramId);
    }
  }, [searchParams]);

  // Handle Input Changes: Invalidate verification immediately if input changes
  const handlePatientIdChange = (e) => {
    const val = e.target.value;
    setPatientIdInput(val);
    if (patientError) {
      setPatientError(null);
    }

    if (val.trim().toUpperCase() !== patientIdInput.trim().toUpperCase()) {
      // Invalidate an in-flight patient/default-panel request as soon as the ID changes.
      fetchRequestIdRef.current += 1;
      if (fetchingPatient) setFetchingPatient(false);
      clearSelectedVcf();
    }

    const trimmed = val.trim();
    if (isVerified || verifiedPatientId) {
      if (trimmed.toUpperCase() !== verifiedPatientId.toUpperCase()) {
        setIsVerified(false);
        setPatientDetails(null);
        setVerifiedPatientId('');
      }
    }
  };

  // Fetch Patient Details from Backend API
  const handleFetchPatient = async (idToFetch) => {
    const id = (idToFetch || patientIdInput).trim();
    if (!id) {
      const errMsg = 'Please enter a Patient ID before fetching details.';
      setPatientError(errMsg);
      setPatientDetails(null);
      setIsVerified(false);
      setVerifiedPatientId('');
      showError(errMsg);
      return;
    }

    if (fetchingPatient) return; // Prevent duplicate lookup submissions

    setFetchingPatient(true);
    setPatientError(null);
    setIsVerified(false);
    setPatientDetails(null);
    setVerifiedPatientId('');

    // A selected VCF belongs to the patient that was active when it was chosen.
    // Require a fresh selection after every patient lookup to prevent cross-patient reuse.
    clearSelectedVcf();
    const fileRevisionAtLookupStart = fileSelectionRevisionRef.current;

    // Increment request ID to ignore out-of-order race conditions
    const requestId = ++fetchRequestIdRef.current;

    try {
      const res = await fetchPatientById(id);

      // Discard stale response if another lookup was initiated
      if (fetchRequestIdRef.current !== requestId) return;

      if (res && res.patient) {
        const p = res.patient;

        // Requirement 4: Verify returned patient ID matches requested ID
        if (p.patient_id && p.patient_id.trim().toLowerCase() !== id.toLowerCase()) {
          setPatientDetails(null);
          setIsVerified(false);
          setVerifiedPatientId('');
          const mismatchMsg = `Security mismatch: Returned Patient ID (${p.patient_id}) does not match requested ID (${id}).`;
          setPatientError(mismatchMsg);
          showError(mismatchMsg);
          return;
        }

        const mapped = mapPatientData(p);
        setPatientDetails(mapped);
        setIsVerified(true);
        setVerifiedPatientId(p.patient_id);
        setPatientError(null);
        showSuccess(`Retrieved patient profile for ${p.patient_id}`);

        // Demo panels are intentional patient-specific defaults. Never let a stale lookup
        // or an explicit upload made during lookup replace the currently selected VCF.
        if (p.default_vcf_name && fileSelectionRevisionRef.current === fileRevisionAtLookupStart) {
          try {
            const demoData = await fetchDemoVcf(p.default_vcf_name);
            if (
              fetchRequestIdRef.current !== requestId ||
              fileSelectionRevisionRef.current !== fileRevisionAtLookupStart
            ) return;

            if (demoData?.content) {
              const demoBlob = new Blob([demoData.content], { type: 'text/plain' });
              const demoFile = new File([demoBlob], demoData.filename || p.default_vcf_name, {
                type: 'text/plain',
              });
              setSelectedFile(demoFile);
              setFileMeta({
                name: demoFile.name,
                size: (demoBlob.size / 1024).toFixed(1) + ' KB',
                isValidated: false,
                validationStatus: 'PENDING_VALIDATION',
              });
            }
          } catch (demoErr) {
            // Keep the verified patient loaded so the user can choose a VCF manually.
          }
        }

      } else {
        throw new Error('Patient record not found');
      }
    } catch (err) {
      // Discard error if another request was initiated
      if (fetchRequestIdRef.current !== requestId) return;

      setPatientDetails(null);
      setIsVerified(false);
      setVerifiedPatientId('');

      const status = err.response?.status;
      const detail = err.response?.data?.detail;
      const detailMsg = typeof detail === 'string' ? detail : detail?.message;

      let userMsg = '';
      if (status === 404 || (detailMsg && detailMsg.toLowerCase().includes('not found'))) {
        userMsg = `Patient '${id}' not found in database.`;
      } else if (status === 401 || status === 403) {
        userMsg = 'Session unauthorized. Please log in again to access patient records.';
      } else if (err.code === 'ECONNABORTED' || err.message?.includes('timeout')) {
        userMsg = 'Patient lookup timed out. Please check your network connection and retry.';
      } else {
        userMsg = detailMsg || err.message || `Failed to fetch details for patient '${id}'.`;
      }

      setPatientError(userMsg);
      showError(userMsg);
    } finally {
      if (fetchRequestIdRef.current === requestId) {
        setFetchingPatient(false);
      }
    }
  };

  // Handle File Input
  const handleFileChange = (e) => {
    const file = e.target.files?.[0];
    if (file) {
      fileSelectionRevisionRef.current += 1;
      setSelectedFile(file);
      setValidationResult(null);
      setFileMeta({
        name: file.name,
        size: (file.size / (1024 * 1024)).toFixed(1) + ' MB',
        isValidated: false,
        validationStatus: 'PENDING_VALIDATION',
      });
    }
  };

  const handleValidateFile = async () => {
    const fileToValidate = selectedFile;

    if (!fileToValidate) {
      showError('Please upload or select a VCF file to validate.');
      return;
    }

    const fileRevisionAtValidationStart = fileSelectionRevisionRef.current;
    setValidatingFile(true);
    try {
      const res = await uploadAndValidateVcf(fileToValidate, { checkReference: true });
      if (fileSelectionRevisionRef.current !== fileRevisionAtValidationStart) return;
      setValidationResult(res);
      if (res && (res.validation || res.total_records !== undefined)) {
        const total = res.total_records !== undefined
          ? res.total_records
          : (res.validation?.total_variants !== undefined ? res.validation.total_variants : (res.records?.length || 0));
        const hasReferenceCheck = res.reference_genome_available === true;
        const hasReferenceMismatch = (res.records || []).some((record) =>
          ['MISMATCH', 'OUT_OF_BOUNDS'].includes(String(record.reference_status || '').toUpperCase()),
        );
        setFileMeta({
          name: fileToValidate.name,
          size: fileToValidate.size >= 1024 * 1024
            ? (fileToValidate.size / (1024 * 1024)).toFixed(1) + ' MB'
            : (fileToValidate.size / 1024).toFixed(1) + ' KB',
          isValidated: true,
          validationStatus: hasReferenceMismatch
            ? 'GRCh38 reference mismatch found'
            : hasReferenceCheck
              ? 'Validated against GRCh38'
              : 'VCF format valid; GRCh38 reference check unavailable',
        });
        showSuccess(`Validation successful: ${total} variants identified.`);
      } else {
        setFileMeta((prev) => ({ ...prev, isValidated: true, validationStatus: 'VALID' }));
        showSuccess('File validated successfully.');
      }
    } catch (err) {
      if (fileSelectionRevisionRef.current !== fileRevisionAtValidationStart) return;
      const errMsg = err.response?.data?.detail || err.message || 'File validation failed.';
      setFileMeta((prev) => ({
        ...prev,
        isValidated: false,
        validationStatus: 'INVALID',
      }));
      showError(errMsg);
    } finally {
      setValidatingFile(false);
    }
  };

  // Validation check before proceeding to analysis
  const canProceedToAnalysis = Boolean(
    isVerified &&
    patientDetails &&
    selectedFile &&
    patientIdInput.trim() &&
    patientIdInput.trim().toUpperCase() === verifiedPatientId.toUpperCase() &&
    !fetchingPatient &&
    !isSubmittingAnalysis
  );

  // Start Real Analysis Workflow
  const handleStartAnalysis = async () => {
    if (!canProceedToAnalysis || isSubmittingAnalysis) {
      if (!canProceedToAnalysis) {
        showError(!selectedFile
          ? 'Please upload or select a VCF file for this patient before proceeding to analysis.'
          : 'Please fetch and verify patient details before proceeding to analysis.');
      }
      return;
    }

    setIsSubmittingAnalysis(true);
    const now = new Date();
    const formattedDate = now.toLocaleString('en-GB', {
      day: '2-digit',
      month: 'short',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
      hour12: true,
    });

    let curValidation = validationResult;
    let curFile = selectedFile;

    // Analysis is only allowed for the file explicitly selected for this patient.

    if (!curValidation && curFile) {
      try {
        curValidation = await uploadAndValidateVcf(curFile, { checkReference: true });
        setValidationResult(curValidation);
      } catch (e) {
        setIsSubmittingAnalysis(false);
        showError(e.response?.data?.detail?.message || e.response?.data?.detail || e.message || 'VCF validation failed.');
        return;
      }
    }

    if (!curValidation?.success || !Array.isArray(curValidation.records) || curValidation.records.length === 0) {
      setIsSubmittingAnalysis(false);
      showError('The selected VCF did not contain any parseable variant records. No analysis report was created.');
      return;
    }

    setCurrentStep(2); // Switch to Screen 3 only after the selected VCF has parsed successfully.

    let vcfContentBase64 = null;
    if (curFile) {
      try {
        const fileBytes = new Uint8Array(await curFile.arrayBuffer());
        let binaryContent = '';
        const base64ChunkSize = 0x8000;
        for (let offset = 0; offset < fileBytes.length; offset += base64ChunkSize) {
          binaryContent += String.fromCharCode(...fileBytes.subarray(offset, offset + base64ChunkSize));
        }
        vcfContentBase64 = btoa(binaryContent);
      } catch (e) {
        setIsSubmittingAnalysis(false);
        setCurrentStep(1);
        showError('Could not read the selected VCF file. Select it again before analysis.');
        return;
      }
    }
    if (typeof vcfContentBase64 !== 'string' || !vcfContentBase64) {
      setIsSubmittingAnalysis(false);
      setCurrentStep(1);
      showError('The selected VCF file could not be read. No analysis report was created.');
      return;
    }

    let parsedRecords = curValidation.records;
    const annotatedList = Array(parsedRecords.length).fill(null);
    const annotationErrors = new Map();
    const annotationBatchSize = 50;
    for (let start = 0; start < parsedRecords.length; start += annotationBatchSize) {
      const batch = parsedRecords.slice(start, start + annotationBatchSize);
      try {
        const annRes = await annotateVariants(batch, { assembly: 'GRCh38' });
        if (!Array.isArray(annRes?.results) || annRes.results.length !== batch.length) {
          throw new Error('Annotation service returned an incomplete result batch.');
        }
        annRes.results.forEach((result, batchIndex) => {
          annotatedList[start + batchIndex] = result;
        });
      } catch (annErr) {
        const message = annErr.response?.data?.detail?.message || annErr.response?.data?.detail || annErr.message || 'Annotation service unavailable.';
        console.warn(`Variant annotation batch ${start + 1}-${start + batch.length} failed:`, annErr);
        batch.forEach((_, batchIndex) => annotationErrors.set(start + batchIndex, String(message)));
      }
    }

    const actualRecords = (parsedRecords || []).map((rec, idx) => {
      const annItem = annotatedList[idx];
      const ann = annItem?.annotation || {
        annotation_status: annotationErrors.has(idx) ? 'FAILED' : 'UNANNOTATED',
        warnings: annotationErrors.has(idx) ? [annotationErrors.get(idx)] : ['No annotation result was returned for this variant.'],
        clinvar: null,
        local_knowledge: null,
        sources: [],
      };
      const prio = annItem?.prioritization || {};

      const gene = ann.gene?.symbol || rec.gene || rec.info?.GENE || null;
      const clnsig = prio.clinical_significance || ann.clinvar?.clinical_significance || ann.clinical_significance || rec.clinical_significance || rec.info?.CLNSIG || null;
      const tier = prio.priority_category || rec.priority_tier || 'STANDARD';
      const chrom = ann.chrom || rec.chrom;
      const pos = ann.pos || rec.pos;
      const ref = ann.ref || rec.ref;
      const alt = ann.alt || rec.alt;
      const clinvarId = ann.clinvar?.variation_id || ann.clinvar?.accession || rec.clinvar_id || null;
      const clinvarStars = ann.clinvar?.review_stars ?? rec.clinvar_stars ?? 0;

      return {
        ...rec,
        chromosome: chrom,
        position: pos,
        ref,
        alt,
        gene: gene,
        clinical_significance: clnsig,
        priority_tier: tier,
        clinvar_id: clinvarId,
        clinvar_stars: clinvarStars,
        variant_name: rec.id && rec.id !== '.' ? rec.id : `${chrom}:${pos}_${ref}>${alt}`,
        annotation: ann,
        annotation_status: ann.annotation_status || (annItem ? 'UNANNOTATED' : 'FAILED'),
        prioritization: prio,
        sources: annItem?.sources || ann.sources || [],
        conflicts: annItem?.conflicts || prio.conflicting_evidence || [],
        limitations: annItem?.limitations || prio.limitations || [],
        acmg_rules: prio.priority_reasons || [],
      };
    });

    // Run production CNN sequence inference for genuine variant sequence windows
    let cnnOutputs = [];
    try {
      if (actualRecords.length > 0) {
        const cnnRes = await analyzeVariantCnn(actualRecords);
        if (cnnRes && Array.isArray(cnnRes.results)) {
          cnnOutputs = cnnRes.results;
        }
      }
    } catch (cnnErr) {
      console.warn('CNN analysis service call warning:', cnnErr);
    }

    const recordsWithCnn = actualRecords.map((rec, idx) => {
      const cnnItem = cnnOutputs[idx] || (cnnOutputs.find(c => c.variant_metadata?.variant_id === rec.variant_name || (c.variant_metadata?.chrom === rec.chromosome && String(c.variant_metadata?.pos) === String(rec.position))));
      return {
        ...rec,
        cnn_analysis: cnnItem || rec.cnn_analysis || null,
      };
    });

    const actualTotal = curValidation?.total_records ?? (curValidation?.validation?.total_variants ?? recordsWithCnn.length);
    const highPriority = recordsWithCnn.filter(r => (r.priority_tier || '').toUpperCase().includes('HIGH')).length;
    const standard = recordsWithCnn.filter(r => (r.priority_tier || '').toUpperCase().includes('STANDARD')).length;
    const uncertain = recordsWithCnn.filter(r => (r.priority_tier || '').toUpperCase().includes('UNCERTAIN')).length;
    const pathogenic = recordsWithCnn.filter(r => (r.clinical_significance || '').toLowerCase().includes('pathogenic')).length;
    const filteredOut = Math.max(0, actualTotal - recordsWithCnn.length);

    setAnalysisMetrics((prev) => ({
      ...prev,
      startedAt: formattedDate,
      totalVariants: actualTotal ? actualTotal.toLocaleString() : (prev.totalVariants || '0'),
      highPriority: highPriority.toLocaleString(),
      standardVariants: standard.toLocaleString(),
      filteredOut: filteredOut.toLocaleString(),
      currentStepText: 'Phenotype matching & CNN inference',
      statusText: 'In Progress',
    }));

    // Perform actual persistence in database associated strictly with the verified patient
    let createdCaseId = null;
    const hasIncompleteAnnotations = recordsWithCnn.some((record) =>
      (record.annotation_status || record.annotation?.annotation_status || '').toUpperCase() !== 'ANNOTATED',
    );
    try {
      const saveRes = await saveVcfCase({
        patient_id: patientDetails.patient_id,
        vcf_filename: curFile.name,
        vcf_content_base64: vcfContentBase64,
        reference_assembly: 'GRCh38',
        analysis_status: hasIncompleteAnnotations ? 'partial' : 'completed',
        is_partial: hasIncompleteAnnotations,
        total_variants: actualTotal,
        summary_counts: {
          total_records_read: curValidation?.total_records ?? actualTotal,
          records_parsed: curValidation?.records?.length ?? recordsWithCnn.length,
          records_validated: curValidation?.valid_records_count ?? recordsWithCnn.length,
          rejected_count: Math.max(0, (curValidation?.total_records ?? 0) - (curValidation?.valid_records_count ?? recordsWithCnn.length)),
          skipped_count: 0,
          snv_count: curValidation?.snv_count ?? recordsWithCnn.filter(r => (r.variant_type || 'SNV').toUpperCase() === 'SNV').length,
          indel_count: curValidation?.indel_count ?? recordsWithCnn.filter(r => ['INDEL', 'INSERTION', 'DELETION'].includes((r.variant_type || '').toUpperCase())).length,
          multiallelic_count: curValidation?.multiallelic_count ?? recordsWithCnn.filter(r => r.is_multiallelic).length,
          high_priority: highPriority,
          standard: standard,
          uncertain: uncertain,
          pathogenic: pathogenic,
          filtered_out: filteredOut,
          errors: curValidation?.errors || [],
          warnings: curValidation?.warnings || [],
        },
        results: recordsWithCnn,
        clinical_notes: `Consistent with genomic evaluation for ${patientDetails.full_name} (${patientDetails.patient_id}). Indication: ${patientDetails.clinical_indication || patientDetails.reason_for_testing}.`,
        snapshot: {
          patient_id: patientDetails.patient_id,
          patient_name: patientDetails.full_name,
          clinical_indication: patientDetails.clinical_indication || patientDetails.reason_for_testing,
        },
      });

      if (!saveRes?.case_id) throw new Error('The case API did not return a saved case ID.');
      createdCaseId = saveRes.case_id;
      setAnalysisMetrics((prev) => ({ ...prev, caseId: saveRes.case_id }));
    } catch (e) {
      console.error('Case persistence failed:', e);
      setIsSubmittingAnalysis(false);
      setCurrentStep(1);
      showError(e.response?.data?.detail?.message || e.response?.data?.detail || e.message || 'The analysis could not be saved. No report was opened.');
      return;
    }

    // Advance timeline through realistic steps
    setTimeout(() => {
      setProgressStage(5);
      setAnalysisMetrics((prev) => ({
        ...prev,
        currentStepText: 'Generating analysis report',
      }));
    }, 2500);

    setTimeout(() => {
      setProgressStage(6); // 100% complete
      setAnalysisComplete(true);
      setIsSubmittingAnalysis(false);
      setAnalysisMetrics((prev) => ({
        ...prev,
        statusText: 'Completed',
        currentStepText: 'Analysis Completed',
        estimatedTime: '0 seconds remaining',
      }));

      // Open report automatically in a new tab/window as requested
      const reportUrl = `/report/${createdCaseId}`;
      window.open(reportUrl, '_blank');
      showSuccess(`Analysis complete! Report ${createdCaseId} opened in a new tab.`);
    }, 4500);
  };

  return (
    <AppLayout>
      <div className="max-w-4xl mx-auto space-y-5">
        {/* ======================================================== */}
        {/* SCREEN 2: New Analysis (Upload Page)                      */}
        {/* ======================================================== */}
        {currentStep === 1 && (
          <>
            {/* 3-Step Stepper Header */}
            <div className="flex items-center justify-between max-w-xl mx-auto py-2">
              <div className="flex items-center gap-2">
                <div className="w-6 h-6 rounded-full bg-gradient-to-r from-[#19E6E6] to-[#0E9F9A] text-[#04151D] flex items-center justify-center text-[10px] font-bold shadow-[0_0_10px_rgba(25,230,230,0.3)]">
                  1
                </div>
                <span className="text-xs font-semibold text-[#19E6E6]">Patient Lookup</span>
              </div>
              <div className="flex-1 h-px bg-[rgba(147,231,231,0.2)] mx-4" />
              <div className="flex items-center gap-2">
                <div className="w-6 h-6 rounded-full border border-[rgba(147,231,231,0.2)] text-[#A9C2C4] flex items-center justify-center text-[10px] font-bold bg-[#04151D]/60">
                  2
                </div>
                <span className="text-xs font-medium text-[#A9C2C4]">Upload VCF</span>
              </div>
              <div className="flex-1 h-px bg-[rgba(147,231,231,0.2)] mx-4" />
              <div className="flex items-center gap-2">
                <div className="w-6 h-6 rounded-full border border-[rgba(147,231,231,0.2)] text-[#A9C2C4] flex items-center justify-center text-[10px] font-bold bg-[#04151D]/60">
                  3
                </div>
                <span className="text-xs font-medium text-[#A9C2C4]">Confirm & Analyze</span>
              </div>
            </div>

            {/* Card 1: Enter Patient ID */}
            <div className="glass-panel p-5 border border-[rgba(147,231,231,0.2)] shadow-lg">
              <label className="block text-xs font-bold text-[#E7F4F4] mb-2">
                Enter Patient ID
              </label>
              <div className="flex items-center gap-2 max-w-md">
                <input
                  type="text"
                  value={patientIdInput}
                  onChange={handlePatientIdChange}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter') {
                      e.preventDefault();
                      handleFetchPatient();
                    }
                  }}
                  placeholder="e.g. PAT-2026-0001"
                  className="flex-1 text-xs glass-input rounded-xl px-3.5 py-2 text-[#E7F4F4] placeholder-[#A9C2C4]/60 focus:outline-none"
                />
                <button
                  type="button"
                  onClick={() => handleFetchPatient()}
                  disabled={fetchingPatient}
                  className="bg-gradient-to-r from-[#19E6E6] to-[#0E9F9A] hover:from-[#21f5f5] hover:to-[#0f766e] text-[#04151D] text-xs font-bold px-4 py-2 rounded-xl flex items-center gap-1.5 shadow-[0_0_12px_rgba(25,230,230,0.25)] hover:shadow-[0_0_18px_rgba(25,230,230,0.4)] transition-all cursor-pointer disabled:opacity-50"
                >
                  <Search className="w-3.5 h-3.5 text-[#04151D]" />
                  {fetchingPatient ? 'Fetching...' : 'Fetch Details'}
                </button>
              </div>
            </div>

            {/* Card 2: Patient Details (Retrieved from database) */}
            <div className="glass-panel p-5 border border-[rgba(147,231,231,0.2)] shadow-lg">
              <div className="flex flex-wrap items-center justify-between gap-2.5 pb-3 mb-3.5 border-b border-[rgba(147,231,231,0.15)]">
                <div className="flex flex-wrap items-center gap-2 sm:gap-2.5">
                  <h2 className="text-xs font-bold text-[#E7F4F4] flex flex-wrap items-center gap-1.5">
                    <span>Patient Details</span>
                    <span className="font-normal text-[#A9C2C4]/70 text-[11px]">(Retrieved from database)</span>
                  </h2>
                  {isVerified && patientDetails && (
                    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-semibold bg-emerald-500/15 text-emerald-300 border border-emerald-500/30">
                      <CheckCircle2 className="w-3 h-3 text-emerald-400" /> Verified
                    </span>
                  )}
                </div>
                {isVerified && patientDetails && (
                  <button
                    type="button"
                    onClick={() => setIsEditingPatient(!isEditingPatient)}
                    className="text-[11px] text-[#19E6E6] hover:text-[#A5F3F3] font-medium transition-colors cursor-pointer"
                  >
                    {isEditingPatient ? 'Done' : 'Edit only if needed'}
                  </button>
                )}
              </div>

              {/* State 1: Fetching in progress */}
              {fetchingPatient && (
                <div className="py-8 text-center text-[#A9C2C4] text-xs flex items-center justify-center gap-2">
                  <RotateCw className="w-4 h-4 text-[#19E6E6] animate-spin" />
                  <span>Fetching patient profile from laboratory database...</span>
                </div>
              )}

              {/* State 2: Error (e.g. 404 Patient not found) */}
              {!fetchingPatient && patientError && (
                <div className="p-3.5 rounded-lg bg-rose-500/10 border border-rose-500/30 text-rose-200 text-xs flex items-start gap-2.5">
                  <AlertCircle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />
                  <div>
                    <p className="font-semibold text-rose-100">{patientError}</p>
                    <p className="text-[11px] text-rose-300/80 mt-0.5">
                      Please check the Patient ID and try again, or browse existing patients in the Patient Database.
                    </p>
                  </div>
                </div>
              )}

              {/* State 3: Empty / Not yet verified */}
              {!fetchingPatient && !patientError && !patientDetails && (
                <div className="py-7 text-center text-[#A9C2C4] text-xs">
                  <User className="w-7 h-7 text-[#A9C2C4]/40 mx-auto mb-1.5" />
                  <p className="font-medium text-[#E7F4F4]">No Patient Verified</p>
                  <p className="text-[11px] text-[#A9C2C4]/70 mt-0.5">
                    Enter a Patient ID above and click <span className="font-semibold text-[#19E6E6]">Fetch Details</span> to load and verify patient data before analysis.
                  </p>
                </div>
              )}

              {/* State 4: Verified Patient Details */}
              {!fetchingPatient && !patientError && patientDetails && (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-y-4 gap-x-6 lg:gap-x-10 text-xs">
                  {/* Left Column: Name, Patient ID, Date of Birth, Sex, Reason for Testing */}
                  <div className="space-y-3">
                    <div className="grid grid-cols-[125px_1fr] sm:grid-cols-[135px_1fr] gap-x-3 items-start">
                      <span className="text-[#A9C2C4] font-normal leading-relaxed select-none">Name</span>
                      <div className="text-[#E7F4F4] font-medium leading-relaxed min-w-0 break-words">
                        {patientDetails.full_name || '—'}
                      </div>
                    </div>

                    <div className="grid grid-cols-[125px_1fr] sm:grid-cols-[135px_1fr] gap-x-3 items-start">
                      <span className="text-[#A9C2C4] font-normal leading-relaxed select-none">Patient ID</span>
                      <div className="min-w-0 leading-relaxed">
                        <span className="text-[#19E6E6] font-mono font-medium whitespace-nowrap max-sm:whitespace-normal max-sm:break-all">
                          {patientDetails.patient_id}
                        </span>
                      </div>
                    </div>

                    <div className="grid grid-cols-[125px_1fr] sm:grid-cols-[135px_1fr] gap-x-3 items-start">
                      <span className="text-[#A9C2C4] font-normal leading-relaxed select-none">Date of Birth</span>
                      <div className="text-[#E7F4F4] font-medium leading-relaxed min-w-0 break-words">
                        {patientDetails.dob_display || patientDetails.dob || 'Not specified'}
                      </div>
                    </div>

                    <div className="grid grid-cols-[125px_1fr] sm:grid-cols-[135px_1fr] gap-x-3 items-start">
                      <span className="text-[#A9C2C4] font-normal leading-relaxed select-none">Sex</span>
                      <div className="text-[#E7F4F4] font-medium leading-relaxed min-w-0 break-words">
                        {patientDetails.gender || 'Not specified'}
                      </div>
                    </div>

                    <div className="grid grid-cols-[125px_1fr] sm:grid-cols-[135px_1fr] gap-x-3 items-start">
                      <span className="text-[#A9C2C4] font-normal leading-relaxed select-none">Reason for Testing</span>
                      <div className="min-w-0 break-words leading-relaxed">
                        {isEditingPatient ? (
                          <input
                            type="text"
                            value={patientDetails.reason_for_testing || ''}
                            onChange={(e) =>
                              setPatientDetails((prev) => ({
                                ...prev,
                                reason_for_testing: e.target.value,
                                clinical_indication: e.target.value,
                              }))
                            }
                            className="w-full text-xs glass-input rounded px-2.5 py-1 text-[#E7F4F4] bg-[#04151D]/80 border border-[rgba(147,231,231,0.25)] focus:border-[#19E6E6] focus:outline-none"
                          />
                        ) : (
                          <span className="text-[#E7F4F4] font-medium">
                            {patientDetails.reason_for_testing || patientDetails.clinical_indication || 'Not specified'}
                          </span>
                        )}
                      </div>
                    </div>
                  </div>

                  {/* Right Column: Symptoms, Family History, Referring Doctor, Sample Collected, Sequencing Date */}
                  <div className="space-y-3">
                    <div className="grid grid-cols-[125px_1fr] sm:grid-cols-[135px_1fr] gap-x-3 items-start">
                      <span className="text-[#A9C2C4] font-normal leading-relaxed select-none">Symptoms</span>
                      <div className="text-[#E7F4F4] font-medium leading-relaxed min-w-0 break-words">
                        {patientDetails.symptoms || 'None documented'}
                      </div>
                    </div>

                    <div className="grid grid-cols-[125px_1fr] sm:grid-cols-[135px_1fr] gap-x-3 items-start">
                      <span className="text-[#A9C2C4] font-normal leading-relaxed select-none">Family History</span>
                      <div className="text-[#E7F4F4] font-medium leading-relaxed min-w-0 break-words">
                        {patientDetails.family_history || 'No documented family history'}
                      </div>
                    </div>

                    <div className="grid grid-cols-[125px_1fr] sm:grid-cols-[135px_1fr] gap-x-3 items-start">
                      <span className="text-[#A9C2C4] font-normal leading-relaxed select-none">Referring Doctor</span>
                      <div className="min-w-0 break-words leading-relaxed">
                        {isEditingPatient ? (
                          <input
                            type="text"
                            value={patientDetails.referring_doctor || ''}
                            onChange={(e) =>
                              setPatientDetails((prev) => ({
                                ...prev,
                                referring_doctor: e.target.value,
                              }))
                            }
                            className="w-full text-xs glass-input rounded px-2.5 py-1 text-[#E7F4F4] bg-[#04151D]/80 border border-[rgba(147,231,231,0.25)] focus:border-[#19E6E6] focus:outline-none"
                          />
                        ) : (
                          <span className="text-[#E7F4F4] font-medium">
                            {patientDetails.referring_doctor || 'Dr. Unassigned (Internal)'}
                          </span>
                        )}
                      </div>
                    </div>

                    <div className="grid grid-cols-[125px_1fr] sm:grid-cols-[135px_1fr] gap-x-3 items-start">
                      <span className="text-[#A9C2C4] font-normal leading-relaxed select-none">Sample Collected</span>
                      <div className="text-[#E7F4F4] font-medium leading-relaxed min-w-0 break-words">
                        {patientDetails.sample_collected || 'Not specified'}
                      </div>
                    </div>

                    <div className="grid grid-cols-[125px_1fr] sm:grid-cols-[135px_1fr] gap-x-3 items-start">
                      <span className="text-[#A9C2C4] font-normal leading-relaxed select-none">Sequencing Date</span>
                      <div className="text-[#E7F4F4] font-medium leading-relaxed min-w-0 break-words">
                        {patientDetails.sequencing_date || 'Not specified'}
                      </div>
                    </div>
                  </div>
                </div>
              )}
            </div>

            {/* Card 3: Upload VCF File */}
            <div className="glass-panel p-5 border border-[rgba(147,231,231,0.2)] shadow-lg">
              <div className="flex items-center gap-2 mb-3">
                <UploadCloud className="w-4 h-4 text-[#19E6E6]" />
                <h2 className="text-xs font-bold text-[#E7F4F4]">Upload VCF File</h2>
              </div>

              {/* Drag & Drop Zone */}
              <div
                onClick={() => fileInputRef.current?.click()}
                className="border-2 border-dashed border-[rgba(147,231,231,0.25)] hover:border-[#19E6E6] rounded-2xl p-7 text-center bg-[#04151D]/60 hover:bg-[#04151D]/80 backdrop-blur-md transition-all cursor-pointer shadow-[0_0_15px_rgba(25,230,230,0.04)] hover:shadow-[0_0_20px_rgba(25,230,230,0.12)] group"
              >
                <div className="w-12 h-12 rounded-2xl bg-[#092629] border border-[#19E6E6]/30 flex items-center justify-center text-[#19E6E6] mx-auto mb-2 group-hover:scale-105 transition-transform shadow-[0_0_12px_rgba(25,230,230,0.15)]">
                  <UploadCloud className="w-6 h-6" />
                </div>
                <p className="text-xs text-[#E7F4F4] font-semibold">
                  Drag and drop your VCF file here or <span className="text-[#19E6E6] underline font-bold">Choose File</span>
                </p>
                <p className="text-[10px] text-[#A9C2C4]/70 mt-1">
                  Supported formats: .vcf, .vcf.gz | Max size: 200 MB
                </p>
                <input
                  type="file"
                  ref={fileInputRef}
                  onChange={handleFileChange}
                  accept=".vcf,.gz,.vcf.gz"
                  className="hidden"
                />
              </div>

              {/* Selected File Details Row */}
              <div className="mt-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3 p-3.5 glass-panel-subtle rounded-xl border border-[rgba(147,231,231,0.15)] bg-[#04151D]/40">
                <div className="flex items-center gap-2.5">
                  <div className="p-2 rounded-lg bg-[#092629] text-[#19E6E6] border border-[#19E6E6]/30 shadow-xs">
                    <FileText className="w-4 h-4" />
                  </div>
                  <div>
                    <div className="flex items-center gap-2">
                  <span className="text-xs font-bold text-[#E7F4F4]">{fileMeta?.name || 'No VCF selected'}</span>
                      {fileMeta?.isValidated && (
                        <span className="inline-flex items-center gap-1 text-[10px] font-bold text-emerald-300 bg-emerald-500/15 px-2 py-0.5 rounded-full border border-emerald-500/30">
                          <CheckCircle2 className="w-3 h-3 text-emerald-400" /> Validated
                        </span>
                      )}
                    </div>
                    <span className="text-[10px] text-[#A9C2C4] font-medium">{fileMeta?.size || ''}</span>
                  </div>
                </div>

                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={handleValidateFile}
                    disabled={validatingFile}
                    className="bg-gradient-to-r from-[#19E6E6] to-[#0E9F9A] hover:from-[#21f5f5] hover:to-[#0f766e] text-[#04151D] text-xs font-bold px-4 py-2 rounded-xl transition-all shadow-sm cursor-pointer disabled:opacity-50"
                  >
                    {validatingFile ? 'Validating...' : 'Validate File'}
                  </button>
                </div>
              </div>
            </div>

            {/* Bottom Actions */}
            <div className="flex flex-col items-center gap-3 pt-2 pb-24">
              <div className="text-[11px] text-[#A9C2C4] text-center">
                {!canProceedToAnalysis && (
                  <span className="text-amber-200 flex items-center gap-1.5 font-semibold bg-amber-500/10 border border-amber-500/30 px-3 py-1.5 rounded-lg shadow-xs">
                    <AlertCircle className="w-3.5 h-3.5 shrink-0 text-amber-400" />
                    {!patientDetails
                      ? 'Please enter and verify a Patient ID to proceed'
                      : !selectedFile
                        ? 'Upload a VCF file for this patient to proceed'
                        : 'Patient ID was modified — click Fetch Details to verify'}
                  </span>
                )}
              </div>
              <button
                type="button"
                onClick={handleStartAnalysis}
                disabled={!canProceedToAnalysis}
                title={!canProceedToAnalysis
                  ? (!selectedFile ? 'Upload a VCF file for this patient before proceeding.' : 'Please fetch and verify patient details before proceeding.')
                  : ''}
                className={`text-xs font-bold px-6 py-2.5 rounded-xl flex items-center justify-center gap-2 shadow-sm transition-all ${
                  canProceedToAnalysis
                    ? 'bg-gradient-to-r from-[#19E6E6] via-[#0E9F9A] to-[#0891b2] hover:from-[#21f5f5] hover:to-[#0f766e] text-[#04151D] cursor-pointer shadow-[0_0_16px_rgba(25,230,230,0.3)] hover:shadow-[0_0_24px_rgba(25,230,230,0.45)]'
                    : 'bg-[#04151D]/60 text-[#A9C2C4]/40 cursor-not-allowed border border-[rgba(147,231,231,0.1)]'
                }`}
              >
                Next: Analyze <ArrowRight className="w-3.5 h-3.5" />
              </button>
            </div>
          </>
        )}

        {/* ======================================================== */}
        {/* SCREEN 3: Analysis Progress Page                          */}
        {/* ======================================================== */}
        {currentStep === 2 && (
          <div className="space-y-4">
            {/* Header */}
            <div>
              <h1 className="text-lg font-bold text-[#E7F4F4] flex items-center gap-2">
                <span>Analyzing:</span>
                <span className="text-[#19E6E6] font-mono whitespace-nowrap max-sm:whitespace-normal max-sm:break-all">
                  {patientDetails?.patient_id || verifiedPatientId || 'Patient'}
                </span>
              </h1>
              <p className="text-xs text-[#A9C2C4] font-mono mt-0.5">
                {fileMeta?.name || 'No VCF selected'}{fileMeta?.size ? ` (${fileMeta.size})` : ''}
              </p>
            </div>

            {/* Vertical Progress Timeline Card */}
            <div className="glass-panel p-5 space-y-4 border border-[rgba(147,231,231,0.2)] shadow-lg">
              {/* Step 1 */}
              <div>
                <div className="flex items-center justify-between text-xs mb-1.5">
                  <div className="flex items-center gap-2">
                    <div className="w-5 h-5 rounded-full bg-gradient-to-r from-[#19E6E6] to-[#0E9F9A] text-[#04151D] flex items-center justify-center text-[10px] font-bold shadow-[0_0_6px_rgba(25,230,230,0.3)]">
                      1
                    </div>
                    <span className="font-semibold text-[#E7F4F4]">Validating VCF file</span>
                  </div>
                  <span className="inline-block px-2 py-0.5 rounded-full text-[10px] font-semibold bg-emerald-500/15 text-emerald-300 border border-emerald-500/30">
                    Completed
                  </span>
                </div>
                <div className="w-full bg-[#04151D] rounded-full h-1.5 overflow-hidden border border-[rgba(147,231,231,0.15)]">
                  <div className="bg-gradient-to-r from-[#19E6E6] to-[#0E9F9A] h-1.5 rounded-full w-full shadow-[0_0_8px_#19E6E6]" />
                </div>
              </div>

              {/* Step 2 */}
              <div>
                <div className="flex items-center justify-between text-xs mb-1.5">
                  <div className="flex items-center gap-2">
                    <div className="w-5 h-5 rounded-full bg-gradient-to-r from-[#19E6E6] to-[#0E9F9A] text-[#04151D] flex items-center justify-center text-[10px] font-bold shadow-[0_0_6px_rgba(25,230,230,0.3)]">
                      2
                    </div>
                    <span className="font-semibold text-[#E7F4F4]">Annotating variants</span>
                  </div>
                  <span className="inline-block px-2 py-0.5 rounded-full text-[10px] font-semibold bg-emerald-500/15 text-emerald-300 border border-emerald-500/30">
                    Completed
                  </span>
                </div>
                <div className="w-full bg-[#04151D] rounded-full h-1.5 overflow-hidden border border-[rgba(147,231,231,0.15)]">
                  <div className="bg-gradient-to-r from-[#19E6E6] to-[#0E9F9A] h-1.5 rounded-full w-full shadow-[0_0_8px_#19E6E6]" />
                </div>
              </div>

              {/* Step 3 */}
              <div>
                <div className="flex items-center justify-between text-xs mb-1.5">
                  <div className="flex items-center gap-2">
                    <div className="w-5 h-5 rounded-full bg-gradient-to-r from-[#19E6E6] to-[#0E9F9A] text-[#04151D] flex items-center justify-center text-[10px] font-bold shadow-[0_0_6px_rgba(25,230,230,0.3)]">
                      3
                    </div>
                    <span className="font-semibold text-[#E7F4F4]">Retrieving clinical evidence</span>
                  </div>
                  <span className="inline-block px-2 py-0.5 rounded-full text-[10px] font-semibold bg-emerald-500/15 text-emerald-300 border border-emerald-500/30">
                    Completed
                  </span>
                </div>
                <div className="w-full bg-[#04151D] rounded-full h-1.5 overflow-hidden border border-[rgba(147,231,231,0.15)]">
                  <div className="bg-gradient-to-r from-[#19E6E6] to-[#0E9F9A] h-1.5 rounded-full w-full shadow-[0_0_8px_#19E6E6]" />
                </div>
              </div>

              {/* Step 4 */}
              <div>
                <div className="flex items-center justify-between text-xs mb-1.5">
                  <div className="flex items-center gap-2">
                    <div className="w-5 h-5 rounded-full bg-[#0E9F9A] text-[#04151D] flex items-center justify-center text-[10px] font-bold shadow-[0_0_8px_#19E6E6]">
                      4
                    </div>
                    <span className="font-semibold text-[#E7F4F4]">Matching with patient phenotype</span>
                  </div>
                  <span
                    className={`inline-block px-2 py-0.5 rounded-full text-[10px] font-semibold ${
                      progressStage >= 5
                        ? 'bg-emerald-500/15 text-emerald-300 border border-emerald-500/30'
                        : 'bg-cyan-500/15 text-cyan-300 border border-cyan-500/30 animate-pulse'
                    }`}
                  >
                    {progressStage >= 5 ? 'Completed' : 'In Progress'}
                  </span>
                </div>
                <div className="w-full bg-[#04151D] rounded-full h-1.5 overflow-hidden border border-[rgba(147,231,231,0.15)]">
                  <div
                    className="bg-gradient-to-r from-[#19E6E6] to-[#0891b2] h-1.5 rounded-full transition-all duration-500 shadow-[0_0_8px_#19E6E6]"
                    style={{ width: progressStage >= 5 ? '100%' : '60%' }}
                  />
                </div>
              </div>

              {/* Step 5 */}
              <div>
                <div className="flex items-center justify-between text-xs mb-1.5">
                  <div className="flex items-center gap-2">
                    <div className="w-5 h-5 rounded-full border border-[rgba(147,231,231,0.2)] bg-[#04151D]/60 text-[#A9C2C4] flex items-center justify-center text-[10px] font-bold">
                      5
                    </div>
                    <span className="font-semibold text-[#E7F4F4]">Generating analysis report</span>
                  </div>
                  <span
                    className={`inline-block px-2 py-0.5 rounded-full text-[10px] font-semibold ${
                      progressStage >= 6
                        ? 'bg-emerald-500/15 text-emerald-300 border border-emerald-500/30'
                        : progressStage === 5
                        ? 'bg-cyan-500/15 text-cyan-300 border border-cyan-500/30 animate-pulse'
                        : 'bg-[rgba(16,54,56,0.6)] text-[#A9C2C4] border border-[rgba(147,231,231,0.2)]'
                    }`}
                  >
                    {progressStage >= 6 ? 'Completed' : progressStage === 5 ? 'In Progress' : 'Pending'}
                  </span>
                </div>
                <div className="w-full bg-[#04151D] rounded-full h-1.5 overflow-hidden border border-[rgba(147,231,231,0.15)]">
                  <div
                    className="bg-gradient-to-r from-[#19E6E6] to-[#0E9F9A] h-1.5 rounded-full transition-all duration-500 shadow-[0_0_8px_#19E6E6]"
                    style={{ width: progressStage >= 6 ? '100%' : progressStage === 5 ? '50%' : '0%' }}
                  />
                </div>
              </div>
            </div>

            {/* Analysis Details Panel */}
            <div className="glass-panel p-5 border border-[rgba(147,231,231,0.2)] shadow-lg">
              <h2 className="text-xs font-bold text-[#E7F4F4] pb-2 mb-3 border-b border-[rgba(147,231,231,0.15)]">
                Analysis Details
              </h2>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-y-2 gap-x-8 text-xs">
                {/* Left Column */}
                <div className="space-y-2">
                  <div className="flex">
                    <span className="w-40 text-[#A9C2C4] font-normal">Total variants</span>
                    <span className="text-[#E7F4F4] font-semibold">{analysisMetrics.totalVariants}</span>
                  </div>
                  <div className="flex">
                    <span className="w-40 text-[#A9C2C4] font-normal">High priority variants</span>
                    <span className="text-[#E7F4F4] font-semibold">{analysisMetrics.highPriority}</span>
                  </div>
                  <div className="flex">
                    <span className="w-40 text-[#A9C2C4] font-normal">Standard variants</span>
                    <span className="text-[#E7F4F4] font-semibold">{analysisMetrics.standardVariants}</span>
                  </div>
                  <div className="flex">
                    <span className="w-40 text-[#A9C2C4] font-normal">Filtered out</span>
                    <span className="text-[#E7F4F4] font-semibold">{analysisMetrics.filteredOut}</span>
                  </div>
                </div>

                {/* Right Column */}
                <div className="space-y-2">
                  <div className="flex">
                    <span className="w-40 text-[#A9C2C4] font-normal">Started at</span>
                    <span className="text-[#E7F4F4] font-medium">{analysisMetrics.startedAt}</span>
                  </div>
                  <div className="flex">
                    <span className="w-40 text-[#A9C2C4] font-normal">Estimated time</span>
                    <span className="text-[#E7F4F4] font-medium">{analysisMetrics.estimatedTime}</span>
                  </div>
                  <div className="flex">
                    <span className="w-40 text-[#A9C2C4] font-normal">Current step</span>
                    <span className="text-[#E7F4F4] font-medium">{analysisMetrics.currentStepText}</span>
                  </div>
                  <div className="flex">
                    <span className="w-40 text-[#A9C2C4] font-normal">Status</span>
                    <span className="text-[#19E6E6] font-bold">{analysisMetrics.statusText}</span>
                  </div>
                </div>
              </div>
            </div>

            {/* Bottom Info Banner */}
            <div className="glass-panel-subtle border-l-4 border-l-[#19E6E6] text-[#A9C2C4] text-xs p-3.5 flex items-center justify-between gap-2 shadow-lg border border-[rgba(147,231,231,0.15)] bg-[#04151D]/60">
              <div className="flex items-center gap-2">
                <Info className="w-4 h-4 text-[#19E6E6] shrink-0" />
                <span>
                  You can continue using the application. The report will open in a new tab once the analysis is complete.
                </span>
              </div>
              {analysisComplete && (
                <div className="flex items-center gap-2 shrink-0">
                  <button
                    onClick={handleResetForNewAnalysis}
                    className="bg-[#04151D]/80 hover:bg-[#19E6E6]/10 border border-[rgba(147,231,231,0.2)] text-[#E7F4F4] text-xs font-semibold px-3 py-1.5 rounded-lg flex items-center gap-1.5 cursor-pointer shadow-xs transition-colors"
                  >
                    Analyze Another Sample
                  </button>
                  <button
                    onClick={() => window.open(`/report/${analysisMetrics.caseId}`, '_blank')}
                    className="bg-gradient-to-r from-[#19E6E6] to-[#0E9F9A] hover:from-[#21f5f5] text-[#04151D] text-xs font-bold px-3.5 py-1.5 rounded-lg flex items-center gap-1.5 cursor-pointer shadow-[0_0_12px_rgba(25,230,230,0.25)] transition-all"
                  >
                    View Report <ArrowRight className="w-3.5 h-3.5 text-[#04151D]" />
                  </button>
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    </AppLayout>
  );
}
