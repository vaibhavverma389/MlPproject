import { ArrowRight, CheckCircle2, MinusCircle, PlusCircle } from "lucide-react";
import type { ResumeComparisonMetrics } from "@/types/studio";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { ScoreDisclaimerBanner } from "@/components/common/ScoreDisclaimerBanner";

export function BeforeAfterComparisonView({ comparison }: { comparison: ResumeComparisonMetrics }) {
  const deltaSign = comparison.similarity_delta_pct >= 0 ? "+" : "";
  const covDelta = Number(
    (comparison.after_required_coverage_pct - comparison.before_required_coverage_pct).toFixed(1)
  );

  return (
    <div className="space-y-4">
      <ScoreDisclaimerBanner text={comparison.interpretation_disclaimer} />

      <div className="grid gap-4 sm:grid-cols-2">
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Sentence-BERT Similarity (Before → After)</CardDescription>
            <CardTitle className="flex items-center gap-2 text-2xl font-bold">
              <span className="text-muted-foreground">{comparison.original_similarity_pct.toFixed(1)}%</span>
              <ArrowRight className="h-4 w-4 text-primary" />
              <span className="text-primary">{comparison.tailored_similarity_pct.toFixed(1)}%</span>
              <Badge variant={comparison.similarity_delta_pct >= 0 ? "success" : "warning"}>
                {deltaSign}
                {comparison.similarity_delta_pct.toFixed(1)}%
              </Badge>
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-muted-foreground">
            Model: {comparison.model_version || "Sentence-BERT"} · Recalculated on tailored text
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Required Keyword Coverage (Before → After)</CardDescription>
            <CardTitle className="flex items-center gap-2 text-2xl font-bold">
              <span className="text-muted-foreground">{comparison.before_required_coverage_pct.toFixed(1)}%</span>
              <ArrowRight className="h-4 w-4 text-emerald-500" />
              <span className="text-emerald-600 dark:text-emerald-400">
                {comparison.after_required_coverage_pct.toFixed(1)}%
              </span>
              <Badge variant={covDelta >= 0 ? "success" : "secondary"}>
                {covDelta >= 0 ? "+" : ""}
                {covDelta}%
              </Badge>
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-muted-foreground">
            {comparison.after_matched_skills.length} verified skills matched after tailoring
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm">Skills Prioritized &amp; Projects Selected</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-xs">
            <div>
              <p className="mb-1.5 font-semibold text-muted-foreground">Skills Prioritized</p>
              <div className="flex flex-wrap gap-1.5">
                {comparison.skills_prioritized.length > 0 ? (
                  comparison.skills_prioritized.map((s) => (
                    <Badge key={s} variant="default">
                      {s}
                    </Badge>
                  ))
                ) : (
                  <span className="text-muted-foreground">None</span>
                )}
              </div>
            </div>
            <div>
              <p className="mb-1.5 font-semibold text-muted-foreground">Projects Selected</p>
              <div className="flex flex-wrap gap-1.5">
                {comparison.projects_selected.map((p) => (
                  <Badge key={p} variant="secondary">
                    <CheckCircle2 className="mr-1 h-3 w-3 text-emerald-500" />
                    {p}
                  </Badge>
                ))}
              </div>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm">Keywords Surfaced, Omitted &amp; Remaining Gaps</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-xs">
            {comparison.keywords_added.length > 0 && (
              <div>
                <p className="mb-1 font-semibold text-emerald-600 dark:text-emerald-400">Keywords Surfaced</p>
                <div className="flex flex-wrap gap-1">
                  {comparison.keywords_added.map((k) => (
                    <Badge key={k} variant="success">
                      <PlusCircle className="mr-1 h-3 w-3" />
                      {k}
                    </Badge>
                  ))}
                </div>
              </div>
            )}
            {comparison.content_removed.length > 0 && (
              <div>
                <p className="mb-1 font-semibold text-muted-foreground">Content Omitted for Relevance/Space</p>
                <ul className="space-y-1 text-muted-foreground">
                  {comparison.content_removed.map((item, idx) => (
                    <li key={idx} className="flex items-start gap-1.5">
                      <MinusCircle className="mt-0.5 h-3 w-3 shrink-0" />
                      <span>{item}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}
            <div>
              <p className="mb-1 font-semibold text-amber-600 dark:text-amber-400">Remaining Skill Gaps (Unverified)</p>
              <div className="flex flex-wrap gap-1">
                {comparison.remaining_skill_gaps.length > 0 ? (
                  comparison.remaining_skill_gaps.map((g) => (
                    <Badge key={g} variant="warning">
                      {g}
                    </Badge>
                  ))
                ) : (
                  <span className="text-emerald-600">No missing required catalog skills.</span>
                )}
              </div>
            </div>
          </CardContent>
        </Card>
      </div>

      {comparison.bullet_rewrites.length > 0 && (
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm">Side-by-Side Content Tailoring Diff</CardTitle>
            <CardDescription>Verified original wording vs job-aligned phrasing.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {comparison.bullet_rewrites.map((chg, idx) => (
              <div key={idx} className="rounded-lg border p-3 text-xs">
                <div className="mb-2 flex items-center justify-between">
                  <span className="font-semibold">{chg.section}</span>
                  <Badge variant="outline">{chg.change_type}</Badge>
                </div>
                <div className="grid gap-3 md:grid-cols-2">
                  <div className="rounded bg-rose-500/5 p-2.5 text-muted-foreground">
                    <p className="mb-1 text-[10px] font-semibold uppercase text-rose-600 dark:text-rose-400">Before</p>
                    <p>{chg.before || "—"}</p>
                  </div>
                  <div className="rounded bg-emerald-500/5 p-2.5 text-foreground">
                    <p className="mb-1 text-[10px] font-semibold uppercase text-emerald-600 dark:text-emerald-400">
                      After
                    </p>
                    <p>{chg.after}</p>
                  </div>
                </div>
                {chg.reason && <p className="mt-1.5 text-[11px] text-muted-foreground">{chg.reason}</p>}
              </div>
            ))}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
