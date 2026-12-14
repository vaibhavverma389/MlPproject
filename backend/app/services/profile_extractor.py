"""Structured Master Resume parser and text rendering utilities."""

from __future__ import annotations

import re
import uuid
from typing import Any

from backend.app.schemas.application_studio import (
    AchievementItem,
    CertificationItem,
    CodingProfileItem,
    EducationItem,
    ExperienceItem,
    MasterProfilePayload,
    ProjectItem,
    SkillItem,
    TailoredResumeContent,
)
from ml.inference.skill_extractor import SKILL_CATALOG, extract_skills

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(r"(?<!\d)(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{2,4}\)?[\s.-]?)?\d{3,5}[\s.-]?\d{4,5}(?!\d)")
_URL_RE = re.compile(r"https?://[^\s<>()\[\],;\"']+|(?:www\.)[^\s<>()\[\],;\"']+", re.IGNORECASE)
_DATE_RANGE_RE = re.compile(
    r"((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?\s+\d{4}|\d{4}|(?:0?[1-9]|1[0-2])/\d{4})\s*(?:-|–|—|to)\s*(Present|Current|Now|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?\s+\d{4}|\d{4}|(?:0?[1-9]|1[0-2])/\d{4})",
    re.IGNORECASE,
)

_SECTION_HEADERS = {
    "summary": re.compile(r"^(?:professional\s+summary|summary|profile|about\s+me|career\s+objective|objective)\b[:\s]*$", re.IGNORECASE),
    "skills": re.compile(r"^(?:technical\s+skills|skills|core\s+competencies|technologies|tech\s+stack)\b[:\s]*$", re.IGNORECASE),
    "experience": re.compile(r"^(?:work\s+experience|professional\s+experience|experience|employment\s+history|employment)\b[:\s]*$", re.IGNORECASE),
    "internships": re.compile(r"^(?:internships?|internship\s+experience)\b[:\s]*$", re.IGNORECASE),
    "projects": re.compile(r"^(?:projects?|selected\s+projects?|personal\s+projects?|academic\s+projects?|key\s+projects?)\b[:\s]*$", re.IGNORECASE),
    "education": re.compile(r"^(?:education|academic\s+background|academic\s+qualifications|qualifications)\b[:\s]*$", re.IGNORECASE),
    "certifications": re.compile(r"^(?:certifications?|licenses?\s*(?:&|and)\s*certifications?|courses)\b[:\s]*$", re.IGNORECASE),
    "achievements": re.compile(r"^(?:achievements?|honors?\s*(?:&|and)\s*awards?|awards?|accomplishments?)\b[:\s]*$", re.IGNORECASE),
    "coding_profiles": re.compile(r"^(?:coding\s+profiles?|competitive\s+programming|profiles?)\b[:\s]*$", re.IGNORECASE),
}

_CODING_PLATFORMS = {
    "leetcode.com": "LeetCode",
    "codeforces.com": "Codeforces",
    "hackerrank.com": "HackerRank",
    "codechef.com": "CodeChef",
    "geeksforgeeks.org": "GeeksforGeeks",
    "kaggle.com": "Kaggle",
    "atcoder.jp": "AtCoder",
}


def _normalize_url(url: str) -> str:
    u = url.strip().rstrip(".,;)")
    if u.lower().startswith("www."):
        return "https://" + u
    return u


def _split_sections(text: str) -> dict[str, list[str]]:
    sections: dict[str, list[str]] = {"header": []}
    current = "header"
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        matched_section: str | None = None
        clean_header = line.rstrip(":").strip()
        if len(clean_header) <= 45:
            for key, pattern in _SECTION_HEADERS.items():
                if pattern.match(clean_header):
                    matched_section = key
                    break
        if matched_section:
            current = matched_section
            sections.setdefault(current, [])
        else:
            sections.setdefault(current, []).append(line)
    return sections


