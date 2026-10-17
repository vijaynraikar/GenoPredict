import React, { useState, useEffect } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import {
  LayoutDashboard, Dna, Clock, FileCheck, FileText, Users, Building2,
  Settings, Info, LogOut, ChevronLeft, ChevronRight, User, ShieldCheck, X,
  Stethoscope, Eye, Cpu, Sliders, BarChart2, Layers, Bot, Sparkles
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import UserProfileModal from './UserProfileModal';

const sidebarNavLinks = [
  { label: 'Dashboard', to: '/', icon: LayoutDashboard },
  { label: 'Variant Workspace', to: '/variants', icon: FileCheck },
  { label: 'New Analysis', to: '/analysis', icon: Dna },
  { label: 'AI Assistant', to: '/chat', icon: Bot },
  { label: 'History', to: '/history', icon: Clock },
  { label: 'Reports', to: '/reports', icon: FileText },
  { label: 'Users', to: '/users', icon: Users },
  { label: 'Lab Settings', to: '/lab-management', icon: Building2 },
  { label: 'API Docs', to: '/about', icon: Info },
];

export default function Sidebar({
  collapsed = false,
  onToggleCollapse,
  mobileOpen = false,
  onCloseMobile,
}) {
  const location = useLocation();
  const navigate = useNavigate();
  const { isAuthenticated, user, laboratory, logout } = useAuth();
  const [profileModalOpen, setProfileModalOpen] = useState(false);

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  const isActive = (to) => {
    if (to === '/') return location.pathname === '/';
    return location.pathname.startsWith(to);
  };

  const SidebarContent = ({ isMobile = false }) => (
    <div className="h-full flex flex-col p-4 overflow-hidden">
      {/* Toggle Collapse Header */}
      <div className="flex items-center justify-between mb-4 pb-2 border-b border-slate-800/60 shrink-0">
        {!collapsed || isMobile ? (
          <span className="text-xs font-bold uppercase tracking-wider text-slate-400">Navigation</span>
        ) : (
          <span />
        )}

        {!isMobile ? (
          <button
            onClick={onToggleCollapse}
            className="p-1.5 rounded-xl bg-slate-900 hover:bg-slate-800 border border-slate-800 text-slate-400 hover:text-slate-200 transition-colors cursor-pointer shrink-0"
            title={collapsed ? 'Expand Sidebar (280px)' : 'Collapse Sidebar (88px)'}
          >
            {collapsed ? <ChevronRight className="w-4 h-4" /> : <ChevronLeft className="w-4 h-4" />}
          </button>
        ) : (
          <button
            onClick={onCloseMobile}
            className="p-1.5 rounded-xl bg-slate-900 text-slate-400 hover:text-white shrink-0"
          >
            <X className="w-4 h-4" />
          </button>
        )}
      </div>

      {/* Navigation Items */}
      <nav className="space-y-1.5 flex-1 overflow-y-auto min-h-0 pr-1 pb-4">
          {sidebarNavLinks.map((item) => {
            const Icon = item.icon;
            const active = isActive(item.to);

            return (
              <Link
                key={item.label}
                to={item.to}
                title={collapsed && !isMobile ? item.label : undefined}
                className={`relative flex items-center gap-3 px-3.5 py-3 rounded-xl text-xs font-bold transition-all duration-200 ${
                  active
                    ? 'bg-gradient-to-r from-emerald-500/20 to-teal-500/20 text-white border border-emerald-500/30 shadow-[0_0_15px_rgba(16,185,129,0.15)]'
                    : 'text-slate-400 hover:text-slate-100 hover:bg-slate-800/60'
                } ${collapsed && !isMobile ? 'justify-center px-0' : ''}`}
              >
                {active && (
                  <motion.div
                    layoutId="sidebarActivePill"
                    className="absolute left-0 top-2 bottom-2 w-1 rounded-r-full bg-emerald-400 shadow-[0_0_8px_#10b981]"
                  />
                )}
                <Icon className={`w-4 h-4 shrink-0 ${active ? 'text-emerald-400' : 'text-slate-400'}`} />
                {(!collapsed || isMobile) && <span className="truncate">{item.label}</span>}
              </Link>
            );
          })}
        </nav>

      {/* User Profile Footer */}
      <div className="border-t border-slate-800/80 pt-3 mt-2 shrink-0">
        {isAuthenticated && user ? (
          <>
            {(!collapsed || isMobile) && (
              <div
                onClick={() => setProfileModalOpen(true)}
                className="mb-3 p-3 rounded-xl bg-slate-900/90 border border-slate-800 hover:border-emerald-500/40 hover:bg-slate-900 cursor-pointer transition-all duration-200 group"
                title="Click to view user details"
              >
                <div className="flex items-center gap-2 mb-1.5">
                  <div className="w-8 h-8 rounded-full bg-emerald-500/20 text-emerald-400 border border-emerald-500/30 flex items-center justify-center font-bold text-xs shrink-0 group-hover:scale-105 transition-transform">
                    <User className="w-4 h-4" />
                  </div>
                  <div className="overflow-hidden">
                    <p className="text-xs font-bold text-slate-100 truncate group-hover:text-emerald-400 transition-colors">
                      {user.full_name || 'Laboratory Staff'}
                    </p>
                    <p className="text-[10px] text-slate-400 truncate">
                      {user.email || laboratory?.name || 'Central Genomics Institute'}
                    </p>
                  </div>
                </div>
                <span className="inline-block px-2 py-0.5 rounded-full text-[9px] font-bold bg-emerald-500/15 text-emerald-400 border border-emerald-500/30">
                  {user.role || 'Staff'}
                </span>
              </div>
            )}

            <button
              onClick={handleLogout}
              className={`flex items-center gap-2 w-full px-3 py-2.5 rounded-xl text-xs font-semibold text-rose-400 hover:bg-rose-950/40 hover:border-rose-500/30 border border-transparent transition-all cursor-pointer ${
                collapsed && !isMobile ? 'justify-center' : ''
              }`}
              title="Sign out of LIS"
            >
              <LogOut className="w-4 h-4 shrink-0" />
              {(!collapsed || isMobile) && <span>Sign Out</span>}
            </button>
          </>
        ) : (
          <Link
            to="/login"
            className={`flex items-center gap-2 w-full px-3 py-2.5 rounded-xl text-xs font-semibold text-emerald-400 bg-emerald-950/40 hover:bg-emerald-900/60 border border-emerald-800/50 transition-all cursor-pointer ${
              collapsed && !isMobile ? 'justify-center' : ''
            }`}
            title="Sign in to Laboratory LIS"
          >
            <ShieldCheck className="w-4 h-4 shrink-0 text-emerald-400" />
            {(!collapsed || isMobile) && <span>Sign In to LIS</span>}
          </Link>
        )}
      </div>
    </div>
  );

  return (
    <>
      {/* Desktop / Tablet Sidebar (Flex Child) */}
      <aside
        className={`hidden md:block sticky top-16 h-[calc(100vh-64px)] bg-[#030712]/95 border-r border-slate-800/80 shrink-0 transition-all duration-300 ease-in-out ${
          collapsed ? 'w-[88px]' : 'w-[280px]'
        }`}
      >
        <SidebarContent isMobile={false} />
      </aside>

      {/* Mobile Drawer (Overlay with Backdrop) */}
      <AnimatePresence>
        {mobileOpen && (
          <div className="md:hidden fixed inset-0 z-50 flex">
            {/* Backdrop */}
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={onCloseMobile}
              className="fixed inset-0 bg-slate-950/80 backdrop-blur-md"
            />

            {/* Sliding Drawer */}
            <motion.aside
              initial={{ x: '-100%' }}
              animate={{ x: 0 }}
              exit={{ x: '-100%' }}
              transition={{ duration: 0.25, ease: 'easeOut' }}
              className="relative w-[280px] max-w-[80vw] h-full bg-[#030712] border-r border-slate-800 shadow-2xl z-10"
            >
              <SidebarContent isMobile={true} />
            </motion.aside>
          </div>
        )}
      </AnimatePresence>

      {/* User Details Modal */}
      <UserProfileModal
        isOpen={profileModalOpen}
        onClose={() => setProfileModalOpen(false)}
      />
    </>
  );
}
