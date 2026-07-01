"""Tests for the data extraction module."""

import pytest

from erp_converter.extractor import DataExtractor


class TestExtractProposalNumber:
    """Tests for proposal number extraction."""

    def setup_method(self):
        self.extractor = DataExtractor()

    def test_proposal_hash_format(self):
        text = "Proposal #: PROP-2024-001\nDate: Jan 1"
        assert self.extractor.extract_proposal_number(text) == "PROP-2024-001"

    def test_proposal_colon_format(self):
        text = "Proposal: Q12345\nOther content"
        assert self.extractor.extract_proposal_number(text) == "Q12345"

    def test_quote_format(self):
        text = "Quote #: QT-9876\nDetails..."
        assert self.extractor.extract_proposal_number(text) == "QT-9876"

    def test_reference_format(self):
        text = "Reference: REF001\nBody text"
        assert self.extractor.extract_proposal_number(text) == "REF001"

    def test_ref_abbreviated(self):
        text = "Ref.: ABC-123\nMore text"
        assert self.extractor.extract_proposal_number(text) == "ABC-123"

    def test_no_match_returns_empty(self):
        text = "Some random content without any proposal number"
        assert self.extractor.extract_proposal_number(text) == ""

    def test_case_insensitive(self):
        text = "PROPOSAL #: TEST-001"
        assert self.extractor.extract_proposal_number(text) == "TEST-001"


class TestExtractDate:
    """Tests for date extraction."""

    def setup_method(self):
        self.extractor = DataExtractor()

    def test_date_slash_format(self):
        text = "Date: 01/15/2024\nMore content"
        assert self.extractor.extract_date(text) == "01/15/2024"

    def test_date_dash_format(self):
        text = "Date: 15-01-2024"
        assert self.extractor.extract_date(text) == "15-01-2024"

    def test_date_text_format(self):
        text = "Date: January 15, 2024\nContent"
        assert self.extractor.extract_date(text) == "January 15, 2024"

    def test_iso_format(self):
        text = "Created on 2024-01-15 by admin"
        assert self.extractor.extract_date(text) == "2024-01-15"

    def test_no_date_returns_empty(self):
        text = "No date information here"
        assert self.extractor.extract_date(text) == ""

    def test_date_without_colon(self):
        text = "Date 12/31/2023"
        assert self.extractor.extract_date(text) == "12/31/2023"


class TestExtractTitle:
    """Tests for title extraction."""

    def setup_method(self):
        self.extractor = DataExtractor()

    def test_proposal_in_title(self):
        text = "ERP Implementation Proposal\nDate: 2024-01-01\nBody"
        assert self.extractor.extract_title(text) == "ERP Implementation Proposal"

    def test_quote_in_title(self):
        text = "Software Licensing Quote\nMore text"
        assert self.extractor.extract_title(text) == "Software Licensing Quote"

    def test_erp_in_title(self):
        text = "Header Line\nERP System Upgrade Offer\nDetails"
        assert self.extractor.extract_title(text) == "ERP System Upgrade Offer"

    def test_fallback_title(self):
        text = "Short\nAlso short\nNo keywords"
        assert self.extractor.extract_title(text) == "ERP Proposal"

    def test_offer_keyword(self):
        text = "Commercial Offer for Enterprise System\nDetails follow"
        expected = "Commercial Offer for Enterprise System"
        assert self.extractor.extract_title(text) == expected

    def test_estimate_keyword(self):
        text = "Cost Estimate for ERP Platform\nSection 1"
        assert self.extractor.extract_title(text) == "Cost Estimate for ERP Platform"


class TestExtractCompanyInfo:
    """Tests for company information extraction."""

    def setup_method(self):
        self.extractor = DataExtractor()

    def test_vendor_block(self):
        text = (
            "From:\n"
            "Tech Solutions Inc.\n"
            "123 Main Street\n"
            "Phone: +1-555-0100\n"
            "info@techsolutions.com\n"
            "Contact: Jane Smith\n"
        )
        company = self.extractor.extract_company_info(text, "From")
        assert company.name == "Tech Solutions Inc."
        assert company.address == "123 Main Street"
        assert company.phone == "+1-555-0100"
        assert company.email == "info@techsolutions.com"
        assert company.contact_person == "Jane Smith"

    def test_client_block(self):
        text = "To:\nClient Corp\n456 Oak Ave\nTel: 555-9999\n"
        company = self.extractor.extract_company_info(text, "To")
        assert company.name == "Client Corp"
        assert company.phone == "555-9999"

    def test_no_match_returns_unknown(self):
        text = "Random text without labeled company info"
        company = self.extractor.extract_company_info(text, "From")
        assert company.name == "Unknown"

    def test_attn_contact(self):
        text = "Vendor:\nCompany X\nAttn: Bob Johnson\n"
        company = self.extractor.extract_company_info(text, "Vendor")
        assert company.contact_person == "Bob Johnson"

    def test_attention_contact(self):
        text = "Vendor:\nCompany Y\nAttention: Alice Brown\n"
        company = self.extractor.extract_company_info(text, "Vendor")
        assert company.contact_person == "Alice Brown"


