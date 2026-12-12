"""Transparent, evidence-based technical skill extraction and gap analysis engine."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from typing import Any

# Canonical skill -> metadata (category, aliases, related canonical skills)
# Ordered / curated explicitly for auditability; zero demographic attributes are ever inspected.
SKILL_CATALOG: dict[str, dict[str, Any]] = {
    "Python": {
        "category": "Languages",
        "aliases": ["python", "python3", "python 3", "py3"],
        "related": ["FastAPI", "Django", "Flask", "PyTorch", "TensorFlow", "Scikit-learn", "Pandas", "NumPy"],
    },
    "Java": {
        "category": "Languages",
        "aliases": ["java", "java ee", "j2ee", "core java", "jdk"],
        "related": ["Spring Boot"],
    },
    "JavaScript": {
        "category": "Languages",
        "aliases": ["javascript", "ecmascript", "es6", "es2015", "vanilla js"],
        "related": ["TypeScript", "React", "Next.js", "Node.js", "Express"],
    },
    "TypeScript": {
        "category": "Languages",
        "aliases": ["typescript", "ts"],
        "related": ["JavaScript", "React", "Next.js", "Node.js"],
    },
    "C++": {
        "category": "Languages",
        "aliases": ["c++", "cpp", "c/c++"],
        "related": [],
    },
    "C#": {
        "category": "Languages",
        "aliases": ["c#", "csharp", "c-sharp"],
        "related": [".NET", "ASP.NET"],
    },
    ".NET": {
        "category": "Frameworks",
        "aliases": [".net", "dotnet", ".net core", "asp.net", "asp.net core", "asp.net mvc"],
        "related": ["C#"],
    },
    "Go": {
        "category": "Languages",
        "aliases": ["golang", "go lang"],
        "related": ["Docker", "Kubernetes"],
    },
    "Rust": {
        "category": "Languages",
        "aliases": ["rust", "rustlang"],
        "related": [],
    },
    "SQL": {
        "category": "Databases",
        "aliases": ["sql", "t-sql", "tsql", "pl/sql", "plsql", "structured query language"],
        "related": ["PostgreSQL", "MySQL", "SQLite"],
    },
    "React": {
        "category": "Frontend",
        "aliases": ["react", "react.js", "reactjs", "react js"],
        "related": ["Next.js", "JavaScript", "TypeScript"],
    },
    "Next.js": {
        "category": "Frontend",
        "aliases": ["next.js", "nextjs", "next js"],
        "related": ["React", "TypeScript"],
    },
    "Tailwind CSS": {
        "category": "Frontend",
        "aliases": ["tailwind", "tailwind css", "tailwindcss"],
        "related": ["React", "Next.js"],
    },
    "HTML/CSS": {
        "category": "Frontend",
        "aliases": ["html", "html5", "css", "css3"],
        "related": ["React", "Tailwind CSS"],
    },
    "Node.js": {
        "category": "Backend",
        "aliases": ["node.js", "nodejs", "node js"],
        "related": ["Express", "JavaScript", "TypeScript"],
    },
    "Express": {
        "category": "Backend",
        "aliases": ["express.js", "expressjs", "express js", "node/express", "express/node", "express"],
        "related": ["Node.js"],
    },
    "FastAPI": {
        "category": "Backend",
        "aliases": ["fastapi", "fast api"],
        "related": ["Python", "REST API"],
    },
    "Django": {
        "category": "Backend",
        "aliases": ["django", "django rest framework", "drf"],
        "related": ["Python", "PostgreSQL"],
    },
    "Flask": {
        "category": "Backend",
        "aliases": ["flask"],
        "related": ["Python"],
    },
    "Spring Boot": {
        "category": "Backend",
        "aliases": ["spring boot", "springboot", "spring framework"],
        "related": ["Java"],
    },
    "REST API": {
        "category": "Backend",
        "aliases": ["rest api", "restful api", "restful services", "rest apis", "restful"],
        "related": ["FastAPI", "Django", "Express", "GraphQL"],
    },
    "GraphQL": {
        "category": "Backend",
        "aliases": ["graphql"],
        "related": ["REST API", "Node.js", "React"],
    },
    "MongoDB": {
        "category": "Databases",
        "aliases": ["mongodb", "mongo db", "mongo", "mongodb atlas", "motor", "pymongo"],
        "related": ["NoSQL"],
    },
    "PostgreSQL": {
        "category": "Databases",
        "aliases": ["postgresql", "postgres", "psql"],
        "related": ["SQL"],
    },
    "MySQL": {
        "category": "Databases",
        "aliases": ["mysql", "mariadb"],
        "related": ["SQL"],
    },
    "Redis": {
        "category": "Databases",
        "aliases": ["redis"],
        "related": [],
    },
    "Docker": {
        "category": "DevOps & Cloud",
        "aliases": ["docker", "dockerfile", "docker-compose", "docker compose"],
        "related": ["Kubernetes", "CI/CD"],
    },
    "Kubernetes": {
        "category": "DevOps & Cloud",
        "aliases": ["kubernetes", "k8s"],
        "related": ["Docker", "AWS"],
    },
    "AWS": {
        "category": "DevOps & Cloud",
        "aliases": ["aws", "amazon web services", "ec2", "s3", "aws lambda", "ecs", "eks"],
        "related": ["Docker", "Kubernetes", "GCP", "Azure"],
    },
    "GCP": {
        "category": "DevOps & Cloud",
        "aliases": ["gcp", "google cloud", "google cloud platform"],
        "related": ["AWS", "Azure"],
    },
    "Azure": {
        "category": "DevOps & Cloud",
        "aliases": ["azure", "microsoft azure"],
        "related": ["AWS", "GCP"],
    },
    "Git": {
        "category": "DevOps & Cloud",
        "aliases": ["git", "github", "gitlab", "bitbucket", "version control"],
        "related": ["CI/CD"],
    },
    "CI/CD": {
        "category": "DevOps & Cloud",
        "aliases": ["ci/cd", "cicd", "github actions", "jenkins", "continuous integration"],
        "related": ["Git", "Docker"],
    },
    "Linux": {
        "category": "DevOps & Cloud",
        "aliases": ["linux", "ubuntu", "bash", "shell scripting"],
        "related": ["Docker"],
    },
    "Machine Learning": {
        "category": "AI / ML",
        "aliases": [
            "machine learning",
            "ml",
            "deep learning",
            "supervised learning",
            "unsupervised learning",
            "predictive modeling",
        ],
        "related": ["PyTorch", "TensorFlow", "Scikit-learn", "NLP"],
    },
    "NLP": {
        "category": "AI / ML",
        "aliases": [
            "nlp",
            "natural language processing",
            "text mining",
            "text classification",
            "sentence transformers",
            "sentence-transformers",
            "hugging face",
            "huggingface",
            "transformers",
            "bert",
            "llm",
            "llms",
        ],
        "related": ["Machine Learning", "PyTorch", "spaCy"],
    },
    "PyTorch": {
        "category": "AI / ML",
        "aliases": ["pytorch", "torch"],
        "related": ["Machine Learning", "NLP", "TensorFlow"],
    },
    "TensorFlow": {
        "category": "AI / ML",
        "aliases": ["tensorflow", "tensor flow", "keras"],
        "related": ["Machine Learning", "PyTorch"],
    },
    "Scikit-learn": {
        "category": "AI / ML",
        "aliases": ["scikit-learn", "scikit learn", "sklearn"],
        "related": ["Machine Learning", "Pandas", "NumPy"],
    },
    "Pandas": {
        "category": "AI / ML",
        "aliases": ["pandas"],
        "related": ["Python", "NumPy", "Scikit-learn"],
    },
    "NumPy": {
        "category": "AI / ML",
        "aliases": ["numpy"],
        "related": ["Python", "Pandas", "Scikit-learn"],
    },
    "spaCy": {
        "category": "AI / ML",
        "aliases": ["spacy"],
        "related": ["NLP", "Python"],
    },
}

# Ambiguous short aliases that should require stricter uppercase or context awareness
_CASE_SENSITIVE_ALIASES = {"TS"}  # We keep "ts" lowercase disabled or checked carefully; let's check:
# Actually in SKILL_CATALOG we had "ts" in TypeScript; let's require exact/word boundaries and exclude common English words.
# "ts" could collide with "it's" or abbreviations? In "ts", wait: apostrophe isn't a letter, so "it's" has "it" + "'" + "s".
# Better: keep "ts" only when paired or uppercase, or keep unambiguous aliases! Let's audit aliases for zero false positives.
SKILL_CATALOG["TypeScript"]["aliases"] = ["typescript", "type script"]
SKILL_CATALOG["Machine Learning"]["aliases"] = [
    "machine learning",
    "deep learning",
    "supervised learning",
    "unsupervised learning",
    "predictive modeling",
    "ml",
]

_REQUIRED_HEADING_RE = re.compile(
    r"\b(required|requirements|must[- ]have|minimum qualifications|core skills|qualifications|essential)\b",
    re.IGNORECASE,
)
_OPTIONAL_HEADING_RE = re.compile(
    r"\b(preferred|nice[- ]to[- ]have|bonus|optional|plus|desired|good to have|advantageous)\b",
    re.IGNORECASE,
)


def _compile_alias_pattern(alias: str) -> re.Pattern[str]:
    """Compile a boundary-safe regex pattern preserving symbols like +, #, ."""
    escaped = re.escape(alias)
    # Allow flexible whitespace for multi-word phrases
    escaped = escaped.replace(r"\ ", r"\s+")
    # Negative lookbehind/lookahead avoid partial word matches (e.g. Java in JavaScript, C in CSS)
    pattern = rf"(?<![A-Za-z0-9_+#]){escaped}(?![A-Za-z0-9_+#])"
    # Short acronyms (<= 2 chars like ML, Go) could false-match lowercase snippets if not careful;
    # "ml" can appear as unit "50 ml" (milliliters) if case-insensitive, though rare in tech resumes.
    # Let's require uppercase or tech context for 2-letter acronyms like ML.
    if len(alias) <= 2 and alias.isalpha():
        return re.compile(rf"(?<![A-Za-z0-9_+#]){re.escape(alias.upper())}(?![A-Za-z0-9_+#])")
    return re.compile(pattern, re.IGNORECASE)


