import React, { useState, useEffect } from 'react';
import {
  Search,
  Filter,
  RefreshCw,
  ChevronLeft,
  ChevronRight,
  ShieldCheck,
  CheckCircle2,
  XCircle,
  AlertTriangle,
  Clock,
  User as UserIcon,
  X,
  FileText,
  Calendar,
  Layers,
} from 'lucide-react';

import AppLayout from '../layouts/AppLayout';
import { fetchActivityLogs, fetchActivityFilters } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';

function formatActionType(action) {
  if (!action) return 'Action';
  switch (action) {
    case 'LOGIN_SUCCESS':
    case 'USER_LOGIN':
      return 'Login (Successful)';
    case 'LOGIN_FAILED':
      return 'Login (Failed)';
    case 'LOGOUT':
    case 'USER_LOGOUT':
      return 'User Logout';
    case 'USER_REGISTER':
      return 'User Registered';
    case 'PATIENT_CREATED':
      return 'Patient Created';
    case 'PATIENT_UPDATED':
      return 'Patient Updated';
    case 'PATIENT_LOOKUP':
      return 'Patient Lookup';
    case 'PATIENT_RECORD_ACCESSED':
      return 'Patient Profile Accessed';
    case 'VCF_UPLOAD_STARTED':
      return 'VCF Upload Started';
    case 'VCF_UPLOAD_SUCCESS':
      return 'VCF File Uploaded';
    case 'VCF_UPLOAD_FAILED':
      return 'VCF Upload Failed';
    case 'FILE_VALIDATION_SUCCESS':
      return 'File Validation Succeeded';
    case 'FILE_VALIDATION_FAILED':
      return 'File Validation Failed';
    case 'ANALYSIS_STARTED':
      return 'Analysis Started';
    case 'ANALYSIS_COMPLETED':
      return 'Analysis Completed';
    case 'ANALYSIS_FAILED':
      return 'Analysis Failed';
    case 'REPORT_GENERATED':
      return 'Report Generated';
    case 'REPORT_DOWNLOADED':
      return 'Report Downloaded';
    case 'REPORT_ACCESSED':
      return 'Report Accessed';
    case 'CASE_OPENED':
      return 'Case Opened';
    case 'CASE_REVIEWED':
      return 'Case Reviewed';
    case 'VCF_FILE_DOWNLOADED':
      return 'VCF Downloaded';
    default:
      return action
        .replace(/_/g, ' ')
        .toLowerCase()
        .replace(/\b\w/g, (c) => c.toUpperCase());
  }
}

function formatDateTime(isoString) {
  if (!isoString) return '—';
  try {
    const d = new Date(isoString);
    if (isNaN(d.getTime())) return isoString;
    return d.toLocaleString('en-GB', {
      day: '2-digit',
      month: 'short',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
      hour12: true,
    });
  } catch {
    return isoString;
  }
}

