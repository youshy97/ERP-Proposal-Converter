"""Tests for the PDF parsing module."""

from unittest.mock import MagicMock, patch

import pytest

from erp_converter.pdf_parser import PageContent, PDFParseError, PDFParser


class TestPageContent:
    """Tests for the PageContent dataclass."""

    def test_page_content_creation(self):
        page = PageContent(page_number=1, text="Hello World", tables=[])
        assert page.page_number == 1
        assert page.text == "Hello World"
        assert page.tables == []

    def test_page_content_with_tables(self):
        tables = [[["A", "B"], ["1", "2"]]]
        page = PageContent(page_number=2, text="", tables=tables)
        assert len(page.tables) == 1
        assert page.tables[0][0] == ["A", "B"]


class TestPDFParserInit:
    """Tests for PDFParser initialization."""

    def test_file_not_found(self):
        with pytest.raises(FileNotFoundError, match="PDF file not found"):
            PDFParser("/nonexistent/path/file.pdf")

    def test_not_a_pdf(self, tmp_path):
        txt_file = tmp_path / "test.txt"
        txt_file.write_text("not a pdf")
        with pytest.raises(ValueError, match="File is not a PDF"):
            PDFParser(txt_file)

    def test_valid_pdf_path(self, tmp_path):
        pdf_file = tmp_path / "test.pdf"
        pdf_file.write_bytes(b"%PDF-1.4 fake content")
        parser = PDFParser(pdf_file)
        assert parser.file_path == pdf_file

    def test_accepts_string_path(self, tmp_path):
        pdf_file = tmp_path / "test.pdf"
        pdf_file.write_bytes(b"%PDF-1.4 fake")
        parser = PDFParser(str(pdf_file))
        assert parser.file_path == pdf_file

    def test_case_insensitive_extension(self, tmp_path):
        pdf_file = tmp_path / "test.PDF"
        pdf_file.write_bytes(b"%PDF-1.4 fake")
        parser = PDFParser(pdf_file)
        assert parser.file_path == pdf_file


