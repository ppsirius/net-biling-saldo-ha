from datetime import date
from decimal import Decimal
import importlib.util
from pathlib import Path
import sys
import unittest

PATH = Path(__file__).parents[1] / "custom_components/net_billing_saldo/pse.py"
SPEC = importlib.util.spec_from_file_location("net_billing_pse", PATH)
pse = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
sys.modules[SPEC.name] = pse
SPEC.loader.exec_module(pse)


class PseParserTests(unittest.TestCase):
    def test_correction_supersedes_original(self):
        html = """
        <table><tr><th colspan='4'>2026</th></tr>
        <tr><td colspan='4'><strong>luty</strong></td></tr>
        <tr><td>RCEm</td><td>339,01</td><td>11.03.2026</td><td>-</td></tr>
        <tr><td>skorygowana RCEm*</td><td>331,39</td><td>11.06.2026</td><td>-2,25</td></tr>
        </table>
        """
        result = pse.parse_rcem_html(html)[date(2026, 2, 1)]
        self.assertEqual(result.value_pln_per_mwh, Decimal("331.39"))
        self.assertEqual(result.published_on, date(2026, 6, 11))
        self.assertTrue(result.corrected)

    def test_missing_correction_keeps_original(self):
        html = """
        <table><tr><th>2025</th></tr><tr><td>grudzień</td></tr>
        <tr><td>RCEm</td><td>466,08</td><td>11.01.2026</td><td>-</td></tr>
        <tr><td>skorygowana RCEm*</td><td>-</td><td>-</td><td>-</td></tr></table>
        """
        result = pse.parse_rcem_html(html)[date(2025, 12, 1)]
        self.assertEqual(result.value_pln_per_mwh, Decimal("466.08"))
        self.assertFalse(result.corrected)


if __name__ == "__main__":
    unittest.main()
