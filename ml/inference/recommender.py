"""Evidence-based resume-job sentence alignment and improvement recommendations."""

from __future__ import annotations

import re
from typing import Any

import numpy as np

from ml.inference.predictor import ResumeMatchPredictor
from ml.inference.skill_extractor import SkillComparisonResult

_SENTENCE_SPLIT_RE = re.compile(r"(?:\n+|(?<=[.!?])\s+)")


def split_meaningful_segments(text: str, min_chars: int = 25, max_segments: int = 40) -> list[str]:
    """Split text into meaningful lines/clauses for fine-grained semantic evidence."""
    if not text or not text.strip():
        return []
    raw_parts = _SENTENCE_SPLIT_RE.split(text.strip())
    segments: list[str] = []
    seen: set[str] = set()
    for part in raw_parts:
        clean = re.sub(r"^\s*[-*•]\s*", "", part).strip()
        if len(clean) < min_chars:
            continue
        key = clean.lower()
        if key in seen:
            continue
        seen.add(key)
        segments.append(clean[:450])
        if len(segments) >= max_segments:
            break
    return segments


def build_explainable_analysis(
    predictor: ResumeMatchPredictor,
    resume_text: str,
    job_text: str,
    skill_comparison: SkillComparisonResult,
    top_evidence: int = 5,
) -> dict[str, Any]:
    """Produce semantic evidence matches, job requirement breakdown, and suggestions."""
    resume_segments = split_meaningful_segments(resume_text)
    job_segments = split_meaningful_segments(job_text)

    resume_evidence_items: list[dict[str, Any]] = []
    requirement_breakdown: list[dict[str, Any]] = []

    if resume_segments and job_segments:
        res_embs, _ = predictor.encode_texts(resume_segments, batch_size=32)
        job_embs, _ = predictor.encode_texts(job_segments, batch_size=32)
        # Matrix shape: (num_job_segments, num_resume_segments)
        sim_matrix = job_embs @ res_embs.T

        # Requirement breakdown: for each job segment, find strongest supporting resume segment
        for j_idx, j_seg in enumerate(job_segments):
            best_r_idx = int(np.argmax(sim_matrix[j_idx]))
            best_score = float(max(0.0, min(1.0, sim_matrix[j_idx, best_r_idx])))
            status = "strong_match" if best_score >= 0.55 else ("partial_match" if best_score >= 0.35 else "weak_or_missing")
            requirement_breakdown.append(
                {
                    "requirement": j_seg,
                    "best_resume_evidence": resume_segments[best_r_idx],
                    "semantic_alignment_pct": round(best_score * 100.0, 2),
                    "alignment_status": status,
                }
            )

        # Resume evidence: top resume segments ranked by max alignment with any job segment
        res_max_scores = np.max(sim_matrix, axis=0)
        res_best_j = np.argmax(sim_matrix, axis=0)
        ranked_r_indices = np.argsort(-res_max_scores)[:top_evidence]
        for r_idx in ranked_r_indices:
            score = float(max(0.0, min(1.0, res_max_scores[r_idx])))
            j_idx = int(res_best_j[r_idx])
            resume_evidence_items.append(
                {
                    "resume_excerpt": resume_segments[int(r_idx)],
                    "matched_job_requirement": job_segments[j_idx],
                    "semantic_alignment_pct": round(score * 100.0, 2),
                }
            )

    suggestions: list[dict[str, str]] = []

    # 1. Missing required skills with & without related evidence
    missing_req = skill_comparison.missing_required_skills
    direct_missing = [m for m in missing_req if m["status"] == "missing"]
    related_missing = [m for m in missing_req if m["status"] == "missing_with_related_evidence"]

    if direct_missing:
        top_missing = ", ".join(m["skill"] for m in direct_missing[:5])
        suggestions.append(
            {
                "priority": "high",
                "category": "required_skill_coverage",
                "title": f"Address unrepresented required skills ({len(direct_missing)})",
                "detail": (
                    f"Required terms not found verbatim in your resume: {top_missing}. "
                    "If you have hands-on experience with these technologies, add concrete project bullet points "
                    "showing where and how you used them (metrics, scale, outcomes)."
                ),
            }
        )

    if related_missing:
        rel_notes = "; ".join(
            f"{m['skill']} (resume shows {', '.join(m['related_evidence'])})"
            for m in related_missing[:4]
        )
        suggestions.append(
            {
                "priority": "medium",
                "category": "terminology_alignment",
                "title": "Clarify transferable / adjacent experience explicitly",
                "detail": (
                    f"Adjacent tools detected for: {rel_notes}. "
                    "If you used the specific target tool alongside those related technologies, explicitly naming it "
                    "improves clarity for both semantic search and human reviewers."
                ),
            }
        )

    # 2. Weakly aligned job requirements from semantic breakdown
    weak_reqs = [r for r in requirement_breakdown if r["alignment_status"] == "weak_or_missing"]
    if weak_reqs:
        sample_req = weak_reqs[0]["requirement"]
        suggestions.append(
            {
                "priority": "medium",
                "category": "evidence_alignment",
                "title": f"Strengthen evidence for {len(weak_reqs)} weakly matched job requirement(s)",
                "detail": (
                    f"For example, the requirement \"{sample_req[:160]}\" had low semantic alignment "
                    f"({weak_reqs[0]['semantic_alignment_pct']}%). Highlight relevant accomplishments or clarify "
                    "scope/ownership if you have matching background."
                ),
            }
        )

    # 3. Missing optional / bonus skills
    if skill_comparison.missing_optional_skills:
        opt_list = ", ".join(m["skill"] for m in skill_comparison.missing_optional_skills[:4])
        suggestions.append(
            {
                "priority": "low",
                "category": "optional_skills",
                "title": "Optional / preferred skills to emphasize if applicable",
                "detail": (
                    f"Preferred items not detected: {opt_list}. Mentioning real familiarity here can differentiate "
                    "your profile if you already worked with them."
                ),
            }
        )

    # 4. If strong overall match, suggest quantitative impact framing
    if not suggestions:
        suggestions.append(
            {
                "priority": "low",
                "category": "impact_framing",
                "title": "Core technical alignment is strong — emphasize measurable outcomes",
                "detail": (
                    "Detected skills and requirement segments align well. Consider ensuring top bullet points "
                    "include concrete metrics (latency, throughput, reliability, delivery impact)."
                ),
            }
        )

    return {
        "resume_evidence": resume_evidence_items,
        "requirement_breakdown": requirement_breakdown[:12],
        "suggestions": suggestions,
        "interpretation_disclaimer": (
            "Semantic similarity measures textual and conceptual overlap between resume and job description "
            "embeddings. It is NOT a hiring probability, guarantee of ATS shortlisting, or assessment of human potential."
        ),
    }
