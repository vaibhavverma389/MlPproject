export interface User {
  id: string;
  email: string;
  full_name: string;
  target_role: string;
  theme_preference: "light" | "dark" | "system";
  preferred_skills: string[];
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in_minutes: number;
  user: User;
}

export interface ResumeItem {
  id: string;
  filename: string;
  content_type: string;
  file_size_bytes: number;
  word_count: number;
  extracted_skills: string[];
  text_preview: string;
  extracted_text: string;
  retention_policy: string;
  created_at: string;
}

export interface JobItem {
  id: string;
  title: string;
  company: string;
  location: string;
  employment_type: string;
  description: string;
  required_skills: string[];
  optional_skills: string[];
  created_at: string;
}

export interface SkillEvidence {
  skill: string;
  category: string;
  matched_alias: string;
  match_type: "exact" | "alias";
  occurrences: number;
  evidence_snippets: string[];
}

export interface MissingSkillItem {
  skill: string;
  category: string;
  requirement_level: "required" | "optional";
  status: "matched" | "missing_with_related_evidence" | "missing";
  related_evidence: string[];
  uncertainty_note: string;
}

export interface ResumeEvidenceItem {
  resume_excerpt: string;
  matched_job_requirement: string;
  semantic_alignment_pct: number;
}

export interface RequirementBreakdownItem {
  requirement: string;
  best_resume_evidence: string;
  semantic_alignment_pct: number;
  alignment_status: "strong_match" | "partial_match" | "weak_or_missing";
}

export interface ImprovementSuggestion {
  priority: "high" | "medium" | "low";
  category: string;
  title: string;
  detail: string;
}

export interface AnalysisResult {
  id: string | null;
  resume_id: string | null;
  resume_filename: string;
  job_id: string | null;
  job_title: string;
  job_company: string;
  cosine_similarity: number;
  similarity_percentage: number;
  required_skill_coverage_pct: number;
  overall_skill_coverage_pct: number;
  matched_required_skills: string[];
  matched_optional_skills: string[];
  missing_required_skills: MissingSkillItem[];
  missing_optional_skills: MissingSkillItem[];
  resume_skills: SkillEvidence[];
  resume_evidence: ResumeEvidenceItem[];
  requirement_breakdown: RequirementBreakdownItem[];
  suggestions: ImprovementSuggestion[];
  transparency_notes: string[];
  interpretation_disclaimer: string;
  model_version: string;
  model_stage: string;
  latency_ms: number;
  created_at: string;
}

export interface BatchMatchRankedItem {
  rank: number;
  job_id: string | null;
  title: string;
  company: string;
  cosine_similarity: number;
  similarity_percentage: number;
  required_skill_coverage_pct: number;
  matched_required_skills: string[];
  missing_required_skills: string[];
}

export interface BatchMatchResponse {
  resume_id: string | null;
  resume_filename: string;
  model_version: string;
  model_stage: string;
  latency_ms: number;
  total_jobs: number;
  ranked_jobs: BatchMatchRankedItem[];
  interpretation_disclaimer: string;
}

export interface AnalyticsOverview {
  total_resumes: number;
  total_jobs: number;
  total_analyses: number;
  avg_similarity_percentage: number | null;
  avg_skill_coverage_pct: number | null;
  top_matched_skills: { skill: string; count: number }[];
  top_missing_skills: { skill: string; count: number }[];
  recent_analyses: {
    id: string;
    resume_filename: string;
    job_title: string;
    job_company: string;
    similarity_percentage: number;
    required_skill_coverage_pct: number;
    model_version: string;
    created_at: string;
  }[];
  model_ready: boolean;
  model_version: string;
  model_stage: string;
}

export interface SkillAnalyticsResponse {
  resume_skills: { skill: string; count: number }[];
  job_required_demand: { skill: string; count: number }[];
  job_optional_demand: { skill: string; count: number }[];
  analysis_matched: { skill: string; count: number }[];
  analysis_missing: { skill: string; count: number }[];
}

export interface ModelMetricRow {
  model: string;
  num_test_pairs: number;
  mse: number;
  rmse: number;
  rmse_100_scale: number;
  mae: number;
  spearman: number;
  pearson: number;
  precision_at_5: number | null;
  recall_at_10: number | null;
  ndcg_at_10: number | null;
  valid_ranking_groups: number;
  total_latency_ms: number;
  latency_ms_per_pair: number;
  human_eval_spearman?: number;
  human_eval_mse?: number;
  human_eval_ndcg_at_10?: number | null;
}

export interface TrainingRunRecord {
  run_id: string;
  model_version: string;
  dataset_version: string;
  status: string;
  epochs_configured: number;
  epochs_completed: number;
  train_loss_final: number;
  train_history: { step: number; epoch: number; loss: number }[];
  validation_history: Record<string, number>[];
  duration_seconds: number;
  hardware: {
    device: string;
    cuda_available: boolean;
    gpu_name: string | null;
    gpu_memory_gb: number | null;
  };
  checkpoint_path: string;
  completed_at: string;
}

export interface TrainingMetricsPayload {
  training_architecture_note: string;
  live_model: {
    ready: boolean;
    model_stage: string;
    model_version: string;
    device: string;
    max_seq_length?: number;
    embedding_dimension?: number;
    cache?: { size: number; max_size: number; hits: number; misses: number };
    metadata?: Record<string, unknown>;
    load_error?: string | null;
  };
  evaluation_summary: {
    dataset_version: string;
    finetuned_status: string;
    models: ModelMetricRow[];
    observations: string[];
    limitations: string[];
  } | null;
  dataset_metadata: Record<string, unknown> | null;
  error_analysis: {
    model: string;
    by_label_tier: Record<string, { count: number; mean_target: number; mean_pred: number; mae: number }>;
    worst_predictions: {
      original_label: string;
      target_score: number;
      pred_score: number;
      abs_error: number;
      failure_category: string;
      resume_excerpt: string;
      job_excerpt: string;
    }[];
  }[] | null;
  training_runs: TrainingRunRecord[];
}
