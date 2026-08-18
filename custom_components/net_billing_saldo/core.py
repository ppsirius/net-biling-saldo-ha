"""Pure accounting domain for Polish RCEm net billing.

This module deliberately has no Home Assistant imports. Monetary arithmetic uses
Decimal and keeps full precision until presentation/invoice boundaries.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Iterable

ZERO = Decimal("0")
UPLIFT = Decimal("1.23")


def money(value: Decimal) -> Decimal:
    """Round a presentation value to grosze."""
    return value.quantize(Decimal("0.01"))


@dataclass(frozen=True, slots=True)
class DepositLot:
    """One monthly deposit tranche, consumed oldest-first."""

    assigned_on: date
    amount: Decimal
    source: str = "invoice"

    @property
    def expires_on(self) -> date | None:
        if self.source == "invoice_anchor_age_unknown":
            return None
        year = self.assigned_on.year + (self.assigned_on.month + 11) // 12
        month = (self.assigned_on.month + 11) % 12 + 1
        # Deposit is usable for 12 months from assignment. Monthly lots use the
        # first day of their assignment month, so expiry is the next year's month.
        return date(year, month, 1)


@dataclass(slots=True)
class DepositLedger:
    """Auditable FIFO deposit ledger."""

    lots: list[DepositLot] = field(default_factory=list)

    @property
    def balance(self) -> Decimal:
        return sum((lot.amount for lot in self.lots), ZERO)

    def credit_export(
        self, exported_kwh: Decimal, rcem_pln_per_mwh: Decimal, assigned_on: date
    ) -> Decimal:
        value = exported_kwh / Decimal("1000") * rcem_pln_per_mwh * UPLIFT
        if value > ZERO:
            self.lots.append(DepositLot(assigned_on, value, "estimated_export"))
            self.lots.sort(key=lambda lot: lot.assigned_on)
        return value

    def debit_energy(self, liability: Decimal) -> tuple[Decimal, Decimal]:
        """Consume eligible active-energy liability; return covered, uncovered."""
        remaining = max(liability, ZERO)
        covered = ZERO
        new_lots: list[DepositLot] = []
        for lot in sorted(self.lots, key=lambda item: item.assigned_on):
            used = min(lot.amount, remaining)
            covered += used
            remaining -= used
            rest = lot.amount - used
            if rest > ZERO:
                new_lots.append(DepositLot(lot.assigned_on, rest, lot.source))
        self.lots = new_lots
        return covered, remaining

    def expire(self, on_date: date) -> Decimal:
        expired = sum(
            (
                lot.amount
                for lot in self.lots
                if lot.expires_on is not None and lot.expires_on <= on_date
            ),
            ZERO,
        )
        self.lots = [
            lot
            for lot in self.lots
            if lot.expires_on is None or lot.expires_on > on_date
        ]
        return expired


@dataclass(frozen=True, slots=True)
class G12Tariff:
    """Gross rates used for a transparent G12 estimate."""

    day_energy: Decimal
    night_energy: Decimal
    day_distribution: Decimal
    night_distribution: Decimal
    other_variable: Decimal = ZERO
    monthly_fixed: Decimal = ZERO


@dataclass(frozen=True, slots=True)
class Usage:
    day_kwh: Decimal
    night_kwh: Decimal

    @property
    def total_kwh(self) -> Decimal:
        return self.day_kwh + self.night_kwh


@dataclass(frozen=True, slots=True)
class InvoiceEstimate:
    active_energy: Decimal
    covered_from_deposit: Decimal
    uncovered_energy: Decimal
    day_distribution: Decimal
    night_distribution: Decimal
    other_variable: Decimal
    fixed_costs: Decimal
    cash_due: Decimal
    closing_deposit: Decimal


def estimate_invoice(
    ledger: DepositLedger, usage: Usage, tariff: G12Tariff, months: Decimal = Decimal("1")
) -> InvoiceEstimate:
    """Estimate an invoice without pretending distribution can use the deposit."""
    active = usage.day_kwh * tariff.day_energy + usage.night_kwh * tariff.night_energy
    covered, uncovered = ledger.debit_energy(active)
    day_distribution = usage.day_kwh * tariff.day_distribution
    night_distribution = usage.night_kwh * tariff.night_distribution
    other = usage.total_kwh * tariff.other_variable
    fixed = tariff.monthly_fixed * months
    cash_due = uncovered + day_distribution + night_distribution + other + fixed
    return InvoiceEstimate(
        active_energy=active,
        covered_from_deposit=covered,
        uncovered_energy=uncovered,
        day_distribution=day_distribution,
        night_distribution=night_distribution,
        other_variable=other,
        fixed_costs=fixed,
        cash_due=cash_due,
        closing_deposit=ledger.balance,
    )


@dataclass(frozen=True, slots=True)
class PurchasingPower:
    day_kwh: Decimal
    night_kwh: Decimal
    profiled_kwh: Decimal
    cash_cost_per_day_kwh: Decimal
    cash_cost_per_night_kwh: Decimal
    total_cost_per_day_kwh: Decimal
    total_cost_per_night_kwh: Decimal


def purchasing_power(
    balance: Decimal, tariff: G12Tariff, day_share: Decimal
) -> PurchasingPower:
    """Show how many active-energy kWh saldo buys and unavoidable cash costs."""
    day_share = min(max(day_share, ZERO), Decimal("1"))
    night_share = Decimal("1") - day_share
    blended = tariff.day_energy * day_share + tariff.night_energy * night_share
    day_kwh = balance / tariff.day_energy if tariff.day_energy > ZERO else ZERO
    night_kwh = balance / tariff.night_energy if tariff.night_energy > ZERO else ZERO
    profiled = balance / blended if blended > ZERO else ZERO
    day_cash = tariff.day_distribution + tariff.other_variable
    night_cash = tariff.night_distribution + tariff.other_variable
    return PurchasingPower(
        day_kwh=day_kwh,
        night_kwh=night_kwh,
        profiled_kwh=profiled,
        cash_cost_per_day_kwh=day_cash,
        cash_cost_per_night_kwh=night_cash,
        total_cost_per_day_kwh=tariff.day_energy + day_cash,
        total_cost_per_night_kwh=tariff.night_energy + night_cash,
    )


def lots_from_balance(balance: Decimal, anchored_on: date) -> Iterable[DepositLot]:
    """Create a simple-mode lot while keeping its unknown history explicit."""
    if balance > ZERO:
        yield DepositLot(anchored_on, balance, "invoice_anchor_age_unknown")
