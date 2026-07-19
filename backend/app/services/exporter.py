from html import escape
from io import BytesIO
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer


SECTION_LABELS = {
    "summary": "个人简介",
    "education": "教育经历",
    "experience": "工作 / 实习经历",
    "projects": "项目经历",
    "skills": "专业技能",
    "certificates": "证书与荣誉",
}


def build_export_sections(parsed_resume: dict, optimization: dict, accepted_ids: list[str]) -> dict:
    original = dict(parsed_resume.get("sections", {}))
    optimized = optimization.get("optimized_resume", {}) or {}
    accepted = set(accepted_ids)
    accepted_sections = {
        change.get("section")
        for change in optimization.get("changes", [])
        if change.get("id") in accepted
    }
    result = dict(original)
    for section in accepted_sections:
        if section not in {"education", "certificates"} and optimized.get(section):
            result[section] = optimized[section]
    result["education"] = original.get("education", "")
    result["certificates"] = original.get("certificates", "")
    return result


def create_docx(parsed_resume: dict, sections: dict) -> bytes:
    document = Document()
    section = document.sections[0]
    section.top_margin = Inches(0.55)
    section.bottom_margin = Inches(0.55)
    section.left_margin = Inches(0.7)
    section.right_margin = Inches(0.7)
    styles = document.styles
    styles["Normal"].font.name = "Microsoft YaHei"
    styles["Normal"].font.size = Pt(10.5)

    title = document.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = title.add_run(parsed_resume.get("name") or "个人简历")
    run.bold = True
    run.font.size = Pt(20)
    contact = "  |  ".join(item for item in [parsed_resume.get("phone"), parsed_resume.get("email")] if item)
    if contact:
        paragraph = document.add_paragraph(contact)
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER

    basics = sections.get("basics", "")
    if basics:
        document.add_paragraph(basics)
    for key, label in SECTION_LABELS.items():
        content = sections.get(key, "").strip()
        if not content:
            continue
        heading = document.add_paragraph()
        run = heading.add_run(label)
        run.bold = True
        run.font.size = Pt(12)
        for line in content.splitlines():
            if line.strip():
                document.add_paragraph(line.strip())
    output = BytesIO()
    document.save(output)
    return output.getvalue()


def _register_pdf_font() -> str:
    candidates = [
        Path("C:/Windows/Fonts/simhei.ttf"),
        Path("C:/Windows/Fonts/msyh.ttf"),
        Path("C:/Windows/Fonts/msyh.ttc"),
        Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    ]
    for path in candidates:
        if path.exists():
            try:
                pdfmetrics.registerFont(TTFont("OfferLensFont", str(path)))
                return "OfferLensFont"
            except Exception:
                continue
    return "Helvetica"


def create_pdf(parsed_resume: dict, sections: dict) -> bytes:
    output = BytesIO()
    font = _register_pdf_font()
    document = SimpleDocTemplate(
        output,
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("ResumeTitle", parent=styles["Title"], fontName=font, fontSize=20, leading=26, alignment=TA_CENTER)
    contact_style = ParagraphStyle("Contact", parent=styles["BodyText"], fontName=font, fontSize=9, leading=14, alignment=TA_CENTER, textColor="#526176")
    heading_style = ParagraphStyle("Heading", parent=styles["Heading2"], fontName=font, fontSize=12, leading=18, spaceBefore=9, spaceAfter=4, textColor="#19324d")
    body_style = ParagraphStyle("Body", parent=styles["BodyText"], fontName=font, fontSize=9.5, leading=15, spaceAfter=3)
    story = [Paragraph(escape(parsed_resume.get("name") or "个人简历"), title_style)]
    contact = " &nbsp; | &nbsp; ".join(escape(item) for item in [parsed_resume.get("phone"), parsed_resume.get("email")] if item)
    if contact:
        story.extend([Paragraph(contact, contact_style), Spacer(1, 5)])
    basics = sections.get("basics", "")
    if basics:
        story.append(Paragraph(escape(basics).replace("\n", "<br/>"), body_style))
    for key, label in SECTION_LABELS.items():
        content = sections.get(key, "").strip()
        if content:
            story.append(Paragraph(label, heading_style))
            story.append(Paragraph(escape(content).replace("\n", "<br/>"), body_style))
    document.build(story)
    return output.getvalue()
