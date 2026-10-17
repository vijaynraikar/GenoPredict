import React from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { useNavigate } from 'react-router-dom';
import {
  User, ShieldCheck, Mail, Building2, Key, CheckCircle2, Clock, LogOut, X, ExternalLink, ShieldAlert, Cpu
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';

export default function UserProfileModal({ isOpen, onClose }) {
  const navigate = useNavigate();
  const { isAuthenticated, user, laboratory, logout } = useAuth();

  const isAuth = isAuthenticated && Boolean(user);
  const profile = isAuth
    ? {
        name: user.full_name || 'Laboratory Staff',
        email: user.email || '',
        role: user.role || 'Staff',
        labName: laboratory?.name || 'Central Genomics Institute',
        userId: `USR-${user.id || 101}-LIS`,
        joinedDate: user.created_at ? new Date(user.created_at).toLocaleDateString() : 'October 2026',
        status: 'Active & Verified',
        permissions: [
          'DNA Sequence Inference & SHAP Analysis',
          'VCF Variant Intake & Validation',
          'Clinical PDF Report Generation',
          'Laboratory Audit Logs & User Management',
        ],
      }
    : {
        name: 'Guest User',
        email: 'Unauthenticated session',
        role: 'Guest / Unauthenticated',
        labName: 'Central Genomics Institute',
        userId: 'LIS-GUEST',
        joinedDate: 'N/A',
        status: 'Sign-in required',
        permissions: [
          'DNA Sequence Inference & SHAP Analysis (Read-Only Demo)',
          'Sign in required for VCF ingestion, reports, and lab administration',
        ],
      };

  const handleLogout = () => {
    onClose();
    logout();
    navigate('/login');
  };

  const handleGoToUsers = () => {
    onClose();
    navigate('/users');
  };

  if (!isOpen) return null;

  return (
    <AnimatePresence>
      <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
        {/* Backdrop */}
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          onClick={onClose}
          className="fixed inset-0 bg-slate-950/80 backdrop-blur-md"
        />

        {/* Modal Container */}
        <motion.div
          initial={{ opacity: 0, scale: 0.95, y: 10 }}
          animate={{ opacity: 1, scale: 1, y: 0 }}
          exit={{ opacity: 0, scale: 0.95, y: 10 }}
          transition={{ duration: 0.2 }}
          className="relative w-full max-w-md bg-[#0b0f19] border border-slate-800 rounded-2xl shadow-2xl overflow-hidden z-10 text-slate-100"
        >
          {/* Header Banner */}
          <div className="h-24 bg-gradient-to-r from-emerald-900/40 via-teal-900/30 to-cyan-900/40 p-4 relative border-b border-slate-800/80 flex justify-between items-start">
            <div className="flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-emerald-500/15 text-emerald-400 border border-emerald-500/30 text-[10px] font-bold uppercase tracking-wider">
              <ShieldCheck className="w-3.5 h-3.5" />
              <span>Verified LIS Profile</span>
            </div>

            <button
              onClick={onClose}
              className="p-1.5 rounded-xl bg-slate-900/80 border border-slate-800 text-slate-400 hover:text-white hover:bg-slate-800 transition-colors"
            >
              <X className="w-4 h-4" />
            </button>
          </div>

          {/* User Header Info Overlapping Banner */}
          <div className="px-6 -mt-10 mb-4 flex items-end justify-between gap-4">
            <div className="flex items-end gap-3">
              <div className="w-16 h-16 rounded-2xl bg-gradient-to-tr from-emerald-500 via-teal-400 to-cyan-400 p-0.5 shadow-xl shadow-emerald-500/20">
                <div className="w-full h-full bg-slate-950 rounded-[14px] flex items-center justify-center text-emerald-400 font-black text-xl">
                  {profile.name ? profile.name.charAt(0).toUpperCase() : 'S'}
                </div>
              </div>
              <div className="mb-0.5">
                <h3 className="text-lg font-black text-white tracking-tight">{profile.name}</h3>
                <p className="text-xs text-emerald-400 font-medium">{profile.email}</p>
              </div>
            </div>

            <span className="px-3 py-1 rounded-full text-xs font-extrabold bg-emerald-500/15 text-emerald-400 border border-emerald-500/30 shadow-[0_0_12px_rgba(16,185,129,0.15)]">
              {profile.role}
            </span>
          </div>

          {/* Details Body */}
          <div className="px-6 pb-6 space-y-4">
            {/* Quick Info Grid */}
            <div className="grid grid-cols-2 gap-2.5 p-3 rounded-xl bg-slate-900/60 border border-slate-800/80 text-xs">
              <div className="flex items-center gap-2 text-slate-300">
                <Building2 className="w-3.5 h-3.5 text-emerald-400 shrink-0" />
                <div className="truncate">
                  <p className="text-[10px] text-slate-400 font-semibold uppercase">Laboratory</p>
                  <p className="font-bold truncate text-slate-200">{profile.labName}</p>
                </div>
              </div>

              <div className="flex items-center gap-2 text-slate-300">
                <Key className="w-3.5 h-3.5 text-emerald-400 shrink-0" />
                <div className="truncate">
                  <p className="text-[10px] text-slate-400 font-semibold uppercase">User ID</p>
                  <p className="font-mono font-bold text-slate-200">{profile.userId}</p>
                </div>
              </div>

              <div className="flex items-center gap-2 text-slate-300">
                <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400 shrink-0" />
                <div className="truncate">
                  <p className="text-[10px] text-slate-400 font-semibold uppercase">Status</p>
                  <p className="font-bold text-emerald-400">{profile.status}</p>
                </div>
              </div>

              <div className="flex items-center gap-2 text-slate-300">
                <Clock className="w-3.5 h-3.5 text-emerald-400 shrink-0" />
                <div className="truncate">
                  <p className="text-[10px] text-slate-400 font-semibold uppercase">Member Since</p>
                  <p className="font-bold text-slate-200">{profile.joinedDate}</p>
                </div>
              </div>
            </div>

            {/* Active Permissions Section */}
            <div>
              <p className="text-[11px] font-bold text-slate-400 uppercase tracking-wider mb-2 flex items-center gap-1.5">
                <Cpu className="w-3.5 h-3.5 text-emerald-400" /> Active System Permissions
              </p>
              <div className="space-y-1.5">
                {profile.permissions.map((perm, idx) => (
                  <div key={idx} className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-slate-900/40 border border-slate-800/60 text-xs text-slate-300">
                    <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400 shrink-0" />
                    <span>{perm}</span>
                  </div>
                ))}
              </div>
            </div>

            {/* Action Buttons */}
            <div className="pt-2 flex items-center gap-2">
              {isAuth ? (
                <>
                  <button
                    onClick={handleGoToUsers}
                    className="flex-1 inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl text-xs font-bold bg-slate-900 hover:bg-slate-800 text-slate-200 border border-slate-800 transition-colors"
                  >
                    <span>Manage Users</span>
                    <ExternalLink className="w-3.5 h-3.5" />
                  </button>

                  <button
                    onClick={handleLogout}
                    className="inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl text-xs font-bold bg-rose-500/10 hover:bg-rose-500/20 text-rose-400 border border-rose-500/30 transition-colors cursor-pointer"
                  >
                    <LogOut className="w-3.5 h-3.5" />
                    <span>Sign Out</span>
                  </button>
                </>
              ) : (
                <button
                  onClick={() => {
                    onClose();
                    navigate('/login');
                  }}
                  className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl text-xs font-bold bg-emerald-600 hover:bg-emerald-500 text-white shadow-lg shadow-emerald-600/30 transition-colors cursor-pointer"
                >
                  <ShieldCheck className="w-4 h-4" />
                  <span>Sign In to Laboratory LIS</span>
                </button>
              )}
            </div>
          </div>
        </motion.div>
      </div>
    </AnimatePresence>
  );
}
