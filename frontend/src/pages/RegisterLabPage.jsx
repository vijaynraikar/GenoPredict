import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { motion } from 'framer-motion';
import { Dna, Building2, Mail, Lock, User, ShieldCheck, GraduationCap, ArrowRight } from 'lucide-react';
import GlassCard from '../components/GlassCard';
import GradientButton from '../components/GradientButton';
import { registerLaboratory } from '../api/client';
import { useToast } from '../context/ToastContext';

export default function RegisterLabPage() {
  const navigate = useNavigate();
  const { showSuccess, showError } = useToast();
  const [labName, setLabName] = useState('');
  const [labCode, setLabCode] = useState('');
  const [userEditedCode, setUserEditedCode] = useState(false);
  const [institution, setInstitution] = useState('');
  const [adminName, setAdminName] = useState('');
  const [adminEmail, setAdminEmail] = useState('');
  const [adminPassword, setAdminPassword] = useState('');
  const [loading, setLoading] = useState(false);

  const generateCodeFromName = (name) => {
    if (!name.trim()) return '';
    const words = name.trim().split(/\s+/).filter(Boolean);
    let prefix = '';
    if (words.length >= 2) {
      prefix = words.map((w) => w[0].toUpperCase()).join('').slice(0, 4);
    } else {
      prefix = words[0].slice(0, 4).toUpperCase();
    }
    return `${prefix}-2026`;
  };

  const handleLabNameChange = (e) => {
    const val = e.target.value;
    setLabName(val);
    if (!userEditedCode) {
      setLabCode(generateCodeFromName(val));
    }
  };

  const handleRegister = async (e) => {
    e.preventDefault();
    const finalCode = labCode.trim() || generateCodeFromName(labName) || 'LAB-2026';

    if (!labName || !adminEmail || !adminName || !adminPassword) {
      showError('Please fill in all required registration fields.');
      return;
    }

    setLoading(true);
    try {
      await registerLaboratory({
        lab_name: labName,
        lab_code: finalCode,
        institution,
        admin_name: adminName,
        admin_email: adminEmail,
        admin_password: adminPassword,
      });
      showSuccess('Laboratory registered successfully!');
      navigate('/');
    } catch (err) {
      const msg = err?.response?.data?.detail?.message || 'Registration failed. Please check details.';
      showError(msg);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#071D20] text-[#E7F4F4] flex items-center justify-center p-4 relative overflow-hidden selection:bg-[#19E6E6]/20 selection:text-[#19E6E6]">
      {/* Soft Ambient Background Lighting Orbs */}
      <div
        className="absolute top-1/4 left-1/4 w-96 h-96 rounded-full blur-3xl pointer-events-none opacity-20"
        style={{ background: 'radial-gradient(circle, #19E6E6 0%, transparent 70%)' }}
      />
      <div
        className="absolute bottom-1/4 right-1/4 w-96 h-96 rounded-full blur-3xl pointer-events-none opacity-15"
        style={{ background: 'radial-gradient(circle, #0891b2 0%, transparent 70%)' }}
      />

      <motion.div
        initial={{ opacity: 0, scale: 0.96, y: 16 }}
        animate={{ opacity: 1, scale: 1, y: 0 }}
        transition={{ duration: 0.35, ease: 'easeOut' }}
        className="w-full max-w-3xl relative z-10"
      >
        <div className="glass-panel-elevated p-8 sm:p-10 shadow-2xl border border-[rgba(147,231,231,0.25)] bg-[rgba(16,54,56,0.85)] rounded-3xl backdrop-blur-xl">
          <div className="text-center mb-8">
            <div className="w-12 h-12 rounded-2xl bg-gradient-to-tr from-[#19E6E6] via-[#0E9F9A] to-[#0891b2] p-0.5 mx-auto mb-3 shadow-[0_0_15px_rgba(25,230,230,0.3)]">
              <div className="w-full h-full bg-[#04151D] rounded-[14px] flex items-center justify-center">
                <Dna className="w-6 h-6 text-[#19E6E6]" />
              </div>
            </div>
            <h2 className="text-2xl font-bold text-[#E7F4F4] tracking-tight">Register New Laboratory</h2>
            <p className="text-xs text-[#A9C2C4] mt-1">
              Create your organization profile to access GenomeAI LIS Platform
            </p>
          </div>

          <form onSubmit={handleRegister} className="grid grid-cols-1 sm:grid-cols-2 gap-6 text-xs">
            {/* Section 1: Lab Info */}
            <div className="space-y-4">
              <h4 className="text-sm font-bold text-[#19E6E6] pb-1 border-b border-[rgba(147,231,231,0.15)] flex items-center gap-2">
                <Building2 className="w-4 h-4 text-[#19E6E6]" /> Laboratory Info
              </h4>

              <div>
                <label className="block text-[#A9C2C4] font-semibold mb-1 uppercase tracking-wider text-[10px]">
                  Laboratory Name *
                </label>
                <input
                  type="text"
                  required
                  value={labName}
                  onChange={handleLabNameChange}
                  placeholder="Central Genomics Laboratory"
                  className="w-full glass-input rounded-xl px-3.5 py-2.5 text-xs text-[#E7F4F4] placeholder-[#A9C2C4]/50 focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-[#A9C2C4] font-semibold mb-1 uppercase tracking-wider text-[10px]">
                  Laboratory Code (Auto-generated)
                </label>
                <input
                  type="text"
                  required
                  value={labCode}
                  onChange={(e) => {
                    setLabCode(e.target.value);
                    setUserEditedCode(true);
                  }}
                  placeholder="CGL-2026"
                  className="w-full glass-input rounded-xl px-3.5 py-2.5 font-mono text-xs text-[#19E6E6] font-semibold focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-[#A9C2C4] font-semibold mb-1 uppercase tracking-wider text-[10px]">
                  Parent Institution
                </label>
                <input
                  type="text"
                  value={institution}
                  onChange={(e) => setInstitution(e.target.value)}
                  placeholder="Genome Research Institute"
                  className="w-full glass-input rounded-xl px-3.5 py-2.5 text-xs text-[#E7F4F4] placeholder-[#A9C2C4]/50 focus:outline-none"
                />
              </div>
            </div>

            {/* Section 2: Admin Profile */}
            <div className="space-y-4">
              <h4 className="text-sm font-bold text-[#19E6E6] pb-1 border-b border-[rgba(147,231,231,0.15)] flex items-center gap-2">
                <User className="w-4 h-4 text-[#19E6E6]" /> Administrator Account
              </h4>

              <div>
                <label className="block text-[#A9C2C4] font-semibold mb-1 uppercase tracking-wider text-[10px]">
                  Administrator Full Name *
                </label>
                <input
                  type="text"
                  required
                  value={adminName}
                  onChange={(e) => setAdminName(e.target.value)}
                  placeholder="Dr. Jane Doe"
                  className="w-full glass-input rounded-xl px-3.5 py-2.5 text-xs text-[#E7F4F4] placeholder-[#A9C2C4]/50 focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-[#A9C2C4] font-semibold mb-1 uppercase tracking-wider text-[10px]">
                  Administrator Email *
                </label>
                <input
                  type="email"
                  required
                  value={adminEmail}
                  onChange={(e) => setAdminEmail(e.target.value)}
                  placeholder="admin@cglab.org"
                  className="w-full glass-input rounded-xl px-3.5 py-2.5 text-xs text-[#E7F4F4] placeholder-[#A9C2C4]/50 focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-[#A9C2C4] font-semibold mb-1 uppercase tracking-wider text-[10px]">
                  Password *
                </label>
                <input
                  type="password"
                  required
                  value={adminPassword}
                  onChange={(e) => setAdminPassword(e.target.value)}
                  placeholder="••••••••"
                  className="w-full glass-input rounded-xl px-3.5 py-2.5 text-xs text-[#E7F4F4] placeholder-[#A9C2C4]/50 focus:outline-none"
                />
              </div>
            </div>

            <div className="sm:col-span-2 pt-2">
              <button
                type="submit"
                disabled={loading}
                className="w-full bg-gradient-to-r from-[#19E6E6] to-[#0E9F9A] hover:from-[#21f5f5] text-[#04151D] font-bold py-3 px-6 rounded-xl shadow-[0_0_16px_rgba(25,230,230,0.25)] hover:shadow-[0_0_24px_rgba(25,230,230,0.4)] transition-all flex items-center justify-center gap-2 cursor-pointer disabled:opacity-50"
              >
                <span>Create Laboratory Profile &amp; Admin Account</span>
                <ArrowRight className="w-4 h-4 text-[#04151D]" />
              </button>
            </div>
          </form>

          <div className="mt-6 pt-4 border-t border-[rgba(147,231,231,0.15)] text-center text-xs text-[#A9C2C4]">
            Already have a laboratory account?{' '}
            <Link to="/login" className="text-[#19E6E6] font-bold hover:underline">
              Sign In
            </Link>
          </div>
        </div>
      </motion.div>
    </div>
  );
}