class TestParseLineItemRow:
    """Tests for table row parsing."""

    def setup_method(self):
        self.extractor = DataExtractor()

    def test_valid_row_three_columns(self):
        row = ["ERP License", "10", "500.00"]
        item = self.extractor.parse_line_item_row(row)
        assert item is not None
        assert item.description == "ERP License"
        assert item.quantity == 10.0
        assert item.unit_price == 500.0
        assert item.discount_percent == 0.0

    def test_valid_row_with_discount(self):
        row = ["Module A", "5", "$1,000.00", "10"]
        item = self.extractor.parse_line_item_row(row)
        assert item is not None
        assert item.quantity == 5.0
        assert item.unit_price == 1000.0
        assert item.discount_percent == 10.0

    def test_too_few_columns_returns_none(self):
        row = ["Only description", "10"]
        assert self.extractor.parse_line_item_row(row) is None

    def test_non_numeric_quantity_returns_none(self):
        row = ["Item", "abc", "100"]
        assert self.extractor.parse_line_item_row(row) is None

    def test_zero_quantity_returns_none(self):
        row = ["Item", "0", "100"]
        assert self.extractor.parse_line_item_row(row) is None

    def test_negative_price_returns_none(self):
        row = ["Item", "5", "-100"]
        assert self.extractor.parse_line_item_row(row) is None

    def test_empty_cells_filtered(self):
        row = ["License", "", "3", "", "200.00"]
        item = self.extractor.parse_line_item_row(row)
        assert item is not None
        assert item.description == "License"
        assert item.quantity == 3.0
        assert item.unit_price == 200.0

    def test_none_cells_filtered(self):
        row = ["Service", None, "2", None, "150"]
        item = self.extractor.parse_line_item_row(row)
        assert item is not None
        assert item.quantity == 2.0

    def test_currency_symbol_stripped(self):
        row = ["Item", "1", "$2,500.00"]
        item = self.extractor.parse_line_item_row(row)
        assert item is not None
        assert item.unit_price == 2500.0

    def test_invalid_discount_defaults_to_zero(self):
        row = ["Item", "1", "100", "N/A"]
        item = self.extractor.parse_line_item_row(row)
        assert item is not None
        assert item.discount_percent == 0.0

    def test_all_empty_returns_none(self):
        row = ["", "", ""]
        assert self.extractor.parse_line_item_row(row) is None

    def test_all_none_returns_none(self):
        row = [None, None, None]
        assert self.extractor.parse_line_item_row(row) is None


class TestExtractSectionsFromTables:
    """Tests for section extraction from tables."""

    def setup_method(self):
        self.extractor = DataExtractor()

    def test_single_table_extraction(self):
        tables = [
            [
                ["Software Licenses", "Qty", "Price"],
                ["ERP Core", "1", "10000"],
                ["Module A", "3", "2000"],
            ]
        ]
        sections = self.extractor.extract_sections_from_tables(tables, "")
        assert len(sections) == 1
        assert len(sections[0].line_items) == 2
        assert sections[0].line_items[0].description == "ERP Core"

    def test_multiple_tables(self):
        tables = [
            [
                ["Software", "Qty", "Price"],
                ["License", "1", "5000"],
            ],
            [
                ["Services", "Qty", "Price"],
                ["Training", "5", "500"],
            ],
        ]
        sections = self.extractor.extract_sections_from_tables(tables, "")
        assert len(sections) == 2

    def test_empty_table_skipped(self):
        tables = [[], [["Header"], ["Only one row"]]]
        sections = self.extractor.extract_sections_from_tables(tables, "")
        assert len(sections) == 0

    def test_table_with_no_valid_items_skipped(self):
        tables = [
            [
                ["Description", "Qty", "Price"],
                ["Not a number", "abc", "xyz"],
            ]
        ]
        sections = self.extractor.extract_sections_from_tables(tables, "")
        assert len(sections) == 0

    def test_section_title_from_header(self):
        tables = [
            [
                ["Software Licenses", "Qty", "Price"],
                ["Core Module", "1", "5000"],
            ]
        ]
        sections = self.extractor.extract_sections_from_tables(tables, "")
        assert sections[0].title == "Software Licenses"

    def test_section_title_fallback_to_text(self):
        tables = [
            [
                ["Item", "Qty", "Price"],
                ["Widget", "1", "100"],
            ]
        ]
        sections = self.extractor.extract_sections_from_tables(
            tables, "Implementation details follow"
        )
        assert sections[0].title == "Implementation"


class TestExtractPaymentTerms:
    """Tests for payment terms extraction."""

    def setup_method(self):
        self.extractor = DataExtractor()

    def test_payment_terms_found(self):
        text = "Payment Terms: Net 30 days\n\nOther content"
        assert self.extractor.extract_payment_terms(text) == "Net 30 days"

    def test_terms_of_payment(self):
        text = "Terms of Payment: 50% upfront, 50% on delivery\n\nNotes"
        result = self.extractor.extract_payment_terms(text)
        assert "50% upfront" in result

    def test_no_payment_terms(self):
        text = "No payment info here"
        assert self.extractor.extract_payment_terms(text) == ""


