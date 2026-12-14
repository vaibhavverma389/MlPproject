import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Download, ExternalLink, FileSpreadsheet, Loader2, UploadCloud } from "lucide-react";
import { getErrorMessage } from "@/services/api";
import { bulkApi } from "@/services/studioApi";
import { useToast } from "@/hooks/useToast";
import { formatDateTime } from "@/lib/utils";
import type { BulkJobStatus } from "@/types/studio";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Progress } from "@/components/ui/progress";
import { Alert } from "@/components/ui/alert";

const SAMPLE_CSV = `Company Name,Job Role,Job Description,HR Name,HR Email,Job Link
Acme AI,Backend Python Engineer,"Requirements: Python, FastAPI, MongoDB, Docker, REST APIs. Build scalable microservices.",Priya Sharma,priya@acme.ai,https://acme.ai/jobs/1
CloudScale,Full Stack Developer,"Requirements: React, TypeScript, Node.js, PostgreSQL, Tailwind CSS, Docker.",Alex Lee,alex@cloudscale.io,https://cloudscale.io/jobs/2
`;

export function BulkProcessingPage() {
  const { toast } = useToast();
  const [batches, setBatches] = useState<BulkJobStatus[]>([]);
  const [activeBatch, setActiveBatch] = useState<BulkJobStatus | null>(null);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    bulkApi
      .list()
      .then((list) => {
        setBatches(list);
        if (list[0]) setActiveBatch(list[0]);
      })
      .catch((err) => setError(getErrorMessage(err, "Failed to load bulk jobs.")));
  }, []);

  // Poll active queued/processing job
  useEffect(() => {
    if (!activeBatch) return;
    if (activeBatch.status !== "queued" && activeBatch.status !== "processing") return;
    const timer = window.setInterval(async () => {
      try {
        const updated = await bulkApi.status(activeBatch.id);
        setActiveBatch(updated);
        setBatches((prev) => prev.map((b) => (b.id === updated.id ? updated : b)));
      } catch {
        // Ignore transient poll hiccup
      }
    }, 1500);
    return () => window.clearInterval(timer);
  }, [activeBatch]);

  const handleUpload = async (file: File | undefined) => {
    if (!file) return;
    setError(null);
    setUploading(true);
    try {
      const created = await bulkApi.process(file);
      setActiveBatch(created);
      setBatches((prev) => [created, ...prev]);
      toast({
        title: "Bulk processing started",
        description: `Processing ${created.total_rows} job rows independently.`,
        variant: "info",
      });
    } catch (err) {
      const msg = getErrorMessage(err, "Failed to start bulk processing.");
      setError(msg);
      toast({ title: "Bulk upload failed", description: msg, variant: "error" });
    } finally {
      setUploading(false);
    }
  };

  const downloadSampleCsv = () => {
    const blob = new Blob([SAMPLE_CSV], { type: "text/csv;charset=utf-8;" });
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.setAttribute("download", "hirematch_bulk_template.csv");
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(url);
  };

  const progressPct = activeBatch?.total_rows
    ? Math.round((activeBatch.processed_rows / activeBatch.total_rows) * 100)
    : 0;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Bulk Job Processing</h1>
          <p className="text-sm text-muted-foreground">
            Upload CSV or Excel sheets to independently analyze JDs, tailor resumes, draft emails, and export a company-wise ZIP.
          </p>
        </div>
        <Button variant="outline" onClick={downloadSampleCsv}>
          <Download className="h-4 w-4" />
          Download Sample CSV
        </Button>
      </div>

      {error && <Alert variant="error">{error}</Alert>}

      <Card className="border-2 border-dashed border-primary/30 bg-primary/5">
        <CardContent className="flex flex-col items-center justify-center py-8 text-center">
          <UploadCloud className="mb-3 h-10 w-10 text-primary" />
          <p className="text-sm font-semibold">Upload CSV or Excel (.xlsx) Spreadsheet</p>
          <p className="mt-1 text-xs text-muted-foreground">
            Required columns: Company Name, Job Role, Job Description · Optional: HR Name, HR Email, Job Link. Drafts require manual review before sending.
          </p>
          <label className="mt-4 inline-flex cursor-pointer items-center gap-2 rounded-lg bg-primary px-4 py-2 text-sm font-medium text-primary-foreground shadow-sm hover:bg-primary/90">
            {uploading ? <Loader2 className="h-4 w-4 animate-spin" /> : <FileSpreadsheet className="h-4 w-4" />}
            <span>{uploading ? "Uploading..." : "Select CSV / XLSX File"}</span>
            <input
              type="file"
              accept=".csv,.xlsx"
              className="hidden"
              disabled={uploading}
              onChange={(e) => {
                handleUpload(e.target.files?.[0]);
                e.target.value = "";
              }}
            />
          </label>
        </CardContent>
      </Card>

      {activeBatch && (
        <Card>
          <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <CardTitle className="flex items-center gap-2">
                <span>Batch: {activeBatch.filename}</span>
                <Badge
                  variant={
                    activeBatch.status === "completed"
                      ? "success"
                      : activeBatch.status === "failed"
                      ? "destructive"
                      : "default"
                  }
                >
                  {activeBatch.status}
                </Badge>
              </CardTitle>
              <CardDescription>
                {activeBatch.processed_rows} / {activeBatch.total_rows} processed · {activeBatch.succeeded_rows} succeeded ·{" "}
                {activeBatch.failed_rows} failed · {formatDateTime(activeBatch.created_at)}
              </CardDescription>
            </div>
            {activeBatch.succeeded_rows > 0 && (
              <Button onClick={() => bulkApi.downloadZip(activeBatch.id)}>
                <Download className="h-4 w-4" />
                Download Resumes ZIP
              </Button>
            )}
          </CardHeader>
          <CardContent className="space-y-4">
            <Progress value={progressPct} />

            {activeBatch.errors.length > 0 && (
              <Alert variant="warning" title="Row Processing Errors">
                <ul className="list-disc space-y-0.5 pl-4 text-xs">
                  {activeBatch.errors.map((err, i) => (
                    <li key={i}>{err}</li>
                  ))}
                </ul>
              </Alert>
            )}

            {activeBatch.rows.length > 0 && (
              <div className="overflow-x-auto rounded-lg border">
                <table className="w-full text-left text-xs">
                  <thead className="border-b bg-muted/40">
                    <tr>
                      <th className="px-3 py-2">#</th>
                      <th className="px-3 py-2">Company &amp; Role</th>
                      <th className="px-3 py-2">Match</th>
                      <th className="px-3 py-2">Resume File</th>
                      <th className="px-3 py-2">Status</th>
                      <th className="px-3 py-2">Review</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y">
                    {activeBatch.rows.map((r) => (
                      <tr key={r.row_number}>
                        <td className="px-3 py-2">{r.row_number}</td>
                        <td className="px-3 py-2">
                          <span className="font-semibold">{r.company_name}</span> — {r.job_role}
                        </td>
                        <td className="px-3 py-2">
                          {r.match_score !== null ? `${r.match_score.toFixed(1)}%` : "—"}
                        </td>
                        <td className="px-3 py-2 font-mono text-[11px]">{r.resume_filename || "—"}</td>
                        <td className="px-3 py-2">
                          <Badge variant={r.status === "completed" ? "success" : "destructive"}>{r.status}</Badge>
                        </td>
                        <td className="px-3 py-2">
                          {r.tailored_resume_id && (
                            <Button size="sm" variant="outline" asChild>
                              <Link to={`/studio/${r.tailored_resume_id}?emailId=${r.email_draft_id || ""}`}>
                                <ExternalLink className="h-3 w-3" />
                                Review Draft
                              </Link>
                            </Button>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {batches.length > 1 && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Previous Batches</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2">
            {batches.map((b) => (
              <div
                key={b.id}
                className="flex items-center justify-between rounded-lg border p-3 text-xs hover:bg-muted/30"
              >
                <div>
                  <p className="font-semibold">{b.filename}</p>
                  <p className="text-muted-foreground">
                    {b.succeeded_rows}/{b.total_rows} completed · {formatDateTime(b.created_at)}
                  </p>
                </div>
                <div className="flex gap-2">
                  <Button size="sm" variant="outline" onClick={() => setActiveBatch(b)}>
                    Inspect
                  </Button>
                  {b.succeeded_rows > 0 && (
                    <Button size="sm" variant="outline" onClick={() => bulkApi.downloadZip(b.id)}>
                      ZIP
                    </Button>
                  )}
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
