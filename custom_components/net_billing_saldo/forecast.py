"""Local, deterministic twelve-month forecast scenarios."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from .core import DepositLedger, G12Tariff, Usage, estimate_invoice


@dataclass(frozen=True, slots=True)
class MonthlyAssumption:
    period: date
    import_kwh: Decimal
    export_kwh: Decimal
    rcem_pln_per_mwh: Decimal
    day_share: Decimal


@dataclass(frozen=True, slots=True)
class MonthlyForecast:
    period: date
    import_kwh: Decimal
    export_kwh: Decimal
    opening_deposit: Decimal
    export_credit: Decimal
    active_energy_cost: Decimal
    distribution_and_fixed_cost: Decimal
    cash_due: Decimal
    closing_deposit: Decimal
    expired_deposit: Decimal


@dataclass(frozen=True, slots=True)
class ScenarioForecast:
    name: str
    months: tuple[MonthlyForecast, ...]
    zero_balance_date: date | None
    total_cash_due: Decimal
    closing_deposit: Decimal
    total_expired: Decimal


def forecast_scenario(
    name: str,
    ledger: DepositLedger,
    tariff: G12Tariff,
    assumptions: list[MonthlyAssumption],
    import_multiplier: Decimal = Decimal("1"),
    export_multiplier: Decimal = Decimal("1"),
) -> ScenarioForecast:
    """Forecast sequentially; export becomes spendable in the following month."""
    simulated = DepositLedger(list(ledger.lots))
    rows: list[MonthlyForecast] = []
    pending_export: tuple[Decimal, Decimal] | None = None
    zero_date: date | None = None
    total_cash = Decimal("0")
    total_expired = Decimal("0")

    for item in assumptions:
        expired = simulated.expire(item.period)
        total_expired += expired
        opening = simulated.balance
        credited = Decimal("0")
        if pending_export is not None:
            exported_kwh, price = pending_export
            credited = simulated.credit_export(exported_kwh, price, item.period)

        imported = item.import_kwh * import_multiplier
        exported = item.export_kwh * export_multiplier
        day = imported * item.day_share
        invoice = estimate_invoice(
            simulated, Usage(day, imported - day), tariff, Decimal("1")
        )
        non_energy = (
            invoice.day_distribution
            + invoice.night_distribution
            + invoice.other_variable
            + invoice.fixed_costs
        )
        total_cash += invoice.cash_due
        if zero_date is None and invoice.closing_deposit == 0 and invoice.uncovered_energy > 0:
            zero_date = item.period
        rows.append(
            MonthlyForecast(
                period=item.period,
                import_kwh=imported,
                export_kwh=exported,
                opening_deposit=opening,
                export_credit=credited,
                active_energy_cost=invoice.active_energy,
                distribution_and_fixed_cost=non_energy,
                cash_due=invoice.cash_due,
                closing_deposit=invoice.closing_deposit,
                expired_deposit=expired,
            )
        )
        pending_export = (exported, item.rcem_pln_per_mwh)

    return ScenarioForecast(
        name=name,
        months=tuple(rows),
        zero_balance_date=zero_date,
        total_cash_due=total_cash,
        closing_deposit=simulated.balance,
        total_expired=total_expired,
    )


# Normalized local fallback shapes. Users provide annual grid import/export;
# these weights only distribute it between months and sum exactly to one.
IMPORT_WEIGHTS = (
    Decimal("0.11"), Decimal("0.10"), Decimal("0.09"), Decimal("0.075"),
    Decimal("0.065"), Decimal("0.06"), Decimal("0.06"), Decimal("0.06"),
    Decimal("0.07"), Decimal("0.085"), Decimal("0.105"), Decimal("0.12"),
)
EXPORT_WEIGHTS = (
    Decimal("0.025"), Decimal("0.045"), Decimal("0.085"), Decimal("0.12"),
    Decimal("0.145"), Decimal("0.155"), Decimal("0.15"), Decimal("0.125"),
    Decimal("0.08"), Decimal("0.045"), Decimal("0.02"), Decimal("0.005"),
)


def _add_month(year: int, month: int, offset: int) -> date:
    index = year * 12 + month - 1 + offset
    return date(index // 12, index % 12 + 1, 1)


def annual_assumptions(
    start: date,
    annual_import_kwh: Decimal,
    annual_export_kwh: Decimal,
    rcem_pln_per_mwh: Decimal,
    day_share: Decimal,
) -> list[MonthlyAssumption]:
    """Create twelve local fallback assumptions beginning next month."""
    result = []
    for offset in range(1, 13):
        period = _add_month(start.year, start.month, offset)
        weight_index = period.month - 1
        result.append(
            MonthlyAssumption(
                period,
                annual_import_kwh * IMPORT_WEIGHTS[weight_index],
                annual_export_kwh * EXPORT_WEIGHTS[weight_index],
                rcem_pln_per_mwh,
                day_share,
            )
        )
    return result


def three_scenarios(
    ledger: DepositLedger,
    tariff: G12Tariff,
    assumptions: list[MonthlyAssumption],
) -> dict[str, ScenarioForecast]:
    return {
        "pessimistic": forecast_scenario(
            "pessimistic", ledger, tariff, assumptions, Decimal("1.10"), Decimal("0.85")
        ),
        "base": forecast_scenario("base", ledger, tariff, assumptions),
        "optimistic": forecast_scenario(
            "optimistic", ledger, tariff, assumptions, Decimal("0.90"), Decimal("1.15")
        ),
    }
