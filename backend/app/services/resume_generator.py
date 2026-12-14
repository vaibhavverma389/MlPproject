"""ATS-friendly single-column A4 PDF (ReportLab) and DOCX (python-docx) resume generators."""

from __future__ import annotations

import io
from typing import Any
from urllib.parse import urlparse

import docx
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Mm, Pt, RGBColor
import pymupdf
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import HRFlowable, KeepTogether, Paragraph, SimpleDocTemplate, Spacer

from backend.app.schemas.application_studio import (
    PagePreference,
    ResumeSectionKey,
    ResumeTemplateId,
    TailoredResumeContent,
)
from backend.app.services.truthfulness import DEFAULT_SECTION_ORDER


def _xml_escape(value: Any) -> str:
    s = str(value or "")
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def _safe_href(url: str, *, is_email: bool = False) -> str | None:
    raw = (url or "").strip()
    if not raw:
        return None
    if is_email:
        if "@" in raw and " " not in raw:
            return f"mailto:{raw}"
        return None
    if raw.lower().startswith("www."):
        raw = "https://" + raw
    parsed = urlparse(raw)
    if parsed.scheme.lower() in {"http", "https"} and parsed.netloc:
        return raw
    return None


def _link_markup(label: str, url: str, link_color: str, *, is_email: bool = False) -> str:
    href = _safe_href(url, is_email=is_email)
    safe_label = _xml_escape(label)
    if not href:
        return safe_label
    return f'<a href="{_xml_escape(href)}" color="{link_color}"><u>{safe_label}</u></a>'


