"""Text extraction utilities for PDF, TXT, and Markdown documents."""

from pathlib import Path
from pypdf import PdfReader


SUPPORTED_EXTENSIONS = {".pdf", ".txt", ".md"}


def extract_text_from_file(file_path: Path) -> str:
    """Read plain text from a PDF, TXT, or MD file."""
    suffix = file_path.suffix.lower()

    if suffix == ".pdf":
        reader = PdfReader(str(file_path))
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n\n".join(pages).strip()

    if suffix in {".txt", ".md"}:
        return file_path.read_text(encoding="utf-8", errors="ignore").strip()

    raise ValueError(f"Unsupported file extension: {suffix}")
