import React, { useState, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Search,
  Plus,
  X,
  User,
  CheckCircle2,
  ChevronRight,
  ChevronLeft,
  FileCheck,
  Building2,
  AlertCircle,
  RefreshCw,
  Sparkles,
} from 'lucide-react';
import AppLayout from '../layouts/AppLayout';
import { fetchPatients, createPatientRecord, fetchNextPatientIdPreview } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';

export default function PatientDatabasePage() {
  const navigate = useNavigate();
  const { user, laboratory } = useAuth();
  const { showSuccess, showError } = useToast();

  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [patients, setPatients] = useState([]);
  const [totalPatients, setTotalPatients] = useState(0);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);
  const [search, setSearch] = useState('');
  const [authError, setAuthError] = useState(null);

  const [addModalOpen, setAddModalOpen] = useState(false);
  const [nextIdPreview, setNextIdPreview] = useState('');
  const [selectedPatientModal, setSelectedPatientModal] = useState(null);

  // New Patient Form
  const [newPatient, setNewPatient] = useState({
    full_name: '',
    dob: '',
    gender: 'M',
    key_symptoms: '',
    clinical_indication: '',
  });

  useEffect(() => {
    if (addModalOpen) {
      fetchNextPatientIdPreview()
        .then((res) => {
          if (res && res.next_patient_id) {
            setNextIdPreview(res.next_patient_id);
          }
        })
        .catch(() => {
          setNextIdPreview('');
        });
    }
  }, [addModalOpen]);

  const loadPatients = useCallback(async () => {
    setLoading(true);
    setAuthError(null);
    try {
      const res = await fetchPatients({
        page,
        limit: pageSize,
        search: search.trim() || undefined,
      });

      if (res && res.success && Array.isArray(res.patients)) {
        const dbPatients = res.patients.map((p) => {
          let formattedDob = p.dob || '—';
          if (p.dob && p.dob.includes('-')) {
            const d = new Date(p.dob);
            if (!isNaN(d.getTime())) {
              formattedDob = d.toLocaleDateString('en-GB', {
                day: '2-digit',
                month: 'short',
                year: 'numeric',
              });
            }
          }
          return {
            patient_id: p.patient_id,
            full_name: p.full_name,
            dob: formattedDob,
            gender: p.gender ? p.gender.charAt(0).toUpperCase() : 'M',
            key_symptoms: p.clinical_indication ? `Indication: ${p.clinical_indication}` : '—',
            clinical_indication: p.clinical_indication || '—',
            age: p.age,
            sample_id: p.sample_id,
            accession_number: p.accession_number,
            default_vcf_name: p.default_vcf_name,
            is_demo: Boolean(p.is_demo),
            case_count: p.case_count || 0,
          };
        });
        setPatients(dbPatients);
        setTotalPatients(typeof res.total === 'number' ? res.total : dbPatients.length);
      } else {
        setPatients([]);
        setTotalPatients(0);
      }
    } catch (err) {
      if (err.response?.status === 401) {
        setAuthError('Authentication required or session expired. Please sign in to view records.');
        showError('Session expired. Please log in again.');
      } else {
        showError(err.response?.data?.detail?.message || err.message || 'Failed to load patients.');
      }
      setPatients([]);
      setTotalPatients(0);
    } finally {
      setLoading(false);
    }
  }, [page, pageSize, search, showError]);

  useEffect(() => {
    loadPatients();
  }, [loadPatients]);

  const handleSearchChange = (e) => {
    setSearch(e.target.value);
    setPage(1); // Reset to page 1 on new search
  };

  const handleClearSearch = () => {
    setSearch('');
    setPage(1);
  };

  const totalPages = Math.max(1, Math.ceil(totalPatients / pageSize));

  const handleAddPatientSubmit = async (e) => {
    e.preventDefault();
    if (!newPatient.full_name || !newPatient.full_name.trim()) return;

    setSubmitting(true);
    try {
      const res = await createPatientRecord({
        full_name: newPatient.full_name.trim(),
        dob: newPatient.dob ? newPatient.dob.trim() : null,
        gender: newPatient.gender || 'M',
        clinical_indication:
          newPatient.clinical_indication || newPatient.key_symptoms || 'Clinical evaluation',
      });
      const createdId = res?.patient?.patient_id || nextIdPreview || 'New Patient';
      showSuccess(`Patient ${createdId} registered and logged successfully.`);
      setAddModalOpen(false);
      setNewPatient({
        full_name: '',
        dob: '',
        gender: 'M',
        key_symptoms: '',
        clinical_indication: '',
      });
      await loadPatients();
    } catch (err) {
      showError(err.response?.data?.detail?.message || err.response?.data?.detail || 'Failed to create patient record.');
    } finally {
      setSubmitting(false);
    }
  };

  // Generate page navigation numbers
  const getPageNumbers = () => {
    const pages = [];
    const maxButtons = 5;
    let startPage = Math.max(1, page - 2);
    let endPage = Math.min(totalPages, startPage + maxButtons - 1);

    if (endPage - startPage < maxButtons - 1) {
      startPage = Math.max(1, endPage - maxButtons + 1);
    }

    for (let i = startPage; i <= endPage; i++) {
      pages.push(i);
    }
    return pages;
  };

  const currentLabName = laboratory?.name || user?.laboratory?.name || 'Central Genomics Institute';

  return (
    <AppLayout>
      <div className="space-y-4">
        {/* Header */}
        <motion.div
          initial={{ opacity: 0, y: -8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.3 }}
          className="flex flex-col sm:flex-row sm:items-center justify-between gap-3"
        >
          <div>
            <div className="flex items-center gap-3">
              <h1 className="text-xl sm:text-2xl font-bold text-[#E7F4F4] tracking-tight flex items-center gap-2.5">
                <span>Patient Database</span>
                <span className="w-2 h-2 rounded-full bg-[#19E6E6] shadow-[0_0_8px_#19E6E6]" />
              </h1>
              <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-[#04151D]/80 text-[#19E6E6] border border-[#19E6E6]/30 shadow-[0_0_12px_rgba(25,230,230,0.12)]">
                {totalPatients} Total Records
              </span>
            </div>
            <p className="text-xs text-[#A9C2C4] mt-1 flex items-center gap-1.5">
              <Building2 className="w-3.5 h-3.5 text-[#19E6E6] shrink-0" />
              <span>
                Laboratory Tenancy: <strong className="font-semibold text-[#E7F4F4]">{currentLabName}</strong>
              </span>
            </p>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={() => loadPatients()}
              disabled={loading}
              title="Refresh database"
              className="p-2.5 rounded-xl glass-panel-subtle hover:bg-[#19E6E6]/10 text-[#A9C2C4] hover:text-[#19E6E6] border border-[rgba(147,231,231,0.2)] transition-colors cursor-pointer"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin text-[#19E6E6]' : ''}`} />
            </button>
            <button
              onClick={() => setAddModalOpen(true)}
              className="bg-gradient-to-r from-[#19E6E6] via-[#0E9F9A] to-[#0891b2] hover:from-[#21f5f5] hover:to-[#0f766e] text-[#04151D] text-xs font-bold px-4 py-2 rounded-xl flex items-center gap-1.5 shadow-[0_0_16px_rgba(25,230,230,0.25)] hover:shadow-[0_0_22px_rgba(25,230,230,0.4)] transition-all cursor-pointer"
            >
              <Plus className="w-4 h-4 text-[#04151D]" /> Add Patient
            </button>
          </div>
        </motion.div>

        {/* Auth Error Banner if applicable */}
        {authError && (
          <div className="p-3 bg-amber-500/10 border border-amber-500/30 rounded-xl flex items-center justify-between text-xs text-amber-200">
            <div className="flex items-center gap-2">
              <AlertCircle className="w-4 h-4 text-amber-400 shrink-0" />
              <span>{authError}</span>
            </div>
            <button
              onClick={() => navigate('/login?redirect=/patients')}
              className="font-semibold underline hover:text-amber-100 cursor-pointer text-[#19E6E6]"
            >
              Sign In Now
            </button>
          </div>
        )}

        {/* Controls Row */}
        <motion.div
          initial={{ opacity: 0, y: 6 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.35, delay: 0.05 }}
          className="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-3 glass-panel p-3.5 border border-[rgba(147,231,231,0.2)]"
        >
          {/* Search Input */}
          <div className="flex-1 max-w-md">
            <div className="relative">
              <Search className="w-3.5 h-3.5 text-[#A9C2C4] absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
              <input
                type="text"
                value={search}
                onChange={handleSearchChange}
                placeholder="Search by Patient ID (e.g. PAT-2026-0001), name, or indication..."
                className="w-full text-xs glass-input rounded-xl pl-9 pr-8 py-2 text-[#E7F4F4] placeholder-[#A9C2C4]/60 focus:outline-none"
              />
              {search && (
                <button
                  onClick={handleClearSearch}
                  className="absolute right-2.5 top-1/2 -translate-y-1/2 text-[#A9C2C4] hover:text-[#E7F4F4] p-0.5 cursor-pointer"
                  title="Clear search"
                >
                  <X className="w-3.5 h-3.5" />
                </button>
              )}
            </div>
          </div>

          {/* Page Size Selector */}
          <div className="flex items-center gap-2 text-xs text-[#A9C2C4] font-medium">
            <span>Show:</span>
            <select
              value={pageSize}
              onChange={(e) => {
                setPageSize(Number(e.target.value));
                setPage(1);
              }}
              className="glass-input rounded-lg px-2.5 py-1.5 text-xs text-[#E7F4F4] focus:outline-none cursor-pointer"
            >
              <option value="10" className="bg-[#092629] text-[#E7F4F4]">10 / page</option>
              <option value="20" className="bg-[#092629] text-[#E7F4F4]">20 / page</option>
              <option value="50" className="bg-[#092629] text-[#E7F4F4]">50 / page</option>
              <option value="100" className="bg-[#092629] text-[#E7F4F4]">100 / page</option>
            </select>
          </div>
        </motion.div>

        {/* Table Card */}
        <motion.div
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4, delay: 0.1 }}
          className="glass-panel overflow-hidden border border-[rgba(147,231,231,0.2)]"
        >
          {loading ? (
            <div className="p-16 text-center text-xs text-[#A9C2C4] flex flex-col items-center gap-3">
              <RefreshCw className="w-5 h-5 text-[#19E6E6] animate-spin" />
              <span>Querying verified patient records from database...</span>
            </div>
          ) : patients.length === 0 ? (
            <div className="p-12 text-center">
              <User className="w-10 h-10 text-[#A9C2C4]/40 mx-auto mb-3" />
              <h3 className="text-sm font-semibold text-[#E7F4F4]">No Patient Records Found</h3>
              <p className="text-xs text-[#A9C2C4] mt-1 max-w-md mx-auto">
                {search.trim()
                  ? `No patients matched "${search}". Try searching by Patient ID (e.g. PAT-2026-0001) or a patient name.`
                  : `No patient records found under laboratory "${currentLabName}". Register a new patient record using the button below.`}
              </p>
              {!search.trim() && (
                <button
                  onClick={() => setAddModalOpen(true)}
                  className="mt-4 inline-flex items-center gap-1.5 bg-gradient-to-r from-[#19E6E6] to-[#0E9F9A] text-[#04151D] text-xs font-bold px-4 py-2 rounded-lg shadow-sm cursor-pointer"
                >
                  <Plus className="w-4 h-4 text-[#04151D]" /> Add First Patient
                </button>
              )}
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-[rgba(147,231,231,0.15)] text-[11px] text-[#A9C2C4] font-semibold bg-[#04151D]/60 backdrop-blur-xs">
                    <th className="py-3 px-4 font-semibold w-[20%]">Patient ID</th>
                    <th className="py-3 px-4 font-semibold w-[30%]">Full Name</th>
                    <th className="py-3 px-4 font-semibold w-[18%]">DOB & Age</th>
                    <th className="py-3 px-4 font-semibold w-[12%]">Sex</th>
                    <th className="py-3 px-4 font-semibold w-[10%] text-center">Type</th>
                    <th className="py-3 px-4 font-semibold w-[10%] text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[rgba(147,231,231,0.1)]">
                  {patients.map((item, idx) => (
                    <tr
                      key={item.patient_id}
                      className="hover:bg-[rgba(25,230,230,0.05)] transition-colors group"
                    >
                      <td className="py-3 px-4 font-semibold text-[#19E6E6] font-mono text-[11px] whitespace-nowrap max-sm:whitespace-normal max-sm:break-all">
                        <span className="bg-[#04151D]/90 text-[#19E6E6] px-2 py-0.5 rounded border border-[#19E6E6]/30 whitespace-nowrap max-sm:whitespace-normal max-sm:break-all shadow-[0_0_6px_rgba(25,230,230,0.12)]">
                          {item.patient_id}
                        </span>
                      </td>
                      <td className="py-3 px-4 font-medium text-[#E7F4F4] group-hover:text-white">{item.full_name}</td>
                      <td className="py-3 px-4 text-[#A9C2C4] whitespace-nowrap">
                        {item.dob}{' '}
                        {item.age !== null && item.age !== undefined && (
                          <span className="text-[11px] text-[#A9C2C4]/70">({item.age}y)</span>
                        )}
                      </td>
                      <td className="py-3 px-4 text-[#A9C2C4] font-medium">
                        <span
                          className={`inline-block px-1.5 py-0.5 rounded text-[10px] font-semibold ${
                            item.gender === 'F'
                              ? 'bg-rose-500/15 text-rose-300 border border-rose-500/30'
                              : 'bg-cyan-500/15 text-cyan-300 border border-cyan-500/30'
                          }`}
                        >
                          {item.gender === 'F' ? 'Female' : 'Male'}
                        </span>
                      </td>
                      <td className="py-3 px-4 text-center">
                        {item.is_demo ? (
                          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-medium bg-emerald-500/15 text-emerald-300 border border-emerald-500/30">
                            <Sparkles className="w-2.5 h-2.5" /> Demo
                          </span>
                        ) : (
                          <span className="inline-block px-2 py-0.5 rounded-full text-[10px] font-medium bg-[rgba(16,54,56,0.6)] text-[#A9C2C4] border border-[rgba(147,231,231,0.2)]">
                            Clinical
                          </span>
                        )}
                      </td>
                      <td className="py-3 px-4 text-right whitespace-nowrap">
                        <button
                          onClick={() => setSelectedPatientModal(item)}
                          className="bg-[#04151D]/70 hover:bg-[#19E6E6]/15 border border-[#19E6E6]/30 text-[#19E6E6] hover:text-[#A5F3F3] text-xs font-semibold px-3 py-1 rounded-lg transition-all cursor-pointer shadow-xs"
                        >
                          View Profile
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {/* Pagination Controls */}
          {totalPatients > 0 && (
            <div className="p-3 border-t border-[rgba(147,231,231,0.15)] flex flex-col sm:flex-row items-center justify-between gap-3 text-xs text-[#A9C2C4] bg-[#04151D]/40">
              <div>
                Showing <span className="font-semibold text-[#19E6E6]">{(page - 1) * pageSize + 1}</span> to{' '}
                <span className="font-semibold text-[#19E6E6]">{Math.min(page * pageSize, totalPatients)}</span> of{' '}
                <span className="font-semibold text-[#19E6E6]">{totalPatients}</span> patients
              </div>

              <div className="flex items-center gap-1 sm:mr-48 lg:mr-52">
                <button
                  disabled={page <= 1 || loading}
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                  className="p-1.5 rounded-lg border border-[rgba(147,231,231,0.2)] bg-[#04151D]/60 hover:bg-[#19E6E6]/15 disabled:opacity-30 disabled:cursor-not-allowed cursor-pointer text-[#E7F4F4]"
                  title="Previous page"
                >
                  <ChevronLeft className="w-3.5 h-3.5" />
                </button>

                {getPageNumbers().map((pageNum) => (
                  <button
                    key={pageNum}
                    onClick={() => setPage(pageNum)}
                    className={`min-w-7 h-7 px-2 rounded-lg font-medium text-xs flex items-center justify-center transition-all cursor-pointer ${
                      pageNum === page
                        ? 'bg-gradient-to-r from-[#19E6E6] to-[#0E9F9A] text-[#04151D] font-bold shadow-[0_0_10px_rgba(25,230,230,0.3)]'
                        : 'border border-[rgba(147,231,231,0.2)] bg-[#04151D]/50 hover:bg-[#19E6E6]/10 text-[#E7F4F4]'
                    }`}
                  >
                    {pageNum}
                  </button>
                ))}

                <button
                  disabled={page >= totalPages || loading}
                  onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                  className="p-1.5 rounded-lg border border-[rgba(147,231,231,0.2)] bg-[#04151D]/60 hover:bg-[#19E6E6]/15 disabled:opacity-30 disabled:cursor-not-allowed cursor-pointer text-[#E7F4F4]"
                  title="Next page"
                >
                  <ChevronRight className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>
          )}
        </motion.div>
      </div>

      {/* View Patient Details Modal */}
      <AnimatePresence>
        {selectedPatientModal && (
          <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#04151D]/80 backdrop-blur-md">
            <motion.div
              initial={{ opacity: 0, scale: 0.95, y: 10 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.95, y: 10 }}
              className="glass-panel-elevated max-w-lg w-full p-6 space-y-4 border border-[rgba(147,231,231,0.25)] shadow-2xl"
            >
              <div className="flex items-center justify-between pb-3 border-b border-[rgba(147,231,231,0.15)]">
                <div className="flex items-center gap-2">
                  <h3 className="text-sm font-bold text-[#E7F4F4]">Patient Profile</h3>
                  <span className="font-mono text-xs px-2 py-0.5 rounded bg-[#04151D]/90 text-[#19E6E6] border border-[#19E6E6]/30 font-semibold whitespace-nowrap max-sm:whitespace-normal max-sm:break-all">
                    {selectedPatientModal.patient_id}
                  </span>
                  {selectedPatientModal.is_demo && (
                    <span className="inline-flex items-center gap-0.5 text-[10px] font-medium text-emerald-300 bg-emerald-500/15 px-1.5 py-0.5 rounded border border-emerald-500/30">
                      <Sparkles className="w-2.5 h-2.5" /> Synthetic Demo
                    </span>
                  )}
                </div>
                <button
                  onClick={() => setSelectedPatientModal(null)}
                  className="text-[#A9C2C4] hover:text-[#E7F4F4] p-1 cursor-pointer"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>

              <div className="space-y-2.5 text-xs">
                <div className="flex justify-between py-1 border-b border-[rgba(147,231,231,0.1)]">
                  <span className="text-[#A9C2C4]">Full Name</span>
                  <span className="font-semibold text-[#E7F4F4]">{selectedPatientModal.full_name}</span>
                </div>
                <div className="flex justify-between py-1 border-b border-[rgba(147,231,231,0.1)]">
                  <span className="text-[#A9C2C4]">Date of Birth & Age</span>
                  <span className="text-[#E7F4F4] font-medium">
                    {selectedPatientModal.dob} ({selectedPatientModal.age !== null ? `${selectedPatientModal.age} years` : 'N/A'})
                  </span>
                </div>
                <div className="flex justify-between py-1 border-b border-[rgba(147,231,231,0.1)]">
                  <span className="text-[#A9C2C4]">Biological Sex</span>
                  <span className="text-[#E7F4F4] font-medium">
                    {selectedPatientModal.gender === 'F' ? 'Female' : 'Male'}
                  </span>
                </div>
                <div className="flex justify-between py-1 border-b border-[rgba(147,231,231,0.1)]">
                  <span className="text-[#A9C2C4]">Sample Barcode</span>
                  <span className="text-[#19E6E6] font-mono text-[11px]">{selectedPatientModal.sample_id || 'N/A'}</span>
                </div>
                <div className="flex justify-between py-1 border-b border-[rgba(147,231,231,0.1)]">
                  <span className="text-[#A9C2C4]">Accession Number</span>
                  <span className="text-[#19E6E6] font-mono text-[11px]">{selectedPatientModal.accession_number || 'N/A'}</span>
                </div>
                <div className="flex justify-between py-1 border-b border-[rgba(147,231,231,0.1)]">
                  <span className="text-[#A9C2C4]">Default Specimen VCF</span>
                  <span className="text-[#19E6E6] font-mono text-[11px]">{selectedPatientModal.default_vcf_name || 'N/A'}</span>
                </div>
                <div className="pt-1">
                  <span className="block text-[#A9C2C4] font-medium mb-1">Clinical Indication</span>
                  <p className="bg-[#04151D]/60 p-2.5 rounded-lg border border-[rgba(147,231,231,0.15)] text-[#E7F4F4] leading-relaxed">
                    {selectedPatientModal.clinical_indication}
                  </p>
                </div>
              </div>

              <div className="pt-3 flex justify-end gap-2 border-t border-[rgba(147,231,231,0.15)]">
                <button
                  onClick={() => setSelectedPatientModal(null)}
                  className="px-3.5 py-1.5 border border-[rgba(147,231,231,0.2)] rounded-lg text-xs font-medium text-[#A9C2C4] hover:text-[#E7F4F4] hover:bg-white/5 cursor-pointer"
                >
                  Close
                </button>
                <button
                  onClick={() => {
                    const pid = selectedPatientModal.patient_id;
                    setSelectedPatientModal(null);
                    navigate(`/analysis?patient=${encodeURIComponent(pid)}`);
                  }}
                  className="bg-gradient-to-r from-[#19E6E6] to-[#0E9F9A] text-[#04151D] px-4 py-1.5 rounded-lg text-xs font-bold flex items-center gap-1.5 cursor-pointer shadow-[0_0_12px_rgba(25,230,230,0.25)]"
                >
                  <FileCheck className="w-3.5 h-3.5 text-[#04151D]" /> Start New Analysis
                </button>
              </div>
            </motion.div>
          </div>
        )}
      </AnimatePresence>

      {/* Add Patient Modal */}
      <AnimatePresence>
        {addModalOpen && (
          <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#04151D]/80 backdrop-blur-md">
            <motion.div
              initial={{ opacity: 0, scale: 0.95, y: 10 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.95, y: 10 }}
              className="glass-panel-elevated max-w-md w-full p-6 space-y-4 border border-[rgba(147,231,231,0.25)] shadow-2xl"
            >
              <div className="flex items-center justify-between pb-2 border-b border-[rgba(147,231,231,0.15)]">
                <h3 className="text-sm font-bold text-[#E7F4F4]">Add New Patient</h3>
                <button onClick={() => setAddModalOpen(false)} className="text-[#A9C2C4] hover:text-[#E7F4F4] p-1 cursor-pointer">
                  <X className="w-4 h-4" />
                </button>
              </div>
              <form onSubmit={handleAddPatientSubmit} className="space-y-3 text-xs">
                <div>
                  <label className="block text-[#A9C2C4] font-medium mb-1">
                    Patient ID (Auto-Generated by Backend)
                  </label>
                  <input
                    type="text"
                    readOnly
                    disabled
                    value={nextIdPreview ? `${nextIdPreview} (Auto-assigned)` : 'PAT-YYYY-NNNN (Auto-assigned)'}
                    className="w-full bg-[#04151D]/90 border border-[rgba(147,231,231,0.2)] text-[#19E6E6] font-mono font-semibold rounded-lg px-3 py-1.5 cursor-not-allowed"
                  />
                  <p className="text-[10px] text-[#A9C2C4]/70 mt-1">
                    Standard format: <code className="font-mono text-[#19E6E6]">PAT-YYYY-NNNN</code>. Safe sequential generation handled in backend.
                  </p>
                </div>
                <div>
                  <label className="block text-[#A9C2C4] font-medium mb-1">Full Name *</label>
                  <input
                    type="text"
                    required
                    placeholder="e.g. Maya Sharma"
                    value={newPatient.full_name}
                    onChange={(e) => setNewPatient({ ...newPatient, full_name: e.target.value })}
                    className="w-full glass-input rounded-lg px-3 py-1.5 text-[#E7F4F4] focus:outline-none"
                  />
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <label className="block text-[#A9C2C4] font-medium mb-1">Date of Birth</label>
                    <input
                      type="text"
                      placeholder="e.g. 1994-04-14"
                      value={newPatient.dob}
                      onChange={(e) => setNewPatient({ ...newPatient, dob: e.target.value })}
                      className="w-full glass-input rounded-lg px-3 py-1.5 text-[#E7F4F4] focus:outline-none"
                    />
                  </div>
                  <div>
                    <label className="block text-[#A9C2C4] font-medium mb-1">Sex</label>
                    <select
                      value={newPatient.gender}
                      onChange={(e) => setNewPatient({ ...newPatient, gender: e.target.value })}
                      className="w-full glass-input rounded-lg px-3 py-1.5 text-[#E7F4F4] focus:outline-none cursor-pointer"
                    >
                      <option value="M" className="bg-[#092629] text-[#E7F4F4]">Male (M)</option>
                      <option value="F" className="bg-[#092629] text-[#E7F4F4]">Female (F)</option>
                    </select>
                  </div>
                </div>
                <div>
                  <label className="block text-[#A9C2C4] font-medium mb-1">Key Symptoms</label>
                  <input
                    type="text"
                    placeholder="e.g. Muscle fatigue, elevated CK"
                    value={newPatient.key_symptoms}
                    onChange={(e) => setNewPatient({ ...newPatient, key_symptoms: e.target.value })}
                    className="w-full glass-input rounded-lg px-3 py-1.5 text-[#E7F4F4] focus:outline-none"
                  />
                </div>
                <div>
                  <label className="block text-[#A9C2C4] font-medium mb-1">Test Indication</label>
                  <input
                    type="text"
                    placeholder="e.g. Suspected muscular dystrophy panel"
                    value={newPatient.clinical_indication}
                    onChange={(e) => setNewPatient({ ...newPatient, clinical_indication: e.target.value })}
                    className="w-full glass-input rounded-lg px-3 py-1.5 text-[#E7F4F4] focus:outline-none"
                  />
                </div>
                <div className="pt-2 flex justify-end gap-2">
                  <button
                    type="button"
                    onClick={() => setAddModalOpen(false)}
                    disabled={submitting}
                    className="px-3 py-1.5 border border-[rgba(147,231,231,0.2)] rounded-lg text-xs font-medium text-[#A9C2C4] hover:text-[#E7F4F4] hover:bg-white/5 cursor-pointer"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    disabled={submitting}
                    className="bg-gradient-to-r from-[#19E6E6] to-[#0E9F9A] text-[#04151D] font-bold px-4 py-1.5 rounded-lg text-xs shadow-sm hover:shadow-[0_0_12px_rgba(25,230,230,0.3)] disabled:opacity-50 cursor-pointer"
                  >
                    {submitting ? 'Saving...' : 'Save Patient'}
                  </button>
                </div>
              </form>
            </motion.div>
          </div>
        )}
      </AnimatePresence>
    </AppLayout>
  );
}
