import { apiClient } from "@/services/api";
import type {
  ApplicationItem,
  ApplicationListResponse,
  ApplicationStatus,
  BulkJobStatus,
  EmailDraft,
  EmailProviderSettings,
  EmailVariationKey,
  EmailVariations,
  JobAnalysisDetail,
  JobMetadataExtract,
  MasterProfile,
  OutreachMessages,
  PagePreference,
  ResumeComparisonMetrics,
  ResumeSectionKey,
  ResumeTemplateId,
  RoleArchetype,
  TailoredResume,
  TailoredResumeContent,
} from "@/types/studio";

function triggerBlobDownload(data: BlobPart, mimeType: string, filename: string) {
  const url = window.URL.createObjectURL(new Blob([data], { type: mimeType }));
  const link = document.createElement("a");
  link.href = url;
  link.setAttribute("download", filename);
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(url);
}

export const profileApi = {
  get: () => apiClient.get<MasterProfile>("/api/profile").then((r) => r.data),
  upload: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return apiClient
      .post<MasterProfile>("/api/profile/upload", form, {
        headers: { "Content-Type": "multipart/form-data" },
      })
      .then((r) => r.data);
  },
  update: (payload: Partial<MasterProfile>) =>
    apiClient.put<MasterProfile>("/api/profile", payload).then((r) => r.data),
};

export const studioJobsApi = {
  extractMetadata: (job_description: string) =>
    apiClient.post<JobMetadataExtract>("/api/jobs/extract-metadata", { job_description }).then((r) => r.data),
  analyze: (payload: {
    company_name: string;
    job_role: string;
    job_description: string;
    hr_name?: string;
    hr_email?: string;
    job_location?: string;
    external_job_id?: string;
    job_application_url?: string;
    experience_required?: string;
    employment_type?: string;
    work_mode?: string;
    additional_instructions?: string;
    save_job?: boolean;
  }) => apiClient.post<JobAnalysisDetail>("/api/jobs/analyze", payload).then((r) => r.data),
  listAnalyses: () =>
    apiClient.get<{ items: JobAnalysisDetail[]; total: number }>("/api/jobs/analyses").then((r) => r.data),
};

export const tailoredResumesApi = {
  generate: (payload: {
    job_analysis_id?: string;
    company_name?: string;
    job_role?: string;
    job_description?: string;
    hr_name?: string;
    hr_email?: string;
    job_location?: string;
    external_job_id?: string;
    job_application_url?: string;
    experience_required?: string;
    employment_type?: string;
    additional_instructions?: string;
    template_id?: ResumeTemplateId;
    page_preference?: PagePreference;
    section_order?: ResumeSectionKey[];
    role_category?: RoleArchetype;
  }) => apiClient.post<TailoredResume>("/api/resumes/generate", payload).then((r) => r.data),
  regenerateSection: (payload: {
    tailored_resume_id: string;
    section: ResumeSectionKey;
    instruction?: string;
  }) => apiClient.post<TailoredResume>("/api/resumes/regenerate-section", payload).then((r) => r.data),
  list: () => apiClient.get<{ items: TailoredResume[]; total: number }>("/api/resumes/tailored").then((r) => r.data),
  get: (id: string) => apiClient.get<TailoredResume>(`/api/resumes/${id}`).then((r) => r.data),
  update: (
    id: string,
    payload: {
      template_id?: ResumeTemplateId;
      page_preference?: PagePreference;
      section_order?: ResumeSectionKey[];
      content?: TailoredResumeContent;
    }
  ) => apiClient.put<TailoredResume>(`/api/resumes/${id}`, payload).then((r) => r.data),
  remove: (id: string) => apiClient.delete(`/api/resumes/tailored/${id}`).then((r) => r.data),
  compare: (id: string, refresh = false) =>
    apiClient.get<ResumeComparisonMetrics>(`/api/resumes/${id}/compare?refresh=${refresh}`).then((r) => r.data),
  downloadPdf: async (id: string, filename = "Tailored_Resume.pdf") => {
    const resp = await apiClient.get(`/api/resumes/${id}/pdf`, { responseType: "blob" });
    triggerBlobDownload(resp.data, "application/pdf", filename.endsWith(".pdf") ? filename : `${filename}.pdf`);
  },
  downloadDocx: async (id: string, filename = "Tailored_Resume.docx") => {
    const resp = await apiClient.get(`/api/resumes/${id}/docx`, { responseType: "blob" });
    triggerBlobDownload(
      resp.data,
      "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
      filename.endsWith(".docx") ? filename : `${filename}.docx`
    );
  },
};

