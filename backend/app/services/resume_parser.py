import re
from io import BytesIO
from pathlib import Path

import fitz
from docx import Document


SECTION_ALIASES = {
    "summary": ("个人简介", "自我评价", "个人优势", "summary", "profile"),
    "education": ("教育经历", "教育背景", "education"),
    "experience": ("工作经历", "实习经历", "实践经历", "experience", "employment"),
    "projects": ("项目经历", "项目经验", "projects", "project experience"),
    "skills": ("专业技能", "技能清单", "技能", "skills", "technical skills"),
    "certificates": ("证书", "荣誉奖项", "资格证书", "certificates", "awards"),
}


def extract_text(filename: str, content: bytes) -> str:
    suffix = Path(filename).suffix.lower()
    if suffix == ".pdf":
        document = fitz.open(stream=content, filetype="pdf")
        return "\n".join(page.get_text("text") for page in document)
    if suffix == ".docx":
        document = Document(BytesIO(content))
        blocks = [paragraph.text for paragraph in document.paragraphs]
        for table in document.tables:
            for row in table.rows:
                blocks.append(" | ".join(cell.text.strip() for cell in row.cells))
        return "\n".join(blocks)
    if suffix in {".txt", ".md"}:
        return content.decode("utf-8", errors="replace")
    raise ValueError("仅支持 PDF、DOCX、TXT 文件")


def normalize_text(text: str) -> str:
    text = text.replace("\u00a0", " ").replace("\r", "\n")
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.splitlines()]
    return "\n".join(line for line in lines if line)


def parse_resume(text: str) -> dict:
    text = normalize_text(text)
    lines = text.splitlines()
    sections: dict[str, list[str]] = {key: [] for key in SECTION_ALIASES}
    sections["basics"] = []
    current = "basics"
    for line in lines:
        normalized = re.sub(r"[：:|丨·•\s]", "", line).lower()
        matched = next(
            (
                key
                for key, aliases in SECTION_ALIASES.items()
                if any(normalized == re.sub(r"[：:|丨·•\s]", "", alias).lower() for alias in aliases)
            ),
            None,
        )
        if matched:
            current = matched
            continue
        sections[current].append(line)

    email_match = re.search(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", text)
    phone_match = re.search(r"(?<!\d)1[3-9]\d{9}(?!\d)", text)
    name = lines[0][:30] if lines else ""
    skill_text = "\n".join(sections["skills"])
    skills = [item.strip() for item in re.split(r"[,，、/|；;\n]", skill_text) if 1 < len(item.strip()) < 40]
    return {
        "name": name,
        "email": email_match.group(0) if email_match else "",
        "phone": phone_match.group(0) if phone_match else "",
        "sections": {key: "\n".join(value).strip() for key, value in sections.items()},
        "skills": skills[:50],
        "text_length": len(text),
    }


def parse_uploaded_resume(filename: str, content: bytes) -> tuple[str, dict]:
    text = normalize_text(extract_text(filename, content))
    if len(text) < 50:
        raise ValueError("未能从简历中提取足够文字，请检查文件是否为扫描件")
    return text, parse_resume(text)

