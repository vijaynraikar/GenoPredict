import React, { useState, useEffect } from 'react';
import { Link, useNavigate, useLocation } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import { Dna, Lock, User, Eye, EyeOff, ArrowRight, AlertCircle, ShieldCheck, Sparkles } from 'lucide-react';
import GradientButton from '../components/GradientButton';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';

export default function LoginPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const { login, isAuthenticated } = useAuth();
  const toast = useToast();

  const [usernameOrEmail, setUsernameOrEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState('');

  // Extract redirect destination from URL search query
  const searchParams = new URLSearchParams(location.search);
  const redirectPath = searchParams.get('redirect') || '/';

  // If already authenticated, redirect immediately
  useEffect(() => {
    if (isAuthenticated) {
      navigate(redirectPath, { replace: true });
    }
  }, [isAuthenticated, navigate, redirectPath]);

  const handleLogin = async (e) => {
    e.preventDefault();
    if (loading) return;
    setErrorMessage('');

    const trimmedIdentifier = usernameOrEmail.trim();
    if (!trimmedIdentifier) {
      setErrorMessage('Please enter your username or email address.');
      return;
    }

    if (!password) {
      setErrorMessage('Please enter your password.');
      return;
    }

    setLoading(true);
    try {
      await login(trimmedIdentifier, password);
      if (toast?.showSuccess) {
        toast.showSuccess('Authenticated successfully!');
      }
      navigate(redirectPath, { replace: true });
    } catch (err) {
      const msg =
        err?.response?.data?.detail?.message ||
        err?.response?.data?.detail ||
        (typeof err?.response?.data?.message === 'string' ? err.response.data.message : null) ||
        'Authentication failed. Please verify your laboratory credentials.';
      setErrorMessage(typeof msg === 'string' ? msg : 'Authentication failed. Please check credentials.');
      if (toast?.showError) {
        toast.showError(typeof msg === 'string' ? msg : 'Authentication failed.');
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#071D20] text-[#E7F4F4] flex items-center justify-center p-4 relative overflow-hidden selection:bg-[#19E6E6]/20 selection:text-[#19E6E6]">
      {/* Bioluminescent Ambient Lighting Orbs */}
      <div className="absolute top-0 left-1/2 -translate-x-1/2 w-[50rem] h-[35rem] bg-gradient-to-b from-[#19E6E6]/15 via-[#0E9F9A]/10 to-transparent rounded-full blur-[140px] pointer-events-none animate-ambient-pulse" />
      <div className="absolute bottom-10 -left-20 w-[30rem] h-[30rem] bg-[#0E9F9A]/15 rounded-full blur-[130px] pointer-events-none animate-ambient-float" />
      <div className="absolute top-1/3 -right-20 w-[32rem] h-[32rem] bg-[#0891b2]/15 rounded-full blur-[130px] pointer-events-none" />

      {/* Decorative Subtle DNA Helix Motif */}
      <div className="absolute inset-0 bg-[radial-gradient(rgba(25,230,230,0.12)_1px,transparent_1px)] [background-size:24px_24px] opacity-40 pointer-events-none" />

      <motion.div
        initial={{ opacity: 0, scale: 0.96, y: 16 }}
        animate={{ opacity: 1, scale: 1, y: 0 }}
        transition={{ duration: 0.35, ease: [0.16, 1, 0.3, 1] }}
        className="w-full max-w-md relative z-10"
      >
        <div className="glass-panel-elevated p-8 sm:p-9 border border-[rgba(147,231,231,0.25)] shadow-[0_20px_60px_rgba(4,21,29,0.8)] bg-[rgba(16,54,56,0.85)] rounded-3xl backdrop-blur-xl">
          {/* Logo Header */}
          <div className="text-center mb-6">
            <div className="w-14 h-14 rounded-2xl bg-gradient-to-tr from-[#19E6E6] via-[#0E9F9A] to-[#0891b2] p-0.5 mx-auto mb-3.5 shadow-[0_0_20px_rgba(25,230,230,0.3)]">
              <div className="w-full h-full bg-[#04151D] rounded-[14px] flex items-center justify-center">
                <Dna className="w-7 h-7 text-[#19E6E6] animate-pulse" />
              </div>
            </div>
            <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-[#04151D]/80 border border-[#19E6E6]/30 text-[10px] font-bold text-[#19E6E6] uppercase tracking-wider mb-2 shadow-[0_0_10px_rgba(25,230,230,0.15)]">
              <Sparkles className="w-3 h-3 text-[#19E6E6]" /> GenomeAI Glass Lab
            </div>
            <h2 className="text-2xl font-bold text-[#E7F4F4] tracking-tight">Clinical LIS Portal</h2>
            <p className="text-xs text-[#A9C2C4] mt-1">
              Genomic Decision Support & Variant Interpretation Engine
            </p>
          </div>

          {/* Error Alert Banner */}
          <AnimatePresence>
            {errorMessage && (
              <motion.div
                initial={{ opacity: 0, height: 0, marginBottom: 0 }}
                animate={{ opacity: 1, height: 'auto', marginBottom: 16 }}
                exit={{ opacity: 0, height: 0, marginBottom: 0 }}
                className="overflow-hidden"
              >
                <div className="p-3 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-200 text-xs flex items-start gap-2.5 shadow-sm">
                  <AlertCircle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />
                  <div className="leading-relaxed font-medium">{errorMessage}</div>
                </div>
              </motion.div>
            )}
          </AnimatePresence>

          {/* Form */}
          <form onSubmit={handleLogin} className="space-y-4 text-xs" noValidate>
            <div>
              <label className="block text-[#A9C2C4] font-bold mb-1 uppercase tracking-wider text-[10px]">
                Username or Email Address
              </label>
              <div className="relative">
                <User className="w-4 h-4 text-[#A9C2C4] absolute left-3 top-1/2 transform -translate-y-1/2 pointer-events-none" />
                <input
                  id="username-or-email"
                  type="text"
                  autoComplete="username"
                  required
                  value={usernameOrEmail}
                  onChange={(e) => {
                    setUsernameOrEmail(e.target.value);
                    if (errorMessage) setErrorMessage('');
                  }}
                  placeholder="admin or researcher_qa"
                  className="w-full glass-input rounded-xl pl-9 pr-3 py-2.5 text-xs text-[#E7F4F4] placeholder-[#A9C2C4]/50 focus:outline-none transition-all shadow-sm"
                />
              </div>
            </div>

            <div>
              <div className="flex items-center justify-between mb-1">
                <label className="block text-[#A9C2C4] font-bold uppercase tracking-wider text-[10px]">
                  Password
                </label>
                <a
                  href="#forgot"
                  onClick={(e) => {
                    e.preventDefault();
                    alert('Please contact your Laboratory Administrator or LIS Manager to reset your credentials.');
                  }}
                  className="text-[10px] text-[#19E6E6] hover:text-[#A5F3F3] font-medium hover:underline"
                >
                  Forgot Password?
                </a>
              </div>
              <div className="relative">
                <Lock className="w-4 h-4 text-[#A9C2C4] absolute left-3 top-1/2 transform -translate-y-1/2 pointer-events-none" />
                <input
                  id="password-input"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete="current-password"
                  required
                  value={password}
                  onChange={(e) => {
                    setPassword(e.target.value);
                    if (errorMessage) setErrorMessage('');
                  }}
                  placeholder="••••••••"
                  className="w-full glass-input rounded-xl pl-9 pr-10 py-2.5 text-xs text-[#E7F4F4] placeholder-[#A9C2C4]/50 focus:outline-none transition-all shadow-sm"
                />
                <button
                  type="button"
                  id="toggle-password-visibility"
                  onClick={() => setShowPassword(!showPassword)}
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                  className="absolute right-3 top-1/2 transform -translate-y-1/2 text-[#A9C2C4] hover:text-[#E7F4F4] transition-colors p-1 cursor-pointer"
                >
                  {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
            </div>

            <GradientButton
              variant="emerald"
              size="md"
              type="submit"
              loading={loading}
              disabled={loading}
              icon={ArrowRight}
              className="w-full justify-center mt-2 cursor-pointer shadow-md shadow-[#19E6E6]/15 hover:shadow-[#19E6E6]/30 font-bold"
            >
              Sign In to Laboratory LIS
            </GradientButton>
          </form>

          {/* Secure Environment Notice */}
          <div className="mt-5 flex items-center justify-center gap-1.5 text-[11px] text-[#19E6E6] font-medium bg-[#04151D]/80 border border-[#19E6E6]/25 rounded-lg py-1.5 px-3">
            <ShieldCheck className="w-3.5 h-3.5 text-[#19E6E6] shrink-0" />
            <span>End-to-End Encrypted LIS Laboratory Session</span>
          </div>

          {/* Registration Footer */}
          <div className="mt-4 pt-4 border-t border-[rgba(147,231,231,0.15)] text-center text-xs text-[#A9C2C4]">
            Need to register a laboratory?{' '}
            <Link to="/register-lab" className="text-[#19E6E6] font-bold hover:underline">
              Create Laboratory Profile
            </Link>
          </div>
        </div>
      </motion.div>
    </div>
  );
}
