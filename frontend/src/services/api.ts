import axios from "axios";
import type {
  AnalysisResult,
  AnalyticsOverview,
  BatchMatchResponse,
  JobItem,
  ResumeItem,
  SkillAnalyticsResponse,
  TokenResponse,
  TrainingMetricsPayload,
  User,
} from "@/types/api";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "";

export const TOKEN_STORAGE_KEY = "hirematch_access_token";

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 60000,
});

apiClient.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_STORAGE_KEY);
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error?.response?.status === 401) {
      const url = String(error?.config?.url || "");
      if (!url.includes("/auth/login") && !url.includes("/auth/register")) {
        localStorage.removeItem(TOKEN_STORAGE_KEY);
      }
    }
    return Promise.reject(error);
  }
);

export function getErrorMessage(err: unknown, fallback = "Something went wrong."): string {
  if (axios.isAxiosError(err)) {
    const detail = err.response?.data?.detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail) && detail[0]?.msg) return String(detail[0].msg);
    if (err.message) return err.message;
  }
  if (err instanceof Error) return err.message;
  return fallback;
}

export const authApi = {
  register: (payload: { email: string; full_name: string; password: string; target_role: string }) =>
    apiClient.post<TokenResponse>("/api/auth/register", payload).then((r) => r.data),
  login: (payload: { email: string; password: string }) =>
    apiClient.post<TokenResponse>("/api/auth/login", payload).then((r) => r.data),
  me: () => apiClient.get<User>("/api/auth/me").then((r) => r.data),
  updateMe: (payload: Partial<Pick<User, "full_name" | "target_role" | "theme_preference" | "preferred_skills">>) =>
    apiClient.patch<User>("/api/auth/me", payload).then((r) => r.data),
};

export const resumesApi = {
  list: () => apiClient.get<{ items: ResumeItem[]; total: number }>("/api/resumes").then((r) => r.data),
  upload: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return apiClient
      .post<ResumeItem>("/api/resumes/upload", form, {
        headers: { "Content-Type": "multipart/form-data" },
      })
      .then((r) => r.data);
  },
  remove: (id: string) => apiClient.delete(`/api/resumes/${id}`).then((r) => r.data),
};

export const jobsApi = {
  list: () => apiClient.get<{ items: JobItem[]; total: number }>("/api/jobs").then((r) => r.data),
  get: (id: string) => apiClient.get<JobItem>(`/api/jobs/${id}`).then((r) => r.data),
  create: (payload: {
    title: string;
    company: string;
    location: string;
    employment_type: string;
    description: string;
  }) => apiClient.post<JobItem>("/api/jobs", payload).then((r) => r.data),
  remove: (id: string) => apiClient.delete(`/api/jobs/${id}`).then((r) => r.data),
};

export const mlApi = {
  analyze: (payload: {
    resume_id?: string;
    resume_text?: string;
    job_id?: string;
    job_text?: string;
    job_title?: string;
    job_company?: string;
    save_history?: boolean;
  }) => apiClient.post<AnalysisResult>("/api/ml/analyze", payload).then((r) => r.data),
  batchMatch: (payload: {
    resume_id?: string;
    resume_text?: string;
    job_ids?: string[];
  }) => apiClient.post<BatchMatchResponse>("/api/ml/batch-match", payload).then((r) => r.data),
  extractSkills: (payload: { text: string; mode: "resume" | "job" }) =>
    apiClient.post("/api/ml/extract-skills", payload).then((r) => r.data),
  modelInfo: () => apiClient.get("/api/ml/model-info").then((r) => r.data),
};

export const analyticsApi = {
  overview: () => apiClient.get<AnalyticsOverview>("/api/analytics/overview").then((r) => r.data),
  history: (limit = 50) =>
    apiClient.get<{ items: AnalysisResult[]; total: number }>(`/api/analytics/history?limit=${limit}`).then((r) => r.data),
  historyDetail: (id: string) => apiClient.get<AnalysisResult>(`/api/analytics/history/${id}`).then((r) => r.data),
  deleteHistory: (id: string) => apiClient.delete(`/api/analytics/history/${id}`).then((r) => r.data),
  skills: () => apiClient.get<SkillAnalyticsResponse>("/api/analytics/skills").then((r) => r.data),
  trainingMetrics: () => apiClient.get<TrainingMetricsPayload>("/api/analytics/training-metrics").then((r) => r.data),
};

export const reportsApi = {
  downloadPdf: async (analysisId: string, filename = `hirematch-report-${analysisId.slice(0, 8)}.pdf`) => {
    const resp = await apiClient.get(`/api/reports/${analysisId}/pdf`, { responseType: "blob" });
    const url = window.URL.createObjectURL(new Blob([resp.data], { type: "application/pdf" }));
    const link = document.createElement("a");
    link.href = url;
    link.setAttribute("download", filename);
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.URL.revokeObjectURL(url);
  },
};
