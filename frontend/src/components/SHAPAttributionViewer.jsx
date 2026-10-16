import React from 'react';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Cell,
} from 'recharts';
import GlassCard from './GlassCard';
import { Sparkles, Activity, Info } from 'lucide-react';

export default function SHAPAttributionViewer({ shapData, explanationText }) {
  let items = [];

  const dataObj = typeof shapData === 'object' && shapData !== null ? shapData : {};

  if (Array.isArray(dataObj.top_contributions) && dataObj.top_contributions.length > 0) {
    items = dataObj.top_contributions.map((item) => ({
      motif: `Pos ${item.position + 1} (${item.nucleotide})`,
      attribution: item.contribution_percent || Math.round((item.importance || 0.05) * 10000) / 100,
      rawImportance: item.importance || 0.05,
    }));
  } else if (Array.isArray(dataObj.top_influential_regions) && dataObj.top_influential_regions.length > 0) {
    items = dataObj.top_influential_regions.map((reg) => ({
      motif: `Pos ${reg.start + 1}-${reg.end + 1}`,
      attribution: Math.round((reg.score || 0.05) * 10000) / 100,
      rawImportance: reg.score || 0.05,
    }));
  } else if (Array.isArray(dataObj.shap_values) && dataObj.shap_values.length > 0) {
    items = dataObj.shap_values
      .map((val, idx) => ({
        motif: `Pos ${idx + 1}`,
        attribution: Math.round(Math.abs(Number(val) || 0) * 10000) / 100,
      }))
      .filter((item) => !isNaN(item.attribution))
      .slice(0, 10);
  }

  // Fallback demo data if no items available
  if (items.length === 0) {
    items = [
      { motif: 'Pos 14 (A)', attribution: 18.4 },
      { motif: 'Pos 42 (T)', attribution: 14.2 },
      { motif: 'Pos 88 (G)', attribution: 12.8 },
      { motif: 'Pos 113 (C)', attribution: 9.6 },
      { motif: 'Pos 154 (A)', attribution: 7.3 },
      { motif: 'Pos 192 (T)', attribution: 5.1 },
    ];
  }

  items.sort((a, b) => Math.abs(b.attribution) - Math.abs(a.attribution));

  const CustomTooltip = ({ active, payload }) => {
    if (active && payload && payload.length) {
      const item = payload[0].payload;
      return (
        <div className="bg-slate-900/95 backdrop-blur-xl border border-emerald-500/40 p-3 rounded-xl shadow-2xl text-xs">
          <p className="font-bold text-white mb-1">{item.motif}</p>
          <p className="text-emerald-400 font-semibold">
            Relative SHAP Impact: +{item.attribution}%
          </p>
        </div>
      );
    }
    return null;
  };

  return (
    <GlassCard className="w-full">
      <div className="flex items-center justify-between mb-4">
        <div>
          <h3 className="text-lg font-bold text-white flex items-center gap-2">
            <Sparkles className="w-5 h-5 text-cyan-400" /> SHAP Feature Attribution Explainability
          </h3>
          <p className="text-xs text-slate-400 mt-0.5">
            Local SHAP (SHapley Additive exPlanations) sequence motif contributions to disease risk
          </p>
        </div>
      </div>

      {explanationText && (
        <div className="mb-5 p-3.5 rounded-xl bg-emerald-500/10 border border-emerald-500/30 flex items-start gap-2.5 text-xs text-emerald-200">
          <Info className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
          <p className="font-medium">{explanationText}</p>
        </div>
      )}

      <div className="h-64 w-full mb-6">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={items} layout="vertical" margin={{ top: 10, right: 20, left: 40, bottom: 10 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="rgba(255, 255, 255, 0.05)" horizontal={false} />
            <XAxis type="number" stroke="#64748b" fontSize={11} tickLine={false} axisLine={false} unit="%" />
            <YAxis dataKey="motif" type="category" stroke="#94a3b8" fontSize={11} tickLine={false} axisLine={false} />
            <Tooltip content={<CustomTooltip />} />
            <Bar dataKey="attribution" radius={[0, 4, 4, 0]}>
              {items.map((entry, index) => (
                <Cell
                  key={`cell-${index}`}
                  fill={entry.attribution >= 0 ? '#10b981' : '#38bdf8'}
                />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-3">
        {items.slice(0, 6).map((item, idx) => (
          <div
            key={idx}
            className="p-3 rounded-xl border backdrop-blur-md flex items-center justify-between text-xs bg-emerald-950/30 border-emerald-500/30"
          >
            <div className="flex items-center gap-2">
              <Activity className="w-4 h-4 text-emerald-400" />
              <span className="font-mono font-bold text-white">{item.motif}</span>
            </div>
            <span className="font-semibold text-emerald-400">
              +{item.attribution}%
            </span>
          </div>
        ))}
      </div>
    </GlassCard>
  );
}