def _build_pdf_pass(
    content: TailoredResumeContent,
    *,
    template_id: ResumeTemplateId,
    section_order: list[ResumeSectionKey],
    compact: bool,
    max_bullets: int,
) -> bytes:
    buffer = io.BytesIO()
    margin_lr = (0.42 if compact else 0.52) * inch
    margin_tb = (0.38 if compact else 0.48) * inch

    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=margin_lr,
        rightMargin=margin_lr,
        topMargin=margin_tb,
        bottomMargin=margin_tb,
        title=f"{content.full_name} Resume",
        author=content.full_name,
    )

    if template_id == "classic_ats":
        font_regular, font_bold = "Times-Roman", "Times-Bold"
        primary_hex, heading_hex, link_hex = "#111827", "#111827", "#1d4ed8"
        header_align = TA_CENTER
        rule_color = colors.HexColor("#374151")
    elif template_id == "modern_professional":
        font_regular, font_bold = "Helvetica", "Helvetica-Bold"
        primary_hex, heading_hex, link_hex = "#0f172a", "#1e3a8a", "#1d4ed8"
        header_align = TA_LEFT
        rule_color = colors.HexColor("#1e3a8a")
    else:  # minimal_technical
        font_regular, font_bold = "Helvetica", "Helvetica-Bold"
        primary_hex, heading_hex, link_hex = "#111827", "#0f172a", "#0369a1"
        header_align = TA_LEFT
        rule_color = colors.HexColor("#cbd5e1")

    base_size = 8.7 if compact else 9.5
    base_lead = 11.0 if compact else 12.6
    sec_space_before = 6 if compact else 9
    sec_space_after = 2 if compact else 4

    name_style = ParagraphStyle(
        "ResumeName",
        fontName=font_bold,
        fontSize=15.5 if compact else 17.5,
        leading=19 if compact else 21,
        textColor=colors.HexColor(primary_hex),
        alignment=header_align,
        spaceAfter=2,
    )
    contact_style = ParagraphStyle(
        "ResumeContact",
        fontName=font_regular,
        fontSize=8.4 if compact else 9.0,
        leading=11.0 if compact else 12.0,
        textColor=colors.HexColor("#334155"),
        alignment=header_align,
        spaceAfter=4 if compact else 6,
    )
    section_style = ParagraphStyle(
        "ResumeSection",
        fontName=font_bold,
        fontSize=9.8 if compact else 10.6,
        leading=12.5 if compact else 13.5,
        textColor=colors.HexColor(heading_hex),
        spaceBefore=sec_space_before,
        spaceAfter=sec_space_after,
    )
    item_title_style = ParagraphStyle(
        "ItemTitle",
        fontName=font_bold,
        fontSize=base_size + 0.3,
        leading=base_lead,
        textColor=colors.HexColor(primary_hex),
        spaceAfter=1,
    )
    meta_style = ParagraphStyle(
        "ItemMeta",
        fontName=font_regular,
        fontSize=base_size - 0.3,
        leading=base_lead - 0.5,
        textColor=colors.HexColor("#475569"),
        spaceAfter=2,
    )
    body_style = ParagraphStyle(
        "ResumeBody",
        fontName=font_regular,
        fontSize=base_size,
        leading=base_lead,
        textColor=colors.HexColor("#1f2937"),
        spaceAfter=2,
    )
    bullet_style = ParagraphStyle(
        "ResumeBullet",
        fontName=font_regular,
        fontSize=base_size,
        leading=base_lead,
        leftIndent=11,
        firstLineIndent=-8,
        textColor=colors.HexColor("#1f2937"),
        spaceAfter=1.2 if compact else 2.0,
    )

    story: list[Any] = []

    # 1. Name & Contact Header (single-column, clickable hyperlinks, no icons/photos)
    story.append(Paragraph(_xml_escape(content.full_name or "Candidate"), name_style))
    contact_parts: list[str] = []
    if content.location:
        contact_parts.append(_xml_escape(content.location))
    if content.mobile_number:
        contact_parts.append(_xml_escape(content.mobile_number))
    if content.email:
        contact_parts.append(_link_markup(content.email, content.email, link_hex, is_email=True))
    if content.linkedin_url:
        contact_parts.append(_link_markup("LinkedIn", content.linkedin_url, link_hex))
    if content.github_url:
        contact_parts.append(_link_markup("GitHub", content.github_url, link_hex))
    if content.portfolio_url:
        contact_parts.append(_link_markup("Portfolio", content.portfolio_url, link_hex))
    for cp in content.coding_profiles[:2]:
        if cp.url:
            contact_parts.append(_link_markup(cp.platform or "Profile", cp.url, link_hex))

    if contact_parts:
        story.append(Paragraph(" &nbsp;|&nbsp; ".join(contact_parts), contact_style))
    story.append(HRFlowable(width="100%", thickness=0.9, color=rule_color, spaceBefore=0, spaceAfter=4 if compact else 6))

    def _add_section_header(title: str) -> None:
        heading_txt = title.upper() if template_id == "classic_ats" else title
        story.append(Paragraph(_xml_escape(heading_txt), section_style))
        story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#cbd5e1"), spaceBefore=0, spaceAfter=3))

    def _render_summary() -> None:
        if not content.professional_summary.strip():
            return
        _add_section_header("Professional Summary")
        story.append(Paragraph(_xml_escape(content.professional_summary), body_style))

    def _render_skills() -> None:
        if not content.technical_skills:
            return
        _add_section_header("Technical Skills")
        for cat, items in content.technical_skills.items():
            if items:
                story.append(
                    Paragraph(
                        f"<b>{_xml_escape(cat)}:</b> {_xml_escape(', '.join(items))}",
                        body_style,
                    )
                )

    def _render_experience() -> None:
        all_exp = [*content.experience, *content.internships]
        if not all_exp:
            return
        _add_section_header("Relevant Experience")
        for exp in all_exp:
            date_str = " – ".join(p for p in [exp.start_date, exp.end_date or ("Present" if exp.is_current else "")] if p)
            loc_or_type = " · ".join(p for p in [exp.location, exp.employment_type] if p)
            header_line = f"{_xml_escape(exp.role)}"
            if exp.company:
                header_line += f" — {_xml_escape(exp.company)}"
            if date_str:
                header_line += f" &nbsp;({ _xml_escape(date_str) })"
            block: list[Any] = [Paragraph(header_line, item_title_style)]
            if loc_or_type:
                block.append(Paragraph(_xml_escape(loc_or_type), meta_style))
            bullets = exp.bullets[:max_bullets] if exp.bullets else ([exp.description] if exp.description else [])
            for b in bullets:
                block.append(Paragraph(f"&bull;&nbsp; {_xml_escape(b)}", bullet_style))
            block.append(Spacer(1, 2 if compact else 4))
            story.append(KeepTogether(block))

    def _render_projects() -> None:
        if not content.selected_projects:
            return
        _add_section_header("Selected Projects")
        for proj in content.selected_projects:
            links: list[str] = []
            if proj.live_url:
                links.append(_link_markup("Live Demo", proj.live_url, link_hex))
            if proj.github_url:
                links.append(_link_markup("GitHub", proj.github_url, link_hex))
            title_parts = [f"<b>{_xml_escape(proj.title)}</b>"]
            if proj.technologies:
                title_parts.append(f"<font color='#475569'>({_xml_escape(', '.join(proj.technologies[:8]))})</font>")
            if links:
                title_parts.append(" | ".join(links))
            block: list[Any] = [Paragraph(" &nbsp; ".join(title_parts), item_title_style)]
            bullets = proj.bullets[:max_bullets] if proj.bullets else ([proj.description] if proj.description else [])
            for b in bullets:
                block.append(Paragraph(f"&bull;&nbsp; {_xml_escape(b)}", bullet_style))
            block.append(Spacer(1, 2 if compact else 4))
            story.append(KeepTogether(block))

    def _render_education() -> None:
        if not content.education:
            return
        _add_section_header("Education")
        for edu in content.education:
            deg = " in ".join(p for p in [edu.degree, edu.field_of_study] if p) or edu.institution
            date_str = " – ".join(p for p in [edu.start_date, edu.end_date] if p)
            line = f"<b>{_xml_escape(deg)}</b>"
            if edu.institution and edu.institution != deg:
                line += f" — {_xml_escape(edu.institution)}"
            if date_str:
                line += f" ({_xml_escape(date_str)})"
            if edu.grade_or_gpa:
                line += f" · {_xml_escape(edu.grade_or_gpa)}"
            story.append(Paragraph(line, body_style))

    def _render_achievements_certs() -> None:
        if not content.certifications and not content.achievements:
            return
        _add_section_header("Achievements & Certifications")
        for cert in content.certifications:
            txt = cert.name
            if cert.issuer:
                txt += f" — {cert.issuer}"
            if cert.issue_date:
                txt += f" ({cert.issue_date})"
            if cert.credential_url:
                link = _link_markup("Credential", cert.credential_url, link_hex)
                story.append(Paragraph(f"&bull;&nbsp; {_xml_escape(txt)} [{link}]", bullet_style))
            else:
                story.append(Paragraph(f"&bull;&nbsp; {_xml_escape(txt)}", bullet_style))
        for ach in content.achievements:
            txt = ach.title if not ach.description or ach.description == ach.title else f"{ach.title}: {ach.description}"
            story.append(Paragraph(f"&bull;&nbsp; {_xml_escape(txt)}", bullet_style))

    dispatch = {
        "professional_summary": _render_summary,
        "technical_skills": _render_skills,
        "experience": _render_experience,
        "selected_projects": _render_projects,
        "education": _render_education,
        "achievements_certifications": _render_achievements_certs,
    }

    order = section_order or DEFAULT_SECTION_ORDER
    for sec in order:
        fn = dispatch.get(sec)
        if fn:
            fn()

    doc.build(story)
    return buffer.getvalue()


