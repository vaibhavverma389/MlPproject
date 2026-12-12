import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Layers, Loader2 } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { getErrorMessage, jobsApi, mlApi, resumesApi } from "@/services/api";
import type { BatchMatchResponse, JobItem, ResumeItem } from "@/types/api";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Label } from "@/components/ui/label";
import { Alert } from "@/components/ui/alert";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/common/EmptyState";
import { ScoreDisclaimerBanner } from "@/components/common/ScoreDisclaimerBanner";

export function JobMatchingResultsPage() {
  const [searchParams] = useSearchParams();
  const [resumes, setResumes] = useState<ResumeItem[]>([]);
  const [jobs, setJobs] = useState<JobItem[]>([]);
  const [resumeId, setResumeId] = useState(searchParams.get("resumeId") || "");
  const [result, setResult] = useState<BatchMatchResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([resumesApi.list(), jobsApi.list()])
      .then(([r, j]) => {
        setResumes(r.items);
        setJobs(j.items);
        if (!searchParams.get("resumeId") && r.items[0]) setResumeId(r.items[0].id);
      })
      .catch((err) => setError(getErrorMessage(err, "Failed to load resumes and jobs.")))
      .finally(() => setLoading(false));
  }, [searchParams]);

  const runBatchMatch = async () => {
    if (!resumeId) {
      setError("Please upload and select a resume first.");
      return;
    }
    setError(null);
    setRunning(true);
    try {
      const data = await mlApi.batchMatch({ resume_id: resumeId });
      setResult(data);
    } catch (err) {
      setError(getErrorMessage(err, "Batch job ranking failed."));
    } finally {
      setRunning(false);
    }
  };

  if (loading) return <Skeleton className="h-64 w-full" />;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Job Matching &amp; Ranking</h1>
        <p className="text-sm text-muted-foreground">
          Rank one resume against all saved job descriptions in a single vectorized inference pass.
        </p>
      </div>

      {error && <Alert variant="error">{error}</Alert>}

      {resumes.length === 0 || jobs.length === 0 ? (
        <EmptyState
          icon={<Layers className="h-6 w-6" />}
          title="Upload at least 1 resume and 1 job description"
          description="Batch matching compares one saved resume against your saved job descriptions."
          action={
            <div className="flex gap-2">
              <Button variant="outline" asChild><Link to="/resumes">Upload Resume</Link></Button>
              <Button asChild><Link to="/jobs">Add Jobs</Link></Button>
            </div>
          }
        />
      ) : (
        <Card>
          <CardContent className="flex flex-col gap-4 pt-5 sm:flex-row sm:items-end">
            <div className="flex-1 space-y-1.5">
              <Label htmlFor="batch-resume">Select Resume to Rank Against {jobs.length} Saved Job(s)</Label>
              <select
                id="batch-resume"
                value={resumeId}
                onChange={(e) => setResumeId(e.target.value)}
                className="flex h-10 w-full rounded-lg border border-input bg-background px-3 py-2 text-sm"
              >
                {resumes.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.filename} ({r.extracted_skills.length} skills)
                  </option>
                ))}
              </select>
            </div>
            <Button onClick={runBatchMatch} disabled={running}>
              {running ? <Loader2 className="h-4 w-4 animate-spin" /> : <Layers className="h-4 w-4" />}
              Rank All Jobs
            </Button>
          </CardContent>
        </Card>
      )}

      {result && (
        <div className="space-y-6">
          <ScoreDisclaimerBanner text={result.interpretation_disclaimer} />

          <Card>
            <CardHeader>
              <CardTitle>Semantic Similarity vs Skill Coverage Comparison</CardTitle>
              <CardDescription>
                Ranked {result.total_jobs} job(s) in {result.latency_ms.toFixed(2)} ms using {result.model_version}
              </CardDescription>
            </CardHeader>
            <CardContent className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={result.ranked_jobs.map((j) => ({ name: j.title.slice(0, 22), Similarity: j.similarity_percentage, SkillCoverage: j.required_skill_coverage_pct }))}>
                  <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                  <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                  <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="Similarity" fill="#4f46e5" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="SkillCoverage" fill="#10b981" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>

          <div className="space-y-3">
            {result.ranked_jobs.map((item) => (
              <Card key={`${item.rank}-${item.job_id || item.title}`}>
                <CardContent className="flex flex-col gap-3 pt-5 sm:flex-row sm:items-center sm:justify-between">
                  <div className="space-y-1.5">
                    <div className="flex items-center gap-2">
                      <Badge variant="default">Rank #{item.rank}</Badge>
                      <h3 className="font-semibold">{item.title}</h3>
                      {item.company && <span className="text-xs text-muted-foreground">· {item.company}</span>}
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {item.matched_required_skills.map((s) => (
                        <Badge key={`m-${s}`} variant="success">{s}</Badge>
                      ))}
                      {item.missing_required_skills.map((s) => (
                        <Badge key={`x-${s}`} variant="warning">Missing: {s}</Badge>
                      ))}
                    </div>
                  </div>
                  <div className="flex shrink-0 items-center gap-3">
                    <div className="text-right">
                      <p className="text-lg font-bold text-primary">{item.similarity_percentage.toFixed(1)}%</p>
                      <p className="text-xs text-muted-foreground">{item.required_skill_coverage_pct.toFixed(0)}% skills</p>
                    </div>
                    {item.job_id && (
                      <Button variant="outline" size="sm" asChild>
                        <Link to={`/analyze?resumeId=${result.resume_id}&jobId=${item.job_id}`}>Deep Dive</Link>
                      </Button>
                    )}
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