def _parse_skills_lines(lines: list[str], full_text: str) -> list[SkillItem]:
    seen: dict[str, SkillItem] = {}

    for line in lines:
        category = "Technical"
        content = line
        if ":" in line:
            left, right = line.split(":", 1)
            if 2 <= len(left.strip()) <= 35:
                category = left.strip()
                content = right
        tokens = re.split(r"[,|;/•]+", content)
        for tok in tokens:
            name = re.sub(r"^\s*[-*]\s*", "", tok).strip()
            if not name or len(name) > 45 or len(name) < 1:
                continue
            key = name.lower()
            if key not in seen:
                seen[key] = SkillItem(
                    id=uuid.uuid4().hex[:12],
                    name=name,
                    category=category,
                )

    # Supplement with canonical catalog skills found in resume text
    for ev in extract_skills(full_text):
        key = ev.skill.lower()
        if key not in seen:
            seen[key] = SkillItem(
                id=uuid.uuid4().hex[:12],
                name=ev.skill,
                category=ev.category,
            )
    return list(seen.values())


def _parse_education(lines: list[str]) -> list[EducationItem]:
    if not lines:
        return []
    items: list[EducationItem] = []
    current_lines: list[str] = []

    def _flush(block: list[str]) -> None:
        if not block:
            return
        joined = " | ".join(block)
        m_date = _DATE_RANGE_RE.search(joined)
        start_d = m_date.group(1).strip() if m_date else ""
        end_d = m_date.group(2).strip() if m_date else ""
        if not m_date:
            yr = re.findall(r"\b(?:19|20)\d{2}\b", joined)
            if len(yr) >= 2:
                start_d, end_d = yr[0], yr[1]
            elif len(yr) == 1:
                end_d = yr[0]
        gpa_match = re.search(r"(?:CGPA|GPA|Percentage|Score)[:\s]*([0-9.]+\s*(?:/\s*[0-9.]+|%)?)", joined, re.IGNORECASE)
        gpa = gpa_match.group(1).strip() if gpa_match else ""
        degree = ""
        institution = block[0]
        for ln in block:
            if re.search(r"\b(B\.?Tech|B\.?E\.?|B\.?Sc|M\.?Tech|M\.?Sc|Master|Bachelor|PhD|Diploma|High School)\b", ln, re.IGNORECASE):
                degree = _DATE_RANGE_RE.sub("", ln).strip(" |-,")
                break
        if len(block) >= 2 and degree == _DATE_RANGE_RE.sub("", block[0]).strip(" |-,"):
            institution = _DATE_RANGE_RE.sub("", block[1]).strip(" |-,")
        else:
            institution = _DATE_RANGE_RE.sub("", block[0]).strip(" |-,")
        items.append(
            EducationItem(
                id=uuid.uuid4().hex[:12],
                institution=institution[:140],
                degree=(degree or (block[1] if len(block) > 1 else ""))[:140],
                start_date=start_d,
                end_date=end_d,
                grade_or_gpa=gpa,
                highlights=[b.lstrip("-* ").strip() for b in block[2:] if len(b.strip()) > 4][:4],
            )
        )

    for line in lines:
        is_new_entry = bool(
            re.search(r"\b(University|Institute|College|School|B\.?Tech|B\.?E\.?|Bachelor|Master|M\.?Tech|PhD)\b", line, re.IGNORECASE)
        ) and len(current_lines) >= 2
        if is_new_entry:
            _flush(current_lines)
            current_lines = [line]
        else:
            current_lines.append(line)
    _flush(current_lines)
    return items


def _parse_experience_block(lines: list[str], default_type: str = "Full-time") -> list[ExperienceItem]:
    if not lines:
        return []
    entries: list[list[str]] = []
    cur: list[str] = []
    for line in lines:
        is_bullet = line.startswith(("-", "*", "•"))
        has_dates = bool(_DATE_RANGE_RE.search(line))
        if cur and has_dates and not is_bullet:
            entries.append(cur)
            cur = [line]
        else:
            cur.append(line)
    if cur:
        entries.append(cur)

    parsed: list[ExperienceItem] = []
    for block in entries:
        header = block[0]
        m_date = _DATE_RANGE_RE.search(header)
        start_d = m_date.group(1).strip() if m_date else ""
        end_d = m_date.group(2).strip() if m_date else ""
        clean_header = _DATE_RANGE_RE.sub("", header).strip(" |,-")
        parts = [p.strip() for p in re.split(r"\s*[|@–—-]\s*", clean_header) if p.strip()]
        role = parts[0] if parts else clean_header
        company = parts[1] if len(parts) > 1 else ""
        if not company and len(block) > 1 and not block[1].startswith(("-", "*", "•")):
            company = block[1].strip()
            bullet_lines = block[2:]
        else:
            bullet_lines = block[1:]

        bullets = [re.sub(r"^\s*[-*•]\s*", "", b).strip() for b in bullet_lines if len(b.strip()) > 3]
        block_text = " ".join(block)
        techs = [ev.skill for ev in extract_skills(block_text)]
        emp_type = "Internship" if ("intern" in role.lower() or default_type.lower() == "internship") else default_type
        parsed.append(
            ExperienceItem(
                id=uuid.uuid4().hex[:12],
                company=company[:140],
                role=role[:140],
                start_date=start_d,
                end_date=end_d,
                is_current=end_d.lower() in {"present", "current", "now"},
                employment_type=emp_type,
                description=" ".join(bullets[:2])[:400],
                bullets=bullets[:8],
                technologies=techs,
            )
        )
    return parsed


