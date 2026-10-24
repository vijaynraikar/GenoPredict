import React, { useMemo } from 'react';
import { ArrowDown, Dna } from 'lucide-react';
import Card, { CardHeader } from './common/Card';
import { compareAlignedSequences } from '../utils/sequenceComparison';

const REFERENCE_BASE_STYLES = {
  A: 'border-cyan-300/50 bg-cyan-400/20 text-cyan-100',
  T: 'border-sky-300/50 bg-sky-400/20 text-sky-100',
  G: 'border-violet-300/50 bg-violet-400/20 text-violet-100',
  C: 'border-teal-300/50 bg-teal-400/20 text-teal-100',
  N: 'border-slate-400/40 bg-slate-500/20 text-slate-200',
};

const UPLOADED_BASE_STYLES = {
  A: 'border-slate-400/40 bg-slate-400/15 text-slate-100',
  T: 'border-slate-400/40 bg-slate-400/15 text-slate-100',
  G: 'border-slate-400/40 bg-slate-400/15 text-slate-100',
  C: 'border-slate-400/40 bg-slate-400/15 text-slate-100',
  N: 'border-slate-500/40 bg-slate-600/20 text-slate-300',
};

function SequenceDiagram({ observed, reference, differences = [] }) {
  const differenceByPosition = new Map(differences.map((item) => [item.position, item]));

  return (
    <div className="rounded-2xl border border-[rgba(147,231,231,0.18)] bg-[linear-gradient(135deg,rgba(9,38,41,0.82),rgba(4,22,28,0.86))] p-3 sm:p-5">
      <div className="mb-4 flex flex-wrap items-center gap-x-5 gap-y-2 text-[11px] text-slate-300">
        {reference ? (
          <>
            <span className="inline-flex items-center gap-2"><span className="h-3 w-3 rounded-sm border border-cyan-300/60 bg-cyan-400/30" />Reference / original (upper base)</span>
            <span className="inline-flex items-center gap-2"><span className="h-3 w-3 rounded-sm border border-slate-300/50 bg-slate-400/25" />Uploaded (lower base)</span>
            <span className="inline-flex items-center gap-2"><span className="h-3 w-3 rounded-full border-2 border-orange-300 bg-orange-500/70 shadow-[0_0_10px_rgba(249,115,22,0.45)]" />Verified difference</span>
          </>
        ) : (
          <span className="inline-flex items-center gap-2"><span className="h-3 w-3 rounded-sm border border-slate-300/50 bg-slate-400/25" />Uploaded DNA sequence</span>
        )}
      </div>

      <div
        className="grid grid-cols-[repeat(10,minmax(0,1fr))] gap-1.5 sm:grid-cols-[repeat(16,minmax(0,1fr))] sm:gap-2 xl:grid-cols-[repeat(20,minmax(0,1fr))]"
        role="img"
        aria-label={reference ? 'Reference and uploaded DNA bases paired by sequence position' : 'Uploaded DNA sequence bases numbered by position'}
      >
        {Array.from(observed, (uploadedBase, index) => {
          const position = index + 1;
          const referenceBase = reference?.[index];
          const difference = differenceByPosition.get(position);
          return (
            <div
              key={position}
              className="flex min-w-0 flex-col items-center rounded-lg border border-white/[0.035] bg-[#061C21]/45 px-0.5 py-1.5 sm:py-2"
              title={reference ? `Position ${position}: ${referenceBase} → ${uploadedBase}${difference ? ' (verified difference)' : ''}` : `Uploaded position ${position}: ${uploadedBase}`}
            >
              <span className="mb-1 font-mono text-[8px] leading-none tabular-nums text-slate-500 sm:text-[9px]">{position}</span>
              {reference && (
                <span className={`flex h-6 w-6 items-center justify-center rounded-md border font-mono text-xs font-black sm:h-7 sm:w-7 ${REFERENCE_BASE_STYLES[referenceBase] || 'border-slate-600 bg-slate-700 text-slate-300'}`}>
                  {referenceBase}
                </span>
              )}
              {reference && (
                <span className="flex h-4 items-center justify-center" aria-hidden="true">
                  {difference ? <ArrowDown className="h-3.5 w-3.5 text-orange-400" strokeWidth={3} /> : <span className="h-3 w-px bg-cyan-200/25" />}
                </span>
              )}
              <span className={`relative flex h-6 w-6 items-center justify-center rounded-md border font-mono text-xs font-black sm:h-7 sm:w-7 ${difference ? 'rounded-full border-orange-200 bg-gradient-to-br from-orange-400 to-red-500 text-white shadow-[0_0_14px_rgba(249,115,22,0.62)] ring-2 ring-orange-300/35' : (UPLOADED_BASE_STYLES[uploadedBase] || 'border-slate-600 bg-slate-700 text-slate-300')}`}>
                {uploadedBase}
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
}

function DifferenceList({ differences, reference }) {
  if (!differences.length) {
    return (
      <p className="mt-4 rounded-lg border border-emerald-400/20 bg-emerald-400/5 px-3 py-2 text-xs text-emerald-200">
        No base differences were found among comparable, non-ambiguous positions in this aligned sequence.
      </p>
    );
  }

  return (
    <div className="mt-4 space-y-2" aria-label="Verified nucleotide differences">
      {differences.map((difference) => {
        const genomicVariant = reference.verified_variants?.find((variant) => variant.sequence_position === difference.position);
        return (
          <div key={difference.position} className="rounded-xl border border-orange-400/25 bg-orange-500/[0.07] px-3 py-2.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="font-mono text-xs font-bold text-orange-100">
                Position {difference.position}: {difference.referenceBase} <span className="px-1 text-orange-300">→</span> {difference.observedBase}
              </p>
              {genomicVariant && reference.chromosome && (
                <span className="text-[10px] text-slate-400">
                  GRCh38 {reference.chromosome}:{Number(genomicVariant.position).toLocaleString()} · REF {genomicVariant.reference} → ALT {genomicVariant.alternate}
                </span>
              )}
            </div>
            {difference.codonChange && (
              <p className="mt-1 text-[10px] text-violet-100">
                Verified coding change: <span className="font-mono font-bold">{difference.codonChange.referenceCodon}</span> ({difference.codonChange.referenceAminoAcid})
                <span className="mx-1.5 text-slate-500">→</span>
                <span className="font-mono font-bold">{difference.codonChange.observedCodon}</span> ({difference.codonChange.observedAminoAcid})
              </p>
            )}
          </div>
        );
      })}
    </div>
  );
}

export default function DNASequenceComparison({ sequence, reference }) {
  const observed = String(sequence || '').replace(/\s+/g, '').toUpperCase();
  const hasVerifiedReference = Boolean(
    reference?.verified === true && reference?.alignment_verified === true &&
    typeof reference?.source === 'string' && reference.source.trim() && typeof reference.sequence === 'string',
  );
  const comparison = useMemo(() => (
    hasVerifiedReference
      ? compareAlignedSequences(observed, reference.sequence, reference.reading_frame)
      : { comparable: false, differences: [] }
  ), [hasVerifiedReference, observed, reference]);
  const canCompare = hasVerifiedReference && comparison.comparable;

  return (
    <Card>
      <CardHeader
        title="DNA Sequence Comparison"
        subtitle={`${observed.length.toLocaleString()} uploaded nucleotides${canCompare ? ' · aligned by sequence position' : ''}`}
        icon={Dna}
      />

      {canCompare ? (
        <>
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-cyan-500/20 bg-cyan-500/5 p-3 text-[10px] text-slate-300">
            <span className="min-w-0">Reference: <strong className="text-cyan-200">{reference.source}</strong>{reference.assembly ? ` · ${reference.assembly}` : ''}</span>
            <span className="text-slate-300">
              {reference.chromosome && reference.start_position != null && reference.end_position != null
                ? `${reference.chromosome}:${Number(reference.start_position).toLocaleString()}–${Number(reference.end_position).toLocaleString()}`
                : reference.accession || 'Locus unavailable'}
              {reference.strand ? ` · strand ${reference.strand}` : ''}
              {Number.isFinite(Number(reference.identity_percent)) ? ` · ${Number(reference.identity_percent).toFixed(2)}% identity` : ''}
              {Number.isFinite(Number(reference.query_coverage_percent)) ? ` · ${Number(reference.query_coverage_percent).toFixed(1)}% query coverage` : ''}
            </span>
          </div>
          <p className="mb-4 text-[10px] text-slate-400">Each column pairs one reference base above its uploaded base. Arrows mark verified sequence differences; the CNN prediction does not determine these differences.</p>
          <SequenceDiagram observed={observed} reference={reference.sequence} differences={comparison.differences} />
          <DifferenceList differences={comparison.differences} reference={reference} />
        </>
      ) : (
          <SequenceDiagram observed={observed} />
      )}
    </Card>
  );
}