export default function ActivityHistoryPage() {
  const { user } = useAuth();
  const { showError, showSuccess } = useToast();

  const [loading, setLoading] = useState(true);
  const [logs, setLogs] = useState([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [limit] = useState(20);

  // Filters
  const [search, setSearch] = useState('');
  const [actionType, setActionType] = useState('');
  const [status, setStatus] = useState('SUCCESS');
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [selectedUserId, setSelectedUserId] = useState('');
  const [patientIdFilter, setPatientIdFilter] = useState('');
  const [caseIdFilter, setCaseIdFilter] = useState('');
  const [includeSynthetic, setIncludeSynthetic] = useState(false);

  // Available filter options from server
  const [filterOptions, setFilterOptions] = useState({
    action_types: [
      'LOGIN_SUCCESS',
      'LOGIN_FAILED',
      'LOGOUT',
      'USER_REGISTER',
      'PATIENT_CREATED',
      'PATIENT_UPDATED',
      'PATIENT_LOOKUP',
      'PATIENT_RECORD_ACCESSED',
      'VCF_UPLOAD_STARTED',
      'VCF_UPLOAD_SUCCESS',
      'VCF_UPLOAD_FAILED',
      'FILE_VALIDATION_SUCCESS',
      'FILE_VALIDATION_FAILED',
      'ANALYSIS_STARTED',
      'ANALYSIS_COMPLETED',
      'ANALYSIS_FAILED',
      'REPORT_GENERATED',
      'REPORT_DOWNLOADED',
      'CASE_OPENED',
      'CASE_REVIEWED',
      'VCF_FILE_DOWNLOADED',
    ],
    statuses: ['SUCCESS', 'FAILURE', 'STARTED'],
    users: [],
    can_filter_users: false,
  });

  // Selected Log Modal for Detail Inspection
  const [selectedLog, setSelectedLog] = useState(null);

  // Load filter metadata once
  useEffect(() => {
    let mounted = true;
    const loadFilters = async () => {
      try {
        const res = await fetchActivityFilters();
        if (mounted && res && res.success && res.filters) {
          setFilterOptions(res.filters);
        }
      } catch (err) {
        // Fallback default filter options
      }
    };
    loadFilters();
    return () => {
      mounted = false;
    };
  }, []);

  // Fetch paginated activity records
  const loadLogs = async () => {
    setLoading(true);
    try {
      const res = await fetchActivityLogs({
        page,
        limit,
        search: search.trim() || undefined,
        actionType: actionType || undefined,
        status: status || undefined,
        startDate: startDate ? new Date(startDate).toISOString() : undefined,
        endDate: endDate ? new Date(endDate + 'T23:59:59').toISOString() : undefined,
        userId: selectedUserId ? Number(selectedUserId) : undefined,
        patientId: patientIdFilter.trim() || undefined,
        caseId: caseIdFilter.trim() || undefined,
        includeSynthetic,
      });

      if (res && res.success) {
        setLogs(res.logs || []);
        setTotal(res.total || 0);
      } else {
        setLogs([]);
        setTotal(0);
      }
    } catch (err) {
      setLogs([]);
      setTotal(0);
      showError('Failed to load activity logs from central database.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadLogs();
  }, [page, actionType, status, startDate, endDate, selectedUserId, includeSynthetic]);

  const handleSearchSubmit = (e) => {
    e.preventDefault();
    setPage(1);
    loadLogs();
  };

  const handleResetFilters = () => {
    setSearch('');
    setActionType('');
    setStatus('SUCCESS');
    setStartDate('');
    setEndDate('');
    setSelectedUserId('');
    setPatientIdFilter('');
    setCaseIdFilter('');
    setIncludeSynthetic(false);
    setPage(1);
  };

  const totalPages = Math.max(1, Math.ceil(total / limit));
  const hasActiveFilters = Boolean(
    search || actionType || status !== 'SUCCESS' || startDate || endDate || selectedUserId || patientIdFilter || caseIdFilter || includeSynthetic
  );

  return (
    <AppLayout>
      <div className="space-y-4">
        {/* Top Header */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 glass-panel p-4.5 border border-[rgba(147,231,231,0.2)]">
          <div>
            <div className="flex items-center gap-2.5">
              <ShieldCheck className="w-5 h-5 text-[#19E6E6]" />
              <h1 className="text-lg sm:text-xl font-bold text-[#E7F4F4] tracking-tight">
                Login History
              </h1>
            </div>
            <p className="text-xs text-[#A9C2C4] mt-0.5">
              Successful database-persisted activity history.
            </p>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={() => {
                setStatus((current) => (current === 'FAILURE' ? 'SUCCESS' : 'FAILURE'));
                setPage(1);
              }}
              className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-xl text-xs font-semibold border transition-all cursor-pointer ${
                status === 'FAILURE'
                  ? 'bg-rose-500/15 text-rose-300 border-rose-500/40'
                  : 'glass-panel-subtle text-[#A9C2C4] border-[rgba(147,231,231,0.2)] hover:text-[#E7F4F4]'
              }`}
              title={status === 'FAILURE' ? 'Show successful events' : 'Show failed events'}
            >
              {status === 'FAILURE' ? 'Showing failed events' : 'Show failed events'}
            </button>

            <button
              onClick={() => {
                setIncludeSynthetic(!includeSynthetic);
                setPage(1);
              }}
              className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-xl text-xs font-semibold border transition-all cursor-pointer ${
                includeSynthetic
                  ? 'bg-amber-500/20 text-amber-300 border-amber-500/40 shadow-[0_0_10px_rgba(245,158,11,0.2)]'
                  : 'glass-panel-subtle text-[#A9C2C4] border-[rgba(147,231,231,0.2)] hover:text-[#E7F4F4]'
              }`}
              title="Toggle inclusion of synthetic test fixture data"
            >
              <Layers className="w-3.5 h-3.5 text-[#19E6E6]" />
              {includeSynthetic ? 'Scope: All Logs (Inc. Test Fixtures)' : 'Scope: Real User Logs'}
            </button>

            <span
              className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold border ${
                filterOptions.can_filter_users
                  ? 'bg-[#04151D]/80 text-[#19E6E6] border-[#19E6E6]/30 shadow-[0_0_10px_rgba(25,230,230,0.15)]'
                  : 'bg-[#04151D]/60 text-[#A9C2C4] border-[rgba(147,231,231,0.2)]'
              }`}
            >
              <span className="w-2 h-2 rounded-full bg-[#19E6E6] shadow-[0_0_6px_#19E6E6]" />
              {filterOptions.can_filter_users ? 'Laboratory Tenancy' : 'My Activities'}
            </span>

            <button
              onClick={() => loadLogs()}
              disabled={loading}
              className="inline-flex items-center gap-1.5 px-3.5 py-1.5 glass-panel-subtle hover:bg-[#19E6E6]/10 border border-[rgba(147,231,231,0.2)] rounded-xl text-xs font-semibold text-[#E7F4F4] cursor-pointer disabled:opacity-50 transition-all"
              title="Refresh logs"
            >
              <RefreshCw className={`w-3.5 h-3.5 text-[#19E6E6] ${loading ? 'animate-spin' : ''}`} />
              Refresh
            </button>
          </div>
        </div>

        {/* Logs Table */}
        <div className="glass-panel p-0 overflow-hidden border border-[rgba(147,231,231,0.2)]">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-[rgba(147,231,231,0.15)] text-[11px] text-[#A9C2C4] font-semibold bg-[#04151D]/60 backdrop-blur-xs">
                  <th className="py-3 px-4">Timestamp (UTC)</th>
                  <th className="py-3 px-4">Actor</th>
                  <th className="py-3 px-4">Action</th>
                  <th className="py-3 px-4">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[rgba(147,231,231,0.1)]">
                {loading ? (
                  <tr>
                    <td colSpan={4} className="py-16 text-center text-[#A9C2C4]">
                      <RefreshCw className="w-6 h-6 mx-auto animate-spin text-[#19E6E6] mb-2" />
                      Loading login history from database...
                    </td>
                  </tr>
                ) : logs.length > 0 ? (
                  logs.map((log) => (
                    <tr key={log.activity_id} className="hover:bg-[rgba(25,230,230,0.05)] transition-colors group">
                      <td className="py-3 px-4 text-[#A9C2C4] whitespace-nowrap font-mono text-[11px]">
                        {formatDateTime(log.created_at)}
                      </td>
                      <td className="py-3 px-4">
                        <div className="flex items-center gap-1.5 font-medium text-[#E7F4F4] group-hover:text-white">
                          <span>{log.actor_name || (log.user_id ? `User #${log.user_id}` : 'System Process')}</span>
                          {log.is_synthetic && (
                            <span className="text-[9px] px-1.5 py-0.5 rounded bg-amber-500/20 text-amber-300 border border-amber-500/30 font-normal">
                              Test Fixture
                            </span>
                          )}
                        </div>
                        {log.actor_email && (
                          <div className="text-[10px] text-[#A9C2C4]/70">{log.actor_email}</div>
                        )}
                      </td>
                      <td className="py-3 px-4 font-medium text-[#E7F4F4]">
                        {formatActionType(log.action_type)}
                      </td>
                      <td className="py-3 px-4">
                        {log.status === 'SUCCESS' && (
                          <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[10px] font-semibold bg-emerald-500/15 text-emerald-300 border border-emerald-500/30">
                            <CheckCircle2 className="w-2.5 h-2.5 text-emerald-400" /> Success
                          </span>
                        )}
                        {log.status === 'FAILURE' && (
                          <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[10px] font-semibold bg-rose-500/15 text-rose-300 border border-rose-500/30">
                            <XCircle className="w-2.5 h-2.5 text-rose-400" /> Failed
                          </span>
                        )}
                        {log.status === 'STARTED' && (
                          <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[10px] font-semibold bg-amber-500/15 text-amber-300 border border-amber-500/30">
                            <AlertTriangle className="w-2.5 h-2.5 text-amber-400" /> In Progress
                          </span>
                        )}
                      </td>
                    </tr>
                  ))
                ) : (
                  <tr>
                    <td colSpan={4} className="py-12 text-center text-[#A9C2C4]">
                      <ShieldCheck className="w-8 h-8 mx-auto text-[#A9C2C4]/40 mb-2 stroke-[1.5]" />
                      <p className="font-medium text-[#E7F4F4]">
                        {status === 'FAILURE' ? 'No failed activity records found' : 'No successful activity records found'}
                      </p>
                      <p className="text-[11px] text-[#A9C2C4]/70 mt-0.5">
                        {hasActiveFilters
                          ? 'Try broadening your search or resetting active filters.'
                          : 'Activity records will appear here when available.'}
                      </p>
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>

          {/* Pagination Footer */}
          <div className="p-3.5 border-t border-[rgba(147,231,231,0.15)] flex flex-col sm:flex-row items-center justify-between gap-3 text-xs text-[#A9C2C4] bg-[#04151D]/40">
            <div>
              Showing {logs.length > 0 ? (page - 1) * limit + 1 : 0} to{' '}
              {Math.min(page * limit, total)} of <span className="font-semibold text-[#19E6E6]">{total}</span> activity records
            </div>
            <div className="flex items-center gap-2 sm:mr-48 lg:mr-52">
              <button
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                disabled={page <= 1}
                className="inline-flex items-center gap-1 px-3 py-1.5 border border-[rgba(147,231,231,0.2)] rounded-lg bg-[#04151D]/60 hover:bg-[#19E6E6]/10 text-[#E7F4F4] disabled:opacity-30 disabled:cursor-not-allowed cursor-pointer transition-colors"
              >
                <ChevronLeft className="w-3.5 h-3.5" /> Previous
              </button>
              <span className="px-2 text-[#E7F4F4] font-medium">
                Page <span className="text-[#19E6E6] font-bold">{page}</span> of {totalPages}
              </span>
              <button
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                disabled={page >= totalPages}
                className="inline-flex items-center gap-1 px-3 py-1.5 border border-[rgba(147,231,231,0.2)] rounded-lg bg-[#04151D]/60 hover:bg-[#19E6E6]/10 text-[#E7F4F4] disabled:opacity-30 disabled:cursor-not-allowed cursor-pointer transition-colors"
              >
                Next <ChevronRight className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>
        </div>

        {/* Audit Record Inspection Modal */}
        {selectedLog && (
          <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#04151D]/80 backdrop-blur-md">
            <div className="glass-panel-elevated shadow-2xl max-w-2xl w-full border border-[rgba(147,231,231,0.25)] overflow-hidden flex flex-col max-h-[90vh]">
              {/* Modal Header */}
              <div className="p-4 border-b border-[rgba(147,231,231,0.15)] flex items-center justify-between bg-[#092629]/90 backdrop-blur-md">
                <div>
                  <h3 className="text-sm font-bold text-[#E7F4F4] flex items-center gap-2">
                    <ShieldCheck className="w-4 h-4 text-[#19E6E6]" />
                    Activity Record Details
                  </h3>
                  <p className="text-[11px] text-[#19E6E6] font-mono mt-0.5">
                    {selectedLog.activity_id}
                  </p>
                </div>
                <button
                  onClick={() => setSelectedLog(null)}
                  className="p-1 text-[#A9C2C4] hover:text-[#E7F4F4] rounded-md cursor-pointer"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>

              {/* Modal Content */}
              <div className="p-5 overflow-y-auto space-y-4 text-xs">
                {/* 2-Column Summary */}
                <div className="grid grid-cols-2 gap-3 bg-[#04151D]/60 p-3 rounded-lg border border-[rgba(147,231,231,0.15)]">
                  <div>
                    <span className="text-[10px] font-medium text-[#A9C2C4] uppercase tracking-wider block">
                      Action Type
                    </span>
                    <span className="font-semibold text-[#E7F4F4] text-xs">
                      {formatActionType(selectedLog.action_type)}
                    </span>
                  </div>
                  <div>
                    <span className="text-[10px] font-medium text-[#A9C2C4] uppercase tracking-wider block">
                      Execution Status
                    </span>
                    <span
                      className={`font-semibold text-xs ${
                        selectedLog.status === 'SUCCESS'
                          ? 'text-emerald-300'
                          : selectedLog.status === 'FAILURE'
                          ? 'text-rose-300'
                          : 'text-amber-300'
                      }`}
                    >
                      {selectedLog.status}
                    </span>
                  </div>
                  <div>
                    <span className="text-[10px] font-medium text-[#A9C2C4] uppercase tracking-wider block">
                      Actor
                    </span>
                    <span className="text-[#E7F4F4]">
                      {selectedLog.actor_name || 'System'}{' '}
                      {selectedLog.actor_email && `(${selectedLog.actor_email})`}
                    </span>
                  </div>
                  <div>
                    <span className="text-[10px] font-medium text-[#A9C2C4] uppercase tracking-wider block">
                      Timestamp (UTC)
                    </span>
                    <span className="text-[#E7F4F4] font-mono">
                      {formatDateTime(selectedLog.created_at)}
                    </span>
                  </div>
                  {['LOGIN_SUCCESS', 'LOGIN_FAILED', 'LOGOUT', 'USER_LOGIN', 'USER_LOGOUT'].includes(selectedLog.action_type) && (
                    <div className="col-span-2">
                      <span className="text-[10px] font-medium text-[#A9C2C4] uppercase tracking-wider block">
                        Target Entity
                      </span>
                      <span className="text-[#A9C2C4]/70 italic font-mono text-[11px]">
                        Not applicable (Authentication Event)
                      </span>
                    </div>
                  )}
                  {selectedLog.patient_id && (
                    <div>
                      <span className="text-[10px] font-medium text-[#A9C2C4] uppercase tracking-wider block">
                        Patient ID
                      </span>
                      <span className="font-mono text-[#19E6E6] whitespace-nowrap max-sm:whitespace-normal max-sm:break-all">{selectedLog.patient_id}</span>
                    </div>
                  )}
                  {selectedLog.case_id && (
                    <div>
                      <span className="text-[10px] font-medium text-[#A9C2C4] uppercase tracking-wider block">
                        Case ID
                      </span>
                      <span className="font-mono text-[#19E6E6]">{selectedLog.case_id}</span>
                    </div>
                  )}
                  {selectedLog.entity_id && !['LOGIN_SUCCESS', 'LOGIN_FAILED', 'LOGOUT', 'USER_LOGIN', 'USER_LOGOUT'].includes(selectedLog.action_type) && selectedLog.entity_type !== 'AUTH' && (
                    <div>
                      <span className="text-[10px] font-medium text-[#A9C2C4] uppercase tracking-wider block">
                        Target Entity ID
                      </span>
                      <span className="font-mono text-[#A5F3F3]">{selectedLog.entity_id}</span>
                    </div>
                  )}
                  {selectedLog.error_category && (
                    <div className="col-span-2">
                      <span className="text-[10px] font-medium text-rose-400 uppercase tracking-wider block">
                        Error Category
                      </span>
                      <span className="font-semibold text-rose-300">{selectedLog.error_category}</span>
                    </div>
                  )}
                  {selectedLog.is_synthetic && (
                    <div className="col-span-2 bg-amber-500/10 border border-amber-500/30 p-2 rounded text-[11px] text-amber-300">
                      <strong>Automated Test Fixture:</strong> This activity record was generated during automated integration test runs.
                    </div>
                  )}
                </div>

                {/* Sanitized Structured Metadata */}
                <div>
                  <h4 className="text-xs font-bold text-[#E7F4F4] mb-1.5 flex items-center gap-1.5">
                    <FileText className="w-3.5 h-3.5 text-[#19E6E6]" /> Sanitized Structured Metadata
                  </h4>
                  <pre className="p-3 bg-[#04151D] text-[#E7F4F4] border border-[rgba(147,231,231,0.2)] rounded-lg text-[11px] font-mono overflow-x-auto max-h-56 leading-relaxed">
                    {JSON.stringify(selectedLog.metadata || {}, null, 2)}
                  </pre>
                  <p className="text-[10px] text-[#A9C2C4]/70 mt-1">
                    ✓ Verified: Secrets, credentials, raw DNA sequences, and VCF payloads are stripped before logging.
                  </p>
                </div>
              </div>

              {/* Modal Footer */}
              <div className="p-3.5 border-t border-[rgba(147,231,231,0.15)] bg-[#092629]/90 flex justify-end">
                <button
                  onClick={() => setSelectedLog(null)}
                  className="px-4 py-1.5 bg-[#04151D]/80 border border-[rgba(147,231,231,0.2)] rounded-lg text-xs font-medium text-[#A9C2C4] hover:text-[#E7F4F4] hover:bg-white/5 cursor-pointer shadow-xs transition-colors"
                >
                  Close
                </button>
              </div>
            </div>
          </div>
        )}
      </div>
    </AppLayout>
  );
}