class TestPDFParserExtraction:
    """Tests for PDF content extraction using mocked pdfplumber."""

    def _make_parser(self, tmp_path):
        pdf_file = tmp_path / "test.pdf"
        pdf_file.write_bytes(b"%PDF-1.4 fake content")
        return PDFParser(pdf_file)

    @patch("erp_converter.pdf_parser.pdfplumber")
    def test_extract_pages(self, mock_pdfplumber, tmp_path):
        parser = self._make_parser(tmp_path)

        mock_page = MagicMock()
        mock_page.extract_text.return_value = "Page 1 text"
        mock_page.extract_tables.return_value = [[["A", "B"], ["1", "2"]]]

        mock_pdf = MagicMock()
        mock_pdf.pages = [mock_page]
        mock_pdf.__enter__ = MagicMock(return_value=mock_pdf)
        mock_pdf.__exit__ = MagicMock(return_value=False)
        mock_pdfplumber.open.return_value = mock_pdf

        pages = parser.extract_pages()
        assert len(pages) == 1
        assert pages[0].page_number == 1
        assert pages[0].text == "Page 1 text"
        assert len(pages[0].tables) == 1

    @patch("erp_converter.pdf_parser.pdfplumber")
    def test_extract_pages_multiple(self, mock_pdfplumber, tmp_path):
        parser = self._make_parser(tmp_path)

        pages_data = [
            ("First page", []),
            ("Second page", [[["X"]]]),
            ("", []),
        ]
        mock_pages = []
        for text, tables in pages_data:
            mp = MagicMock()
            mp.extract_text.return_value = text
            mp.extract_tables.return_value = tables
            mock_pages.append(mp)

        mock_pdf = MagicMock()
        mock_pdf.pages = mock_pages
        mock_pdf.__enter__ = MagicMock(return_value=mock_pdf)
        mock_pdf.__exit__ = MagicMock(return_value=False)
        mock_pdfplumber.open.return_value = mock_pdf

        pages = parser.extract_pages()
        assert len(pages) == 3
        assert pages[0].page_number == 1
        assert pages[1].page_number == 2
        assert pages[2].page_number == 3
        assert pages[2].text == ""

    @patch("erp_converter.pdf_parser.pdfplumber")
    def test_extract_pages_none_text(self, mock_pdfplumber, tmp_path):
        parser = self._make_parser(tmp_path)

        mock_page = MagicMock()
        mock_page.extract_text.return_value = None
        mock_page.extract_tables.return_value = None

        mock_pdf = MagicMock()
        mock_pdf.pages = [mock_page]
        mock_pdf.__enter__ = MagicMock(return_value=mock_pdf)
        mock_pdf.__exit__ = MagicMock(return_value=False)
        mock_pdfplumber.open.return_value = mock_pdf

        pages = parser.extract_pages()
        assert pages[0].text == ""
        assert pages[0].tables == []

    @patch("erp_converter.pdf_parser.pdfplumber")
    def test_extract_pages_exception(self, mock_pdfplumber, tmp_path):
        parser = self._make_parser(tmp_path)
        mock_pdfplumber.open.side_effect = Exception("Corrupt PDF")

        with pytest.raises(PDFParseError, match="Failed to parse PDF"):
            parser.extract_pages()

    @patch("erp_converter.pdf_parser.pdfplumber")
    def test_extract_full_text(self, mock_pdfplumber, tmp_path):
        parser = self._make_parser(tmp_path)

        mock_pages = []
        for text in ["Page one", "", "Page three"]:
            mp = MagicMock()
            mp.extract_text.return_value = text
            mp.extract_tables.return_value = []
            mock_pages.append(mp)

        mock_pdf = MagicMock()
        mock_pdf.pages = mock_pages
        mock_pdf.__enter__ = MagicMock(return_value=mock_pdf)
        mock_pdf.__exit__ = MagicMock(return_value=False)
        mock_pdfplumber.open.return_value = mock_pdf

        result = parser.extract_full_text()
        assert "Page one" in result
        assert "Page three" in result

    @patch("erp_converter.pdf_parser.pdfplumber")
    def test_extract_all_tables(self, mock_pdfplumber, tmp_path):
        parser = self._make_parser(tmp_path)

        mock_page1 = MagicMock()
        mock_page1.extract_text.return_value = ""
        mock_page1.extract_tables.return_value = [[["A"]]]

        mock_page2 = MagicMock()
        mock_page2.extract_text.return_value = ""
        mock_page2.extract_tables.return_value = [[["B"]], [["C"]]]

        mock_pdf = MagicMock()
        mock_pdf.pages = [mock_page1, mock_page2]
        mock_pdf.__enter__ = MagicMock(return_value=mock_pdf)
        mock_pdf.__exit__ = MagicMock(return_value=False)
        mock_pdfplumber.open.return_value = mock_pdf

        tables = parser.extract_all_tables()
        assert len(tables) == 3

    @patch("erp_converter.pdf_parser.pdfplumber")
    def test_get_page_count(self, mock_pdfplumber, tmp_path):
        parser = self._make_parser(tmp_path)

        mock_pdf = MagicMock()
        mock_pdf.pages = [MagicMock(), MagicMock(), MagicMock()]
        mock_pdf.__enter__ = MagicMock(return_value=mock_pdf)
        mock_pdf.__exit__ = MagicMock(return_value=False)
        mock_pdfplumber.open.return_value = mock_pdf

        assert parser.get_page_count() == 3

    @patch("erp_converter.pdf_parser.pdfplumber")
    def test_get_page_count_exception(self, mock_pdfplumber, tmp_path):
        parser = self._make_parser(tmp_path)
        mock_pdfplumber.open.side_effect = Exception("Bad file")

        with pytest.raises(PDFParseError, match="Failed to open PDF"):
            parser.get_page_count()
