import React, { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import { Search, ChevronDown, RefreshCw, ChevronLeft, ChevronRight, Clock } from 'lucide-react';
import AppLayout from '../layouts/AppLayout';
import { fetchCases, fetchPatients } from '../api/client';

function formatSampleCollectionDate(value) {
  if (!value) return 'Not recorded';
  const dateOnly = String(value).match(/^(\d{4})-(\d{2})-(\d{2})$/);
  const date = dateOnly
    ? new Date(Number(dateOnly[1]), Number(dateOnly[2]) - 1, Number(dateOnly[3]))
    : new Date(value);
  return Number.isNaN(date.getTime())
    ? String(value)
    : date.toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' });
}

export default function CaseHistoryPage() {
  const [loading, setLoading] = useState(true);
  const [cases, setCases] = useState([]);
  const [patientOptions, setPatientOptions] = useState([]);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('All');
  const [patientFilter, setPatientFilter] = useState('All');
  const [page, setPage] = useState(1);
  const [totalCases, setTotalCases] = useState(0);

  const loadCases = async () => {
    setLoading(true);
    try {
      const res = await fetchCases({
        page,
        limit: 10,
        patient_id: patientFilter !== 'All' ? patientFilter : undefined,
        search: search.trim() || undefined,
        status: statusFilter !== 'All' ? statusFilter.toLowerCase().replace(' ', '_') : undefined,
      });

      if (res && res.success && res.cases) {
        const mapped = res.cases.map((c, idx) => {
          const dateStr = formatSampleCollectionDate(c.sample_collection_date);

          let statusNorm = 'Completed';
          if (c.analysis_status === 'partial' || c.analysis_status === 'in_progress') {
            statusNorm = 'In Progress';
          } else if (c.analysis_status === 'failed') {
            statusNorm = 'Failed';
          }

          return {
            num: (page - 1) * 10 + idx + 1,
            case_id: c.case_id,
            sample_collection_date: dateStr,
            patient_id: c.patient_id,
            patient_name: c.patient_name || c.patient?.full_name || '—',
            status: statusNorm,
          };
        });

        setCases(mapped);
        setTotalCases(res.total || mapped.length);
      } else {
        setCases([]);
        setTotalCases(0);
      }
    } catch (err) {
      setCases([]);
      setTotalCases(0);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadCases();
  }, [page, statusFilter, patientFilter]);

  useEffect(() => {
    fetchPatients({ limit: 100 })
      .then((res) => {
        if (res && res.success && res.patients) {
          setPatientOptions(res.patients);
        }
      })
      .catch(() => {});
  }, []);

  const handleSearchSubmit = (e) => {
    e.preventDefault();
    setPage(1);
    loadCases();
  };

  const totalPages = Math.max(1, Math.ceil(totalCases / 10));

  return (
    <AppLayout>
      <div className="space-y-4">
        {/* Header */}
        <motion.div
          initial={{ opacity: 0, y: -8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.3 }}
        >
          <h1 className="text-xl sm:text-2xl font-bold text-[#E7F4F4] tracking-tight flex items-center gap-2.5">
            <span>Case History</span>
            <span className="w-2 h-2 rounded-full bg-[#19E6E6] shadow-[0_0_8px_#19E6E6]" />
          </h1>
          <p className="text-xs text-[#A9C2C4] mt-1">
            View all previous clinical analyses, inspect variant classifications, open reports and monitor pipeline executions
          </p>
        </motion.div>

        {/* Filter / Controls Row */}
        <motion.div
          initial={{ opacity: 0, y: 6 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.35, delay: 0.05 }}
          className="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-3 glass-panel p-3.5 border border-[rgba(147,231,231,0.2)]"
        >
          {/* Search Input */}
          <div className="flex-1 max-w-md">
            <form onSubmit={handleSearchSubmit} className="relative">
              <Search className="w-3.5 h-3.5 text-[#A9C2C4] absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search by Patient ID, patient name or file name..."
                className="w-full text-xs glass-input rounded-xl pl-9 pr-4 py-2 text-[#E7F4F4] placeholder-[#A9C2C4]/60 focus:outline-none"
              />
            </form>
          </div>

          {/* Filters & Refresh */}
          <div className="flex items-center gap-2 flex-wrap">
            {/* Patient Filter */}
            <div className="flex items-center gap-1.5">
              <span className="text-xs text-[#A9C2C4] font-medium whitespace-nowrap">Patient:</span>
              <div className="relative">
                <select
                  value={patientFilter}
                  onChange={(e) => {
                    setPatientFilter(e.target.value);
                    setPage(1);
                  }}
                  className="appearance-none glass-input rounded-xl text-xs font-medium text-[#E7F4F4] pl-3 pr-8 py-2 focus:outline-none cursor-pointer max-w-[200px] truncate"
                >
                  <option value="All" className="bg-[#092629] text-[#E7F4F4]">All Patients</option>
                  {patientOptions.length > 0 ? (
                    patientOptions.map((p) => (
                      <option key={p.patient_id} value={p.patient_id} className="bg-[#092629] text-[#E7F4F4]">
                        {p.patient_id} ({p.full_name})
                      </option>
                    ))
                  ) : (
                    <>
                      <option value="PAT-2026-0001" className="bg-[#092629] text-[#E7F4F4]">PAT-2026-0001 (Eleanor Vance)</option>
                      <option value="PAT-2026-0002" className="bg-[#092629] text-[#E7F4F4]">PAT-2026-0002 (Marcus Thorne)</option>
                      <option value="PAT-2026-0003" className="bg-[#092629] text-[#E7F4F4]">PAT-2026-0003 (Claire Beauchamp)</option>
                      <option value="PAT-2026-0004" className="bg-[#092629] text-[#E7F4F4]">PAT-2026-0004 (David Chen)</option>
                      <option value="PAT-2026-0005" className="bg-[#092629] text-[#E7F4F4]">PAT-2026-0005 (Sophia Rodriguez)</option>
                      <option value="PAT-2026-0006" className="bg-[#092629] text-[#E7F4F4]">PAT-2026-0006 (Baby Liam O'Connor)</option>
                      <option value="PAT-2026-0007" className="bg-[#092629] text-[#E7F4F4]">PAT-2026-0007 (Amina Al-Mansoor)</option>
                      <option value="PAT-2026-0008" className="bg-[#092629] text-[#E7F4F4]">PAT-2026-0008 (Julian Ward)</option>
                      <option value="PAT-2026-0009" className="bg-[#092629] text-[#E7F4F4]">PAT-2026-0009 (Gabriel Rossi)</option>
                      <option value="PAT-2026-0010" className="bg-[#092629] text-[#E7F4F4]">PAT-2026-0010 (Sarah Lin)</option>
                    </>
                  )}
                </select>
                <ChevronDown className="w-3.5 h-3.5 text-[#A9C2C4] absolute right-2.5 top-1/2 -translate-y-1/2 pointer-events-none" />
              </div>
            </div>

            {/* Status Filter */}
            <div className="flex items-center gap-1.5">
              <span className="text-xs text-[#A9C2C4] font-medium whitespace-nowrap">Status:</span>
              <div className="relative">
                <select
                  value={statusFilter}
                  onChange={(e) => {
                    setStatusFilter(e.target.value);
                    setPage(1);
                  }}
                  className="appearance-none glass-input rounded-xl text-xs font-medium text-[#E7F4F4] pl-3 pr-8 py-2 focus:outline-none cursor-pointer"
                >
                  <option value="All" className="bg-[#092629] text-[#E7F4F4]">All</option>
                  <option value="Completed" className="bg-[#092629] text-[#E7F4F4]">Completed</option>
                  <option value="In Progress" className="bg-[#092629] text-[#E7F4F4]">In Progress</option>
                  <option value="Failed" className="bg-[#092629] text-[#E7F4F4]">Failed</option>
                </select>
                <ChevronDown className="w-3.5 h-3.5 text-[#A9C2C4] absolute right-2.5 top-1/2 -translate-y-1/2 pointer-events-none" />
              </div>
            </div>

            <button
              onClick={loadCases}
              className="p-2.5 rounded-xl glass-panel-subtle hover:bg-[#19E6E6]/10 text-[#A9C2C4] hover:text-[#19E6E6] border border-[rgba(147,231,231,0.2)] transition-colors cursor-pointer"
              title="Refresh"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin text-[#19E6E6]' : ''}`} />
            </button>
          </div>
        </motion.div>

        {/* Compact Table Card */}
        <motion.div
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4, delay: 0.1 }}
          className="glass-panel overflow-hidden border border-[rgba(147,231,231,0.2)]"
        >
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-[rgba(147,231,231,0.15)] text-[11px] text-[#A9C2C4] font-medium bg-[#04151D]/60 backdrop-blur-xs">
                  <th className="py-3 px-4 font-medium w-12">#</th>
                  <th className="py-3 px-4 font-medium">Sample Collection Date</th>
                  <th className="py-3 px-4 font-medium">Case ID</th>
                  <th className="py-3 px-4 font-medium">Patient ID</th>
                  <th className="py-3 px-4 font-medium">Patient Name</th>
                  <th className="py-3 px-4 font-medium">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[rgba(147,231,231,0.1)]">
                {loading ? (
                  <tr>
                    <td colSpan={6} className="py-16 text-center text-[#A9C2C4]">
                      <RefreshCw className="w-5 h-5 mx-auto text-[#19E6E6] animate-spin mb-2" />
                      <p className="font-medium">Loading clinical cases...</p>
                    </td>
                  </tr>
                ) : cases.length > 0 ? (
                  cases.map((item) => (
                    <tr
                      key={item.case_id || item.num}
                      className="hover:bg-[rgba(25,230,230,0.05)] transition-colors group"
                    >
                      <td className="py-3 px-4 text-[#A9C2C4]/70 font-mono text-[11px]">{item.num}</td>
                      <td className="py-3 px-4 text-[#A9C2C4] whitespace-nowrap">{item.sample_collection_date}</td>
                      <td className="py-3 px-4 font-mono text-[#A5F3F3] whitespace-nowrap max-sm:whitespace-normal max-sm:break-all">
                        {item.case_id}
                      </td>
                      <td className="py-3 px-4 font-semibold font-mono text-[#19E6E6] whitespace-nowrap max-sm:whitespace-normal max-sm:break-all">
                        <span className="bg-[#04151D]/90 text-[#19E6E6] px-2 py-0.5 rounded border border-[#19E6E6]/30 whitespace-nowrap max-sm:whitespace-normal max-sm:break-all shadow-[0_0_6px_rgba(25,230,230,0.12)]">
                          {item.patient_id}
                        </span>
                      </td>
                      <td className="py-3 px-4 font-medium text-[#E7F4F4] group-hover:text-white">{item.patient_name}</td>
                      <td className="py-3 px-4">
                        {item.status === 'Completed' && (
                          <span className="inline-block px-2.5 py-0.5 rounded-full text-[10px] font-semibold bg-emerald-500/15 text-emerald-300 border border-emerald-500/30">
                            Completed
                          </span>
                        )}
                        {item.status === 'In Progress' && (
                          <span className="inline-block px-2.5 py-0.5 rounded-full text-[10px] font-semibold bg-amber-500/15 text-amber-300 border border-amber-500/30">
                            In Progress
                          </span>
                        )}
                        {item.status === 'Failed' && (
                          <span className="inline-block px-2.5 py-0.5 rounded-full text-[10px] font-semibold bg-rose-500/15 text-rose-300 border border-rose-500/30">
                            Failed
                          </span>
                        )}
                      </td>
                    </tr>
                  ))
                ) : (
                  <tr>
                    <td colSpan={6} className="py-12 text-center text-[#A9C2C4]">
                      <Clock className="w-8 h-8 mx-auto text-[#A9C2C4]/40 mb-2 stroke-[1.5]" />
                      <p className="font-medium text-[#E7F4F4]">No clinical cases found</p>
                      <p className="text-[11px] text-[#A9C2C4] mt-0.5">
                        Start a new analysis to generate and persist your first case.
                      </p>
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>

          {/* Pagination */}
          <div className="p-3 border-t border-[rgba(147,231,231,0.15)] flex flex-col sm:flex-row items-center justify-between gap-3 text-xs text-[#A9C2C4] bg-[#04151D]/40">
            <div>
              Showing <span className="font-semibold text-[#19E6E6]">{cases.length}</span> of{' '}
              <span className="font-semibold text-[#19E6E6]">{totalCases}</span> cases
            </div>
            <div className="flex items-center gap-1 sm:mr-48 lg:mr-52">
              <button
                disabled={page <= 1}
                onClick={() => setPage(page - 1)}
                className="p-1.5 rounded-lg border border-[rgba(147,231,231,0.2)] bg-[#04151D]/60 hover:bg-[#19E6E6]/15 disabled:opacity-30 disabled:cursor-not-allowed cursor-pointer text-[#E7F4F4]"
              >
                <ChevronLeft className="w-3.5 h-3.5" />
              </button>
              <button
                className="w-7 h-7 rounded-lg bg-gradient-to-r from-[#19E6E6] to-[#0E9F9A] text-[#04151D] font-bold text-xs flex items-center justify-center shadow-[0_0_10px_rgba(25,230,230,0.3)]"
              >
                {page}
              </button>
              {totalPages > 1 && page < totalPages && (
                <button
                  onClick={() => setPage(page + 1)}
                  className="w-7 h-7 rounded-lg border border-[rgba(147,231,231,0.2)] bg-[#04151D]/50 hover:bg-[#19E6E6]/10 text-[#E7F4F4] font-medium text-xs flex items-center justify-center cursor-pointer"
                >
                  {page + 1}
                </button>
              )}
              <button
                disabled={page >= totalPages}
                onClick={() => setPage(page + 1)}
                className="p-1.5 rounded-lg border border-[rgba(147,231,231,0.2)] bg-[#04151D]/60 hover:bg-[#19E6E6]/15 disabled:opacity-30 disabled:cursor-not-allowed cursor-pointer text-[#E7F4F4]"
              >
                <ChevronRight className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>
        </motion.div>
      </div>
    </AppLayout>
  );
}
