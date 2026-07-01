"""Main converter module orchestrating PDF-to-Word conversion."""

from pathlib import Path

from .extractor import DataExtractor
from .models import Proposal
from .pdf_parser import PDFParser
from .word_generator import WordGenerator


class ConversionError(Exception):
    """Raised when the conversion pipeline fails."""


class ProposalConverter:
    """Orchestrates the full PDF-to-Word conversion pipeline."""

    def __init__(self) -> None:
        self.extractor = DataExtractor()

    def convert(
        self,
        input_path: str | Path,
        output_path: str | Path | None = None,
    ) -> Path:
        """Convert an ERP proposal PDF to a Word document.

        Args:
            input_path: Path to the source PDF file.
            output_path: Path for the output .docx file.
                         Defaults to the same name with a .docx extension.

        Returns:
            Path to the generated Word document.
        """
        input_path = Path(input_path)
        if output_path is None:
            output_path = input_path.with_suffix(".docx")
        else:
            output_path = Path(output_path)

        proposal = self.extract_proposal(input_path)
        return self.generate_document(proposal, output_path)

    def extract_proposal(self, input_path: str | Path) -> Proposal:
        """Extract proposal data from a PDF file.

        Args:
            input_path: Path to the source PDF file.

        Returns:
            A Proposal object with extracted data.
        """
        input_path = Path(input_path)
        try:
            parser = PDFParser(input_path)
            text = parser.extract_full_text()
            tables = parser.extract_all_tables()
        except Exception as e:
            raise ConversionError(f"Failed to parse PDF: {e}") from e

        try:
            proposal = self.extractor.build_proposal(text, tables)
        except Exception as e:
            raise ConversionError(f"Failed to extract proposal data: {e}") from e

        return proposal

    def generate_document(
        self,
        proposal: Proposal,
        output_path: str | Path,
    ) -> Path:
        """Generate a Word document from a Proposal.

        Args:
            proposal: The proposal data to render.
            output_path: Path for the output .docx file.

        Returns:
            Path to the generated Word document.
        """
        output_path = Path(output_path)
        try:
            generator = WordGenerator(proposal)
            return generator.generate(output_path)
        except Exception as e:
            raise ConversionError(f"Failed to generate document: {e}") from e

    def convert_batch(
        self,
        input_paths: list[str | Path],
        output_dir: str | Path,
    ) -> list[Path]:
        """Convert multiple PDF files to Word documents.

        Args:
            input_paths: List of source PDF file paths.
            output_dir: Directory for output .docx files.

        Returns:
            List of paths to generated Word documents.
        """
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        results: list[Path] = []

        for input_path in input_paths:
            input_path = Path(input_path)
            output_path = output_dir / input_path.with_suffix(".docx").name
            result = self.convert(input_path, output_path)
            results.append(result)

        return results
