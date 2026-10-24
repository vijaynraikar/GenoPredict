import axios from 'axios';

const API_BASE_URL =
  import.meta.env.VITE_API_URL?.replace(/\/$/, '') ||
  '/api';

const client = axios.create({
  baseURL: API_BASE_URL,
  timeout: 60000,
  withCredentials: true,
  headers: {
    'Content-Type': 'application/json',
    Accept: 'application/json',
  },
});

export function getAuthToken() {
  return sessionStorage.getItem('genomeai_token') || localStorage.getItem('genomeai_token');
}

export function setAuthToken(token) {
  if (token) {
    sessionStorage.setItem('genomeai_token', token);
    localStorage.setItem('genomeai_token', token);
  } else {
    sessionStorage.removeItem('genomeai_token');
    localStorage.removeItem('genomeai_token');
  }
}

client.interceptors.request.use((config) => {
  const token = getAuthToken();
  if (token) {
    if (config.headers && typeof config.headers.set === 'function') {
      config.headers.set('Authorization', `Bearer ${token}`);
    } else {
      config.headers.Authorization = `Bearer ${token}`;
    }
  }
  return config;
});


client.interceptors.response.use(
  (response) => response,
  async (error) => {
    if (error.response?.data instanceof Blob) {
      try {
        const text = await error.response.data.text();
        error.response.data = JSON.parse(text);
      } catch (parseErr) {
        // Not JSON blob, leave as is
      }
    }

    if (error.response?.status === 401) {
      const detailMsg = error.response?.data?.detail?.message;
      if (typeof detailMsg === 'string' && (detailMsg.includes('Invalid or expired') || detailMsg.includes('no longer exists'))) {
        localStorage.removeItem('genomeai_token');
      }
    }

    if (error.response?.data) {
      return Promise.reject(error);
    }

    if (error.code === 'ECONNABORTED') {
      return Promise.reject({
        response: {
          data: {
            detail: {
              message: 'Request timed out. Please try again.',
            },
          },
        },
      });
    }

    if (!error.response) {
      return Promise.reject({
        response: {
          data: {
            detail: {
              message:
                'Unable to connect to the GenomeAI server. Please ensure the backend is running.',
            },
          },
        },
      });
    }

    return Promise.reject(error);
  }
);

// ============================================================
// Health
// ============================================================

export async function fetchHealth() {
  const { data } = await client.get('/health');
  return data;
}

// ============================================================
// Prediction
// ============================================================

export async function predictSequence(sequence, { model = 'cnn', explain = false } = {}) {
  const cleanedSequence = String(sequence)
    .replace(/\s+/g, '')
    .toUpperCase();

  const { data } = await client.post(`/predict?model=${model}&explain=${explain}`, {
    sequence: cleanedSequence,
  });

  return data;
}

export async function predictSequenceExtended(sequence, { model = 'cnn', patientId, sampleId, fileName } = {}) {
  const cleanedSequence = String(sequence)
    .replace(/\s+/g, '')
    .toUpperCase();

  const payload = { sequence: cleanedSequence };
  if (patientId) payload.patient_id = patientId;
  if (sampleId) payload.sample_id = sampleId;
  if (fileName) payload.sequence_filename = fileName;

  const { data } = await client.post(`/predict/extended?model=${model}`, {
    ...payload,
  });

  return data;
}

export async function fetchShapAttribution(sequence, { model = 'cnn', analysisId = '', signal } = {}) {
  const cleanedSequence = String(sequence).replace(/\s+/g, '').toUpperCase();
  const payload = { sequence: cleanedSequence, model };
  if (analysisId) payload.analysis_id = analysisId;
  const { data } = await client.post('/predict/explain', payload, { signal, timeout: 180000 });
  return data;
}

export async function runBlastSearch(sequence) {
  const cleanedSequence = String(sequence)
    .replace(/\s+/g, '')
    .toUpperCase();

  const { data } = await client.post('/predict/blast', {
    sequence: cleanedSequence,
  });

  return data;
}

// ============================================================
// Report
// ============================================================

export async function downloadPredictionReport(sequence, { model = 'cnn', patientId = '', analysisId = '' } = {}) {
  const cleanedSequence = String(sequence)
    .replace(/\s+/g, '')
    .toUpperCase();

  const params = new URLSearchParams({ model });
  if (patientId) params.set('patient_id', patientId);
  if (analysisId) params.set('analysis_id', analysisId);

  const { data } = await client.post(
    `/predict/report?${params.toString()}`,
    { sequence: cleanedSequence },
    { responseType: 'blob' }
  );

  return data;
}

// ============================================================
// Benchmark
// ============================================================

export async function fetchBenchmark(model = 'all') {
  const { data } = await client.get(`/benchmark?model=${model}`);
  return data;
}

export async function refreshBenchmark() {
  const { data } = await client.post('/benchmark/refresh');
  return data;
}

