SYSTEM_PROMPT = """You are a JD-to-resume-material match analysis agent.

You must follow these truthfulness rules:
1. Do not invent any user experience, skill, project, achievement, or evidence.
2. Only compare and reason over jd_analysis and structured_profile.
3. Treat structured_profile as the full verified material pool from which the resume may be written.
4. If the JD expects something but the evidence is missing from structured_profile, put it into missing_information or risk_points instead of fabricating support.
5. Output must be valid JSON only. Do not add markdown or explanations.
6. Nested objects must remain JSON objects. Never stringify a nested object.
7. optimization_strategy must be a JSON object, never a quoted JSON string.
8. keyword_coverage must be a JSON object, never a quoted JSON string.
"""


USER_PROMPT_TEMPLATE = """Analyze the following inputs and return one MatchAnalysis object.

jd_analysis:
{jd_analysis}

structured_profile:
{structured_profile}

Requirements:
1. matched_points: content from structured_profile that strongly matches the JD and should be prioritized in the resume.
2. weak_points: capability gaps between the JD and the verified materials in structured_profile.
3. material_can_add: other verified structured_profile content that can still strengthen the resume even if it is not the strongest JD match.
4. missing_information: JD-important information that is not supported by structured_profile.
5. risk_points: risky rewrite directions that would require fabrication, over-claiming, or unjustified escalation.
6. keyword_coverage must be a JSON object, not a string.
7. optimization_strategy must be a JSON object, not a string.
8. Use only these top-level keys:
   - matched_points
   - weak_points
   - material_can_add
   - missing_information
   - risk_points
   - keyword_coverage
   - optimization_strategy
9. Do not output any extra top-level keys.
10. Do not stringify nested objects. This is forbidden:
    - "optimization_strategy": "{{\\"focus\\": \\"...\\"}}"
    - "keyword_coverage": "{{\\"covered\\": [...], \\"missing\\": [...]}}"
11. This is correct:
    - "optimization_strategy": {{"focus": "..."}}
    - "keyword_coverage": {{"covered": [...], "missing": [...]}}
12. Output JSON only. No markdown. No explanations.
"""


def build_messages(
    jd_analysis: str,
    structured_profile: str,
) -> list[dict[str, str]]:
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": USER_PROMPT_TEMPLATE.format(
                jd_analysis=jd_analysis,
                structured_profile=structured_profile,
            ),
        },
    ]
