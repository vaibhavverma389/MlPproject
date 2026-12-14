"""Deterministic truthfulness verification, role-based resume tailoring, and before/after ML comparison."""

from __future__ import annotations

import re
from typing import Any

from backend.app.schemas.application_studio import (
    ExperienceItem,
    GeminiApplicationPackage,
    MasterProfilePayload,
    ProjectItem,
    ResumeChangeItem,
    ResumeComparisonMetrics,
    ResumeSectionKey,
    RoleArchetype,
    TailoredResumeContent,
)
from backend.app.services.jd_analyzer import ROLE_SKILL_PRIORITIES
from backend.app.services.profile_extractor import (
    collect_verified_profile_skills,
    render_master_profile_to_text,
    render_tailored_resume_to_text,
)
from ml.inference.predictor import ResumeMatchPredictor
from ml.inference.skill_extractor import SKILL_CATALOG, compare_resume_and_job_skills, extract_skills

_NUMBER_RE = re.compile(r"\b\d+(?:\.\d+)?%?\b")

DEFAULT_SECTION_ORDER: list[ResumeSectionKey] = [
    "professional_summary",
    "technical_skills",
    "experience",
    "selected_projects",
    "education",
    "achievements_certifications",
]

FRESHER_SECTION_ORDER: list[ResumeSectionKey] = [
    "professional_summary",
    "technical_skills",
    "selected_projects",
    "experience",
    "education",
    "achievements_certifications",
]


def sanitize_resume_filename(full_name: str, company_name: str, job_role: str) -> str:
    """Build deterministic ATS resume filename like Vaibhav_Verma_Google_SDE_Resume."""
    def _clean(part: str, fallback: str) -> str:
        tokens = re.sub(r"[^A-Za-z0-9]+", "_", (part or "").strip()).strip("_")
        return tokens[:40] if tokens else fallback

    name_part = _clean(full_name, "Candidate")
    company_part = _clean(company_name, "Company")
    role_part = _clean(job_role, "Role")
    return f"{name_part}_{company_part}_{role_part}_Resume"


def _numbers_in_text(text: str) -> set[str]:
    return set(_NUMBER_RE.findall(text or ""))


def _is_bullet_truthful(
    candidate_bullet: str,
    source_numbers: set[str],
    verified_skills_lower: set[str],
) -> bool:
    """Ensure AI-rewritten bullet neither introduces unverified numeric metrics nor unverified catalog skills."""
    if not candidate_bullet or len(candidate_bullet.strip()) < 8:
        return False
    new_nums = _numbers_in_text(candidate_bullet) - source_numbers
    # Allow single-digit year or harmless small counts only if present in source; reject invented % or new numbers
    if any("%" in n for n in new_nums) or len(new_nums) > 0:
        return False
    detected = [ev.skill for ev in extract_skills(candidate_bullet)]
    for sk in detected:
        if sk.lower() not in verified_skills_lower:
            return False
    return True


def _build_verified_skills_dict(
    *,
    ai_skills: dict[str, list[str]],
    verified_skills: list[str],
    jd_skills: set[str],
    role_category: RoleArchetype,
) -> tuple[dict[str, list[str]], list[str]]:
    """Filter AI technical skills strictly against Master Profile and order by role + JD priority."""
    verified_by_lower = {s.lower(): s for s in verified_skills}
    jd_lower = {s.lower() for s in jd_skills}
    priority_list = ROLE_SKILL_PRIORITIES.get(role_category, [])
    priority_rank = {s.lower(): idx for idx, s in enumerate(priority_list)}

    grouped: dict[str, list[str]] = {}
    used_lower: set[str] = set()

    # Accept AI grouping ONLY for verified skills
    if isinstance(ai_skills, dict):
        for cat, items in ai_skills.items():
            if not isinstance(items, list):
                continue
            valid_items: list[str] = []
            for raw in items:
                canon = verified_by_lower.get(str(raw).strip().lower())
                if canon and canon.lower() not in used_lower:
                    used_lower.add(canon.lower())
                    valid_items.append(canon)
            if valid_items:
                grouped[str(cat).strip()[:40] or "Core Technical"] = valid_items

    # Add remaining verified skills that match JD or role priority
    remaining = [s for s in verified_skills if s.lower() not in used_lower]
    remaining.sort(key=lambda s: (0 if s.lower() in jd_lower else 1, priority_rank.get(s.lower(), 999), s.lower()))
    for s in remaining[:18]:
        cat = SKILL_CATALOG.get(s, {}).get("category", "Core Technical")
        grouped.setdefault(cat, []).append(s)

    # Order skills inside each category by JD relevance + role priority
    prioritized: list[str] = []
    for cat, items in grouped.items():
        items.sort(key=lambda s: (0 if s.lower() in jd_lower else 1, priority_rank.get(s.lower(), 999), s.lower()))
        for s in items:
            if s.lower() in jd_lower or s.lower() in priority_rank:
                prioritized.append(s)

    return grouped, prioritized[:12]


