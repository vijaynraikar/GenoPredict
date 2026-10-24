import React, { useState } from 'react';
import { motion } from 'framer-motion';
import Navbar from '../components/Navbar';
import Sidebar from '../components/Sidebar';
import ChatWidget from '../components/Chat/ChatWidget';

export default function AppLayout({ children, showSidebar = true }) {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  return (
    <div className="h-screen h-dvh min-h-0 bg-[#071D20] flex flex-row font-sans text-[#E7F4F4] relative overflow-hidden selection:bg-[#19E6E6]/30 selection:text-[#19E6E6]">
      {/* Ambient Background Lighting & Molecular DNA Graphic (Glass Lab Biotechnology Aesthetic) */}
      <div className="fixed inset-0 pointer-events-none z-0 overflow-hidden">
        {/* Soft Radial Ambient Lighting Orbs */}
        <div className="absolute -top-20 left-1/4 w-[48rem] h-[36rem] bg-[#0E9F9A]/[0.16] rounded-full blur-[140px] animate-ambient-pulse" />
        <div className="absolute bottom-10 right-10 w-[40rem] h-[32rem] bg-[#19E6E6]/[0.12] rounded-full blur-[150px] animate-ambient-float" />
        <div className="absolute top-1/2 -left-20 w-[30rem] h-[30rem] bg-[#09373B]/[0.35] rounded-full blur-[130px]" />
        
        {/* DNA-Inspired Subtle Grid & Molecular Wave Overlay */}
        <svg
          className="absolute inset-0 w-full h-full opacity-[0.035] pointer-events-none"
          xmlns="http://www.w3.org/2000/svg"
          width="100%"
          height="100%"
        >
          <defs>
            <pattern id="dnaGrid" width="48" height="48" patternUnits="userSpaceOnUse">
              <path d="M 48 0 L 0 0 0 48" fill="none" stroke="#19E6E6" strokeWidth="0.75" />
              <circle cx="24" cy="24" r="1" fill="#19E6E6" />
            </pattern>
          </defs>
          <rect width="100%" height="100%" fill="url(#dnaGrid)" />
        </svg>
      </div>

      {/* Glass Sidebar */}
      {showSidebar && (
        <Sidebar
          mobileOpen={mobileMenuOpen}
          onCloseMobile={() => setMobileMenuOpen(false)}
        />
      )}

      {/* Main Content Area */}
      <div className="flex-1 min-w-0 flex flex-col h-full min-h-0 overflow-hidden relative z-10">
        {/* Translucent Glass Top Navigation */}
        <Navbar onToggleMobileMenu={() => setMobileMenuOpen(!mobileMenuOpen)} />

        {/* Page Content Body with Gentle Entrance Animation */}
        <motion.main
          initial={{ opacity: 0, y: 6 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.25, ease: [0.16, 1, 0.3, 1] }}
          className="flex-1 min-h-0 overflow-y-auto overscroll-y-contain p-4 sm:p-6 lg:p-7 pb-28 sm:pb-32 max-w-[1480px] w-full mx-auto"
        >
          {children}
        </motion.main>
      </div>

      {/* Floating assistant remains available independently of the removed page. */}
      <ChatWidget />
    </div>
  );
}
