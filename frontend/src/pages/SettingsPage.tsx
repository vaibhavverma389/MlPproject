import { useEffect, useState } from "react";
import { CheckCircle2, Moon, ShieldCheck, Sun } from "lucide-react";
import { useTheme } from "@/hooks/useTheme";
import { useAuth } from "@/hooks/useAuth";
import { apiClient, authApi } from "@/services/api";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";

export function SettingsPage() {
  const { theme, setTheme } = useTheme();
  const { setUser } = useAuth();
  const [readyInfo, setReadyInfo] = useState<{ ready: boolean; model_version?: string; db?: boolean } | null>(null);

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

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Settings</h1>
        <p className="text-sm text-muted-foreground">Configure display appearance, privacy guarantees, and inspect API readiness.</p>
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
            Server logs never store full resume contents, passwords, or JWT bearer tokens.
          </p>
          <p className="flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 text-emerald-500" />
            Demographic and protected attributes are never extracted or weighted in matching scores.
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
