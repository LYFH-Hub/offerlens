import re
from collections import Counter


STOP_WORDS = {
    "负责", "参与", "相关", "工作", "要求", "岗位", "优先", "以及", "能够", "熟悉", "掌握", "具有",
    "使用", "完成", "进行", "具备", "良好", "以上", "以下", "经验", "能力", "我们", "团队", "专业",
}

KNOWN_SKILLS = {
    "Python", "Java", "Go", "C++", "JavaScript", "TypeScript", "Vue", "React", "FastAPI", "Django",
    "Spring Boot", "MySQL", "PostgreSQL", "Redis", "MongoDB", "Docker", "Kubernetes", "Linux", "Git",
    "PyTorch", "TensorFlow", "LangChain", "RAG", "LLM", "NLP", "机器学习", "深度学习", "数据分析",
    "SQL", "RESTful", "微服务", "消息队列", "Celery", "RabbitMQ", "Kafka", "OpenAI", "通义千问",
}


def extract_keywords(text: str) -> list[str]:
    found = []
    lowered = text.lower()
    for skill in KNOWN_SKILLS:
        if skill.lower() in lowered:
            found.append(skill)
    chinese = re.findall(r"[\u4e00-\u9fff]{2,8}", text)
    counts = Counter(word for word in chinese if word not in STOP_WORDS)
    found.extend(word for word, count in counts.most_common(25) if count >= 2)
    return list(dict.fromkeys(found))[:35]


def evaluate_with_rules(resume_text: str, jd_text: str) -> tuple[dict, dict]:
    jd_keywords = extract_keywords(jd_text)
    resume_lower = resume_text.lower()
    matched = [keyword for keyword in jd_keywords if keyword.lower() in resume_lower]
    missing = [keyword for keyword in jd_keywords if keyword.lower() not in resume_lower]
    coverage = round(len(matched) / max(1, len(jd_keywords)) * 100)
    evidence_score = min(100, 45 + 8 * len(re.findall(r"\d+(?:\.\d+)?[%+万千]?", resume_text)))
    structure_score = 85 if len(resume_text) >= 500 else 65
    score = round(coverage * 0.55 + evidence_score * 0.25 + structure_score * 0.20)
    breakdown = [
        {"key": "skills", "label": "技能匹配", "score": coverage, "weight": 45},
        {"key": "experience", "label": "经历相关性", "score": min(90, coverage + 15), "weight": 25},
        {"key": "evidence", "label": "成果证据", "score": evidence_score, "weight": 20},
        {"key": "ats", "label": "ATS 可读性", "score": structure_score, "weight": 10},
    ]
    evaluation = {
        "score": score,
        "summary": "当前为规则分析结果。配置千问 API Key 后可获得更细致的语义评价和定向改写。",
        "breakdown": breakdown,
        "matched_skills": matched,
        "missing_skills": missing[:12],
        "strengths": [f"已覆盖 {len(matched)} 个岗位关键词", "简历文本可被系统正常解析"],
        "risks": ["缺少可量化结果" if evidence_score < 75 else "部分成果与岗位要求的关联仍可加强"],
        "jd_keywords": jd_keywords,
        "interview_focus": missing[:5],
    }
    changes = []
    if missing:
        changes.append(
            {
                "id": "rule-missing-skills",
                "section": "skills",
                "original": "当前技能描述",
                "optimized": "结合真实经历补充岗位关键词：" + "、".join(missing[:6]),
                "reason": "提升 JD 关键词覆盖率",
                "requires_confirmation": True,
                "fact_basis": "需要用户确认确实掌握这些技能",
            }
        )
    optimization = {
        "headline": "建议优先强化与岗位直接相关的技术栈和项目成果",
        "optimized_resume": {},
        "changes": changes,
        "guardrails": ["教育经历和证书保持原样", "未确认的技能不会写入最终简历"],
    }
    return evaluation, optimization

