"""Intelligent Job Description metadata extraction, role classification, and ML comparison."""

from __future__ import annotations

import re
from typing import Any

from backend.app.schemas.application_studio import (
    JobMetadataExtractResponse,
    MasterProfilePayload,
    RelevantProjectMatch,
    RoleArchetype,
)
from backend.app.services.profile_extractor import (
    collect_verified_profile_skills,
    render_master_profile_to_text,
)
from ml.inference.predictor import ResumeMatchPredictor
from ml.inference.recommender import build_explainable_analysis, split_meaningful_segments
from ml.inference.skill_extractor import SKILL_CATALOG, compare_resume_and_job_skills, extract_skills

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_URL_RE = re.compile(r"https?://[^\s<>()\[\],;\"']+", re.IGNORECASE)

_SOFT_SKILLS = [
    "communication",
    "collaboration",
    "teamwork",
    "problem solving",
    "problem-solving",
    "leadership",
    "ownership",
    "mentoring",
    "agile",
    "scrum",
    "analytical thinking",
    "adaptability",
    "time management",
    "attention to detail",
    "stakeholder management",
    "critical thinking",
]

_EXTENDED_ATS_KEYWORDS = [
    "DSA",
    "Data Structures",
    "Algorithms",
    "OOP",
    "System Design",
    "Microservices",
    "Authentication",
    "JWT",
    "OAuth",
    "Caching",
    "Scalability",
    "Unit Testing",
    "Accessibility",
    "Responsive Design",
    "Performance Optimization",
    "Model Training",
    "Embeddings",
    "Sentence-BERT",
    "Vector Search",
    "RAG",
    "DBMS",
    "Operating Systems",
    "Computer Networks",
]

ROLE_SKILL_PRIORITIES: dict[RoleArchetype, list[str]] = {
    "frontend": [
        "React",
        "TypeScript",
        "JavaScript",
        "Next.js",
        "Tailwind CSS",
        "HTML/CSS",
        "GraphQL",
        "REST API",
        "Git",
    ],
    "backend": [
        "Python",
        "FastAPI",
        "Node.js",
        "Express",
        "Django",
        "Flask",
        "Spring Boot",
        "REST API",
        "PostgreSQL",
        "MongoDB",
        "MySQL",
        "Redis",
        "Docker",
        "AWS",
        "Git",
    ],
    "fullstack": [
        "React",
        "TypeScript",
        "JavaScript",
        "Next.js",
        "Node.js",
        "Express",
        "Python",
        "FastAPI",
        "PostgreSQL",
        "MongoDB",
        "REST API",
        "Docker",
        "AWS",
        "Git",
    ],
    "sde": [
        "Java",
        "C++",
        "Python",
        "SQL",
        "Git",
        "Linux",
        "Docker",
        "PostgreSQL",
        "MySQL",
        "REST API",
    ],
    "aiml": [
        "Python",
        "Machine Learning",
        "NLP",
        "PyTorch",
        "TensorFlow",
        "Scikit-learn",
        "Pandas",
        "NumPy",
        "spaCy",
        "FastAPI",
        "Docker",
    ],
    "general": [],
}


def detect_role_archetype(job_role: str, job_description: str = "") -> RoleArchetype:
    combined = f"{job_role}\n{job_description[:1200]}".lower()
    if any(k in combined for k in ("ai/ml", "ai engineer", "ml engineer", "machine learning", "nlp", "data scientist", "deep learning")):
        return "aiml"
    if any(k in combined for k in ("full stack", "full-stack", "fullstack")):
        return "fullstack"
    if any(k in combined for k in ("frontend", "front-end", "front end", "ui engineer", "react developer")):
        return "frontend"
    if any(k in combined for k in ("backend", "back-end", "back end", "api engineer", "server-side")):
        return "backend"
    if any(k in combined for k in ("software development engineer", "sde", "software engineer", "swe", "graduate engineer")):
        return "sde"
    return "general"


