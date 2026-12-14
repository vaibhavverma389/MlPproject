import { useState } from "react";
import { AlertTriangle, FileCheck, Loader2, Send, X } from "lucide-react";
import type { EmailDraft } from "@/types/studio";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";

export function ApproveSendModal({
  draft,
  open,
  sending,
  onClose,
  onConfirmSend,
}: {
  draft: EmailDraft;
  open: boolean;
  sending: boolean;
  onClose: () => void;
  onConfirmSend: (opts: {
    recipientEmail: string;
    subject: string;
    attachmentFormat: "pdf" | "docx";
    allowDuplicate: boolean;
  }) => Promise<void>;
}) {
  const [recipientEmail, setRecipientEmail] = useState(draft.hr_email || "");
  const [subject, setSubject] = useState(draft.selected_subject || "");
  const [attachmentFormat, setAttachmentFormat] = useState<"pdf" | "docx">("pdf");
  const [allowDuplicate, setAllowDuplicate] = useState(false);
  const [confirmed, setConfirmed] = useState(false);

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
      <div className="w-full max-w-lg rounded-2xl border bg-card p-6 shadow-xl">
        <div className="flex items-start justify-between gap-3">
          <div>
            <h3 className="text-lg font-bold">Approve &amp; Send Application Email</h3>
            <p className="text-xs text-muted-foreground">
              Verify the recipient, subject, and exact company-specific resume attachment before sending.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-md p-1 text-muted-foreground hover:bg-muted"
            aria-label="Close modal"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="mt-4 space-y-4">
          <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/5 p-3 text-xs">
            <div className="flex items-center gap-2 font-semibold text-emerald-700 dark:text-emerald-300">
              <FileCheck className="h-4 w-4" />
              Verified Company Attachment Lock
            </div>
            <p className="mt-1 text-muted-foreground">
              Company: <strong className="text-foreground">{draft.company_name}</strong> · Role:{" "}
              <strong className="text-foreground">{draft.job_role}</strong>
            </p>
            <p className="mt-1 font-mono text-[11px] text-foreground">
              {draft.attachment_filename.replace(/\.(pdf|docx)$/i, "")}.{attachmentFormat}
            </p>
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="send-recipient">Recipient HR Email</Label>
            <Input
              id="send-recipient"
              type="email"
              placeholder="recruiter@company.com"
              value={recipientEmail}
              onChange={(e) => setRecipientEmail(e.target.value)}
            />
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="send-subject">Email Subject</Label>
            <Input
              id="send-subject"
              value={subject}
              onChange={(e) => setSubject(e.target.value)}
            />
          </div>

          <div className="flex items-center justify-between gap-3">
            <Label>Attachment Format</Label>
            <div className="flex gap-2">
              <Button
                type="button"
                size="sm"
                variant={attachmentFormat === "pdf" ? "default" : "outline"}
                onClick={() => setAttachmentFormat("pdf")}
              >
                PDF
              </Button>
              <Button
                type="button"
                size="sm"
                variant={attachmentFormat === "docx" ? "default" : "outline"}
                onClick={() => setAttachmentFormat("docx")}
              >
                DOCX
              </Button>
            </div>
          </div>

          <div className="rounded-lg border bg-muted/40 p-3 text-xs">
            <div className="mb-1 flex items-center justify-between">
              <span className="font-semibold">Message Preview</span>
              <Badge variant="secondary">{draft.word_count} words</Badge>
            </div>
            <p className="max-h-32 overflow-y-auto whitespace-pre-wrap text-muted-foreground">{draft.email_body}</p>
          </div>

          {draft.status === "failed" && (
            <label className="flex items-center gap-2 text-xs text-amber-600 dark:text-amber-400">
              <input
                type="checkbox"
                checked={allowDuplicate}
                onChange={(e) => setAllowDuplicate(e.target.checked)}
              />
              <span>Retry / allow sending even if previously attempted</span>
            </label>
          )}

          <label className="flex items-start gap-2 rounded-lg border border-amber-500/30 bg-amber-500/5 p-3 text-xs">
            <input
              type="checkbox"
              className="mt-0.5"
              checked={confirmed}
              onChange={(e) => setConfirmed(e.target.checked)}
            />
            <span>
              <AlertTriangle className="mr-1 inline h-3.5 w-3.5 text-amber-500" />
              I have reviewed the tailored resume and email content and explicitly approve sending it to{" "}
              <strong>{recipientEmail || "this recipient"}</strong>.
            </span>
          </label>
        </div>

        <div className="mt-5 flex justify-end gap-2">
          <Button type="button" variant="outline" onClick={onClose} disabled={sending}>
            Cancel
          </Button>
          <Button
            type="button"
            disabled={sending || !confirmed || !recipientEmail.trim() || !subject.trim()}
            onClick={() =>
              onConfirmSend({
                recipientEmail: recipientEmail.trim(),
                subject: subject.trim(),
                attachmentFormat,
                allowDuplicate,
              })
            }
          >
            {sending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
            Approve &amp; Send Now
          </Button>
        </div>
      </div>
    </div>
  );
}
