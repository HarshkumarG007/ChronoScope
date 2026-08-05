/** Typed API client layer for the Chronoscope API gateway. */

import axios from 'axios';

export const apiClient = axios.create({
  baseURL: '/api',
  headers: { 'Content-Type': 'application/json' },
});

// Inject JWT token from localStorage on every request
apiClient.interceptors.request.use((config) => {
  const token = localStorage.getItem('access_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// Redirect to login on 401
apiClient.interceptors.response.use(
  (r) => r,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem('access_token');
      window.location.href = '/login';
    }
    return Promise.reject(error);
  },
);

// ── Auth ─────────────────────────────────────────────────────────────────────

export interface LoginResponse {
  access_token: string;
  token_type: string;
}

export async function login(username: string, password: string): Promise<LoginResponse> {
  const form = new URLSearchParams({ username, password });
  const { data } = await apiClient.post<LoginResponse>('/auth/token', form.toString(), {
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
  });
  return data;
}

// ── Cases ─────────────────────────────────────────────────────────────────────

export interface Case {
  id: string;
  title: string;
  description: string | null;
  status: 'PENDING' | 'PROCESSING' | 'COMPLETE' | 'CONTESTED' | 'ERROR';
  created_at: string;
  team_id: string | null;
}

export interface CaseList {
  items: Case[];
  total: number;
  page: number;
  page_size: number;
}

export async function listCases(page = 1, pageSize = 20): Promise<CaseList> {
  const { data } = await apiClient.get<CaseList>('/cases', {
    params: { page, page_size: pageSize },
  });
  return data;
}

export async function getCase(id: string): Promise<Case> {
  const { data } = await apiClient.get<Case>(`/cases/${id}`);
  return data;
}

export async function createCase(payload: {
  title: string;
  description?: string;
  team_id?: string;
}): Promise<Case> {
  const { data } = await apiClient.post<Case>('/cases', payload);
  return data;
}

// ── Ingestion ─────────────────────────────────────────────────────────────────

export interface IngestResponse {
  artifact_id: string;
  sha256: string;
  dedup_hit: boolean;
}

export async function ingestFile(caseId: string, file: File): Promise<IngestResponse> {
  const form = new FormData();
  form.append('file', file);
  form.append('case_id', caseId);
  const { data } = await apiClient.post<IngestResponse>('/ingest', form, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
  return data;
}

// ── Orchestration ─────────────────────────────────────────────────────────────

export async function runCase(caseId: string): Promise<{ accepted: boolean }> {
  const { data } = await apiClient.post(`/cases/${caseId}/run`);
  return data;
}

// ── Graph ─────────────────────────────────────────────────────────────────────

export interface Claim {
  id: string;
  subject: string;
  predicate: string;
  object: string;
  asserted_time: string;
  valid_from: string;
  valid_to: string | null;
  source: string;
  confidence: number;
  ingested_at: string;
}

export async function queryClaimsAsOf(asOf: string, entityId?: string): Promise<Claim[]> {
  const { data } = await apiClient.post<Claim[]>('/graph/claims/as-of', {
    as_of: asOf,
    entity_id: entityId,
    limit: 100,
  });
  return data;
}

// ── Audit Log ─────────────────────────────────────────────────────────────────

export interface AuditEntry {
  id: string;
  actor_id: string;
  action: string;
  resource: string;
  timestamp: string;
  request_hash: string;
}

export interface AuditList {
  items: AuditEntry[];
  total: number;
  page: number;
  page_size: number;
}

export async function listAuditLog(page = 1, pageSize = 50): Promise<AuditList> {
  const { data } = await apiClient.get<AuditList>('/audit', { params: { page, page_size: pageSize } });
  return data;
}
