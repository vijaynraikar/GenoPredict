import React from 'react';
import { Link, useLocation } from 'react-router-dom';
import {
  LayoutDashboard,
  FileCheck,
  Clock,
  Users,
  Dna,
  X,
  ShieldCheck,
  Activity,
} from 'lucide-react';

const navItems = [
  { label: 'Dashboard', to: '/', icon: LayoutDashboard },
  { label: 'New Analysis', to: '/analysis', icon: FileCheck },
  { label: 'Case History', to: '/cases', icon: Clock },
  { label: 'Patient Database', to: '/patients', icon: Users },
  { label: 'Activity Logs', to: '/activity', icon: ShieldCheck },
];

export default function Sidebar({ mobileOpen = false, onCloseMobile }) {
  const location = useLocation();

  const isActive = (to) => {
    if (to === '/') return location.pathname === '/';
    if (to === '/analysis') {
      return (
        location.pathname === '/analysis' ||
        location.pathname === '/variants' ||
        location.pathname.startsWith('/analysis/')
      );
    }
    return location.pathname.startsWith(to);
  };

  const SidebarContent = () => (
    <div className="h-full min-h-0 flex flex-col bg-[#092629]/90 backdrop-blur-2xl text-[#A9C2C4] w-[225px] select-none border-r border-[rgba(147,231,231,0.20)] shadow-[4px_0_32px_rgba(0,0,0,0.5)]">
      {/* Brand Header */}
      <div className="h-14 shrink-0 flex items-center px-4 border-b border-[rgba(147,231,231,0.18)] justify-between">
        <Link to="/" className="flex items-center gap-2 group">
          <div className="w-7 h-7 rounded-lg bg-gradient-to-tr from-[#19E6E6] to-[#0E9F9A] flex items-center justify-center text-[#04151D] shadow-[0_0_12px_rgba(25,230,230,0.4)] group-hover:scale-105 transition-transform">
            <Dna className="w-4 h-4 text-[#04151D]" />
          </div>
          <div className="flex flex-col">
            <span className="text-sm font-bold text-[#E7F4F4] tracking-tight leading-none flex items-center">
              Geno<span className="text-[#19E6E6]">Predict</span>
            </span>
            <span className="text-[9px] font-semibold tracking-wider text-[#A5F3F3] uppercase mt-0.5">
              Glass Lab LIS
            </span>
          </div>
        </Link>
        {mobileOpen && (
          <button
            onClick={onCloseMobile}
            className="p-1 rounded-md text-[#A9C2C4] hover:text-[#E7F4F4] md:hidden cursor-pointer"
            title="Close menu"
          >
            <X className="w-4 h-4" />
          </button>
        )}
      </div>

      {/* Navigation Menu */}
      <nav className="min-h-0 p-2.5 space-y-1 flex-1 overflow-y-auto overscroll-y-contain">
        <div className="px-2.5 py-1 text-[10px] font-bold uppercase tracking-wider text-[#6B8B8E]">
          Core Workflows
        </div>
        {navItems.map((item) => {
          const Icon = item.icon;
          const active = isActive(item.to);
          return (
            <Link
              key={item.label}
              to={item.to}
              onClick={onCloseMobile}
              className={`flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-medium transition-all ${
                active
                  ? 'bg-gradient-to-r from-[#19E6E6] via-[#0E9F9A] to-[#0891b2] text-[#04151D] font-bold shadow-[0_0_20px_rgba(25,230,230,0.3)] translate-x-0.5'
                  : 'text-[#A9C2C4] hover:text-[#E7F4F4] hover:bg-[rgba(25,230,230,0.08)] hover:translate-x-0.5'
              }`}
            >
              <Icon
                className={`w-4 h-4 shrink-0 transition-colors ${
                  active ? 'text-[#04151D]' : 'text-[#6B8B8E] group-hover:text-[#19E6E6]'
                }`}
              />
              <span className="truncate">{item.label}</span>
              {active && (
                <span className="ml-auto w-1.5 h-1.5 rounded-full bg-[#04151D] shrink-0" />
              )}
            </Link>
          );
        })}
      </nav>

      {/* Status Footer */}
      <div className="shrink-0 p-3 border-t border-[rgba(147,231,231,0.18)] bg-[#04151D]/60">
        <div className="flex items-center gap-2 px-2.5 py-1.5 rounded-lg bg-[rgba(16,54,56,0.6)] border border-[rgba(147,231,231,0.2)] text-[10px] text-[#A9C2C4]">
          <span className="relative flex h-2 w-2 shrink-0">
            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-[#19E6E6] opacity-75"></span>
            <span className="relative inline-flex rounded-full h-2 w-2 bg-[#19E6E6]"></span>
          </span>
          <span className="font-semibold text-[#E7F4F4]">1D-CNN Model</span>
          <span className="ml-auto text-[#19E6E6] font-bold">Online</span>
        </div>
      </div>
    </div>
  );

  return (
    <>
      {/* Desktop Sidebar */}
      <aside className="hidden md:block shrink-0 h-screen h-dvh min-h-0 z-30">
        <SidebarContent />
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="md:hidden fixed inset-0 z-50 flex">
          <div
            className="fixed inset-0 bg-[#04151D]/80 backdrop-blur-md transition-opacity"
            onClick={onCloseMobile}
          />
          <div className="relative z-10 h-full max-h-screen max-h-dvh animate-in slide-in-from-left duration-200">
            <SidebarContent />
          </div>
        </div>
      )}
    </>
  );
}
