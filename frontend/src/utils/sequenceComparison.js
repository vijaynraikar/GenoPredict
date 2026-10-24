const VALID_BASES = /^[ATGCN]+$/;

export function groupSequence(sequence, groupSize = 10) {
  const normalized = String(sequence || '').replace(/\s+/g, '').toUpperCase();
  const groups = [];
  for (let offset = 0; offset < normalized.length; offset += groupSize) {
    groups.push({ position: offset + 1, sequence: normalized.slice(offset, offset + groupSize) });
  }
  return groups;
}

const CODON_AMINO_ACIDS = {
  TTT: 'Phe', TTC: 'Phe', TTA: 'Leu', TTG: 'Leu', TCT: 'Ser', TCC: 'Ser', TCA: 'Ser', TCG: 'Ser',
  TAT: 'Tyr', TAC: 'Tyr', TAA: 'Stop', TAG: 'Stop', TGT: 'Cys', TGC: 'Cys', TGA: 'Stop', TGG: 'Trp',
  CTT: 'Leu', CTC: 'Leu', CTA: 'Leu', CTG: 'Leu', CCT: 'Pro', CCC: 'Pro', CCA: 'Pro', CCG: 'Pro',
  CAT: 'His', CAC: 'His', CAA: 'Gln', CAG: 'Gln', CGT: 'Arg', CGC: 'Arg', CGA: 'Arg', CGG: 'Arg',
  ATT: 'Ile', ATC: 'Ile', ATA: 'Ile', ATG: 'Met', ACT: 'Thr', ACC: 'Thr', ACA: 'Thr', ACG: 'Thr',
  AAT: 'Asn', AAC: 'Asn', AAA: 'Lys', AAG: 'Lys', AGT: 'Ser', AGC: 'Ser', AGA: 'Arg', AGG: 'Arg',
  GTT: 'Val', GTC: 'Val', GTA: 'Val', GTG: 'Val', GCT: 'Ala', GCC: 'Ala', GCA: 'Ala', GCG: 'Ala',
  GAT: 'Asp', GAC: 'Asp', GAA: 'Glu', GAG: 'Glu', GGT: 'Gly', GGC: 'Gly', GGA: 'Gly', GGG: 'Gly',
};

function codonChange(reference, observed, zeroBasedPosition, readingFrame) {
  if (![0, 1, 2].includes(readingFrame)) return null;
  const codonStart = readingFrame + Math.floor((zeroBasedPosition - readingFrame) / 3) * 3;
  if (codonStart < 0 || codonStart + 3 > reference.length) return null;
  const referenceCodon = reference.slice(codonStart, codonStart + 3);
  const observedCodon = observed.slice(codonStart, codonStart + 3);
  const referenceAminoAcid = CODON_AMINO_ACIDS[referenceCodon];
  const observedAminoAcid = CODON_AMINO_ACIDS[observedCodon];
  if (!referenceAminoAcid || !observedAminoAcid) return null;
  return { referenceCodon, observedCodon, referenceAminoAcid, observedAminoAcid };
}

export function compareAlignedSequences(observedSequence, referenceSequence, readingFrame) {
  const observed = String(observedSequence || '').replace(/\s+/g, '').toUpperCase();
  const reference = String(referenceSequence || '').replace(/\s+/g, '').toUpperCase();
  if (!observed || !reference || observed.length !== reference.length) {
    return { comparable: false, differences: [] };
  }
  if (!VALID_BASES.test(observed) || !VALID_BASES.test(reference)) {
    return { comparable: false, differences: [] };
  }

  const differences = [];
  for (let index = 0; index < observed.length; index += 1) {
    if (observed[index] === reference[index] || observed[index] === 'N' || reference[index] === 'N') continue;
    differences.push({
      position: index + 1,
      referenceBase: reference[index],
      observedBase: observed[index],
      codonChange: codonChange(reference, observed, index, readingFrame),
    });
  }
  return { comparable: true, differences };
}
