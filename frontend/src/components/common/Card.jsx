import React from 'react';
import { motion } from 'framer-motion';

export function Card({
  children,
  className = '',
  hoverable = false,
  gradient = false,
  glow = false,
  ...props
}) {
  return (
    <motion.div
      whileHover={hoverable ? { y: -3, transition: { duration: 0.25, ease: [0.16, 1, 0.3, 1] } } : {}}
      className={`relative rounded-2xl border border-[rgba(147,231,231,0.24)] bg-[rgba(16,54,56,0.78)] backdrop-blur-md p-6 shadow-lg text-[#E7F4F4] overflow-hidden ${
        gradient ? 'bg-gradient-to-b from-[rgba(22,65,67,0.7)] via-[rgba(16,54,56,0.85)] to-[rgba(7,29,32,0.9)] border-[#19E6E6]/40' : ''
      } ${
        glow ? 'shadow-[0_8px_32px_rgba(25,230,230,0.2)] border-[#19E6E6]/40' : ''
      } ${
        hoverable ? 'hover:border-[#19E6E6]/60 hover:shadow-[0_12px_32px_rgba(25,230,230,0.22)] transition-all duration-300' : ''
      } ${className}`}
      {...props}
    >
      {children}
    </motion.div>
  );
}

export function CardHeader({ children, className = '', title, subtitle, action, icon: Icon }) {
  return (
    <div className={`flex items-center justify-between pb-4 border-b border-[rgba(147,231,231,0.15)] mb-4 ${className}`}>
      <div className="flex items-center gap-3">
        {Icon && (
          <div className="p-2 rounded-xl bg-[rgba(25,230,230,0.12)] text-[#19E6E6] border border-[#19E6E6]/30">
            <Icon className="w-5 h-5" />
          </div>
        )}
        <div>
          {title && <h3 className="text-sm font-bold text-[#E7F4F4] flex items-center gap-2">{title}</h3>}
          {subtitle && <p className="text-xs text-[#A9C2C4] mt-0.5">{subtitle}</p>}
          {children}
        </div>
      </div>
      {action && <div>{action}</div>}
    </div>
  );
}

export function CardBody({ children, className = '' }) {
  return <div className={className}>{children}</div>;
}

export function CardFooter({ children, className = '' }) {
  return (
    <div className={`pt-4 border-t border-[rgba(147,231,231,0.15)] mt-4 flex items-center justify-between ${className}`}>
      {children}
    </div>
  );
}

export default Card;