def _parse_projects(lines: list[str]) -> list[ProjectItem]:
    if not lines:
        return []
    blocks: list[list[str]] = []
    cur: list[str] = []
    for line in lines:
        is_bullet = line.startswith(("-", "*", "•"))
        looks_like_title = (
            not is_bullet
            and len(line) <= 110
            and (
                "|" in line
                or "github.com" in line.lower()
                or "http" in line.lower()
                or bool(_DATE_RANGE_RE.search(line))
                or (len(cur) >= 2 and not cur[-1].endswith(","))
            )
        )
        if cur and looks_like_title and any(ln.startswith(("-", "*", "•")) or len(ln) > 35 for ln in cur):
            blocks.append(cur)
            cur = [line]
        else:
            cur.append(line)
    if cur:
        blocks.append(cur)

    projects: list[ProjectItem] = []
    for block in blocks:
        joined = "\n".join(block)
        urls = [_normalize_url(u) for u in _URL_RE.findall(joined)]
        github_url = next((u for u in urls if "github.com" in u.lower()), "")
        live_url = next((u for u in urls if "github.com" not in u.lower()), "")

        header = _URL_RE.sub("", block[0]).strip(" |,-")
        m_date = _DATE_RANGE_RE.search(header)
        start_d = m_date.group(1).strip() if m_date else ""
        end_d = m_date.group(2).strip() if m_date else ""
        title_clean = _DATE_RANGE_RE.sub("", header).strip(" |,-")
        title_parts = [p.strip() for p in title_clean.split("|") if p.strip()]
        title = title_parts[0] if title_parts else (block[0][:80] or "Project")

        bullets = [
            re.sub(r"^\s*[-*•]\s*", "", _URL_RE.sub("", b)).strip()
            for b in block[1:]
            if len(_URL_RE.sub("", b).strip(" -*•|")) > 5
        ]
        techs = [ev.skill for ev in extract_skills(joined)]
        projects.append(
            ProjectItem(
                id=uuid.uuid4().hex[:12],
                title=title[:140],
                description=bullets[0] if bullets else "",
                bullets=bullets[:6],
                technologies=techs,
                live_url=live_url,
                github_url=github_url,
                start_date=start_d,
                end_date=end_d,
            )
        )
    return projects


