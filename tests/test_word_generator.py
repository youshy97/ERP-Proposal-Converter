"""Tests for the Word document generation module."""

from pathlib import Path

from docx import Document

from erp_converter.models import CompanyInfo, LineItem, Proposal, Section
from erp_converter.word_generator import WordGenerator


def _make_proposal(**kwargs) -> Proposal:
    """Helper to create a Proposal with sensible defaults."""
    defaults = dict(
        title="Test Proposal",
        proposal_number="TP-001",
        date="2024-01-01",
        vendor=CompanyInfo(
            name="Vendor Inc.",
            address="100 Vendor St",
            phone="555-1000",
            email="sales@vendor.com",
            contact_person="Alice",
        ),
        client=CompanyInfo(
            name="Client LLC",
            address="200 Client Ave",
            phone="555-2000",
            email="buyer@client.com",
            contact_person="Bob",
        ),
        sections=[
            Section(
                title="Software",
                line_items=[
                    LineItem(description="ERP Core", quantity=1, unit_price=10000.0),
                    LineItem(
                        description="Module A",
                        quantity=3,
                        unit_price=2000.0,
                        discount_percent=10.0,
                    ),
                ],
            ),
        ],
        notes="Test notes",
        payment_terms="Net 30",
        validity_days=45,
        currency="USD",
    )
    defaults.update(kwargs)
    return Proposal(**defaults)


class TestWordGeneratorInit:
    """Tests for WordGenerator initialization."""

    def test_init_creates_document(self):
        proposal = _make_proposal()
        gen = WordGenerator(proposal)
        assert gen.document is not None
        assert gen.proposal is proposal

    def test_default_font_applied(self):
        proposal = _make_proposal()
        gen = WordGenerator(proposal)
        style = gen.document.styles["Normal"]
        assert style.font.name == "Calibri"


class TestAddHeader:
    """Tests for the header section."""

    def test_header_added(self):
        proposal = _make_proposal()
        gen = WordGenerator(proposal)
        gen.add_header()

        paragraphs = gen.document.paragraphs
        assert any("Test Proposal" in p.text for p in paragraphs)

    def test_metadata_in_header(self):
        proposal = _make_proposal()
        gen = WordGenerator(proposal)
        gen.add_header()

        full_text = "\n".join(p.text for p in gen.document.paragraphs)
        assert "TP-001" in full_text
        assert "2024-01-01" in full_text
        assert "USD" in full_text

    def test_header_no_proposal_number(self):
        proposal = _make_proposal(proposal_number="")
        gen = WordGenerator(proposal)
        gen.add_header()

        full_text = "\n".join(p.text for p in gen.document.paragraphs)
        assert "Proposal #" not in full_text


class TestAddCompanyInfo:
    """Tests for company info section."""

    def test_company_info_added(self):
        proposal = _make_proposal()
        gen = WordGenerator(proposal)
        gen.add_company_info()

        tables = gen.document.tables
        assert len(tables) == 1
        table = tables[0]
        cell_text = table.cell(0, 0).text
        assert "Vendor Inc." in cell_text

    def test_client_info_in_second_column(self):
        proposal = _make_proposal()
        gen = WordGenerator(proposal)
        gen.add_company_info()

        table = gen.document.tables[0]
        cell_text = table.cell(0, 1).text
        assert "Client LLC" in cell_text

    def test_contact_details_included(self):
        proposal = _make_proposal()
        gen = WordGenerator(proposal)
        gen.add_company_info()

        table = gen.document.tables[0]
        vendor_text = table.cell(0, 0).text
        assert "Alice" in vendor_text
        assert "555-1000" in vendor_text
        assert "sales@vendor.com" in vendor_text

    def test_minimal_company_info(self):
        proposal = _make_proposal(
            vendor=CompanyInfo(name="MinVendor"),
            client=CompanyInfo(name="MinClient"),
        )
        gen = WordGenerator(proposal)
        gen.add_company_info()

        table = gen.document.tables[0]
        assert "MinVendor" in table.cell(0, 0).text
        assert "MinClient" in table.cell(0, 1).text


class TestAddSection:
    """Tests for section rendering."""

    def test_section_heading(self):
        proposal = _make_proposal()
        gen = WordGenerator(proposal)
        section = proposal.sections[0]
        gen.add_section(section)

        headings = [
            p for p in gen.document.paragraphs if p.style.name.startswith("Heading")
        ]
        assert any("Software" in h.text for h in headings)

    def test_section_table_rows(self):
        proposal = _make_proposal()
        gen = WordGenerator(proposal)
        section = proposal.sections[0]
        gen.add_section(section)

        tables = gen.document.tables
        assert len(tables) == 1
        table = tables[0]
        # header + 2 items + total = 4 rows
        assert len(table.rows) == 4

    def test_section_table_headers(self):
        proposal = _make_proposal()
        gen = WordGenerator(proposal)
        section = proposal.sections[0]
        gen.add_section(section)

        table = gen.document.tables[0]
        headers = [table.rows[0].cells[i].text for i in range(5)]
        assert "Description" in headers
        assert "Qty" in headers
        assert "Unit Price" in headers

    def test_section_item_values(self):
        proposal = _make_proposal()
        gen = WordGenerator(proposal)
        section = proposal.sections[0]
        gen.add_section(section)

        table = gen.document.tables[0]
        assert table.rows[1].cells[0].text == "ERP Core"
        assert table.rows[1].cells[1].text == "1"

    def test_section_total_row(self):
        proposal = _make_proposal()
        gen = WordGenerator(proposal)
        section = proposal.sections[0]
        gen.add_section(section)

        table = gen.document.tables[0]
        last_row = table.rows[-1]
        assert "Section Total" in last_row.cells[0].text