def extract_jd_metadata(job_description: str) -> JobMetadataExtractResponse:
    """Automatically extract company, role, HR contact, location, experience, and work type from pasted JD."""
    text = job_description.strip()
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]

    company = ""
    role = ""
    hr_name = ""
    hr_email = ""
    location = ""
    ext_job_id = ""
    app_url = ""
    exp_req = ""
    emp_type = ""
    work_mode = ""

    m_company = re.search(r"(?:Company|Organization|Employer)\s*[:\-]\s*([^\n,|]{2,80})", text, re.IGNORECASE)
    if m_company:
        company = m_company.group(1).strip()
    else:
        m_about = re.search(r"(?:About|Join)\s+([A-Z][A-Za-z0-9&.\- ]{1,40})(?:\s+is\s+|\s*,|\s*\n)", text)
        if m_about:
            company = m_about.group(1).strip()

    m_role = re.search(r"(?:Job\s*Title|Role|Position)\s*[:\-]\s*([^\n]{2,100})", text, re.IGNORECASE)
    if m_role:
        role = m_role.group(1).strip()
    elif lines:
        first = lines[0]
        if len(first) <= 85 and not first.lower().startswith(("about", "we are", "looking for", "requirements")):
            role = first

    m_hr = re.search(r"(?:Recruiter|HR|Contact\s*Person|Hiring\s*Manager)\s*[:\-]\s*([A-Z][a-zA-Z .'-]{2,60})", text, re.IGNORECASE)
    if m_hr:
        hr_name = m_hr.group(1).strip()

    emails = _EMAIL_RE.findall(text)
    if emails:
        hr_email = emails[0]

    m_loc = re.search(r"(?:Location|Work\s*Location|Office)\s*[:\-]\s*([^\n]{2,80})", text, re.IGNORECASE)
    if m_loc:
        location = m_loc.group(1).strip()

    m_jid = re.search(r"(?:Job\s*ID|Req(?:uisition)?\s*ID|Reference)\s*[:\-#]\s*([A-Za-z0-9_-]{3,40})", text, re.IGNORECASE)
    if m_jid:
        ext_job_id = m_jid.group(1).strip()

    urls = _URL_RE.findall(text)
    if urls:
        app_url = urls[0].rstrip(".,;)")

    m_exp = re.search(
        r"(\d+\s*(?:\+|-\s*\d+|to\s*\d+)?\s*years?(?:\s+of\s+experience)?|0-1\s*years?|fresher|entry[- ]level)",
        text,
        re.IGNORECASE,
    )
    if m_exp:
        exp_req = m_exp.group(1).strip()

    lower = text.lower()
    if re.search(r"\bintern(ship)?\b", lower):
        emp_type = "Internship"
    elif "fresher" in lower:
        emp_type = "Fresher"
    elif "entry-level" in lower or "entry level" in lower:
        emp_type = "Entry-level"
    elif "full-time" in lower or "full time" in lower:
        emp_type = "Full-time"

    if "hybrid" in lower:
        work_mode = "Hybrid"
    elif "remote" in lower:
        work_mode = "Remote"
    elif "onsite" in lower or "on-site" in lower:
        work_mode = "Onsite"

    if not location and work_mode:
        location = work_mode

    role_cat = detect_role_archetype(role, text)
    return JobMetadataExtractResponse(
        company_name=company,
        job_role=role,
        hr_name=hr_name,
        hr_email=hr_email,
        job_location=location,
        external_job_id=ext_job_id,
        job_application_url=app_url,
        experience_required=exp_req,
        employment_type=emp_type or "Full-time",
        work_mode=work_mode,
        role_category=role_cat,
    )


def _extract_deterministic_jd_details(job_description: str, skill_cmp: Any) -> dict[str, Any]:
    all_detected = [*skill_cmp.job_required_skills, *skill_cmp.job_optional_skills]
    langs: list[str] = []
    frameworks: list[str] = []
    dbs: list[str] = []
    cloud: list[str] = []

    for sk in all_detected:
        cat = SKILL_CATALOG.get(sk, {}).get("category", "")
        if cat == "Languages":
            langs.append(sk)
        elif cat in {"Frontend", "Backend", "Frameworks", "AI / ML"}:
            frameworks.append(sk)
        elif cat == "Databases":
            dbs.append(sk)
        elif cat == "DevOps & Cloud":
            cloud.append(sk)

    lower = job_description.lower()
    soft = [s.title() for s in _SOFT_SKILLS if s in lower]
    ats_keywords = list(dict.fromkeys([
        *all_detected,
        *[kw for kw in _EXTENDED_ATS_KEYWORDS if re.search(rf"\b{re.escape(kw.lower())}\b", lower)],
    ]))

    exp_match = re.search(
        r"(\d+\s*(?:\+|-\s*\d+|to\s*\d+)?\s*years?(?:\s+of)?(?:\s+experience)?|fresher|entry[- ]level|0-2\s*years?)",
        job_description,
        re.IGNORECASE,
    )
    edu_match = re.search(
        r"((?:Bachelor|Master|B\.?Tech|B\.?E\.?|M\.?Tech|B\.?Sc|Computer Science|CS|IT|Engineering)[^\n.]{0,90})",
        job_description,
        re.IGNORECASE,
    )

    responsibilities: list[str] = []
    eligibility_reqs: list[str] = []
    for seg in split_meaningful_segments(job_description, min_chars=20, max_segments=25):
        s_low = seg.lower()
        if any(w in s_low for w in ("cgpa", "gpa", "degree", "graduating", "batch", "eligible", "authorization", "relocate", "onsite", "years of experience")):
            eligibility_reqs.append(seg)
        if any(w in s_low for w in ("build", "design", "develop", "implement", "collaborate", "maintain", "optimize", "deploy", "write", "architect")):
            responsibilities.append(seg)

    return {
        "mandatory_technical_skills": list(skill_cmp.job_required_skills),
        "preferred_technical_skills": list(skill_cmp.job_optional_skills),
        "programming_languages": langs,
        "frameworks_and_libraries": frameworks,
        "database_requirements": dbs,
        "cloud_and_devops_requirements": cloud,
        "soft_skills": list(dict.fromkeys(soft)),
        "experience_requirements": exp_match.group(1).strip() if exp_match else "",
        "educational_qualifications": edu_match.group(1).strip() if edu_match else "",
        "job_responsibilities": responsibilities[:8],
        "important_ats_keywords": ats_keywords[:25],
        "eligibility_requirements": eligibility_reqs[:6],
    }


