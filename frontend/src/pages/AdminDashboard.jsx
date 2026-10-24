import React, { useEffect, useState } from 'react';
import { Activity, CheckCircle2, XCircle, AlertTriangle, RefreshCw } from 'lucide-react';
import AppLayout from '../layouts/AppLayout';
import { fetchDashboardOverview } from '../api/client';
import trainingClassCounts from '../data/cnnTrainingClassCounts.json';

const CLASS_COLORS = ['#22D3EE', '#A78BFA', '#C084FC', '#F472B6', '#D946EF', '#67E8F9', '#8B5CF6', '#EC4899', '#7C3AED', '#2DD4BF'];
const CLASS_GRADIENT_ENDS = ['#0891B2', '#7C3AED', '#9333EA', '#DB2777', '#A21CAF', '#0891B2', '#6D28D9', '#BE185D', '#5B21B6', '#0F766E'];

function piePoint(cx, cy, rx, ry, angle) {
  const radians = (angle * Math.PI) / 180;
  return { x: cx + Math.cos(radians) * rx, y: cy + Math.sin(radians) * ry };
}

function sectorDonutPath(cx, cy, outerRadius, innerRadius, startAngle, endAngle) {
  const gap = Math.min(1.2, Math.max(0.25, (endAngle - startAngle) * 0.12));
  const start = startAngle + gap / 2;
  const end = endAngle - gap / 2;
  if (end <= start) return '';
  const outerStart = piePoint(cx, cy, outerRadius, outerRadius, start);
  const outerEnd = piePoint(cx, cy, outerRadius, outerRadius, end);
  const innerEnd = piePoint(cx, cy, innerRadius, innerRadius, end);
  const innerStart = piePoint(cx, cy, innerRadius, innerRadius, start);
  const largeArc = end - start > 180 ? 1 : 0;
  return `M ${outerStart.x} ${outerStart.y} A ${outerRadius} ${outerRadius} 0 ${largeArc} 1 ${outerEnd.x} ${outerEnd.y} L ${innerEnd.x} ${innerEnd.y} A ${innerRadius} ${innerRadius} 0 ${largeArc} 0 ${innerStart.x} ${innerStart.y} Z`;
}