def generate_ats_resume_pdf(
    content: TailoredResumeContent | dict[str, Any],
    *,
    template_id: ResumeTemplateId = "classic_ats",
    page_preference: PagePreference = "one_page",
    section_order: list[ResumeSectionKey] | None = None,
) -> bytes:
    """Render an ATS-friendly single-column A4 PDF resume using ReportLab."""
    model = content if isinstance(content, TailoredResumeContent) else TailoredResumeContent.model_validate(content)
    order = section_order or list(DEFAULT_SECTION_ORDER)

    pdf_bytes = _build_pdf_pass(
        model,
        template_id=template_id,
        section_order=order,
        compact=False,
        max_bullets=4,
    )
    if page_preference == "one_page":
        with pymupdf.open(stream=pdf_bytes, filetype="pdf") as parsed:
            if parsed.page_count > 1:
                compact_pdf = _build_pdf_pass(
                    model,
                    template_id=template_id,
                    section_order=order,
                    compact=True,
                    max_bullets=3,
                )
                return compact_pdf
    return pdf_bytes


def _add_docx_hyperlink(paragraph: Any, url: str, text: str, color_hex: str = "1D4ED8") -> None:
    """Insert a genuine clickable OpenXML hyperlink into a python-docx paragraph."""
    part = paragraph.part
    r_id = part.relate_to(url, docx.opc.constants.RELATIONSHIP_TYPE.HYPERLINK, is_external=True)
    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("r:id"), r_id)

    new_run = OxmlElement("w:r")
    rPr = OxmlElement("w:rPr")
    color = OxmlElement("w:color")
    color.set(qn("w:val"), color_hex)
    u = OxmlElement("w:u")
    u.set(qn("w:val"), "single")
    sz = OxmlElement("w:sz")
    sz.set(qn("w:val"), "19")  # 9.5pt
    rPr.append(color)
    rPr.append(u)
    rPr.append(sz)
    new_run.append(rPr)

    t = OxmlElement("w:t")
    t.text = text
    new_run.append(t)
    hyperlink.append(new_run)
    paragraph._p.append(hyperlink)


