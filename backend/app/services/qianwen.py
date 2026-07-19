import json
import re

from openai import AsyncOpenAI

from ..config import settings
from .rule_engine import evaluate_with_rules


SYSTEM_PROMPT = """你是严谨的中文简历评估顾问。根据简历和岗位JD输出JSON，不要输出Markdown。
规则：
1. 不得修改或虚构教育经历、证书、公司、岗位和时间。
2. 不得直接编造不存在的项目、技能、指标。缺少证据的增强项 requires_confirmation 必须为 true。
3. 可以重排内容、强化表达、突出已有经历与JD的关联。
4. score 为0到100整数。breakdown必须包含skills、experience、evidence、ats四项。
5. optimized_resume按 basics、summary、education、experience、projects、skills、certificates 返回文本。
6. changes中的original必须来自原简历，section不可为education或certificates。
JSON结构：
{
  "evaluation": {"score": 0, "summary": "", "breakdown": [{"key":"skills","label":"技能匹配","score":0,"weight":45}], "matched_skills":[], "missing_skills":[], "strengths":[], "risks":[], "jd_keywords":[], "interview_focus":[]},
  "optimization": {"headline":"", "optimized_resume": {"basics":"","summary":"","education":"","experience":"","projects":"","skills":"","certificates":""}, "changes":[{"id":"change-1","section":"projects","original":"","optimized":"","reason":"","requires_confirmation":false,"fact_basis":""}], "guardrails":[]}
}"""


def _extract_json(content: str) -> dict:
    content = content.strip()
    if content.startswith("```"):
        content = re.sub(r"^```(?:json)?\s*|\s*```$", "", content)
    return json.loads(content)


def _enforce_guardrails(result: dict, parsed_resume: dict) -> dict:
    optimization = result.setdefault("optimization", {})
    optimized = optimization.setdefault("optimized_resume", {})
    source_sections = parsed_resume.get("sections", {})
    for protected in ("education", "certificates"):
        optimized[protected] = source_sections.get(protected, "")
    changes = optimization.get("changes", [])
    optimization["changes"] = [
        change for change in changes if change.get("section") not in {"education", "certificates"}
    ]
    for index, change in enumerate(optimization["changes"]):
        change.setdefault("id", f"change-{index + 1}")
        change.setdefault("requires_confirmation", False)
    score = int(result.get("evaluation", {}).get("score", 0))
    result["evaluation"]["score"] = max(0, min(100, score))
    return result


async def analyze_resume(resume_text: str, parsed_resume: dict, jd_text: str, job_title: str, company: str):
    if not settings.qianwen_api_key:
        evaluation, optimization = evaluate_with_rules(resume_text, jd_text)
        return evaluation, optimization, "rule-engine"

    client = AsyncOpenAI(api_key=settings.qianwen_api_key, base_url=settings.qianwen_base_url)
    user_prompt = f"""目标岗位：{job_title}
公司：{company or '未填写'}

岗位JD：
{jd_text[:20000]}

简历结构化信息：
{json.dumps(parsed_resume, ensure_ascii=False)}

简历原文：
{resume_text[:24000]}"""
    response = await client.chat.completions.create(
        model=settings.qianwen_model,
        temperature=0.2,
        response_format={"type": "json_object"},
        messages=[{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user_prompt}],
    )
    result = _enforce_guardrails(_extract_json(response.choices[0].message.content or "{}"), parsed_resume)
    return result["evaluation"], result["optimization"], settings.qianwen_model