function DiseaseClassesPieChart({ classes, colors, total }) {
  const [hoveredIndex, setHoveredIndex] = useState(null);
  const cx = 170;
  const cy = 170;
  const radius = 139;
  const innerRadius = 82;
  let angle = -90;
  const slices = classes.map((item, index) => {
    const startAngle = angle;
    angle += (Number(item.training_samples) / total) * 360;
    const endAngle = angle;
    const midAngle = (startAngle + endAngle) / 2;
    const radians = (midAngle * Math.PI) / 180;
    return {
      ...item,
      index,
      startAngle,
      endAngle,
      percentage: total ? (Number(item.training_samples) / total) * 100 : 0,
      color: colors[index % colors.length],
      gradientEnd: CLASS_GRADIENT_ENDS[index % CLASS_GRADIENT_ENDS.length],
      offsetX: Math.cos(radians) * 4,
      offsetY: Math.sin(radians) * 4,
    };
  });
  const hoveredSlice = slices.find((slice) => slice.index === hoveredIndex);

  return (
    <div className="relative h-[300px] w-full overflow-hidden rounded-xl bg-[radial-gradient(ellipse_at_50%_48%,rgba(124,58,237,0.12),rgba(8,39,42,0)_58%)] md:h-[400px] xl:h-[440px]" aria-label="CNN training class distribution">
      <svg viewBox="0 0 340 340" preserveAspectRatio="xMidYMid meet" role="img" aria-label={`Circular doughnut chart of ${total.toLocaleString()} CNN training examples`} className="h-full w-full">
        <defs>
          <filter id="pie-shadow" x="-15%" y="-15%" width="130%" height="130%">
            <feDropShadow dx="0" dy="3" stdDeviation="5" floodColor="#020617" floodOpacity="0.48" />
          </filter>
          <filter id="pie-glow" x="-15%" y="-15%" width="130%" height="130%">
            <feDropShadow dx="0" dy="0" stdDeviation="7" floodColor="#A78BFA" floodOpacity="0.7" />
          </filter>
          {slices.map((slice) => (
            <linearGradient key={slice.index} id={`pie-slice-gradient-${slice.index}`} x1="0" y1="0" x2="1" y2="1">
              <stop offset="0%" stopColor={slice.color} />
              <stop offset="100%" stopColor={slice.gradientEnd} />
            </linearGradient>
          ))}
          <radialGradient id="pie-center-gradient">
            <stop offset="0%" stopColor="#102B38" />
            <stop offset="100%" stopColor="#071D27" />
          </radialGradient>
        </defs>

        {slices.map((slice) => {
          return (
            <g
              key={slice.index}
                onMouseEnter={() => setHoveredIndex(slice.index)}
                onMouseLeave={() => setHoveredIndex(null)}
                onFocus={() => setHoveredIndex(slice.index)}
                onBlur={() => setHoveredIndex(null)}
                tabIndex={0}
                role="graphics-symbol"
                aria-label={`${slice.name}: ${Number(slice.training_samples).toLocaleString()} examples, ${slice.percentage.toFixed(1)} percent`}
                className="cursor-pointer outline-none"
                filter={hoveredIndex === slice.index ? 'url(#pie-glow)' : 'url(#pie-shadow)'}
                transform={hoveredIndex === slice.index ? `translate(${slice.offsetX} ${slice.offsetY})` : undefined}
                style={{ transition: 'transform 180ms ease, filter 180ms ease' }}
              >
                <path d={sectorDonutPath(cx, cy, radius, innerRadius, slice.startAngle, slice.endAngle)} fill={`url(#pie-slice-gradient-${slice.index})`} stroke={hoveredIndex === slice.index ? '#F5F3FF' : 'rgba(232,226,255,0.72)'} strokeWidth={hoveredIndex === slice.index ? 1.8 : 0.8} />
                <title>{`${slice.name} · ${Number(slice.training_samples).toLocaleString()} training examples · ${slice.percentage.toFixed(2)}%`}</title>
            </g>
          );
        })}
        <circle cx={cx} cy={cy} r={innerRadius - 1} fill="url(#pie-center-gradient)" stroke="rgba(196,181,253,0.24)" strokeWidth="1" />
        <text x={cx} y={cy - 7} textAnchor="middle" fill="#F5F3FF" fontSize="19" fontWeight="800" letterSpacing="-0.5">{total.toLocaleString()}</text>
        <text x={cx} y={cy + 13} textAnchor="middle" fill="#A9C2C4" fontSize="9" fontWeight="600" letterSpacing="1.1">TRAINING SAMPLES</text>
      </svg>
      {hoveredSlice && (
        <div className="pointer-events-none absolute left-1/2 top-2 z-10 w-max max-w-[92%] -translate-x-1/2 rounded-xl border border-[rgba(192,132,252,0.32)] bg-[#071D27]/95 px-3 py-2 text-[10px] text-[#A9C2C4] shadow-[0_8px_30px_rgba(124,58,237,0.18)] backdrop-blur-md">
          <p className="font-semibold text-[#F5F3FF]">{hoveredSlice.name}</p>
          <p className="mt-0.5">{Number(hoveredSlice.training_samples).toLocaleString()} examples · {hoveredSlice.percentage.toFixed(2)}% of training data</p>
        </div>
      )}
    </div>
  );
}