def _add_bottom_border(paragraph: Any, color_hex: str = "CBD5E1") -> None:
    pPr = paragraph._p.get_or_add_pPr()
    pBdr = parse_xml(f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="6" w:space="2" w:color="{color_hex}"/></w:pBdr>')
    pPr.append(pBdr)


def generate_ats_resume_docx(
    content: TailoredResumeContent | dict[str, Any],
    *,
    template_id: ResumeTemplateId = "classic_ats",
    section_order: list[ResumeSectionKey] | None = None,
) -> bytes:
    """Render an ATS-friendly single-column A4 DOCX resume using python-docx."""
    model = content if isinstance(content, TailoredResumeContent) else TailoredResumeContent.model_validate(content)
    order = section_order or list(DEFAULT_SECTION_ORDER)

    document = docx.Document()
    section = document.sections[0]
    section.page_width = Mm(210)
    section.page_height = Mm(297)
    section.left_margin = Inches(0.55)
    section.right_margin = Inches(0.55)
    section.top_margin = Inches(0.5)
    section.bottom_margin = Inches(0.5)

    font_name = "Times New Roman" if template_id == "classic_ats" else "Calibri"
    accent_rgb = RGBColor(0x1E, 0x3A, 0x8A) if template_id == "modern_professional" else RGBColor(0x11, 0x18, 0x27)
    link_hex = "1D4ED8" if template_id != "minimal_technical" else "0369A1"

    normal_style = document.styles["Normal"]
    normal_style.font.name = font_name
    normal_style.font.size = Pt(10)
    normal_style.font.color.rgb = RGBColor(0x1F, 0x29, 0x37)

    # Header
    name_p = document.add_paragraph()
    name_p.paragraph_format.space_after = Pt(2)
    if template_id == "classic_ats":
        name_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    name_run = name_p.add_run(model.full_name or "Candidate")
    name_run.bold = True
    name_run.font.size = Pt(17)
    name_run.font.name = font_name
    name_run.font.color.rgb = RGBColor(0x11, 0x18, 0x27)

    contact_p = document.add_paragraph()
    contact_p.paragraph_format.space_after = Pt(6)
    if template_id == "classic_ats":
        contact_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _add_bottom_border(contact_p, "374151" if template_id == "classic_ats" else "1E3A8A")

    contact_tokens: list[tuple[str, str | None]] = []
    if model.location:
        contact_tokens.append((model.location, None))
    if model.mobile_number:
        contact_tokens.append((model.mobile_number, None))
    if model.email:
        contact_tokens.append((model.email, _safe_href(model.email, is_email=True)))
    if model.linkedin_url:
        contact_tokens.append(("LinkedIn", _safe_href(model.linkedin_url)))
    if model.github_url:
        contact_tokens.append(("GitHub", _safe_href(model.github_url)))
    if model.portfolio_url:
        contact_tokens.append(("Portfolio", _safe_href(model.portfolio_url)))
    for cp in model.coding_profiles[:2]:
        if cp.url:
            contact_tokens.append((cp.platform or "Profile", _safe_href(cp.url)))

    for idx, (label, href) in enumerate(contact_tokens):
        if idx > 0:
            sep = contact_p.add_run("  |  ")
            sep.font.size = Pt(9.5)
        if href:
            _add_docx_hyperlink(contact_p, href, label, link_hex)
        else:
            r = contact_p.add_run(label)
            r.font.size = Pt(9.5)

    def _section_heading(title: str) -> None:
        hp = document.add_paragraph()
        hp.paragraph_format.space_before = Pt(8)
        hp.paragraph_format.space_after = Pt(3)
        hp.paragraph_format.keep_with_next = True
        hr = hp.add_run(title.upper() if template_id == "classic_ats" else title)
        hr.bold = True
        hr.font.size = Pt(11)
        hr.font.name = font_name
        hr.font.color.rgb = accent_rgb
        _add_bottom_border(hp, "CBD5E1")

    def _add_bullet(text: str) -> None:
        bp = document.add_paragraph(style="List Bullet")
        bp.paragraph_format.space_before = Pt(0)
        bp.paragraph_format.space_after = Pt(1.5)
        r = bp.add_run(text)
        r.font.size = Pt(9.5)
        r.font.name = font_name

    def _render_summary() -> None:
        if not model.professional_summary.strip():
            return
        _section_heading("Professional Summary")
        p = document.add_paragraph(model.professional_summary)
        p.paragraph_format.space_after = Pt(3)

    def _render_skills() -> None:
        if not model.technical_skills:
            return
        _section_heading("Technical Skills")
        for cat, items in model.technical_skills.items():
            if items:
                p = document.add_paragraph()
                p.paragraph_format.space_after = Pt(2)
                c_run = p.add_run(f"{cat}: ")
                c_run.bold = True
                c_run.font.size = Pt(9.5)
                v_run = p.add_run(", ".join(items))
                v_run.font.size = Pt(9.5)

    def _render_experience() -> None:
        all_exp = [*model.experience, *model.internships]
        if not all_exp:
            return
        _section_heading("Relevant Experience")
        for exp in all_exp:
            p = document.add_paragraph()
            p.paragraph_format.space_before = Pt(3)
            p.paragraph_format.space_after = Pt(1)
            p.paragraph_format.keep_with_next = True
            date_str = " – ".join(x for x in [exp.start_date, exp.end_date or ("Present" if exp.is_current else "")] if x)
            header = f"{exp.role}" + (f" — {exp.company}" if exp.company else "") + (f" ({date_str})" if date_str else "")
            r = p.add_run(header)
            r.bold = True
            r.font.size = Pt(10)
            bullets = exp.bullets or ([exp.description] if exp.description else [])
            for b in bullets:
                _add_bullet(b)

    def _render_projects() -> None:
        if not model.selected_projects:
            return
        _section_heading("Selected Projects")
        for proj in model.selected_projects:
            p = document.add_paragraph()
            p.paragraph_format.space_before = Pt(3)
            p.paragraph_format.space_after = Pt(1)
            p.paragraph_format.keep_with_next = True
            r = p.add_run(proj.title)
            r.bold = True
            r.font.size = Pt(10)
            if proj.technologies:
                tr = p.add_run(f" ({', '.join(proj.technologies[:8])})")
                tr.font.size = Pt(9)
                tr.font.color.rgb = RGBColor(0x47, 0x55, 0x69)
            live_href = _safe_href(proj.live_url)
            gh_href = _safe_href(proj.github_url)
            if live_href:
                p.add_run("  |  ")
                _add_docx_hyperlink(p, live_href, "Live Demo", link_hex)
            if gh_href:
                p.add_run("  |  ")
                _add_docx_hyperlink(p, gh_href, "GitHub", link_hex)
            bullets = proj.bullets or ([proj.description] if proj.description else [])
            for b in bullets:
                _add_bullet(b)

    def _render_education() -> None:
        if not model.education:
            return
        _section_heading("Education")
        for edu in model.education:
            p = document.add_paragraph()
            p.paragraph_format.space_after = Pt(2)
            deg = " in ".join(x for x in [edu.degree, edu.field_of_study] if x) or edu.institution
            r = p.add_run(deg)
            r.bold = True
            r.font.size = Pt(9.5)
            rest = []
            if edu.institution and edu.institution != deg:
                rest.append(f" — {edu.institution}")
            date_str = " – ".join(x for x in [edu.start_date, edu.end_date] if x)
            if date_str:
                rest.append(f" ({date_str})")
            if edu.grade_or_gpa:
                rest.append(f" · {edu.grade_or_gpa}")
            if rest:
                rr = p.add_run("".join(rest))
                rr.font.size = Pt(9.5)

    def _render_achievements_certs() -> None:
        if not model.certifications and not model.achievements:
            return
        _section_heading("Achievements & Certifications")
        for cert in model.certifications:
            txt = cert.name + (f" — {cert.issuer}" if cert.issuer else "") + (f" ({cert.issue_date})" if cert.issue_date else "")
            _add_bullet(txt)
        for ach in model.achievements:
            txt = ach.title if not ach.description or ach.description == ach.title else f"{ach.title}: {ach.description}"
            _add_bullet(txt)

    dispatch = {
        "professional_summary": _render_summary,
        "technical_skills": _render_skills,
        "experience": _render_experience,
        "selected_projects": _render_projects,
        "education": _render_education,
        "achievements_certifications": _render_achievements_certs,
    }
    for sec in order:
        fn = dispatch.get(sec)
        if fn:
            fn()

    buf = io.BytesIO()
    document.save(buf)
    return buf.getvalue()
