import { useEffect, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  Edit3,
  FileSpreadsheet,
  Loader2,
  Mail,
  RefreshCw,
  Save,
  Send,
  Sparkles,
  Wand2,
} from "lucide-react";
import { getErrorMessage } from "@/services/api";
import { emailsApi, profileApi, studioJobsApi, tailoredResumesApi } from "@/services/studioApi";
import { useToast } from "@/hooks/useToast";
import type {
  EmailDraft,
  EmailVariationKey,
  JobAnalysisDetail,
  MasterProfile,
  PagePreference,
  ResumeSectionKey,
  ResumeTemplateId,
  TailoredResume,
} from "@/types/studio";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Alert } from "@/components/ui/alert";
import { CopyButton } from "@/components/common/CopyButton";
import { ScoreDisclaimerBanner } from "@/components/common/ScoreDisclaimerBanner";
import { ResumeA4Preview } from "@/components/studio/ResumeA4Preview";
import { BeforeAfterComparisonView } from "@/components/studio/BeforeAfterComparisonView";
import { ApproveSendModal } from "@/components/studio/ApproveSendModal";

const DRAFT_STORAGE_KEY = "hirematch_studio_jd_draft_v1";

const EMPLOYMENT_OPTIONS = [
  "Full-time",
  "Internship",
  "Fresher",
  "Entry-level",
  "Remote",
  "Hybrid",
  "Onsite",
];

interface JDFormState {
  company_name: string;
  job_role: string;
  job_description: string;
  hr_name: string;
  hr_email: string;
  job_location: string;
  external_job_id: string;
  job_application_url: string;
  experience_required: string;
  employment_type: string;
  additional_instructions: string;
}

const EMPTY_FORM: JDFormState = {
  company_name: "",
  job_role: "",
  job_description: "",
  hr_name: "",
  hr_email: "",
  job_location: "",
  external_job_id: "",
  job_application_url: "",
  experience_required: "",
  employment_type: "Full-time",
  additional_instructions: "",
};

