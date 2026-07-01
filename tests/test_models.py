"""Tests for the data models module."""

import pytest

from erp_converter.models import CompanyInfo, LineItem, Proposal, Section


class TestLineItem:
    """Tests for LineItem data model."""

    def test_subtotal_calculation(self):
        item = LineItem(description="ERP License", quantity=10, unit_price=500.0)
        assert item.subtotal == 5000.0

    def test_subtotal_fractional_quantity(self):
        item = LineItem(description="Consulting Hours", quantity=2.5, unit_price=200.0)
        assert item.subtotal == 500.0

    def test_discount_amount_zero(self):
        item = LineItem(
            description="Module", quantity=1, unit_price=1000.0, discount_percent=0.0
        )
        assert item.discount_amount == 0.0

    def test_discount_amount_nonzero(self):
        item = LineItem(
            description="Module", quantity=2, unit_price=1000.0, discount_percent=10.0
        )
        assert item.discount_amount == 200.0

    def test_total_without_discount(self):
        item = LineItem(description="Widget", quantity=5, unit_price=100.0)
        assert item.total == 500.0

    def test_total_with_discount(self):
        item = LineItem(
            description="Widget",
            quantity=5,
            unit_price=100.0,
            discount_percent=20.0,
        )
        assert item.total == 400.0

    def test_total_with_100_percent_discount(self):
        item = LineItem(
            description="Free Item",
            quantity=3,
            unit_price=50.0,
            discount_percent=100.0,
        )
        assert item.total == 0.0

    def test_zero_quantity(self):
        item = LineItem(description="Nothing", quantity=0, unit_price=100.0)
        assert item.subtotal == 0.0
        assert item.total == 0.0

    def test_zero_unit_price(self):
        item = LineItem(description="Complimentary", quantity=5, unit_price=0.0)
        assert item.subtotal == 0.0
        assert item.total == 0.0

    def test_default_discount_is_zero(self):
        item = LineItem(description="Item", quantity=1, unit_price=10.0)
        assert item.discount_percent == 0.0

    def test_large_values(self):
        item = LineItem(
            description="Enterprise License",
            quantity=1000,
            unit_price=9999.99,
            discount_percent=5.0,
        )
        expected_subtotal = 1000 * 9999.99
        expected_discount = expected_subtotal * 0.05
        assert item.subtotal == pytest.approx(expected_subtotal)
        assert item.total == pytest.approx(expected_subtotal - expected_discount)


class TestSection:
    """Tests for Section data model."""

    def test_empty_section_total(self):
        section = Section(title="Empty")
        assert section.total == 0.0

    def test_section_with_items(self):
        items = [
            LineItem(description="A", quantity=2, unit_price=100.0),
            LineItem(description="B", quantity=1, unit_price=300.0),
        ]
        section = Section(title="Software", line_items=items)
        assert section.total == 500.0

    def test_section_with_discounted_items(self):
        items = [
            LineItem(
                description="A", quantity=10, unit_price=100.0, discount_percent=10.0
            ),
            LineItem(
                description="B", quantity=5, unit_price=200.0, discount_percent=5.0
            ),
        ]
        section = Section(title="Services", line_items=items)
        expected = (10 * 100 * 0.9) + (5 * 200 * 0.95)
        assert section.total == pytest.approx(expected)

    def test_section_default_line_items(self):
        section = Section(title="Test")
        assert section.line_items == []

    def test_section_title(self):
        section = Section(title="Implementation Services")
        assert section.title == "Implementation Services"


class TestCompanyInfo:
    """Tests for CompanyInfo data model."""

    def test_minimal_company(self):
        company = CompanyInfo(name="Acme Corp")
        assert company.name == "Acme Corp"
        assert company.address == ""
        assert company.phone == ""
        assert company.email == ""
        assert company.contact_person == ""

    def test_full_company_info(self):
        company = CompanyInfo(
            name="Tech Solutions Inc.",
            address="123 Main St, City, State 12345",
            phone="+1-555-123-4567",
            email="info@techsolutions.com",
            contact_person="John Doe",
        )
        assert company.name == "Tech Solutions Inc."
        assert company.address == "123 Main St, City, State 12345"
        assert company.phone == "+1-555-123-4567"
        assert company.email == "info@techsolutions.com"
        assert company.contact_person == "John Doe"


class TestProposal:
    """Tests for Proposal data model."""

    def _make_proposal(self, sections=None):
        return Proposal(
            title="ERP Implementation Proposal",
            proposal_number="PROP-001",
            date="2024-01-15",
            vendor=CompanyInfo(name="Vendor Co"),
            client=CompanyInfo(name="Client Co"),
            sections=sections or [],
        )

    def test_grand_total_empty(self):
        proposal = self._make_proposal()
        assert proposal.grand_total == 0.0

    def test_grand_total_multiple_sections(self):
        sections = [
            Section(
                title="Software",
                line_items=[
                    LineItem(description="License", quantity=10, unit_price=100.0),
                ],
            ),
            Section(
                title="Services",
                line_items=[
                    LineItem(description="Setup", quantity=1, unit_price=5000.0),
                    LineItem(description="Training", quantity=5, unit_price=200.0),
                ],
            ),
        ]
        proposal = self._make_proposal(sections=sections)
        assert proposal.grand_total == pytest.approx(7000.0)

    def test_total_line_items_count(self):
        sections = [
            Section(
                title="A",
                line_items=[
                    LineItem(description="1", quantity=1, unit_price=1.0),
                    LineItem(description="2", quantity=1, unit_price=1.0),
                ],
            ),
            Section(
                title="B",
                line_items=[
                    LineItem(description="3", quantity=1, unit_price=1.0),
                ],
            ),
        ]
        proposal = self._make_proposal(sections=sections)
        assert proposal.total_line_items == 3

    def test_total_line_items_empty(self):
        proposal = self._make_proposal()
        assert proposal.total_line_items == 0

    def test_default_values(self):
        proposal = self._make_proposal()
        assert proposal.notes == ""
        assert proposal.payment_terms == ""
        assert proposal.validity_days == 30
        assert proposal.currency == "USD"

    def test_custom_values(self):
        proposal = Proposal(
            title="Test",
            proposal_number="Q-100",
            date="2024-06-01",
            vendor=CompanyInfo(name="V"),
            client=CompanyInfo(name="C"),
            notes="Special notes",
            payment_terms="Net 60",
            validity_days=60,
            currency="EUR",
        )
        assert proposal.notes == "Special notes"
        assert proposal.payment_terms == "Net 60"
        assert proposal.validity_days == 60
        assert proposal.currency == "EUR"
