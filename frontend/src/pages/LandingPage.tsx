import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import {
  Activity,
  ArrowRight,
  BarChart3,
  CheckCircle2,
  Cpu,
  FileSearch,
  Layers,
  Moon,
  ShieldCheck,
  Sun,
} from "lucide-react";
import { useTheme } from "@/hooks/useTheme";
import { useAuth } from "@/hooks/useAuth";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";

const FEATURES = [
  {
    icon: Cpu,
    title: "Bi-Encoder Semantic Similarity",
    desc: "Powered by Sentence-BERT (all-MiniLM-L6-v2) with L2-normalized cosine similarity and LRU embedding caching.",
  },
  {
    icon: FileSearch,
    title: "Evidence-Backed Skill Extraction",
    desc: "Case-insensitive, boundary-aware matching for C++, C#, .NET, Next.js, PyTorch, and 40+ tech aliases with snippet proof.",
  },
  {
    icon: Layers,
    title: "Multi-Job Batch Ranking",
    desc: "Rank a single resume against your saved job descriptions in milliseconds with skill coverage breakdowns.",
  },
  {
    icon: BarChart3,
    title: "Honest ML Evaluation & Auditing",
    desc: "Live Model Performance dashboard displaying real baseline comparisons, grouped ranking metrics, and leakage audits.",
  },
];

export function LandingPage() {
  const { resolvedTheme, setTheme } = useTheme();
  const { user } = useAuth();

  return (
    <div className="min-h-screen bg-background text-foreground">
      <header className="sticky top-0 z-30 border-b bg-card/80 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6">
          <Link to="/" className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-600 to-blue-500 text-white">
              <Activity className="h-5 w-5" />
            </div>
            <span className="text-base font-bold tracking-tight">HireMatch AI</span>
          </Link>
          <div className="flex items-center gap-2.5">
            <Button
              variant="ghost"
              size="icon"
              onClick={() => setTheme(resolvedTheme === "dark" ? "light" : "dark")}
              aria-label="Toggle theme"
            >
              {resolvedTheme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </Button>
            {user ? (
              <Button asChild>
                <Link to="/dashboard">Open Dashboard</Link>
              </Button>
            ) : (
              <>
                <Button variant="ghost" asChild>
                  <Link to="/login">Sign in</Link>
                </Button>
                <Button asChild>
                  <Link to="/register">Get started</Link>
                </Button>
              </>
            )}
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4 py-14 sm:px-6 lg:py-20">
        <motion.section
          initial={{ opacity: 0, y: 14 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4 }}
          className="mx-auto max-w-3xl text-center"
        >
          <Badge className="mb-4">Sentence-Transformers · FastAPI · MongoDB · React</Badge>
          <h1 className="text-4xl font-extrabold tracking-tight sm:text-5xl">
            Explainable{" "}
            <span className="bg-gradient-to-r from-indigo-600 to-blue-500 bg-clip-text text-transparent">
              Semantic Resume &amp; Job Matching
            </span>
          </h1>
          <p className="mt-5 text-base leading-relaxed text-muted-foreground sm:text-lg">
            Upload PDF or DOCX resumes, inspect semantic similarity scores alongside transparent technical
            skill coverage, rank candidate job descriptions, and export verifiable PDF reports.
          </p>
          <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
            <Button size="lg" asChild>
              <Link to={user ? "/analyze" : "/register"}>
                {user ? "Run Resume Analysis" : "Create Free Account"}
                <ArrowRight className="h-4 w-4" />
              </Link>
            </Button>
            <Button size="lg" variant="outline" asChild>
              <Link to="/login">Sign In to Workspace</Link>
            </Button>
          </div>
        </motion.section>

        <section className="mt-16 grid gap-5 sm:grid-cols-2">
          {FEATURES.map(({ icon: Icon, title, desc }, idx) => (
            <motion.div
              key={title}
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.35, delay: idx * 0.06 }}
            >
              <Card className="h-full transition-shadow hover:shadow-md">
                <CardHeader className="flex flex-row items-center gap-3 space-y-0">
                  <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
                    <Icon className="h-5 w-5" />
                  </div>
                  <CardTitle>{title}</CardTitle>
                </CardHeader>
                <CardContent>
                  <p className="text-sm leading-relaxed text-muted-foreground">{desc}</p>
                </CardContent>
              </Card>
            </motion.div>
          ))}
        </section>

        <section className="mt-14 rounded-2xl border bg-card p-6 sm:p-8">
          <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
            <div className="space-y-2">
              <div className="flex items-center gap-2 text-sm font-semibold text-indigo-600 dark:text-indigo-400">
                <ShieldCheck className="h-4 w-4" />
                Responsible AI &amp; Scientific Transparency
              </div>
              <h2 className="text-xl font-bold">Semantic Similarity ≠ Hiring Probability</h2>
              <p className="max-w-2xl text-sm leading-relaxed text-muted-foreground">
                HireMatch AI strictly separates embedding cosine similarity from hiring likelihood.
                Missing-keyword flags always surface related technologies and document evidence rather than
                penalizing candidates blindly, and demographic attributes are never used for scoring.
              </p>
            </div>
            <ul className="space-y-2 text-xs text-muted-foreground">
              <li className="flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4 text-emerald-500" />
                Zero-leakage resume-grouped benchmark splits
              </li>
              <li className="flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4 text-emerald-500" />
                Honest baseline vs fine-tuned evaluation
              </li>
              <li className="flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4 text-emerald-500" />
                Text-only privacy-first resume retention
              </li>
            </ul>
          </div>
        </section>
      </main>
    </div>
  );
}
