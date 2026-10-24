import test from 'node:test';
import assert from 'node:assert/strict';
import { compareAlignedSequences, groupSequence } from '../utils/sequenceComparison.js';

test('groups uploaded sequence and numbers each group from one', () => {
  assert.deepEqual(groupSequence('acgtacgtacg'), [
    { position: 1, sequence: 'ACGTACGTAC' },
    { position: 11, sequence: 'G' },
  ]);
});

test('reports an actual aligned nucleotide difference and codon change when frame is known', () => {
  const result = compareAlignedSequences('ATGAAA', 'ATGCAA', 0);
  assert.equal(result.comparable, true);
  assert.deepEqual(result.differences, [{
    position: 4,
    referenceBase: 'C',
    observedBase: 'A',
    codonChange: {
      referenceCodon: 'CAA', observedCodon: 'AAA',
      referenceAminoAcid: 'Gln', observedAminoAcid: 'Lys',
    },
  }]);
});

test('does not claim differences when no reference is available', () => {
  assert.deepEqual(compareAlignedSequences('ATGAAA', null), { comparable: false, differences: [] });
});
