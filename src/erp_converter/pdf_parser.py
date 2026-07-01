"""PDF parsing module for extracting raw text and tables from proposal PDFs."""

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import pdfplumber


@dataclass
class PageContent:
    """Content extracted from a single PDF page."""

    page_number: int
    text: str
    tables: list[list[list[Optional[str]]]]


class PDFParseError(Exception):
    """Raised when PDF parsing fails."""


class PDFParser:
    """Parses PDF files and extracts text and table content."""

    def __init__(self, file_path: str | Path) -> None:
        self.file_path = Path(file_path)
        if not self.file_path.exists():
            raise FileNotFoundError(f"PDF file not found: {self.file_path}")
        if not self.file_path.suffix.lower() == ".pdf":
            raise ValueError(f"File is not a PDF: {self.file_path}")

    def extract_pages(self) -> list[PageContent]:
        """Extract text and tables from all pages."""
        pages: list[PageContent] = []
        try:
            with pdfplumber.open(self.file_path) as pdf:
                for i, page in enumerate(pdf.pages):
                    text = page.extract_text() or ""
                    tables = page.extract_tables() or []
                    pages.append(
                        PageContent(page_number=i + 1, text=text, tables=tables)
                    )
        except Exception as e:
            raise PDFParseError(f"Failed to parse PDF: {e}") from e
        return pages

    def extract_full_text(self) -> str:
        """Extract all text from the PDF as a single string."""
        pages = self.extract_pages()
        return "\n\n".join(page.text for page in pages if page.text)

    def extract_all_tables(self) -> list[list[list[Optional[str]]]]:
        """Extract all tables from the PDF."""
        pages = self.extract_pages()
        all_tables: list[list[list[Optional[str]]]] = []
        for page in pages:
            all_tables.extend(page.tables)
        return all_tables

    def get_page_count(self) -> int:
        """Get the number of pages in the PDF."""
        try:
            with pdfplumber.open(self.file_path) as pdf:
                return len(pdf.pages)
        except Exception as e:
            raise PDFParseError(f"Failed to open PDF: {e}") from e
