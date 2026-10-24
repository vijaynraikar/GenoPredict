import React from 'react';

export default function Badge({
  children,
  variant = 'neutral', // 'success' | 'warning' | 'error' | 'info' | 'purple' | 'cyan' | 'neutral'
  size = 'md', // 'sm' | 'md'
  icon: Icon,
  className = '',
}) {
  const variantStyles = {
    success: 'bg-emerald-950/60 text-emerald-300 border-emerald-500/30 shadow-[0_0_10px_rgba(16,185,129,0.15)]',
    warning: 'bg-amber-950/60 text-amber-300 border-amber-500/30 shadow-[0_0_10px_rgba(245,158,11,0.15)]',
    error: 'bg-rose-950/60 text-rose-300 border-rose-500/30 shadow-[0_0_10px_rgba(244,63,94,0.15)]',
    info: 'bg-[rgba(14,159,154,0.2)] text-[#19E6E6] border-[#19E6E6]/30 shadow-[0_0_10px_rgba(25,230,230,0.15)]',
    cyan: 'bg-[rgba(25,230,230,0.15)] text-[#A5F3F3] border-[#19E6E6]/40 shadow-[0_0_12px_rgba(25,230,230,0.2)]',
    purple: 'bg-purple-950/60 text-purple-300 border-purple-500/30 shadow-[0_0_10px_rgba(168,85,247,0.15)]',
    neutral: 'bg-[rgba(22,65,67,0.45)] text-[#A9C2C4] border-[rgba(147,231,231,0.2)]',
  };

  const sizeStyles = {
    sm: 'px-2 py-0.5 text-[10px] font-semibold gap-1',
    md: 'px-2.5 py-1 text-xs font-bold gap-1.5',
  };

  return (
    <span
      className={`inline-flex items-center rounded-full border backdrop-blur-xs font-medium ${
        variantStyles[variant] || variantStyles.neutral
      } ${sizeStyles[size] || sizeStyles.md} ${className}`}
    >
      {Icon && <Icon className="w-3.5 h-3.5 shrink-0" />}
      <span>{children}</span>
    </span>
  );
}
