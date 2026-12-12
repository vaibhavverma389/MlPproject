import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { FileText, Loader2, Sparkles, Trash2, UploadCloud } from "lucide-react";
import { getErrorMessage, resumesApi } from "@/services/api";
import type { ResumeItem } from "@/types/api";
import { formatBytes, formatDateTime } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Alert } from "@/components/ui/alert";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/common/EmptyState";

const MAX_MB = 5;

export function ResumeUploadPage() {
  const [resumes, setResumes] = useState<ResumeItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [expandedId, setExpandedId] = useState<string | null>(null);

  const loadResumes = async () => {
    try {
      const res = await resumesApi.list();
      setResumes(res.items);
    } catch (err) {
      setError(getErrorMessage(err, "Could not load resumes."));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadResumes();
  }, []);

  const handleFileUpload = async (file: File | undefined) => {
    if (!file) return;
    setError(null);
    setSuccess(null);

    const lower = file.name.toLowerCase();
    if (!lower.endsWith(".pdf") && !lower.endsWith(".docx")) {
      setError("Unsupported file type. Please upload a .pdf or .docx resume.");
      return;
    }
    if (file.size === 0) {
      setError("Cannot upload an empty 0-byte file.");
      return;
    }
    if (file.size > MAX_MB * 1024 * 1024) {
      setError(`File exceeds the ${MAX_MB} MB upload limit.`);
      return;
    }

    setUploading(true);
    try {
      const created = await resumesApi.upload(file);
      setResumes((prev) => [created, ...prev]);
      setSuccess(`Parsed "${created.filename}" (${created.word_count} words, ${created.extracted_skills.length} catalog skills detected).`);
    } catch (err) {
      setError(getErrorMessage(err, "Resume upload failed."));
    } finally {
      setUploading(false);
    }
  };

  const handleDelete = async (id: string) => {
    setError(null);
    try {
      await resumesApi.remove(id);
      setResumes((prev) => prev.filter((r) => r.id !== id));
    } catch (err) {
      setError(getErrorMessage(err, "Could not delete resume."));
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Resume Upload &amp; Parser</h1>
        <p className="text-sm text-muted-foreground">
          Upload PDF or DOCX resumes (max {MAX_MB} MB). Raw binary files are discarded after secure text extraction by default.
        </p>
      </div>

      {error && <Alert variant="error">{error}</Alert>}
      {success && <Alert variant="success">{success}</Alert>}

      <Card className="border-2 border-dashed border-primary/30 bg-primary/5">
        <CardContent className="flex flex-col items-center justify-center py-10 text-center">
          <UploadCloud className="mb-3 h-10 w-10 text-primary" />
          <p className="text-sm font-semibold">Select a PDF or DOCX resume to parse</p>
          <p className="mt-1 text-xs text-muted-foreground">
            Validated via MIME, magic bytes (%PDF- / OpenXML ZIP), and PyMuPDF / python-docx extraction.
          </p>
          <label className="mt-4 inline-flex cursor-pointer items-center gap-2 rounded-lg bg-primary px-4 py-2 text-sm font-medium text-primary-foreground shadow-sm hover:bg-primary/90">
            {uploading ? <Loader2 className="h-4 w-4 animate-spin" /> : <FileText className="h-4 w-4" />}
            <span>{uploading ? "Parsing Resume..." : "Choose Resume File"}</span>
            <input
              type="file"
              accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
              className="hidden"
              disabled={uploading}
              onChange={(e) => {
                handleFileUpload(e.target.files?.[0]);
                e.target.value = "";
              }}
            />
          </label>
        </CardContent>
      </Card>

      {loading ? (
        <div className="space-y-3">
          <Skeleton className="h-28 w-full" />
          <Skeleton className="h-28 w-full" />
        </div>
      ) : resumes.length === 0 ? (
        <EmptyState
          icon={<FileText className="h-6 w-6" />}
          title="No resumes uploaded yet"
          description="Upload a PDF or DOCX resume above to extract technical skills and run job matching."
        />
      ) : (
        <div className="space-y-4">
          {resumes.map((r) => (
            <Card key={r.id}>
              <CardHeader className="flex flex-row items-start justify-between gap-4">
                <div className="min-w-0">
                  <CardTitle className="truncate">{r.filename}</CardTitle>
                  <CardDescription>
                    {formatBytes(r.file_size_bytes)} · {r.word_count} words · Retention: {r.retention_policy} ·{" "}
                    {formatDateTime(r.created_at)}
                  </CardDescription>
                </div>
                <div className="flex shrink-0 items-center gap-2">
                  <Button variant="outline" size="sm" asChild>
                    <Link to={`/analyze?resumeId=${r.id}`}>
                      <Sparkles className="h-3.5 w-3.5" />
                      Analyze
                    </Link>
                  </Button>
                  <Button
                    variant="ghost"
                    size="icon"
                    onClick={() => handleDelete(r.id)}
                    aria-label={`Delete ${r.filename}`}
                  >
                    <Trash2 className="h-4 w-4 text-destructive" />
                  </Button>
                </div>
              </CardHeader>
              <CardContent className="space-y-3">
                <div className="flex flex-wrap gap-1.5">
                  {r.extracted_skills.length > 0 ? (
                    r.extracted_skills.map((sk) => (
                      <Badge key={sk} variant="secondary">
                        {sk}
                      </Badge>
                    ))
                  ) : (
                    <span className="text-xs text-muted-foreground">No catalog skills detected.</span>
                  )}
                </div>
                <p className="text-xs text-muted-foreground">
                  {expandedId === r.id ? r.extracted_text : r.text_preview}
                </p>
                {r.extracted_text.length > 280 && (
                  <button
                    type="button"
                    onClick={() => setExpandedId(expandedId === r.id ? null : r.id)}
                    className="text-xs font-medium text-primary hover:underline"
                  >
                    {expandedId === r.id ? "Show less" : "Show full extracted text"}
                  </button>
                )}
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
