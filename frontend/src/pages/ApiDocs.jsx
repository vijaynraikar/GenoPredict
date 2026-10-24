import React, { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import {
  Dna, ShieldCheck, Cpu, Database, Sparkles, Activity, FileText, Clock,
  Users, ChevronDown, ChevronUp, Layers, CheckCircle2, AlertTriangle,
  Building2, GraduationCap, Microscope, BookOpen, BarChart2, Code, Terminal
} from 'lucide-react';

import PageLayout from '../components/PageLayout';
import GlassCard from '../components/GlassCard';
import GradientButton from '../components/GradientButton';
import { fetchModelMetrics } from '../api/client';

const SUPPORTED_DISEASES = [
  { name: 'Healthy / Benign Sequence', category: 'Baseline', desc: 'Benign & likely benign non-pathogenic genomic variants.' },
  { name: 'Hereditary Breast & Ovarian Cancer (HBOC)', category: 'Oncology', desc: 'Pathogenic BRCA1 & BRCA2 genomic risk variants.' },
  { name: 'Breast Cancer', category: 'Oncology', desc: 'Genomic risk variants associated with PALB2 & CHEK2 alterations.' },
  { name: 'Lung Cancer', category: 'Oncology', desc: 'Somatic & germline sequence patterns linked to EGFR, KRAS, & ALK.' },
  { name: "Alzheimer's Disease", category: 'Neurology', desc: 'Neurodegenerative variant signatures within ApoE & APP pathways.' },
  { name: "Parkinson's Disease", category: 'Neurology', desc: 'Dopaminergic LRRK2 & PINK1 genomic locus variant classifications.' },
  { name: 'Leukemia', category: 'Hematology', desc: 'Hematologic malignancy variants in CEBPA & FLT3 DNA.' },
  { name: 'Type 2 Diabetes', category: 'Endocrinology', desc: 'Metabolic genomic locus susceptibility classification (ABCC8/GCK).' },
];

export default function ApiDocs() {
  const [modelMetrics, setModelMetrics] = useState(null);

  useEffect(() => {
    fetchModelMetrics()
      .then((res) => {
        if (res && res.available !== false && res.accuracy) {
          setModelMetrics(res);
        }
      })
      .catch(() => setModelMetrics(null));
  }, []);

  return (
    <PageLayout
      title="System Architecture & API Documentation"
      subtitle="RESTful OpenAPI endpoints, 1D-CNN v2.0 neural specifications, and multi-class disease risk categories"
    >
      <div className="space-y-6">
        {/* Hero Overview */}
        <div className="glass-panel p-8 border border-[rgba(147,231,231,0.2)] shadow-xl">
          <div className="flex flex-col md:flex-row items-start justify-between gap-6">
            <div className="space-y-3 max-w-2xl">
              <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-[#04151D]/80 text-[#19E6E6] border border-[#19E6E6]/30 text-xs font-bold uppercase tracking-wider shadow-[0_0_10px_rgba(25,230,230,0.15)]">
                <Sparkles className="w-3.5 h-3.5 text-[#19E6E6]" /> LIS Decision Support Core
              </span>
              <h2 className="text-2xl sm:text-3xl font-black text-[#E7F4F4] tracking-tight">GenomeAI System Architecture</h2>
              <p className="text-xs sm:text-sm text-[#A9C2C4] leading-relaxed">
                GenomeAI provides an automated bioinformatic classification pipeline for molecular genetics laboratories. By combining raw 201-bp sequence sliding windows with 1D Convolutional Neural Networks and local SHAP feature attributions, GenomeAI delivers instant clinical risk estimates.
              </p>
            </div>

            {modelMetrics && (
              <div className="p-4 rounded-2xl bg-[#04151D]/80 border border-[rgba(147,231,231,0.2)] text-xs space-y-2 shrink-0 shadow-lg">
                <p className="font-bold text-[#E7F4F4] mb-1">Engine Metrics</p>
                <div className="flex justify-between gap-6 text-[#A9C2C4]">
                  <span>Accuracy:</span>
                  <span className="font-bold text-[#19E6E6]">{modelMetrics.accuracy}%</span>
                </div>
                <div className="flex justify-between gap-6 text-[#A9C2C4]">
                  <span>Macro F1:</span>
                  <span className="font-bold text-[#A5F3F3]">{modelMetrics.macro_f1}%</span>
                </div>
                <div className="flex justify-between gap-6 text-[#A9C2C4]">
                  <span>Latency:</span>
                  <span className="font-bold text-amber-300">~{modelMetrics.inference_time_ms} ms</span>
                </div>
              </div>
            )}
          </div>
        </div>

        {/* Disease Categories Grid */}
        <div className="space-y-4">
          <h3 className="text-sm font-bold text-[#E7F4F4] flex items-center gap-2">
            <Dna className="w-4 h-4 text-[#19E6E6]" /> Supported Genomic Classification Categories
          </h3>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {SUPPORTED_DISEASES.map((dis, idx) => (
              <div key={idx} className="glass-panel p-4 border border-[rgba(147,231,231,0.18)] hover:border-[#19E6E6]/40 transition-all hover:translate-y-[-2px] shadow-sm">
                <div className="flex items-center justify-between mb-2">
                  <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-[#04151D] text-[#19E6E6] border border-[#19E6E6]/30 shadow-xs">
                    {dis.category}
                  </span>
                </div>
                <h4 className="text-xs font-bold text-[#E7F4F4] mb-1">{dis.name}</h4>
                <p className="text-[11px] text-[#A9C2C4] leading-relaxed">{dis.desc}</p>
              </div>
            ))}
          </div>
        </div>

        {/* OpenAPI Endpoint References */}
        <div className="glass-panel p-6 border border-[rgba(147,231,231,0.2)] shadow-xl">
          <h3 className="text-sm font-bold text-[#E7F4F4] mb-4 flex items-center gap-2">
            <Terminal className="w-4 h-4 text-[#19E6E6]" /> REST API Endpoint Reference
          </h3>

          <div className="space-y-3 font-mono text-xs">
            {[
              { method: 'POST', path: '/api/predict', desc: 'Runs 1D-CNN disease risk classification on 201-bp sequence' },
              { method: 'POST', path: '/api/predict/extended', desc: 'Runs prediction + SHAP explainability feature attributions' },
              { method: 'POST', path: '/api/predict/report', desc: 'Streams ReportLab vector PDF clinical report asset' },
              { method: 'GET', path: '/api/history', desc: 'Retrieves audited analysis log records from database' },
              { method: 'GET', path: '/health', desc: 'System health check and database connectivity monitor' },
            ].map((ep, idx) => (
              <div key={idx} className="p-3 rounded-xl bg-[#04151D]/60 border border-[rgba(147,231,231,0.15)] hover:border-[#19E6E6]/30 flex flex-col sm:flex-row sm:items-center justify-between gap-2 shadow-xs transition-colors">
                <div className="flex items-center gap-3">
                  <span className={`px-2 py-0.5 rounded-md text-[10px] font-bold ${
                    ep.method === 'POST' ? 'bg-teal-500/15 text-teal-300 border border-teal-500/30' : 'bg-cyan-500/15 text-cyan-300 border border-cyan-500/30'
                  }`}>
                    {ep.method}
                  </span>
                  <span className="font-bold text-[#E7F4F4]">{ep.path}</span>
                </div>
                <span className="text-[11px] font-sans text-[#A9C2C4]">{ep.desc}</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </PageLayout>
  );
}