def _rank_relevant_projects(
    predictor: ResumeMatchPredictor,
    profile: MasterProfilePayload | dict[str, Any],
    job_description: str,
    jd_skills: set[str],
) -> list[RelevantProjectMatch]:
    data = profile.model_dump() if isinstance(profile, MasterProfilePayload) else profile
    projects = data.get("projects", [])
    if not projects:
        return []

    project_texts: list[str] = []
    for p in projects:
        txt = f"{p.get('title', '')}. {p.get('description', '')} {' '.join(p.get('bullets', []))} Technologies: {', '.join(p.get('technologies', []))}"
        project_texts.append(txt.strip())

    res_embs, _ = predictor.encode_texts(project_texts, batch_size=16)
    jd_emb, _ = predictor.encode_texts([job_description], batch_size=1)
    sims = (res_embs @ jd_emb[0]).tolist()

    jd_lower_skills = {s.lower() for s in jd_skills}
    ranked: list[RelevantProjectMatch] = []
    for idx, p in enumerate(projects):
        proj_skills = [ev.skill for ev in extract_skills(project_texts[idx])]
        for t in p.get("technologies", []):
            if t not in proj_skills:
                proj_skills.append(t)
        matched = [s for s in proj_skills if s.lower() in jd_lower_skills]
        sim_pct = round(max(0.0, min(1.0, float(sims[idx]))) * 100.0, 2)
        reason = (
            f"Matches {len(matched)} target skill(s): {', '.join(matched[:5])}"
            if matched
            else f"Semantic alignment {sim_pct:.1f}% with target responsibilities"
        )
        ranked.append(
            RelevantProjectMatch(
                project_id=str(p.get("id", f"proj-{idx}")),
                title=str(p.get("title", "Untitled Project")),
                semantic_alignment_pct=sim_pct,
                matched_skills=matched,
                reason=reason,
                live_url=str(p.get("live_url", "")),
                github_url=str(p.get("github_url", "")),
            )
        )

    ranked.sort(key=lambda item: (len(item.matched_skills), item.semantic_alignment_pct), reverse=True)
    return ranked


def _evaluate_eligibility_concerns(
    profile: MasterProfilePayload | dict[str, Any],
    job_description: str,
    experience_required: str,
) -> list[str]:
    data = profile.model_dump() if isinstance(profile, MasterProfilePayload) else profile
    concerns: list[str] = []
    work_exp = data.get("work_experience", [])
    internships = data.get("internships", [])
    exp_text = f"{experience_required} {job_description[:1200]}"
    m_years = re.search(r"(\d+)\s*\+?\s*years?", exp_text, re.IGNORECASE)
    if m_years:
        min_years = int(m_years.group(1))
        if min_years >= 2 and len(work_exp) == 0:
            concerns.append(
                f"Role specifies {min_years}+ years of experience, while your verified profile currently lists {len(internships)} internship(s) and 0 full-time work roles."
            )
    if re.search(r"\bon-?site\b", job_description, re.IGNORECASE) and data.get("location"):
        loc = str(data["location"]).strip()
        if loc and loc.lower() not in job_description.lower():
            concerns.append(f"Job appears onsite/location-specific; confirm relocation or commute from {loc}.")
    if re.search(r"(?:US\s+citizenship|security\s+clearance|work\s+authorization)", job_description, re.IGNORECASE):
        concerns.append("Job description mentions work authorization or clearance requirements — verify eligibility before applying.")
    return concerns


