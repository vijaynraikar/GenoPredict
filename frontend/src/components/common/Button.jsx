import React from 'react';
import { motion } from 'framer-motion';
import { Loader2 } from 'lucide-react';

export default function Button({
  children,
  variant = 'primary', // 'primary' | 'secondary' | 'gradient' | 'outline' | 'danger' | 'ghost' | 'cyan'
  size = 'md', // 'sm' | 'md' | 'lg'
  isLoading = false,
  isDisabled = false,
  icon: Icon,
  iconPosition = 'left',
  onClick,
  className = '',
  type = 'button',
  ...props
}) {
  const baseStyles =
    'relative inline-flex items-center justify-center font-semibold transition-all duration-200 focus:outline-none focus:ring-2 focus:ring-opacity-50 disabled:opacity-50 disabled:cursor-not-allowed rounded-xl cursor-pointer select-none overflow-hidden';

  const variantStyles = {
    primary:
      'bg-[#0E9F9A] hover:bg-[#19E6E6] hover:text-[#04151D] text-white font-bold shadow-[0_0_15px_rgba(25,230,230,0.25)] border border-[#19E6E6]/40 focus:ring-[#19E6E6]',
    gradient:
      'bg-gradient-to-r from-[#19E6E6] via-[#0E9F9A] to-[#0891b2] text-[#04151D] font-bold shadow-[0_0_20px_rgba(25,230,230,0.35)] hover:brightness-110 border border-[#19E6E6]/50',
    cyan:
      'bg-gradient-to-r from-[#19E6E6] to-[#0E9F9A] text-[#04151D] font-bold shadow-[0_0_20px_rgba(25,230,230,0.35)] hover:brightness-110 border border-[#19E6E6]/50',
    secondary:
      'bg-[rgba(22,65,67,0.6)] hover:bg-[rgba(22,65,67,0.85)] text-[#E7F4F4] hover:text-white border border-[rgba(147,231,231,0.24)] hover:border-[#19E6E6]/50 shadow-md backdrop-blur-md',
    outline:
      'bg-transparent hover:bg-[rgba(25,230,230,0.12)] text-[#19E6E6] border border-[#19E6E6]/40 hover:border-[#19E6E6]',
    danger:
      'bg-rose-950/80 hover:bg-rose-900 text-rose-200 border border-rose-500/40 shadow-[0_0_12px_rgba(244,63,94,0.2)]',
    ghost:
      'bg-transparent hover:bg-[rgba(25,230,230,0.08)] text-[#A9C2C4] hover:text-[#E7F4F4]',
  };

  const sizeStyles = {
    sm: 'px-3 py-1.5 text-xs gap-1.5',
    md: 'px-4 py-2 text-xs font-semibold gap-2',
    lg: 'px-5 py-2.5 text-sm font-semibold gap-2.5',
  };

  return (
    <motion.button
      whileHover={!isDisabled && !isLoading ? { scale: 1.01, y: -1 } : {}}
      whileTap={!isDisabled && !isLoading ? { scale: 0.98 } : {}}
      type={type}
      onClick={onClick}
      disabled={isDisabled || isLoading}
      className={`${baseStyles} ${variantStyles[variant] || variantStyles.primary} ${
        sizeStyles[size] || sizeStyles.md
      } ${className}`}
      {...props}
    >
      {isLoading ? (
        <Loader2 className="w-4 h-4 animate-spin text-current" />
      ) : Icon && iconPosition === 'left' ? (
        <Icon className="w-4 h-4 shrink-0" />
      ) : null}

      <span className="truncate">{children}</span>

      {!isLoading && Icon && iconPosition === 'right' && (
        <Icon className="w-4 h-4 shrink-0" />
      )}
    </motion.button>
  );
}
