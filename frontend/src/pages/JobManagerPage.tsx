import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import { Briefcase, Loader2, Plus, Search, Trash2 } from "lucide-react";
import { getErrorMessage, jobsApi } from "@/services/api";
import type { JobItem } from "@/types/api";
import { formatDateTime } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Alert } from "@/components/ui/alert";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/common/EmptyState";

const jobSchema = z.object({
  title: z.string().min(2, "Job title is required."),
  company: z.string().default(""),
  location: z.string().default("Remote / Hybrid"),
  employment_type: z.string().default("Full-time"),
  description: z.string().min(30, "Paste at least 30 characters of the job description."),
});

type JobForm = z.infer<typeof jobSchema>;

export function JobManagerPage() {
  const [jobs, setJobs] = useState<JobItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [error, setError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<JobForm>({
    resolver: zodResolver(jobSchema),
    defaultValues: { location: "Remote / Hybrid", employment_type: "Full-time", company: "" },
  });

  useEffect(() => {
    jobsApi
      .list()
      .then((res) => setJobs(res.items))
      .catch((err) => setError(getErrorMessage(err, "Failed to load jobs.")))
      .finally(() => setLoading(false));
  }, []);

  const onSubmit = async (values: JobForm) => {
    setError(null);
    try {
      const created = await jobsApi.create(values);
      setJobs((prev) => [created, ...prev]);
      reset({ title: "", company: "", location: "Remote / Hybrid", employment_type: "Full-time", description: "" });
    } catch (err) {
      setError(getErrorMessage(err, "Could not save job description."));
    }
  };

  const handleDelete = async (id: string) => {
    try {
      await jobsApi.remove(id);
      setJobs((prev) => prev.filter((j) => j.id !== id));
    } catch (err) {
      setError(getErrorMessage(err, "Could not delete job."));
    }
  };

  const filtered = jobs.filter(
    (j) =>
      j.title.toLowerCase().includes(search.toLowerCase()) ||
      j.company.toLowerCase().includes(search.toLowerCase()) ||
      j.description.toLowerCase().includes(search.toLowerCase())
  );

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Job Description Manager</h1>
        <p className="text-sm text-muted-foreground">
          Save job postings to automatically extract required vs optional skills and run multi-job ranking.
        </p>
      </div>

      {error && <Alert variant="error">{error}</Alert>}

      <Card>
        <CardHeader>
          <CardTitle>Add Target Job Description</CardTitle>
          <CardDescription>Include Required and Preferred/Nice-to-have sections for accurate skill partitioning.</CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <div className="space-y-1 sm:col-span-2">
                <Label htmlFor="job-title">Role Title</Label>
                <Input id="job-title" placeholder="Senior Python & NLP Engineer" {...register("title")} />
                {errors.title && <p className="text-xs text-destructive">{errors.title.message}</p>}
              </div>
              <div className="space-y-1">
                <Label htmlFor="job-company">Company</Label>
                <Input id="job-company" placeholder="Acme Labs" {...register("company")} />
              </div>
              <div className="space-y-1">
                <Label htmlFor="job-location">Location</Label>
                <Input id="job-location" {...register("location")} />
              </div>
            </div>

            <div className="space-y-1">
              <Label htmlFor="job-desc">Full Description</Label>
              <Textarea
                id="job-desc"
                rows={5}
                placeholder="Requirements: Python, FastAPI, PyTorch, NLP, Docker, MongoDB. Preferred: AWS, Kubernetes..."
                {...register("description")}
              />
              {errors.description && <p className="text-xs text-destructive">{errors.description.message}</p>}
            </div>

            <Button type="submit" disabled={isSubmitting}>
              {isSubmitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Plus className="h-4 w-4" />}
              Save Job Description
            </Button>
          </form>
        </CardContent>
      </Card>

      <div className="relative">
        <Search className="absolute left-3 top-3 h-4 w-4 text-muted-foreground" />
        <Input
          placeholder="Search saved jobs by title, company, or skill..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="pl-9"
        />
      </div>

      {loading ? (
        <Skeleton className="h-40 w-full" />
      ) : filtered.length === 0 ? (
        <EmptyState
          icon={<Briefcase className="h-6 w-6" />}
          title="No matching job descriptions"
          description="Add a job description above to build your target benchmark pool."
        />
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {filtered.map((j) => (
            <Card key={j.id}>
              <CardHeader className="flex flex-row items-start justify-between gap-3">
                <div className="min-w-0">
                  <CardTitle className="truncate">{j.title}</CardTitle>
                  <CardDescription>
                    {j.company || "Unspecified Company"} · {j.location} · {formatDateTime(j.created_at)}
                  </CardDescription>
                </div>
                <Button variant="ghost" size="icon" onClick={() => handleDelete(j.id)} aria-label={`Delete ${j.title}`}>
                  <Trash2 className="h-4 w-4 text-destructive" />
                </Button>
              </CardHeader>
              <CardContent className="space-y-3">
                <p className="line-clamp-3 text-xs text-muted-foreground">{j.description}</p>
                <div className="flex flex-wrap gap-1.5">
                  {j.required_skills.map((sk) => (
                    <Badge key={`req-${sk}`} variant="default">
                      Req: {sk}
                    </Badge>
                  ))}
                  {j.optional_skills.map((sk) => (
                    <Badge key={`opt-${sk}`} variant="secondary">
                      Opt: {sk}
                    </Badge>
                  ))}
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