export const emailsApi = {
  list: () => apiClient.get<{ items: EmailDraft[]; total: number }>("/api/emails").then((r) => r.data),
  get: (id: string) => apiClient.get<EmailDraft>(`/api/emails/${id}`).then((r) => r.data),
  generate: (payload: {
    tailored_resume_id: string;
    hr_name?: string;
    hr_email?: string;
    additional_instructions?: string;
    preferred_variation?: EmailVariationKey;
  }) => apiClient.post<EmailDraft>("/api/emails/generate", payload).then((r) => r.data),
  regenerate: (id: string, payload: { variation?: EmailVariationKey; instruction?: string }) =>
    apiClient.post<EmailDraft>(`/api/emails/${id}/regenerate`, payload).then((r) => r.data),
  update: (
    id: string,
    payload: {
      hr_name?: string;
      hr_email?: string;
      selected_subject?: string;
      selected_variation?: EmailVariationKey;
      email_body?: string;
      variations?: EmailVariations;
      outreach_messages?: OutreachMessages;
    }
  ) => apiClient.put<EmailDraft>(`/api/emails/${id}`, payload).then((r) => r.data),
  approveAndSend: (
    id: string,
    payload: {
      approved: boolean;
      recipient_email?: string;
      subject?: string;
      body?: string;
      confirm_resume_id?: string;
      attachment_format?: "pdf" | "docx";
      allow_duplicate?: boolean;
      idempotency_key?: string;
    }
  ) => apiClient.post<EmailDraft>(`/api/emails/${id}/approve-and-send`, payload).then((r) => r.data),
  getSettings: () => apiClient.get<EmailProviderSettings>("/api/emails/settings/provider").then((r) => r.data),
  updateSettings: (payload: {
    provider: "smtp" | "gmail_oauth";
    smtp_host?: string;
    smtp_port?: number;
    smtp_username?: string;
    smtp_password?: string;
    smtp_use_tls?: boolean;
    smtp_use_ssl?: boolean;
    from_email?: string;
    from_name?: string;
    gmail_sender_email?: string;
    gmail_refresh_token?: string;
  }) => apiClient.put<EmailProviderSettings>("/api/emails/settings/provider", payload).then((r) => r.data),
};

export const applicationsApi = {
  list: (params?: {
    search?: string;
    application_status?: string;
    email_status?: string;
    employment_type?: string;
    sort_by?: "created_at" | "match_score" | "company_name" | "follow_up_date";
    sort_dir?: "asc" | "desc";
    page?: number;
    page_size?: number;
  }) => apiClient.get<ApplicationListResponse>("/api/applications", { params }).then((r) => r.data),
  update: (
    id: string,
    payload: {
      hr_name?: string;
      hr_email?: string;
      application_status?: ApplicationStatus;
      follow_up_date?: string | null;
      notes?: string;
    }
  ) => apiClient.patch<ApplicationItem>(`/api/applications/${id}`, payload).then((r) => r.data),
  remove: (id: string) => apiClient.delete(`/api/applications/${id}`).then((r) => r.data),
};

export const bulkApi = {
  process: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return apiClient
      .post<BulkJobStatus>("/api/bulk/process", form, {
        headers: { "Content-Type": "multipart/form-data" },
      })
      .then((r) => r.data);
  },
  list: () => apiClient.get<BulkJobStatus[]>("/api/bulk").then((r) => r.data),
  status: (id: string) => apiClient.get<BulkJobStatus>(`/api/bulk/${id}/status`).then((r) => r.data),
  downloadZip: async (id: string) => {
    const resp = await apiClient.get(`/api/bulk/${id}/download`, { responseType: "blob" });
    triggerBlobDownload(resp.data, "application/zip", `HireMatch_Bulk_Resumes_${id.slice(0, 8)}.zip`);
  },
};
