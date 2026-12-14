import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Briefcase,
  Calendar,
  CheckCircle2,
  Copy,
  Download,
  ExternalLink,
  FileText,
  Mail,
  Search,
  Send,
  Sparkles,
  Trash2,
  Trophy,
  XCircle,
} from "lucide-react";
import { getErrorMessage } from "@/services/api";
import { applicationsApi, emailsApi, tailoredResumesApi } from "@/services/studioApi";
import { useToast } from "@/hooks/useToast";
import { formatDateTime } from "@/lib/utils";
import type {
  ApplicationItem,
  ApplicationStatus,
  ApplicationSummaryCards,
  EmailDraft,
} from "@/types/studio";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Alert } from "@/components/ui/alert";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/common/EmptyState";
import { ApproveSendModal } from "@/components/studio/ApproveSendModal";

const STATUS_OPTIONS: { value: ApplicationStatus; label: string }[] = [
  { value: "draft", label: "Draft" },
  { value: "pending_approval", label: "Pending Approval" },
  { value: "applied", label: "Applied" },
  { value: "interview_scheduled", label: "Interview Scheduled" },
  { value: "rejected", label: "Rejected" },
  { value: "offer_received", label: "Offer Received" },
];

export function ApplicationTrackerPage() {
  const { toast } = useToast();
  const [summary, setSummary] = useState<ApplicationSummaryCards | null>(null);
  const [items, setItems] = useState<ApplicationItem[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [sortBy, setSortBy] = useState<"created_at" | "match_score" | "company_name" | "follow_up_date">("created_at");
  const [sortDir, setSortDir] = useState<"asc" | "desc">("desc");
  const [page, setPage] = useState(1);
  const pageSize = 10;

  const [sendDraft, setSendDraft] = useState<EmailDraft | null>(null);
  const [sending, setSending] = useState(false);

  const loadApplications = useCallback(async () => {
    try {
      const res = await applicationsApi.list({
        search,
        application_status: statusFilter,
        sort_by: sortBy,
        sort_dir: sortDir,
        page,
        page_size: pageSize,
      });
      setSummary(res.summary);
      setItems(res.items);
      setTotal(res.total);
    } catch (err) {
      setError(getErrorMessage(err, "Failed to load applications."));
    } finally {
      setLoading(false);
    }
  }, [search, statusFilter, sortBy, sortDir, page]);

  useEffect(() => {
    loadApplications();
  }, [loadApplications]);

  const handleStatusChange = async (id: string, nextStatus: ApplicationStatus) => {
    try {
      const updated = await applicationsApi.update(id, { application_status: nextStatus });
      setItems((prev) => prev.map((a) => (a.id === id ? updated : a)));
      toast({ title: "Application status updated", variant: "success" });
      loadApplications();
    } catch (err) {
      toast({ title: "Update failed", description: getErrorMessage(err), variant: "error" });
    }
  };

  const handleFollowUpChange = async (id: string, followUpDate: string) => {
    try {
      const updated = await applicationsApi.update(id, { follow_up_date: followUpDate || null });
      setItems((prev) => prev.map((a) => (a.id === id ? updated : a)));
      toast({ title: "Follow-up date scheduled", variant: "success" });
    } catch (err) {
      toast({ title: "Update failed", description: getErrorMessage(err), variant: "error" });
    }
  };

  const handleCopyEmail = async (emailDraftId: string | null) => {
    if (!emailDraftId) return;
    try {
      const draft = await emailsApi.get(emailDraftId);
      await navigator.clipboard.writeText(`Subject: ${draft.selected_subject}\n\n${draft.email_body}`);
      toast({ title: "Email copied to clipboard", variant: "success" });
    } catch (err) {
      toast({ title: "Could not copy email", description: getErrorMessage(err), variant: "error" });
    }
  };

  const handleOpenSend = async (emailDraftId: string | null) => {
    if (!emailDraftId) {
      toast({ title: "No email draft linked yet", description: "Generate an email draft in Studio first.", variant: "info" });
      return;
    }
    try {
      const draft = await emailsApi.get(emailDraftId);
      setSendDraft(draft);
    } catch (err) {
      toast({ title: "Could not load email draft", description: getErrorMessage(err), variant: "error" });
    }
  };

  const handleApproveAndSend = async (opts: {
    recipientEmail: string;
    subject: string;
    attachmentFormat: "pdf" | "docx";
    allowDuplicate: boolean;
  }) => {
    if (!sendDraft) return;
    setSending(true);
    try {
      await emailsApi.approveAndSend(sendDraft.id, {
        approved: true,
        recipient_email: opts.recipientEmail,
        subject: opts.subject,
        body: sendDraft.email_body,
        confirm_resume_id: sendDraft.tailored_resume_id,
        attachment_format: opts.attachmentFormat,
        allow_duplicate: opts.allowDuplicate,
      });
      setSendDraft(null);
      toast({ title: "Application sent", variant: "success" });
      loadApplications();
    } catch (err) {
      toast({ title: "Send failed", description: getErrorMessage(err), variant: "error" });
    } finally {
      setSending(false);
    }
  };

  const handleDelete = async (id: string) => {
    try {
      await applicationsApi.remove(id);
      toast({ title: "Application deleted", variant: "info" });
      loadApplications();
    } catch (err) {
      toast({ title: "Delete failed", description: getErrorMessage(err), variant: "error" });
    }
  };

  const kpiCards = summary
    ? [
        { label: "Total Jobs Analyzed", value: summary.total_jobs_analyzed, icon: Briefcase },
        { label: "Resumes Generated", value: summary.resumes_generated, icon: FileText },
        { label: "Emails Generated", value: summary.emails_generated, icon: Mail },
        { label: "Pending Approval", value: summary.pending_approval, icon: Send },
        { label: "Applications Sent", value: summary.applications_sent, icon: CheckCircle2 },
        { label: "Interviews Scheduled", value: summary.interviews_scheduled, icon: Calendar },
        { label: "Applications Rejected", value: summary.applications_rejected, icon: XCircle },
        { label: "Offers Received", value: summary.offers_received, icon: Trophy },
      ]
    : [];

  const totalPages = Math.max(1, Math.ceil(total / pageSize));

  if (loading) return <Skeleton className="h-72 w-full" />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Application Tracker</h1>
          <p className="text-sm text-muted-foreground">
            Track tailored resumes, HR emails, follow-ups, and application statuses across companies.
          </p>
        </div>
        <Button asChild>
          <Link to="/studio">
            <Sparkles className="h-4 w-4" />
            New Application
          </Link>
        </Button>
      </div>

      {error && <Alert variant="error">{error}</Alert>}

      {/* 8 Dashboard Cards */}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {kpiCards.map(({ label, value, icon: Icon }) => (
          <Card key={label}>
            <CardHeader className="flex flex-row items-center justify-between pb-1.5">
              <CardTitle className="text-xs font-medium text-muted-foreground">{label}</CardTitle>
              <Icon className="h-4 w-4 text-primary" />
            </CardHeader>
            <CardContent>
              <p className="text-2xl font-bold">{value}</p>
            </CardContent>
          </Card>
        ))}
      </div>

      {/* Search, Filter, Sort Bar */}
      <Card>
        <CardContent className="flex flex-col gap-3 pt-5 md:flex-row md:items-center">
          <div className="relative flex-1">
            <Search className="absolute left-3 top-3 h-4 w-4 text-muted-foreground" />
            <Input
              placeholder="Search company, role, HR name/email, or subject..."
              value={search}
              onChange={(e) => {
                setPage(1);
                setSearch(e.target.value);
              }}
              className="pl-9"
            />
          </div>
          <select
            value={statusFilter}
            onChange={(e) => {
              setPage(1);
              setStatusFilter(e.target.value);
            }}
            className="h-10 rounded-lg border border-input bg-background px-3 text-sm"
            aria-label="Filter by status"
          >
            <option value="">All Statuses</option>
            {STATUS_OPTIONS.map((s) => (
              <option key={s.value} value={s.value}>
                {s.label}
              </option>
            ))}
          </select>
          <select
            value={`${sortBy}:${sortDir}`}
            onChange={(e) => {
              const [col, dir] = e.target.value.split(":") as [typeof sortBy, typeof sortDir];
              setSortBy(col);
              setSortDir(dir);
            }}
            className="h-10 rounded-lg border border-input bg-background px-3 text-sm"
            aria-label="Sort applications"
          >
            <option value="created_at:desc">Newest First</option>
            <option value="created_at:asc">Oldest First</option>
            <option value="match_score:desc">Highest Match Score</option>
            <option value="company_name:asc">Company (A-Z)</option>
            <option value="follow_up_date:asc">Follow-up Date</option>
          </select>
        </CardContent>
      </Card>

      {items.length === 0 ? (
        <EmptyState
          icon={<Briefcase className="h-6 w-6" />}
          title="No applications match your filter"
          description="Generate a tailored resume and email in AI Application Studio or Bulk Processing."
          action={
            <Button asChild>
              <Link to="/studio">Open AI Application Studio</Link>
            </Button>
          }
        />
      ) : (
        <Card>
          <CardContent className="overflow-x-auto p-0">
            <table className="w-full text-left text-xs">
              <thead className="border-b bg-muted/40 text-muted-foreground">
                <tr>
                  <th className="px-4 py-3 font-semibold">Company &amp; Role</th>
                  <th className="px-4 py-3 font-semibold">HR Contact</th>
                  <th className="px-4 py-3 font-semibold">Match</th>
                  <th className="px-4 py-3 font-semibold">Resume &amp; Email</th>
                  <th className="px-4 py-3 font-semibold">Status</th>
                  <th className="px-4 py-3 font-semibold">Follow-up</th>
                  <th className="px-4 py-3 font-semibold">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {items.map((app) => (
                  <tr key={app.id} className="hover:bg-muted/20">
                    <td className="px-4 py-3">
                      <p className="font-semibold text-foreground">{app.company_name}</p>
                      <p className="text-muted-foreground">{app.job_role}</p>
                      <p className="text-[11px] text-muted-foreground">{formatDateTime(app.application_date)}</p>
                    </td>
                    <td className="px-4 py-3">
                      <p className="font-medium">{app.hr_name || "Hiring Team"}</p>
                      <p className="text-muted-foreground">{app.hr_email || "—"}</p>
                    </td>
                    <td className="px-4 py-3">
                      <Badge variant="default">{app.match_score.toFixed(1)}%</Badge>
                      <p className="mt-1 text-[11px] text-muted-foreground">
                        {app.required_skill_coverage_pct.toFixed(0)}% skills
                      </p>
                    </td>
                    <td className="max-w-[210px] px-4 py-3">
                      <p className="truncate font-mono text-[11px]">
                        v{app.resume_version} · {app.resume_filename}
                      </p>
                      <p className="truncate text-muted-foreground">{app.email_subject || "No email draft"}</p>
                    </td>
                    <td className="px-4 py-3">
                      <select
                        value={app.application_status}
                        onChange={(e) => handleStatusChange(app.id, e.target.value as ApplicationStatus)}
                        className="h-8 rounded border border-input bg-background px-2 text-xs"
                        aria-label={`Status for ${app.company_name}`}
                      >
                        {STATUS_OPTIONS.map((opt) => (
                          <option key={opt.value} value={opt.value}>
                            {opt.label}
                          </option>
                        ))}
                      </select>
                    </td>
                    <td className="px-4 py-3">
                      <input
                        type="date"
                        value={app.follow_up_date || ""}
                        onChange={(e) => handleFollowUpChange(app.id, e.target.value)}
                        className="h-8 rounded border border-input bg-background px-2 text-xs"
                        aria-label={`Follow-up date for ${app.company_name}`}
                      />
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex flex-wrap gap-1">
                        {app.tailored_resume_id && (
                          <>
                            <Button size="icon" variant="ghost" asChild title="View / Edit in Studio">
                              <Link to={`/studio/${app.tailored_resume_id}${app.email_draft_id ? `?emailId=${app.email_draft_id}` : ""}`}>
                                <ExternalLink className="h-3.5 w-3.5" />
                              </Link>
                            </Button>
                            <Button
                              size="icon"
                              variant="ghost"
                              title="Download Resume PDF"
                              onClick={() => tailoredResumesApi.downloadPdf(app.tailored_resume_id!, app.resume_filename)}
                            >
                              <Download className="h-3.5 w-3.5" />
                            </Button>
                          </>
                        )}
                        {app.email_draft_id && (
                          <>
                            <Button
                              size="icon"
                              variant="ghost"
                              title="Copy Email"
                              onClick={() => handleCopyEmail(app.email_draft_id)}
                            >
                              <Copy className="h-3.5 w-3.5" />
                            </Button>
                            {app.email_status !== "sent" && (
                              <Button
                                size="icon"
                                variant="ghost"
                                title="Approve & Send"
                                onClick={() => handleOpenSend(app.email_draft_id)}
                              >
                                <Send className="h-3.5 w-3.5 text-primary" />
                              </Button>
                            )}
                          </>
                        )}
                        <Button
                          size="icon"
                          variant="ghost"
                          title="Delete Application"
                          onClick={() => handleDelete(app.id)}
                        >
                          <Trash2 className="h-3.5 w-3.5 text-destructive" />
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
      )}

      {total > pageSize && (
        <div className="flex items-center justify-between text-xs text-muted-foreground">
          <span>
            Showing page {page} of {totalPages} ({total} applications)
          </span>
          <div className="flex gap-2">
            <Button size="sm" variant="outline" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>
              Previous
            </Button>
            <Button size="sm" variant="outline" disabled={page >= totalPages} onClick={() => setPage((p) => p + 1)}>
              Next
            </Button>
          </div>
        </div>
      )}

      {sendDraft && (
        <ApproveSendModal
          draft={sendDraft}
          open={true}
          sending={sending}
          onClose={() => setSendDraft(null)}
          onConfirmSend={handleApproveAndSend}
        />
      )}
    </div>
  );
}
