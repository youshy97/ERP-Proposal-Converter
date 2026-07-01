"""Tests for the main converter orchestration module."""

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from erp_converter.converter import ConversionError, ProposalConverter
from erp_converter.models import CompanyInfo, LineItem, Proposal, Section


def _make_proposal() -> Proposal:
    return Proposal(
        title="Test Proposal",
        proposal_number="T-001",
        date="2024-01-01",
        vendor=CompanyInfo(name="Vendor"),
        client=CompanyInfo(name="Client"),
        sections=[
            Section(
                title="Items",
                line_items=[LineItem("Widget", 2, 100.0)],
            ),
        ],
    )


class TestProposalConverterInit:
    """Tests for converter initialization."""

    def test_init_creates_extractor(self):
        converter = ProposalConverter()
        assert converter.extractor is not None


class TestConvert:
    """Tests for the convert method."""

    @patch.object(ProposalConverter, "generate_document")
    @patch.object(ProposalConverter, "extract_proposal")
    def test_convert_default_output(self, mock_extract, mock_generate, tmp_path):
        converter = ProposalConverter()
        proposal = _make_proposal()
        mock_extract.return_value = proposal
        mock_generate.return_value = tmp_path / "test.docx"

        input_path = tmp_path / "test.pdf"
        input_path.write_bytes(b"%PDF")
        converter.convert(input_path)

        mock_extract.assert_called_once_with(input_path)
        mock_generate.assert_called_once()
        call_args = mock_generate.call_args
        assert call_args[0][0] is proposal
        assert call_args[0][1] == input_path.with_suffix(".docx")

    @patch.object(ProposalConverter, "generate_document")
    @patch.object(ProposalConverter, "extract_proposal")
    def test_convert_custom_output(self, mock_extract, mock_generate, tmp_path):
        converter = ProposalConverter()
        proposal = _make_proposal()
        mock_extract.return_value = proposal
        output = tmp_path / "custom_output.docx"
        mock_generate.return_value = output

        input_path = tmp_path / "input.pdf"
        input_path.write_bytes(b"%PDF")
        converter.convert(input_path, output)

        call_args = mock_generate.call_args
        assert call_args[0][1] == output

    @patch.object(ProposalConverter, "generate_document")
    @patch.object(ProposalConverter, "extract_proposal")
    def test_convert_string_paths(self, mock_extract, mock_generate, tmp_path):
        converter = ProposalConverter()
        mock_extract.return_value = _make_proposal()
        mock_generate.return_value = tmp_path / "out.docx"

        input_path = tmp_path / "test.pdf"
        input_path.write_bytes(b"%PDF")
        converter.convert(str(input_path), str(tmp_path / "out.docx"))

        mock_extract.assert_called_once()
        mock_generate.assert_called_once()


class TestExtractProposal:
    """Tests for the extract_proposal method."""

    @patch("erp_converter.converter.PDFParser")
    def test_extract_proposal_success(self, mock_parser_cls, tmp_path):
        converter = ProposalConverter()

        mock_parser = MagicMock()
        mock_parser.extract_full_text.return_value = (
            "ERP Proposal\nProposal #: P-100\nDate: 2024-01-01\nTotal: $1000\n"
        )
        mock_parser.extract_all_tables.return_value = [
            [
                ["Description", "Qty", "Price"],
                ["Widget", "2", "500"],
            ]
        ]
        mock_parser_cls.return_value = mock_parser

        input_path = tmp_path / "test.pdf"
        input_path.write_bytes(b"%PDF")
        proposal = converter.extract_proposal(input_path)

        assert isinstance(proposal, Proposal)
        assert proposal.proposal_number == "P-100"

    @patch("erp_converter.converter.PDFParser")
    def test_extract_proposal_parse_failure(self, mock_parser_cls, tmp_path):
        mock_parser_cls.side_effect = FileNotFoundError("not found")
        converter = ProposalConverter()

        with pytest.raises(ConversionError, match="Failed to parse PDF"):
            converter.extract_proposal(tmp_path / "missing.pdf")

    @patch("erp_converter.converter.PDFParser")
    def test_extract_proposal_extraction_failure(self, mock_parser_cls, tmp_path):
        converter = ProposalConverter()

        mock_parser = MagicMock()
        mock_parser.extract_full_text.return_value = "some text"
        mock_parser.extract_all_tables.return_value = []
        mock_parser_cls.return_value = mock_parser

        with patch.object(
            converter.extractor,
            "build_proposal",
            side_effect=Exception("extraction error"),
        ):
            input_path = tmp_path / "test.pdf"
            input_path.write_bytes(b"%PDF")
            with pytest.raises(ConversionError, match="Failed to extract"):
                converter.extract_proposal(input_path)


class TestGenerateDocument:
    """Tests for the generate_document method."""

    def test_generate_document_success(self, tmp_path):
        converter = ProposalConverter()
        proposal = _make_proposal()
        output = tmp_path / "output.docx"
        result = converter.generate_document(proposal, output)

        assert result == output
        assert output.exists()
        assert output.stat().st_size > 0

    def test_generate_document_string_path(self, tmp_path):
        converter = ProposalConverter()
        proposal = _make_proposal()
        output = str(tmp_path / "output.docx")
        result = converter.generate_document(proposal, output)

        assert Path(result).exists()

    @patch("erp_converter.converter.WordGenerator")
    def test_generate_document_failure(self, mock_gen_cls, tmp_path):
        converter = ProposalConverter()
        proposal = _make_proposal()

        mock_gen = MagicMock()
        mock_gen.generate.side_effect = Exception("write error")
        mock_gen_cls.return_value = mock_gen

        with pytest.raises(ConversionError, match="Failed to generate"):
            converter.generate_document(proposal, tmp_path / "fail.docx")


class TestConvertBatch:
    """Tests for batch conversion."""

    @patch.object(ProposalConverter, "convert")
    def test_batch_convert(self, mock_convert, tmp_path):
        converter = ProposalConverter()

        input_dir = tmp_path / "inputs"
        input_dir.mkdir()
        output_dir = tmp_path / "outputs"

        files = []
        for name in ["a.pdf", "b.pdf", "c.pdf"]:
            f = input_dir / name
            f.write_bytes(b"%PDF")
            files.append(f)

        mock_convert.side_effect = [
            output_dir / "a.docx",
            output_dir / "b.docx",
            output_dir / "c.docx",
        ]

        results = converter.convert_batch(files, output_dir)
        assert len(results) == 3
        assert mock_convert.call_count == 3
        assert output_dir.exists()

    @patch.object(ProposalConverter, "convert")
    def test_batch_convert_empty(self, mock_convert, tmp_path):
        converter = ProposalConverter()
        output_dir = tmp_path / "outputs"

        results = converter.convert_batch([], output_dir)
        assert results == []
        assert mock_convert.call_count == 0
        assert output_dir.exists()

    @patch.object(ProposalConverter, "convert")
    def test_batch_creates_output_dir(self, mock_convert, tmp_path):
        converter = ProposalConverter()
        output_dir = tmp_path / "new" / "nested" / "dir"

        converter.convert_batch([], output_dir)
        assert output_dir.exists()

    @patch.object(ProposalConverter, "convert")
    def test_batch_propagates_error(self, mock_convert, tmp_path):
        converter = ProposalConverter()
        mock_convert.side_effect = ConversionError("fail")

        input_file = tmp_path / "bad.pdf"
        input_file.write_bytes(b"%PDF")

        with pytest.raises(ConversionError):
            converter.convert_batch([input_file], tmp_path / "out")
