from datetime import date
from decimal import Decimal
import importlib.util
from pathlib import Path
import unittest

CORE_PATH = Path(__file__).parents[1] / "custom_components/net_billing_saldo/core.py"
SPEC = importlib.util.spec_from_file_location("net_billing_core", CORE_PATH)
core = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
import sys
sys.modules[SPEC.name] = core
SPEC.loader.exec_module(core)

DepositLedger = core.DepositLedger
DepositLot = core.DepositLot
G12Tariff = core.G12Tariff
Usage = core.Usage
estimate_invoice = core.estimate_invoice
purchasing_power = core.purchasing_power


class CoreTests(unittest.TestCase):
    def setUp(self):
        self.tariff = G12Tariff(
            day_energy=Decimal("0.70"),
            night_energy=Decimal("0.40"),
            day_distribution=Decimal("0.50"),
            night_distribution=Decimal("0.10"),
            other_variable=Decimal("0.05"),
            monthly_fixed=Decimal("40"),
        )

    def test_deposit_covers_only_active_energy(self):
        ledger = DepositLedger([DepositLot(date(2026, 1, 1), Decimal("100"))])
        result = estimate_invoice(ledger, Usage(Decimal("100"), Decimal("50")), self.tariff)
        self.assertEqual(result.active_energy, Decimal("90.00"))
        self.assertEqual(result.covered_from_deposit, Decimal("90.00"))
        self.assertEqual(result.uncovered_energy, Decimal("0.00"))
        self.assertEqual(result.cash_due, Decimal("102.50"))
        self.assertEqual(result.closing_deposit, Decimal("10.00"))

    def test_fifo_and_uncovered_energy(self):
        ledger = DepositLedger([
            DepositLot(date(2026, 2, 1), Decimal("20")),
            DepositLot(date(2026, 1, 1), Decimal("10")),
        ])
        covered, uncovered = ledger.debit_energy(Decimal("25"))
        self.assertEqual(covered, Decimal("25"))
        self.assertEqual(uncovered, Decimal("0"))
        self.assertEqual(ledger.lots[0].assigned_on, date(2026, 2, 1))
        self.assertEqual(ledger.lots[0].amount, Decimal("5"))

    def test_export_credit_applies_uplift_once(self):
        ledger = DepositLedger()
        credited = ledger.credit_export(Decimal("100"), Decimal("400"), date(2026, 7, 1))
        self.assertEqual(credited, Decimal("49.200"))

    def test_expiry(self):
        ledger = DepositLedger([
            DepositLot(date(2025, 6, 1), Decimal("20")),
            DepositLot(date(2025, 7, 1), Decimal("30")),
        ])
        self.assertEqual(ledger.expire(date(2026, 6, 1)), Decimal("20"))
        self.assertEqual(ledger.balance, Decimal("30"))

    def test_purchasing_power_separates_cash_cost(self):
        result = purchasing_power(Decimal("70"), self.tariff, Decimal("0.6"))
        self.assertEqual(result.day_kwh, Decimal("100"))
        self.assertEqual(result.night_kwh, Decimal("175"))
        self.assertEqual(result.cash_cost_per_day_kwh, Decimal("0.55"))
        self.assertEqual(result.total_cost_per_day_kwh, Decimal("1.25"))


if __name__ == "__main__":
    unittest.main()