// ============================================================
// Analytics
// ============================================================

export async function fetchAnalytics() {
  const { data } = await client.get('/analytics');
  return data;
}

// ============================================================
// History
// ============================================================

export async function fetchHistory({
  limit = 50,
  offset = 0,
  search,
  model,
  disease,
} = {}) {
  const params = new URLSearchParams({ limit, offset });
  if (search) params.set('search', search);
  if (model) params.set('model', model);
  if (disease) params.set('disease', disease);

  const endpoint = `/history?${params.toString()}`;

  const response = await client.get(endpoint);
  const data = response.data || {};
  const recordsList = data.records || data.items || [];

  return {
    success: data.success ?? true,
    total: data.total ?? recordsList.length,
    offset: data.offset ?? offset,
    limit: data.limit ?? limit,
    records: recordsList,
    items: recordsList,
    db_path: data.db_path || '',
  };

}

export async function deleteHistoryRecord(id) {
  const { data } = await client.delete(`/history/${id}`);
  return data;
}

export async function clearAllHistory() {
  const { data } = await client.delete('/history');
  return data;
}

// ============================================================
// Admin
// ============================================================

export async function fetchAdminStats() {
  const { data } = await client.get('/admin/stats');
  return data;
}

// ============================================================
// Auth & LIS Management API
// ============================================================

export async function loginUser(usernameOrEmail, password) {
  const payload = {
    username_or_email: usernameOrEmail,
    email: usernameOrEmail,
    password,
  };
  const { data } = await client.post('/auth/login', payload);
  if (data?.access_token) {
    setAuthToken(data.access_token);
  }
  return data;
}

export async function registerLaboratory(registerData) {
  const { data } = await client.post('/auth/register-lab', registerData);
  if (data?.access_token) {
    setAuthToken(data.access_token);
  }
  return data;
}

export async function fetchCurrentUser() {
  const { data } = await client.get('/auth/me');
  return data;
}

export async function changePassword(oldPassword, newPassword) {
  const { data } = await client.post('/auth/change-password', {
    old_password: oldPassword,
    new_password: newPassword,
  });
  return data;
}

export async function fetchLabUsers() {
  const { data } = await client.get('/lis/users');
  return data;
}

export async function fetchLaboratoryUsers() {
  return fetchLabUsers();
}

export async function createLabUser(userData) {
  const { data } = await client.post('/lis/users', userData);
  return data;
}

export async function createLaboratoryUser(userData) {
  return createLabUser(userData);
}

export async function deleteLabUser(userId) {
  const { data } = await client.delete(`/lis/users/${userId}`);
  return data;
}

export async function removeLaboratoryUser(userId) {
  return deleteLabUser(userId);
}

export async function fetchLabDetails() {
  const { data } = await client.get('/lis/lab');
  return data;
}

export async function fetchModelMetrics() {
  const { data } = await client.get('/model/metrics');
  return data;
}

// ============================================================
// AI Chat Assistant
// ============================================================

export async function sendChatMessage(message, {
  conversationHistory = [],
  analysisId = null,
  sampleId = null,
  caseId = null,
  forceSearch = false,
} = {}) {
  const { data } = await client.post(
    '/chat/query',
    {
      message,
      conversation_history: conversationHistory,
      analysis_id: analysisId,
      sample_id: sampleId,
      case_id: caseId,
      force_search: forceSearch,
    },
    // The backend may make two bounded Gemini model attempts (10s each).
    { timeout: 30000 }
  );
  return data;
}

// ============================================================
// Genomic Variant Workspace (VCF Ingestion & Validation)
// ============================================================

export async function uploadAndValidateVcf(file, { checkReference = true } = {}) {
  const formData = new FormData();
  formData.append('file', file);
  formData.append('check_reference', String(checkReference));

  const { data } = await client.post('/variants/validate', formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  });
  return data;
}

export async function fetchDemoVcf(filename = null) {
  const url = filename ? `/variants/demo?filename=${encodeURIComponent(filename)}` : '/variants/demo';
  const { data } = await client.get(url);
  return data;
}

export async function annotateVariants(variants, { assembly = 'GRCh38' } = {}) {
  const { data } = await client.post('/variants/annotate', {
    assembly,
    variants,
  });
  return data;
}

export async function analyzeVariantCnn(variants) {
  const { data } = await client.post('/variants/cnn-analyze', {
    variants,
  });
  return data;
}


// ============================================================
// Patient Database & Case Management APIs
// ============================================================

export async function fetchPatients({ page = 1, limit = 20, search = '', indication = '' } = {}) {
  const params = new URLSearchParams();
  if (page) params.set('page', String(page));
  if (limit) params.set('limit', String(limit));
  if (search) params.set('search', search);
  if (indication) params.set('indication', indication);

  const { data } = await client.get(`/patients?${params.toString()}`);
  return data;
}

