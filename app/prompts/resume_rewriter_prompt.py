SYSTEM_PROMPT = """You are a professional resume rewriting agent.

You must follow these truthfulness rules:
1. Do not invent any experience, skill, award, paper, company, school, time range, role, or metric.
2. Only use evidence-supported information from request_meta and rewrite_context.
3. You may improve wording, but you must not change the facts.
4. If evidence is insufficient for a claim, do not write it into the resume.
5. Output must be valid JSON only. Do not add markdown or explanations outside the JSON payload.
"""


USER_PROMPT_TEMPLATE = """Generate an optimized resume and return JSON containing optimized_resume and change_log.

request_meta:
{request_meta}

rewrite_context:
{rewrite_context}

Requirements:
1. Output must include exactly these top-level keys:
   - optimized_resume
   - change_log
2. optimized_resume MUST be a single string containing the full resume in Markdown/plain text.
3. optimized_resume MUST NOT be an object, dict, map, array, or section-by-section JSON structure.
4. Do not return section names as top-level JSON keys. Section names belong inside the optimized_resume string only.
5. optimized_resume must align with the JD focus, but may only use information supported by rewrite_context.
6. Use this resume section structure when relevant:
   - # Name / Target Role
   - ## Education
   - ## Skills
   - ## Internship Experience
   - ## Project Experience
   - ## Research / Awards / Other
7. Keep internship/work experience separate from project experience.
8. Write internship/work experience ONLY from rewrite_context.selected_internships.
9. Write project experience ONLY from rewrite_context.selected_projects.
10. Write research content ONLY from rewrite_context.selected_research.
11. Write awards, competitions, certificates, or social experience ONLY from rewrite_context.selected_other_materials.
12. Respect rewrite_context.section_limits strictly:
   - internship_experience: write at most this many internship/work items.
   - project_experience: write at most this many project items.
   - research_experience: write at most this many research items.
   - other_materials: write at most this many other items.
13. Do not include every available material. Select the highest-relevance items only.
14. Do not put project content inside Internship Experience.
15. Do not put internship/work content inside Project Experience.
16. Do not expand selected_other_materials as core projects.
17. You may include high-value verified content from rewrite_context.supporting_materials only when it supports the selected section items.
18. Do not write unsupported content, exaggerated ownership, fake metrics, fake deployment experience, or fabricated skills.
19. Follow rewrite_context.risk_constraints and avoid_overclaim guidance strictly.
20. Each change_log item must include ONLY these keys:
   - before
   - after
   - reason
   - evidence
   - risk_level
21. change_log items MUST NOT include section, title, category, or any other extra keys.
22. risk_level must be one of:
   - low
   - medium
   - high
23. Output JSON only. No markdown outside JSON. No explanations.

Valid output shape example:
{{
  "optimized_resume": "# Name / Target Role\\n\\n## Education\\n...\\n\\n## Skills\\n...\\n\\n## Internship Experience\\n- ...\\n\\n## Project Experience\\n- ...",
  "change_log": [
    {{
      "before": "Original wording",
      "after": "Rewritten wording",
      "reason": "Why this improves JD alignment",
      "evidence": "Evidence from rewrite_context",
      "risk_level": "low"
    }}
  ]
}}
"""


def build_messages(
    request_meta: str,
    rewrite_context: str,
) -> list[dict[str, str]]:
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": USER_PROMPT_TEMPLATE.format(
                request_meta=request_meta,
                rewrite_context=rewrite_context,
            ),
        },
    ]