class TestAddSummary:
    """Tests for the summary section."""

    def test_summary_grand_total(self):
        proposal = _make_proposal()
        gen = WordGenerator(proposal)
        gen.add_summary()

        full_text = "\n".join(p.text for p in gen.document.paragraphs)
        assert "Grand Total" in full_text

    def test_summary_line_items_count(self):
        proposal = _make_proposal()
        gen = WordGenerator(proposal)
        gen.add_summary()

        full_text = "\n".join(p.text for p in gen.document.paragraphs)
        assert "Total Line Items" in full_text


class TestAddTerms:
    """Tests for terms section."""

    def test_terms_added(self):
        proposal = _make_proposal()
        gen = WordGenerator(proposal)
        gen.add_terms()

        full_text = "\n".join(p.text for p in gen.document.paragraphs)
        assert "Net 30" in full_text
        assert "45 days" in full_text

    def test_no_terms_when_empty(self):
        proposal = _make_proposal(payment_terms="", validity_days=0)
        gen = WordGenerator(proposal)
        gen.add_terms()

        headings = [
            p for p in gen.document.paragraphs if p.style.name.startswith("Heading")
        ]
        assert not any("Terms" in h.text for h in headings)


class TestAddNotes:
    """Tests for the notes section."""

    def test_notes_added(self):
        proposal = _make_proposal(notes="Important note here")
        gen = WordGenerator(proposal)
        gen.add_notes()

        full_text = "\n".join(p.text for p in gen.document.paragraphs)
        assert "Important note here" in full_text

    def test_no_notes_when_empty(self):
        proposal = _make_proposal(notes="")
        gen = WordGenerator(proposal)
        gen.add_notes()

        headings = [
            p for p in gen.document.paragraphs if p.style.name.startswith("Heading")
        ]
        assert not any("Notes" in h.text for h in headings)


class TestGenerate:
    """Tests for full document generation."""

    def test_generate_creates_file(self, tmp_path):
        proposal = _make_proposal()
        gen = WordGenerator(proposal)
        output = tmp_path / "output.docx"
        result = gen.generate(output)

        assert result == output
        assert output.exists()
        assert output.stat().st_size > 0

    def test_generate_creates_parent_dirs(self, tmp_path):
        proposal = _make_proposal()
        gen = WordGenerator(proposal)
        output = tmp_path / "subdir" / "nested" / "output.docx"
        result = gen.generate(output)

        assert result.exists()

    def test_generated_file_is_valid_docx(self, tmp_path):
        proposal = _make_proposal()
        gen = WordGenerator(proposal)
        output = tmp_path / "test.docx"
        gen.generate(output)

        doc = Document(str(output))
        full_text = "\n".join(p.text for p in doc.paragraphs)
        assert "Test Proposal" in full_text
        assert "TP-001" in full_text

    def test_generate_multiple_sections(self, tmp_path):
        sections = [
            Section(
                title="Software",
                line_items=[LineItem("Lic", 1, 1000.0)],
            ),
            Section(
                title="Services",
                line_items=[LineItem("Training", 5, 200.0)],
            ),
            Section(
                title="Support",
                line_items=[LineItem("Annual Support", 1, 3000.0)],
            ),
        ]
        proposal = _make_proposal(sections=sections)
        gen = WordGenerator(proposal)
        output = tmp_path / "multi.docx"
        gen.generate(output)

        doc = Document(str(output))
        # Company info table + 3 section tables = 4 tables
        assert len(doc.tables) == 4

    def test_generate_string_path(self, tmp_path):
        proposal = _make_proposal()
        gen = WordGenerator(proposal)
        output = str(tmp_path / "string_path.docx")
        result = gen.generate(output)
        assert Path(result).exists()


class TestFormatCurrency:
    """Tests for currency formatting."""

    def test_usd_format(self):
        proposal = _make_proposal(currency="USD")
        gen = WordGenerator(proposal)
        assert gen._format_currency(1234.56) == "$1,234.56"

    def test_eur_format(self):
        proposal = _make_proposal(currency="EUR")
        gen = WordGenerator(proposal)
        assert gen._format_currency(1000.0) == "\u20ac1,000.00"

    def test_gbp_format(self):
        proposal = _make_proposal(currency="GBP")
        gen = WordGenerator(proposal)
        assert gen._format_currency(500.0) == "\u00a3500.00"

    def test_sar_format(self):
        proposal = _make_proposal(currency="SAR")
        gen = WordGenerator(proposal)
        assert gen._format_currency(7500.0) == "SAR 7,500.00"

    def test_aed_format(self):
        proposal = _make_proposal(currency="AED")
        gen = WordGenerator(proposal)
        assert gen._format_currency(3000.0) == "AED 3,000.00"

    def test_unknown_currency_defaults_to_dollar(self):
        proposal = _make_proposal(currency="XYZ")
        gen = WordGenerator(proposal)
        assert gen._format_currency(100.0) == "$100.00"

    def test_zero_amount(self):
        proposal = _make_proposal(currency="USD")
        gen = WordGenerator(proposal)
        assert gen._format_currency(0.0) == "$0.00"

    def test_large_amount(self):
        proposal = _make_proposal(currency="USD")
        gen = WordGenerator(proposal)
        assert gen._format_currency(1234567.89) == "$1,234,567.89"
