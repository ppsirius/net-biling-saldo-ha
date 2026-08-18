"""Read configured meters and calculate transparent current estimates."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    CONF_ANNUAL_EXPORT_KWH,
    CONF_ANNUAL_IMPORT_KWH,
    CONF_BALANCE_DATE,
    CONF_DAY_IMPORT_SENSOR,
    CONF_EXPORT_SENSOR,
    CONF_IMPORT_SENSOR,
    CONF_INITIAL_BALANCE,
    CONF_NIGHT_IMPORT_SENSOR,
    DOMAIN,
)
from .core import DepositLedger, Usage, estimate_invoice, purchasing_power
from .pse import async_fetch_rcem
from .forecast import annual_assumptions, three_scenarios
from .runtime import RuntimeState

STORAGE_VERSION = 1


class SaldoCoordinator(DataUpdateCoordinator[dict]):
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(
            hass,
            logger=__import__("logging").getLogger(__name__),
            name=DOMAIN,
            update_interval=timedelta(minutes=5),
        )
        self.entry = entry
        self.runtime = RuntimeState.from_config(dict(entry.data) | dict(entry.options))
        self.store = Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}")
        self.persisted: dict | None = None

    async def async_record_invoice(self, balance: str, invoice_date: str) -> None:
        """Create an auditable checkpoint and re-anchor cumulative meters."""
        parsed_balance = Decimal(balance)
        parsed_date = date.fromisoformat(invoice_date)
        imported = self._read_energy(self.entry.data[CONF_IMPORT_SENSOR])
        exported = self._read_energy(self.entry.data[CONF_EXPORT_SENSOR])
        day_imported = (
            self._read_energy(self.entry.data[CONF_DAY_IMPORT_SENSOR])
            if self.entry.data.get(CONF_DAY_IMPORT_SENSOR)
            else None
        )
        night_imported = (
            self._read_energy(self.entry.data[CONF_NIGHT_IMPORT_SENSOR])
            if self.entry.data.get(CONF_NIGHT_IMPORT_SENSOR)
            else None
        )
        persisted = await self.store.async_load() or {}
        reconciliations = list(persisted.get("reconciliations", []))
        reconciliations.append(
            {
                "invoice_date": parsed_date.isoformat(),
                "confirmed_balance": str(parsed_balance),
                "predicted_balance": str(self.data.get("balance", "0") if self.data else "0"),
            }
        )
        await self.store.async_save(
            {
                "base_import": str(imported),
                "base_day_import": str(day_imported) if day_imported is not None else None,
                "base_night_import": str(night_imported) if night_imported is not None else None,
                "last_export": str(exported),
                "monthly_exports": {},
                "rcem_prices": persisted.get("rcem_prices", {}),
                "rcem_fetched_on": persisted.get("rcem_fetched_on"),
                "reconciliations": reconciliations,
            }
        )
        new_data = dict(self.entry.data)
        new_data[CONF_INITIAL_BALANCE] = float(parsed_balance)
        new_data[CONF_BALANCE_DATE] = parsed_date.isoformat()
        self.hass.config_entries.async_update_entry(self.entry, data=new_data)
        await self.hass.config_entries.async_reload(self.entry.entry_id)

    def _read_energy(self, entity_id: str) -> Decimal:
        state = self.hass.states.get(entity_id)
        if state is None or state.state in ("unknown", "unavailable"):
            raise UpdateFailed(f"Energy sensor {entity_id} is unavailable")
        try:
            value = Decimal(state.state)
        except InvalidOperation as err:
            raise UpdateFailed(f"Energy sensor {entity_id} is not numeric") from err
        unit = state.attributes.get("unit_of_measurement", "kWh")
        if unit == "Wh":
            value /= Decimal("1000")
        elif unit == "MWh":
            value *= Decimal("1000")
        elif unit != "kWh":
            raise UpdateFailed(f"Unsupported energy unit {unit} on {entity_id}")
        return value

    async def _async_update_data(self) -> dict:
        if self.persisted is None:
            self.persisted = await self.store.async_load() or {}

        imported = self._read_energy(self.entry.data[CONF_IMPORT_SENSOR])
        exported = self._read_energy(self.entry.data[CONF_EXPORT_SENSOR])
        day_imported = (
            self._read_energy(self.entry.data[CONF_DAY_IMPORT_SENSOR])
            if self.entry.data.get(CONF_DAY_IMPORT_SENSOR)
            else None
        )
        night_imported = (
            self._read_energy(self.entry.data[CONF_NIGHT_IMPORT_SENSOR])
            if self.entry.data.get(CONF_NIGHT_IMPORT_SENSOR)
            else None
        )
        base_import = Decimal(self.persisted.get("base_import", str(imported)))
        last_export = Decimal(self.persisted.get("last_export", str(exported)))

        # A decreasing lifetime sensor means it reset/replaced. Re-anchor rather
        # than creating negative consumption and make the condition visible.
        direct_zones = day_imported is not None and night_imported is not None
        base_day = Decimal(
            str(self.persisted.get("base_day_import") or day_imported or "0")
        )
        base_night = Decimal(
            str(self.persisted.get("base_night_import") or night_imported or "0")
        )
        reset_detected = (
            imported < base_import
            or exported < last_export
            or (direct_zones and (day_imported < base_day or night_imported < base_night))
        )
        if imported < base_import:
            base_import = imported
        if exported < last_export:
            last_export = exported
        if direct_zones and day_imported < base_day:
            base_day = day_imported
        if direct_zones and night_imported < base_night:
            base_night = night_imported

        used = max(imported - base_import, Decimal("0"))
        export_delta = max(exported - last_export, Decimal("0"))
        monthly_exports = dict(self.persisted.get("monthly_exports", {}))
        current_period = date.today().strftime("%Y-%m")
        monthly_exports[current_period] = str(
            Decimal(monthly_exports.get(current_period, "0")) + export_delta
        )
        exported_since_anchor = sum(
            (Decimal(value) for value in monthly_exports.values()), Decimal("0")
        )

        prices = dict(self.persisted.get("rcem_prices", {}))
        fetched_on = self.persisted.get("rcem_fetched_on")
        should_fetch = fetched_on != date.today().isoformat()
        pse_stale = False
        if should_fetch:
            try:
                fetched = await async_fetch_rcem(async_get_clientsession(self.hass))
                prices = {
                    period.strftime("%Y-%m"): {
                        "value": str(item.value_pln_per_mwh),
                        "published_on": item.published_on.isoformat(),
                        "corrected": item.corrected,
                    }
                    for period, item in fetched.items()
                }
                fetched_on = date.today().isoformat()
            except Exception:  # Keep cached authoritative values on transport/parser failure.
                pse_stale = True

        if direct_zones:
            day = max(day_imported - base_day, Decimal("0"))
            night = max(night_imported - base_night, Decimal("0"))
            usage = Usage(day, night)
            used = day + night
        else:
            day = used * self.runtime.day_share
            usage = Usage(day, used - day)
        ledger = DepositLedger(list(self.runtime.ledger.lots))
        pending_export = Decimal("0")
        latest_price = (
            Decimal(prices[max(prices)]["value"]) if prices else None
        )
        for period_key, exported_kwh in sorted(monthly_exports.items()):
            amount = Decimal(exported_kwh)
            period_date = date.fromisoformat(f"{period_key}-01")
            next_year = period_date.year + (period_date.month // 12)
            next_month = period_date.month % 12 + 1
            assigned_on = date(next_year, next_month, 1)
            if period_key in prices and assigned_on <= date.today():
                ledger.credit_export(
                    amount, Decimal(prices[period_key]["value"]), assigned_on
                )
            elif latest_price is not None:
                pending_export += amount / Decimal("1000") * latest_price * Decimal("1.23")
        invoice = estimate_invoice(ledger, usage, self.runtime.tariff)
        power = purchasing_power(
            invoice.closing_deposit, self.runtime.tariff, self.runtime.day_share
        )
        forecast = None
        annual_import = Decimal(str((dict(self.entry.data) | dict(self.entry.options)).get(CONF_ANNUAL_IMPORT_KWH, 0)))
        annual_export = Decimal(str((dict(self.entry.data) | dict(self.entry.options)).get(CONF_ANNUAL_EXPORT_KWH, 0)))
        if latest_price is not None and annual_import > 0 and annual_export >= 0:
            assumptions = annual_assumptions(
                date.today(), annual_import, annual_export, latest_price, self.runtime.day_share
            )
            forecast = three_scenarios(ledger, self.runtime.tariff, assumptions)

        self.persisted = {
            "base_import": str(base_import),
            "base_day_import": str(base_day) if direct_zones else None,
            "base_night_import": str(base_night) if direct_zones else None,
            "last_export": str(exported),
            "monthly_exports": monthly_exports,
            "rcem_prices": prices,
            "rcem_fetched_on": fetched_on,
            "reconciliations": self.persisted.get("reconciliations", []),
        }
        await self.store.async_save(self.persisted)
        return {
            "balance": invoice.closing_deposit,
            "invoice": invoice,
            "power": power,
            "imported_since_anchor": used,
            "exported_since_anchor": exported_since_anchor,
            "pending_export": pending_export,
            "projected_balance": invoice.closing_deposit + pending_export,
            "reset_detected": reset_detected,
            "pse_stale": pse_stale,
            "quality": "pse_stale" if pse_stale else ("direct_zone_meters" if direct_zones else ("estimated_zone_split" if used else "invoice_anchor")),
            "forecast": forecast,
        }
