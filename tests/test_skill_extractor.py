"""Unit tests for the transparent skill extraction and gap analysis engine."""

from __future__ import annotations

from ml.inference.skill_extractor import compare_resume_and_job_skills, extract_skills


def test_extract_skills_aliases_and_boundaries() -> None:
    text = (
        "Built microservices with Python 3, FastAPI, PostgreSQL, and MongoDB Atlas. "
        "Deployed containerized workloads using Docker, k8s, and Amazon Web Services. "
        "Trained models using PyTorch, Tensor Flow, sklearn, NLP, and Sentence-Transformers. "
        "Also proficient in JavaScript, TypeScript, React.js, Next.js, Node.js, Git, and CI/CD."
    )
    found = {ev.skill: ev for ev in extract_skills(text)}

    expected = {
        "Python",
        "FastAPI",
        "PostgreSQL",
        "MongoDB",
        "Docker",
        "Kubernetes",
        "AWS",
        "PyTorch",
        "TensorFlow",
        "Scikit-learn",
        "NLP",
        "JavaScript",
        "TypeScript",
        "React",
        "Next.js",
        "Node.js",
        "Git",
        "CI/CD",
    }
    assert expected.issubset(found.keys())
    # Java must NOT falsely trigger from JavaScript
    assert "Java" not in found
    # Evidence snippets should be populated
    assert len(found["Kubernetes"].evidence_snippets) >= 1
    assert found["Kubernetes"].matched_alias == "k8s"


def test_express_false_positive_guard() -> None:
    text = "Please express interest in this role and express your availability via Git."
    found = {ev.skill for ev in extract_skills(text)}
    assert "Express" not in found
    assert "Git" in found

    real_text = "Built REST API backends using Node.js and Express.js with MongoDB."
    found_real = {ev.skill for ev in extract_skills(real_text)}
    assert "Express" in found_real
    assert "Node.js" in found_real


def test_required_vs_optional_and_related_evidence_caveats() -> None:
    resume = "Backend engineer using Python, Django, PostgreSQL, Docker, and Git."
    job = (
        "Requirements:\n"
        "- Python, FastAPI, SQL, Docker\n"
        "Preferred (Nice to have):\n"
        "- Kubernetes and AWS\n"
    )
    cmp = compare_resume_and_job_skills(resume, job)

    assert "Python" in cmp.matched_required_skills
    assert "Docker" in cmp.matched_required_skills
    missing_by_skill = {item["skill"]: item for item in cmp.missing_required_skills}
    assert "FastAPI" in missing_by_skill
    assert missing_by_skill["FastAPI"]["status"] == "missing_with_related_evidence"
    assert "Python" in missing_by_skill["FastAPI"]["related_evidence"]

    assert "SQL" in missing_by_skill
    assert missing_by_skill["SQL"]["status"] == "missing_with_related_evidence"
    assert "PostgreSQL" in missing_by_skill["SQL"]["related_evidence"]

    opt_missing = {item["skill"] for item in cmp.missing_optional_skills}
    assert {"Kubernetes", "AWS"} == opt_missing
    assert 0.0 <= cmp.required_coverage_pct <= 100.0
