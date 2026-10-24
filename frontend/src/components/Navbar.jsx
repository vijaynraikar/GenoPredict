import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Search, ChevronDown, Menu, User, LogOut, Shield, Sparkles } from 'lucide-react';
import { useAuth } from '../context/AuthContext';

export default function Navbar({ onToggleMobileMenu }) {
  const navigate = useNavigate();
  const { user, logout } = useAuth();
  const [searchQuery, setSearchQuery] = useState('');
  const [dropdownOpen, setDropdownOpen] = useState(false);

  const handleSearch = (e) => {
    e.preventDefault();
    const q = searchQuery.trim();
    if (!q) return;
    if (q.toUpperCase().startsWith('PAT-')) {
      navigate(`/patients?search=${encodeURIComponent(q)}`);
    } else {
      navigate(`/cases?search=${encodeURIComponent(q)}`);
    }
  };

  const displayName = user?.full_name || user?.username || 'Staff Member';
  const initial = displayName.charAt(0).toUpperCase();
  const userRole = user?.role || 'Researcher';

  return (
    <header className="h-14 bg-[#092629]/90 backdrop-blur-2xl border-b border-[rgba(147,231,231,0.20)] flex items-center justify-between px-4 sm:px-6 sticky top-0 z-20 shrink-0 shadow-[0_4px_24px_rgba(0,0,0,0.4)]">
      {/* Mobile Toggle Button */}
      <button
        onClick={onToggleMobileMenu}
        className="md:hidden text-[#A9C2C4] hover:text-[#19E6E6] p-1.5 rounded-lg hover:bg-[rgba(25,230,230,0.1)] transition-colors cursor-pointer"
        title="Open navigation menu"
      >
        <Menu className="w-5 h-5" />
      </button>

      {/* Center Search Input Bar */}
      <div className="flex-1 max-w-lg mx-auto px-2">
        <form onSubmit={handleSearch} className="relative">
          <Search className="w-3.5 h-3.5 text-[#19E6E6] absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search by Patient ID (e.g. PAT-2026-0001), case or keyword..."
            className="w-full bg-[#04151D] hover:bg-[#061F24] focus:bg-[#04151D] text-[#E7F4F4] placeholder-[#6B8B8E] text-xs rounded-full pl-9 pr-4 py-1.5 border border-[rgba(147,231,231,0.24)] focus:outline-none focus:border-[#19E6E6] focus:ring-2 focus:ring-[#19E6E6]/25 transition-all shadow-inner"
          />
        </form>
      </div>

      {/* Right User Profile Pill */}
      <div className="relative">
        <button
          onClick={() => setDropdownOpen(!dropdownOpen)}
          className="flex items-center gap-2 px-2.5 py-1 rounded-full bg-[rgba(16,54,56,0.7)] hover:bg-[rgba(22,65,67,0.85)] border border-[rgba(147,231,231,0.24)] hover:border-[#19E6E6]/40 text-[#E7F4F4] text-xs font-medium cursor-pointer transition-all shadow-sm"
        >
          <div className="w-6 h-6 rounded-full bg-gradient-to-tr from-[#19E6E6] to-[#0E9F9A] text-[#04151D] font-bold flex items-center justify-center text-[11px] shadow-[0_0_8px_rgba(25,230,230,0.3)]">
            {initial}
          </div>
          <span className="hidden sm:inline font-semibold text-[#E7F4F4]">{displayName}</span>
          <span className="hidden md:inline px-1.5 py-0.5 rounded text-[10px] bg-[rgba(25,230,230,0.15)] text-[#19E6E6] border border-[#19E6E6]/30 font-semibold">
            {userRole}
          </span>
          <ChevronDown className="w-3 h-3 text-[#A9C2C4]" />
        </button>

        {dropdownOpen && (
          <div className="absolute right-0 mt-2 w-52 bg-[#092629]/95 backdrop-blur-2xl rounded-2xl shadow-[0_12px_40px_rgba(0,0,0,0.75)] border border-[rgba(147,231,231,0.28)] py-1.5 z-50 text-xs text-[#A9C2C4] animate-in fade-in zoom-in-95 duration-150">
            <div className="px-3.5 py-2 border-b border-[rgba(147,231,231,0.15)]">
              <p className="font-bold text-[#E7F4F4]">{displayName}</p>
              <div className="flex items-center gap-1.5 mt-1">
                <span className="px-1.5 py-0.5 rounded text-[9px] font-bold bg-[rgba(25,230,230,0.15)] text-[#19E6E6] border border-[#19E6E6]/30 uppercase tracking-wider">
                  {userRole}
                </span>
                <span className="text-[10px] text-[#6B8B8E]">Lab #1</span>
              </div>
              <p className="text-[11px] text-[#A9C2C4] truncate mt-1">{user?.email || ''}</p>
            </div>
            <button
              onClick={() => {
                setDropdownOpen(false);
                navigate('/lab-management');
              }}
              className="w-full text-left px-3.5 py-2 hover:bg-[rgba(25,230,230,0.1)] hover:text-[#19E6E6] flex items-center gap-2 cursor-pointer text-[#A9C2C4] transition-colors"
            >
              <Shield className="w-3.5 h-3.5 text-[#19E6E6]" /> Laboratory Admin
            </button>
            <button
              onClick={async () => {
                setDropdownOpen(false);
                await logout();
                navigate('/login', { replace: true });
              }}
              className="w-full text-left px-3.5 py-2 hover:bg-rose-950/40 text-rose-300 flex items-center gap-2 cursor-pointer border-t border-[rgba(147,231,231,0.12)] transition-colors font-medium"
            >
              <LogOut className="w-3.5 h-3.5" /> Sign Out
            </button>
          </div>
        )}
      </div>
    </header>
  );
}
