"""Polish Net Billing Saldo integration."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
import voluptuous as vol

from .const import DOMAIN, PLATFORMS
from .coordinator import SaldoCoordinator

SERVICE_RECORD_INVOICE = "record_invoice"


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    async def record_invoice(call) -> None:
        entry_id = call.data["config_entry_id"]
        coordinator = hass.data.get(DOMAIN, {}).get(entry_id)
        if coordinator is None:
            raise ValueError(f"Unknown net billing config entry: {entry_id}")
        await coordinator.async_record_invoice(
            str(call.data["balance"]), call.data["invoice_date"]
        )

    hass.services.async_register(
        DOMAIN,
        SERVICE_RECORD_INVOICE,
        record_invoice,
        schema=vol.Schema(
            {
                vol.Required("config_entry_id"): str,
                vol.Required("balance"): vol.Coerce(float),
                vol.Required("invoice_date"): str,
            }
        ),
    )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    coordinator = SaldoCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload_entry))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        hass.data[DOMAIN].pop(entry.entry_id)
    return unloaded


async def _async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)