_COMPILED_PATTERNS: dict[str, list[tuple[str, re.Pattern[str]]]] = {
    skill: [(alias, _compile_alias_pattern(alias)) for alias in sorted(meta["aliases"], key=len, reverse=True)]
    for skill, meta in SKILL_CATALOG.items()
}


@dataclass
class SkillEvidence:
    skill: str
    category: str
    matched_alias: str
    match_type: str  # "exact" | "alias"
    occurrences: int
    evidence_snippets: list[str] = field(default_factory=list)


@dataclass
class SkillGapItem:
    skill: str
    category: str
    requirement_level: str  # "required" | "optional"
    status: str  # "matched" | "missing_with_related_evidence" | "missing"
    related_evidence: list[str] = field(default_factory=list)
    uncertainty_note: str = ""


@dataclass
class SkillComparisonResult:
    resume_skills: list[dict[str, Any]]
    job_required_skills: list[str]
    job_optional_skills: list[str]
    matched_required_skills: list[str]
    matched_optional_skills: list[str]
    missing_required_skills: list[dict[str, Any]]
    missing_optional_skills: list[dict[str, Any]]
    required_coverage_pct: float
    overall_coverage_pct: float
    transparency_notes: list[str]


def _extract_snippet(text: str, start: int, end: int, radius: int = 55) -> str:
    left = max(0, start - radius)
    right = min(len(text), end + radius)
    snippet = text[left:right].replace("\n", " ").strip()
    if left > 0:
        snippet = "..." + snippet
    if right < len(text):
        snippet = snippet + "..."
    return snippet


