"""PSE RCEm publication parser with correction provenance."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from html.parser import HTMLParser
import re

RCEM_URL = "https://www.pse.pl/oire/rcem-rynkowa-miesieczna-cena-energii-elektrycznej"

MONTHS = {
    "styczeń": 1, "luty": 2, "marzec": 3, "kwiecień": 4,
    "maj": 5, "czerwiec": 6, "lipiec": 7, "sierpień": 8,
    "wrzesień": 9, "październik": 10, "listopad": 11, "grudzień": 12,
}


@dataclass(frozen=True, slots=True)
class RcemPrice:
    period: date
    value_pln_per_mwh: Decimal
    published_on: date
    corrected: bool
    source: str = RCEM_URL


class _TableRows(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.in_cell = False
        self.in_row = False
        self.cell: list[str] = []
        self.row: list[str] = []
        self.rows: list[list[str]] = []

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.in_row = True
            self.row = []
        elif self.in_row and tag in ("td", "th"):
            self.in_cell = True
            self.cell = []

    def handle_data(self, data):
        if self.in_cell:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.in_cell:
            value = " ".join("".join(self.cell).replace("\xa0", " ").split())
            self.row.append(value)
            self.in_cell = False
        elif tag == "tr" and self.in_row:
            self.rows.append(self.row)
            self.in_row = False


def _decimal(text: str) -> Decimal | None:
    candidate = text.strip().replace(" ", "").replace(",", ".")
    try:
        return Decimal(candidate)
    except InvalidOperation:
        return None


def _date(text: str) -> date | None:
    match = re.fullmatch(r"(\d{1,2})\.(\d{1,2})\.(\d{4})", text.strip())
    return date(int(match[3]), int(match[2]), int(match[1])) if match else None


def parse_rcem_html(html: str) -> dict[date, RcemPrice]:
    """Parse all PSE tables; a valid corrected price supersedes the original."""
    parser = _TableRows()
    parser.feed(html)
    year: int | None = None
    month: int | None = None
    result: dict[date, RcemPrice] = {}
    for row in parser.rows:
        cells = [cell.strip() for cell in row if cell.strip()]
        if len(cells) == 1 and re.fullmatch(r"20\d{2}", cells[0]):
            year = int(cells[0])
            month = None
            continue
        if len(cells) == 1 and cells[0].lower() in MONTHS:
            month = MONTHS[cells[0].lower()]
            continue
        if year is None or month is None or len(cells) < 3:
            continue
        label = cells[0].lower().replace("*", "").strip()
        if label not in ("rcem", "skorygowana rcem"):
            continue
        value = _decimal(cells[1])
        published = _date(cells[2])
        if value is None or published is None:
            continue
        period = date(year, month, 1)
        corrected = label.startswith("skorygowana")
        if period not in result or corrected:
            result[period] = RcemPrice(period, value, published, corrected)
    if not result:
        raise ValueError("PSE page did not contain any recognizable RCEm rows")
    return result


async def async_fetch_rcem(session) -> dict[date, RcemPrice]:
    async with session.get(RCEM_URL, timeout=30) as response:
        response.raise_for_status()
        return parse_rcem_html(await response.text())
