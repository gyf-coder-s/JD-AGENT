import asyncio
from collections.abc import Callable

from app.llm.base import LLMClientProtocol
from app.prompts.jd_analyzer_prompt import build_messages
from app.schemas import JDAnalysis
from app.utils.cache_utils import build_cache_key, get_cache_value, set_cache_value
from app.utils.json_utils import parse_json_output


CACHE_NAMESPACE = "jd_analysis"
CACHE_TTL_SECONDS = 6 * 60 * 60


def analyze_jd(llm: LLMClientProtocol, job_description: str) -> JDAnalysis:
    messages = build_messages(job_description=job_description)
    raw_output = llm.chat(messages)
    parsed_output = parse_json_output(raw_output)
    return JDAnalysis.model_validate(parsed_output)


async def analyze_jd_async(
    job_description: str,
    llm_factory: Callable[[], LLMClientProtocol],
) -> JDAnalysis:
    cache_key = build_cache_key(CACHE_NAMESPACE, job_description)
    cached_value = get_cache_value(cache_key)
    if isinstance(cached_value, dict):
        print(f"[cache] hit {CACHE_NAMESPACE}")
        return JDAnalysis.model_validate(cached_value)

    print(f"[cache] miss {CACHE_NAMESPACE}")

    def _run() -> JDAnalysis:
        return analyze_jd(
            llm=llm_factory(),
            job_description=job_description,
        )

    result = await asyncio.to_thread(_run)
    set_cache_value(cache_key, result.model_dump(), ttl_seconds=CACHE_TTL_SECONDS)
    return result
