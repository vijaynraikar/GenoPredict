import React from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { ArrowLeft, BookOpen, ExternalLink, FlaskConical, Microscope } from 'lucide-react';
import PageLayout from '../components/PageLayout';
import Card from '../components/common/Card';
import Button from '../components/common/Button';

const safeLinks = (links) => Object.entries(links || {}).filter(([, url]) =>
  typeof url === 'string' && url.startsWith('https://'),
);

function EvidenceCard({ icon: Icon = BookOpen, title, source, children, links = [] }) {
  return (
    <Card className="border-cyan-500/20">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-center gap-3">
          <span className="rounded-xl border border-cyan-400/20 bg-cyan-400/10 p-2 text-cyan-300"><Icon size={18} /></span>
          <div>
            <h2 className="font-bold text-slate-100">{title}</h2>
            <p className="mt-1 text-xs text-slate-400">Source: {source}</p>
          </div>
        </div>
        {links.map(([label, url]) => (
          <a key={`${label}-${url}`} href={url} target="_blank" rel="noreferrer"
            className="inline-flex items-center gap-1 text-sm text-cyan-300 hover:text-cyan-100">
            {label}<ExternalLink size={14} />
          </a>
        ))}
      </div>
      <div className="mt-4 space-y-2 text-sm leading-relaxed text-slate-300">{children}</div>
    </Card>
  );
}

function Detail({ label, value }) {
  if (value === undefined || value === null || value === '') return null;
  return <p><span className="text-slate-400">{label}: </span>{String(value)}</p>;
}

export default function SupportingEvidencePage() {
  const { state } = useLocation();
  const navigate = useNavigate();
  const evidence = state?.evidenceData;
  const blast = state?.blastData;
  const local = evidence?.local_evidence;
  const clinvar = evidence?.clinvar_evidence;
  const ncbi = evidence?.ncbi_evidence;
  // Ignore disease-to-gene fallback mappings: they are not a record matched to this result.
  const hasLocalRecord = Boolean(
    local?.found && local?.mapped_variant_info && local.mapped_variant_info.startsWith('Allele ID '),
  );
  const hasClinvarRecord = Boolean(clinvar?.verified && clinvar?.clinvar_id);
  const hasNcbiRecord = Boolean(ncbi?.verified && ncbi?.ncbi_gene_id);
  const hit = blast?.top_hit;
  const hasBlastHit = Boolean(blast?.status === 'completed' && hit?.accession && hit.accession !== 'N/A');
  const hasEvidence = hasLocalRecord || hasClinvarRecord || hasNcbiRecord || hasBlastHit;

  const clinvarLinks = hasClinvarRecord
    ? [['ClinVar record', `https://www.ncbi.nlm.nih.gov/clinvar/variation/${encodeURIComponent(clinvar.clinvar_id)}/`]]
    : [];
  const geneLinks = hasNcbiRecord
    ? [['NCBI Gene record', `https://www.ncbi.nlm.nih.gov/gene/${encodeURIComponent(ncbi.ncbi_gene_id)}`], ...safeLinks(ncbi.external_references)]
    : [];
  const blastLinks = hasBlastHit
    ? [['NCBI sequence record', typeof hit.ncbi_url === 'string' && hit.ncbi_url.startsWith('https://') ? hit.ncbi_url : `https://www.ncbi.nlm.nih.gov/nuccore/${encodeURIComponent(hit.accession)}`]]
    : [];

  return (
    <PageLayout title="Supporting Evidence" subtitle="Source records returned for this prediction">
      <div className="mx-auto max-w-5xl space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            {state?.analysisId && <p className="text-xs text-slate-400">Analysis {state.analysisId}</p>}
            {state?.prediction && <p className="mt-1 text-sm text-slate-300">CNN prediction: <strong className="text-slate-100">{state.prediction}</strong>{Number.isFinite(Number(state.confidence)) ? ` · ${Number(state.confidence).toFixed(2)}% model confidence` : ''}</p>}
          </div>
          <Button variant="outline" icon={ArrowLeft} onClick={() => navigate(-1)}>Back to Results</Button>
        </div>
        <p className="rounded-xl border border-cyan-500/20 bg-slate-950/30 p-3 text-xs leading-relaxed text-slate-400">
          These are source records returned for this analysis. A disease or gene reference is not a patient-specific variant match unless the record includes a matching variant or alleles.
        </p>

        {hasLocalRecord && (
          <EvidenceCard icon={FlaskConical} title="Local curated variant record" source="GenomeAI Local Database">
            <Detail label="Gene" value={local.gene} />
            <Detail label="Variant" value={local.variant} />
            <Detail label="Disease association in record" value={local.disease} />
            <Detail label="Clinical significance" value={local.clinical_significance} />
            <Detail label="Record details" value={local.known_disease_association} />
            <Detail label="Record identifier and alleles" value={local.mapped_variant_info} />
          </EvidenceCard>
        )}

        {hasClinvarRecord && (
          <EvidenceCard icon={BookOpen} title="ClinVar variant record" source={clinvar.source || 'NCBI ClinVar API'} links={clinvarLinks}>
            <Detail label="ClinVar variation ID" value={clinvar.clinvar_id} />
            <Detail label="Variant" value={clinvar.title} />
            <Detail label="Clinical significance" value={clinvar.clinical_significance} />
            <Detail label="Review status" value={clinvar.review_status} />
            <Detail label="Associated condition(s) in record" value={Array.isArray(clinvar.associated_diseases) ? clinvar.associated_diseases.join('; ') : null} />
            <Detail label="HGVS / sequence description" value={clinvar.hgvs} />
          </EvidenceCard>
        )}

        {hasNcbiRecord && (
          <EvidenceCard icon={Microscope} title="Gene reference" source={ncbi.source || 'NCBI Gene API'} links={geneLinks}>
            <Detail label="Gene" value={[ncbi.official_symbol, ncbi.gene_name].filter(Boolean).join(' — ')} />
            <Detail label="NCBI Gene ID" value={ncbi.ncbi_gene_id} />
            <Detail label="Chromosome / location" value={[ncbi.chromosome, ncbi.cytogenetic_location].filter(Boolean).join(' · ')} />
            <Detail label="Gene summary" value={ncbi.gene_summary && !ncbi.gene_summary.includes('essential genomic loci associated with cellular pathway regulation') ? ncbi.gene_summary : null} />
            <p className="text-xs text-slate-400">This is a gene reference returned for the analysis; it does not establish that a variant was detected in the uploaded sequence.</p>
          </EvidenceCard>
        )}

        {hasBlastHit && (
          <EvidenceCard icon={Microscope} title="Sequence similarity match" source="NCBI BLAST" links={blastLinks}>
            <Detail label="Matched sequence" value={hit.description} />
            <Detail label="Gene" value={hit.gene} />
            <Detail label="Accession" value={hit.accession} />
            <Detail label="Identity" value={Number.isFinite(Number(hit.identity)) ? `${hit.identity}%` : null} />
            <Detail label="Query coverage" value={Number.isFinite(Number(hit.coverage)) ? `${hit.coverage}%` : null} />
            <p className="text-xs text-slate-400">Sequence similarity is not, by itself, evidence that a disease-associated variant is present.</p>
          </EvidenceCard>
        )}

        {!hasEvidence && (
          <Card className="py-10 text-center">
            <p className="text-base font-semibold text-slate-200">No supporting evidence available.</p>
          </Card>
        )}
      </div>
    </PageLayout>
  );
}
