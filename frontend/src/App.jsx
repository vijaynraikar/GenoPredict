import React from 'react';
import { Navigate, Route, Routes } from 'react-router-dom';
import ErrorBoundary from './components/common/ErrorBoundary';

import PredictPage from './pages/PredictPage';
import ClinicalReportPage from './pages/ClinicalReportPage';
import HistoryPage from './pages/HistoryPage';
import AdminDashboard from './pages/AdminDashboard';
import ApiDocs from './pages/ApiDocs';
import LoginPage from './pages/LoginPage';
import RegisterLabPage from './pages/RegisterLabPage';
import LabUsersPage from './pages/LabUsersPage';
import LabManagementPage from './pages/LabManagementPage';
import AnalysisResultPage from './pages/AnalysisResultPage';
import ChatAssistantPage from './pages/ChatAssistantPage';
import VariantWorkspacePage from './pages/VariantWorkspacePage';
import ChatWidget from './components/Chat/ChatWidget';

export default function App() {
  return (
    <ErrorBoundary>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register-lab" element={<RegisterLabPage />} />
        <Route path="/" element={<AdminDashboard />} />
        <Route path="/variants" element={<VariantWorkspacePage />} />
        <Route path="/analysis" element={<PredictPage />} />
        <Route path="/analysis-result" element={<AnalysisResultPage />} />
        <Route path="/predict" element={<PredictPage />} />
        <Route path="/chat" element={<ChatAssistantPage />} />
        <Route path="/history" element={<HistoryPage />} />
        <Route path="/reports" element={<ClinicalReportPage />} />
        <Route path="/clinical-report" element={<ClinicalReportPage />} />
        <Route path="/users" element={<LabUsersPage />} />
        <Route path="/lab-management" element={<LabManagementPage />} />
        <Route path="/about" element={<ApiDocs />} />
        <Route path="/api-docs" element={<ApiDocs />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>

      <ChatWidget />
    </ErrorBoundary>
  );
}
