import axios from 'axios';

// When running under Vite dev server or served from backend, '/api' seamlessly proxies or matches origin
const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || (
  typeof window !== 'undefined' && (window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1')
    ? '/api'
    : 'http://127.0.0.1:8000/api'
);

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 180000,
  headers: {
    'Content-Type': 'application/json',
  },
});

export const getApiErrorMessage = (err, fallback = 'Failed to communicate with backend API.') => {
  return err?.response?.data?.detail || err?.message || fallback;
};

export const getHealth = async () => {
  const res = await apiClient.get('/health');
  return res.data;
};

export const getProjects = async () => {
  const res = await apiClient.get('/projects');
  return res.data;
};

export const registerProject = async (payload) => {
  const res = await apiClient.post('/projects', payload);
  return res.data;
};

export const deleteProject = async (projectId) => {
  const res = await apiClient.delete(`/projects/${projectId}`);
  return res.data;
};

export const getProjectTree = async (projectId) => {
  const res = await apiClient.get(`/projects/${projectId}/tree`);
  return res.data;
};

export const getProjectFile = async (projectId, filePath) => {
  const res = await apiClient.get(`/projects/${projectId}/file`, {
    params: { path: filePath },
  });
  return res.data;
};

export const scanProjectErrors = async (projectId) => {
  const res = await apiClient.post(`/projects/${projectId}/scan`);
  return res.data;
};

export const getIssues = async () => {
  const res = await apiClient.get('/issues');
  return res.data;
};

export const getIssue = async (issueId) => {
  const res = await apiClient.get(`/issues/${issueId}`);
  return res.data;
};

export const getDebugSessions = async () => {
  const res = await apiClient.get('/debug/sessions');
  return res.data;
};

export const getDebugSession = async (sessionId) => {
  const res = await apiClient.get(`/debug/sessions/${sessionId}`);
  return res.data;
};

export const getDebugSessionAttempts = async (sessionId) => {
  const res = await apiClient.get(`/debug/sessions/${sessionId}/attempts`);
  return res.data;
};

export const createDebugSession = async (issueId) => {
  const res = await apiClient.post('/debug/sessions', { issue_id: issueId });
  return res.data;
};

export const startDebugSession = async (sessionId) => {
  const res = await apiClient.post(`/debug/sessions/${sessionId}/start`);
  return res.data;
};

export const applyPatch = async (sessionId) => {
  const res = await apiClient.post(`/debug/sessions/${sessionId}/apply-patch`);
  return res.data;
};

export const runTests = async (sessionId) => {
  const res = await apiClient.post(`/debug/sessions/${sessionId}/run-tests`);
  return res.data;
};

export const resetDebugSession = async (sessionId) => {
  const res = await apiClient.post(`/debug/sessions/${sessionId}/reset`);
  return res.data;
};

export const getSessionAttempts = async (sessionId) => {
  const res = await apiClient.get(`/debug/sessions/${sessionId}/attempts`);
  return res.data;
};

