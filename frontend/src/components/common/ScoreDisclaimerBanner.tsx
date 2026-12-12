import { ShieldAlert } from "lucide-react";

export function ScoreDisclaimerBanner({ text }: { text?: string }) {
  return (
    <div className="flex items-start gap-3 rounded-xl border border-blue-500/30 bg-blue-500/5 px-4 py-3 text-xs text-slate-700 dark:text-slate-300">
      <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-blue-600 dark:text-blue-400" />
      <p className="leading-relaxed">
        <span className="font-semibold text-foreground">Semantic Similarity Notice: </span>
        {text ||
          "Matching scores measure embedding cosine similarity and explicit technical skill overlap. They are NOT a hiring probability, guaranteed ATS outcome, or assessment of personal attributes."}
      </p>
    </div>
  );
}