_EXPRESS_FALSE_POS_RE = re.compile(
    r"^\s+(?:interest|your|our|my|gratitude|concern|concerns|delivery|shipping|lane|checkout)\b",
    re.IGNORECASE,
)


def extract_skills(text: str, max_snippets_per_skill: int = 2) -> list[SkillEvidence]:
    """Extract normalized technical skills with matched alias and text evidence."""
    if not text or not text.strip():
        return []

    results: list[SkillEvidence] = []
    for canonical, alias_patterns in _COMPILED_PATTERNS.items():
        all_matches: list[tuple[str, re.Match[str]]] = []
        matched_spans: list[tuple[int, int]] = []
        for alias, pattern in alias_patterns:
            for m in pattern.finditer(text):
                if canonical == "Express" and alias == "express":
                    if _EXPRESS_FALSE_POS_RE.match(text[m.end() : m.end() + 25]):
                        continue
                span = m.span()
                # Avoid double-counting overlapping matches for the same canonical skill
                if any(not (span[1] <= s[0] or span[0] >= s[1]) for s in matched_spans):
                    continue
                matched_spans.append(span)
                all_matches.append((alias, m))

        if all_matches:
            all_matches.sort(key=lambda item: item[1].start())
            first_alias, first_match = all_matches[0]
            matched_raw = first_match.group(0)
            match_type = "exact" if matched_raw.lower() == canonical.lower() else "alias"
            snippets = [
                _extract_snippet(text, m.start(), m.end())
                for _, m in all_matches[:max_snippets_per_skill]
            ]
            results.append(
                SkillEvidence(
                    skill=canonical,
                    category=SKILL_CATALOG[canonical]["category"],
                    matched_alias=first_alias,
                    match_type=match_type,
                    occurrences=len(all_matches),
                    evidence_snippets=snippets,
                )
            )

    results.sort(key=lambda item: (-item.occurrences, item.skill))
    return results


