export function parseAndCleanSequence(text) {
  if (!text) return { rawHeader: '', cleanedSequence: '' };
  const lines = String(text).replace(/^\uFEFF/, '').split(/\r?\n/);
  const headerLine = lines.find((line) => line.trimStart().startsWith('>')) || '';
  const sequenceLines = lines.filter((line) => !line.trimStart().startsWith('>'));
  const cleanedSequence = sequenceLines.join('').replace(/\s+/g, '').toUpperCase();
  return { rawHeader: headerLine, cleanedSequence };
}

export function parseSequenceFile(content) {
  if (typeof content !== 'string') throw new Error('The selected sequence file could not be read as text.');
  const normalizedContent = content.replace(/^\uFEFF/, '');
  const lines = normalizedContent.split(/\r?\n/);
  const headers = lines.filter((line) => line.trimStart().startsWith('>'));
  if (headers.length > 1) throw new Error('Upload a FASTA file containing one sequence record per analysis.');

  const parsed = parseAndCleanSequence(normalizedContent);
  const { cleanedSequence } = parsed;
  if (!cleanedSequence) throw new Error('The selected file does not contain a DNA sequence.');
  const invalidIndex = [...cleanedSequence].findIndex((base) => !['A', 'T', 'G', 'C', 'N'].includes(base));
  if (invalidIndex !== -1) {
    throw new Error(`Invalid nucleotide '${cleanedSequence[invalidIndex]}' at position ${invalidIndex + 1}. Allowed bases: A, T, G, C, N.`);
  }
  if (cleanedSequence.length < 201) {
    throw new Error(`Sequence length (${cleanedSequence.length} bp) is less than the required minimum of 201 bp.`);
  }
  if (cleanedSequence.length > 2000) {
    throw new Error('Sequence files must contain no more than 2,000 bases for the current prediction API.');
  }
  return parsed;
}
