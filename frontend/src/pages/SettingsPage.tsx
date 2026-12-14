import { useEffect, useState } from "react";
import { CheckCircle2, Loader2, Mail, Moon, Save, ShieldCheck, Sun } from "lucide-react";
import { useTheme } from "@/hooks/useTheme";
import { useAuth } from "@/hooks/useAuth";
import { useToast } from "@/hooks/useToast";
import { apiClient, authApi, getErrorMessage } from "@/services/api";
import { emailsApi } from "@/services/studioApi";
import type { EmailProviderSettings } from "@/types/studio";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

export function SettingsPage() {
  const { theme, setTheme } = useTheme();
  const { setUser } = useAuth();
  const { toast } = useToast();
  const [readyInfo, setReadyInfo] = useState<{ ready: boolean; model_version?: string; db?: boolean } | null>(null);

  const [emailCfg, setEmailCfg] = useState<EmailProviderSettings | null>(null);
  const [smtpPassword, setSmtpPassword] = useState("");
  const [gmailRefreshToken, setGmailRefreshToken] = useState("");
  const [savingEmailCfg, setSavingEmailCfg] = useState(false);

  useEffect(() => {
    apiClient
      .get("/ready")
      .then((r) =>
        setReadyInfo({
          ready: Boolean(r.data?.ready),
          model_version: r.data?.ml_model?.model_version,
          db: Boolean(r.data?.database?.connected),
        })
      )
      .catch(() => setReadyInfo({ ready: false }));

    emailsApi
      .getSettings()
      .then(setEmailCfg)
      .catch(() => {});
  }, []);

  const updateTheme = async (next: "light" | "dark" | "system") => {
    setTheme(next);
    try {
      const updated = await authApi.updateMe({ theme_preference: next });
      setUser(updated);
    } catch {
      // Theme still persists locally even if offline
    }
  };

  const saveEmailProvider = async () => {
    if (!emailCfg) return;
    setSavingEmailCfg(true);
    try {
      const updated = await emailsApi.updateSettings({
        provider: emailCfg.provider,
        smtp_host: emailCfg.smtp_host,
        smtp_port: emailCfg.smtp_port,
        smtp_username: emailCfg.smtp_username,
        smtp_password: smtpPassword || undefined,
        smtp_use_tls: emailCfg.smtp_use_tls,
        smtp_use_ssl: emailCfg.smtp_use_ssl,
        from_email: emailCfg.from_email,
        from_name: emailCfg.from_name,
        gmail_sender_email: emailCfg.gmail_sender_email,
        gmail_refresh_token: gmailRefreshToken || undefined,
      });
      setEmailCfg(updated);
      setSmtpPassword("");
      setGmailRefreshToken("");
      toast({ title: "Email delivery settings saved securely", variant: "success" });
    } catch (err) {
      toast({ title: "Failed to save email settings", description: getErrorMessage(err), variant: "error" });
    } finally {
      setSavingEmailCfg(false);
    }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Settings</h1>
        <p className="text-sm text-muted-foreground">
          Configure appearance, encrypted email sending credentials, privacy guarantees, and inspect API readiness.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Appearance</CardTitle>
          <CardDescription>Choose Light, Dark, or follow your OS preference.</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-wrap gap-2">
          <Button variant={theme === "light" ? "default" : "outline"} onClick={() => updateTheme("light")}>
            <Sun className="h-4 w-4" />
            Light
          </Button>
          <Button variant={theme === "dark" ? "default" : "outline"} onClick={() => updateTheme("dark")}>
            <Moon className="h-4 w-4" />
            Dark
          </Button>
          <Button variant={theme === "system" ? "default" : "outline"} onClick={() => updateTheme("system")}>
            System
          </Button>
        </CardContent>
      </Card>

      {emailCfg && (
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between gap-2">
              <div>
                <CardTitle className="flex items-center gap-2">
                  <Mail className="h-5 w-5 text-primary" />
                  Email Delivery Provider (SMTP / Gmail OAuth)
                </CardTitle>
                <CardDescription>
                  Credentials are encrypted at rest on the backend. Emails are only sent after explicit approval.
                </CardDescription>
              </div>
              <Badge variant={emailCfg.configured ? "success" : "warning"}>
                {emailCfg.configured ? `Configured (${emailCfg.source})` : "Not Configured"}
              </Badge>
            </div>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex gap-2">
              <Button
                type="button"
                size="sm"
                variant={emailCfg.provider === "smtp" ? "default" : "outline"}
                onClick={() => setEmailCfg({ ...emailCfg, provider: "smtp" })}
              >
                SMTP (Gmail App Password / Custom)
              </Button>
              <Button
                type="button"
                size="sm"
                variant={emailCfg.provider === "gmail_oauth" ? "default" : "outline"}
                onClick={() => setEmailCfg({ ...emailCfg, provider: "gmail_oauth" })}
              >
                Gmail OAuth2
              </Button>
            </div>

            {emailCfg.provider === "smtp" ? (
              <div className="grid gap-3 sm:grid-cols-2">
                <div className="space-y-1">
                  <Label className="text-xs">SMTP Host</Label>
                  <Input
                    placeholder="smtp.gmail.com"
                    value={emailCfg.smtp_host}
                    onChange={(e) => setEmailCfg({ ...emailCfg, smtp_host: e.target.value })}
                  />
                </div>
                <div className="space-y-1">
                  <Label className="text-xs">SMTP Port</Label>
                  <Input
                    type="number"
                    value={emailCfg.smtp_port}
                    onChange={(e) => setEmailCfg({ ...emailCfg, smtp_port: Number(e.target.value) || 587 })}
                  />
                </div>
                <div className="space-y-1">
                  <Label className="text-xs">SMTP Username</Label>
                  <Input
                    placeholder="you@gmail.com"
                    value={emailCfg.smtp_username}
                    onChange={(e) => setEmailCfg({ ...emailCfg, smtp_username: e.target.value })}
                  />
                </div>
                <div className="space-y-1">
                  <Label className="text-xs">
                    SMTP App Password {emailCfg.has_smtp_password ? "(saved — leave blank to keep)" : ""}
                  </Label>
                  <Input
                    type="password"
                    placeholder="••••••••••••"
                    value={smtpPassword}
                    onChange={(e) => setSmtpPassword(e.target.value)}
                  />
                </div>
                <div className="space-y-1">
                  <Label className="text-xs">From Email</Label>
                  <Input
                    type="email"
                    placeholder="you@gmail.com"
                    value={emailCfg.from_email}
                    onChange={(e) => setEmailCfg({ ...emailCfg, from_email: e.target.value })}
                  />
                </div>
                <div className="space-y-1">
                  <Label className="text-xs">Sender Display Name</Label>
                  <Input
                    placeholder="Vaibhav Verma"
                    value={emailCfg.from_name}
                    onChange={(e) => setEmailCfg({ ...emailCfg, from_name: e.target.value })}
                  />
                </div>
              </div>
            ) : (
              <div className="grid gap-3 sm:grid-cols-2">
                <div className="space-y-1">
                  <Label className="text-xs">Gmail Sender Email</Label>
                  <Input
                    type="email"
                    placeholder="you@gmail.com"
                    value={emailCfg.gmail_sender_email}
                    onChange={(e) => setEmailCfg({ ...emailCfg, gmail_sender_email: e.target.value })}
                  />
                </div>
                <div className="space-y-1">
                  <Label className="text-xs">
                    OAuth Refresh Token {emailCfg.has_gmail_refresh_token ? "(saved — leave blank to keep)" : ""}
                  </Label>
                  <Input
                    type="password"
                    placeholder="1//0g..."
                    value={gmailRefreshToken}
                    onChange={(e) => setGmailRefreshToken(e.target.value)}
                  />
                </div>
              </div>
            )}

            <Button onClick={saveEmailProvider} disabled={savingEmailCfg}>
              {savingEmailCfg ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
              Save Email Provider Settings
            </Button>
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <ShieldCheck className="h-5 w-5 text-emerald-500" />
            Privacy &amp; Ethical Scoring Policy
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-2 text-xs text-muted-foreground">
          <p className="flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 text-emerald-500" />
            Raw uploaded PDF/DOCX binaries are discarded after text extraction unless retention is explicitly enabled.
          </p>
          <p className="flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 text-emerald-500" />
            Personal contact data is stripped before external AI API calls and hydrated locally on the backend.
          </p>
          <p className="flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 text-emerald-500" />
            Server logs never store full resume contents, passwords, SMTP secrets, or JWT bearer tokens.
          </p>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Backend Readiness Status</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-wrap items-center gap-3 text-xs">
          <Badge variant={readyInfo?.ready ? "success" : "destructive"}>
            {readyInfo?.ready ? "API Ready" : "Not Ready"}
          </Badge>
          <span>Database: {readyInfo?.db ? "Connected" : "Unavailable"}</span>
          <span>Model: {readyInfo?.model_version || "Unavailable"}</span>
        </CardContent>
      </Card>
    </div>
  );
}
