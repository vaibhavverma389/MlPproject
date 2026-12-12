import { useEffect, useState } from "react";
import { BarChart3, Loader2, Search } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { analyticsApi, getErrorMessage, mlApi } from "@/services/api";
import type { SkillAnalyticsResponse, SkillEvidence } from "@/types/api";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Textarea } from "@/components/ui/textarea";
import { Alert } from "@/components/ui/alert";
import { Skeleton } from "@/components/ui/skeleton";

export function SkillGapAnalysisPage() {
  const [data, setData] = useState<SkillAnalyticsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [probeText, setProbeText] = useState(
    "Built FastAPI microservices with Python 3, PostgreSQL, Docker, k8s, React.js, Next.js, and PyTorch."
  );
  const [probeResult, setProbeResult] = useState<SkillEvidence[] | null>(null);
  const [probing, setProbing] = useState(false);

  useEffect(() => {
    analyticsApi
      .skills()
      .then(setData)
      .catch((err) => setError(getErrorMessage(err, "Failed to load skill analytics.")))
      .finally(() => setLoading(false));
  }, []);

  const inspectSkills = async () => {
    setProbing(true);
    try {
      const res = await mlApi.extractSkills({ text: probeText, mode: "resume" });
      setProbeResult(res.skills);
    } catch (err) {
      setError(getErrorMessage(err, "Skill extraction failed."));
    } finally {
      setProbing(false);
    }
  };

  if (loading) return <Skeleton className="h-64 w-full" />;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Skill Gap Analysis</h1>
        <p className="text-sm text-muted-foreground">
          Compare your resume inventory against job requirements and audit transparent alias matching.
        </p>
      </div>

      {error && <Alert variant="error">{error}</Alert>}

      {data && (
        <div className="grid gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle>Your Resume Skills Inventory</CardTitle>
              <CardDescription>Catalogued skills extracted across uploaded resumes.</CardDescription>
            </CardHeader>
            <CardContent className="h-72">
              {data.resume_skills.length > 0 ? (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.resume_skills.slice(0, 10)}>
                    <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                    <XAxis dataKey="skill" tick={{ fontSize: 11 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="count" fill="#4f46e5" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              ) : (
                <p className="text-sm text-muted-foreground">Upload resumes to visualize skill distribution.</p>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Most Frequently Missing Required Skills</CardTitle>
              <CardDescription>Recurring gaps detected across your job match analyses.</CardDescription>
            </CardHeader>
            <CardContent className="h-72">
              {data.analysis_missing.length > 0 ? (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.analysis_missing.slice(0, 10)}>
                    <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                    <XAxis dataKey="skill" tick={{ fontSize: 11 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="count" fill="#f59e0b" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              ) : (
                <p className="text-sm text-muted-foreground">Run resume analyses to surface recurring gaps.</p>
              )}
            </CardContent>
          </Card>
        </div>
      )}

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <BarChart3 className="h-4 w-4 text-primary" />
            Transparent Skill Extractor Inspector
          </CardTitle>
          <CardDescription>
            Test boundary-safe normalization (e.g., k8s → Kubernetes, Java vs JavaScript, C++ / .NET) with snippet proof.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <Textarea rows={3} value={probeText} onChange={(e) => setProbeText(e.target.value)} />
          <Button onClick={inspectSkills} disabled={probing}>
            {probing ? <Loader2 className="h-4 w-4 animate-spin" /> : <Search className="h-4 w-4" />}
            Extract Skills &amp; Evidence
          </Button>
          {probeResult && (
            <div className="grid gap-3 sm:grid-cols-2">
              {probeResult.map((ev) => (
                <div key={ev.skill} className="rounded-lg border p-3 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold">{ev.skill}</span>
                    <Badge variant="secondary">
                      {ev.category} · {ev.match_type} ({ev.matched_alias})
                    </Badge>
                  </div>
                  <p className="mt-1 text-muted-foreground">{ev.evidence_snippets[0]}</p>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