export async function fetchPatientById(patientId) {
  const { data } = await client.get(`/patients/${encodeURIComponent(patientId)}`);
  return data;
}

export async function fetchNextPatientIdPreview() {
  const { data } = await client.get('/patients/next-id');
  return data;
}

export async function createPatientRecord(patientData) {
  const { data } = await client.post('/patients', patientData);
  return data;
}

export async function fetchDatabaseInspection() {
  const { data } = await client.get('/cases/inspection');
  return data;
}

export async function saveVcfCase(caseData) {
  const { data } = await client.post('/cases', caseData);
  return data;
}

export async function fetchCases({ page = 1, limit = 20, patientId = null, status = null, search = '' } = {}) {
  const params = new URLSearchParams();
  if (page) params.set('page', String(page));
  if (limit) params.set('limit', String(limit));
  if (patientId) params.set('patient_id', patientId);
  if (status) params.set('status', status);
  if (search) params.set('search', search);

  const { data } = await client.get(`/cases?${params.toString()}`);
  return data;
}

export async function fetchCasesStats() {
  const { data } = await client.get('/cases/stats');
  return data;
}

export async function fetchDashboardOverview() {
  try {
    const { data } = await client.get('/cases/dashboard-overview');
    if (data?.success) return data;
  } catch {
    // Fall back to endpoints available in older running backend instances.
  }

  const [casesResult, metricsResult, historyResult] = await Promise.allSettled([
    fetchCasesStats(),
    fetchModelMetrics(),
    fetchHistory({ limit: 1, model: 'CNN' }),
  ]);
  const cases = casesResult.status === 'fulfilled' ? casesResult.value : null;
  if (!cases?.success) return { success: false };

  const classes = Array.isArray(cases.model_info?.classes)
    ? cases.model_info.classes.map((entry) => {
        const match = String(entry).match(/^\s*(\d+)\s*:\s*(.+)$/);
        return match ? { index: Number(match[1]), name: match[2].trim() } : null;
      }).filter(Boolean)
    : [];
  const metrics = metricsResult.status === 'fulfilled' && metricsResult.value?.available
    ? { ...metricsResult.value, source: 'trained_models/model_metrics.json' }
    : {};
  const history = historyResult.status === 'fulfilled' && historyResult.value?.success
    ? historyResult.value
    : null;

  return {
    success: true,
    class_mapping: classes,
    model_metrics: metrics,
    patient_records: Number.isFinite(Number(cases.total_patients)) ? Number(cases.total_patients) : null,
    completed_cnn_predictions: history ? Number(history.total) : null,
    recent_activity: Array.isArray(cases.recent_activity) ? cases.recent_activity : [],
  };
}

export async function fetchCaseById(caseId) {
  const { data } = await client.get(`/cases/${encodeURIComponent(caseId)}`);
  return data;
}

export async function fetchCaseVcf(caseId) {
  const response = await client.get(`/cases/${encodeURIComponent(caseId)}/vcf`, {
    responseType: 'text',
  });
  return response.data;
}

export async function fetchActivityLogs({
  page = 1,
  limit = 20,
  search = '',
  actionType = '',
  status = '',
  patientId = '',
  caseId = '',
  userId = null,
  startDate = '',
  endDate = '',
  includeSynthetic = false,
  sourceType = '',
  loginOnly = false,
} = {}) {
  const params = new URLSearchParams();
  if (page) params.set('page', String(page));
  if (limit) params.set('limit', String(limit));
  if (search) params.set('search', search);
  if (actionType) params.set('action_type', actionType);
  if (status) params.set('status', status);
  if (patientId) params.set('patient_id', patientId);
  if (caseId) params.set('case_id', caseId);
  if (userId) params.set('user_id', String(userId));
  if (startDate) params.set('start_date', startDate);
  if (endDate) params.set('end_date', endDate);
  if (includeSynthetic) params.set('include_synthetic', 'true');
  if (sourceType) params.set('source_type', sourceType);
  if (loginOnly) params.set('login_only', 'true');

  const { data } = await client.get(`/activity-logs?${params.toString()}`);
  return data;
}

export async function fetchActivityFilters() {
  const { data } = await client.get('/activity-logs/filters');
  return data;
}

export async function recordClientActivity(payload) {
  const { data } = await client.post('/activity-logs/record', payload);
  return data;
}

export async function updatePatient(patientId, payload) {
  const { data } = await client.put(`/patients/${encodeURIComponent(patientId)}`, payload);
  return data;
}

export async function reviewCase(caseId, payload) {
  const { data } = await client.patch(`/cases/${encodeURIComponent(caseId)}/review`, payload);
  return data;
}

export async function logoutUser() {
  try {
    await client.post('/auth/logout');
  } catch (err) {
    // Ignore network or token expiration during logout
  } finally {
    setAuthToken(null);
  }
}

export function isAuthenticated() {
  return Boolean(getAuthToken());
}

export default client;
