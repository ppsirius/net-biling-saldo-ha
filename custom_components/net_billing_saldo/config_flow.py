"""Configuration flow."""

from __future__ import annotations

from datetime import date

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers import selector

from .const import (
    CONF_ANNUAL_EXPORT_KWH,
    CONF_ANNUAL_IMPORT_KWH,
    CONF_BALANCE_DATE,
    CONF_DAY_DISTRIBUTION_PRICE,
    CONF_DAY_ENERGY_PRICE,
    CONF_DAY_IMPORT_SENSOR,
    CONF_DAY_SHARE,
    CONF_EXPORT_SENSOR,
    CONF_IMPORT_SENSOR,
    CONF_INITIAL_BALANCE,
    CONF_MONTHLY_FIXED_COST,
    CONF_NIGHT_DISTRIBUTION_PRICE,
    CONF_NIGHT_ENERGY_PRICE,
    CONF_NIGHT_IMPORT_SENSOR,
    CONF_OTHER_VARIABLE_PRICE,
    DEFAULTS,
    DOMAIN,
)


def _number(default: float) -> selector.NumberSelector:
    return selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=0, max=10000, step=0.0001, mode=selector.NumberSelectorMode.BOX
        )
    )


class NetBillingSaldoConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    @staticmethod
    def async_get_options_flow(config_entry):
        return NetBillingSaldoOptionsFlow(config_entry)

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            if user_input[CONF_IMPORT_SENSOR] == user_input[CONF_EXPORT_SENSOR]:
                errors["base"] = "same_sensor"
            elif bool(user_input.get(CONF_DAY_IMPORT_SENSOR)) != bool(
                user_input.get(CONF_NIGHT_IMPORT_SENSOR)
            ):
                errors["base"] = "both_zone_sensors_required"
            elif not user_input.get("confirm_rcem"):
                errors["base"] = "rcem_required"
            elif not user_input.get("confirm_tariff"):
                errors["base"] = "tariff_confirmation_required"
            else:
                clean = dict(user_input)
                clean.pop("confirm_rcem", None)
                clean.pop("confirm_tariff", None)
                return self.async_create_entry(title="Net billing saldo", data=clean)

        schema = vol.Schema(
            {
                vol.Required(CONF_IMPORT_SENSOR): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="sensor")
                ),
                vol.Required(CONF_EXPORT_SENSOR): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="sensor")
                ),
                vol.Optional(CONF_DAY_IMPORT_SENSOR): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="sensor")
                ),
                vol.Optional(CONF_NIGHT_IMPORT_SENSOR): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="sensor")
                ),
                vol.Required(CONF_INITIAL_BALANCE, default=0.0): _number(0),
                vol.Required(CONF_BALANCE_DATE, default=date.today().isoformat()): selector.DateSelector(),
                vol.Required(CONF_DAY_ENERGY_PRICE, default=DEFAULTS[CONF_DAY_ENERGY_PRICE]): _number(0),
                vol.Required(CONF_NIGHT_ENERGY_PRICE, default=DEFAULTS[CONF_NIGHT_ENERGY_PRICE]): _number(0),
                vol.Required(CONF_DAY_DISTRIBUTION_PRICE, default=DEFAULTS[CONF_DAY_DISTRIBUTION_PRICE]): _number(0),
                vol.Required(CONF_NIGHT_DISTRIBUTION_PRICE, default=DEFAULTS[CONF_NIGHT_DISTRIBUTION_PRICE]): _number(0),
                vol.Required(CONF_OTHER_VARIABLE_PRICE, default=DEFAULTS[CONF_OTHER_VARIABLE_PRICE]): _number(0),
                vol.Required(CONF_MONTHLY_FIXED_COST, default=DEFAULTS[CONF_MONTHLY_FIXED_COST]): _number(0),
                vol.Required(CONF_DAY_SHARE, default=DEFAULTS[CONF_DAY_SHARE]): selector.NumberSelector(
                    selector.NumberSelectorConfig(min=0, max=1, step=0.01)
                ),
                vol.Required(CONF_ANNUAL_IMPORT_KWH, default=0): _number(0),
                vol.Required(CONF_ANNUAL_EXPORT_KWH, default=0): _number(0),
                vol.Required("confirm_rcem", default=False): selector.BooleanSelector(),
                vol.Required("confirm_tariff", default=False): selector.BooleanSelector(),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)


class NetBillingSaldoOptionsFlow(config_entries.OptionsFlow):
    """Allow correcting tariff assumptions without recreating the entry."""

    def __init__(self, config_entry) -> None:
        self._entry = config_entry

    async def async_step_init(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)
        current = dict(self._entry.data) | dict(self._entry.options)
        schema = vol.Schema(
            {
                vol.Required(key, default=current.get(key, DEFAULTS[key])): _number(0)
                for key in (
                    CONF_DAY_ENERGY_PRICE,
                    CONF_NIGHT_ENERGY_PRICE,
                    CONF_DAY_DISTRIBUTION_PRICE,
                    CONF_NIGHT_DISTRIBUTION_PRICE,
                    CONF_OTHER_VARIABLE_PRICE,
                    CONF_MONTHLY_FIXED_COST,
                    CONF_ANNUAL_IMPORT_KWH,
                    CONF_ANNUAL_EXPORT_KWH,
                )
            }
            | {
                vol.Required(
                    CONF_DAY_SHARE,
                    default=current.get(CONF_DAY_SHARE, DEFAULTS[CONF_DAY_SHARE]),
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(min=0, max=1, step=0.01)
                )
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
