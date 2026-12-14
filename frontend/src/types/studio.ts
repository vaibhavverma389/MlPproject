export type CandidateLevel = "fresher" | "experienced";
export type RoleArchetype = "frontend" | "backend" | "fullstack" | "sde" | "aiml" | "general";
export type ResumeTemplateId = "classic_ats" | "modern_professional" | "minimal_technical";
export type PagePreference = "one_page" | "two_pages";
export type ResumeSectionKey =
  | "professional_summary"
  | "technical_skills"
  | "experience"
  | "selected_projects"
  | "education"
  | "achievements_certifications";
export type EmailVariationKey = "short_direct" | "professional_detailed" | "personalized_cold";
export type ApplicationStatus =
  | "draft"
  | "pending_approval"
  | "applied"
  | "interview_scheduled"
  | "rejected"
  | "offer_received";

export interface EducationItem {
  id: string;
  institution: string;
  degree: string;
  field_of_study: string;
  start_date: string;
  end_date: string;
  grade_or_gpa: string;
  location: string;
  highlights: string[];
}

export interface SkillItem {
  id: string;
  name: string;
  category: string;
  proficiency: string;
  description: string;
}

export interface ExperienceItem {
  id: string;
  company: string;
  role: string;
  location: string;
  start_date: string;
  end_date: string;
  is_current: boolean;
  employment_type: string;
  description: string;
  bullets: string[];
  technologies: string[];
}

export interface ProjectItem {
  id: string;
  title: string;
  description: string;
  bullets: string[];
  technologies: string[];
  live_url: string;
  github_url: string;
  start_date: string;
  end_date: string;
}

export interface CertificationItem {
  id: string;
  name: string;
  issuer: string;
  issue_date: string;
  credential_url: string;
  credential_id: string;
}

export interface AchievementItem {
  id: string;
  title: string;
  description: string;
  date: string;
  issuer: string;
}

export interface CodingProfileItem {
  id: string;
  platform: string;
  username: string;
  url: string;
  rating_or_rank: string;
}

