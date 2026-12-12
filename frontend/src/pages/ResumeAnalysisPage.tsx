import { useEffect, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { Download, Layers, Loader2, Sparkles } from "lucide-react";
import { analyticsApi, getErrorMessage, jobsApi, mlApi, reportsApi, resumesApi } from "@/services/api";
import type { AnalysisResult, JobItem, ResumeItem } from "@/types/api";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Progress } from "@/components/ui/progress";
import { Textarea } from "@/components/ui/textarea";
import { Alert } from "@/components/ui/alert";
import { Skeleton } from "@/components/ui/skeleton";
import { ScoreDisclaimerBanner } from "@/components/common/ScoreDisclaimerBanner";

export function ResumeAnalysisPage() {
  const { id: analysisIdParam } = useParams();
  const [searchParams] = useSearchParams();

  const [resumes, setResumes] = useState<ResumeItem[]>([]);
  const [jobs, setJobs] = useState<JobItem[]>([]);
  const [selectedResumeId, setSelectedResumeId] = useState<string>(searchParams.get("resumeId") || "");
  const [selectedJobId, setSelectedJobId] = useState<string>(searchParams.get("jobId") || "");
  const [customResumeText, setCustomResumeText] = useState("");
  const [customJobTitle, setCustomJobTitle] = useState("");
  const [customJobText, setCustomJobText] = useState("");
  const [useCustomResume, setUseCustomResume] = useState(false);
  const [useCustomJob, setUseCustomJob] = useState(false);

  const [result, setResult] = useState<AnalysisResult | null>(null);
  const [loadingInit, setLoadingInit] = useState(true);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const init = async () => {
      try {
        const [rRes, jRes] = await Promise.all([resumesApi.list(), jobsApi.list()]);
        setResumes(rRes.items);
        setJobs(jRes.items);
        if (!searchParams.get("resumeId") && rRes.items[0]) setSelectedResumeId(rRes.items[0].id);
        if (!searchParams.get("jobId") && jRes.items[0]) setSelectedJobId(jRes.items[0].id);
        if (rRes.items.length === 0) setUseCustomResume(true);
        if (jRes.items.length === 0) setUseCustomJob(true);

        if (analysisIdParam) {
          const hist = await analyticsApi.historyDetail(analysisIdParam);
          setResult(hist);
        }
      } catch (err) {
        setError(getErrorMessage(err, "Failed to load analysis workspace."));
      } finally {
        setLoadingInit(false);
      }
    };
    init();
  }, [analysisIdParam, searchParams]);

  const runAnalysis = async () => {
    setError(null);
    setRunning(true);
    try {
      const payload = {
        resume_id: !useCustomResume && selectedResumeId ? selectedResumeId : undefined,
        resume_text: useCustomResume ? customResumeText : undefined,
        job_id: !useCustomJob && selectedJobId ? selectedJobId : undefined,
        job_text: useCustomJob ? customJobText : undefined,
        job_title: useCustomJob ? customJobTitle || "Target Role" : undefined,
        save_history: true,
      };
      const data = await mlApi.analyze(payload);
      setResult(data);
    } catch (err) {
      setError(getErrorMessage(err, "Analysis failed. Check that the ML model is loaded and inputs are valid."));
    } finally {
      setRunning(false);
    }
  };

  if (loadingInit) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-9 w-64" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Semantic Resume Analysis</h1>
          <p className="text-sm text-muted-foreground">
            Compare a resume and job description with Sentence-BERT embeddings and transparent skill evidence.
          </p>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" asChild>
            <Link to={selectedResumeId ? `/batch-match?resumeId=${selectedResumeId}` : "/batch-match"}>
              <Layers className="h-4 w-4" />
              Compare Against All Jobs
            </Link>
          </Button>
          {result?.id && (
            <Button variant="outline" onClick={() => reportsApi.downloadPdf(result.id!)}>
              <Download className="h-4 w-4" />
              Download PDF
            </Button>
          )}
        </div>
      </div>

      {error && <Alert variant="error">{error}</Alert>}

      <div className="grid gap-5 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between">
              <CardTitle>1. Candidate Resume</CardTitle>
              <button
                type="button"
                onClick={() => setUseCustomResume((v) => !v)}
                className="text-xs font-medium text-primary hover:underline"
              >
                {useCustomResume ? "Use saved resume" : "Paste text instead"}
              </button>
            </div>
          </CardHeader>
          <CardContent className="space-y-3">
            {!useCustomResume && resumes.length > 0 ? (
              <div className="space-y-1.5">
                <Label htmlFor="resume-select">Select Uploaded Resume</Label>
                <select
                  id="resume-select"
                  value={selectedResumeId}
                  onChange={(e) => setSelectedResumeId(e.target.value)}
                  className="flex h-10 w-full rounded-lg border border-input bg-background px-3 py-2 text-sm"
                >
                  {resumes.map((r) => (
                    <option key={r.id} value={r.id}>
                      {r.filename} ({r.word_count} words)
                    </option>
                  ))}
                </select>
              </div>
            ) : (
              <div className="space-y-1.5">
                <Label htmlFor="resume-text">Paste Resume Text</Label>
                <Textarea
                  id="resume-text"
                  rows={6}
                  placeholder="Paste full resume summary, experience, and technical skills..."
                  value={customResumeText}
                  onChange={(e) => setCustomResumeText(e.target.value)}
                />
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div className="flex items-center justify-between">
              <CardTitle>2. Target Job Description</CardTitle>
              <button
                type="button"
                onClick={() => setUseCustomJob((v) => !v)}
                className="text-xs font-medium text-primary hover:underline"
              >
                {useCustomJob ? "Use saved job" : "Paste JD instead"}
              </button>
            </div>
          </CardHeader>
          <CardContent className="space-y-3">
            {!useCustomJob && jobs.length > 0 ? (
              <div className="space-y-1.5">
                <Label htmlFor="job-select">Select Saved Job Description</Label>
                <select
                  id="job-select"
                  value={selectedJobId}
                  onChange={(e) => setSelectedJobId(e.target.value)}
                  className="flex h-10 w-full rounded-lg border border-input bg-background px-3 py-2 text-sm"
                >
                  {jobs.map((j) => (
                    <option key={j.id} value={j.id}>
                      {j.title} {j.company ? `— ${j.company}` : ""}
                    </option>
                  ))}
                </select>
              </div>
            ) : (
              <div className="space-y-2">
                <Input
                  placeholder="Target role title (e.g. Applied NLP Engineer)"
                  value={customJobTitle}
                  onChange={(e) => setCustomJobTitle(e.target.value)}
                />
                <Textarea
                  rows={5}
                  placeholder="Paste full job description including required and preferred qualifications..."
                  value={customJobText}
                  onChange={(e) => setCustomJobText(e.target.value)}
                />
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      <div className="flex justify-end">
        <Button size="lg" onClick={runAnalysis} disabled={running}>
          {running ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
          {running ? "Running Embedding Analysis..." : "Analyze Semantic Match"}
        </Button>
      </div>

      {result && (
        <div className="space-y-6">
          <ScoreDisclaimerBanner text={result.interpretation_disclaimer} />

          <div className="grid gap-4 md:grid-cols-3">
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Semantic Similarity Score</CardDescription>
                <CardTitle className="text-3xl font-extrabold text-primary">
                  {result.similarity_percentage.toFixed(1)}%
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-2">
                <Progress value={result.similarity_percentage} />
                <p className="text-xs text-muted-foreground">
                  Cosine similarity: {result.cosine_similarity.toFixed(4)} · Model: {result.model_version}
                </p>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Required Skill Coverage</CardDescription>
                <CardTitle className="text-3xl font-extrabold text-emerald-600 dark:text-emerald-400">
                  {result.required_skill_coverage_pct.toFixed(1)}%
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-2">
                <Progress value={result.required_skill_coverage_pct} />
                <p className="text-xs text-muted-foreground">
                  {result.matched_required_skills.length} matched · {result.missing_required_skills.length} not detected verbatim
                </p>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Overall Coverage &amp; Latency</CardDescription>
                <CardTitle className="text-3xl font-extrabold">{result.overall_skill_coverage_pct.toFixed(1)}%</CardTitle>
              </CardHeader>
              <CardContent className="space-y-1 text-xs text-muted-foreground">
                <p>Includes required &amp; preferred catalog skills.</p>
                <p>Inference time: {result.latency_ms.toFixed(2)} ms ({result.model_stage})</p>
              </CardContent>
            </Card>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>Matched Technical Skills</CardTitle>
                <CardDescription>Verified exact or alias matches detected in resume text.</CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div>
                  <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                    Required Skills Matched ({result.matched_required_skills.length})
                  </p>
                  <div className="flex flex-wrap gap-1.5">
                    {result.matched_required_skills.length > 0 ? (
                      result.matched_required_skills.map((s) => (
                        <Badge key={s} variant="success">
                          {s}
                        </Badge>
                      ))
                    ) : (
                      <span className="text-xs text-muted-foreground">None matched.</span>
                    )}
                  </div>
                </div>
                <div>
                  <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                    Optional / Preferred Matched ({result.matched_optional_skills.length})
                  </p>
                  <div className="flex flex-wrap gap-1.5">
                    {result.matched_optional_skills.length > 0 ? (
                      result.matched_optional_skills.map((s) => (
                        <Badge key={s} variant="default">
                          {s}
                        </Badge>
                      ))
                    ) : (
                      <span className="text-xs text-muted-foreground">None matched.</span>
                    )}
                  </div>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Missing Required Keywords &amp; Uncertainty</CardTitle>
                <CardDescription>
                  Keyword absence does not prove lack of experience; related tools are surfaced below.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-2.5">
                {result.missing_required_skills.length === 0 ? (
                  <p className="text-sm text-emerald-600 dark:text-emerald-400">
                    All catalogued required job skills were matched in the resume!
                  </p>
                ) : (
                  result.missing_required_skills.map((item) => (
                    <div key={item.skill} className="rounded-lg border p-3 text-xs">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-semibold text-foreground">{item.skill}</span>
                        <Badge variant={item.related_evidence.length > 0 ? "warning" : "destructive"}>
                          {item.related_evidence.length > 0
                            ? `Related: ${item.related_evidence.join(", ")}`
                            : "Keyword not matched"}
                        </Badge>
                      </div>
                      <p className="mt-1 text-muted-foreground">{item.uncertainty_note}</p>
                    </div>
                  ))
                )}
              </CardContent>
            </Card>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>Top Relevant Resume Evidence</CardTitle>
                <CardDescription>Resume excerpts with highest semantic alignment to the job.</CardDescription>
              </CardHeader>
              <CardContent className="space-y-3">
                {result.resume_evidence.map((ev, idx) => (
                  <div key={idx} className="rounded-lg border p-3 text-xs">
                    <div className="mb-1 flex items-center justify-between">
                      <span className="font-semibold text-primary">Excerpt #{idx + 1}</span>
                      <Badge variant="default">{ev.semantic_alignment_pct.toFixed(1)}% segment alignment</Badge>
                    </div>
                    <p className="text-foreground">&ldquo;{ev.resume_excerpt}&rdquo;</p>
                    <p className="mt-1 text-muted-foreground">Closest JD segment: {ev.matched_job_requirement}</p>
                  </div>
                ))}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Evidence-Based Improvement Suggestions</CardTitle>
                <CardDescription>Actionable resume edits grounded in detected requirement gaps.</CardDescription>
              </CardHeader>
              <CardContent className="space-y-3">
                {result.suggestions.map((sug, idx) => (
                  <div key={idx} className="rounded-lg border p-3 text-xs">
                    <div className="mb-1 flex items-center gap-2">
                      <Badge
                        variant={
                          sug.priority === "high" ? "destructive" : sug.priority === "medium" ? "warning" : "secondary"
                        }
                      >
                        {sug.priority}
                      </Badge>
                      <span className="font-semibold text-foreground">{sug.title}</span>
                    </div>
                    <p className="text-muted-foreground leading-relaxed">{sug.detail}</p>
                  </div>
                ))}
              </CardContent>
            </Card>
          </div>

          <Card>
            <CardHeader>
              <CardTitle>Job Requirement Breakdown</CardTitle>
              <CardDescription>Line-by-line semantic alignment between JD clauses and your strongest resume evidence.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-2.5">
              {result.requirement_breakdown.map((req, idx) => (
                <div key={idx} className="flex flex-col gap-2 rounded-lg border p-3 text-xs sm:flex-row sm:items-center sm:justify-between">
                  <div className="space-y-1">
                    <p className="font-medium text-foreground">{req.requirement}</p>
                    <p className="text-muted-foreground">Evidence: {req.best_resume_evidence}</p>
                  </div>
                  <div className="flex shrink-0 items-center gap-2">
                    <Badge
                      variant={
                        req.alignment_status === "strong_match"
                          ? "success"
                          : req.alignment_status === "partial_match"
                          ? "warning"
                          : "destructive"
                      }
                    >
                      {req.semantic_alignment_pct.toFixed(1)}%
                    </Badge>
                  </div>
                </div>
              ))}
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
