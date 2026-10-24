/**
 * Utilities for extracting, formatting, and mapping clinical patient data
 * retrieved from the GenomeAI LIS database for the New Analysis workflow.
 */

export function formatDobString(dob, age) {
  if (!dob && (age === undefined || age === null)) return 'Not specified';
  let formattedDob = dob || '';
  if (dob && typeof dob === 'string' && dob.includes('-')) {
    const d = new Date(dob);
    if (!isNaN(d.getTime())) {
      formattedDob = d.toLocaleDateString('en-GB', {
        day: '2-digit',
        month: 'short',
        year: 'numeric',
      });
    }
  }
  if (age !== undefined && age !== null && age !== '') {
    return formattedDob ? `${formattedDob} (${age} years)` : `${age} years`;
  }
  return formattedDob || 'Not specified';
}

export function extractTimelineDate(timeline, keywords) {
  if (!Array.isArray(timeline)) return null;
  for (const item of timeline) {
    const stage = (item.stage || '').toLowerCase();
    const note = (item.note || '').toLowerCase();
    if (keywords.some((k) => stage.includes(k) || note.includes(k))) {
      if (item.date) {
        const d = new Date(item.date);
        if (!isNaN(d.getTime())) {
          return d.toLocaleDateString('en-GB', {
            day: '2-digit',
            month: 'short',
            year: 'numeric',
          });
        }
        return item.date;
      }
    }
  }
  return null;
}

export function extractTimelineDoctor(timeline) {
  if (!Array.isArray(timeline)) return null;
  for (const item of timeline) {
    const note = item.note || '';
    const match = note.match(/(?:Dr\.|Doctor)\s+[A-Z][a-zA-Z]*(?:\s+[A-Z][a-zA-Z]*)*/);
    if (match) return match[0].trim();
  }
  return null;
}

export function formatSymptoms(symptoms) {
  if (!symptoms) return 'None documented';
  if (Array.isArray(symptoms)) {
    return symptoms.filter(Boolean).join(', ') || 'None documented';
  }
  return String(symptoms);
}

export function formatFamilyHistory(fam) {
  if (!fam) return 'None documented';
  if (typeof fam === 'object' && fam !== null) {
    const parts = [];
    if (fam.maternal) parts.push(`Maternal: ${fam.maternal}`);
    if (fam.paternal) parts.push(`Paternal: ${fam.paternal}`);
    if (fam.notes) parts.push(fam.notes);
    return parts.length > 0 ? parts.join('; ') : 'No documented family history';
  }
  return String(fam);
}

export function mapPatientData(p) {
  if (!p) return null;

  const collectionDate =
    p.sample_collected ||
    extractTimelineDate(p.timeline, ['collection', 'sample', 'blood', 'draw', 'saliva', 'prick']) ||
    'Not specified';

  const seqDate =
    p.sequencing_date ||
    extractTimelineDate(p.timeline, ['sequencing', 'ngs', 'assay', 'panel']) ||
    'Not specified';

  const doctor =
    p.referring_doctor ||
    extractTimelineDoctor(p.timeline) ||
    'Dr. Unassigned (Internal)';

  return {
    patient_id: p.patient_id,
    full_name: p.full_name || 'Patient Name',
    dob_display: formatDobString(p.dob, p.age),
    dob: p.dob || '',
    age: p.age,
    gender: p.gender || 'Not specified',
    reason_for_testing: p.clinical_indication || p.reason_for_testing || 'Not specified',
    clinical_indication: p.clinical_indication || 'Not specified',
    symptoms: formatSymptoms(p.symptoms),
    family_history: formatFamilyHistory(p.family_history),
    referring_doctor: doctor,
    sample_collected: collectionDate,
    sequencing_date: seqDate,
    default_vcf_name: p.default_vcf_name,
  };
}

export function canProceedToAnalysisGuard({
  isVerified,
  patientDetails,
  patientIdInput,
  verifiedPatientId,
  fetchingPatient,
}) {
  return Boolean(
    isVerified &&
    patientDetails &&
    patientIdInput &&
    patientIdInput.trim() &&
    patientIdInput.trim().toUpperCase() === (verifiedPatientId || '').toUpperCase() &&
    !fetchingPatient
  );
}
