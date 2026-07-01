"""Data models for ERP proposal content."""

from dataclasses import dataclass, field


@dataclass
class LineItem:
    """A single line item in the proposal."""

    description: str
    quantity: float
    unit_price: float
    discount_percent: float = 0.0

    @property
    def subtotal(self) -> float:
        """Calculate subtotal before discount."""
        return self.quantity * self.unit_price

    @property
    def discount_amount(self) -> float:
        """Calculate discount amount."""
        return self.subtotal * (self.discount_percent / 100.0)

    @property
    def total(self) -> float:
        """Calculate total after discount."""
        return self.subtotal - self.discount_amount


@dataclass
class Section:
    """A section of the proposal (e.g., 'Software Licenses', 'Services')."""

    title: str
    line_items: list[LineItem] = field(default_factory=list)

    @property
    def total(self) -> float:
        """Calculate the total for this section."""
        return sum(item.total for item in self.line_items)


@dataclass
class CompanyInfo:
    """Company information extracted from the proposal."""

    name: str
    address: str = ""
    phone: str = ""
    email: str = ""
    contact_person: str = ""


@dataclass
class Proposal:
    """Complete ERP proposal data."""

    title: str
    proposal_number: str
    date: str
    vendor: CompanyInfo
    client: CompanyInfo
    sections: list[Section] = field(default_factory=list)
    notes: str = ""
    payment_terms: str = ""
    validity_days: int = 30
    currency: str = "USD"

    @property
    def grand_total(self) -> float:
        """Calculate the grand total across all sections."""
        return sum(section.total for section in self.sections)

    @property
    def total_line_items(self) -> int:
        """Count total line items across all sections."""
        return sum(len(section.line_items) for section in self.sections)
