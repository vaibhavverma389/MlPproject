"""Generate downloadable PDF resume-job analysis reports using ReportLab."""

from __future__ import annotations

import io
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def _escape(text: Any) -> str:
    s = str(text or "")
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def generate_analysis_pdf(analysis: dict[str, Any]) -> bytes:
    """Build a structured PDF analysis report from a stored analysis record."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        leftMargin=0.65 * inch,
        rightMargin=0.65 * inch,
        topMargin=0.6 * inch,
        bottomMargin=0.6 * inch,
        title="HireMatch AI Analysis Report",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "HireMatchTitle",
        parent=styles["Heading1"],
        fontSize=18,
        textColor=colors.HexColor("#1e293b"),
        spaceAfter=6,
    )
    h2_style = ParagraphStyle(
        "HireMatchH2",
        parent=styles["Heading2"],
        fontSize=12.5,
        textColor=colors.HexColor("#312e81"),
        spaceBefore=12,
        spaceAfter=4,
    )
    body_style = ParagraphStyle(
        "HireMatchBody",
        parent=styles["Normal"],
        fontSize=9.5,
        leading=13.5,
        textColor=colors.HexColor("#334155"),
    )
    disclaimer_style = ParagraphStyle(
        "HireMatchDisclaimer",
        parent=styles["Normal"],
        fontSize=8.5,
        leading=12,
        textColor=colors.HexColor("#475569"),
        backColor=colors.HexColor("#f1f5f9"),
        borderPadding=6,
    )

    story: list[Any] = []
    story.append(Paragraph("HireMatch AI — Semantic Resume & Job Match Report", title_style))
    story.append(
        Paragraph(
            f"Resume: <b>{_escape(analysis.get('resume_filename', 'N/A'))}</b> &nbsp;|&nbsp; "
            f"Target Role: <b>{_escape(analysis.get('job_title', 'Custom Job Description'))}</b>",
            body_style,
        )
    )
    story.append(
        Paragraph(
            f"Model: <b>{_escape(analysis.get('model_version', 'N/A'))}</b> ({_escape(analysis.get('model_stage', ''))}) "
            f"&nbsp;|&nbsp; Generated: {_escape(analysis.get('created_at', ''))}",
            body_style,
        )
    )
    story.append(Spacer(1, 10))

    # Summary Metrics Table
    summary_data = [
        ["Metric", "Value", "Interpretation"],
        [
            "Semantic Similarity",
            f"{analysis.get('similarity_percentage', 0):.2f}%",
            "Embedding cosine similarity (NOT hiring probability)",
        ],
        [
            "Required Skill Coverage",
            f"{analysis.get('required_skill_coverage_pct', 0):.2f}%",
            f"{len(analysis.get('matched_required_skills', []))} matched / "
            f"{len(analysis.get('matched_required_skills', [])) + len(analysis.get('missing_required_skills', []))} detected required",
        ],
        [
            "Overall Skill Coverage",
            f"{analysis.get('overall_skill_coverage_pct', 0):.2f}%",
            "Includes both required and optional/preferred catalog skills",
        ],
        [
            "Inference Latency",
            f"{analysis.get('latency_ms', 0):.2f} ms",
            "Server embedding & scoring runtime",
        ],
    ]
    tbl = Table(summary_data, colWidths=[1.75 * inch, 1.15 * inch, 4.2 * inch])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#312e81")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(tbl)
    story.append(Spacer(1, 8))

    disclaimer = analysis.get(
        "interpretation_disclaimer",
        "Semantic similarity reflects embedding alignment, not guaranteed ATS outcomes or hiring probability.",
    )
    story.append(Paragraph(f"<b>Methodology Notice:</b> {_escape(disclaimer)}", disclaimer_style))

    # Matched & Missing Skills
    story.append(Paragraph("Skill Alignment Breakdown", h2_style))
    matched_req = ", ".join(analysis.get("matched_required_skills", [])) or "None matched"
    matched_opt = ", ".join(analysis.get("matched_optional_skills", [])) or "None matched"
    story.append(Paragraph(f"<b>Matched Required Skills:</b> {_escape(matched_req)}", body_style))
    story.append(Paragraph(f"<b>Matched Optional Skills:</b> {_escape(matched_opt)}", body_style))

    missing_req = analysis.get("missing_required_skills", [])
    if missing_req:
        story.append(Spacer(1, 4))
        story.append(Paragraph("<b>Missing Required Keywords (with context/uncertainty):</b>", body_style))
        for item in missing_req[:12]:
            sk = _escape(item.get("skill"))
            rel = ", ".join(item.get("related_evidence", []))
            rel_txt = f" [Related found: {_escape(rel)}]" if rel else ""
            note = _escape(item.get("uncertainty_note", ""))
            story.append(Paragraph(f"&bull; <b>{sk}</b>{rel_txt} — {note}", body_style))

    # Evidence
    evidence = analysis.get("resume_evidence", [])
    if evidence:
        story.append(Paragraph("Top Relevant Resume Evidence", h2_style))
        for ev in evidence[:5]:
            pct = ev.get("semantic_alignment_pct", 0)
            excerpt = _escape(ev.get("resume_excerpt", ""))
            story.append(Paragraph(f"&bull; [{pct:.1f}% match] {excerpt}", body_style))

    # Suggestions
    suggestions = analysis.get("suggestions", [])
    if suggestions:
        story.append(Paragraph("Evidence-Based Improvement Suggestions", h2_style))
        for sug in suggestions[:6]:
            story.append(
                Paragraph(
                    f"&bull; <b>[{_escape(sug.get('priority', 'medium')).upper()}] {_escape(sug.get('title', ''))}:</b> "
                    f"{_escape(sug.get('detail', ''))}",
                    body_style,
                )
            )

    doc.build(story)
    return buffer.getvalue()
