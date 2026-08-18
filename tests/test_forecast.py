from datetime import date
from decimal import Decimal
import importlib.util
from pathlib import Path
import sys
import types
import unittest

PACKAGE = types.ModuleType("forecast_test_package")
PACKAGE.__path__ = []
sys.modules[PACKAGE.__name__] = PACKAGE
base = Path(__file__).parents[1] / "custom_components/net_billing_saldo"
for module_name in ("core", "forecast"):
    spec = importlib.util.spec_from_file_location(
        f"{PACKAGE.__name__}.{module_name}", base / f"{module_name}.py"
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    assert spec and spec.loader
    spec.loader.exec_module(module)

core = sys.modules[f"{PACKAGE.__name__}.core"]
forecast = sys.modules[f"{PACKAGE.__name__}.forecast"]


class ForecastTests(unittest.TestCase):
    def setUp(self):
        self.tariff = core.G12Tariff(
            Decimal("0.7"), Decimal("0.4"), Decimal("0.5"), Decimal("0.1"),
            Decimal("0.05"), Decimal("40")
        )

    def test_export_is_credited_in_following_month(self):
        assumptions = [
            forecast.MonthlyAssumption(date(2026, 9, 1), Decimal("0"), Decimal("100"), Decimal("400"), Decimal("0.5")),
            forecast.MonthlyAssumption(date(2026, 10, 1), Decimal("0"), Decimal("0"), Decimal("400"), Decimal("0.5")),
        ]
        result = forecast.forecast_scenario("base", core.DepositLedger(), self.tariff, assumptions)
        self.assertEqual(result.months[0].export_credit, Decimal("0"))
        self.assertEqual(result.months[1].export_credit, Decimal("49.200"))
        self.assertEqual(result.closing_deposit, Decimal("49.200"))

    def test_scenario_order(self):
        assumptions = forecast.annual_assumptions(
            date(2026, 8, 1), Decimal("4000"), Decimal("4000"), Decimal("300"), Decimal("0.6")
        )
        results = forecast.three_scenarios(
            core.DepositLedger([core.DepositLot(date(2026, 8, 1), Decimal("500"))]),
            self.tariff,
            assumptions,
        )
        self.assertGreater(results["pessimistic"].total_cash_due, results["optimistic"].total_cash_due)
        self.assertLess(results["pessimistic"].closing_deposit, results["optimistic"].closing_deposit)


if __name__ == "__main__":
    unittest.main()
