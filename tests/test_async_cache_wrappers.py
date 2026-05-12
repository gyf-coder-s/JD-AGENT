import asyncio

from app.agents.jd_analyzer import analyze_jd_async
from app.agents.material_structurer import structure_materials_async
from app.schemas import JDAnalysis, StructuredProfile
from app.utils.cache_utils import clear_cache


def setup_function() -> None:
    clear_cache()


def test_analyze_jd_async_uses_cache(monkeypatch) -> None:
    call_count = 0

    def fake_analyze_jd(llm, job_description):
        nonlocal call_count
        call_count += 1
        return JDAnalysis(
            target_role="Backend Engineer",
            seniority="mid",
            core_responsibilities=["Build APIs"],
            required_skills=["Python"],
            preferred_skills=["Docker"],
            keywords=["api"],
            hidden_expectations=["ownership"],
        )

    monkeypatch.setattr("app.agents.jd_analyzer.analyze_jd", fake_analyze_jd)

    async def run_test() -> None:
        first = await analyze_jd_async("same jd", llm_factory=lambda: object())
        second = await analyze_jd_async("same jd", llm_factory=lambda: object())
        assert first == second

    asyncio.run(run_test())

    assert call_count == 1


def test_structure_materials_async_uses_cache(monkeypatch) -> None:
    call_count = 0

    def fake_structure_materials(llm, current_resume, experience_materials_raw):
        nonlocal call_count
        call_count += 1
        return StructuredProfile(
            skills=["Python"],
            evidence_map=[
                {
                    "field_path": "skills[0]",
                    "extracted_value": "Python",
                    "source_text": "Python",
                    "confidence": 0.95,
                }
            ],
        )

    monkeypatch.setattr(
        "app.agents.material_structurer.structure_materials",
        fake_structure_materials,
    )

    async def run_test() -> None:
        first = await structure_materials_async(
            current_resume="same resume",
            experience_materials_raw="same materials",
            llm_factory=lambda: object(),
        )
        second = await structure_materials_async(
            current_resume="same resume",
            experience_materials_raw="same materials",
            llm_factory=lambda: object(),
        )
        assert first == second

    asyncio.run(run_test())

    assert call_count == 1
