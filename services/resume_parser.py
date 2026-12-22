"""PDF resume text extraction service powered by pdfplumber."""

import re
from typing import Any, Dict, Union

import pdfplumber
from pdfminer.pdfdocument import PDFEncryptionError, PDFPasswordIncorrect
from pdfminer.pdfparser import PDFSyntaxError
from pdfminer.psparser import PSEOF

PDF_MAGIC_SIGNATURE = b"%PDF-"


class ResumeParseError(Exception):
    """Domain error raised when a PDF cannot be safely parsed or has no text."""

    def __init__(self, message: str, status_code: int = 422) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def validate_pdf_signature(file_header: bytes) -> bool:
    """Verify the uploaded binary content starts with the standard %PDF- header."""
    if not file_header:
        return False
    return file_header.startswith(PDF_MAGIC_SIGNATURE)


def _clean_text(raw_text: str) -> str:
    """Normalize line endings and collapse excessive whitespace while preserving readability."""
    text = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\x00", "")

    cleaned_lines = []
    for line in text.split("\n"):
        # Collapse repeated spaces/tabs inside each line
        normalized = re.sub(r"[ \t]+", " ", line).strip()
        cleaned_lines.append(normalized)

    joined = "\n".join(cleaned_lines)
    # Collapse 3 or more consecutive newlines down to a single paragraph break
    joined = re.sub(r"\n{3,}", "\n\n", joined)
    return joined.strip()


def extract_resume_text(pdf_file: Union[str, Any]) -> Dict[str, Any]:
    """Safely open a PDF file, extract text from every page, and clean whitespace.

    Args:
        pdf_file: Path to a temporary PDF file or a binary file-like object.

    Returns:
        Dictionary with keys:
            - extracted_text (str)
            - page_count (int)
            - character_count (int)

    Raises:
        ResumeParseError: If the PDF is corrupted, encrypted, empty, image-only,
            or cannot be processed.
    """
    try:
        with pdfplumber.open(pdf_file) as pdf:
            pages = pdf.pages
            page_count = len(pages)

            if page_count == 0:
                raise ResumeParseError(
                    "The uploaded PDF is empty and contains no pages.",
                    status_code=422,
                )

            extracted_pages = []
            for page in pages:
                try:
                    page_text = page.extract_text() or ""
                except Exception:
                    page_text = ""

                cleaned_page = _clean_text(page_text)
                if cleaned_page:
                    extracted_pages.append(cleaned_page)

            combined_text = "\n\n".join(extracted_pages).strip()

            if not combined_text:
                raise ResumeParseError(
                    "No extractable text was found in this PDF. It may be an image-only or scanned document.",
                    status_code=422,
                )

            return {
                "extracted_text": combined_text,
                "page_count": page_count,
                "character_count": len(combined_text),
            }

    except ResumeParseError:
        raise
    except (PDFPasswordIncorrect, PDFEncryptionError):
        raise ResumeParseError(
            "This PDF is password-protected. Please unlock it before uploading.",
            status_code=422,
        )
    except (PDFSyntaxError, PSEOF):
        raise ResumeParseError(
            "The uploaded file is corrupted or not a valid PDF document.",
            status_code=400,
        )
    except Exception as exc:
        err_name = type(exc).__name__.lower()
        err_msg = str(exc).lower()
        if "password" in err_name or "password" in err_msg or "encrypt" in err_name:
            raise ResumeParseError(
                "This PDF is password-protected. Please unlock it before uploading.",
                status_code=422,
            )
        if "pdf" in err_name or "syntax" in err_msg or "eof" in err_msg:
            raise ResumeParseError(
                "The uploaded file is corrupted or not a valid PDF document.",
                status_code=400,
            )
        raise ResumeParseError(
            "Unable to extract text from this PDF.",
            status_code=422,
        )