function formatActionType(action) {
  if (!action) return 'Action';
  const labels = {
    LOGIN_SUCCESS: 'Login (Successful)', USER_LOGIN: 'Login (Successful)', LOGIN_FAILED: 'Login (Failed)',
    LOGOUT: 'User Logout', USER_LOGOUT: 'User Logout', USER_REGISTER: 'User Registered',
    PATIENT_CREATED: 'Patient Created', PATIENT_UPDATED: 'Patient Updated', PATIENT_LOOKUP: 'Patient Lookup',
    PATIENT_RECORD_ACCESSED: 'Patient Accessed', VCF_UPLOAD_STARTED: 'VCF Upload Started',
    VCF_UPLOAD_SUCCESS: 'VCF Uploaded', VCF_UPLOAD_FAILED: 'VCF Upload Failed',
    FILE_VALIDATION_SUCCESS: 'File Validated', FILE_VALIDATION_FAILED: 'Validation Failed',
    ANALYSIS_STARTED: 'Analysis Started', ANALYSIS_COMPLETED: 'Analysis Completed', ANALYSIS_FAILED: 'Analysis Failed',
    REPORT_GENERATED: 'Report Generated', REPORT_DOWNLOADED: 'Report Downloaded', CASE_OPENED: 'Case Opened',
    CASE_REVIEWED: 'Case Reviewed', VCF_FILE_DOWNLOADED: 'VCF Downloaded',
  };
  return labels[action] || action.replace(/_/g, ' ').toLowerCase().replace(/\b\w/g, (c) => c.toUpperCase());
}

function formatDateTime(value) {
  if (!value) return '—';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString('en-GB', {
    day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit', hour12: true,
  });
}

function MetricCard({ label, value, note }) {
  return (
    <div className="glass-panel p-4 border border-[rgba(147,231,231,0.2)]">
      <p className="text-[11px] font-semibold uppercase tracking-wide text-[#A9C2C4]">{label}</p>
      <p className="mt-2 text-2xl font-black text-[#E7F4F4]">{value}</p>
      {note && <p className="mt-1 text-[10px] text-[#6B8B8E]">{note}</p>}
    </div>
  );
}