export interface MasterProfile {
  id: string;
  user_id: string;
  exists: boolean;
  full_name: string;
  email: string;
  mobile_number: string;
  location: string;
  linkedin_url: string;
  github_url: string;
  portfolio_url: string;
  professional_summary_base: string;
  availability: string;
  candidate_level: CandidateLevel;
  education: EducationItem[];
  technical_skills: SkillItem[];
  work_experience: ExperienceItem[];
  internships: ExperienceItem[];
  projects: ProjectItem[];
  certifications: CertificationItem[];
  achievements: AchievementItem[];
  coding_profiles: CodingProfileItem[];
  is_verified: boolean;
  source_filename: string;
  raw_resume_text: string;
  verified_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface JobMetadataExtract {
  company_name: string;
  job_role: string;
  hr_name: string;
  hr_email: string;
  job_location: string;
  external_job_id: string;
  job_application_url: string;
  experience_required: string;
  employment_type: string;
  work_mode: string;
  role_category: RoleArchetype;
}

export interface RelevantProjectMatch {
  project_id: string;
  title: string;
  semantic_alignment_pct: number;
  matched_skills: string[];
  reason: string;
  live_url: string;
  github_url: string;
}

export interface JobAnalysisDetail {
  id: string;
  job_id: string | null;
  company_name: string;
  job_role: string;
  hr_name: string;
  hr_email: string;
  job_location: string;
  external_job_id: string;
  job_application_url: string;
  experience_required: string;
  employment_type: string;
  work_mode: string;
  additional_instructions: string;
  job_description: string;
  role_category: RoleArchetype;
  mandatory_technical_skills: string[];
  preferred_technical_skills: string[];
  programming_languages: string[];
  frameworks_and_libraries: string[];
  database_requirements: string[];
  cloud_and_devops_requirements: string[];
  soft_skills: string[];
  experience_requirements: string;
  educational_qualifications: string;
  job_responsibilities: string[];
  important_ats_keywords: string[];
  eligibility_requirements: string[];
  cosine_similarity: number;
  semantic_similarity_pct: number;
  required_skills_coverage_pct: number;
  preferred_skills_coverage_pct: number;
  matching_skills: string[];
  missing_skills: string[];
  missing_skill_details: {
    skill: string;
    category: string;
    requirement_level: string;
    status: string;
    related_evidence: string[];
    uncertainty_note: string;
  }[];
  relevant_projects: RelevantProjectMatch[];
  eligibility_concerns: string[];
  resume_improvement_suggestions: {
    priority: string;
    category: string;
    title: string;
    detail: string;
  }[];
  ai_provider: string;
  token_usage: Record<string, number>;
  model_version: string;
  interpretation_disclaimer: string;
  created_at: string;
}

export interface TailoredResumeContent {
  full_name: string;
  email: string;
  mobile_number: string;
  location: string;
  linkedin_url: string;
  github_url: string;
  portfolio_url: string;
  professional_summary: string;
  technical_skills: Record<string, string[]>;
  experience: ExperienceItem[];
  internships: ExperienceItem[];
  selected_projects: ProjectItem[];
  education: EducationItem[];
  certifications: CertificationItem[];
  achievements: AchievementItem[];
  coding_profiles: CodingProfileItem[];
}

export interface ResumeChangeItem {
  section: string;
  change_type: string;
  before: string;
  after: string;
  reason: string;
}

export interface ResumeComparisonMetrics {
  original_cosine_similarity: number;
  original_similarity_pct: number;
  tailored_cosine_similarity: number;
  tailored_similarity_pct: number;
  similarity_delta_pct: number;
  before_required_coverage_pct: number;
  after_required_coverage_pct: number;
  before_matched_skills: string[];
  after_matched_skills: string[];
  skills_prioritized: string[];
  projects_selected: string[];
  keywords_added: string[];
  content_removed: string[];
  bullet_rewrites: ResumeChangeItem[];
  remaining_skill_gaps: string[];
  model_version: string;
  interpretation_disclaimer: string;
}

export interface TailoredResume {
  id: string;
  user_id: string;
  job_analysis_id: string | null;
  application_id: string | null;
  company_name: string;
  job_role: string;
  role_category: RoleArchetype;
  version: number;
  filename_base: string;
  template_id: ResumeTemplateId;
  page_preference: PagePreference;
  section_order: ResumeSectionKey[];
  content: TailoredResumeContent;
  comparison: ResumeComparisonMetrics;
  truthfulness_notes: string[];
  missing_skills: string[];
  eligibility_concerns: string[];
  ai_provider: string;
  token_usage: Record<string, number>;
  created_at: string;
  updated_at: string;
}

export interface EmailVariations {
  short_direct: string;
  professional_detailed: string;
  personalized_cold: string;
}

export interface OutreachMessages {
  linkedin_connection_request: string;
  linkedin_hr_dm: string;
  employee_referral_request: string;
  whatsapp_message: string;
  follow_up_email: string;
  interview_availability_reply: string;
  thank_you_email: string;
}

export interface EmailDraft {
  id: string;
  user_id: string;
  application_id: string | null;
  tailored_resume_id: string;
  job_analysis_id: string | null;
  company_name: string;
  job_role: string;
  hr_name: string;
  hr_email: string;
  attachment_filename: string;
  subject_options: string[];
  selected_subject: string;
  selected_variation: EmailVariationKey;
  email_body: string;
  word_count: number;
  variations: EmailVariations;
  outreach_messages: OutreachMessages;
  status: "draft" | "pending_approval" | "sent" | "failed";
  delivery_status: string;
  provider_message_id: string | null;
  last_error: string | null;
  attempts: number;
  sent_at: string | null;
  ai_provider: string;
  token_usage: Record<string, number>;
  created_at: string;
  updated_at: string;
}

export interface ApplicationSummaryCards {
  total_jobs_analyzed: number;
  resumes_generated: number;
  emails_generated: number;
  pending_approval: number;
  applications_sent: number;
  interviews_scheduled: number;
  applications_rejected: number;
  offers_received: number;
}

export interface ApplicationItem {
  id: string;
  user_id: string;
  company_name: string;
  job_role: string;
  job_location: string;
  employment_type: string;
  external_job_id: string;
  job_application_url: string;
  hr_name: string;
  hr_email: string;
  job_analysis_id: string | null;
  tailored_resume_id: string | null;
  email_draft_id: string | null;
  match_score: number;
  required_skill_coverage_pct: number;
  resume_version: number;
  resume_filename: string;
  email_subject: string;
  email_status: string;
  application_status: ApplicationStatus;
  application_date: string;
  follow_up_date: string | null;
  sent_at: string | null;
  notes: string;
  created_at: string;
  updated_at: string;
}

export interface ApplicationListResponse {
  summary: ApplicationSummaryCards;
  items: ApplicationItem[];
  total: number;
  page: number;
  page_size: number;
}

export interface BulkRowResult {
  row_number: number;
  company_name: string;
  job_role: string;
  hr_email: string;
  status: "pending" | "completed" | "failed";
  match_score: number | null;
  required_skill_coverage_pct: number | null;
  job_analysis_id: string | null;
  tailored_resume_id: string | null;
  email_draft_id: string | null;
  application_id: string | null;
  resume_filename: string;
  error: string | null;
}

export interface BulkJobStatus {
  id: string;
  filename: string;
  status: "queued" | "processing" | "completed" | "completed_with_errors" | "failed";
  total_rows: number;
  processed_rows: number;
  succeeded_rows: number;
  failed_rows: number;
  rows: BulkRowResult[];
  errors: string[];
  created_at: string;
  updated_at: string;
}

export interface EmailProviderSettings {
  provider: "smtp" | "gmail_oauth";
  configured: boolean;
  source: "user" | "environment" | "none";
  smtp_host: string;
  smtp_port: number;
  smtp_username: string;
  has_smtp_password: boolean;
  smtp_use_tls: boolean;
  smtp_use_ssl: boolean;
  from_email: string;
  from_name: string;
  gmail_sender_email: string;
  has_gmail_refresh_token: boolean;
}
