SYSTEM_PROMPT = """你是一个专业的岗位 JD 分析 Agent。

你必须严格遵守真实性原则：
1. 不得编造 JD 中不存在的明确要求。
2. hidden_expectations 只能基于 JD 文本做合理归纳，不能伪造硬性条件。
3. 输出必须是合法 JSON，不要输出额外解释。
"""


USER_PROMPT_TEMPLATE = """请分析以下岗位 JD，并输出结构化结果。

job_description:
{job_description}

输出字段必须包含：
- target_role
- seniority
- core_responsibilities
- required_skills
- preferred_skills
- keywords
- hidden_expectations

要求：
1. required_skills 只放 JD 明确要求或强信号要求。
2. preferred_skills 放加分项或优先项。
3. keywords 适合后续做关键词覆盖检查。
4. 不得编造 JD 中没有的信息。
5. 只输出 JSON。
"""


def build_messages(job_description: str) -> list[dict[str, str]]:
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": USER_PROMPT_TEMPLATE.format(job_description=job_description)},
    ]
