"""Word document generation module for producing .docx output from proposals."""

from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt, RGBColor

from .models import Proposal, Section


class GenerationError(Exception):
    """Raised when document generation fails."""


class WordGenerator:
    """Generates Word documents from Proposal data."""

    DEFAULT_FONT = "Calibri"
    HEADER_COLOR = RGBColor(0x1F, 0x49, 0x7D)
    TABLE_HEADER_COLOR = RGBColor(0xD6, 0xE4, 0xF0)

    def __init__(self, proposal: Proposal) -> None:
        self.proposal = proposal
        self.document = Document()
        self._setup_styles()

    def _setup_styles(self) -> None:
        """Configure default document styles."""
        style = self.document.styles["Normal"]
        font = style.font
        font.name = self.DEFAULT_FONT
        font.size = Pt(11)

    def add_header(self) -> None:
        """Add the proposal title and metadata header."""
        title = self.document.add_heading(self.proposal.title, level=0)
        title.alignment = WD_ALIGN_PARAGRAPH.CENTER

        meta_lines = []
        if self.proposal.proposal_number:
            meta_lines.append(f"Proposal #: {self.proposal.proposal_number}")
        if self.proposal.date:
            meta_lines.append(f"Date: {self.proposal.date}")
        if self.proposal.currency:
            meta_lines.append(f"Currency: {self.proposal.currency}")

        if meta_lines:
            p = self.document.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            for line in meta_lines:
                run = p.add_run(line + "\n")
                run.font.size = Pt(10)
                run.font.color.rgb = RGBColor(0x66, 0x66, 0x66)

    def add_company_info(self) -> None:
        """Add vendor and client information side by side."""
        table = self.document.add_table(rows=1, cols=2)
        table.alignment = WD_TABLE_ALIGNMENT.CENTER

        vendor_cell = table.cell(0, 0)
        self._add_company_block(vendor_cell, "From", self.proposal.vendor)

        client_cell = table.cell(0, 1)
        self._add_company_block(client_cell, "To", self.proposal.client)

        self.document.add_paragraph()

    def _add_company_block(self, cell, label: str, company) -> None:
        """Add company info to a table cell."""
        p = cell.paragraphs[0]
        run = p.add_run(f"{label}:\n")
        run.bold = True
        run.font.size = Pt(10)

        details = [company.name]
        if company.address:
            details.append(company.address)
        if company.contact_person:
            details.append(f"Contact: {company.contact_person}")
        if company.phone:
            details.append(f"Phone: {company.phone}")
        if company.email:
            details.append(f"Email: {company.email}")

        for detail in details:
            run = p.add_run(f"{detail}\n")
            run.font.size = Pt(10)

    def add_section(self, section: Section) -> None:
        """Add a proposal section with its line items table."""
        self.document.add_heading(section.title, level=2)

        headers = ["Description", "Qty", "Unit Price", "Discount %", "Total"]
        table = self.document.add_table(rows=1, cols=len(headers))
        table.style = "Light Grid Accent 1"
        table.alignment = WD_TABLE_ALIGNMENT.CENTER

        header_row = table.rows[0]
        for i, header in enumerate(headers):
            cell = header_row.cells[i]
            cell.text = header
            for paragraph in cell.paragraphs:
                for run in paragraph.runs:
                    run.bold = True
                    run.font.size = Pt(10)

        for item in section.line_items:
            row = table.add_row()
            row.cells[0].text = item.description
            row.cells[1].text = str(item.quantity)
            row.cells[2].text = self._format_currency(item.unit_price)
            row.cells[3].text = f"{item.discount_percent}%"
            row.cells[4].text = self._format_currency(item.total)

        total_row = table.add_row()
        total_row.cells[0].text = "Section Total"
        for paragraph in total_row.cells[0].paragraphs:
            for run in paragraph.runs:
                run.bold = True
        total_row.cells[4].text = self._format_currency(section.total)
        for paragraph in total_row.cells[4].paragraphs:
            for run in paragraph.runs:
                run.bold = True

    def add_summary(self) -> None:
        """Add the grand total and summary information."""
        self.document.add_heading("Summary", level=2)

        p = self.document.add_paragraph()
        run = p.add_run(
            f"Grand Total: {self._format_currency(self.proposal.grand_total)}"
        )
        run.bold = True
        run.font.size = Pt(14)
        run.font.color.rgb = self.HEADER_COLOR

        p = self.document.add_paragraph()
        p.add_run(f"Total Line Items: {self.proposal.total_line_items}").font.size = Pt(
            10
        )

    def add_terms(self) -> None:
        """Add payment terms and validity."""
        if self.proposal.payment_terms or self.proposal.validity_days:
            self.document.add_heading("Terms & Conditions", level=2)

            if self.proposal.payment_terms:
                p = self.document.add_paragraph()
                run = p.add_run("Payment Terms: ")
                run.bold = True
                p.add_run(self.proposal.payment_terms)

            p = self.document.add_paragraph()
            run = p.add_run("Validity: ")
            run.bold = True
            p.add_run(f"{self.proposal.validity_days} days")

    def add_notes(self) -> None:
        """Add notes/remarks section if present."""
        if self.proposal.notes:
            self.document.add_heading("Notes", level=2)
            self.document.add_paragraph(self.proposal.notes)

    def generate(self, output_path: str | Path) -> Path:
        """Generate the complete Word document.

        Returns the path to the generated file.
        """
        output_path = Path(output_path)

        self.add_header()
        self.add_company_info()

        for section in self.proposal.sections:
            self.add_section(section)

        self.add_summary()
        self.add_terms()
        self.add_notes()

        try:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            self.document.save(str(output_path))
        except Exception as e:
            raise GenerationError(f"Failed to save document: {e}") from e

        return output_path

    def _format_currency(self, amount: float) -> str:
        """Format a number as currency."""
        symbols = {
            "USD": "$",
            "EUR": "\u20ac",
            "GBP": "\u00a3",
            "SAR": "SAR ",
            "AED": "AED ",
        }
        symbol = symbols.get(self.proposal.currency, "$")
        return f"{symbol}{amount:,.2f}"
