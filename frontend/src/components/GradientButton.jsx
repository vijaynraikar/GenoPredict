import React from 'react';
import { motion } from 'framer-motion';
import { Loader2 } from 'lucide-react';

export default function GradientButton({
  children,
  variant = 'emerald', // emerald, cyan, indigo, rose, outline, glass
  size = 'md', // sm, md, lg
  loading = false,
  disabled = false,
  icon: Icon,
  onClick,
  className = '',
  type = 'button',
  ...props
}) {
  const variants = {
    emerald: 'bg-gradient-to-r from-[#0E9F9A] via-[#097874] to-[#065A57] text-[#E7F4F4] font-bold shadow-[0_0_15px_rgba(14,159,154,0.3)] hover:brightness-110 border border-[#0E9F9A]/40',
    cyan: 'bg-gradient-to-r from-[#19E6E6] via-[#0E9F9A] to-[#0891b2] text-[#04151D] font-bold shadow-[0_0_20px_rgba(25,230,230,0.35)] hover:brightness-110 border border-[#19E6E6]/50',
    indigo: 'bg-gradient-to-r from-[#19E6E6] via-[#0284c7] to-[#2563eb] text-[#04151D] font-bold shadow-[0_0_20px_rgba(25,230,230,0.35)] hover:brightness-110 border border-[#19E6E6]/40',
    rose: 'bg-gradient-to-r from-rose-700 via-rose-600 to-pink-700 text-white font-bold shadow-[0_0_15px_rgba(244,63,94,0.3)] border border-rose-500/40',
    glass: 'bg-[rgba(22,65,67,0.65)] backdrop-blur-md text-[#A5F3F3] border border-[rgba(147,231,231,0.25)] hover:bg-[rgba(22,65,67,0.9)] hover:border-[#19E6E6]/60 shadow-[0_4px_16px_rgba(0,0,0,0.3)] font-semibold',
    outline: 'bg-transparent text-[#19E6E6] border border-[#19E6E6]/40 hover:bg-[rgba(25,230,230,0.12)] hover:border-[#19E6E6] font-semibold',
  };

  const sizes = {
    sm: 'px-3 py-1.5 text-xs font-semibold rounded-lg gap-1.5',
    md: 'px-4 py-2 text-xs font-semibold rounded-xl gap-2',
    lg: 'px-6 py-2.5 text-sm font-semibold rounded-xl gap-2.5',
  };

  return (
    <motion.button
      type={type}
      whileHover={!disabled && !loading ? { scale: 1.01, y: -1 } : undefined}
      whileTap={!disabled && !loading ? { scale: 0.98 } : undefined}
      onClick={disabled || loading ? undefined : onClick}
      disabled={disabled || loading}
      className={`relative inline-flex items-center justify-center transition-all duration-200 select-none ${
        variants[variant] || variants.emerald
      } ${sizes[size] || sizes.md} ${
        disabled || loading ? 'opacity-50 cursor-not-allowed shadow-none' : 'cursor-pointer'
      } ${className}`}
      {...props}
    >
      {loading ? (
        <Loader2 className="w-4 h-4 animate-spin text-current" />
      ) : Icon ? (
        <Icon className="w-4 h-4 text-current shrink-0" />
      ) : null}
      <span>{children}</span>
    </motion.button>
  );
}