def _filter_summary_truthfully(
    summary: str,
    verified_skills_lower: set[str],
    master_numbers: set[str],
    fallback_summary: str,
) -> tuple[str, list[str]]:
    notes: list[str] = []
    cleaned = (summary or "").strip()
    if not cleaned:
        return fallback_summary, notes

    for ev in extract_skills(cleaned):
        if ev.skill.lower() not in verified_skills_lower:
            notes.append(f"Removed unverified skill '{ev.skill}' from generated professional summary.")
            cleaned = re.sub(re.escape(ev.matched_alias), "", cleaned, flags=re.IGNORECASE)

    new_nums = _numbers_in_text(cleaned) - master_numbers
    if any("%" in n for n in new_nums):
        notes.append("Reverted professional summary because unverified percentage metrics were introduced.")
        return fallback_summary, notes

    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip(" ,;")
    return (cleaned or fallback_summary), notes


def build_verified_tailored_resume(
    *,
    profile: MasterProfilePayload | dict[str, Any],
    ai_pkg: GeminiApplicationPackage,
    job_description: str,
    company_name: str,
    job_role: str,
    role_category: RoleArchetype,
    section_order: list[ResumeSectionKey] | None = None,
    predictor: ResumeMatchPredictor | None = None,
) -> tuple[
    TailoredResumeContent,
    list[ResumeSectionKey],
    list[ResumeChangeItem],
    list[str],
    list[str],
    list[str],
]:
    """Construct verified tailored resume strictly grounded in Master Profile."""
    p_dict = profile.model_dump() if isinstance(profile, MasterProfilePayload) else dict(profile)
    verified_skills = collect_verified_profile_skills(p_dict)
    verified_lower = {s.lower() for s in verified_skills}
    master_text = render_master_profile_to_text(p_dict)
    master_numbers = _numbers_in_text(master_text)

    skill_cmp = compare_resume_and_job_skills(master_text, job_description)
    jd_skills = set(skill_cmp.job_required_skills) | set(skill_cmp.job_optional_skills)
    jd_lower = {s.lower() for s in jd_skills}

    truthfulness_notes: list[str] = []
    bullet_rewrites: list[ResumeChangeItem] = []

    # 1. Technical skills (strictly verified)
    tech_skills, skills_prioritized = _build_verified_skills_dict(
        ai_skills=ai_pkg.technical_skills,
        verified_skills=verified_skills,
        jd_skills=jd_skills,
        role_category=role_category,
    )

    # 2. Summary
    fallback_summary = p_dict.get("professional_summary_base") or (
        f"Software engineering candidate targeting {job_role or 'Software Engineer'}"
        f"{f' at {company_name}' if company_name else ''} with verified experience in "
        f"{', '.join(skills_prioritized[:5] or verified_skills[:5]) or 'software development'}."
    )
    summary, sum_notes = _filter_summary_truthfully(
        ai_pkg.professional_summary,
        verified_lower,
        master_numbers,
        fallback_summary,
    )
    truthfulness_notes.extend(sum_notes)
    if p_dict.get("professional_summary_base") and summary != p_dict.get("professional_summary_base"):
        bullet_rewrites.append(
            ResumeChangeItem(
                section="Professional Summary",
                change_type="tailored",
                before=str(p_dict.get("professional_summary_base"))[:260],
                after=summary[:260],
                reason="Aligned summary emphasis with target role responsibilities and verified skills.",
            )
        )

    # 3. Work experience & internships (strictly verified employers, roles, dates)
    def _tailor_experience_list(orig_list: list[dict[str, Any]], ai_list: list[dict[str, Any]], label: str) -> list[ExperienceItem]:
        ai_by_key: dict[tuple[str, str], dict[str, Any]] = {}
        for item in ai_list:
            if isinstance(item, dict):
                ai_by_key[(str(item.get("company", "")).lower().strip(), str(item.get("role", "")).lower().strip())] = item

        tailored: list[ExperienceItem] = []
        for orig in orig_list:
            orig_obj = ExperienceItem.model_validate(orig)
            key = (orig_obj.company.lower().strip(), orig_obj.role.lower().strip())
            ai_match = ai_by_key.get(key)
            orig_bullets = list(orig_obj.bullets) or ([orig_obj.description] if orig_obj.description else [])
            final_bullets = list(orig_bullets)
            if ai_match and isinstance(ai_match.get("bullets"), list):
                src_nums = _numbers_in_text(" ".join(orig_bullets) + " " + orig_obj.description)
                rewritten_bullets: list[str] = []
                for idx, b in enumerate(ai_match["bullets"][:len(orig_bullets) or 4]):
                    b_str = str(b).strip()
                    orig_b = orig_bullets[idx] if idx < len(orig_bullets) else ""
                    if _is_bullet_truthful(b_str, src_nums | master_numbers, verified_lower):
                        rewritten_bullets.append(b_str)
                        if orig_b and b_str != orig_b:
                            bullet_rewrites.append(
                                ResumeChangeItem(
                                    section=f"{label}: {orig_obj.role}",
                                    change_type="rewritten",
                                    before=orig_b,
                                    after=b_str,
                                    reason="Emphasized verified role-relevant technical contribution.",
                                )
                            )
                    elif orig_b:
                        rewritten_bullets.append(orig_b)
                        truthfulness_notes.append(
                            f"Preserved original bullet in {orig_obj.company or label} after rejecting unverified metric/skill in AI draft."
                        )
                if rewritten_bullets:
                    final_bullets = rewritten_bullets

            # Always preserve exact original company, role, dates, location, employment_type
            orig_obj.bullets = final_bullets
            tailored.append(orig_obj)
        return tailored

    verified_work = _tailor_experience_list(p_dict.get("work_experience", []), ai_pkg.experience, "Experience")
    verified_intern = _tailor_experience_list(p_dict.get("internships", []), ai_pkg.experience, "Internship")

    # 4. Projects (strictly verified titles, live_url, github_url, dates)
    orig_projects = [ProjectItem.model_validate(p) for p in p_dict.get("projects", [])]
    ai_proj_by_title = {
        str(p.get("title", "")).lower().strip(): p
        for p in ai_pkg.selected_projects
        if isinstance(p, dict) and p.get("title")
    }

    # Score projects by ML similarity + JD skill match + AI selection boost
    scored: list[tuple[float, ProjectItem]] = []
    if orig_projects:
        proj_texts = [
            f"{p.title}. {p.description} {' '.join(p.bullets)} {', '.join(p.technologies)}"
            for p in orig_projects
        ]
        if predictor is not None and predictor.is_ready:
            p_embs, _ = predictor.encode_texts(proj_texts, batch_size=16)
            j_emb, _ = predictor.encode_texts([job_description], batch_size=1)
            sims = (p_embs @ j_emb[0]).tolist()
        else:
            sims = [0.5] * len(orig_projects)

        for idx, proj in enumerate(orig_projects):
            overlap = sum(1 for t in proj.technologies if t.lower() in jd_lower)
            ai_boost = 0.08 if proj.title.lower().strip() in ai_proj_by_title else 0.0
            scored.append((float(sims[idx]) + overlap * 0.15 + ai_boost, proj))
        scored.sort(key=lambda x: x[0], reverse=True)

    selected_projects: list[ProjectItem] = []
    content_removed: list[str] = []
    max_projects = 3 if len(orig_projects) > 3 else len(orig_projects)

    for idx, (_, orig_p) in enumerate(scored):
        if idx >= max_projects:
            content_removed.append(f"Omitted lower-relevance project '{orig_p.title}' to fit page budget.")
            continue

        ai_p = ai_proj_by_title.get(orig_p.title.lower().strip())
        orig_bullets = list(orig_p.bullets) or ([orig_p.description] if orig_p.description else [])
        final_bullets = list(orig_bullets)
        if ai_p and isinstance(ai_p.get("bullets"), list):
            src_nums = _numbers_in_text(" ".join(orig_bullets) + " " + orig_p.description)
            rewritten_p: list[str] = []
            for b_idx, b in enumerate(ai_p["bullets"][:max(len(orig_bullets), 3)]):
                b_str = str(b).strip()
                orig_b = orig_bullets[b_idx] if b_idx < len(orig_bullets) else ""
                if _is_bullet_truthful(b_str, src_nums | master_numbers, verified_lower):
                    rewritten_p.append(b_str)
                    if orig_b and b_str != orig_b:
                        bullet_rewrites.append(
                            ResumeChangeItem(
                                section=f"Project: {orig_p.title}",
                                change_type="rewritten",
                                before=orig_b,
                                after=b_str,
                                reason="Tailored project description toward JD responsibilities.",
                            )
                        )
                elif orig_b:
                    rewritten_p.append(orig_b)
                    truthfulness_notes.append(
                        f"Preserved original bullet in project '{orig_p.title}' to prevent unverified claims."
                    )
            if rewritten_p:
                final_bullets = rewritten_p

        # Preserve exact verified title, live_url, github_url, start_date, end_date, verified technologies
        verified_proj_techs = [t for t in orig_p.technologies if t.lower() in verified_lower] or orig_p.technologies
        selected_projects.append(
            ProjectItem(
                id=orig_p.id,
                title=orig_p.title,
                description=orig_p.description if final_bullets == orig_bullets else (final_bullets[0] if final_bullets else orig_p.description),
                bullets=final_bullets,
                technologies=verified_proj_techs,
                live_url=orig_p.live_url,
                github_url=orig_p.github_url,
                start_date=orig_p.start_date,
                end_date=orig_p.end_date,
            )
        )

    # 5. Education, Certifications, Achievements, Coding Profiles & Contact info copied verbatim from Master Profile
    content = TailoredResumeContent(
        full_name=str(p_dict.get("full_name") or ""),
        email=str(p_dict.get("email") or ""),
        mobile_number=str(p_dict.get("mobile_number") or ""),
        location=str(p_dict.get("location") or ""),
        linkedin_url=str(p_dict.get("linkedin_url") or ""),
        github_url=str(p_dict.get("github_url") or ""),
        portfolio_url=str(p_dict.get("portfolio_url") or ""),
        professional_summary=summary,
        technical_skills=tech_skills,
        experience=verified_work,
        internships=verified_intern,
        selected_projects=selected_projects,
        education=p_dict.get("education", []),
        certifications=p_dict.get("certifications", []),
        achievements=p_dict.get("achievements", []),
        coding_profiles=p_dict.get("coding_profiles", []),
    )

    # Dynamic section order if caller did not specify
    if not section_order:
        if len(verified_work) == 0 and len(verified_intern) == 0 and len(selected_projects) > 0:
            section_order_final = list(FRESHER_SECTION_ORDER)
        else:
            section_order_final = list(DEFAULT_SECTION_ORDER)
    else:
        section_order_final = list(section_order)

    if not truthfulness_notes:
        truthfulness_notes.append(
            "Verified all contact info, education dates, employers, projects, links, and technical skills against your Master Resume."
        )

    return content, section_order_final, bullet_rewrites, content_removed, skills_prioritized, truthfulness_notes


