import { ArrowDown, ArrowUp, RefreshCw } from "lucide-react";
import type {
  ResumeSectionKey,
  ResumeTemplateId,
  TailoredResumeContent,
} from "@/types/studio";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { cn } from "@/lib/utils";

const SECTION_LABELS: Record<ResumeSectionKey, string> = {
  professional_summary: "Professional Summary",
  technical_skills: "Technical Skills",
  experience: "Relevant Experience",
  selected_projects: "Selected Projects",
  education: "Education",
  achievements_certifications: "Achievements & Certifications",
};

export function ResumeA4Preview({
  content,
  templateId,
  sectionOrder,
  editable = false,
  regeneratingSection,
  onChangeContent,
  onMoveSection,
  onRegenerateSection,
}: {
  content: TailoredResumeContent;
  templateId: ResumeTemplateId;
  sectionOrder: ResumeSectionKey[];
  editable?: boolean;
  regeneratingSection?: ResumeSectionKey | null;
  onChangeContent?: (next: TailoredResumeContent) => void;
  onMoveSection?: (idx: number, direction: -1 | 1) => void;
  onRegenerateSection?: (section: ResumeSectionKey) => void;
}) {
  const isClassic = templateId === "classic_ats";
  const isModern = templateId === "modern_professional";

  const updateSummary = (val: string) => {
    if (!onChangeContent) return;
    onChangeContent({ ...content, professional_summary: val });
  };

  const updateProjectBullets = (projIdx: number, rawText: string) => {
    if (!onChangeContent) return;
    const nextProjects = content.selected_projects.map((p, i) =>
      i === projIdx
        ? {
            ...p,
            bullets: rawText
              .split("\n")
              .map((l) => l.trim())
              .filter(Boolean),
          }
        : p
    );
    onChangeContent({ ...content, selected_projects: nextProjects });
  };

  const SectionControls = ({ section, index }: { section: ResumeSectionKey; index: number }) => {
    if (!onMoveSection && !onRegenerateSection) return null;
    return (
      <div className="mb-1 flex items-center gap-1 print:hidden">
        {onMoveSection && (
          <>
            <Button
              type="button"
              variant="ghost"
              size="icon"
              className="h-6 w-6"
              disabled={index === 0}
              onClick={() => onMoveSection(index, -1)}
              title="Move section up"
            >
              <ArrowUp className="h-3 w-3" />
            </Button>
            <Button
              type="button"
              variant="ghost"
              size="icon"
              className="h-6 w-6"
              disabled={index === sectionOrder.length - 1}
              onClick={() => onMoveSection(index, 1)}
              title="Move section down"
            >
              <ArrowDown className="h-3 w-3" />
            </Button>
          </>
        )}
        {onRegenerateSection && section !== "education" && (
          <Button
            type="button"
            variant="ghost"
            size="sm"
            className="h-6 px-2 text-[11px] text-indigo-700 hover:text-indigo-900"
            disabled={regeneratingSection === section}
            onClick={() => onRegenerateSection(section)}
          >
            <RefreshCw className={cn("h-3 w-3", regeneratingSection === section && "animate-spin")} />
            Regenerate
          </Button>
        )}
      </div>
    );
  };

  const SectionHeader = ({ section, index }: { section: ResumeSectionKey; index: number }) => (
    <div className="mt-4 flex items-end justify-between border-b border-slate-300 pb-0.5">
      <h3
        className={cn(
          "text-[12.5px] font-bold tracking-wide",
          isClassic && "uppercase text-slate-900",
          isModern && "text-blue-900",
          !isClassic && !isModern && "text-slate-900"
        )}
      >
        {SECTION_LABELS[section]}
      </h3>
      <SectionControls section={section} index={index} />
    </div>
  );

  const renderSection = (section: ResumeSectionKey, index: number) => {
    switch (section) {
      case "professional_summary":
        if (!content.professional_summary && !editable) return null;
        return (
          <div key={section}>
            <SectionHeader section={section} index={index} />
            {editable ? (
              <Textarea
                rows={3}
                value={content.professional_summary}
                onChange={(e) => updateSummary(e.target.value)}
                className="mt-1.5 border-slate-300 bg-white text-[11.5px] leading-relaxed text-slate-900"
              />
            ) : (
              <p className="mt-1.5 text-[11.5px] leading-relaxed text-slate-800">{content.professional_summary}</p>
            )}
          </div>
        );

      case "technical_skills": {
        const entries = Object.entries(content.technical_skills || {}).filter(([, v]) => v?.length > 0);
        if (entries.length === 0) return null;
        return (
          <div key={section}>
            <SectionHeader section={section} index={index} />
            <div className="mt-1.5 space-y-1 text-[11.5px] leading-snug text-slate-800">
              {entries.map(([cat, skills]) => (
                <p key={cat}>
                  <span className="font-semibold text-slate-950">{cat}: </span>
                  {skills.join(", ")}
                </p>
              ))}
            </div>
          </div>
        );
      }

      case "experience": {
        const allExp = [...(content.experience || []), ...(content.internships || [])];
        if (allExp.length === 0) return null;
        return (
          <div key={section}>
            <SectionHeader section={section} index={index} />
            <div className="mt-1.5 space-y-2.5">
              {allExp.map((exp, idx) => (
                <div key={`${exp.id}-${idx}`} className="text-[11.5px]">
                  <div className="flex flex-wrap items-baseline justify-between gap-2">
                    <p className="font-semibold text-slate-950">
                      {exp.role}
                      {exp.company ? ` — ${exp.company}` : ""}
                    </p>
                    <span className="text-[10.5px] text-slate-600">
                      {[exp.start_date, exp.end_date || (exp.is_current ? "Present" : "")].filter(Boolean).join(" – ")}
                    </span>
                  </div>
                  {(exp.location || exp.employment_type) && (
                    <p className="text-[10.5px] text-slate-600">
                      {[exp.location, exp.employment_type].filter(Boolean).join(" · ")}
                    </p>
                  )}
                  <ul className="mt-1 list-disc space-y-0.5 pl-4 text-slate-800">
                    {(exp.bullets?.length ? exp.bullets : exp.description ? [exp.description] : []).map((b, bIdx) => (
                      <li key={bIdx}>{b}</li>
                    ))}
                  </ul>
                </div>
              ))}
            </div>
          </div>
        );
      }

      case "selected_projects":
        if (!content.selected_projects?.length) return null;
        return (
          <div key={section}>
            <SectionHeader section={section} index={index} />
            <div className="mt-1.5 space-y-2.5">
              {content.selected_projects.map((proj, pIdx) => (
                <div key={`${proj.id}-${pIdx}`} className="text-[11.5px]">
                  <div className="flex flex-wrap items-baseline justify-between gap-2">
                    <p className="font-semibold text-slate-950">
                      {proj.title}
                      {proj.technologies?.length > 0 && (
                        <span className="font-normal text-slate-600">
                          {" "}
                          ({proj.technologies.slice(0, 8).join(", ")})
                        </span>
                      )}
                    </p>
                    <div className="flex gap-2 text-[10.5px]">
                      {proj.live_url && (
                        <a
                          href={proj.live_url}
                          target="_blank"
                          rel="noreferrer"
                          className="text-blue-700 underline"
                        >
                          Live Demo
                        </a>
                      )}
                      {proj.github_url && (
                        <a
                          href={proj.github_url}
                          target="_blank"
                          rel="noreferrer"
                          className="text-blue-700 underline"
                        >
                          GitHub
                        </a>
                      )}
                    </div>
                  </div>
                  {editable ? (
                    <Textarea
                      rows={2}
                      value={(proj.bullets?.length ? proj.bullets : proj.description ? [proj.description] : []).join("\n")}
                      onChange={(e) => updateProjectBullets(pIdx, e.target.value)}
                      className="mt-1 border-slate-300 bg-white text-[11px] text-slate-900"
                    />
                  ) : (
                    <ul className="mt-1 list-disc space-y-0.5 pl-4 text-slate-800">
                      {(proj.bullets?.length ? proj.bullets : proj.description ? [proj.description] : []).map(
                        (b, bIdx) => (
                          <li key={bIdx}>{b}</li>
                        )
                      )}
                    </ul>
                  )}
                </div>
              ))}
            </div>
          </div>
        );

      case "education":
        if (!content.education?.length) return null;
        return (
          <div key={section}>
            <SectionHeader section={section} index={index} />
            <div className="mt-1.5 space-y-1.5 text-[11.5px]">
              {content.education.map((edu, idx) => (
                <div key={`${edu.id}-${idx}`} className="flex flex-wrap items-baseline justify-between gap-2">
                  <p className="text-slate-800">
                    <span className="font-semibold text-slate-950">
                      {[edu.degree, edu.field_of_study].filter(Boolean).join(" in ") || edu.institution}
                    </span>
                    {edu.institution && ` — ${edu.institution}`}
                    {edu.grade_or_gpa && ` · ${edu.grade_or_gpa}`}
                  </p>
                  <span className="text-[10.5px] text-slate-600">
                    {[edu.start_date, edu.end_date].filter(Boolean).join(" – ")}
                  </span>
                </div>
              ))}
            </div>
          </div>
        );

      case "achievements_certifications":
        if (!content.certifications?.length && !content.achievements?.length) return null;
        return (
          <div key={section}>
            <SectionHeader section={section} index={index} />
            <ul className="mt-1.5 list-disc space-y-0.5 pl-4 text-[11.5px] text-slate-800">
              {content.certifications.map((c, idx) => (
                <li key={`cert-${idx}`}>
                  {c.name}
                  {c.issuer ? ` — ${c.issuer}` : ""}
                  {c.issue_date ? ` (${c.issue_date})` : ""}
                </li>
              ))}
              {content.achievements.map((a, idx) => (
                <li key={`ach-${idx}`}>
                  {a.title}
                  {a.description && a.description !== a.title ? `: ${a.description}` : ""}
                </li>
              ))}
            </ul>
          </div>
        );
    }
  };

  const contactItems: { label: string; href?: string }[] = [];
  if (content.location) contactItems.push({ label: content.location });
  if (content.mobile_number) contactItems.push({ label: content.mobile_number });
  if (content.email) contactItems.push({ label: content.email, href: `mailto:${content.email}` });
  if (content.linkedin_url) contactItems.push({ label: "LinkedIn", href: content.linkedin_url });
  if (content.github_url) contactItems.push({ label: "GitHub", href: content.github_url });
  if (content.portfolio_url) contactItems.push({ label: "Portfolio", href: content.portfolio_url });

  return (
    <div
      className={cn(
        "mx-auto w-full max-w-[794px] rounded-lg border border-slate-200 bg-white p-6 text-slate-900 shadow-sm sm:p-8",
        isClassic && "font-serif",
        !isClassic && "font-sans"
      )}
    >
      <header className={cn("border-b-2 pb-3", isClassic ? "border-slate-700 text-center" : "border-blue-900 text-left")}>
        <h2 className="text-xl font-bold tracking-tight text-slate-950">{content.full_name || "Candidate Name"}</h2>
        <div
          className={cn(
            "mt-1 flex flex-wrap gap-x-2.5 gap-y-0.5 text-[11px] text-slate-700",
            isClassic && "justify-center"
          )}
        >
          {contactItems.map((item, idx) => (
            <span key={idx} className="inline-flex items-center gap-2">
              {idx > 0 && <span className="text-slate-400">|</span>}
              {item.href ? (
                <a href={item.href} target="_blank" rel="noreferrer" className="text-blue-700 underline">
                  {item.label}
                </a>
              ) : (
                <span>{item.label}</span>
              )}
            </span>
          ))}
        </div>
      </header>

      <div>{sectionOrder.map((sec, idx) => renderSection(sec, idx))}</div>
    </div>
  );
}
