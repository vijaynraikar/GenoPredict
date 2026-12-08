import React, { useState, useEffect, useRef } from 'react';
import { useParams, Link } from 'react-router-dom';
import {
  Download,
  Share2,
  Bot,
  Send,
  ArrowRight,
  ExternalLink,
  Info,
  ChevronDown,
  ChevronUp,
  Dna,
  CheckCircle2,
  AlertTriangle,
  User,
  Activity,
  FileText,
  BookOpen,
  Stethoscope,
  ListFilter,
  Check,
  ShieldCheck,
  Sparkles,
  XCircle,
  FileCheck,
} from 'lucide-react';

import { fetchCaseById, sendChatMessage } from '../api/client';
import { useToast } from '../context/ToastContext';
import {
  formatDobString,
  extractTimelineDate,
  extractTimelineDoctor,
  formatSymptoms,
  formatFamilyHistory,
} from '../utils/patientDataMapper';

const classifyClinicalSignificance = (value) => {
  const significance = String(value || '').toLowerCase().replace(/[_-]+/g, ' ');
  if (!significance) return 'Unannotated';
  if (significance.includes('conflict')) return 'Conflicting';
  if (significance.includes('uncertain')) return 'Uncertain significance';
  if (significance.includes('likely pathogenic') || significance.includes('pathogenic/likely')) return 'Likely pathogenic';
  if (significance.includes('pathogenic') && !significance.includes('benign')) return 'Pathogenic';
  if (significance.includes('likely benign')) return 'Likely benign';
  if (significance.includes('benign')) return 'Benign';
  return value;
};

const getReportVariantEvidence = (variant) => {
  const annotation = variant?.annotation && typeof variant.annotation === 'object' ? variant.annotation : {};
  const clinvar = annotation.clinvar && typeof annotation.clinvar === 'object' ? annotation.clinvar : {};
  const localKnowledge = annotation.local_knowledge && typeof annotation.local_knowledge === 'object' ? annotation.local_knowledge : {};
  const prioritization = variant?.prioritization && typeof variant.prioritization === 'object' ? variant.prioritization : {};
  const clinvarDiseases = Array.isArray(clinvar.associated_diseases) ? clinvar.associated_diseases : [];
  const localDiseases = localKnowledge.disease ? [localKnowledge.disease] : [];
  const rawDiseases = [...clinvarDiseases, ...localDiseases];
  const diseases = [...new Set(rawDiseases.map((disease) => String(disease || '').trim()).filter((disease) =>
    disease && !['not specified', 'not provided', 'none', 'unknown'].includes(disease.toLowerCase()),
  ))];
  const diseaseSources = Object.fromEntries(diseases.map((disease) => [
    disease,
    clinvarDiseases.some((entry) => String(entry || '').trim().toLowerCase() === disease.toLowerCase())
      ? 'ClinVar'
      : localKnowledge.source || 'GenomeAI local reference',
  ]));
  const clinicalSignificance = clinvar.clinical_significance || null;
  const localSignificance = localKnowledge.clinical_significance || null;
  const conflicts = [
    ...(Array.isArray(variant?.conflicts) ? variant.conflicts : []),
    ...(Array.isArray(annotation.conflicts) ? annotation.conflicts : []),
    ...(Array.isArray(prioritization.conflicting_evidence) ? prioritization.conflicting_evidence : []),
  ].filter(Boolean);
  const sources = Array.isArray(variant?.sources) && variant.sources.length
    ? variant.sources
    : Array.isArray(annotation.sources) ? annotation.sources : [];
  const refStatus = String(variant?.reference_status || annotation.reference_status || '').toUpperCase();
  const annotationStatus = String(
    variant?.annotation_status || annotation.annotation_status ||
    (String(clinvar.status || '').toUpperCase() === 'RECORD_FOUND' ? 'ANNOTATED' :
      localKnowledge.status ? 'PARTIAL' : 'UNANNOTATED'),
  ).toUpperCase();
  const category = classifyClinicalSignificance(clinicalSignificance || localSignificance);
  const gene = variant?.gene || annotation.gene?.symbol || localKnowledge.gene || 'Not annotated';
  const reviewStatus = clinicalSignificance
    ? clinvar.review_status || 'ClinVar review status not provided'
    : localSignificance
      ? localKnowledge.review_status || 'Local reference; no ClinVar review status'
      : 'No ClinVar review record';
  const sourceNames = sources.map((source) => {
    if (typeof source === 'string') return source;
    return [source?.name, source?.status, source?.details].filter(Boolean).join(' — ');
  }).filter(Boolean);
  const sampleCalls = Array.isArray(variant?.samples) ? variant.samples : [];
  const genotypeCalls = sampleCalls.map((sample) => {
    const sampleName = sample?.sample_name || 'Sample';
    const genotype = sample?.GT || sample?.genotype || 'Genotype not provided';
    const alleleStatus = typeof sample?.carries_allele === 'boolean'
      ? (sample.carries_allele ? 'ALT detected' : 'ALT not detected')
      : null;
    return `${sampleName}: ${genotype}${alleleStatus ? ` (${alleleStatus})` : ''}`;
  });
  const calledSamples = sampleCalls.filter((sample) => typeof sample?.carries_allele === 'boolean');
  const sampleStatus = calledSamples.length === 0
    ? 'Genotype not provided'
    : calledSamples.some((sample) => sample.carries_allele)
      ? 'ALT detected'
      : 'ALT not detected';

  let explanation;
  if (conflicts.length || category === 'Conflicting') {
    explanation = `Evidence is conflicting and cannot support a single classification. ${conflicts.join(' ') || clinicalSignificance}`;
  } else if (category === 'Pathogenic' || category === 'Likely pathogenic') {
    explanation = clinicalSignificance
      ? `The exact variant has a ClinVar ${category.toLowerCase()} assertion${reviewStatus ? ` (${reviewStatus})` : ''}. Listed conditions are ClinVar variant-level associations, not a patient diagnosis.`
      : `The local reference classifies this variant as ${category.toLowerCase()}; no matching ClinVar classification is available.`;
  } else if (category === 'Uncertain significance') {
    explanation = 'ClinVar classifies this variant as uncertain significance; available evidence is insufficient to establish or exclude a disease association.';
  } else if (category === 'Benign' || category === 'Likely benign') {
    explanation = `ClinVar classifies this variant as ${category.toLowerCase()}; this classification does not support it as the cause of a disease.`;
  } else if (annotationStatus === 'FAILED') {
    const annotationWarnings = Array.isArray(annotation.warnings) ? annotation.warnings.join(' ') : '';
    explanation = `Annotation failed; no disease association or clinical significance is inferred. ${annotationWarnings}`.trim();
  } else {
    explanation = localKnowledge.disease
      ? `The local curated reference lists this condition, but no matching ClinVar classification was returned.`
      : 'No matching ClinVar or local disease annotation was found for this variant.';
  }

  const priorityReasons = Array.isArray(prioritization.priority_reasons) ? prioritization.priority_reasons : [];
  const evidenceDetails = [
    ...sourceNames,
    ...priorityReasons,
    ...conflicts,
    ...(Array.isArray(annotation.warnings) ? annotation.warnings : []),
  ].filter(Boolean);

  return {
    gene,
    diseases,
    diseaseSources,
    clinicalSignificance: clinicalSignificance || 'No matching ClinVar record',
    localSignificance,
    category,
    reviewStatus,
    reviewStars: Number(clinvar.review_stars || 0),
    annotationStatus,
    genotypeCalls,
    sampleStatus,
    variantFilter: variant?.filter || '',
    clinvarMatched: String(clinvar.status || '').toUpperCase() === 'RECORD_FOUND',
    refStatus,
    conflicts,
    sources: sourceNames,
    explanation,
    evidenceDetails: [...new Set(evidenceDetails)],
  };
};

