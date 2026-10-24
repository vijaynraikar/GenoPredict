export function fileBelongsToPatient(fileOwnerPatientId, verifiedPatientId) {
  const owner = String(fileOwnerPatientId || '').trim();
  const patient = String(verifiedPatientId || '').trim();
  return Boolean(owner && patient && owner.toUpperCase() === patient.toUpperCase());
}
