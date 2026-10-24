import React from 'react';
import { motion } from 'framer-motion';

export default function GlassCard({
  children,
  className = '',
  hoverEffect = true,
  glowColor = 'cyan', // cyan, emerald, indigo, rose, amber
  onClick,
  ...props
}) {
  const glowClasses = {
    emerald: 'hover:border-emerald-400/50 hover:shadow-[0_12px_32px_rgba(16,185,129,0.22)]',
    cyan: 'hover:border-[#19E6E6]/60 hover:shadow-[0_12px_32px_rgba(25,230,230,0.25)]',
    indigo: 'hover:border-sky-400/50 hover:shadow-[0_12px_32px_rgba(56,189,248,0.22)]',
    rose: 'hover:border-rose-400/50 hover:shadow-[0_12px_32px_rgba(244,63,94,0.22)]',
    amber: 'hover:border-amber-400/50 hover:shadow-[0_12px_32px_rgba(251,191,36,0.22)]',
  };

  return (
    <motion.div
      onClick={onClick}
      whileHover={hoverEffect ? { y: -3, transition: { duration: 0.25, ease: [0.16, 1, 0.3, 1] } } : undefined}
      className={`glass-panel p-6 transition-all duration-250 text-[#E7F4F4] ${
        hoverEffect ? glowClasses[glowColor] || glowClasses.cyan : ''
      } ${onClick ? 'cursor-pointer' : ''} ${className}`}
      {...props}
    >
      {children}
    </motion.div>
  );
}
