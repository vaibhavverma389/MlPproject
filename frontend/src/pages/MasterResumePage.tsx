import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Award,
  Briefcase,
  CheckCircle2,
  Code2,
  FileUp,
  FolderGit2,
  GraduationCap,
  Loader2,
  Plus,
  Save,
  Sparkles,
  Trash2,
  UserCheck,
} from "lucide-react";
import { getErrorMessage } from "@/services/api";
import { profileApi } from "@/services/studioApi";
import { useToast } from "@/hooks/useToast";
import type { MasterProfile } from "@/types/studio";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Alert } from "@/components/ui/alert";
import { Skeleton } from "@/components/ui/skeleton";

const uid = () => Math.random().toString(36).slice(2, 11);

export function MasterResumePage() {
  const { toast } = useToast();
  const [profile, setProfile] = useState<MasterProfile | null>(null);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    profileApi
      .get()
      .then(setProfile)
      .catch((err) => setError(getErrorMessage(err, "Failed to load Master Resume profile.")))
      .finally(() => setLoading(false));
  }, []);

  const handleUpload = async (file: File | undefined) => {
    if (!file) return;
    setError(null);
    setUploading(true);
    try {
      const parsed = await profileApi.upload(file);
      setProfile(parsed);
      toast({
        title: "Resume parsed into Master Profile",
        description: "Review the extracted fields below and click Verify & Save Master Resume.",
        variant: "success",
      });
    } catch (err) {
      const msg = getErrorMessage(err, "Could not parse uploaded resume.");
      setError(msg);
      toast({ title: "Upload failed", description: msg, variant: "error" });
    } finally {
      setUploading(false);
    }
  };

  const handleSave = async (verify = true) => {
    if (!profile) return;
    setError(null);
    setSaving(true);
    try {
      const saved = await profileApi.update({
        ...profile,
        is_verified: verify,
      });
      setProfile(saved);
      toast({
        title: verify ? "Master Resume verified & saved" : "Master Resume draft saved",
        description: "Company-specific tailored resumes will never overwrite this Master Profile.",
        variant: "success",
      });
    } catch (err) {
      const msg = getErrorMessage(err, "Failed to save Master Resume.");
      setError(msg);
      toast({ title: "Save failed", description: msg, variant: "error" });
    } finally {
      setSaving(false);
    }
  };

  if (loading || !profile) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-10 w-64" />
        <Skeleton className="h-44 w-full" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2.5">
            <h1 className="text-2xl font-bold tracking-tight">Master Resume Profile</h1>
            <Badge variant={profile.is_verified ? "success" : "warning"}>
              {profile.is_verified ? "Verified Master Source" : "Pending Verification"}
            </Badge>
          </div>
          <p className="text-sm text-muted-foreground">
            Upload your original PDF/DOCX once, edit &amp; verify every detail, and add unlimited skills and projects. Never overwritten by tailored resumes.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <Button variant="outline" asChild>
            <Link to="/studio">
              <Sparkles className="h-4 w-4" />
              Open Application Studio
            </Link>
          </Button>
          <Button onClick={() => handleSave(true)} disabled={saving}>
            {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
            Verify &amp; Save Master Resume
          </Button>
        </div>
      </div>

      {error && <Alert variant="error">{error}</Alert>}

      <Card className="border-2 border-dashed border-primary/30 bg-primary/5">
        <CardContent className="flex flex-col items-center justify-between gap-4 py-6 sm:flex-row">
          <div className="space-y-1">
            <p className="text-sm font-semibold">Import from Original Resume (PDF or DOCX)</p>
            <p className="text-xs text-muted-foreground">
              Uses PyMuPDF &amp; python-docx to extract contact details, links, education, skills, experience, internships, projects, and coding profiles.
            </p>
          </div>
          <label className="inline-flex shrink-0 cursor-pointer items-center gap-2 rounded-lg bg-primary px-4 py-2 text-sm font-medium text-primary-foreground shadow-sm hover:bg-primary/90">
            {uploading ? <Loader2 className="h-4 w-4 animate-spin" /> : <FileUp className="h-4 w-4" />}
            <span>{uploading ? "Extracting Profile..." : "Upload Resume PDF/DOCX"}</span>
            <input
              type="file"
              accept=".pdf,.docx"
              className="hidden"
              disabled={uploading}
              onChange={(e) => {
                handleUpload(e.target.files?.[0]);
                e.target.value = "";
              }}
            />
          </label>
        </CardContent>
      </Card>

      {/* Contact & Basic Details */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <UserCheck className="h-4 w-4 text-primary" />
            Candidate Identity, Links &amp; Availability
          </CardTitle>
          <CardDescription>Verified contact information is copied verbatim into every tailored resume and email.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="space-y-1">
              <Label>Full Name</Label>
              <Input
                value={profile.full_name}
                onChange={(e) => setProfile({ ...profile, full_name: e.target.value })}
                placeholder="Vaibhav Verma"
              />
            </div>
            <div className="space-y-1">
              <Label>Email Address</Label>
              <Input
                type="email"
                value={profile.email}
                onChange={(e) => setProfile({ ...profile, email: e.target.value })}
                placeholder="vaibhav@example.com"
              />
            </div>
            <div className="space-y-1">
              <Label>Mobile Number</Label>
              <Input
                value={profile.mobile_number}
                onChange={(e) => setProfile({ ...profile, mobile_number: e.target.value })}
                placeholder="+91 98765 43210"
              />
            </div>
            <div className="space-y-1">
              <Label>Location</Label>
              <Input
                value={profile.location}
                onChange={(e) => setProfile({ ...profile, location: e.target.value })}
                placeholder="Bengaluru, India"
              />
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="space-y-1">
              <Label>LinkedIn URL</Label>
              <Input
                value={profile.linkedin_url}
                onChange={(e) => setProfile({ ...profile, linkedin_url: e.target.value })}
                placeholder="https://linkedin.com/in/username"
              />
            </div>
            <div className="space-y-1">
              <Label>GitHub URL</Label>
              <Input
                value={profile.github_url}
                onChange={(e) => setProfile({ ...profile, github_url: e.target.value })}
                placeholder="https://github.com/username"
              />
            </div>
            <div className="space-y-1">
              <Label>Portfolio URL</Label>
              <Input
                value={profile.portfolio_url}
                onChange={(e) => setProfile({ ...profile, portfolio_url: e.target.value })}
                placeholder="https://portfolio.dev"
              />
            </div>
            <div className="space-y-1">
              <Label>Availability</Label>
              <Input
                value={profile.availability}
                onChange={(e) => setProfile({ ...profile, availability: e.target.value })}
                placeholder="Immediate / Summer 2027"
              />
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-3">
            <div className="space-y-1">
              <Label>Experience Level (Default Page Fit)</Label>
              <select
                value={profile.candidate_level}
                onChange={(e) =>
                  setProfile({ ...profile, candidate_level: e.target.value as "fresher" | "experienced" })
                }
                className="flex h-10 w-full rounded-lg border border-input bg-background px-3 py-2 text-sm"
              >
                <option value="fresher">Fresher / Student / Entry-level (1 page default)</option>
                <option value="experienced">Experienced Professional (1–2 pages)</option>
              </select>
            </div>
            <div className="space-y-1 sm:col-span-2">
              <Label>Base Professional Summary</Label>
              <Textarea
                rows={2}
                value={profile.professional_summary_base}
                onChange={(e) => setProfile({ ...profile, professional_summary_base: e.target.value })}
                placeholder="Brief factual summary of your engineering background..."
              />
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Unlimited Technical Skills with Descriptions */}
      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <div>
            <CardTitle className="flex items-center gap-2">
              <Code2 className="h-4 w-4 text-primary" />
              Technical Skills ({profile.technical_skills.length})
            </CardTitle>
            <CardDescription>Add unlimited verified skills with categories and supporting descriptions.</CardDescription>
          </div>
          <Button
            type="button"
            size="sm"
            variant="outline"
            onClick={() =>
              setProfile({
                ...profile,
                technical_skills: [
                  ...profile.technical_skills,
                  { id: uid(), name: "", category: "Backend", proficiency: "Proficient", description: "" },
                ],
              })
            }
          >
            <Plus className="h-4 w-4" />
            Add Skill
          </Button>
        </CardHeader>
        <CardContent className="space-y-3">
          {profile.technical_skills.length === 0 ? (
            <p className="text-xs text-muted-foreground">No skills added yet. Upload a resume or click Add Skill.</p>
          ) : (
            <div className="grid gap-3 md:grid-cols-2">
              {profile.technical_skills.map((sk, idx) => (
                <div key={sk.id || idx} className="space-y-2 rounded-lg border p-3">
                  <div className="flex items-center gap-2">
                    <Input
                      placeholder="Skill (e.g. FastAPI)"
                      value={sk.name}
                      onChange={(e) => {
                        const next = [...profile.technical_skills];
                        next[idx] = { ...sk, name: e.target.value };
                        setProfile({ ...profile, technical_skills: next });
                      }}
                    />
                    <Input
                      placeholder="Category"
                      className="w-36"
                      value={sk.category}
                      onChange={(e) => {
                        const next = [...profile.technical_skills];
                        next[idx] = { ...sk, category: e.target.value };
                        setProfile({ ...profile, technical_skills: next });
                      }}
                    />
                    <Button
                      type="button"
                      variant="ghost"
                      size="icon"
                      onClick={() =>
                        setProfile({
                          ...profile,
                          technical_skills: profile.technical_skills.filter((_, i) => i !== idx),
                        })
                      }
                      aria-label="Remove skill"
                    >
                      <Trash2 className="h-4 w-4 text-destructive" />
                    </Button>
                  </div>
                  <Input
                    placeholder="Supporting description (where/how used, optional)"
                    value={sk.description}
                    onChange={(e) => {
                      const next = [...profile.technical_skills];
                      next[idx] = { ...sk, description: e.target.value };
                      setProfile({ ...profile, technical_skills: next });
                    }}
                  />
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Unlimited Projects with Live & GitHub Links */}
      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <div>
            <CardTitle className="flex items-center gap-2">
              <FolderGit2 className="h-4 w-4 text-primary" />
              Projects ({profile.projects.length})
            </CardTitle>
            <CardDescription>
              Add unlimited projects with live links, GitHub repositories, tech stacks, and verified bullet points.
            </CardDescription>
          </div>
          <Button
            type="button"
            size="sm"
            variant="outline"
            onClick={() =>
              setProfile({
                ...profile,
                projects: [
                  ...profile.projects,
                  {
                    id: uid(),
                    title: "",
                    description: "",
                    bullets: [""],
                    technologies: [],
                    live_url: "",
                    github_url: "",
                    start_date: "",
                    end_date: "",
                  },
                ],
              })
            }
          >
            <Plus className="h-4 w-4" />
            Add Project
          </Button>
        </CardHeader>
        <CardContent className="space-y-4">
          {profile.projects.length === 0 ? (
            <p className="text-xs text-muted-foreground">No projects added yet.</p>
          ) : (
            profile.projects.map((proj, idx) => (
              <div key={proj.id || idx} className="space-y-3 rounded-xl border p-4">
                <div className="flex items-center justify-between gap-2">
                  <Input
                    placeholder="Project Title"
                    className="font-semibold"
                    value={proj.title}
                    onChange={(e) => {
                      const next = [...profile.projects];
                      next[idx] = { ...proj, title: e.target.value };
                      setProfile({ ...profile, projects: next });
                    }}
                  />
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon"
                    onClick={() =>
                      setProfile({ ...profile, projects: profile.projects.filter((_, i) => i !== idx) })
                    }
                    aria-label="Remove project"
                  >
                    <Trash2 className="h-4 w-4 text-destructive" />
                  </Button>
                </div>
                <div className="grid gap-3 sm:grid-cols-3">
                  <Input
                    placeholder="Live Demo URL (https://...)"
                    value={proj.live_url}
                    onChange={(e) => {
                      const next = [...profile.projects];
                      next[idx] = { ...proj, live_url: e.target.value };
                      setProfile({ ...profile, projects: next });
                    }}
                  />
                  <Input
                    placeholder="GitHub Repo URL (https://github.com/...)"
                    value={proj.github_url}
                    onChange={(e) => {
                      const next = [...profile.projects];
                      next[idx] = { ...proj, github_url: e.target.value };
                      setProfile({ ...profile, projects: next });
                    }}
                  />
                  <Input
                    placeholder="Technologies (comma-separated)"
                    value={proj.technologies.join(", ")}
                    onChange={(e) => {
                      const next = [...profile.projects];
                      next[idx] = {
                        ...proj,
                        technologies: e.target.value
                          .split(",")
                          .map((s) => s.trim())
                          .filter(Boolean),
                      };
                      setProfile({ ...profile, projects: next });
                    }}
                  />
                </div>
                <Textarea
                  rows={3}
                  placeholder="Bullet points (one per line) describing your verified implementation and outcomes..."
                  value={(proj.bullets?.length ? proj.bullets : proj.description ? [proj.description] : []).join("\n")}
                  onChange={(e) => {
                    const bullets = e.target.value
                      .split("\n")
                      .map((l) => l.trim())
                      .filter(Boolean);
                    const next = [...profile.projects];
                    next[idx] = { ...proj, bullets, description: bullets[0] || "" };
                    setProfile({ ...profile, projects: next });
                  }}
                />
              </div>
            ))
          )}
        </CardContent>
      </Card>

      {/* Work Experience & Internships */}
      <div className="grid gap-6 lg:grid-cols-2">
        {(
          [
            { key: "work_experience" as const, label: "Work Experience", defaultType: "Full-time" },
            { key: "internships" as const, label: "Internships", defaultType: "Internship" },
          ] as const
        ).map(({ key, label, defaultType }) => (
          <Card key={key}>
            <CardHeader className="flex flex-row items-center justify-between">
              <div>
                <CardTitle className="flex items-center gap-2">
                  <Briefcase className="h-4 w-4 text-primary" />
                  {label} ({profile[key].length})
                </CardTitle>
                <CardDescription>Academic projects belong in Projects, never here.</CardDescription>
              </div>
              <Button
                type="button"
                size="sm"
                variant="outline"
                onClick={() =>
                  setProfile({
                    ...profile,
                    [key]: [
                      ...profile[key],
                      {
                        id: uid(),
                        company: "",
                        role: "",
                        location: "",
                        start_date: "",
                        end_date: "",
                        is_current: false,
                        employment_type: defaultType,
                        description: "",
                        bullets: [],
                        technologies: [],
                      },
                    ],
                  })
                }
              >
                <Plus className="h-4 w-4" />
                Add
              </Button>
            </CardHeader>
            <CardContent className="space-y-3">
              {profile[key].length === 0 ? (
                <p className="text-xs text-muted-foreground">None listed.</p>
              ) : (
                profile[key].map((exp, idx) => (
                  <div key={exp.id || idx} className="space-y-2 rounded-lg border p-3">
                    <div className="flex gap-2">
                      <Input
                        placeholder="Role Title"
                        value={exp.role}
                        onChange={(e) => {
                          const next = [...profile[key]];
                          next[idx] = { ...exp, role: e.target.value };
                          setProfile({ ...profile, [key]: next });
                        }}
                      />
                      <Input
                        placeholder="Company"
                        value={exp.company}
                        onChange={(e) => {
                          const next = [...profile[key]];
                          next[idx] = { ...exp, company: e.target.value };
                          setProfile({ ...profile, [key]: next });
                        }}
                      />
                      <Button
                        type="button"
                        variant="ghost"
                        size="icon"
                        onClick={() =>
                          setProfile({ ...profile, [key]: profile[key].filter((_, i) => i !== idx) })
                        }
                      >
                        <Trash2 className="h-4 w-4 text-destructive" />
                      </Button>
                    </div>
                    <div className="grid grid-cols-2 gap-2">
                      <Input
                        placeholder="Start Date (e.g. May 2025)"
                        value={exp.start_date}
                        onChange={(e) => {
                          const next = [...profile[key]];
                          next[idx] = { ...exp, start_date: e.target.value };
                          setProfile({ ...profile, [key]: next });
                        }}
                      />
                      <Input
                        placeholder="End Date (or Present)"
                        value={exp.end_date}
                        onChange={(e) => {
                          const next = [...profile[key]];
                          next[idx] = { ...exp, end_date: e.target.value };
                          setProfile({ ...profile, [key]: next });
                        }}
                      />
                    </div>
                    <Textarea
                      rows={2}
                      placeholder="Responsibilities & verified achievements (one per line)"
                      value={exp.bullets.join("\n")}
                      onChange={(e) => {
                        const bullets = e.target.value
                          .split("\n")
                          .map((l) => l.trim())
                          .filter(Boolean);
                        const next = [...profile[key]];
                        next[idx] = { ...exp, bullets, description: bullets[0] || "" };
                        setProfile({ ...profile, [key]: next });
                      }}
                    />
                  </div>
                ))
              )}
            </CardContent>
          </Card>
        ))}
      </div>

      {/* Education, Certifications, Achievements & Coding Profiles */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle className="flex items-center gap-2">
              <GraduationCap className="h-4 w-4 text-primary" />
              Education ({profile.education.length})
            </CardTitle>
            <Button
              type="button"
              size="sm"
              variant="outline"
              onClick={() =>
                setProfile({
                  ...profile,
                  education: [
                    ...profile.education,
                    {
                      id: uid(),
                      institution: "",
                      degree: "",
                      field_of_study: "",
                      start_date: "",
                      end_date: "",
                      grade_or_gpa: "",
                      location: "",
                      highlights: [],
                    },
                  ],
                })
              }
            >
              <Plus className="h-4 w-4" />
              Add
            </Button>
          </CardHeader>
          <CardContent className="space-y-3">
            {profile.education.map((edu, idx) => (
              <div key={edu.id || idx} className="space-y-2 rounded-lg border p-3">
                <div className="flex gap-2">
                  <Input
                    placeholder="Institution / University"
                    value={edu.institution}
                    onChange={(e) => {
                      const next = [...profile.education];
                      next[idx] = { ...edu, institution: e.target.value };
                      setProfile({ ...profile, education: next });
                    }}
                  />
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon"
                    onClick={() =>
                      setProfile({ ...profile, education: profile.education.filter((_, i) => i !== idx) })
                    }
                  >
                    <Trash2 className="h-4 w-4 text-destructive" />
                  </Button>
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <Input
                    placeholder="Degree (e.g. B.Tech)"
                    value={edu.degree}
                    onChange={(e) => {
                      const next = [...profile.education];
                      next[idx] = { ...edu, degree: e.target.value };
                      setProfile({ ...profile, education: next });
                    }}
                  />
                  <Input
                    placeholder="Field (e.g. Computer Science)"
                    value={edu.field_of_study}
                    onChange={(e) => {
                      const next = [...profile.education];
                      next[idx] = { ...edu, field_of_study: e.target.value };
                      setProfile({ ...profile, education: next });
                    }}
                  />
                  <Input
                    placeholder="Start – End (e.g. 2022 – 2026)"
                    value={edu.start_date && edu.end_date ? `${edu.start_date} - ${edu.end_date}` : edu.end_date || edu.start_date}
                    onChange={(e) => {
                      const parts = e.target.value.split("-").map((s) => s.trim());
                      const next = [...profile.education];
                      next[idx] = { ...edu, start_date: parts[0] || "", end_date: parts[1] || "" };
                      setProfile({ ...profile, education: next });
                    }}
                  />
                  <Input
                    placeholder="CGPA / GPA"
                    value={edu.grade_or_gpa}
                    onChange={(e) => {
                      const next = [...profile.education];
                      next[idx] = { ...edu, grade_or_gpa: e.target.value };
                      setProfile({ ...profile, education: next });
                    }}
                  />
                </div>
              </div>
            ))}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle className="flex items-center gap-2">
              <Award className="h-4 w-4 text-primary" />
              Certifications, Achievements &amp; Coding Profiles
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <Label>Certifications</Label>
                <Button
                  type="button"
                  size="sm"
                  variant="ghost"
                  onClick={() =>
                    setProfile({
                      ...profile,
                      certifications: [
                        ...profile.certifications,
                        { id: uid(), name: "", issuer: "", issue_date: "", credential_url: "", credential_id: "" },
                      ],
                    })
                  }
                >
                  <Plus className="h-3.5 w-3.5" /> Add Cert
                </Button>
              </div>
              {profile.certifications.map((c, idx) => (
                <div key={c.id || idx} className="flex gap-2">
                  <Input
                    placeholder="Certification Name"
                    value={c.name}
                    onChange={(e) => {
                      const next = [...profile.certifications];
                      next[idx] = { ...c, name: e.target.value };
                      setProfile({ ...profile, certifications: next });
                    }}
                  />
                  <Input
                    placeholder="Issuer"
                    className="w-32"
                    value={c.issuer}
                    onChange={(e) => {
                      const next = [...profile.certifications];
                      next[idx] = { ...c, issuer: e.target.value };
                      setProfile({ ...profile, certifications: next });
                    }}
                  />
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon"
                    onClick={() =>
                      setProfile({ ...profile, certifications: profile.certifications.filter((_, i) => i !== idx) })
                    }
                  >
                    <Trash2 className="h-4 w-4 text-destructive" />
                  </Button>
                </div>
              ))}
            </div>

            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <Label>Achievements</Label>
                <Button
                  type="button"
                  size="sm"
                  variant="ghost"
                  onClick={() =>
                    setProfile({
                      ...profile,
                      achievements: [...profile.achievements, { id: uid(), title: "", description: "", date: "", issuer: "" }],
                    })
                  }
                >
                  <Plus className="h-3.5 w-3.5" /> Add Achievement
                </Button>
              </div>
              {profile.achievements.map((a, idx) => (
                <div key={a.id || idx} className="flex gap-2">
                  <Input
                    placeholder="Achievement / Award"
                    value={a.title}
                    onChange={(e) => {
                      const next = [...profile.achievements];
                      next[idx] = { ...a, title: e.target.value, description: e.target.value };
                      setProfile({ ...profile, achievements: next });
                    }}
                  />
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon"
                    onClick={() =>
                      setProfile({ ...profile, achievements: profile.achievements.filter((_, i) => i !== idx) })
                    }
                  >
                    <Trash2 className="h-4 w-4 text-destructive" />
                  </Button>
                </div>
              ))}
            </div>

            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <Label>Coding Profiles (LeetCode, Codeforces, etc.)</Label>
                <Button
                  type="button"
                  size="sm"
                  variant="ghost"
                  onClick={() =>
                    setProfile({
                      ...profile,
                      coding_profiles: [
                        ...profile.coding_profiles,
                        { id: uid(), platform: "LeetCode", username: "", url: "", rating_or_rank: "" },
                      ],
                    })
                  }
                >
                  <Plus className="h-3.5 w-3.5" /> Add Profile
                </Button>
              </div>
              {profile.coding_profiles.map((cp, idx) => (
                <div key={cp.id || idx} className="flex gap-2">
                  <Input
                    placeholder="Platform"
                    className="w-32"
                    value={cp.platform}
                    onChange={(e) => {
                      const next = [...profile.coding_profiles];
                      next[idx] = { ...cp, platform: e.target.value };
                      setProfile({ ...profile, coding_profiles: next });
                    }}
                  />
                  <Input
                    placeholder="Profile URL"
                    value={cp.url}
                    onChange={(e) => {
                      const next = [...profile.coding_profiles];
                      next[idx] = { ...cp, url: e.target.value };
                      setProfile({ ...profile, coding_profiles: next });
                    }}
                  />
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon"
                    onClick={() =>
                      setProfile({ ...profile, coding_profiles: profile.coding_profiles.filter((_, i) => i !== idx) })
                    }
                  >
                    <Trash2 className="h-4 w-4 text-destructive" />
                  </Button>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      </div>

      <div className="flex items-center justify-between rounded-xl border bg-card p-4">
        <div className="flex items-center gap-2 text-xs text-muted-foreground">
          <CheckCircle2 className="h-4 w-4 text-emerald-500" />
          <span>
            {profile.verified_at ? `Last verified: ${new Date(profile.verified_at).toLocaleString()}` : "Verify your extracted data before generating applications."}
          </span>
        </div>
        <Button onClick={() => handleSave(true)} disabled={saving}>
          {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
          Verify &amp; Save Master Resume
        </Button>
      </div>
    </div>
  );
}
