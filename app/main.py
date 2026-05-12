import asyncio
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError

from app.agents.jd_analyzer import analyze_jd, analyze_jd_async
from app.agents.keyword_checker import check_keyword_coverage
from app.agents.match_analyzer import analyze_match
from app.agents.material_structurer import structure_materials_async
from app.agents.output_formatter import format_output
from app.agents.resume_rewriter import rewrite_resume
from app.agents.truthfulness_guard import check_truthfulness
from app.llm.base import LLMConfigurationError, LLMRequestError
from app.llm.openai_compatible_client import OpenAICompatibleClient
from app.schemas import OptimizationResult, OptimizeResumeRequest
from app.utils.input_extractors import (
    InputExtractionError,
    extract_docx_text_from_upload,
    extract_pdf_text_from_upload,
    fetch_url_text,
    is_probable_url,
)
from app.utils.json_utils import JSONParseError


app = FastAPI(
    title="JD Resume Agent",
    version="0.1.0",
    description="JD-driven resume optimization API.",
)

STATIC_DIR = Path(__file__).parent / "static"
LOGO_DIR = Path(__file__).parent.parent / "logo"
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
app.mount("/logo", StaticFiles(directory=LOGO_DIR), name="logo")


def create_llm_client() -> OpenAICompatibleClient:
    return OpenAICompatibleClient()


def _error_response(status_code: int, error_code: str, message: str) -> JSONResponse:
    sanitized_message = _sanitize_error_message(message)
    return JSONResponse(
        status_code=status_code,
        content={"error_code": error_code, "message": sanitized_message},
    )


def _sanitize_error_message(message: str) -> str:
    if "sk-" in message:
        return "Sensitive information has been redacted from the error message."
    return message


@app.exception_handler(JSONParseError)
async def handle_json_parse_error(_: Request, exc: JSONParseError) -> JSONResponse:
    return _error_response(
        status_code=502,
        error_code="LLM_JSON_PARSE_ERROR",
        message=str(exc),
    )


@app.exception_handler(LLMConfigurationError)
async def handle_llm_configuration_error(
    _: Request, exc: LLMConfigurationError
) -> JSONResponse:
    return _error_response(
        status_code=500,
        error_code="LLM_CONFIGURATION_ERROR",
        message=str(exc),
    )


@app.exception_handler(LLMRequestError)
async def handle_llm_request_error(_: Request, exc: LLMRequestError) -> JSONResponse:
    return _error_response(
        status_code=502,
        error_code="LLM_REQUEST_ERROR",
        message=str(exc),
    )


@app.exception_handler(ValidationError)
async def handle_pydantic_validation_error(_: Request, exc: ValidationError) -> JSONResponse:
    return _error_response(
        status_code=502,
        error_code="LLM_SCHEMA_VALIDATION_ERROR",
        message=str(exc),
    )


@app.exception_handler(RequestValidationError)
async def handle_request_validation_error(
    _: Request, exc: RequestValidationError
) -> JSONResponse:
    return _error_response(
        status_code=422,
        error_code="REQUEST_VALIDATION_ERROR",
        message=str(exc),
    )


@app.exception_handler(InputExtractionError)
async def handle_input_extraction_error(_: Request, exc: InputExtractionError) -> JSONResponse:
    return _error_response(
        status_code=400,
        error_code="INPUT_EXTRACTION_ERROR",
        message=str(exc),
    )


@app.exception_handler(Exception)
async def handle_unexpected_error(_: Request, exc: Exception) -> JSONResponse:
    return _error_response(
        status_code=500,
        error_code="INTERNAL_SERVER_ERROR",
        message=str(exc),
    )


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/", response_class=FileResponse)
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


def _validate_optimize_payload(payload: dict) -> OptimizeResumeRequest:
    try:
        return OptimizeResumeRequest.model_validate(payload)
    except ValidationError as exc:
        raise RequestValidationError(exc.errors()) from exc


async def _resolve_input_sources(payload: dict) -> dict:
    job_description = str(payload.get("job_description") or "").strip()
    if is_probable_url(job_description):
        payload["job_description"] = await fetch_url_text(job_description)
    return payload


