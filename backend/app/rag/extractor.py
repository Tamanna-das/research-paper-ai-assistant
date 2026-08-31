"""PDF text extraction (pypdf), one entry per page.

Page numbers are preserved because citation display depends on them.
Scanned (image-only) PDFs parse fine but yield no text — the service
layer turns that into a clear user-facing error (OCR is out of scope).
"""
from __future__ import annotations

import io
from dataclasses import dataclass

from pypdf import PdfReader

from app.errors import PDFParseError


@dataclass
class PageText:
    page_number: int  # 1-based
    text: str


def extract_pages(data: bytes) -> list[PageText]:
    """Extract text per page. Raises PDFParseError for unreadable files."""
    try:
        reader = PdfReader(io.BytesIO(data), strict=False)
        if reader.is_encrypted:
            try:
                reader.decrypt("")
            except Exception as exc:
                raise PDFParseError(
                    "The PDF is password-protected and cannot be read."
                ) from exc
        pages: list[PageText] = []
        for number, page in enumerate(reader.pages, start=1):
            try:
                text = page.extract_text() or ""
            except Exception:
                text = ""
            pages.append(PageText(page_number=number, text=text))
        return pages
    except PDFParseError:
        raise
    except Exception as exc:
        raise PDFParseError(
            "The file could not be parsed as a PDF. It may be corrupted "
            "or not a real PDF file."
        ) from exc