def partition_job_skills(job_text: str) -> tuple[list[str], list[str], dict[str, SkillEvidence]]:
    """Split detected job skills into required vs optional based on JD section and inline cues."""
    all_ev = extract_skills(job_text)
    if not all_ev:
        return [], [], {}

    ev_by_skill = {item.skill: item for item in all_ev}
    lines = job_text.splitlines() if "\n" in job_text else re.split(r"(?<=[.!?])\s+", job_text)

    required_set: set[str] = set()
    optional_set: set[str] = set()
    current_section = "required"

    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        is_optional_cue = bool(_OPTIONAL_HEADING_RE.search(stripped))
        is_required_cue = bool(_REQUIRED_HEADING_RE.search(stripped))

        # Heading switches section state
        if len(stripped) <= 60:
            if is_optional_cue:
                current_section = "optional"
            elif is_required_cue:
                current_section = "required"

        line_skills = [item.skill for item in extract_skills(stripped, max_snippets_per_skill=1)]
        for sk in line_skills:
            if is_optional_cue and not is_required_cue:
                optional_set.add(sk)
            elif is_required_cue:
                required_set.add(sk)
            elif current_section == "optional":
                optional_set.add(sk)
            else:
                required_set.add(sk)

    # Ensure every detected job skill is classified, with required taking priority if mentioned in both
    optional_set -= required_set
    for sk in ev_by_skill:
        if sk not in required_set and sk not in optional_set:
            required_set.add(sk)

    return sorted(required_set), sorted(optional_set), ev_by_skill


def compare_resume_and_job_skills(resume_text: str, job_text: str) -> SkillComparisonResult:
    """Compare resume and job description skills transparently with evidence and caveats."""
    resume_evidence = extract_skills(resume_text)
    resume_skill_names = {item.skill for item in resume_evidence}

    job_required, job_optional, _ = partition_job_skills(job_text)

    matched_required = [s for s in job_required if s in resume_skill_names]
    matched_optional = [s for s in job_optional if s in resume_skill_names]

    def _build_missing(skills: list[str], level: str) -> list[dict[str, Any]]:
        missing_items: list[dict[str, Any]] = []
        for sk in skills:
            if sk in resume_skill_names:
                continue
            related_candidates = SKILL_CATALOG[sk].get("related", [])
            found_related = [rel for rel in related_candidates if rel in resume_skill_names]
            if found_related:
                status = "missing_with_related_evidence"
                note = (
                    f"Exact keyword '{sk}' was not matched, but resume mentions related technology "
                    f"({', '.join(found_related)}). Candidate may already have transferable experience."
                )
            else:
                status = "missing"
                note = (
                    f"No explicit mention of '{sk}' or known aliases was detected; absence of a "
                    f"keyword does not prove lack of practical familiarity."
                )
            missing_items.append(
                asdict(
                    SkillGapItem(
                        skill=sk,
                        category=SKILL_CATALOG[sk]["category"],
                        requirement_level=level,
                        status=status,
                        related_evidence=found_related,
                        uncertainty_note=note,
                    )
                )
            )
        return missing_items

    missing_required = _build_missing(job_required, "required")
    missing_optional = _build_missing(job_optional, "optional")

    req_cov = (len(matched_required) / len(job_required) * 100.0) if job_required else 100.0
    total_job_skills = len(job_required) + len(job_optional)
    total_matched = len(matched_required) + len(matched_optional)
    overall_cov = (total_matched / total_job_skills * 100.0) if total_job_skills else 100.0

    notes = [
        "Skill extraction uses explicit, case-insensitive, boundary-aware matching across normalized technical aliases.",
        "Missing-skill flags indicate absent keywords/aliases rather than confirmed inability; related tools are highlighted when present.",
        "Demographic and personal attributes are never used for skill extraction or similarity scoring.",
    ]
    if total_job_skills == 0:
        notes.append("No technical skills from the catalog were explicitly identified in the job description text.")

    return SkillComparisonResult(
        resume_skills=[asdict(item) for item in resume_evidence],
        job_required_skills=job_required,
        job_optional_skills=job_optional,
        matched_required_skills=matched_required,
        matched_optional_skills=matched_optional,
        missing_required_skills=missing_required,
        missing_optional_skills=missing_optional,
        required_coverage_pct=round(req_cov, 2),
        overall_coverage_pct=round(overall_cov, 2),
        transparency_notes=notes,
    )
