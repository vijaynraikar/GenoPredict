import React from 'react';
import { Navigate, Route, Routes, useLocation } from 'react-router-dom';
import ErrorBoundary from './components/common/ErrorBoundary';
import { useAuth } from './context/AuthContext';

import AdminDashboard from './pages/AdminDashboard';
import NewAnalysisPage from './pages/NewAnalysisPage';
import VcfCaseReportPage from './pages/VcfCaseReportPage';
import CaseHistoryPage from './pages/CaseHistoryPage';
import PatientDatabasePage from './pages/PatientDatabasePage';
import PredictPage from './pages/PredictPage';
import ClinicalReportPage from './pages/ClinicalReportPage';
import HistoryPage from './pages/HistoryPage';
import ApiDocs from './pages/ApiDocs';
import LoginPage from './pages/LoginPage';
import RegisterLabPage from './pages/RegisterLabPage';
import LabUsersPage from './pages/LabUsersPage';
import LabManagementPage from './pages/LabManagementPage';
import AnalysisResultPage from './pages/AnalysisResultPage';
import ActivityHistoryPage from './pages/ActivityHistoryPage';
import SupportingEvidencePage from './pages/SupportingEvidencePage';

function ProtectedRoute({ children }) {
  const { isAuthenticated, loading } = useAuth();
  const location = useLocation();

  if (loading) {
    return (
      <div className="min-h-screen bg-[#F5F5F4] flex items-center justify-center text-teal-800">
        <div className="glass-panel p-6 rounded-2xl flex flex-col items-center gap-3 border border-slate-200/80 shadow-md">
          <div className="w-8 h-8 border-2 border-teal-200 border-t-teal-700 rounded-full animate-spin" />
          <span className="text-xs text-slate-700 font-medium tracking-wide">Validating LIS Session...</span>
        </div>
      </div>
    );
  }

  if (!isAuthenticated) {
    const redirectUrl = location.pathname + location.search;
    return <Navigate to={`/login?redirect=${encodeURIComponent(redirectUrl)}`} replace />;
  }

  return children;
}

export default function App() {
  return (
    <ErrorBoundary>
      <Routes>
        {/* Public Routes */}
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register-lab" element={<RegisterLabPage />} />
        <Route path="/about" element={<ApiDocs />} />
        <Route path="/api-docs" element={<ApiDocs />} />

        {/* Protected Core Screens */}
        <Route
          path="/"
          element={
            <ProtectedRoute>
              <AdminDashboard />
            </ProtectedRoute>
          }
        />
        <Route
          path="/analysis"
          element={
            <ProtectedRoute>
              <PredictPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/variants"
          element={
            <ProtectedRoute>
              <NewAnalysisPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/report/:caseId"
          element={
            <ProtectedRoute>
              <VcfCaseReportPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/cases"
          element={
            <ProtectedRoute>
              <CaseHistoryPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/patients"
          element={
            <ProtectedRoute>
              <PatientDatabasePage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/activity"
          element={
            <ProtectedRoute>
              <ActivityHistoryPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/activity-logs"
          element={
            <ProtectedRoute>
              <ActivityHistoryPage />
            </ProtectedRoute>
          }
        />

        {/* Protected Secondary & Preserved Legacy Routes */}
        <Route
          path="/predict"
          element={
            <ProtectedRoute>
              <PredictPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/history"
          element={
            <ProtectedRoute>
              <HistoryPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/reports"
          element={
            <ProtectedRoute>
              <ClinicalReportPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/clinical-report"
          element={
            <ProtectedRoute>
              <ClinicalReportPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/analysis-result"
          element={
            <ProtectedRoute>
              <AnalysisResultPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/evidence"
          element={
            <ProtectedRoute>
              <SupportingEvidencePage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/users"
          element={
            <ProtectedRoute>
              <LabUsersPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/lab-management"
          element={
            <ProtectedRoute>
              <LabManagementPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/settings"
          element={
            <ProtectedRoute>
              <LabManagementPage />
            </ProtectedRoute>
          }
        />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </ErrorBoundary>
  );
}
