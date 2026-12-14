import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Download, ExternalLink, FileText, GitCompare, Search, Sparkles, Trash2 } from "lucide-react";
import { getErrorMessage } from "@/services/api";
import { tailoredResumesApi } from "@/services/studioApi";
import { useToast } from "@/hooks/useToast";
import { formatDateTime } from "@/lib/utils";
import type { TailoredResume } from "@/types/studio";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Alert } from "@/components/ui/alert";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/common/EmptyState";
import { BeforeAfterComparisonView } from "@/components/studio/BeforeAfterComparisonView";

export function GeneratedResumesPage() {
  const { toast } = useToast();
  const [items, setItems] = useState<TailoredResume[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [compareItem, setCompareItem] = useState<TailoredResume | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    tailoredResumesApi
      .list()
      .then((res) => setItems(res.items))
      .catch((err) => setError(getErrorMessage(err, "Failed to load generated resumes.")))
      .finally(() => setLoading(false));
  }, []);

  const handleDelete = async (id: string) => {
    try {
      await tailoredResumesApi.remove(id);
      setItems((prev) => prev.filter((item) => item.id !== id));
      if (compareItem?.id === id) setCompareItem(null);
      toast({ title: "Tailored resume deleted", variant: "info" });
    } catch (err) {
      toast({ title: "Delete failed", description: getErrorMessage(err), variant: "error" });
    }
  };

  const filtered = items.filter(
    (r) =>
      r.company_name.toLowerCase().includes(search.toLowerCase()) ||
      r.job_role.toLowerCase().includes(search.toLowerCase()) ||
      r.filename_base.toLowerCase().includes(search.toLowerCase())
  );

  if (loading) return <Skeleton className="h-64 w-full" />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Generated Resumes</h1>
          <p className="text-sm text-muted-foreground">
            Company-specific ATS resumes tailored from your Master Profile. Download PDF/DOCX or compare before vs after.
          </p>
        </div>
        <Button asChild>
          <Link to="/studio">
            <Sparkles className="h-4 w-4" />
            New Tailored Resume
          </Link>
        </Button>
      </div>

      {error && <Alert variant="error">{error}</Alert>}

      <div className="relative">
        <Search className="absolute left-3 top-3 h-4 w-4 text-muted-foreground" />
        <Input
          placeholder="Search by company, job role, or filename..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="pl-9"
        />
      </div>

      {filtered.length === 0 ? (
        <EmptyState
          icon={<FileText className="h-6 w-6" />}
          title="No tailored resumes generated yet"
          description="Open the AI Application Studio to generate a company-specific resume."
          action={
            <Button asChild>
              <Link to="/studio">Open AI Application Studio</Link>
            </Button>
          }
        />
      ) : (
        <div className="space-y-4">
          {filtered.map((res) => (
            <Card key={res.id}>
              <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                <div className="min-w-0 space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <CardTitle>{res.company_name} — {res.job_role}</CardTitle>
                    <Badge variant="outline">v{res.version}</Badge>
                    <Badge variant="secondary">{res.template_id.replace(/_/g, " ")}</Badge>
                  </div>
                  <CardDescription>
                    File: <span className="font-mono">{res.filename_base}.pdf</span> · {formatDateTime(res.updated_at)}
                  </CardDescription>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <Badge variant="default">
                    {res.comparison.original_similarity_pct.toFixed(1)}% → {res.comparison.tailored_similarity_pct.toFixed(1)}%
                  </Badge>
                  <Badge variant="success">
                    {res.comparison.after_required_coverage_pct.toFixed(0)}% skills
                  </Badge>
                </div>
              </CardHeader>
              <CardContent className="flex flex-wrap items-center justify-between gap-3">
                <p className="line-clamp-2 max-w-2xl text-xs text-muted-foreground">
                  {res.content.professional_summary}
                </p>
                <div className="flex flex-wrap gap-2">
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => setCompareItem(compareItem?.id === res.id ? null : res)}
                  >
                    <GitCompare className="h-3.5 w-3.5" />
                    {compareItem?.id === res.id ? "Hide Comparison" : "Compare"}
                  </Button>
                  <Button size="sm" variant="outline" asChild>
                    <Link to={`/studio/${res.id}`}>
                      <ExternalLink className="h-3.5 w-3.5" />
                      Edit in Studio
                    </Link>
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => tailoredResumesApi.downloadPdf(res.id, `${res.filename_base}.pdf`)}
                  >
                    <Download className="h-3.5 w-3.5" />
                    PDF
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => tailoredResumesApi.downloadDocx(res.id, `${res.filename_base}.docx`)}
                  >
                    <Download className="h-3.5 w-3.5" />
                    DOCX
                  </Button>
                  <Button size="icon" variant="ghost" onClick={() => handleDelete(res.id)} aria-label="Delete resume">
                    <Trash2 className="h-4 w-4 text-destructive" />
                  </Button>
                </div>
              </CardContent>

              {compareItem?.id === res.id && (
                <CardContent className="border-t pt-4">
                  <BeforeAfterComparisonView comparison={res.comparison} />
                </CardContent>
              )}
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
