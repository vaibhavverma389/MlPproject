import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Briefcase, Cpu, Download, FileText, Sparkles } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { analyticsApi, getErrorMessage, reportsApi } from "@/services/api";
import { applicationsApi } from "@/services/studioApi";
import type { AnalyticsOverview } from "@/types/api";
import type { ApplicationSummaryCards } from "@/types/studio";
import { formatDateTime } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { Alert } from "@/components/ui/alert";
import { EmptyState } from "@/components/common/EmptyState";
import { ScoreDisclaimerBanner } from "@/components/common/ScoreDisclaimerBanner";

export function DashboardOverviewPage() {
  const [data, setData] = useState<AnalyticsOverview | null>(null);
  const [appSummary, setAppSummary] = useState<ApplicationSummaryCards | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([
      analyticsApi.overview(),
      applicationsApi.list({ page_size: 1 }).catch(() => null),
    ])
      .then(([overviewRes, appsRes]) => {
        setData(overviewRes);
        if (appsRes) setAppSummary(appsRes.summary);
      })
      .catch((err) => setError(getErrorMessage(err, "Failed to load dashboard overview.")))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="space-y-6">
        <Skeleton className="h-9 w-64" />
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[1, 2, 3, 4].map((i) => (
            <Skeleton key={i} className="h-28 w-full" />
          ))}
        </div>
        <Skeleton className="h-72 w-full" />
      </div>
    );
  }

  if (error || !data) {
    return <Alert variant="error" title="Overview Unavailable">{error || "Could not load metrics."}</Alert>;
  }

  const skillChartData = [
    ...data.top_matched_skills.slice(0, 6).map((s) => ({ name: s.skill, Matched: s.count, Missing: 0 })),
  ];
  for (const miss of data.top_missing_skills.slice(0, 6)) {
    const existing = skillChartData.find((d) => d.name === miss.skill);
    if (existing) {
      existing.Missing = miss.count;
    } else {
      skillChartData.push({ name: miss.skill, Matched: 0, Missing: miss.count });
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Dashboard Overview</h1>
          <p className="text-sm text-muted-foreground">
            Monitor your uploaded resumes, job targets, and semantic match analyses.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" asChild>
            <Link to="/master-resume">Master Resume</Link>
          </Button>
          <Button variant="outline" asChild>
            <Link to="/analyze">Job Matcher</Link>
          </Button>
          <Button asChild>
            <Link to="/studio">
              <Sparkles className="h-4 w-4" />
              AI Application Studio
            </Link>
          </Button>
        </div>
      </div>

      <ScoreDisclaimerBanner />

      {appSummary && (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Card>
            <CardHeader className="pb-1.5">
              <CardTitle className="text-xs font-medium text-muted-foreground">Total Jobs Analyzed</CardTitle>
            </CardHeader>
            <CardContent className="flex items-baseline justify-between">
              <span className="text-2xl font-bold">{appSummary.total_jobs_analyzed}</span>
              <span className="text-xs text-muted-foreground">{appSummary.resumes_generated} tailored resumes</span>
            </CardContent>
          </Card>
          <Card>
            <CardHeader className="pb-1.5">
              <CardTitle className="text-xs font-medium text-muted-foreground">Emails &amp; Approvals</CardTitle>
            </CardHeader>
            <CardContent className="flex items-baseline justify-between">
              <span className="text-2xl font-bold">{appSummary.emails_generated}</span>
              <span className="text-xs text-amber-600 dark:text-amber-400">
                {appSummary.pending_approval} pending approval
              </span>
            </CardContent>
          </Card>
          <Card>
            <CardHeader className="pb-1.5">
              <CardTitle className="text-xs font-medium text-muted-foreground">Applications Sent</CardTitle>
            </CardHeader>
            <CardContent className="flex items-baseline justify-between">
              <span className="text-2xl font-bold text-emerald-600 dark:text-emerald-400">
                {appSummary.applications_sent}
              </span>
              <span className="text-xs text-muted-foreground">{appSummary.interviews_scheduled} interviews</span>
            </CardContent>
          </Card>
          <Card>
            <CardHeader className="pb-1.5">
              <CardTitle className="text-xs font-medium text-muted-foreground">Outcomes</CardTitle>
            </CardHeader>
            <CardContent className="flex items-baseline justify-between">
              <span className="text-2xl font-bold">{appSummary.offers_received} offers</span>
              <span className="text-xs text-muted-foreground">{appSummary.applications_rejected} rejected</span>
            </CardContent>
          </Card>
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground">Resumes</CardTitle>
            <FileText className="h-4 w-4 text-primary" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{data.total_resumes}</div>
            <p className="text-xs text-muted-foreground">Parsed PDF / DOCX profiles</p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground">Saved Jobs</CardTitle>
            <Briefcase className="h-4 w-4 text-primary" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{data.total_jobs}</div>
            <p className="text-xs text-muted-foreground">Active target descriptions</p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground">Avg Semantic Match</CardTitle>
            <Sparkles className="h-4 w-4 text-primary" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">
              {data.avg_similarity_percentage !== null ? `${data.avg_similarity_percentage}%` : "—"}
            </div>
            <p className="text-xs text-muted-foreground">Across {data.total_analyses} run(s)</p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground">Inference Model</CardTitle>
            <Cpu className="h-4 w-4 text-primary" />
          </CardHeader>
          <CardContent>
            <div className="flex items-center gap-2">
              <Badge variant={data.model_ready ? "success" : "destructive"}>
                {data.model_ready ? "Loaded" : "Unavailable"}
              </Badge>
              <span className="text-xs text-muted-foreground">{data.model_stage}</span>
            </div>
            <p className="mt-1.5 truncate text-xs font-medium">{data.model_version}</p>
          </CardContent>
        </Card>
      </div>

      {data.total_analyses === 0 ? (
        <EmptyState
          icon={<Sparkles className="h-6 w-6" />}
          title="No analyses recorded yet"
          description="Upload a resume and add a job description (or paste them directly) to run your first semantic match analysis."
          action={
            <div className="flex gap-2">
              <Button variant="outline" asChild>
                <Link to="/resumes">Upload Resume</Link>
              </Button>
              <Button asChild>
                <Link to="/analyze">Analyze Now</Link>
              </Button>
            </div>
          }
        />
      ) : (
        <div className="grid gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle>Skill Overlap Frequency</CardTitle>
              <CardDescription>Most frequently matched vs missing required skills across your analyses.</CardDescription>
            </CardHeader>
            <CardContent className="h-72">
              {skillChartData.length > 0 ? (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={skillChartData}>
                    <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                    <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="Matched" fill="#4f46e5" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="Missing" fill="#f59e0b" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              ) : (
                <p className="text-sm text-muted-foreground">No skill gap entries yet.</p>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Recent Analyses</CardTitle>
              <CardDescription>Click an entry to inspect evidence, or download a PDF report.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              {data.recent_analyses.map((item) => (
                <div
                  key={item.id}
                  className="flex items-center justify-between gap-3 rounded-lg border p-3 transition-colors hover:bg-muted/40"
                >
                  <div className="min-w-0">
                    <Link to={`/analyze/${item.id}`} className="block truncate text-sm font-semibold hover:text-primary">
                      {item.job_title}
                    </Link>
                    <p className="truncate text-xs text-muted-foreground">
                      {item.resume_filename} · {formatDateTime(item.created_at)}
                    </p>
                  </div>
                  <div className="flex shrink-0 items-center gap-2">
                    <Badge variant="default">{item.similarity_percentage.toFixed(1)}%</Badge>
                    <Button
                      variant="ghost"
                      size="icon"
                      onClick={() => reportsApi.downloadPdf(item.id)}
                      title="Download PDF Report"
                      aria-label="Download PDF Report"
                    >
                      <Download className="h-4 w-4" />
                    </Button>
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
