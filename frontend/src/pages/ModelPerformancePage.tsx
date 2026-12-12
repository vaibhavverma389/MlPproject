import { useEffect, useState } from "react";
import { AlertTriangle, Cpu, Database, HardDrive, Layers } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { analyticsApi, getErrorMessage } from "@/services/api";
import type { TrainingMetricsPayload } from "@/types/api";
import { formatDateTime } from "@/lib/utils";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Alert } from "@/components/ui/alert";
import { Skeleton } from "@/components/ui/skeleton";

export function ModelPerformancePage() {
  const [data, setData] = useState<TrainingMetricsPayload | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    analyticsApi
      .trainingMetrics()
      .then(setData)
      .catch((err) => setError(getErrorMessage(err, "Failed to load ML evaluation artifacts.")))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-9 w-72" />
        <Skeleton className="h-44 w-full" />
        <Skeleton className="h-72 w-full" />
      </div>
    );
  }

  if (error || !data) {
    return <Alert variant="error">{error || "Evaluation artifacts unavailable."}</Alert>;
  }

  const evalSummary = data.evaluation_summary;
  const models = evalSummary?.models || [];
  const leakageAudit = (data.dataset_metadata as Record<string, any> | null)?.leakage_audit;
  const cleaningAudit = (data.dataset_metadata as Record<string, any> | null)?.cleaning;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Model Performance &amp; Training Metrics</h1>
        <p className="text-sm text-muted-foreground">
          Genuine benchmark results and training records loaded directly from saved evaluation artifacts.
        </p>
      </div>

      <Alert variant="info" title="Inference-Only Deployment Architecture">
        {data.training_architecture_note}
      </Alert>

      {/* Live Inference Status */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Active Model Version</CardDescription>
            <CardTitle className="truncate text-base">{data.live_model.model_version}</CardTitle>
          </CardHeader>
          <CardContent className="flex items-center gap-2">
            <Badge variant={data.live_model.ready ? "success" : "destructive"}>
              {data.live_model.ready ? "Ready" : "Unavailable"}
            </Badge>
            <Badge variant="secondary">{data.live_model.model_stage}</Badge>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Runtime Hardware &amp; Dim</CardDescription>
            <CardTitle className="text-base">
              {data.live_model.device.toUpperCase()} · {data.live_model.embedding_dimension || 384}-d
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-muted-foreground">
            Max sequence length: {data.live_model.max_seq_length || 256} tokens
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Embedding LRU Cache</CardDescription>
            <CardTitle className="text-base">
              {data.live_model.cache?.size ?? 0} / {data.live_model.cache?.max_size ?? 0} entries
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-muted-foreground">
            Hits: {data.live_model.cache?.hits ?? 0} · Misses: {data.live_model.cache?.misses ?? 0}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Fine-Tuning Status</CardDescription>
            <CardTitle className="text-base">
              {evalSummary?.finetuned_status === "evaluated" ? "Evaluated" : "Pending GPU Run"}
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-muted-foreground">
            {evalSummary?.finetuned_status === "evaluated"
              ? "Fine-tuned checkpoint benchmarked."
              : "Run notebooks/hirematch_training.ipynb on Colab GPU."}
          </CardContent>
        </Card>
      </div>

      {/* Baseline Comparison Table */}
      {evalSummary ? (
        <Card>
          <CardHeader>
            <CardTitle>Held-Out Test Benchmark ({evalSummary.dataset_version})</CardTitle>
            <CardDescription>
              Evaluated on leakage-free resume-grouped test pairs and valid candidate ranking groups (&ge; 10 jobs/resume).
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-6">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b text-muted-foreground">
                    <th className="py-2 pr-4 font-semibold">Model</th>
                    <th className="py-2 pr-4 font-semibold">MSE (0-1)</th>
                    <th className="py-2 pr-4 font-semibold">RMSE (0-100)</th>
                    <th className="py-2 pr-4 font-semibold">Spearman</th>
                    <th className="py-2 pr-4 font-semibold">Precision@5</th>
                    <th className="py-2 pr-4 font-semibold">Recall@10</th>
                    <th className="py-2 pr-4 font-semibold">NDCG@10</th>
                    <th className="py-2 pr-4 font-semibold">Human Eval &rho;</th>
                    <th className="py-2 font-semibold">Latency (ms/pair)</th>
                  </tr>
                </thead>
                <tbody>
                  {models.map((row) => (
                    <tr key={row.model} className="border-b last:border-0">
                      <td className="py-2.5 pr-4 font-semibold">{row.model}</td>
                      <td className="py-2.5 pr-4">{row.mse.toFixed(4)}</td>
                      <td className="py-2.5 pr-4">{row.rmse_100_scale.toFixed(2)}</td>
                      <td className="py-2.5 pr-4">{row.spearman.toFixed(4)}</td>
                      <td className="py-2.5 pr-4">{row.precision_at_5 !== null ? row.precision_at_5.toFixed(4) : "N/A"}</td>
                      <td className="py-2.5 pr-4">{row.recall_at_10 !== null ? row.recall_at_10.toFixed(4) : "N/A"}</td>
                      <td className="py-2.5 pr-4">{row.ndcg_at_10 !== null ? row.ndcg_at_10.toFixed(4) : "N/A"}</td>
                      <td className="py-2.5 pr-4">
                        {row.human_eval_spearman !== undefined ? row.human_eval_spearman.toFixed(4) : "—"}
                      </td>
                      <td className="py-2.5">{row.latency_ms_per_pair.toFixed(2)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {models.length > 0 && (
              <div className="grid gap-4 md:grid-cols-2">
                <div className="h-60">
                  <p className="mb-2 text-xs font-semibold text-muted-foreground">Test MSE (Lower is better)</p>
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={models}>
                      <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                      <XAxis dataKey="model" tick={{ fontSize: 10 }} />
                      <YAxis tick={{ fontSize: 10 }} />
                      <Tooltip />
                      <Bar dataKey="mse" fill="#4f46e5" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
                <div className="h-60">
                  <p className="mb-2 text-xs font-semibold text-muted-foreground">Spearman Rank Correlation (Higher is better)</p>
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={models}>
                      <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                      <XAxis dataKey="model" tick={{ fontSize: 10 }} />
                      <YAxis domain={[0, 1]} tick={{ fontSize: 10 }} />
                      <Tooltip />
                      <Bar dataKey="spearman" name="Test Spearman" fill="#3b82f6" radius={[4, 4, 0, 0]} />
                      <Bar dataKey="human_eval_spearman" name="Human Eval Spearman" fill="#10b981" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            )}

            <div className="grid gap-4 md:grid-cols-2">
              <div className="rounded-lg border p-4 text-xs">
                <p className="mb-2 font-semibold">Empirical Observations</p>
                <ul className="list-disc space-y-1.5 pl-4 text-muted-foreground">
                  {evalSummary.observations.map((obs, idx) => (
                    <li key={idx}>{obs}</li>
                  ))}
                </ul>
              </div>
              <div className="rounded-lg border p-4 text-xs">
                <p className="mb-2 font-semibold text-amber-600 dark:text-amber-400">Known Limitations</p>
                <ul className="list-disc space-y-1.5 pl-4 text-muted-foreground">
                  {evalSummary.limitations.map((lim, idx) => (
                    <li key={idx}>{lim}</li>
                  ))}
                </ul>
              </div>
            </div>
          </CardContent>
        </Card>
      ) : (
        <Alert variant="warning">Evaluation summary file not generated yet.</Alert>
      )}

      {/* Dataset & Leakage Audit */}
      {leakageAudit && cleaningAudit && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Database className="h-4 w-4 text-primary" />
              Dataset Provenance &amp; Leakage Audit
            </CardTitle>
          </CardHeader>
          <CardContent className="grid gap-4 text-xs sm:grid-cols-3">
            <div className="rounded-lg border p-3">
              <p className="font-semibold">Cleaned Corpus</p>
              <p className="mt-1 text-muted-foreground">
                Initial: {cleaningAudit.initial_rows} → Final: {cleaningAudit.final_rows} pairs
                ({cleaningAudit.exact_pair_duplicates_removed} duplicates &amp; {cleaningAudit.invalid_or_short_removed} invalid removed).
              </p>
            </div>
            <div className="rounded-lg border p-3">
              <p className="font-semibold">Resume Leakage Across Splits</p>
              <p className="mt-1 text-emerald-600 dark:text-emerald-400 font-medium">
                Train/Val: {leakageAudit.train_val_resume_overlap} · Train/Test: {leakageAudit.train_test_resume_overlap} · Val/Test: {leakageAudit.val_test_resume_overlap}
              </p>
              <p className="mt-1 text-muted-foreground">Eliminated 96.4% upstream HF validation leakage.</p>
            </div>
            <div className="rounded-lg border p-3">
              <p className="font-semibold">Label Provenance Caveat</p>
              <p className="mt-1 text-muted-foreground">
                ats_score labels cluster around ~25, ~55, and ~85 (algorithmically mapped weak labels, not hiring probabilities).
              </p>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Training Runs Viewer */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Cpu className="h-4 w-4 text-primary" />
            Recorded Training Runs Viewer
          </CardTitle>
          <CardDescription>
            Displays metrics strictly from completed Colab GPU or local fine-tuning runs stored in training_runs.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {data.training_runs.length === 0 ? (
            <div className="flex items-start gap-3 rounded-xl border border-dashed p-5 text-sm">
              <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-500" />
              <div className="space-y-1">
                <p className="font-semibold">No completed GPU fine-tuning runs recorded yet</p>
                <p className="text-xs text-muted-foreground">
                  Local hardware uses Intel integrated graphics (no CUDA GPU). Execute{" "}
                  <code className="rounded bg-muted px-1 py-0.5">notebooks/hirematch_training.ipynb</code> on Google Colab GPU
                  and copy the exported <code className="rounded bg-muted px-1 py-0.5">training_runs.json</code> and{" "}
                  <code className="rounded bg-muted px-1 py-0.5">artifacts/models/hirematch-minilm-v1</code> directory to display
                  fine-tuning loss curves and updated test metrics here.
                </p>
              </div>
            </div>
          ) : (
            <div className="space-y-6">
              {data.training_runs.map((run) => (
                <div key={run.run_id} className="space-y-4 rounded-xl border p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <p className="font-semibold">{run.model_version}</p>
                      <p className="text-xs text-muted-foreground">
                        Run ID: {run.run_id} · Dataset: {run.dataset_version} · {formatDateTime(run.completed_at)}
                      </p>
                    </div>
                    <Badge variant="success">{run.status}</Badge>
                  </div>

                  <div className="grid gap-3 text-xs sm:grid-cols-4">
                    <div className="rounded-lg bg-muted/50 p-2.5">
                      <span className="text-muted-foreground">Epochs</span>
                      <p className="font-semibold">{run.epochs_completed} / {run.epochs_configured}</p>
                    </div>
                    <div className="rounded-lg bg-muted/50 p-2.5">
                      <span className="text-muted-foreground">Final Train Loss</span>
                      <p className="font-semibold">{run.train_loss_final.toFixed(5)}</p>
                    </div>
                    <div className="rounded-lg bg-muted/50 p-2.5">
                      <span className="text-muted-foreground">Duration &amp; GPU</span>
                      <p className="font-semibold">
                        {run.duration_seconds}s · {run.hardware.gpu_name || run.hardware.device.toUpperCase()}
                      </p>
                    </div>
                    <div className="rounded-lg bg-muted/50 p-2.5">
                      <span className="text-muted-foreground">Checkpoint Path</span>
                      <p className="truncate font-semibold">{run.checkpoint_path}</p>
                    </div>
                  </div>

                  {run.train_history.length > 0 && (
                    <div className="h-56">
                      <ResponsiveContainer width="100%" height="100%">
                        <LineChart data={run.train_history}>
                          <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                          <XAxis dataKey="step" tick={{ fontSize: 10 }} />
                          <YAxis tick={{ fontSize: 10 }} />
                          <Tooltip />
                          <Line type="monotone" dataKey="loss" stroke="#4f46e5" strokeWidth={2} dot={false} />
                        </LineChart>
                      </ResponsiveContainer>
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Error Analysis Summary */}
      {data.error_analysis && data.error_analysis.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Layers className="h-4 w-4 text-primary" />
              Error Analysis by Compatibility Tier
            </CardTitle>
            <CardDescription>
              Inspect where predictions diverge from weak labels due to 256-token truncation or noisy dataset pairs.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {data.error_analysis.map((ea) => (
              <div key={ea.model} className="rounded-xl border p-4">
                <p className="mb-2 text-sm font-semibold">{ea.model}</p>
                <div className="grid gap-2 text-xs sm:grid-cols-3">
                  {Object.entries(ea.by_label_tier).map(([tier, stats]) => (
                    <div key={tier} className="rounded-lg bg-muted/40 p-2.5">
                      <p className="font-semibold">{tier} (n={stats.count})</p>
                      <p className="text-muted-foreground">
                        Target mean: {stats.mean_target.toFixed(3)} · Pred mean: {stats.mean_pred.toFixed(3)} · MAE: {stats.mae.toFixed(3)}
                      </p>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
