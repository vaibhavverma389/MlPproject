import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ExternalLink, Mail, RefreshCw, Send, Sparkles } from "lucide-react";
import { getErrorMessage } from "@/services/api";
import { emailsApi } from "@/services/studioApi";
import { useToast } from "@/hooks/useToast";
import { formatDateTime } from "@/lib/utils";
import type { EmailDraft } from "@/types/studio";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Alert } from "@/components/ui/alert";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/common/EmptyState";
import { CopyButton } from "@/components/common/CopyButton";
import { ApproveSendModal } from "@/components/studio/ApproveSendModal";

export function EmailDraftsPage() {
  const { toast } = useToast();
  const [drafts, setDrafts] = useState<EmailDraft[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [activeSendDraft, setActiveSendDraft] = useState<EmailDraft | null>(null);
  const [sending, setSending] = useState(false);
  const [regenId, setRegenId] = useState<string | null>(null);

  const loadDrafts = () => {
    emailsApi
      .list()
      .then((res) => setDrafts(res.items))
      .catch((err) => setError(getErrorMessage(err, "Failed to load email drafts.")))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadDrafts();
  }, []);

  const handleRegenerate = async (id: string) => {
    setRegenId(id);
    try {
      const updated = await emailsApi.regenerate(id, {});
      setDrafts((prev) => prev.map((d) => (d.id === id ? updated : d)));
      toast({ title: "Email regenerated", variant: "success" });
    } catch (err) {
      toast({ title: "Regeneration failed", description: getErrorMessage(err), variant: "error" });
    } finally {
      setRegenId(null);
    }
  };

  const handleApproveAndSend = async (opts: {
    recipientEmail: string;
    subject: string;
    attachmentFormat: "pdf" | "docx";
    allowDuplicate: boolean;
  }) => {
    if (!activeSendDraft) return;
    setSending(true);
    try {
      const sent = await emailsApi.approveAndSend(activeSendDraft.id, {
        approved: true,
        recipient_email: opts.recipientEmail,
        subject: opts.subject,
        body: activeSendDraft.email_body,
        confirm_resume_id: activeSendDraft.tailored_resume_id,
        attachment_format: opts.attachmentFormat,
        allow_duplicate: opts.allowDuplicate,
      });
      setDrafts((prev) => prev.map((d) => (d.id === sent.id ? sent : d)));
      setActiveSendDraft(null);
      toast({
        title: "Email Sent",
        description: `Sent to ${sent.hr_email} with ${sent.attachment_filename}.`,
        variant: "success",
      });
    } catch (err) {
      toast({ title: "Send failed", description: getErrorMessage(err), variant: "error" });
    } finally {
      setSending(false);
    }
  };

  const filtered = drafts.filter(
    (d) =>
      d.company_name.toLowerCase().includes(search.toLowerCase()) ||
      d.job_role.toLowerCase().includes(search.toLowerCase()) ||
      d.selected_subject.toLowerCase().includes(search.toLowerCase()) ||
      d.hr_email.toLowerCase().includes(search.toLowerCase())
  );

  if (loading) return <Skeleton className="h-64 w-full" />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">HR Email Drafts</h1>
          <p className="text-sm text-muted-foreground">
            Review personalized HR application emails and explicitly approve before sending with your tailored resume attached.
          </p>
        </div>
        <Button asChild>
          <Link to="/studio">
            <Sparkles className="h-4 w-4" />
            Create New Draft
          </Link>
        </Button>
      </div>

      {error && <Alert variant="error">{error}</Alert>}

      <Input
        placeholder="Filter drafts by company, role, subject, or HR email..."
        value={search}
        onChange={(e) => setSearch(e.target.value)}
      />

      {filtered.length === 0 ? (
        <EmptyState
          icon={<Mail className="h-6 w-6" />}
          title="No HR email drafts yet"
          description="Generate a tailored application in the AI Application Studio to create personalized HR emails."
          action={
            <Button asChild>
              <Link to="/studio">Open AI Application Studio</Link>
            </Button>
          }
        />
      ) : (
        <div className="space-y-4">
          {filtered.map((draft) => (
            <Card key={draft.id}>
              <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                <div className="min-w-0 space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <CardTitle>{draft.selected_subject}</CardTitle>
                    <Badge
                      variant={
                        draft.status === "sent"
                          ? "success"
                          : draft.status === "failed"
                          ? "destructive"
                          : "warning"
                      }
                    >
                      {draft.status === "sent"
                        ? "Sent"
                        : draft.status === "failed"
                        ? "Failed"
                        : "Pending Approval"}
                    </Badge>
                  </div>
                  <CardDescription>
                    {draft.company_name} · {draft.job_role} · To: {draft.hr_email || "No HR email set"} · Attachment:{" "}
                    <span className="font-mono">{draft.attachment_filename}</span> · {formatDateTime(draft.updated_at)}
                  </CardDescription>
                </div>

                <div className="flex flex-wrap gap-2">
                  <CopyButton text={`Subject: ${draft.selected_subject}\n\n${draft.email_body}`} />
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={draft.status === "sent" || regenId === draft.id}
                    onClick={() => handleRegenerate(draft.id)}
                  >
                    <RefreshCw className={`h-3.5 w-3.5 ${regenId === draft.id ? "animate-spin" : ""}`} />
                    Regenerate
                  </Button>
                  <Button size="sm" variant="outline" asChild>
                    <Link to={`/studio/${draft.tailored_resume_id}?emailId=${draft.id}`}>
                      <ExternalLink className="h-3.5 w-3.5" />
                      Edit
                    </Link>
                  </Button>
                  <Button
                    size="sm"
                    disabled={draft.status === "sent"}
                    onClick={() => setActiveSendDraft(draft)}
                  >
                    <Send className="h-3.5 w-3.5" />
                    {draft.status === "sent" ? "Sent" : "Approve & Send"}
                  </Button>
                </div>
              </CardHeader>
              <CardContent className="space-y-2">
                <p className="whitespace-pre-wrap rounded-lg border bg-muted/30 p-3 text-xs text-muted-foreground">
                  {draft.email_body}
                </p>
                {draft.last_error && <Alert variant="error">{draft.last_error}</Alert>}
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {activeSendDraft && (
        <ApproveSendModal
          draft={activeSendDraft}
          open={true}
          sending={sending}
          onClose={() => setActiveSendDraft(null)}
          onConfirmSend={handleApproveAndSend}
        />
      )}
    </div>
  );
}
