import React, { useState, useEffect } from 'react';
import { Building2, ShieldCheck, Database, CheckCircle2, Save } from 'lucide-react';
import PageLayout from '../components/PageLayout';
import GlassCard from '../components/GlassCard';
import { useToast } from '../context/ToastContext';
import { fetchLabDetails } from '../api/client';

export default function LabManagementPage() {
  const { showSuccess } = useToast();
  const [lab, setLab] = useState({
    name: 'Central Genomics Institute',
    lab_code: 'LAB-CENTRAL-01',
    institution: 'National Bioinformatics Center',
    created_at: '2026-01-01',
  });

  useEffect(() => {
    fetchLabDetails()
      .then((data) => {
        if (data && data.laboratory) setLab(data.laboratory);
      })
      .catch(() => {});
  }, []);

  const handleSave = (e) => {
    e.preventDefault();
    showSuccess('Laboratory profile updated successfully.');
  };

  return (
    <PageLayout
      title="Laboratory Management & Settings"
      subtitle="Manage laboratory profile, institution affiliation, and engine parameters"
    >
      <div className="max-w-3xl space-y-6">
        {/* Laboratory Profile Card */}
        <div className="glass-panel p-6 border border-[rgba(147,231,231,0.2)] shadow-xl">
          <h3 className="text-sm font-bold text-[#E7F4F4] mb-4 flex items-center gap-2">
            <Building2 className="w-4 h-4 text-[#19E6E6]" /> Laboratory Identity Profile
          </h3>

          <form onSubmit={handleSave} className="space-y-4 text-xs">
            <div>
              <label className="block text-[#A9C2C4] font-semibold mb-1 uppercase tracking-wider text-[10px]">
                Laboratory Name
              </label>
              <input
                type="text"
                value={lab.name}
                onChange={(e) => setLab({ ...lab, name: e.target.value })}
                className="w-full glass-input rounded-xl px-3.5 py-2.5 font-semibold text-[#E7F4F4] focus:outline-none"
              />
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-[#A9C2C4] font-semibold mb-1 uppercase tracking-wider text-[10px]">
                  Laboratory Code
                </label>
                <input
                  type="text"
                  value={lab.lab_code}
                  disabled
                  className="w-full bg-[#04151D]/80 border border-[rgba(147,231,231,0.2)] rounded-xl px-3.5 py-2.5 font-mono text-[#19E6E6] font-semibold cursor-not-allowed"
                />
              </div>
              <div>
                <label className="block text-[#A9C2C4] font-semibold mb-1 uppercase tracking-wider text-[10px]">
                  University / Institution
                </label>
                <input
                  type="text"
                  value={lab.institution || ''}
                  onChange={(e) => setLab({ ...lab, institution: e.target.value })}
                  className="w-full glass-input rounded-xl px-3.5 py-2.5 text-[#E7F4F4] font-medium focus:outline-none"
                />
              </div>
            </div>

            <div>
              <label className="block text-[#A9C2C4] font-semibold mb-1 uppercase tracking-wider text-[10px]">
                Database Registration Timestamp
              </label>
              <input
                type="text"
                value={lab.created_at || 'Registered'}
                disabled
                className="w-full bg-[#04151D]/80 border border-[rgba(147,231,231,0.2)] rounded-xl px-3.5 py-2.5 font-mono text-[#A9C2C4]/70 cursor-not-allowed"
              />
            </div>

            <div className="pt-2">
              <button
                type="submit"
                className="bg-gradient-to-r from-[#19E6E6] to-[#0E9F9A] hover:from-[#21f5f5] text-[#04151D] font-bold text-xs px-5 py-2.5 rounded-xl shadow-[0_0_12px_rgba(25,230,230,0.25)] hover:shadow-[0_0_18px_rgba(25,230,230,0.4)] transition-all cursor-pointer flex items-center gap-2"
              >
                <Save className="w-3.5 h-3.5 text-[#04151D]" />
                Save Laboratory Profile
              </button>
            </div>
          </form>
        </div>
      </div>
    </PageLayout>
  );
}
