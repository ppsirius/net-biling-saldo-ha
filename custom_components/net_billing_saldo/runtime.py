"""Runtime calculation state shared by Home Assistant entities."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from .const import (
    CONF_DAY_DISTRIBUTION_PRICE,
    CONF_DAY_ENERGY_PRICE,
    CONF_DAY_SHARE,
    CONF_INITIAL_BALANCE,
    CONF_MONTHLY_FIXED_COST,
    CONF_NIGHT_DISTRIBUTION_PRICE,
    CONF_NIGHT_ENERGY_PRICE,
    CONF_OTHER_VARIABLE_PRICE,
    DEFAULTS,
)
from .core import DepositLedger, G12Tariff, PurchasingPower, lots_from_balance, purchasing_power


def decimal_config(data: dict, key: str) -> Decimal:
    return Decimal(str(data.get(key, DEFAULTS.get(key, 0))))


@dataclass(slots=True)
class RuntimeState:
    ledger: DepositLedger
    tariff: G12Tariff
    day_share: Decimal

    @classmethod
    def from_config(cls, data: dict) -> "RuntimeState":
        balance = decimal_config(data, CONF_INITIAL_BALANCE)
        anchor = date.fromisoformat(data.get("balance_date", date.today().isoformat()))
        return cls(
            ledger=DepositLedger(list(lots_from_balance(balance, anchor))),
            tariff=G12Tariff(
                day_energy=decimal_config(data, CONF_DAY_ENERGY_PRICE),
                night_energy=decimal_config(data, CONF_NIGHT_ENERGY_PRICE),
                day_distribution=decimal_config(data, CONF_DAY_DISTRIBUTION_PRICE),
                night_distribution=decimal_config(data, CONF_NIGHT_DISTRIBUTION_PRICE),
                other_variable=decimal_config(data, CONF_OTHER_VARIABLE_PRICE),
                monthly_fixed=decimal_config(data, CONF_MONTHLY_FIXED_COST),
            ),
            day_share=decimal_config(data, CONF_DAY_SHARE),
        )

    @property
    def power(self) -> PurchasingPower:
        return purchasing_power(self.ledger.balance, self.tariff, self.day_share)