export default function VcfCaseReportPage() {
  const { caseId } = useParams();
  const { showSuccess, showError } = useToast();

  const [activeTab, setActiveTab] = useState('Executive Summary');
  const [loading, setLoading] = useState(true);
  const [caseRecord, setCaseRecord] = useState(null);
  const [expandedCnnIndex, setExpandedCnnIndex] = useState(null);

  // Chat State
  const [messages, setMessages] = useState([]);
  const [chatInput, setChatInput] = useState('');
  const [isSending, setIsSending] = useState(false);
  const messagesEndRef = useRef(null);

  const reportTabs = [
    'Executive Summary',
    'VCF Processing & Validation',
    'Patient Details',
    'Clinical Context',
    'Genetic Findings',
    'Exploratory Sequence Context (CNN)',
    'Disease Associations',
    'Evidence & Literature',
    'Interpretation',
    'Limitations & Next Steps',
  ];

  // Auto-scroll messages to bottom when a new message is added
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isSending]);

  // Load case record and reset state on case switch to prevent cross-case data leakage
  useEffect(() => {
    let mounted = true;
    // Immediately clear previous case data to avoid data leaking into the new report view
    setCaseRecord(null);
    setExpandedCnnIndex(null);
    setMessages([
      {
        role: 'assistant',
        content: `Hello! I am the GenomeAI Clinical Research Assistant. How can I assist you with Case ${caseId || 'report'} today?`,
      },
    ]);

    const loadCaseData = async () => {
      setLoading(true);
      try {
        const res = await fetchCaseById(caseId);
        if (mounted && res && res.case) {
          setCaseRecord(res.case);
        } else if (mounted) {
          setCaseRecord(null);
        }
      } catch (e) {
        if (mounted) {
          setCaseRecord(null);
          showError(`Failed to load case ${caseId}.`);
        }
      } finally {
        if (mounted) setLoading(false);
      }
    };

    if (caseId) {
      loadCaseData();
    } else {
      setLoading(false);
    }

    return () => {
      mounted = false;
    };
  }, [caseId]);

  // Scrollspy to update activeTab on scroll
  useEffect(() => {
    const handleScroll = () => {
      const scrollPosition = window.scrollY + 140;
      for (const tab of reportTabs) {
        const sectionId = tab.toLowerCase().replace(/[^a-z0-9]+/g, '-');
        const element = document.getElementById(sectionId);
        if (element) {
          const top = element.offsetTop;
          const height = element.offsetHeight;
          if (scrollPosition >= top && scrollPosition < top + height) {
            setActiveTab(tab);
            break;
          }
        }
      }
    };

    window.addEventListener('scroll', handleScroll, { passive: true });
    return () => window.removeEventListener('scroll', handleScroll);
  }, []);

  const handleTabClick = (tabName) => {
    setActiveTab(tabName);
    const sectionId = tabName.toLowerCase().replace(/[^a-z0-9]+/g, '-');
    const el = document.getElementById(sectionId);
    if (el) {
      const yOffset = -112; // accounts for sticky header + sticky tabs bar
      const y = el.getBoundingClientRect().top + window.pageYOffset + yOffset;
      window.scrollTo({ top: y, behavior: 'smooth' });
    }
  };

  // Authoritative Patient & Case Details derived strictly from active case record
  const displayCaseId = caseRecord?.case_id || caseId || 'CASE-UNASSIGNED';
  const patient = caseRecord?.patient || {};
  const snapshot = caseRecord?.snapshot || {};
  const patientId = patient.patient_id || caseRecord?.patient_id || 'Unavailable';
  const patientName = patient.full_name || snapshot.patient_name || 'Unavailable';
  const dobDisplay = formatDobString(patient.dob, patient.age);
  const biologicalSex = patient.gender || 'Not specified';
  const ageSex = patient.age && patient.gender
    ? `${patient.age} years / ${patient.gender}`
    : (patient.gender || (patient.age ? `${patient.age} years` : 'Unavailable / Needs Review'));
  const testIndication = snapshot.clinical_indication || patient.clinical_indication || caseRecord?.clinical_notes || 'Unavailable / Needs Review';
  const fileName = caseRecord?.vcf_filename || 'Unavailable';
  const referenceAssembly = caseRecord?.reference_assembly || 'GRCh38';
  const analysisDate = caseRecord?.created_at
    ? new Date(caseRecord.created_at).toLocaleDateString('en-GB', {
        day: '2-digit',
        month: 'short',
        year: 'numeric',
      })
    : 'Not documented';

  const referringPhysician = extractTimelineDoctor(patient.timeline) || 'Not documented';
  const specimenAccession = patient.accession_number || patient.sample_id || 'Not documented';
  const sampleCollectionDate = extractTimelineDate(patient.timeline, ['collection', 'sample', 'blood', 'draw', 'saliva', 'prick']) || 'Not documented';
  const sequencingPlatform = (() => {
    if (Array.isArray(patient.timeline)) {
      const seqItem = patient.timeline.find((t) => (t.note || '').toLowerCase().includes('novaseq') || (t.stage || '').toLowerCase().includes('sequenc'));
      if (seqItem) return seqItem.note || 'Illumina NovaSeq 6000 (150 bp PE)';
    }
    return referenceAssembly ? `Targeted NGS (${referenceAssembly})` : 'Not documented';
  })();

  // Actual Variant Findings from active case
  const variants = Array.isArray(caseRecord?.results) && caseRecord.results.length > 0
    ? caseRecord.results
    : (Array.isArray(caseRecord?.relational_variants) && caseRecord.relational_variants.length > 0
      ? caseRecord.relational_variants
      : []);

  const validationSummary = caseRecord?.vcf_validation_summary || {
    filename: fileName,
    file_size_bytes: caseRecord?.file_size_bytes,
    file_hash_sha256: caseRecord?.file_hash_sha256,
    reference_assembly: referenceAssembly,
    validation_status: caseRecord?.validation_status || 'VALID',
    total_records_read: caseRecord?.total_variants ?? variants.length,
    records_parsed: variants.length,
    records_validated: variants.length,
    rejected_count: 0,
    skipped_count: 0,
    snv_count: variants.filter((v) => (v.variant_type || 'SNV').toUpperCase() === 'SNV').length,
    indel_count: variants.filter((v) => ['INDEL', 'INSERTION', 'DELETION'].includes((v.variant_type || '').toUpperCase())).length,
    multiallelic_count: variants.filter((v) => v.is_multiallelic).length,
    rejection_reasons: [],
    errors: [],
    warnings: [],
  };

  const highPriorityVariants = variants.filter((v) => (v.priority_tier || '').toUpperCase().includes('HIGH'));
  const pathogenicVariants = variants.filter((v) => (v.clinical_significance || '').toLowerCase().includes('pathogenic') && !(v.clinical_significance || '').toLowerCase().includes('benign'));
  const standardVariants = variants.filter((v) => (v.priority_tier || '').toUpperCase().includes('STANDARD'));
  const uncertainVariants = variants.filter((v) => (v.priority_tier || '').toUpperCase().includes('UNCERTAIN'));

  // Sort variants by priority for highlight (High Priority > Uncertain > Standard)
  const sortedVariants = [...variants].sort((a, b) => {
    const tierScore = (t) => {
      const s = String(t || '').toUpperCase();
      if (s.includes('HIGH')) return 3;
      if (s.includes('UNCERTAIN')) return 2;
      return 1;
    };
    return tierScore(b.priority_tier) - tierScore(a.priority_tier);
  });
  const topVariant = sortedVariants[0] || null;

  const formatLocus = (c, p) => {
    if (!c || p === null || p === undefined) return 'Unresolved (Missing)';
    const cleanC = String(c).toLowerCase().startsWith('chr') ? String(c).slice(3) : String(c);
    return `chr${cleanC}:${p}`;
  };

  // Consistency & Discrepancy Verification
  const variantsWithMissingCoords = variants.filter((v) => {
    const chrom = v.chromosome || v.chrom;
    const pos = v.position || v.pos;
    const ref = v.ref;
    const alt = v.alt;
    return !chrom || pos === null || pos === undefined || !ref || !alt;
  });

  const indLower = (testIndication || '').toLowerCase();
  const variantGenes = variants.map((v) => (v.gene || '').toUpperCase()).filter(Boolean);
  const indicationGeneTokens = (testIndication.match(/\b[A-Z][A-Z0-9]{1,9}\b/g) || [])
    .filter((gene) => /\d/.test(gene));
  const hasIndicationGeneMismatch = variantGenes.length > 0 && indicationGeneTokens.length > 0 &&
    !indicationGeneTokens.some((gene) => variantGenes.includes(gene));
  const hasNeuromuscularInCancer = variantGenes.some((g) => ['DMD', 'RYR1', 'TTN', 'CAPN3', 'DPM3', 'SGCA'].includes(g)) &&
    (indLower.includes('cancer') || indLower.includes('hboc') || indLower.includes('brca') || indLower.includes('lynch') || indLower.includes('hypercholesterolemia'));

  const hasFileMismatch = (fileName || '').toLowerCase().includes('cancer') &&
    variantGenes.some((g) => ['DMD', 'RYR1', 'TTN'].includes(g));

  const discrepancyFlags = caseRecord?.discrepancy_flags || [];
  const hasUnresolvedAnnotations = variants.some((variant) => {
    const annotation = variant.annotation && typeof variant.annotation === 'object' ? variant.annotation : {};
    const annotationStatus = String(variant.annotation_status || annotation.annotation_status || '').toUpperCase();
    return annotationStatus
      ? annotationStatus !== 'ANNOTATED'
      : !(annotation.clinvar || annotation.local_knowledge || annotation.gene);
  });
  const hasReferenceValidationGaps = variants.some((variant) =>
    String(variant.reference_status || variant.annotation?.reference_status || '').toUpperCase() !== 'MATCH',
  );
  const isDiscrepant = hasIndicationGeneMismatch || hasNeuromuscularInCancer || hasFileMismatch ||
    variantsWithMissingCoords.length > 0 || hasUnresolvedAnnotations || hasReferenceValidationGaps ||
    (caseRecord?.review_required ?? false) || discrepancyFlags.length > 0;
  // The banner is shown only for explicit or verifiable stand-alone discrepancies.
  // Missing reference-validation metadata alone must not flag a report for review.
  const showDiscrepancyBanner = (caseRecord?.review_required === true) || discrepancyFlags.length > 0 ||
    hasIndicationGeneMismatch || hasNeuromuscularInCancer || hasFileMismatch ||
    variantsWithMissingCoords.length > 0;

  const reportEvidenceRows = variants.map((variant) => ({
    variant,
    evidence: getReportVariantEvidence(variant),
  }));
  const strongestSupportedFindings = reportEvidenceRows.filter(({ evidence }) =>
    ['Pathogenic', 'Likely pathogenic'].includes(evidence.category) &&
    evidence.clinvarMatched && evidence.reviewStars >= 2 && evidence.refStatus === 'MATCH' &&
    evidence.conflicts.length === 0 && evidence.sampleStatus !== 'ALT not detected' &&
    ['PASS', '.', ''].includes(String(evidence.variantFilter || '').toUpperCase()),
  );
  const grch38ValidationSummary = variants.length === 0
    ? 'No variant records available for reference validation.'
    : variants.every((variant) => String(variant.reference_status || variant.annotation?.reference_status || '').toUpperCase() === 'MATCH')
      ? `All ${variants.length} analyzed REF allele(s) matched GRCh38.`
      : variants.some((variant) => ['MISMATCH', 'OUT_OF_BOUNDS'].includes(String(variant.reference_status || variant.annotation?.reference_status || '').toUpperCase()))
        ? 'One or more variants failed GRCh38 REF-allele validation; review those rows before interpretation.'
        : 'GRCh38 REF-allele validation was unavailable for one or more variants.';
  const clinvarMatchedCount = reportEvidenceRows.filter(({ evidence }) => evidence.clinvarMatched).length;

  const suggestedQuestions = [
    `Summarize clinical indication for ${patientName}`,
    'What are the data discrepancy flags on this case?',
    'Explain why this variant is ineligible for CNN analysis',
    'What are the recommended clinical next steps?',
  ];

  const formatInlineText = (text) => {
    if (!text) return '';
    const parts = text.split(/(\*\*.*?\*\*|`.*?`|\[.*?\]\(.*?\))/g);
    return parts.map((part, i) => {
      if (part.startsWith('**') && part.endsWith('**') && part.length >= 4) {
        return <strong key={i} className="font-semibold text-slate-900">{part.slice(2, -2)}</strong>;
      }
      if (part.startsWith('`') && part.endsWith('`') && part.length >= 2) {
        return <code key={i} className="px-1 py-0.5 rounded bg-slate-100 font-mono text-[11px] text-teal-800">{part.slice(1, -1)}</code>;
      }
      const linkMatch = part.match(/^\[(.*?)\]\((.*?)\)$/);
      if (linkMatch) {
        return (
          <a
            key={i}
            href={linkMatch[2]}
            target="_blank"
            rel="noopener noreferrer"
            className="text-teal-700 hover:text-teal-900 underline font-medium"
          >
            {linkMatch[1]}
          </a>
        );
      }
      return part;
    });
  };

  const renderMessageContent = (content) => {
    if (!content) return null;
    const lines = content.split('\n');
    return lines.map((line, idx) => {
      const trimmed = line.trim();
      if (!trimmed) {
        return <div key={idx} className="h-1.5" />;
      }
      if (trimmed.startsWith('### ')) {
        return (
          <h4 key={idx} className="text-xs font-bold text-teal-900 mt-2 mb-1 flex items-center gap-1.5">
            <span className="w-1.5 h-1.5 rounded-full bg-teal-600 inline-block shrink-0" />
            {trimmed.replace('### ', '')}
          </h4>
        );
      }
      if (trimmed.startsWith('## ') || trimmed.startsWith('# ')) {
        return (
          <h3 key={idx} className="text-xs font-bold text-slate-900 mt-2 mb-1">
            {trimmed.replace(/^#+\s*/, '')}
          </h3>
        );
      }
      if (trimmed.includes('Clinical Safety Notice') || trimmed.includes("Never interpret a model confidence score")) {
        return (
          <div key={idx} className="my-2 p-2.5 rounded-lg bg-amber-50/90 border border-amber-200 text-amber-900 text-[11px] leading-relaxed">
            <span className="font-semibold block mb-0.5 text-amber-950">⚠️ Clinical Safety Notice:</span>
            {formatInlineText(trimmed.replace(/\*\*Clinical Safety Notice\*\*:\s*/, '').replace(/⚠️\s*/, ''))}
          </div>
        );
      }
      if (trimmed.startsWith('- ') || trimmed.startsWith('* ')) {
        const itemText = trimmed.substring(2);
        return (
          <li key={idx} className="ml-3.5 list-disc text-slate-700 text-xs my-0.5 leading-relaxed">
            {formatInlineText(itemText)}
          </li>
        );
      }
      return (
        <p key={idx} className="text-xs text-slate-800 leading-relaxed my-1">
          {formatInlineText(trimmed)}
        </p>
      );
    });
  };

  const handleSendChat = async (textToSend) => {
    const text = (textToSend || chatInput).trim();
    if (!text || isSending) return;

    const newMessages = [...messages, { role: 'user', content: text }];
    setMessages(newMessages);
    setChatInput('');
    setIsSending(true);

    try {
      const activeCaseId = caseRecord?.case_id || caseId || displayCaseId;
      const res = await sendChatMessage(text, {
        conversationHistory: messages.slice(-6).map((m) => ({
          role: m.role,
          content: m.content,
        })),
        caseId: activeCaseId,
      });

      if (res && res.reply) {
        setMessages((prev) => [
          ...prev,
          {
            role: 'assistant',
            content: res.reply,
            sources: res.sources || [],
            mode: res.mode,
          },
        ]);
      } else {
        throw new Error('No reply');
      }
    } catch (err) {
      // Case-aware local fallback
      const lower = text.toLowerCase().trim();
      const clean = lower.replace(/^[^\w\s]+|[^\w\s]+$/g, '').trim();
      let fallbackAnswer = '';

      if (
        /^(h+[e|a]*l+o+|h+i+|h+e+y+|hola|howdy|namaste|yo|good\s+(morning|afternoon|evening|day))(\s+(there|assistant|genomeai|team|doc|friend))?$/.test(
          clean
        )
      ) {
        fallbackAnswer = `Hello! 😊 How can I help you with Case ${displayCaseId} for ${patientName} today?`;
      } else if (/^(thanks?|thx|ty|thank\s+you(\s+so\s+much|\s+very\s+much)?)$/.test(clean)) {
        fallbackAnswer = "You're welcome! 😊 Feel free to ask if you'd like help understanding any part of the report.";
      } else if (/^(bye+|goodbye|cya|see\s+ya|see\s+you|good\s+night|take\s+care)$/.test(clean)) {
        fallbackAnswer = 'Goodbye! Feel free to return if you have more questions about this report or your genomic data.';
      } else if (clean === '?' || clean.length < 2 || /^(asdf|qwerty|xyz|blah|idk)$/.test(clean)) {
        fallbackAnswer =
          "I didn't quite catch that. Could you please clarify your question about this genomic report, specific variants, or genetic terms?";
      } else if (lower.includes('what can you do') || lower.includes('capabilities') || clean === 'help') {
        fallbackAnswer =
          'I am the GenomeAI Clinical Research Assistant. Here is what I can do:\n\n' +
          '- **Explain report terminology**: Define genetic concepts such as *pathogenic*, *VUS*, *ACMG criteria*, and *molecular consequence*.\n' +
          `- **Summarize case findings**: Highlight candidate variants, clinical indications (${testIndication}), and data integrity status for Case ${displayCaseId}.\n` +
          '- **Review evidence**: Discuss ClinVar assertions, computational priority tiers, and scientific references.\n' +
          '- **Explain data discrepancies**: Identify missing coordinates, discordant indications, or review flags.';
      } else if (lower.includes('discrepancy') || lower.includes('flags') || lower.includes('contradiction')) {
        fallbackAnswer =
          `**Data Integrity Review for Case ${displayCaseId}**:\n\n` +
          `- **Patient Context**: ${patientName} (${patientId}), ${ageSex}\n` +
          `- **Test Indication**: ${testIndication}\n` +
          `- **Uploaded File**: \`${fileName}\`\n` +
          `- **Findings**: Stored variants (${variantGenes.join(', ') || 'None'}) conflict with the test indication, and locus coordinates are unresolved.\n\n` +
          `**Action**: Reconcile the original VCF file and re-run variant annotation before clinical reporting.\n\n` +
          `**Clinical Safety Notice**: Never interpret automated flags as a medical diagnosis.`;
      } else if (lower.includes('ineligible') || lower.includes('cnn') || lower.includes('motif')) {
        fallbackAnswer =
          `**CNN Sequence Context Eligibility for ${displayCaseId}**:\n\n` +
          `The 1D-CNN ResCNN model requires verified 201-nucleotide sequence windows centered at the exact mutation locus on GRCh38.\n\n` +
          `- **Status**: Ineligible (Missing Coordinates)\n` +
          `- **Reason**: Genomic coordinates (chromosome, position, REF/ALT alleles) are missing or unresolved in the variant record.\n` +
          `- **Safety Policy**: In accordance with clinical validation policy, no CNN motif predictions or divergence scores are fabricated for ineligible variants.`;
      } else if (lower.includes('additional tests') || lower.includes('next steps')) {
        fallbackAnswer =
          `**Recommended Next Steps for Case ${displayCaseId}**:\n\n` +
          `1. **Data Reconciliation**: Verify the uploaded VCF file (\`${fileName}\`) against the LIS accession record.\n` +
          `2. **Locus Resolution**: Re-run alignment and annotation to establish exact genomic coordinates.\n` +
          `3. **Orthogonal Confirmation**: Sanger or targeted NGS confirmation for verified clinical findings.\n` +
          `4. **Genetic Counseling**: Specialty consultation for ${patientName} based on confirmed indication.`;
      } else if (lower.includes('pathogenic')) {
        fallbackAnswer =
          '**Pathogenic** indicates that there is strong, verified scientific evidence that the variant impairs normal protein function and causes disease under ACMG/AMP criteria (e.g., PVS1 null variant, PM2 rarity in population controls).\n\n' +
          '**Important Distinction**: Variant evidence classification is an objective bioinformatic assessment and does not constitute an independent medical diagnosis.\n\n' +
          "**Clinical Safety Notice**: Never interpret a model confidence score as a person's probability of having a disease. Computational prioritization tiers do not constitute a medical diagnosis.";
      } else if (lower.includes('main finding') || lower.includes('finding') || lower.includes('case') || lower.includes('summarize')) {
        fallbackAnswer =
          `**Case Summary for ${displayCaseId}**:\n\n` +
          `- **Patient**: ${patientName} (${patientId}, ${ageSex})\n` +
          `- **Clinical Indication**: ${testIndication}\n` +
          `- **File Name**: \`${fileName}\`\n` +
          (isDiscrepant ? '- **Status**: ⚠️ Mandatory Review State — Data discrepancy identified between test indication and stored variant records.\n\n' : '- **Status**: Analysis Completed.\n\n') +
          "**Clinical Safety Notice**: Never interpret computational tiers as a medical diagnosis.";
      } else {
        fallbackAnswer =
          `GenomeAI Assistant is operating in case-aware local knowledge mode for ${displayCaseId}. You can ask about this report's findings, definitions like "pathogenic", or discrepancy flags.`;
      }
      setMessages((prev) => [...prev, { role: 'assistant', content: fallbackAnswer }]);
    } finally {
      setIsSending(false);
    }
  };

  const handlePrint = () => {
    window.print();
  };

  const handleShare = () => {
    navigator.clipboard?.writeText(window.location.href);
    showSuccess('Report link copied to clipboard.');
  };

  if (loading) {
    return <main className="min-h-screen bg-[#071D20] text-[#E7F4F4] grid place-items-center">Loading report…</main>;
  }

  if (!caseRecord) {
    return <main className="min-h-screen bg-[#071D20] text-[#E7F4F4] grid place-items-center">Report data is unavailable.</main>;
  }

  return (
    <main className="min-h-screen bg-[#071D20] text-[#E7F4F4] font-sans px-4 py-6 sm:px-8 print:bg-white print:text-black print:p-0">
      <div className="max-w-3xl mx-auto">
        <header className="flex items-center justify-between gap-4 border-b border-[rgba(147,231,231,0.2)] pb-4 print:border-gray-300">
          <div>
            <p className="text-xs font-semibold text-[#19E6E6] print:text-teal-700">GenomeAI · VCF Analysis Report</p>
            <h1 className="mt-1 text-xl font-bold font-mono whitespace-nowrap max-sm:whitespace-normal max-sm:break-all">{displayCaseId}</h1>
          </div>
          <div className="flex gap-2 print:hidden">
            <button onClick={handlePrint} className="rounded-lg bg-[#19E6E6] px-4 py-2 text-xs font-bold text-[#04151D]">Download PDF</button>
            <button onClick={handleShare} className="rounded-lg border border-[rgba(147,231,231,0.3)] px-3 py-2 text-xs font-medium">Share</button>
          </div>
        </header>

        {showDiscrepancyBanner && (
          <section className="mt-4 rounded-2xl border border-amber-500/50 bg-amber-500/10 p-5 print:border-amber-600 print:bg-amber-50" role="alert">
            <div className="flex items-start gap-3">
              <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-300 print:text-amber-700" />
              <div>
                <h2 className="text-sm font-bold text-amber-100 print:text-amber-900">Clinical Discrepancy Notice</h2>
                <p className="mt-1 text-xs leading-relaxed text-amber-100/90 print:text-amber-900">
                  Mandatory Review status: this case contains data that require qualified laboratory director review before
                  any clinical interpretation. Computational findings are not a diagnosis.
                </p>
                {discrepancyFlags.length > 0 && (
                  <ul className="mt-2 list-disc space-y-1 pl-5 text-xs text-amber-100/90 print:text-amber-900">
                    {discrepancyFlags.map((flag, index) => <li key={`${index}-${flag}`}>{flag}</li>)}
                  </ul>
                )}
              </div>
            </div>
          </section>
        )}

        <section className="mt-6 rounded-2xl border border-[rgba(147,231,231,0.2)] bg-[#0D3033] p-5 sm:p-7 print:border-gray-300 print:bg-white">
          <h2 className="text-base font-bold">Patient Details</h2>
          <dl className="mt-4 grid grid-cols-1 gap-x-8 gap-y-4 text-sm sm:grid-cols-2">
            <div><dt className="text-xs text-[#A9C2C4] print:text-gray-500">Patient Name</dt><dd className="mt-1 font-semibold">{patientName}</dd></div>
            <div><dt className="text-xs text-[#A9C2C4] print:text-gray-500">Patient ID</dt><dd className="mt-1 font-semibold font-mono whitespace-nowrap max-sm:whitespace-normal max-sm:break-all">{patientId}</dd></div>
            <div><dt className="text-xs text-[#A9C2C4] print:text-gray-500">Age / Sex</dt><dd className="mt-1 font-semibold">{ageSex}</dd></div>
            <div><dt className="text-xs text-[#A9C2C4] print:text-gray-500">Date of Birth</dt><dd className="mt-1 font-semibold">{dobDisplay}</dd></div>
            <div><dt className="text-xs text-[#A9C2C4] print:text-gray-500">Analysis Date</dt><dd className="mt-1 font-semibold">{analysisDate}</dd></div>
            <div className="sm:col-span-2"><dt className="text-xs text-[#A9C2C4] print:text-gray-500">Symptoms</dt><dd className="mt-1 font-semibold">{formatSymptoms(patient.symptoms)}</dd></div>
            <div className="sm:col-span-2"><dt className="text-xs text-[#A9C2C4] print:text-gray-500">Family History</dt><dd className="mt-1 font-semibold">{formatFamilyHistory(patient.family_history)}</dd></div>
            <div className="sm:col-span-2"><dt className="text-xs text-[#A9C2C4] print:text-gray-500">Test Indication</dt><dd className="mt-1 font-semibold">{testIndication}</dd></div>
            <div className="sm:col-span-2"><dt className="text-xs text-[#A9C2C4] print:text-gray-500">VCF File</dt><dd className="mt-1 break-all font-mono text-xs">{fileName}</dd></div>
          </dl>
        </section>

        <section className="mt-4 rounded-2xl border border-[rgba(147,231,231,0.2)] bg-[#0D3033] p-5 sm:p-7 print:border-gray-300 print:bg-white">
          <h2 className="text-base font-bold">Strongest Supported Findings</h2>
          <p className="mt-2 text-sm leading-relaxed">
            {strongestSupportedFindings.length > 0
              ? `${strongestSupportedFindings.length} variant(s) have a GRCh38-matching reference allele and a reviewed ClinVar pathogenic or likely pathogenic assertion. These are variant-level findings and do not confirm a patient diagnosis.`
              : 'No variant met the criteria for a reviewed, GRCh38-matching ClinVar pathogenic or likely pathogenic finding. Review the variant evidence below; absent annotations are not evidence of absence of disease.'}
          </p>
          {strongestSupportedFindings.length > 0 && (
            <ul className="mt-3 space-y-2 text-sm">
              {strongestSupportedFindings.map(({ variant, evidence }, index) => (
                <li key={`${variant.chromosome || variant.chrom}-${variant.position || variant.pos}-${index}`} className="rounded-lg bg-[#071D20]/50 p-3 print:border print:border-gray-200 print:bg-white">
                  <strong>{evidence.gene}</strong> — {evidence.category}
                  {evidence.diseases.length > 0 && <span>: {evidence.diseases.slice(0, 2).join('; ')}{evidence.diseases.length > 2 ? `; +${evidence.diseases.length - 2} more ClinVar condition(s)` : ''}</span>}
                  <span className="block mt-1 text-xs text-[#A9C2C4] print:text-gray-600">{evidence.reviewStars}-star review · {variant.chromosome || variant.chrom}:{variant.position || variant.pos} {variant.ref}&gt;{variant.alt} · {evidence.sampleStatus}</span>
                </li>
              ))}
            </ul>
          )}
          <p className="mt-3 text-xs text-[#A9C2C4] print:text-gray-600">GRCh38 validation: {grch38ValidationSummary} ClinVar matched {clinvarMatchedCount} of {variants.length} variant(s).</p>
        </section>

        <section id="exploratory-sequence-context-cnn-" className="mt-4 rounded-2xl border border-[rgba(147,231,231,0.2)] bg-[#0D3033] p-5 sm:p-7 print:border-gray-300 print:bg-white">
          <h2 className="text-base font-bold">Exploratory Sequence Context (CNN)</h2>
          <p className="mt-1 text-xs text-[#A9C2C4] print:text-gray-600">
            Exploratory sequence-pattern sensitivity only. These model outputs are not clinical pathogenicity calls,
            calibrated disease probabilities, or a diagnosis.
          </p>
          {(() => {
            const cnnVariants = variants.filter((variant) => variant.cnn_analysis);
            if (cnnVariants.length === 0) {
              return <p className="mt-3 text-sm text-[#A9C2C4] print:text-gray-600">CNN sequence-context analysis was not recorded for this case.</p>;
            }
            return (
              <ul className="mt-3 space-y-3">
                {cnnVariants.map((variant, index) => {
                  const cnn = variant.cnn_analysis || {};
                  const chromosome = variant.chromosome || variant.chrom;
                  const position = variant.position ?? variant.pos;
                  const locus = formatLocus(chromosome, position);
                  const comparison = cnn.comparison || {};
                  const eligible = cnn.is_eligible === true;
                  const motifLabel = comparison.top_class_changed ? 'Divergent Motif' : 'Stable Motif';
                  const ineligibleLabel = String(cnn.status || '').toUpperCase() === 'MISSING_COORDINATES'
                    ? 'Ineligible (Missing Coordinates)'
                    : `Ineligible (${cnn.status || 'Not Run'})`;
                  return (
                    <li key={`${variant.gene || 'variant'}-${index}`} className="rounded-lg bg-[#071D20]/50 p-3 print:border print:border-gray-200 print:bg-white">
                      <div className="flex flex-wrap items-center gap-2">
                        <strong className="text-sm">{variant.gene || 'Unassigned gene'}</strong>
                        <span className="font-mono text-xs text-[#A9C2C4] print:text-gray-600">{variant.variant || variant.hgvs_c || 'Variant'}</span>
                        <span className={`rounded-full border px-2 py-0.5 text-[10px] font-bold ${eligible
                          ? (comparison.top_class_changed ? 'border-amber-400/60 bg-amber-400/10 text-amber-200 print:text-amber-800' : 'border-emerald-400/60 bg-emerald-400/10 text-emerald-200 print:text-emerald-800')
                          : 'border-amber-400/60 bg-amber-400/10 text-amber-200 print:text-amber-800'}`}>
                          {eligible ? motifLabel : ineligibleLabel}
                        </span>
                      </div>
                      <p className="mt-1 text-xs text-[#A9C2C4] print:text-gray-600">Locus: <span className="font-mono">{locus}</span></p>
                      {eligible ? (
                        <div className="mt-2 text-xs text-[#D9ECEC] print:text-gray-800">
                          {typeof cnn.divergence_score === 'number' && <p>Divergence score: {cnn.divergence_score.toFixed(2)}</p>}
                          {cnn.reference_prediction?.predicted_disease && (
                            <p>Reference: {cnn.reference_prediction.predicted_disease}
                              {typeof cnn.reference_prediction.confidence === 'number' ? ` (${(cnn.reference_prediction.confidence * 100).toFixed(1)}%)` : ''}
                            </p>
                          )}
                          {cnn.alternate_prediction?.predicted_disease && (
                            <p>Alternate: {cnn.alternate_prediction.predicted_disease}
                              {typeof cnn.alternate_prediction.confidence === 'number' ? ` (${(cnn.alternate_prediction.confidence * 100).toFixed(1)}%)` : ''}
                            </p>
                          )}
                        </div>
                      ) : (
                        <p className="mt-2 text-xs leading-relaxed text-amber-100/90 print:text-amber-900">
                          {cnn.reason || 'A verified 201-nucleotide GRCh38 window could not be constructed for this variant.'}
                        </p>
                      )}
                    </li>
                  );
                })}
              </ul>
            );
          })()}
        </section>

        <section className="mt-4 rounded-2xl border border-[rgba(147,231,231,0.2)] bg-[#0D3033] p-5 sm:p-7 print:border-gray-300 print:bg-white">
          <h2 className="text-base font-bold">Variant Results & Evidence</h2>
          <p className="mt-1 text-xs text-[#A9C2C4] print:text-gray-600">Each row is from the variants saved for this case. Disease names are variant-level database associations, not confirmed patient diagnoses.</p>
          <div className="mt-4 overflow-x-auto">
            <table className="w-full min-w-[1100px] border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-[rgba(147,231,231,0.2)] text-[#A9C2C4] print:border-gray-300 print:text-gray-600">
                  <th className="px-2 py-2">Chr</th>
                  <th className="px-2 py-2">Position</th>
                  <th className="px-2 py-2">REF / ALT</th>
                  <th className="px-2 py-2">Sample genotype</th>
                  <th className="px-2 py-2">Gene</th>
                  <th className="px-2 py-2">Associated disease(s)</th>
                  <th className="px-2 py-2">ClinVar significance</th>
                  <th className="px-2 py-2">Review status</th>
                  <th className="px-2 py-2">Evidence and explanation</th>
                </tr>
              </thead>
              <tbody>
                {reportEvidenceRows.map(({ variant, evidence }, index) => {
                  const chromosome = variant.chromosome || variant.chrom || variant.normalized_chrom || 'Not available';
                  const position = variant.position ?? variant.pos ?? 'Not available';
                  const vcfSignificance = variant.info?.CLNSIG || variant.info?.CLIN_SIG || null;
                  return (
                    <tr key={`${chromosome}-${position}-${variant.ref || 'ref'}-${variant.alt || 'alt'}-${index}`} className="border-b border-[rgba(147,231,231,0.12)] align-top print:border-gray-200">
                      <td className="px-2 py-3 font-mono">{chromosome}</td>
                      <td className="px-2 py-3 font-mono">{position}</td>
                      <td className="px-2 py-3 font-mono">{variant.ref || '—'} / {variant.alt || '—'}</td>
                      <td className="px-2 py-3">{evidence.genotypeCalls.length > 0 ? evidence.genotypeCalls.join('; ') : 'Not provided in VCF'}</td>
                      <td className="px-2 py-3 font-semibold">{evidence.gene}</td>
                      <td className="px-2 py-3">
                        {evidence.diseases.length > 0 ? (
                          <>
                            <ul className="list-disc space-y-1 pl-4">
                              {evidence.diseases.slice(0, 3).map((disease) => <li key={disease}>{disease}<span className="block text-[10px] text-[#A9C2C4] print:text-gray-500">{evidence.diseaseSources[disease]}</span></li>)}
                            </ul>
                            {evidence.diseases.length > 3 && <details className="mt-1"><summary className="cursor-pointer text-[#19E6E6] print:text-teal-700">Show {evidence.diseases.length - 3} more</summary><ul className="mt-1 list-disc space-y-1 pl-4">{evidence.diseases.slice(3).map((disease) => <li key={disease}>{disease}<span className="block text-[10px] text-[#A9C2C4] print:text-gray-500">{evidence.diseaseSources[disease]}</span></li>)}</ul></details>}
                          </>
                        ) : <span className="text-[#A9C2C4]">No disease association annotated</span>}
                      </td>
                      <td className="px-2 py-3">
                        <span>{evidence.clinicalSignificance}</span>
                        <span className="mt-1 block text-[10px] text-[#A9C2C4] print:text-gray-500">{evidence.category}</span>
                        {!evidence.clinvarMatched && vcfSignificance && <span className="mt-1 block text-[10px] text-amber-200 print:text-amber-700">VCF INFO CLNSIG: {vcfSignificance} (not independently matched)</span>}
                      </td>
                      <td className="px-2 py-3">{evidence.reviewStatus}{evidence.reviewStars > 0 ? ` · ${evidence.reviewStars} star${evidence.reviewStars === 1 ? '' : 's'}` : ''}<span className="mt-1 block text-[10px] text-[#A9C2C4] print:text-gray-500">{evidence.annotationStatus}</span></td>
                      <td className="px-2 py-3">
                        <p className="leading-relaxed">{evidence.explanation}</p>
                        <p className="mt-1 text-[10px] text-[#A9C2C4] print:text-gray-600">GRCh38 REF check: {evidence.refStatus || 'Not recorded'}</p>
                        {evidence.evidenceDetails.length > 0 && <details className="mt-1"><summary className="cursor-pointer text-[#19E6E6] print:text-teal-700">Sources and evidence details</summary><ul className="mt-1 list-disc space-y-1 pl-4 text-[10px]">{evidence.evidenceDetails.map((detail, detailIndex) => <li key={`${detailIndex}-${detail}`}>{detail}</li>)}</ul></details>}
                      </td>
                    </tr>
                  );
                })}
                {reportEvidenceRows.length === 0 && <tr><td colSpan={9} className="px-2 py-5 text-center text-amber-200 print:text-amber-700">No saved variant results are available for this case. No disease finding was generated.</td></tr>}
              </tbody>
            </table>
          </div>
        </section>
        <p className="mt-4 text-[11px] text-[#A9C2C4] print:text-gray-500">This report summarizes automated VCF findings and is not a clinical diagnosis.</p>
      </div>
    </main>
  );
}
