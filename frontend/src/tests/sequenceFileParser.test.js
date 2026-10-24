import test from 'node:test';
import assert from 'node:assert/strict';
import { parseSequenceFile } from '../utils/sequenceFileParser.js';

test('parses a single FASTA sequence and preserves the model input bases', () => {
  const sequence = `${'ATGCN'.repeat(40)}ATGCN`;
  const parsed = parseSequenceFile(`\uFEFF>sample sequence\n${sequence.slice(0, 100)}\n${sequence.slice(100)}\n`);

  assert.equal(parsed.rawHeader, '>sample sequence');
  assert.equal(parsed.cleanedSequence, sequence);
});

test('parses wrapped plain-text sequence files', () => {
  const sequence = 'ATGC'.repeat(50) + 'A';
  assert.equal(parseSequenceFile(`${sequence.slice(0, 100)}\n${sequence.slice(100)}`).cleanedSequence, sequence);
});

test('rejects invalid characters instead of silently deleting them', () => {
  assert.throws(() => parseSequenceFile(`${'A'.repeat(100)}-C${'G'.repeat(101)}`), /Invalid nucleotide '-'/);
});

test('rejects multiple FASTA records and sequences outside API limits', () => {
  assert.throws(() => parseSequenceFile(`>one\n${'A'.repeat(201)}\n>two\n${'C'.repeat(201)}`), /one sequence record/);
  assert.throws(() => parseSequenceFile('A'.repeat(200)), /minimum of 201/);
  assert.throws(() => parseSequenceFile('A'.repeat(2001)), /no more than 2,000/);
});