export function ApplicationStudioPage() {
  const { resumeId: resumeIdParam } = useParams();
  const [searchParams] = useSearchParams();
  const { toast } = useToast();

  const [masterProfile, setMasterProfile] = useState<MasterProfile | null>(null);
  const [form, setForm] = useState<JDFormState>(() => {
    try {
      const saved = localStorage.getItem(DRAFT_STORAGE_KEY);
      return saved ? { ...EMPTY_FORM, ...JSON.parse(saved) } : EMPTY_FORM;
    } catch {
      return EMPTY_FORM;
    }
  });

  const [analysis, setAnalysis] = useState<JobAnalysisDetail | null>(null);
  const [tailoredResume, setTailoredResume] = useState<TailoredResume | null>(null);
  const [emailDraft, setEmailDraft] = useState<EmailDraft | null>(null);

  const [extracting, setExtracting] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [savingResume, setSavingResume] = useState(false);
  const [savingEmail, setSavingEmail] = useState(false);
  const [sendingEmail, setSendingEmail] = useState(false);
  const [regenSection, setRegenSection] = useState<ResumeSectionKey | null>(null);
  const [regenEmailing, setRegenEmailing] = useState(false);

  const [editableResume, setEditableResume] = useState(false);
  const [centerTab, setCenterTab] = useState<"preview" | "compare">("preview");
  const [rightTab, setRightTab] = useState<"email" | "outreach" | "analysis">("email");
  const [mobilePanel, setMobilePanel] = useState<"left" | "center" | "right">("left");
  const [sendModalOpen, setSendModalOpen] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Autosave JD form locally
  useEffect(() => {
    const timer = window.setTimeout(() => {
      try {
        localStorage.setItem(DRAFT_STORAGE_KEY, JSON.stringify(form));
      } catch {
        // Ignore storage quota issues
      }
    }, 300);
    return () => window.clearTimeout(timer);
  }, [form]);

  useEffect(() => {
    profileApi
      .get()
      .then(setMasterProfile)
      .catch(() => {});
  }, []);

  // Load existing resume/email when opening /studio/:resumeId or ?emailId=...
  useEffect(() => {
    const targetResumeId = resumeIdParam || searchParams.get("resumeId");
    const targetEmailId = searchParams.get("emailId");
    if (targetResumeId) {
      tailoredResumesApi
        .get(targetResumeId)
        .then((res) => {
          setTailoredResume(res);
          setForm((prev) => ({
            ...prev,
            company_name: res.company_name,
            job_role: res.job_role,
          }));
          setMobilePanel("center");
        })
        .catch((err) => setError(getErrorMessage(err, "Could not load tailored resume.")));
    }
    if (targetEmailId) {
      emailsApi
        .get(targetEmailId)
        .then((em) => {
          setEmailDraft(em);
          setRightTab("email");
        })
        .catch(() => {});
    } else if (targetResumeId) {
      emailsApi
        .list()
        .then((res) => {
          const match = res.items.find((d) => d.tailored_resume_id === targetResumeId);
          if (match) setEmailDraft(match);
        })
        .catch(() => {});
    }
  }, [resumeIdParam, searchParams]);

  const handleExtractMetadata = async (jdText?: string) => {
    const jd = (jdText ?? form.job_description).trim();
    if (jd.length < 15) return;
    setExtracting(true);
    try {
      const meta = await studioJobsApi.extractMetadata(jd);
      setForm((prev) => ({
        ...prev,
        company_name: prev.company_name || meta.company_name,
        job_role: prev.job_role || meta.job_role,
        hr_name: prev.hr_name || meta.hr_name,
        hr_email: prev.hr_email || meta.hr_email,
        job_location: prev.job_location || meta.job_location,
        external_job_id: prev.external_job_id || meta.external_job_id,
        job_application_url: prev.job_application_url || meta.job_application_url,
        experience_required: prev.experience_required || meta.experience_required,
        employment_type: meta.employment_type || prev.employment_type,
      }));
      toast({ title: "Extracted JD metadata", variant: "info" });
    } catch {
      // Non-blocking auto-extract
    } finally {
      setExtracting(false);
    }
  };

  const handleAnalyzeJD = async (): Promise<JobAnalysisDetail | null> => {
    setError(null);
    if (form.job_description.trim().length < 25) {
      setError("Paste at least 25 characters of the job description first.");
      return null;
    }
    setAnalyzing(true);
    try {
      const res = await studioJobsApi.analyze({
        ...form,
        save_job: true,
      });
      setAnalysis(res);
      setForm((prev) => ({
        ...prev,
        company_name: prev.company_name || res.company_name,
        job_role: prev.job_role || res.job_role,
        hr_name: prev.hr_name || res.hr_name,
        hr_email: prev.hr_email || res.hr_email,
        job_location: prev.job_location || res.job_location,
        experience_required: prev.experience_required || res.experience_required,
      }));
      setRightTab("analysis");
      toast({
        title: "JD Analysis Complete",
        description: `${res.semantic_similarity_pct.toFixed(1)}% semantic similarity · ${res.required_skills_coverage_pct.toFixed(0)}% required skills matched.`,
        variant: "success",
      });
      return res;
    } catch (err) {
      const msg = getErrorMessage(err, "JD analysis failed.");
      setError(msg);
      toast({ title: "Analysis failed", description: msg, variant: "error" });
      return null;
    } finally {
      setAnalyzing(false);
    }
  };

  const handleGenerateAll = async () => {
    setError(null);
    if (form.job_description.trim().length < 25) {
      setError("Paste at least 25 characters of the job description first.");
      return;
    }
    setGenerating(true);
    try {
      const jdRes = await studioJobsApi.analyze({ ...form, save_job: true });
      setAnalysis(jdRes);

      const resume = await tailoredResumesApi.generate({
        job_analysis_id: jdRes.id,
        template_id: tailoredResume?.template_id || "classic_ats",
        page_preference:
          tailoredResume?.page_preference ||
          (masterProfile?.candidate_level === "experienced" ? "two_pages" : "one_page"),
      });
      setTailoredResume(resume);

      const email = await emailsApi.generate({
        tailored_resume_id: resume.id,
        hr_name: form.hr_name || jdRes.hr_name,
        hr_email: form.hr_email || jdRes.hr_email,
        additional_instructions: form.additional_instructions,
        preferred_variation: "professional_detailed",
      });
      setEmailDraft(email);
      setCenterTab("preview");
      setRightTab("email");
      setMobilePanel("center");

      toast({
        title: "Tailored Resume & HR Email Generated",
        description: `Saved draft for ${resume.company_name} (${resume.filename_base}.pdf).`,
        variant: "success",
      });
    } catch (err) {
      const msg = getErrorMessage(err, "Failed to generate tailored application package.");
      setError(msg);
      toast({ title: "Generation failed", description: msg, variant: "error" });
    } finally {
      setGenerating(false);
    }
  };

  const handleSaveResumeEdits = async (override?: Partial<TailoredResume>) => {
    if (!tailoredResume) return;
    setSavingResume(true);
    try {
      const updated = await tailoredResumesApi.update(tailoredResume.id, {
        template_id: override?.template_id ?? tailoredResume.template_id,
        page_preference: override?.page_preference ?? tailoredResume.page_preference,
        section_order: override?.section_order ?? tailoredResume.section_order,
        content: override?.content ?? tailoredResume.content,
      });
      setTailoredResume(updated);
      toast({ title: "Tailored resume updated", variant: "success" });
    } catch (err) {
      toast({ title: "Update failed", description: getErrorMessage(err), variant: "error" });
    } finally {
      setSavingResume(false);
    }
  };

  const handleMoveSection = async (idx: number, dir: -1 | 1) => {
    if (!tailoredResume) return;
    const next = [...tailoredResume.section_order];
    const swapIdx = idx + dir;
    if (swapIdx < 0 || swapIdx >= next.length) return;
    [next[idx], next[swapIdx]] = [next[swapIdx], next[idx]];
    setTailoredResume({ ...tailoredResume, section_order: next });
    await handleSaveResumeEdits({ section_order: next });
  };

  const handleRegenerateSection = async (section: ResumeSectionKey) => {
    if (!tailoredResume) return;
    setRegenSection(section);
    try {
      const updated = await tailoredResumesApi.regenerateSection({
        tailored_resume_id: tailoredResume.id,
        section,
      });
      setTailoredResume(updated);
      toast({ title: `Regenerated ${section.replace(/_/g, " ")}`, variant: "success" });
    } catch (err) {
      toast({ title: "Regeneration failed", description: getErrorMessage(err), variant: "error" });
    } finally {
      setRegenSection(null);
    }
  };

  const handleSwitchVariation = (variation: EmailVariationKey) => {
    if (!emailDraft) return;
    const nextBody = emailDraft.variations[variation] || emailDraft.email_body;
    setEmailDraft({
      ...emailDraft,
      selected_variation: variation,
      email_body: nextBody,
      word_count: nextBody.trim().split(/\s+/).filter(Boolean).length,
    });
  };

  const handleSaveEmailDraft = async () => {
    if (!emailDraft) return;
    setSavingEmail(true);
    try {
      const updated = await emailsApi.update(emailDraft.id, {
        hr_name: emailDraft.hr_name,
        hr_email: emailDraft.hr_email,
        selected_subject: emailDraft.selected_subject,
        selected_variation: emailDraft.selected_variation,
        email_body: emailDraft.email_body,
        outreach_messages: emailDraft.outreach_messages,
      });
      setEmailDraft(updated);
      toast({ title: "Email draft saved", variant: "success" });
    } catch (err) {
      toast({ title: "Save failed", description: getErrorMessage(err), variant: "error" });
    } finally {
      setSavingEmail(false);
    }
  };

  const handleRegenerateEmail = async () => {
    if (!emailDraft) return;
    setRegenEmailing(true);
    try {
      const updated = await emailsApi.regenerate(emailDraft.id, {
        variation: emailDraft.selected_variation,
      });
      setEmailDraft(updated);
      toast({ title: "Email variations regenerated", variant: "success" });
    } catch (err) {
      toast({ title: "Regeneration failed", description: getErrorMessage(err), variant: "error" });
    } finally {
      setRegenEmailing(false);
    }
  };

  const handleApproveAndSend = async (opts: {
    recipientEmail: string;
    subject: string;
    attachmentFormat: "pdf" | "docx";
    allowDuplicate: boolean;
  }) => {
    if (!emailDraft) return;
    setSendingEmail(true);
    try {
      const sent = await emailsApi.approveAndSend(emailDraft.id, {
        approved: true,
        recipient_email: opts.recipientEmail,
        subject: opts.subject,
        body: emailDraft.email_body,
        confirm_resume_id: emailDraft.tailored_resume_id,
        attachment_format: opts.attachmentFormat,
        allow_duplicate: opts.allowDuplicate,
      });
      setEmailDraft(sent);
      setSendModalOpen(false);
      toast({
        title: "Application Email Sent",
        description: `Delivered to ${sent.hr_email} with ${sent.attachment_filename}.`,
        variant: "success",
      });
    } catch (err) {
      toast({ title: "Send failed", description: getErrorMessage(err), variant: "error" });
    } finally {
      setSendingEmail(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">AI Application Studio</h1>
          <p className="text-sm text-muted-foreground">
            Analyze job descriptions, tailor an ATS resume from your verified Master Profile, and draft personalized HR emails.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" size="sm" asChild>
            <Link to="/master-resume">
              {masterProfile?.exists ? "Edit Master Resume" : "Create Master Resume"}
            </Link>
          </Button>
          <Button variant="outline" size="sm" asChild>
            <Link to="/bulk">
              <FileSpreadsheet className="h-4 w-4" />
              Bulk CSV/Excel
            </Link>
          </Button>
        </div>
      </div>

      {masterProfile && !masterProfile.exists && (
        <Alert variant="warning" title="Master Resume Required">
          Please upload or create your{" "}
          <Link to="/master-resume" className="font-semibold underline">
            Master Resume
          </Link>{" "}
          first so the AI can tailor strictly from your verified skills and projects.
        </Alert>
      )}

      {error && <Alert variant="error">{error}</Alert>}

      {/* Mobile / Tablet Panel Switcher */}
      <div className="flex gap-2 lg:hidden">
        {(
          [
            { id: "left", label: "1. Job Input" },
            { id: "center", label: "2. Resume Preview" },
            { id: "right", label: "3. Email & Match" },
          ] as const
        ).map((tab) => (
          <Button
            key={tab.id}
            size="sm"
            variant={mobilePanel === tab.id ? "default" : "outline"}
            onClick={() => setMobilePanel(tab.id)}
            className="flex-1"
          >
            {tab.label}
          </Button>
        ))}
      </div>

      <div className="grid gap-5 lg:grid-cols-12">
        {/* LEFT PANEL: Job Description & Company Input */}
        <div className={`space-y-4 lg:col-span-4 ${mobilePanel !== "left" ? "hidden lg:block" : ""}`}>
          <Card>
            <CardHeader className="pb-3">
              <div className="flex items-center justify-between gap-2">
                <div>
                  <CardTitle>Job Description Input</CardTitle>
                  <CardDescription>Paste JD to auto-extract company, role &amp; HR details.</CardDescription>
                </div>
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  disabled={extracting || form.job_description.trim().length < 15}
                  onClick={() => handleExtractMetadata()}
                >
                  {extracting ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Wand2 className="h-3.5 w-3.5" />}
                  Auto-Fill
                </Button>
              </div>
            </CardHeader>
            <CardContent className="space-y-3">
              <div className="grid grid-cols-2 gap-2.5">
                <div className="space-y-1">
                  <Label className="text-xs">Company Name</Label>
                  <Input
                    placeholder="Google"
                    value={form.company_name}
                    onChange={(e) => setForm({ ...form, company_name: e.target.value })}
                  />
                </div>
                <div className="space-y-1">
                  <Label className="text-xs">Job Role</Label>
                  <Input
                    placeholder="Software Engineer Intern"
                    value={form.job_role}
                    onChange={(e) => setForm({ ...form, job_role: e.target.value })}
                  />
                </div>
              </div>

              <div className="space-y-1">
                <Label className="text-xs">Job Description</Label>
                <Textarea
                  rows={6}
                  placeholder="Paste the complete job description here..."
                  value={form.job_description}
                  onChange={(e) => setForm({ ...form, job_description: e.target.value })}
                  onPaste={(e) => {
                    const pasted = e.clipboardData.getData("text");
                    if (pasted && pasted.length > 80 && !form.company_name && !form.job_role) {
                      window.setTimeout(() => handleExtractMetadata(pasted), 100);
                    }
                  }}
                />
              </div>

              <div className="grid grid-cols-2 gap-2.5">
                <div className="space-y-1">
                  <Label className="text-xs">HR Name (optional)</Label>
                  <Input
                    placeholder="Priya Sharma"
                    value={form.hr_name}
                    onChange={(e) => setForm({ ...form, hr_name: e.target.value })}
                  />
                </div>
                <div className="space-y-1">
                  <Label className="text-xs">HR Email (optional)</Label>
                  <Input
                    type="email"
                    placeholder="hr@company.com"
                    value={form.hr_email}
                    onChange={(e) => setForm({ ...form, hr_email: e.target.value })}
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-2.5">
                <div className="space-y-1">
                  <Label className="text-xs">Job Location</Label>
                  <Input
                    placeholder="Bengaluru / Remote"
                    value={form.job_location}
                    onChange={(e) => setForm({ ...form, job_location: e.target.value })}
                  />
                </div>
                <div className="space-y-1">
                  <Label className="text-xs">Experience Required</Label>
                  <Input
                    placeholder="0-1 years / Fresher"
                    value={form.experience_required}
                    onChange={(e) => setForm({ ...form, experience_required: e.target.value })}
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-2.5">
                <div className="space-y-1">
                  <Label className="text-xs">Employment Type</Label>
                  <select
                    value={form.employment_type}
                    onChange={(e) => setForm({ ...form, employment_type: e.target.value })}
                    className="flex h-10 w-full rounded-lg border border-input bg-background px-3 py-2 text-sm"
                  >
                    {EMPLOYMENT_OPTIONS.map((opt) => (
                      <option key={opt} value={opt}>
                        {opt}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="space-y-1">
                  <Label className="text-xs">Job ID (optional)</Label>
                  <Input
                    placeholder="REQ-1042"
                    value={form.external_job_id}
                    onChange={(e) => setForm({ ...form, external_job_id: e.target.value })}
                  />
                </div>
              </div>

              <div className="space-y-1">
                <Label className="text-xs">Job Application URL (optional)</Label>
                <Input
                  placeholder="https://careers.company.com/jobs/123"
                  value={form.job_application_url}
                  onChange={(e) => setForm({ ...form, job_application_url: e.target.value })}
                />
              </div>

              <div className="space-y-1">
                <Label className="text-xs">Additional Instructions</Label>
                <Textarea
                  rows={2}
                  placeholder="E.g. Emphasize my FastAPI + NLP work, mention immediate availability..."
                  value={form.additional_instructions}
                  onChange={(e) => setForm({ ...form, additional_instructions: e.target.value })}
                />
              </div>

              <div className="flex flex-col gap-2 pt-1">
                <Button variant="outline" onClick={handleAnalyzeJD} disabled={analyzing || generating}>
                  {analyzing ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
                  {analyzing ? "Analyzing JD..." : "Analyze JD Only"}
                </Button>
                <Button onClick={handleGenerateAll} disabled={generating || analyzing}>
                  {generating ? <Loader2 className="h-4 w-4 animate-spin" /> : <Wand2 className="h-4 w-4" />}
                  {generating ? "Tailoring Resume & Email..." : "Generate Tailored Resume & Email"}
                </Button>
              </div>
            </CardContent>
          </Card>
        </div>

        {/* CENTER PANEL: Live Customized Resume Preview */}
        <div className={`space-y-4 lg:col-span-4 ${mobilePanel !== "center" ? "hidden lg:block" : ""}`}>
          <Card>
            <CardHeader className="pb-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <CardTitle className="text-base">Tailored Resume Preview</CardTitle>
                  <CardDescription className="text-xs">
                    {tailoredResume
                      ? `${tailoredResume.filename_base}.pdf · v${tailoredResume.version}`
                      : "Generate a tailored resume to inspect live A4 layout"}
                  </CardDescription>
                </div>
                {tailoredResume && (
                  <div className="flex gap-1.5">
                    <Button
                      size="sm"
                      variant={centerTab === "preview" ? "default" : "outline"}
                      onClick={() => setCenterTab("preview")}
                    >
                      A4 Preview
                    </Button>
                    <Button
                      size="sm"
                      variant={centerTab === "compare" ? "default" : "outline"}
                      onClick={() => setCenterTab("compare")}
                    >
                      Before / After
                    </Button>
                  </div>
                )}
              </div>
            </CardHeader>
            <CardContent className="space-y-3">
              {!tailoredResume ? (
                <div className="rounded-xl border border-dashed py-16 text-center text-xs text-muted-foreground">
                  Paste a job description on the left and click <strong>Generate Tailored Resume &amp; Email</strong>.
                </div>
              ) : centerTab === "compare" ? (
                <BeforeAfterComparisonView comparison={tailoredResume.comparison} />
              ) : (
                <>
                  <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border bg-muted/40 p-2.5 text-xs">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <select
                        value={tailoredResume.template_id}
                        onChange={(e) => {
                          const template_id = e.target.value as ResumeTemplateId;
                          setTailoredResume({ ...tailoredResume, template_id });
                          handleSaveResumeEdits({ template_id });
                        }}
                        className="h-8 rounded border border-input bg-background px-2 text-xs"
                        aria-label="Resume Template"
                      >
                        <option value="classic_ats">Classic ATS</option>
                        <option value="modern_professional">Modern Professional</option>
                        <option value="minimal_technical">Minimal Technical</option>
                      </select>

                      <select
                        value={tailoredResume.page_preference}
                        onChange={(e) => {
                          const page_preference = e.target.value as PagePreference;
                          setTailoredResume({ ...tailoredResume, page_preference });
                          handleSaveResumeEdits({ page_preference });
                        }}
                        className="h-8 rounded border border-input bg-background px-2 text-xs"
                        aria-label="Page Limit"
                      >
                        <option value="one_page">1 Page (Fresher Default)</option>
                        <option value="two_pages">Allow 2 Pages</option>
                      </select>
                    </div>

                    <div className="flex flex-wrap gap-1.5">
                      <Button
                        size="sm"
                        variant={editableResume ? "default" : "outline"}
                        onClick={() => setEditableResume((v) => !v)}
                      >
                        <Edit3 className="h-3.5 w-3.5" />
                        {editableResume ? "Done" : "Edit"}
                      </Button>
                      {editableResume && (
                        <Button size="sm" onClick={() => handleSaveResumeEdits()} disabled={savingResume}>
                          {savingResume ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Save className="h-3.5 w-3.5" />}
                          Save
                        </Button>
                      )}
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() =>
                          tailoredResumesApi.downloadPdf(tailoredResume.id, `${tailoredResume.filename_base}.pdf`)
                        }
                      >
                        <Download className="h-3.5 w-3.5" />
                        PDF
                      </Button>
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() =>
                          tailoredResumesApi.downloadDocx(tailoredResume.id, `${tailoredResume.filename_base}.docx`)
                        }
                      >
                        <Download className="h-3.5 w-3.5" />
                        DOCX
                      </Button>
                    </div>
                  </div>

                  {tailoredResume.missing_skills.length > 0 && (
                    <div className="rounded-lg border border-amber-500/30 bg-amber-500/5 p-2.5 text-xs">
                      <p className="font-semibold text-amber-700 dark:text-amber-300">
                        Missing Unverified JD Skills (Omitted for Truthfulness):
                      </p>
                      <p className="mt-0.5 text-muted-foreground">{tailoredResume.missing_skills.join(", ")}</p>
                    </div>
                  )}

                  <div className="max-h-[720px] overflow-y-auto rounded-lg bg-slate-100 p-2 dark:bg-slate-900/60">
                    <ResumeA4Preview
                      content={tailoredResume.content}
                      templateId={tailoredResume.template_id}
                      sectionOrder={tailoredResume.section_order}
                      editable={editableResume}
                      regeneratingSection={regenSection}
                      onChangeContent={(content) => setTailoredResume({ ...tailoredResume, content })}
                      onMoveSection={handleMoveSection}
                      onRegenerateSection={handleRegenerateSection}
                    />
                  </div>
                </>
              )}
            </CardContent>
          </Card>
        </div>

        {/* RIGHT PANEL: HR Email, Outreach & Matching Analysis */}
        <div className={`space-y-4 lg:col-span-4 ${mobilePanel !== "right" ? "hidden lg:block" : ""}`}>
          <Card>
            <CardHeader className="pb-3">
              <div className="flex flex-wrap gap-1.5">
                <Button
                  size="sm"
                  variant={rightTab === "email" ? "default" : "outline"}
                  onClick={() => setRightTab("email")}
                >
                  <Mail className="h-3.5 w-3.5" />
                  HR Email
                </Button>
                <Button
                  size="sm"
                  variant={rightTab === "outreach" ? "default" : "outline"}
                  onClick={() => setRightTab("outreach")}
                >
                  LinkedIn &amp; WhatsApp
                </Button>
                <Button
                  size="sm"
                  variant={rightTab === "analysis" ? "default" : "outline"}
                  onClick={() => setRightTab("analysis")}
                >
                  JD Match Analysis
                </Button>
              </div>
            </CardHeader>

            <CardContent className="space-y-4">
              {rightTab === "email" && (
                <>
                  {!emailDraft ? (
                    <div className="rounded-xl border border-dashed py-14 text-center text-xs text-muted-foreground">
                      Generate your tailored resume &amp; email to review and approve your personalized HR message.
                    </div>
                  ) : (
                    <div className="space-y-3">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <Badge
                          variant={
                            emailDraft.status === "sent"
                              ? "success"
                              : emailDraft.status === "failed"
                              ? "destructive"
                              : "warning"
                          }
                        >
                          {emailDraft.status === "sent"
                            ? "Sent"
                            : emailDraft.status === "failed"
                            ? "Delivery Failed"
                            : "Draft · Pending Approval"}
                        </Badge>
                        <Badge variant="outline">{emailDraft.word_count} words</Badge>
                      </div>

                      <div className="grid grid-cols-2 gap-2">
                        <Input
                          placeholder="HR Name"
                          value={emailDraft.hr_name}
                          onChange={(e) => setEmailDraft({ ...emailDraft, hr_name: e.target.value })}
                        />
                        <Input
                          type="email"
                          placeholder="hr@company.com"
                          value={emailDraft.hr_email}
                          onChange={(e) => setEmailDraft({ ...emailDraft, hr_email: e.target.value })}
                        />
                      </div>

                      <div className="space-y-1.5">
                        <Label className="text-xs">Subject Line Options</Label>
                        <div className="flex flex-wrap gap-1.5">
                          {emailDraft.subject_options.map((subj, idx) => (
                            <button
                              key={idx}
                              type="button"
                              onClick={() => setEmailDraft({ ...emailDraft, selected_subject: subj })}
                              className={`rounded-md border px-2 py-1 text-left text-[11px] transition-colors ${
                                emailDraft.selected_subject === subj
                                  ? "border-primary bg-primary/10 text-primary"
                                  : "hover:bg-muted"
                              }`}
                            >
                              Option {idx + 1}
                            </button>
                          ))}
                        </div>
                        <Input
                          value={emailDraft.selected_subject}
                          onChange={(e) => setEmailDraft({ ...emailDraft, selected_subject: e.target.value })}
                        />
                      </div>

                      <div className="space-y-1.5">
                        <Label className="text-xs">Email Tone Variation</Label>
                        <div className="grid grid-cols-3 gap-1.5">
                          {(
                            [
                              { k: "short_direct", label: "Short & Direct" },
                              { k: "professional_detailed", label: "Detailed" },
                              { k: "personalized_cold", label: "Cold Email" },
                            ] as const
                          ).map((v) => (
                            <Button
                              key={v.k}
                              type="button"
                              size="sm"
                              variant={emailDraft.selected_variation === v.k ? "default" : "outline"}
                              className="text-[11px]"
                              onClick={() => handleSwitchVariation(v.k)}
                            >
                              {v.label}
                            </Button>
                          ))}
                        </div>
                      </div>

                      <Textarea
                        rows={10}
                        value={emailDraft.email_body}
                        onChange={(e) =>
                          setEmailDraft({
                            ...emailDraft,
                            email_body: e.target.value,
                            word_count: e.target.value.trim().split(/\s+/).filter(Boolean).length,
                          })
                        }
                      />

                      <p className="text-[11px] text-muted-foreground">
                        Attachment: <span className="font-mono">{emailDraft.attachment_filename}</span>
                      </p>

                      {emailDraft.last_error && <Alert variant="error">{emailDraft.last_error}</Alert>}

                      <div className="flex flex-wrap gap-2">
                        <CopyButton text={`Subject: ${emailDraft.selected_subject}\n\n${emailDraft.email_body}`} />
                        <Button
                          size="sm"
                          variant="outline"
                          disabled={regenEmailing || emailDraft.status === "sent"}
                          onClick={handleRegenerateEmail}
                        >
                          <RefreshCw className={`h-3.5 w-3.5 ${regenEmailing ? "animate-spin" : ""}`} />
                          Regenerate
                        </Button>
                        <Button
                          size="sm"
                          variant="outline"
                          disabled={savingEmail || emailDraft.status === "sent"}
                          onClick={handleSaveEmailDraft}
                        >
                          <Save className="h-3.5 w-3.5" />
                          Save Draft
                        </Button>
                        <Button
                          size="sm"
                          disabled={emailDraft.status === "sent"}
                          onClick={() => setSendModalOpen(true)}
                          className="ml-auto"
                        >
                          <Send className="h-3.5 w-3.5" />
                          {emailDraft.status === "sent" ? "Sent" : "Approve & Send"}
                        </Button>
                      </div>
                    </div>
                  )}
                </>
              )}

              {rightTab === "outreach" && (
                <>
                  {!emailDraft ? (
                    <div className="rounded-xl border border-dashed py-14 text-center text-xs text-muted-foreground">
                      Generate the application pack to get personalized LinkedIn, Referral, WhatsApp, Follow-up, and Thank-you messages.
                    </div>
                  ) : (
                    <div className="max-h-[700px] space-y-3 overflow-y-auto pr-1">
                      {(
                        [
                          { key: "linkedin_connection_request", label: "LinkedIn Connection Request (<= 300 chars)" },
                          { key: "linkedin_hr_dm", label: "LinkedIn HR Direct Message" },
                          { key: "employee_referral_request", label: "Employee Referral Request" },
                          { key: "whatsapp_message", label: "WhatsApp Job Application Message" },
                          { key: "follow_up_email", label: "Follow-up Email" },
                          { key: "interview_availability_reply", label: "Interview Availability Reply" },
                          { key: "thank_you_email", label: "Thank-You Email" },
                        ] as const
                      ).map(({ key, label }) => (
                        <div key={key} className="space-y-1.5 rounded-lg border p-3">
                          <div className="flex items-center justify-between gap-2">
                            <span className="text-xs font-semibold">{label}</span>
                            <CopyButton text={emailDraft.outreach_messages[key] || ""} size="sm" />
                          </div>
                          <Textarea
                            rows={3}
                            className="text-xs"
                            value={emailDraft.outreach_messages[key] || ""}
                            onChange={(e) =>
                              setEmailDraft({
                                ...emailDraft,
                                outreach_messages: {
                                  ...emailDraft.outreach_messages,
                                  [key]: e.target.value,
                                },
                              })
                            }
                          />
                        </div>
                      ))}
                      <Button size="sm" variant="outline" onClick={handleSaveEmailDraft} disabled={savingEmail}>
                        <Save className="h-3.5 w-3.5" />
                        Save Outreach Edits
                      </Button>
                    </div>
                  )}
                </>
              )}

              {rightTab === "analysis" && (
                <>
                  {!analysis && !tailoredResume ? (
                    <div className="rounded-xl border border-dashed py-14 text-center text-xs text-muted-foreground">
                      Click <strong>Analyze JD Only</strong> or <strong>Generate Tailored Resume &amp; Email</strong> to inspect JD matching &amp; gaps.
                    </div>
                  ) : analysis ? (
                    <div className="max-h-[700px] space-y-4 overflow-y-auto pr-1 text-xs">
                      <ScoreDisclaimerBanner text={analysis.interpretation_disclaimer} />

                      <div className="grid grid-cols-3 gap-2">
                        <div className="rounded-lg border p-2.5">
                          <p className="text-[10px] text-muted-foreground">Semantic Similarity</p>
                          <p className="text-lg font-bold text-primary">{analysis.semantic_similarity_pct.toFixed(1)}%</p>
                        </div>
                        <div className="rounded-lg border p-2.5">
                          <p className="text-[10px] text-muted-foreground">Required Skills</p>
                          <p className="text-lg font-bold text-emerald-600">
                            {analysis.required_skills_coverage_pct.toFixed(0)}%
                          </p>
                        </div>
                        <div className="rounded-lg border p-2.5">
                          <p className="text-[10px] text-muted-foreground">Preferred Skills</p>
                          <p className="text-lg font-bold">{analysis.preferred_skills_coverage_pct.toFixed(0)}%</p>
                        </div>
                      </div>

                      <div className="space-y-1.5">
                        <p className="font-semibold">Matching Skills ({analysis.matching_skills.length})</p>
                        <div className="flex flex-wrap gap-1">
                          {analysis.matching_skills.map((s) => (
                            <Badge key={s} variant="success">
                              {s}
                            </Badge>
                          ))}
                        </div>
                      </div>

                      <div className="space-y-1.5">
                        <p className="font-semibold">Missing Skills ({analysis.missing_skills.length})</p>
                        <div className="flex flex-wrap gap-1">
                          {analysis.missing_skills.length > 0 ? (
                            analysis.missing_skills.map((s) => (
                              <Badge key={s} variant="warning">
                                {s}
                              </Badge>
                            ))
                          ) : (
                            <span className="text-emerald-600">No missing catalog skills detected.</span>
                          )}
                        </div>
                      </div>

                      {analysis.eligibility_concerns.length > 0 && (
                        <div className="space-y-1 rounded-lg border border-amber-500/30 bg-amber-500/5 p-2.5">
                          <p className="flex items-center gap-1 font-semibold text-amber-700 dark:text-amber-300">
                            <AlertTriangle className="h-3.5 w-3.5" />
                            Eligibility Concerns
                          </p>
                          {analysis.eligibility_concerns.map((c, idx) => (
                            <p key={idx} className="text-muted-foreground">
                              • {c}
                            </p>
                          ))}
                        </div>
                      )}

                      {analysis.relevant_projects.length > 0 && (
                        <div className="space-y-2">
                          <p className="font-semibold">Most Relevant Projects</p>
                          {analysis.relevant_projects.map((p) => (
                            <div key={p.project_id || p.title} className="rounded-lg border p-2.5">
                              <div className="flex items-center justify-between gap-2">
                                <span className="font-semibold">{p.title}</span>
                                <Badge variant="secondary">{p.semantic_alignment_pct.toFixed(1)}%</Badge>
                              </div>
                              <p className="mt-1 text-muted-foreground">{p.reason}</p>
                            </div>
                          ))}
                        </div>
                      )}

                      {analysis.resume_improvement_suggestions.length > 0 && (
                        <div className="space-y-1.5">
                          <p className="font-semibold">Resume Improvement Suggestions</p>
                          {analysis.resume_improvement_suggestions.map((sug, idx) => (
                            <div key={idx} className="rounded-lg border p-2.5">
                              <p className="font-semibold flex items-center gap-1">
                                <CheckCircle2 className="h-3.5 w-3.5 text-primary" />
                                {sug.title}
                              </p>
                              <p className="mt-0.5 text-muted-foreground">{sug.detail}</p>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  ) : (
                    tailoredResume && <BeforeAfterComparisonView comparison={tailoredResume.comparison} />
                  )}
                </>
              )}
            </CardContent>
          </Card>
        </div>
      </div>

      {emailDraft && (
        <ApproveSendModal
          draft={emailDraft}
          open={sendModalOpen}
          sending={sendingEmail}
          onClose={() => setSendModalOpen(false)}
          onConfirmSend={handleApproveAndSend}
        />
      )}
    </div>
  );
}
