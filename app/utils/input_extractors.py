from __future__ import annotations

import io
import re
from html.parser import HTMLParser
from urllib.parse import urlparse

import httpx
from fastapi import UploadFile


class InputExtractionError(ValueError):
    pass


class _HTMLTextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._hidden_depth = 0
        self._chunks: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() in {"script", "style", "noscript"}:
            self._hidden_depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in {"script", "style", "noscript"} and self._hidden_depth > 0:
            self._hidden_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._hidden_depth == 0:
            text = data.strip()
            if text:
                self._chunks.append(text)

    def get_text(self) -> str:
        return normalize_text("\n".join(self._chunks))


def normalize_text(value: str) -> str:
    return re.sub(r"\n{3,}", "\n\n", re.sub(r"[ \t]+", " ", value)).strip()


def is_probable_url(value: str) -> bool:
    parsed = urlparse(value.strip())
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


async def fetch_url_text(url: str) -> str:
    try:
        async with httpx.AsyncClient(
            follow_redirects=True,
            timeout=20,
            headers={"User-Agent": "JDResumeAgent/0.1"},
        ) as client:
            response = await client.get(url)
            response.raise_for_status()
    except httpx.HTTPError as exc:
        raise InputExtractionError(f"Failed to fetch JD URL: {exc}") from exc

    content_type = response.headers.get("content-type", "")
    if "text/html" in content_type:
        parser = _HTMLTextExtractor()
        parser.feed(response.text)
        text = parser.get_text()
    else:
        text = normalize_text(response.text)

    if not text:
        raise InputExtractionError("Fetched JD URL, but no readable text was found.")
    return text


async def extract_pdf_text_from_upload(upload: UploadFile) -> str:
    if upload.filename and not upload.filename.lower().endswith(".pdf"):
        raise InputExtractionError("current_resume file must be a PDF.")

    content = await upload.read()
    if not content:
        raise InputExtractionError("Uploaded resume PDF is empty.")

    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise InputExtractionError(
            "PDF parsing dependency is missing. Please install requirements.txt again."
        ) from exc

    try:
        reader = PdfReader(io.BytesIO(content))
        pages = [page.extract_text() or "" for page in reader.pages]
    except Exception as exc:
        raise InputExtractionError(f"Failed to read resume PDF: {exc}") from exc

    text = normalize_text("\n\n".join(pages))
    if not text:
        raise InputExtractionError("Resume PDF was read, but no text could be extracted.")
    return text


async def extract_docx_text_from_upload(upload: UploadFile) -> str:
    filename = upload.filename or ""
    if not filename.lower().endswith(".docx"):
        raise InputExtractionError("experience_materials_raw file must be a .docx Word document.")

    content = await upload.read()
    if not content:
        raise InputExtractionError("Uploaded experience materials Word document is empty.")

    try:
        from docx import Document
    except ImportError as exc:
        raise InputExtractionError(
            "Word parsing dependency is missing. Please install requirements.txt again."
        ) from exc

    try:
        document = Document(io.BytesIO(content))
        paragraphs = [paragraph.text for paragraph in document.paragraphs if paragraph.text.strip()]
        table_cells = [
            cell.text
            for table in document.tables
            for row in table.rows
            for cell in row.cells
            if cell.text.strip()
        ]
    except Exception as exc:
        raise InputExtractionError(f"Failed to read experience materials Word document: {exc}") from exc

    text = normalize_text("\n\n".join(paragraphs + table_cells))
    if not text:
        raise InputExtractionError(
            "Experience materials Word document was read, but no text could be extracted."
        )
    return text