def extract_master_profile_from_text(
    raw_text: str,
    *,
    fallback_name: str = "",
    fallback_email: str = "",
) -> MasterProfilePayload:
    """Deterministically extract structured candidate profile fields from resume text."""
    sections = _split_sections(raw_text)
    header_lines = sections.get("header", [])
    full_text = raw_text.strip()

    email_match = _EMAIL_RE.search(full_text)
    email = email_match.group(0) if email_match else fallback_email

    phone_match = _PHONE_RE.search("\n".join(header_lines[:8]) or full_text[:600])
    mobile = phone_match.group(0).strip() if phone_match else ""

    urls = [_normalize_url(u) for u in _URL_RE.findall(full_text)]
    linkedin_url = next((u for u in urls if "linkedin.com" in u.lower()), "")
    github_url = next(
        (u for u in urls if "github.com" in u.lower() and u.rstrip("/").count("/") <= 3),
        next((u for u in urls if "github.com" in u.lower()), ""),
    )

    coding_profiles: list[CodingProfileItem] = []
    seen_coding: set[str] = set()
    for u in urls:
        lower = u.lower()
        for domain, platform in _CODING_PLATFORMS.items():
            if domain in lower and platform not in seen_coding:
                seen_coding.add(platform)
                username = u.rstrip("/").split("/")[-1]
                coding_profiles.append(
                    CodingProfileItem(
                        id=uuid.uuid4().hex[:12],
                        platform=platform,
                        username=username,
                        url=u,
                    )
                )

    portfolio_url = ""
    for u in urls:
        lower = u.lower()
        if any(d in lower for d in ("linkedin.com", "github.com", *_CODING_PLATFORMS.keys())):
            continue
        if any(ext in lower for ext in ("vercel.app", "netlify.app", "github.io", "portfolio", "me", "dev", "io")):
            portfolio_url = u
            break

    # Name guess from first non-contact line in header
    full_name = fallback_name
    for ln in header_lines[:4]:
        clean = _EMAIL_RE.sub("", _URL_RE.sub("", _PHONE_RE.sub("", ln))).strip(" |,-")
        if 2 <= len(clean) <= 60 and len(clean.split()) <= 5 and "@" not in clean:
            full_name = clean
            break

    # Location guess from header lines
    location = ""
    for ln in header_lines[:6]:
        loc_match = re.search(r"\b([A-Z][a-zA-Z]+(?:\s[A-Z][a-zA-Z]+)?,\s*(?:[A-Z]{2}|India|USA|UK|Canada|Remote|[A-Z][a-zA-Z]+))\b", ln)
        if loc_match:
            location = loc_match.group(1)
            break

    # Experience & internships
    all_exp = _parse_experience_block(sections.get("experience", []), default_type="Full-time")
    work_experience = [e for e in all_exp if "intern" not in e.role.lower() and "intern" not in e.employment_type.lower()]
    internships = [e for e in all_exp if e not in work_experience]
    internships.extend(_parse_experience_block(sections.get("internships", []), default_type="Internship"))

    projects = _parse_projects(sections.get("projects", []))
    education = _parse_education(sections.get("education", []))
    skills = _parse_skills_lines(sections.get("skills", []), full_text)

    certs: list[CertificationItem] = []
    for ln in sections.get("certifications", []):
        clean = re.sub(r"^\s*[-*•]\s*", "", ln).strip()
        if len(clean) > 3:
            certs.append(
                CertificationItem(
                    id=uuid.uuid4().hex[:12],
                    name=clean[:180],
                )
            )

    achievements: list[AchievementItem] = []
    for ln in sections.get("achievements", []):
        clean = re.sub(r"^\s*[-*•]\s*", "", ln).strip()
        if len(clean) > 3:
            achievements.append(
                AchievementItem(
                    id=uuid.uuid4().hex[:12],
                    title=clean[:180],
                    description=clean[:300],
                )
            )

    summary = " ".join(sections.get("summary", []))[:1500]
    candidate_level = "experienced" if len(work_experience) > 0 else "fresher"

    return MasterProfilePayload(
        full_name=full_name,
        email=email,
        mobile_number=mobile,
        location=location,
        linkedin_url=linkedin_url,
        github_url=github_url,
        portfolio_url=portfolio_url,
        professional_summary_base=summary,
        availability="",
        candidate_level=candidate_level,
        education=education,
        technical_skills=skills,
        work_experience=work_experience,
        internships=internships,
        projects=projects,
        certifications=certs,
        achievements=achievements,
        coding_profiles=coding_profiles,
        is_verified=False,
    )


def collect_verified_profile_skills(profile: MasterProfilePayload | dict[str, Any]) -> list[str]:
    """Collect all unique verified skill names from a Master Profile (never inventing external ones)."""
    data = profile.model_dump() if isinstance(profile, MasterProfilePayload) else profile
    ordered: list[str] = []
    seen: set[str] = set()

    def _add(name: str) -> None:
        cleaned = (name or "").strip()
        if cleaned and cleaned.lower() not in seen:
            seen.add(cleaned.lower())
            ordered.append(cleaned)

    for sk in data.get("technical_skills", []):
        _add(sk.get("name", "") if isinstance(sk, dict) else str(sk))

    for exp_key in ("work_experience", "internships"):
        for exp in data.get(exp_key, []):
            for t in exp.get("technologies", []):
                _add(t)

    for proj in data.get("projects", []):
        for t in proj.get("technologies", []):
            _add(t)

    # Also detect catalog skills strictly inside verified experience/project/summary text
    text_blob = render_master_profile_to_text(data)
    for ev in extract_skills(text_blob):
        _add(ev.skill)

    return ordered


