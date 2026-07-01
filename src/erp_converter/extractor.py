"""Data extraction module for parsing structured data from raw PDF content."""

import re
from typing import Optional

from .models import CompanyInfo, LineItem, Proposal, Section


class ExtractionError(Exception):
    """Raised when data extraction fails."""


class DataExtractor:
    """Extracts structured proposal data from raw text and tables."""

    PROPOSAL_NUMBER_PATTERNS = [
        r"Proposal\s*[#:]\s*:?\s*([A-Z0-9\-]+)",
        r"Quote\s*[#:]\s*:?\s*([A-Z0-9\-]+)",
        r"Reference\s*[#:]\s*:?\s*([A-Z0-9\-]+)",
        r"Ref\s*\.?\s*:\s*([A-Z0-9\-]+)",
    ]

    DATE_PATTERNS = [
        r"Date\s*:?\s*(\d{1,2}[/\-]\d{1,2}[/\-]\d{2,4})",
        r"Date\s*:?\s*(\w+\s+\d{1,2},?\s+\d{4})",
        r"(\d{4}-\d{2}-\d{2})",
    ]

    SECTION_KEYWORDS = [
        "software",
        "license",
        "hardware",
        "services",
        "implementation",
        "training",
        "support",
        "maintenance",
        "consulting",
        "customization",
        "integration",
        "hosting",
        "subscription",
    ]

    def extract_proposal_number(self, text: str) -> str:
        """Extract the proposal/quote number from text."""
        for pattern in self.PROPOSAL_NUMBER_PATTERNS:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(1).strip()
        return ""

    def extract_date(self, text: str) -> str:
        """Extract the proposal date from text."""
        for pattern in self.DATE_PATTERNS:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(1).strip()
        return ""

    def extract_title(self, text: str) -> str:
        """Extract the proposal title from text."""
        lines = text.strip().split("\n")
        for line in lines[:10]:
            line = line.strip()
            if len(line) > 10 and any(
                kw in line.lower()
                for kw in ["proposal", "quote", "erp", "offer", "estimate"]
            ):
                return line
        return "ERP Proposal"

    def extract_company_info(self, text: str, label: str) -> CompanyInfo:
        """Extract company information from a labeled text block.

        Args:
            text: The full text to search.
            label: The label preceding the company info (e.g. 'From', 'To',
                   'Vendor', 'Client', 'Bill To', 'Prepared For').
        """
        pattern = rf"{label}\s*:?\s*\n((?:.+\n?){{1,6}})"
        match = re.search(pattern, text, re.IGNORECASE)
        if not match:
            return CompanyInfo(name="Unknown")

        block = match.group(1).strip()
        lines = [ln.strip() for ln in block.split("\n") if ln.strip()]

        name = lines[0] if lines else "Unknown"
        address = lines[1] if len(lines) > 1 else ""
        phone = ""
        email = ""
        contact = ""

        for line in lines:
            phone_match = re.search(
                r"(?:Phone|Tel|Ph)\s*:?\s*([\d\s\-\+\(\)]+)", line, re.IGNORECASE
            )
            if phone_match:
                phone = phone_match.group(1).strip()
            email_match = re.search(r"[\w.\-+]+@[\w.\-]+\.\w+", line)
            if email_match:
                email = email_match.group(0)
            contact_match = re.search(
                r"(?:Contact|Attn|Attention)\s*:?\s*(.+)", line, re.IGNORECASE
            )
            if contact_match:
                contact = contact_match.group(1).strip()

        return CompanyInfo(
            name=name,
            address=address,
            phone=phone,
            email=email,
            contact_person=contact,
        )

    def parse_line_item_row(self, row: list[Optional[str]]) -> Optional[LineItem]:
        """Parse a table row into a LineItem if it contains valid data.

        Expected columns: description, quantity, unit_price[, discount].
        """
        cleaned = [cell.strip() if cell else "" for cell in row]
        cleaned = [c for c in cleaned if c]

        if len(cleaned) < 3:
            return None

        description = cleaned[0]
        try:
            quantity = self._parse_number(cleaned[1])
            unit_price = self._parse_number(cleaned[2])
        except (ValueError, IndexError):
            return None

        if quantity <= 0 or unit_price < 0:
            return None

        discount = 0.0
        if len(cleaned) >= 4:
            try:
                discount = self._parse_number(cleaned[3])
            except ValueError:
                discount = 0.0

        return LineItem(
            description=description,
            quantity=quantity,
            unit_price=unit_price,
            discount_percent=discount,
        )

    def extract_sections_from_tables(
        self,
        tables: list[list[list[Optional[str]]]],
        text: str,
    ) -> list[Section]:
        """Extract sections and line items from parsed tables."""
        sections: list[Section] = []

        for table in tables:
            if not table or len(table) < 2:
                continue

            header_row = table[0]
            section_title = self._detect_section_title(header_row, text)
            items: list[LineItem] = []

            for row in table[1:]:
                item = self.parse_line_item_row(row)
                if item is not None:
                    items.append(item)

            if items:
                sections.append(Section(title=section_title, line_items=items))

        return sections

    def extract_payment_terms(self, text: str) -> str:
        """Extract payment terms from proposal text."""
        pattern = r"(?:Payment\s+Terms?|Terms?\s+of\s+Payment)\s*:?\s*(.+?)(?:\n\n|\Z)"
        match = re.search(pattern, text, re.IGNORECASE | re.DOTALL)
        if match:
            return match.group(1).strip()
        return ""

    def extract_validity(self, text: str) -> int:
        """Extract proposal validity period in days."""
        pattern = r"(?:Valid(?:ity)?|Expires?)\s*(?:for)?\s*:?\s*(\d+)\s*days?"
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return int(match.group(1))
        return 30

    def extract_currency(self, text: str) -> str:
        """Extract the currency used in the proposal."""
        currencies = {
            "USD": [r"\$", r"USD", r"US\s*Dollar"],
            "EUR": [r"\u20ac", r"EUR", r"Euro"],
            "GBP": [r"\u00a3", r"GBP", r"Pound"],
            "SAR": [r"SAR", r"Saudi\s*Riyal"],
            "AED": [r"AED", r"Dirham"],
        }
        for code, patterns in currencies.items():
            for pattern in patterns:
                if re.search(pattern, text, re.IGNORECASE):
                    return code
        return "USD"

    def extract_notes(self, text: str) -> str:
        """Extract notes/remarks from proposal text."""
        pattern = r"(?:Notes?|Remarks?)\s*:?\s*(.+?)(?:\n\n|\Z)"
        match = re.search(pattern, text, re.IGNORECASE | re.DOTALL)
        if match:
            return match.group(1).strip()
        return ""

    def build_proposal(
        self,
        text: str,
        tables: list[list[list[Optional[str]]]],
    ) -> Proposal:
        """Build a complete Proposal object from extracted text and tables."""
        vendor = self.extract_company_info(text, r"(?:From|Vendor|Prepared\s+By)")
        client = self.extract_company_info(
            text, r"(?:To|Client|Bill\s+To|Prepared\s+For)"
        )
        sections = self.extract_sections_from_tables(tables, text)

        return Proposal(
            title=self.extract_title(text),
            proposal_number=self.extract_proposal_number(text),
            date=self.extract_date(text),
            vendor=vendor,
            client=client,
            sections=sections,
            notes=self.extract_notes(text),
            payment_terms=self.extract_payment_terms(text),
            validity_days=self.extract_validity(text),
            currency=self.extract_currency(text),
        )

    @staticmethod
    def _parse_number(value: str) -> float:
        """Parse a numeric string, stripping currency symbols and commas."""
        cleaned = re.sub(r"[^\d.\-]", "", value)
        if not cleaned:
            raise ValueError(f"Cannot parse number: {value!r}")
        return float(cleaned)

    def _detect_section_title(
        self,
        header_row: list[Optional[str]],
        full_text: str,
    ) -> str:
        """Detect a section title from the table header or surrounding text."""
        if header_row:
            first_cell = (header_row[0] or "").strip().lower()
            for keyword in self.SECTION_KEYWORDS:
                if keyword in first_cell:
                    return first_cell.title()

        for keyword in self.SECTION_KEYWORDS:
            pattern = rf"\b({keyword}\w*)\b"
            match = re.search(pattern, full_text, re.IGNORECASE)
            if match:
                return match.group(1).title()

        return "General"
