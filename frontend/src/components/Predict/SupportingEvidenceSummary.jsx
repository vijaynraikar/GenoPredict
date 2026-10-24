import { useNavigate } from 'react-router-dom';
import { FileCheck, ArrowRight, ShieldCheck, Database, CheckCircle2, Info, Loader2 } from 'lucide-react';
import styles from './BlastCard.module.css';

export default function SupportingEvidenceSummary({ blastData, predictionResult, sequence, evidenceData, isLoading = false }) {
  const navigate = useNavigate();

  const evidence = evidenceData || predictionResult?.evidence;
  const blast = blastData || predictionResult?.blast;

  const clinvar = evidence?.clinvar_evidence;
  const ncbiGene = evidence?.ncbi_evidence;
  const local = evidence?.local_evidence;
  const topHit = blast?.top_hit;
  const hasLocalRecord = Boolean(
    local?.found && local?.mapped_variant_info && local.mapped_variant_info.startsWith('Allele ID '),
  );
  const evidenceSources = [
    hasLocalRecord && 'GenomeAI Local Database',
    clinvar?.verified && clinvar?.clinvar_id && 'NCBI ClinVar API',
    ncbiGene?.verified && ncbiGene?.ncbi_gene_id && 'NCBI Gene API',
  ].filter(Boolean);
  const hasBlastMatch = Boolean(
    blast?.status === 'completed' && topHit?.accession && topHit.accession !== 'N/A',
  );
  const matchesCount = evidenceSources.length + (hasBlastMatch ? 1 : 0);
  const hasEvidence = matchesCount > 0;

  const statusText = isLoading 
    ? 'Processing' 
    : (hasEvidence ? 'Available' : 'No Matches Found');

  const statusColor = isLoading 
    ? '#38bdf8' 
    : (hasEvidence ? '#4ade80' : '#f59e0b');

  const lastUpdated = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

  const handleViewEvidence = () => {
    const evidenceState = {
      prediction: predictionResult?.predicted_disease,
      confidence: predictionResult?.confidence,
      analysisId: predictionResult?.analysis_id,
      blastData: blast,
      evidenceData: evidence,
    };
    navigate('/evidence', { state: evidenceState });
  };

  return (
    <div className={styles.blastCard} style={{ padding: '20px', margin: '20px 0' }}>
      <div className={styles.cardHeader} style={{ borderBottom: 'none', paddingBottom: '0' }}>
        <div className={styles.titleGroup}>
          <h3>
            <FileCheck size={20} style={{ color: '#38bdf8' }} />
            Supporting Evidence
          </h3>
          <p className={styles.secSub}>
            Sources and matches returned for this analysis.
          </p>
        </div>

        {/* Compact Status */}
        <div>
          {isLoading ? (
            <span className={`${styles.statusBadge} ${styles.statusLoading}`}>
              <Loader2 size={14} className="spin" />
              Retrieving Evidence...
            </span>
          ) : hasEvidence ? (
            <span className={`${styles.statusBadge} ${styles.statusSuccess}`}>
              <CheckCircle2 size={14} />
              Evidence Available
            </span>
          ) : (
            <span 
              className={`${styles.statusBadge} ${styles.statusInfo}`}
              style={{ color: '#f59e0b', borderColor: 'rgba(245, 158, 11, 0.3)', background: 'rgba(245, 158, 11, 0.1)' }}
            >
              <Info size={14} />
              No Matches Found
            </span>
          )}
        </div>
      </div>

      {/* Summary Metrics Grid */}
      <div className={styles.summaryGrid6} style={{ marginTop: '16px', marginBottom: '16px' }}>
        <div className={styles.summaryItem}>
          <span className={styles.sumLabel}>Evidence Status</span>
          <strong className={styles.sumVal} style={{ color: statusColor }}>
            {statusText}
          </strong>
        </div>

        <div className={styles.summaryItem}>
          <span className={styles.sumLabel}>Evidence Sources</span>
          <strong className={styles.sumVal} style={{ fontSize: '0.82rem', color: '#38bdf8' }}>
            {evidenceSources.length > 0 || hasBlastMatch
              ? [...evidenceSources, ...(hasBlastMatch ? ['NCBI Sequence Similarity'] : [])].join(', ')
              : 'None'}
          </strong>
        </div>

        <div className={styles.summaryItem}>
          <span className={styles.sumLabel}>Matches Found</span>
          <strong className={styles.sumVal} style={{ color: matchesCount > 0 ? '#38bdf8' : '#cbd5e1' }}>
            {matchesCount} Match{matchesCount !== 1 ? 'es' : ''}
          </strong>
        </div>

        <div className={styles.summaryItem}>
          <span className={styles.sumLabel}>Last Updated</span>
          <strong className={styles.sumVal}>{lastUpdated}</strong>
        </div>
      </div>

      {/* Action Navigation */}
      <div style={{ display: 'flex', justifyContent: 'flex-end' }}>
        <button
          type="button"
          className={styles.primaryBtn}
          onClick={handleViewEvidence}
          style={{ background: 'linear-gradient(135deg, #0284c7 0%, #2563eb 100%)' }}
        >
          View Supporting Evidence
          <ArrowRight size={16} />
        </button>
      </div>
    </div>
  );
}