def compute_before_after_comparison(
    *,
    predictor: ResumeMatchPredictor,
    profile: MasterProfilePayload | dict[str, Any],
    tailored_content: TailoredResumeContent | dict[str, Any],
    job_description: str,
    skills_prioritized: list[str],
    content_removed: list[str],
    bullet_rewrites: list[ResumeChangeItem],
) -> ResumeComparisonMetrics:
    """Recalculate genuine Sentence-BERT cosine similarity and keyword coverage before vs after tailoring."""
    master_text = render_master_profile_to_text(profile) or "Candidate profile"
    tailored_text = render_tailored_resume_to_text(tailored_content) or master_text

    orig_pred = predictor.predict_similarity(master_text, job_description)
    tail_pred = predictor.predict_similarity(tailored_text, job_description)

    orig_skills = compare_resume_and_job_skills(master_text, job_description)
    tail_skills = compare_resume_and_job_skills(tailored_text, job_description)

    before_matched = sorted(set(orig_skills.matched_required_skills) | set(orig_skills.matched_optional_skills))
    after_matched = sorted(set(tail_skills.matched_required_skills) | set(tail_skills.matched_optional_skills))

    keywords_added = [s for s in after_matched if s not in before_matched]
    remaining_gaps = [m["skill"] for m in tail_skills.missing_required_skills]

    t_dict = tailored_content.model_dump() if isinstance(tailored_content, TailoredResumeContent) else tailored_content
    projects_selected = [str(p.get("title", "")) for p in t_dict.get("selected_projects", []) if p.get("title")]

    return ResumeComparisonMetrics(
        original_cosine_similarity=orig_pred.cosine_similarity,
        original_similarity_pct=orig_pred.similarity_percentage,
        tailored_cosine_similarity=tail_pred.cosine_similarity,
        tailored_similarity_pct=tail_pred.similarity_percentage,
        similarity_delta_pct=round(tail_pred.similarity_percentage - orig_pred.similarity_percentage, 2),
        before_required_coverage_pct=orig_skills.required_coverage_pct,
        after_required_coverage_pct=tail_skills.required_coverage_pct,
        before_matched_skills=before_matched,
        after_matched_skills=after_matched,
        skills_prioritized=skills_prioritized,
        projects_selected=projects_selected,
        keywords_added=keywords_added,
        content_removed=content_removed,
        bullet_rewrites=bullet_rewrites,
        remaining_skill_gaps=remaining_gaps,
        model_version=tail_pred.model_version,
        interpretation_disclaimer=(
            "Original and tailored similarities are genuine Sentence-BERT cosine similarity measurements. "
            "They are NOT hiring probability or a guaranteed ATS pass score."
        ),
    )