class TestExtractValidity:
    """Tests for validity period extraction."""

    def setup_method(self):
        self.extractor = DataExtractor()

    def test_validity_found(self):
        text = "Validity: 45 days\nOther text"
        assert self.extractor.extract_validity(text) == 45

    def test_valid_for_format(self):
        text = "Valid for: 60 days from date of issue"
        assert self.extractor.extract_validity(text) == 60

    def test_expires_format(self):
        text = "Expires: 90 days after issue"
        assert self.extractor.extract_validity(text) == 90

    def test_default_validity(self):
        text = "No validity info"
        assert self.extractor.extract_validity(text) == 30


class TestExtractCurrency:
    """Tests for currency extraction."""

    def setup_method(self):
        self.extractor = DataExtractor()

    def test_usd_dollar_sign(self):
        text = "Total: $5,000.00"
        assert self.extractor.extract_currency(text) == "USD"

    def test_usd_text(self):
        text = "All prices in USD"
        assert self.extractor.extract_currency(text) == "USD"

    def test_eur_text(self):
        text = "Prices in EUR"
        assert self.extractor.extract_currency(text) == "EUR"

    def test_euro_text(self):
        text = "All amounts in Euro"
        assert self.extractor.extract_currency(text) == "EUR"

    def test_gbp_text(self):
        text = "Currency: GBP"
        assert self.extractor.extract_currency(text) == "GBP"

    def test_sar_text(self):
        text = "Amount: SAR 10,000"
        assert self.extractor.extract_currency(text) == "SAR"

    def test_aed_text(self):
        text = "Total AED 5000"
        assert self.extractor.extract_currency(text) == "AED"

    def test_default_currency(self):
        text = "No currency symbols"
        assert self.extractor.extract_currency(text) == "USD"


class TestExtractNotes:
    """Tests for notes extraction."""

    def setup_method(self):
        self.extractor = DataExtractor()

    def test_notes_found(self):
        text = "Notes: Delivery within 4 weeks\n\nEnd"
        assert self.extractor.extract_notes(text) == "Delivery within 4 weeks"

    def test_remarks_found(self):
        text = "Remarks: Subject to change\n\nFooter"
        assert self.extractor.extract_notes(text) == "Subject to change"

    def test_no_notes(self):
        text = "Just body content"
        assert self.extractor.extract_notes(text) == ""


class TestParseNumber:
    """Tests for the _parse_number utility."""

    def setup_method(self):
        self.extractor = DataExtractor()

    def test_plain_number(self):
        assert self.extractor._parse_number("100") == 100.0

    def test_decimal_number(self):
        assert self.extractor._parse_number("99.99") == 99.99

    def test_currency_symbol(self):
        assert self.extractor._parse_number("$1,500.00") == 1500.0

    def test_euro_symbol(self):
        assert self.extractor._parse_number("\u20ac2000") == 2000.0

    def test_commas_stripped(self):
        assert self.extractor._parse_number("1,234,567.89") == 1234567.89

    def test_empty_raises(self):
        with pytest.raises(ValueError):
            self.extractor._parse_number("")

    def test_non_numeric_raises(self):
        with pytest.raises(ValueError):
            self.extractor._parse_number("abc")


class TestBuildProposal:
    """Tests for the full build_proposal pipeline."""

    def setup_method(self):
        self.extractor = DataExtractor()

    def test_build_proposal_full(self):
        text = (
            "ERP Implementation Proposal\n"
            "Proposal #: PROP-2024-100\n"
            "Date: 2024-03-15\n"
            "From:\n"
            "VendorCo\n"
            "To:\n"
            "ClientCo\n"
            "Payment Terms: Net 30\n\n"
            "Validity: 45 days\n"
            "Total: $10,000\n"
            "Notes: Prices subject to change\n\n"
        )
        tables = [
            [
                ["Software Licenses", "Qty", "Price"],
                ["Core ERP", "1", "8000"],
                ["Add-on Module", "2", "1000"],
            ]
        ]
        proposal = self.extractor.build_proposal(text, tables)

        assert proposal.title == "ERP Implementation Proposal"
        assert proposal.proposal_number == "PROP-2024-100"
        assert proposal.date == "2024-03-15"
        assert proposal.currency == "USD"
        assert proposal.validity_days == 45
        assert proposal.payment_terms == "Net 30"
        assert "subject to change" in proposal.notes.lower()
        assert len(proposal.sections) == 1
        assert proposal.grand_total == 10000.0

    def test_build_proposal_minimal(self):
        text = "Some text without structured data"
        tables = []
        proposal = self.extractor.build_proposal(text, tables)

        assert proposal.title == "ERP Proposal"
        assert proposal.proposal_number == ""
        assert proposal.sections == []
        assert proposal.grand_total == 0.0