def analyze_jd_against_profile(
    *,
    predictor: ResumeMatchPredictor,
    profile: MasterProfilePayload | dict[str, Any],
    job_description: str,
    company_name: str = "",
    job_role: str = "",
    experience_required: str = "",
    ai_jd_insights: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run transparent ML + structured rule + optional Gemini analysis comparing JD vs verified Master Profile."""
    master_text = render_master_profile_to_text(profile)
    if len(master_text) < 15:
        master_text = "Candidate profile with limited details."

    prediction = predictor.predict_similarity(master_text, job_description)
    skill_cmp = compare_resume_and_job_skills(master_text, job_description)
    explanation = build_explainable_analysis(predictor, master_text, job_description, skill_cmp)
    det = _extract_deterministic_jd_details(job_description, skill_cmp)

    # Merge optional Gemini JD structured insights cleanly while keeping verified skill truth
    verified_skills = collect_verified_profile_skills(profile)
    verified_lower = {s.lower(): s for s in verified_skills}

    mandatory_skills = list(det["mandatory_technical_skills"])
    preferred_skills = list(det["preferred_technical_skills"])
    if ai_jd_insights:
        for s in ai_jd_insights.get("required_skills", []):
            if isinstance(s, str) and s.strip() and s.strip() not in mandatory_skills:
                mandatory_skills.append(s.strip())
        for s in ai_jd_insights.get("preferred_skills", []):
            if isinstance(s, str) and s.strip() and s.strip() not in preferred_skills and s.strip() not in mandatory_skills:
                preferred_skills.append(s.strip())
        for key in (
            "programming_languages",
            "frameworks_and_libraries",
            "database_requirements",
            "cloud_and_devops_requirements",
            "soft_skills",
            "job_responsibilities",
            "important_ats_keywords",
            "eligibility_requirements",
        ):
            ai_vals = ai_jd_insights.get(key)
            if isinstance(ai_vals, list) and ai_vals:
                merged = list(dict.fromkeys([*det[key], *[str(v).strip() for v in ai_vals if str(v).strip()]]))
                det[key] = merged[:25]
        for str_key in ("experience_requirements", "educational_qualifications"):
            if ai_jd_insights.get(str_key):
                det[str_key] = str(ai_jd_insights[str_key]).strip()

    # Exact matching against verified profile skills (case-insensitive)
    matching_skills: list[str] = []
    missing_skills: list[str] = []
    matched_req_count = 0
    for sk in mandatory_skills:
        if sk.lower() in verified_lower:
            matching_skills.append(sk)
            matched_req_count += 1
        else:
            missing_skills.append(sk)

    matched_pref_count = 0
    for sk in preferred_skills:
        if sk.lower() in verified_lower:
            if sk not in matching_skills:
                matching_skills.append(sk)
            matched_pref_count += 1
        elif sk not in missing_skills:
            missing_skills.append(sk)

    req_cov = (matched_req_count / len(mandatory_skills) * 100.0) if mandatory_skills else skill_cmp.required_coverage_pct
    pref_cov = (matched_pref_count / len(preferred_skills) * 100.0) if preferred_skills else 100.0

    all_jd_skills = set(mandatory_skills) | set(preferred_skills)
    relevant_projects = _rank_relevant_projects(predictor, profile, job_description, all_jd_skills)
    eligibility_concerns = _evaluate_eligibility_concerns(profile, job_description, experience_required)
    if ai_jd_insights and isinstance(ai_jd_insights.get("eligibility_concerns"), list):
        for c in ai_jd_insights["eligibility_concerns"]:
            if isinstance(c, str) and c.strip() and c.strip() not in eligibility_concerns:
                eligibility_concerns.append(c.strip())

    return {
        "role_category": detect_role_archetype(job_role, job_description),
        "mandatory_technical_skills": mandatory_skills,
        "preferred_technical_skills": preferred_skills,
        "programming_languages": det["programming_languages"],
        "frameworks_and_libraries": det["frameworks_and_libraries"],
        "database_requirements": det["database_requirements"],
        "cloud_and_devops_requirements": det["cloud_and_devops_requirements"],
        "soft_skills": det["soft_skills"],
        "experience_requirements": det["experience_requirements"] or experience_required,
        "educational_qualifications": det["educational_qualifications"],
        "job_responsibilities": det["job_responsibilities"],
        "important_ats_keywords": det["important_ats_keywords"],
        "eligibility_requirements": det["eligibility_requirements"],
        "cosine_similarity": prediction.cosine_similarity,
        "semantic_similarity_pct": prediction.similarity_percentage,
        "required_skills_coverage_pct": round(req_cov, 2),
        "preferred_skills_coverage_pct": round(pref_cov, 2),
        "matching_skills": matching_skills,
        "missing_skills": missing_skills,
        "missing_skill_details": skill_cmp.missing_required_skills + skill_cmp.missing_optional_skills,
        "relevant_projects": [p.model_dump() for p in relevant_projects],
        "eligibility_concerns": eligibility_concerns,
        "resume_improvement_suggestions": explanation["suggestions"],
        "model_version": prediction.model_version,
        "interpretation_disclaimer": (
            "Semantic similarity reflects Sentence-BERT embedding cosine similarity and verified keyword overlap. "
            "It is NOT a hiring probability or a guaranteed ATS passing score."
        ),
    }
