from datetime import date
from decimal import Decimal
import importlib.util
from pathlib import Path
import sys
import unittest

PATH = Path(__file__).parents[1] / "custom_components/net_billing_saldo/core.py"
SPEC = importlib.util.spec_from_file_location("unknown_age_core", PATH)
core = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
sys.modules[SPEC.name] = core
SPEC.loader.exec_module(core)


class UnknownAgeTests(unittest.TestCase):
    def test_simple_invoice_anchor_does_not_invent_expiry(self):
        ledger = core.DepositLedger(list(core.lots_from_balance(Decimal("100"), date(2026, 1, 1))))
        self.assertEqual(ledger.expire(date(2030, 1, 1)), Decimal("0"))
        self.assertEqual(ledger.balance, Decimal("100"))


if __name__ == "__main__":
    unittest.main()