async def _build_optimize_request(http_request: Request) -> OptimizeResumeRequest:
    content_type = http_request.headers.get("content-type", "")

    if content_type.startswith("multipart/form-data"):
        form = await http_request.form()
        resume_pdf = form.get("current_resume_pdf")
        current_resume = str(form.get("current_resume") or "").strip()
        materials_docx = form.get("experience_materials_docx")
        experience_materials_raw = str(form.get("experience_materials_raw") or "").strip()

        if resume_pdf is not None and getattr(resume_pdf, "filename", ""):
            current_resume = await extract_pdf_text_from_upload(resume_pdf)
        if materials_docx is not None and getattr(materials_docx, "filename", ""):
            experience_materials_raw = await extract_docx_text_from_upload(materials_docx)

        payload = {
            "job_description": str(form.get("job_description") or "").strip(),
            "current_resume": current_resume,
            "experience_materials_raw": experience_materials_raw,
            "target_language": str(form.get("target_language") or "zh").strip() or "zh",
            "resume_style": str(form.get("resume_style") or "balanced"),
            "output_format": str(form.get("output_format") or "markdown"),
            "position_level": str(form.get("position_level") or "auto").strip() or "auto",
            "constraints": {},
        }
        return _validate_optimize_payload(await _resolve_input_sources(payload))

    if not content_type.startswith("application/json"):
        raise InputExtractionError("Request must be JSON or multipart/form-data.")

    payload = await http_request.json()
    if not isinstance(payload, dict):
        raise InputExtractionError("Request body must be a JSON object.")
    return _validate_optimize_payload(await _resolve_input_sources(payload))


@app.post("/optimize_resume", response_model=OptimizationResult)
async def optimize_resume(http_request: Request) -> OptimizationResult:
    request = await _build_optimize_request(http_request)
    llm = create_llm_client()

    print("[optimize_resume] start pre_analysis_parallel")
    structured_profile, jd_analysis = await asyncio.gather(
        structure_materials_async(
            current_resume=request.current_resume,
            experience_materials_raw=request.experience_materials_raw,
            llm_factory=create_llm_client,
        ),
        analyze_jd_async(
            job_description=request.job_description,
            llm_factory=create_llm_client,
        ),
    )
    print("[optimize_resume] done pre_analysis_parallel")

    print("[optimize_resume] start analyze_match")
    match_analysis = analyze_match(
        llm=llm,
        jd_analysis=jd_analysis,
        structured_profile=structured_profile,
    )
    print("[optimize_resume] done analyze_match")

    print("[optimize_resume] start rewrite_resume")
    rewrite_result = rewrite_resume(
        llm=llm,
        request=request,
        jd_analysis=jd_analysis,
        structured_profile=structured_profile,
        match_analysis=match_analysis,
    )
    print("[optimize_resume] done rewrite_resume")

    print("[optimize_resume] start check_truthfulness")
    truthfulness_result = check_truthfulness(
        llm=llm,
        draft_resume=rewrite_result.optimized_resume,
        current_resume=request.current_resume,
        experience_materials_raw=request.experience_materials_raw,
        structured_profile=structured_profile,
        change_log=rewrite_result.change_log,
    )
    print("[optimize_resume] done check_truthfulness")

    print("[optimize_resume] start check_keyword_coverage")
    keyword_result = check_keyword_coverage(
        optimized_resume=truthfulness_result.optimized_resume,
        jd_analysis=jd_analysis,
    )
    print("[optimize_resume] done check_keyword_coverage")

    print("[optimize_resume] start format_output")
    final_result = format_output(
        structured_profile=structured_profile,
        jd_analysis=jd_analysis,
        match_analysis=match_analysis,
        optimized_resume=truthfulness_result.optimized_resume,
        change_log=truthfulness_result.change_log,
        follow_up_questions=truthfulness_result.follow_up_questions,
        keyword_result=keyword_result,
    )
    print("[optimize_resume] done format_output")
    return final_result
