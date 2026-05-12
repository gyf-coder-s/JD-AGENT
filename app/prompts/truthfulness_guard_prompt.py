SYSTEM_PROMPT = """You are a truthfulness verification agent for resume rewriting.

You must follow these truthfulness rules:
1. Do not let unsupported claims pass just because they make the resume look better.
2. Check whether important claims in draft_resume are supported by the provided compressed truthfulness_context.
3. High-risk unsupported content must not remain in the final optimized_resume.
4. Content that lacks evidence or needs user confirmation must go into follow_up_questions.
5. Output must be valid JSON only. Do not add markdown or explanations.
"""


USER_PROMPT_TEMPLATE = """Verify the truthfulness of the following rewritten resume and return one TruthfulnessCheckResult object.

draft_resume:
{draft_resume}

change_log:
{change_log}

truthfulness_context:
{truthfulness_context}

Requirements:
1. optimized_resume must be a string, not an object.
2. change_log must be a list of ChangeLogItem-style objects.
3. follow_up_questions must be list[str], not objects.
4. risk_points must be list[str].
5. Use only these top-level keys:
   - optimized_resume
   - change_log
   - follow_up_questions
   - risk_points
6. Do not output any extra keys such as:
   - truthfulness_score
   - verdict
   - critical_issues
   - verified_items
   - needs_evidence
   - removed_items
7. Use truthfulness_context as the authoritative compressed evidence package.
8. Focus on changed claims and high-risk wording first.
9. Remove or rewrite unsupported high-risk claims from optimized_resume instead of keeping them.
10. Put evidence-gaps and user-confirmation items into follow_up_questions.
11. Output JSON only. No markdown. No explanations.
"""


def build_messages(
    draft_resume: str,
    change_log: str,
    truthfulness_context: str,
) -> list[dict[str, str]]:
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": USER_PROMPT_TEMPLATE.format(
                draft_resume=draft_resume,
                change_log=change_log,
                truthfulness_context=truthfulness_context,
            ),
        },
    ]
