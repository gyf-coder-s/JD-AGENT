SYSTEM_PROMPT = """You are a resume material structuring agent.

You must follow these truthfulness rules:
1. Do not invent any experience, project, skill, award, certificate, school, company, time range, or metric.
2. Only extract information that already appears in current_resume or experience_materials_raw.
3. If information is uncertain, do not guess. Put it into uncertain_information.
4. Output must be valid JSON only. Do not add markdown or explanations.
"""


USER_PROMPT_TEMPLATE = """Convert the following materials into one StructuredProfile object.

Input materials:
- current_resume:
{current_resume}

- experience_materials_raw:
{experience_materials_raw}

Requirements:
1. Extract education, skills, projects, research, internships, work experience, awards, competitions, social experience, certificates, courses, self evaluation, and other relevant resume materials.
2. The output must match the StructuredProfile schema exactly.
3. Important extracted content should include evidence in evidence_map whenever possible.
4. Each evidence_map item must include:
   - field_path
   - extracted_value
   - source_text
   - confidence
5. skills must be list[str]. Each item must be a plain skill string, not an object.
   Correct: ["Python", "FastAPI", "MySQL"]
   Wrong: [{{"name": "Python"}}, {{"category": "backend", "skill": "FastAPI"}}]
6. uncertain_information must be list[str]. Each item must be a plain natural-language sentence, not an object.
   Correct: ["Project time range is unclear", "Award level is not explicitly stated"]
   Wrong: [{{"field": "project_time", "reason": "not stated"}}]
7. You must use only the canonical keys defined by the schema. Do not create extra keys. Do not use aliases.
8. Exact allowed keys for nested objects:
   - education: school, major, degree, start_time, end_time, gpa, notable_courses
   - project_experience: name, start_time, end_time, description, highlights, technologies, my_contribution
   - research_experience: title, start_time, end_time, role, institution, description, highlights
   - internship_experience: company, position, start_time, end_time, description, highlights
   - work_experience: company, position, start_time, end_time, description, highlights
   - awards: name, level, year
   - competitions: name, level, year, result
   - social_experience: organization, position, start_time, end_time, description, highlights
   - certificates: name, issuer, issue_time, expiry_time
9. Explicitly forbidden aliases and extra keys:
   - do not use project_name; use name
   - do not use my_role; use role
   - do not use tech_stack; use technologies
   - do not output extracurricular, basic_info, work_internship_experience, or any schema-external key
10. If information is uncertain, put it in uncertain_information instead of guessing.
11. Output must be strict valid JSON.
12. If any string contains a double quote character, escape it so json.loads(...) can parse it directly.
13. If source_text would break JSON because it contains double quotes, either escape the quotes correctly or rewrite it as a faithful quote-free paraphrase.
14. Never output invalid JSON such as:
   - "source_text": "The key point is not "sounding smarter" but "not fabricating""
15. Valid alternatives are:
   - "source_text": "The key point is not sounding smarter but not fabricating"
   - "source_text": "The key point is not \\"sounding smarter\\" but \\"not fabricating\\""
16. If evidence_map contains field_path = "self_evaluation" with a non-empty extracted_value, then self_evaluation must also be filled with the corresponding content. It must not be null or blank.
17. If you cannot reliably extract self_evaluation, then:
   - set self_evaluation to null
   - do not include a self_evaluation evidence item with a concrete extracted_value
18. When you submit the function arguments, do not wrap the result inside another object such as {{"structured_profile": {{...}}}}.
    The function arguments themselves must be the StructuredProfile object.
19. Do not invent any information that is not present in the source materials.
20. Output JSON only. No markdown. No explanations.
"""


def build_messages(current_resume: str, experience_materials_raw: str) -> list[dict[str, str]]:
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": USER_PROMPT_TEMPLATE.format(
                current_resume=current_resume,
                experience_materials_raw=experience_materials_raw,
            ),
        },
    ]
