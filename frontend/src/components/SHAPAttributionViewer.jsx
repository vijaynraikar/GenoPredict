import React, { useEffect, useState } from 'react';
import { AlertCircle, ArrowDownRight, ArrowUpRight, Info, LoaderCircle, Sparkles } from 'lucide-react';
import GlassCard from './GlassCard';
import { fetchShapAttribution } from '../api/client';

function errorMessage(error) {
  const detail = error?.response?.data?.detail;
  return (typeof detail === 'string' ? detail : detail?.message) || error?.message || 'The SHAP calculation failed.';
}

export default function SHAPAttributionViewer({ sequence, prediction, model = 'cnn', analysisId }) {
  const [state, setState] = useState({ status: 'loading', result: null, error: '' });

  useEffect(() => {
    if (!sequence) {
      setState({ status: 'error', result: null, error: 'The submitted sequence is not available for explanation.' });
      return undefined;
    }
    const controller = new AbortController();
    setState({ status: 'loading', result: null, error: '' });
    fetchShapAttribution(sequence, { model, analysisId, signal: controller.signal })
      .then((response) => {
        if (!response?.success || !response?.result?.is_genuine) {
          throw new Error('The service did not return genuine SHAP values.');
        }
        const result = response.result;
        if (prediction && result.predicted_class !== prediction) {
          throw new Error('The explanation class does not match the displayed prediction.');
        }
        const validContributions = Array.isArray(result.top_contributions)
          && result.top_contributions.every((item) => Number.isInteger(item?.position)
            && item.position >= 1 && item.position <= 201
            && ['A', 'T', 'G', 'C', 'N'].includes(item.nucleotide)
            && Number.isFinite(item.contribution));
        if (!validContributions || !Array.isArray(result.values) || result.values.length !== 201
          || !result.values.every(Number.isFinite) || typeof result.summary !== 'string') {
          throw new Error('The SHAP result has an invalid nucleotide-position shape.');
        }
        setState({ status: 'ready', result, error: '' });
      })
      .catch((error) => {
        if (error?.name === 'CanceledError' || error?.name === 'AbortError') return;
        setState({ status: 'error', result: null, error: errorMessage(error) });
      });
    return () => controller.abort();
  }, [sequence, prediction, model, analysisId]);

  const result = state.result;
  const maxAbs = result?.top_contributions?.reduce((max, item) => Math.max(max, Math.abs(item.contribution)), 0) || 0;

  return (
    <GlassCard className="w-full" hoverEffect={false}>
      <div className="flex items-center gap-2">
        <Sparkles className="h-5 w-5 text-cyan-400" />
        <h3 className="text-lg font-bold text-white">SHAP Feature Attribution Explainability</h3>
      </div>

      {state.status === 'loading' && (
        <div role="status" className="mt-4 flex items-center gap-3 rounded-xl border border-cyan-500/25 bg-cyan-500/5 p-4 text-sm text-cyan-100">
          <LoaderCircle className="h-5 w-5 animate-spin text-cyan-300" />
          <div>
            <p className="font-semibold">Calculating nucleotide-position SHAP values…</p>
            <p className="mt-1 text-xs text-slate-400">This can take longer than the CNN prediction.</p>
          </div>
        </div>
      )}

      {state.status === 'error' && (
        <div role="alert" className="mt-4 flex items-start gap-2.5 rounded-xl border border-amber-500/30 bg-amber-500/10 p-3.5 text-sm text-amber-100">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-300" />
          <p>Genuine SHAP values are unavailable for this analysis: {state.error}</p>
        </div>
      )}

      {state.status === 'ready' && result && (
        <div className="mt-4 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-cyan-500/20 bg-slate-950/40 p-3">
            <div>
              <div className="text-xs text-slate-400">Predicted class being explained</div>
              <div className="mt-1 font-semibold text-cyan-200">
                {result.predicted_class} <span className="text-xs text-slate-400">(class {result.predicted_class_index})</span>
              </div>
            </div>
            <div className="text-right">
              <div className="text-xs text-slate-400">Method</div>
              <div className="mt-1 text-sm font-medium text-slate-200">{result.method}</div>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-x-5 gap-y-2 text-xs text-slate-300">
            <span className="inline-flex items-center gap-1.5"><ArrowUpRight className="h-4 w-4 text-emerald-400" /> Positive: moves the selected class score up</span>
            <span className="inline-flex items-center gap-1.5"><ArrowDownRight className="h-4 w-4 text-rose-400" /> Negative: moves the selected class score down</span>
            <span className="text-slate-400">Contribution unit: {result.output_units}</span>
          </div>
          <p className="text-xs text-slate-400">
            Training-background mean: {Number(result.base_value).toFixed(4)} · Current selected-class output: {Number(result.prediction_value).toFixed(4)}
          </p>

          <div className="grid gap-2 sm:grid-cols-2">
            {result.strongest_positive && (
              <div className="rounded-lg border border-emerald-500/25 bg-emerald-500/5 p-2.5 text-xs text-emerald-100">
                Strongest positive: nucleotide {result.strongest_positive.position} ({result.strongest_positive.nucleotide}),
                {' '}{result.strongest_positive.contribution >= 0 ? '+' : ''}{Number(result.strongest_positive.contribution).toFixed(4)} {result.output_units}
              </div>
            )}
            {result.strongest_negative && (
              <div className="rounded-lg border border-rose-500/25 bg-rose-500/5 p-2.5 text-xs text-rose-100">
                Strongest negative: nucleotide {result.strongest_negative.position} ({result.strongest_negative.nucleotide}),
                {' '}{Number(result.strongest_negative.contribution).toFixed(4)} {result.output_units}
              </div>
            )}
          </div>

          <div className="space-y-2" aria-label="Highest-impact nucleotide positions">
            {result.top_contributions.map((item) => {
              const positive = item.contribution >= 0;
              const width = maxAbs > 0 ? Math.max(2, Math.abs(item.contribution) / maxAbs * 100) : 0;
              return (
                <div key={item.position} title={`Nucleotide ${item.position}: ${item.nucleotide}; contribution ${item.contribution >= 0 ? '+' : ''}${item.contribution.toFixed(6)} softmax score units`} className="grid grid-cols-[5.25rem_minmax(0,1fr)_6.5rem] items-center gap-3 rounded-lg px-2 py-1.5 hover:bg-white/5">
                  <div className="font-mono text-xs text-slate-300">{item.position}: <span className="font-bold text-white">{item.nucleotide}</span></div>
                  <div className="flex h-2 overflow-hidden rounded-full bg-slate-800">
                    <div className="flex w-1/2 justify-end border-r border-slate-500/70">
                      {!positive && <div className="h-full rounded-l-full bg-rose-400" style={{ width: `${width}%` }} />}
                    </div>
                    <div className="w-1/2">
                      {positive && <div className="h-full rounded-r-full bg-emerald-400" style={{ width: `${width}%` }} />}
                    </div>
                  </div>
                  <div className={`text-right font-mono text-xs ${positive ? 'text-emerald-300' : 'text-rose-300'}`}>
                    {item.contribution >= 0 ? '+' : ''}{item.contribution.toFixed(4)}
                  </div>
                </div>
              );
            })}
          </div>

          <div className="rounded-xl border border-slate-700/70 bg-slate-950/35 p-3 text-sm text-slate-200">
            <div className="mb-1 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-cyan-200"><Sparkles className="h-3.5 w-3.5" /> Summary from computed SHAP values</div>
            <p>{result.summary}</p>
          </div>

          <div className="flex items-start gap-2 rounded-lg bg-slate-950/35 p-2.5 text-xs text-slate-400">
            <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" />
            <p>{result.representation_note} {result.background.selection} from <span className="font-mono">{result.background.dataset}</span> ({result.background.sample_size} background sequences); {result.permutation_paths} sampled permutation paths. {result.postprocessing_note} These are model-output attributions, not clinical evidence or diagnosis.</p>
          </div>
        </div>
      )}
    </GlassCard>
  );
}