def render_master_profile_to_text(profile: MasterProfilePayload | dict[str, Any]) -> str:
    """Render structured Master Profile into clean plain text for ML similarity scoring."""
    data = profile.model_dump() if isinstance(profile, MasterProfilePayload) else profile
    parts: list[str] = []

    if data.get("full_name"):
        parts.append(str(data["full_name"]))
    if data.get("professional_summary_base"):
        parts.append(f"Summary: {data['professional_summary_base']}")

    skills = [
        (s.get("name", "") + (f" ({s['description']})" if isinstance(s, dict) and s.get("description") else ""))
        if isinstance(s, dict)
        else str(s)
        for s in data.get("technical_skills", [])
    ]
    if skills:
        parts.append("Technical Skills: " + ", ".join(s for s in skills if s))

    for label, key in (("Work Experience", "work_experience"), ("Internships", "internships")):
        for exp in data.get(key, []):
            line = f"{label}: {exp.get('role', '')} at {exp.get('company', '')} ({exp.get('start_date', '')} - {exp.get('end_date', '')})"
            if exp.get("description"):
                line += f" {exp['description']}"
            if exp.get("bullets"):
                line += " " + " ".join(exp["bullets"])
            if exp.get("technologies"):
                line += " Technologies: " + ", ".join(exp["technologies"])
            parts.append(line)

    for proj in data.get("projects", []):
        line = f"Project: {proj.get('title', '')}"
        if proj.get("description"):
            line += f" - {proj['description']}"
        if proj.get("bullets"):
            line += " " + " ".join(proj["bullets"])
        if proj.get("technologies"):
            line += " Stack: " + ", ".join(proj["technologies"])
        parts.append(line)

    for edu in data.get("education", []):
        parts.append(
            f"Education: {edu.get('degree', '')} {edu.get('field_of_study', '')} at {edu.get('institution', '')} ({edu.get('start_date', '')}-{edu.get('end_date', '')})"
        )

    for cert in data.get("certifications", []):
        parts.append(f"Certification: {cert.get('name', '')} {cert.get('issuer', '')}")

    for ach in data.get("achievements", []):
        parts.append(f"Achievement: {ach.get('title', '')} {ach.get('description', '')}")

    return "\n".join(p.strip() for p in parts if p and p.strip())


def render_tailored_resume_to_text(content: TailoredResumeContent | dict[str, Any]) -> str:
    """Render tailored resume structured content into plain text for ML similarity evaluation."""
    data = content.model_dump() if isinstance(content, TailoredResumeContent) else content
    parts: list[str] = []
    if data.get("full_name"):
        parts.append(str(data["full_name"]))
    if data.get("professional_summary"):
        parts.append(f"Professional Summary: {data['professional_summary']}")

    tech_skills = data.get("technical_skills", {})
    if isinstance(tech_skills, dict):
        for cat, items in tech_skills.items():
            if items:
                parts.append(f"{cat}: {', '.join(items)}")

    for exp in [*data.get("experience", []), *data.get("internships", [])]:
        line = f"{exp.get('role', '')} at {exp.get('company', '')} ({exp.get('start_date', '')} - {exp.get('end_date', '')})"
        if exp.get("bullets"):
            line += " " + " ".join(exp["bullets"])
        elif exp.get("description"):
            line += " " + exp["description"]
        parts.append(line)

    for proj in data.get("selected_projects", []):
        line = f"Project: {proj.get('title', '')}"
        if proj.get("description"):
            line += f" {proj['description']}"
        if proj.get("bullets"):
            line += " " + " ".join(proj["bullets"])
        if proj.get("technologies"):
            line += " Technologies: " + ", ".join(proj["technologies"])
        parts.append(line)

    for edu in data.get("education", []):
        parts.append(f"Education: {edu.get('degree', '')} {edu.get('field_of_study', '')} at {edu.get('institution', '')}")

    for cert in data.get("certifications", []):
        parts.append(f"Certification: {cert.get('name', '')}")

    for ach in data.get("achievements", []):
        parts.append(f"Achievement: {ach.get('title', '')} {ach.get('description', '')}")

    return "\n".join(p.strip() for p in parts if p and p.strip())


def get_canonical_skill_categories() -> dict[str, str]:
    """Return canonical skill -> category mapping from SKILL_CATALOG."""
    return {k: str(v["category"]) for k, v in SKILL_CATALOG.items()}