export default function AdminDashboard() {
  const [loading, setLoading] = useState(true);
  const [overview, setOverview] = useState(null);

  useEffect(() => {
    let mounted = true;
    fetchDashboardOverview()
      .then((response) => {
        if (mounted && response?.success) setOverview(response);
      })
      .catch(() => {
        if (mounted) setOverview(null);
      })
      .finally(() => {
        if (mounted) setLoading(false);
      });
    return () => { mounted = false; };
  }, []);

  const metrics = overview?.model_metrics || {};
  const accuracy = metrics.test_accuracy ?? metrics.accuracy;
  const classes = Array.isArray(overview?.class_mapping)
    ? overview.class_mapping.map((item) => ({
        ...item,
        training_samples: Number.isFinite(item.training_samples)
          ? item.training_samples
          : trainingClassCounts.class_counts[String(item.index)] ?? null,
      }))
    : [];
  const totalTrainingExamples = classes.reduce((total, item) => total + (Number.isFinite(item.training_samples) ? item.training_samples : 0), 0);
  const classColumns = [classes.slice(0, Math.ceil(classes.length / 2)), classes.slice(Math.ceil(classes.length / 2))].filter((column) => column.length);
  const activities = Array.isArray(overview?.recent_activity) ? overview.recent_activity : [];

  return (
    <AppLayout>
      <div className="space-y-5">
        <header>
          <h1 className="text-xl sm:text-2xl font-extrabold text-[#E7F4F4] tracking-tight">GenomeAI Model Overview</h1>
          <p className="text-xs text-[#A9C2C4] mt-1">CNN output classes, saved evaluation metrics, and current laboratory records.</p>
        </header>

        <section className="grid grid-cols-1 xl:grid-cols-2 gap-4">
          <div className="glass-panel flex flex-col p-5 border border-[rgba(147,231,231,0.2)] xl:col-span-2">
            <div className="mb-4 flex items-start justify-between gap-3">
              <div>
                <h2 className="text-sm font-bold text-[#E7F4F4]">CNN Disease Classes</h2>
                <p className="text-[10px] text-[#A9C2C4] mt-1">CNN training dataset distribution; this is not patient prevalence.</p>
              </div>
              <div className="flex shrink-0 flex-col items-end gap-1">
                <span className="rounded-full border border-[rgba(147,231,231,0.2)] bg-[rgba(9,38,41,0.5)] px-2.5 py-1 text-[9px] font-semibold text-[#A9C2C4]">{classes.length} classes</span>
                <span className="text-[9px] font-mono font-semibold text-[#19E6E6]">{totalTrainingExamples.toLocaleString()} samples</span>
              </div>
            </div>
            {classes.length ? (
              classes.every(({ training_samples }) => Number.isFinite(training_samples)) ? (
                <div className="flex w-full flex-col items-center gap-4 xl:flex-row xl:gap-6" aria-label="CNN training dataset class distribution">
                  <div className="w-full xl:w-[42%]">
                    <DiseaseClassesPieChart classes={classes} colors={CLASS_COLORS} total={totalTrainingExamples} />
                  </div>
                  <div className="grid w-full min-w-0 gap-x-5 gap-y-3 xl:w-[58%] md:grid-cols-2" aria-label="Training examples by class">
                    {classColumns.map((column, columnIndex) => (
                      <div key={columnIndex} role="list" aria-label={`Training class group ${columnIndex + 1}`}>
                        <div className="mb-1 grid grid-cols-[10px_minmax(0,1fr)_48px_72px] gap-2 px-2 text-[9px] font-semibold uppercase tracking-wide text-[#6B8B8E]" aria-hidden="true">
                          <span /> <span>Disease class</span><span className="text-right">Share</span><span className="text-right">Count</span>
                        </div>
                        <div className="grid grid-cols-1 gap-1">
                          {column.map(({ index, name, training_samples }) => {
                            const percentage = totalTrainingExamples ? (Number(training_samples) / totalTrainingExamples) * 100 : 0;
                            return (
                              <div
                                key={index}
                                role="listitem"
                                className="grid min-w-0 grid-cols-[10px_minmax(0,1fr)_48px_72px] items-center gap-2 rounded-lg px-2 py-2 text-xs text-[#A9C2C4] transition-colors hover:bg-[rgba(147,231,231,0.07)]"
                                title={`${name}: ${Number(training_samples).toLocaleString()} examples, ${percentage.toFixed(2)}% of training data`}
                              >
                                <span className="h-3 w-3 rounded-full" style={{ backgroundColor: CLASS_COLORS[index % CLASS_COLORS.length] }} />
                                <span className="min-w-0 whitespace-normal break-words leading-5">{name}</span>
                                <span className="text-right text-[10px] tabular-nums text-[#8FA9AB]">{percentage.toFixed(1)}%</span>
                                <span className="text-right font-mono text-[11px] font-semibold tabular-nums text-[#E7F4F4]">{Number(training_samples).toLocaleString()}</span>
                              </div>
                            );
                          })}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              ) : (
                <div className="space-y-1.5" role="list" aria-label="CNN model output classes">
                  {classes.map(({ index, name }) => (
                    <div key={index} role="listitem" className="flex items-center gap-2 text-xs text-[#E7F4F4]">
                      <span className="w-6 h-6 shrink-0 rounded-md bg-[rgba(25,230,230,0.12)] text-[#19E6E6] text-[10px] font-bold flex items-center justify-center">{index}</span>
                      <span>{name}</span><span className="ml-auto text-[10px] text-[#6B8B8E]">Training examples: Not available</span>
                    </div>
                  ))}
              </div>
              )
            ) : (
              <p className="py-8 text-center text-xs text-[#A9C2C4]">Class mapping not available.</p>
            )}
          </div>

          <div className="glass-panel self-start p-5 border border-[rgba(147,231,231,0.2)] xl:col-span-2">
            <div className="mb-3 flex flex-wrap items-start justify-between gap-2">
              <div>
                <h2 className="text-sm font-bold text-[#E7F4F4]">CNN Model Accuracy</h2>
                <p className="text-[10px] text-[#A9C2C4] mt-1">{metrics.model_name || 'Model name not available'}</p>
              </div>
              <span className="text-[9px] text-[#6B8B8E]">Source: {metrics.source || 'Not available'}</span>
            </div>
            {Number.isFinite(Number(accuracy)) ? (
              <div className="flex min-h-[250px] flex-col items-center justify-center" aria-label="Saved CNN test accuracy">
                <p className="text-6xl font-black tracking-tight text-[#19E6E6]">{Number(accuracy).toFixed(2)}%</p>
                <p className="mt-2 text-sm font-semibold text-[#E7F4F4]">Test accuracy</p>
                <p className="mt-1 text-[10px] text-[#A9C2C4]">Reported in the saved model evaluation</p>
                {Number.isFinite(Number(metrics.test_samples)) && (
                  <p className="mt-3 text-[10px] text-[#6B8B8E]">Test set: {Number(metrics.test_samples).toLocaleString()} samples</p>
                )}
                </div>
            ) : (
              <div className="flex min-h-[250px] items-center justify-center text-center text-xs text-[#A9C2C4]">CNN test accuracy: Not available</div>
            )}
          </div>
        </section>

        <section className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <MetricCard
            label="Patient Records"
            value={overview?.patient_records != null ? Number(overview.patient_records).toLocaleString() : 'Not available'}
            note="Current authenticated laboratory database"
          />
          <MetricCard
            label="Completed CNN Predictions"
            value={overview?.completed_cnn_predictions != null ? Number(overview.completed_cnn_predictions).toLocaleString() : 'Not available'}
            note="Completed CNN predictions saved in database history"
          />
        </section>

        <section className="glass-panel shadow-lg overflow-hidden border border-[rgba(147,231,231,0.2)]">
          <div className="p-4 border-b border-[rgba(147,231,231,0.18)]">
            <h2 className="text-sm font-bold text-[#E7F4F4] flex items-center gap-2"><Activity className="w-4 h-4 text-[#19E6E6]" /> Recent Activity</h2>
            <p className="text-[10px] text-[#A9C2C4] mt-1">Latest activity records saved in the database</p>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-[rgba(147,231,231,0.18)] text-[11px] text-[#A9C2C4] font-semibold bg-[rgba(9,38,41,0.7)]">
                  <th className="py-2.5 px-4">Date &amp; Time</th><th className="py-2.5 px-4">Actor</th>
                  <th className="py-2.5 px-4">Action</th><th className="py-2.5 px-4">Target / Entity</th><th className="py-2.5 px-4">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[rgba(147,231,231,0.1)]">
                {loading ? (
                  <tr><td colSpan={5} className="py-10 text-center text-[#A9C2C4]"><RefreshCw className="w-5 h-5 mx-auto animate-spin text-[#19E6E6] mb-2" />Loading recent activity…</td></tr>
                ) : activities.length ? activities.map((item) => (
                  <tr key={item.activity_id || item.id} className="hover:bg-[rgba(25,230,230,0.06)] transition-colors">
                    <td className="py-3 px-4 text-[#A9C2C4] whitespace-nowrap">{formatDateTime(item.created_at || item.datetime)}</td>
                    <td className="py-3 px-4 font-medium text-[#E7F4F4]">{item.actor_name || item.actor_email || 'System'}</td>
                    <td className="py-3 px-4 text-[#A9C2C4] font-medium">{formatActionType(item.action_type || item.status)}</td>
                    <td className="py-3 px-4 text-[#A9C2C4] font-mono text-[11px]">{item.case_id || item.patient_id || item.entity_id || '—'}</td>
                    <td className="py-3 px-4">
                      {item.status === 'SUCCESS' && <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[10px] font-semibold bg-emerald-950/60 text-emerald-300 border border-emerald-500/30"><CheckCircle2 className="w-2.5 h-2.5" />Success</span>}
                      {item.status === 'FAILURE' && <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[10px] font-semibold bg-rose-950/60 text-rose-300 border border-rose-500/30"><XCircle className="w-2.5 h-2.5" />Failed</span>}
                      {item.status === 'STARTED' && <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[10px] font-semibold bg-amber-950/60 text-amber-300 border border-amber-500/30"><AlertTriangle className="w-2.5 h-2.5" />In Progress</span>}
                    </td>
                  </tr>
                )) : (
                  <tr><td colSpan={5} className="py-10 text-center text-[#A9C2C4]">
                    <Activity className="w-7 h-7 mx-auto text-[#6B8B8E] mb-2 stroke-[1.5]" />
                    <p className="font-semibold text-[#E7F4F4]">No recent activity</p>
                    <p className="text-[11px] mt-0.5">Database activity will appear here when it is recorded.</p>
                  </td></tr>
                )}
              </tbody>
            </table>
          </div>
        </section>
      </div>
    </AppLayout>
  );
}
