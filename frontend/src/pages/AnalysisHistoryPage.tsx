import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Download, ExternalLink, History, Trash2 } from "lucide-react";
import { analyticsApi, getErrorMessage, reportsApi } from "@/services/api";
import type { AnalysisResult } from "@/types/api";
import { formatDateTime } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Alert } from "@/components/ui/alert";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/common/EmptyState";

export function AnalysisHistoryPage() {
  const [items, setItems] = useState<AnalysisResult[]>([]);
  const [loading, setLoading] = useState(true);
  const [query, setQuery] = useState("");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    analyticsApi
      .history(100)
      .then((res) => setItems(res.items))
      .catch((err) => setError(getErrorMessage(err, "Failed to load analysis history.")))
      .finally(() => setLoading(false));
  }, []);

  const handleDelete = async (id: string) => {
    try {
      await analyticsApi.deleteHistory(id);
      setItems((prev) => prev.filter((item) => item.id !== id));
    } catch (err) {
      setError(getErrorMessage(err, "Failed to delete analysis record."));
    }
  };

  const filtered = items.filter(
    (a) =>
      a.job_title.toLowerCase().includes(query.toLowerCase()) ||
      a.resume_filename.toLowerCase().includes(query.toLowerCase())
  );

  if (loading) return <Skeleton className="h-64 w-full" />;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Analysis History</h1>
        <p className="text-sm text-muted-foreground">
          Review previous resume-job semantic comparisons and export PDF summaries.
        </p>
      </div>

      {error && <Alert variant="error">{error}</Alert>}

      <Input
        placeholder="Filter by resume filename or job title..."
        value={query}
        onChange={(e) => setQuery(e.target.value)}
      />

      {filtered.length === 0 ? (
        <EmptyState
          icon={<History className="h-6 w-6" />}
          title="No saved analysis history"
          description="Run an analysis on the Resume Analysis page to populate your interactive history."
          action={<Button asChild><Link to="/analyze">Run Analysis</Link></Button>}
        />
      ) : (
        <div className="space-y-3">
          {filtered.map((item) => (
            <Card key={item.id || item.created_at}>
              <CardContent className="flex flex-col gap-3 pt-5 sm:flex-row sm:items-center sm:justify-between">
                <div className="min-w-0 space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <h3 className="font-semibold">{item.job_title}</h3>
                    {item.job_company && <span className="text-xs text-muted-foreground">({item.job_company})</span>}
                  </div>
                  <p className="text-xs text-muted-foreground">
                    Resume: {item.resume_filename} · Model: {item.model_version} · {formatDateTime(item.created_at)}
                  </p>
                </div>

                <div className="flex shrink-0 items-center gap-2">
                  <Badge variant="default">{item.similarity_percentage.toFixed(1)}% match</Badge>
                  <Badge variant="secondary">{item.required_skill_coverage_pct.toFixed(0)}% skills</Badge>
                  {item.id && (
                    <>
                      <Button variant="outline" size="sm" asChild>
                        <Link to={`/analyze/${item.id}`}>
                          <ExternalLink className="h-3.5 w-3.5" />
                          View
                        </Link>
                      </Button>
                      <Button
                        variant="outline"
                        size="icon"
                        onClick={() => reportsApi.downloadPdf(item.id!)}
                        aria-label="Download PDF"
                      >
                        <Download className="h-4 w-4" />
                      </Button>
                      <Button
                        variant="ghost"
                        size="icon"
                        onClick={() => handleDelete(item.id!)}
                        aria-label="Delete record"
                      >
                        <Trash2 className="h-4 w-4 text-destructive" />
                      </Button>
                    </>
                  )}
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
