"""Standard Home Assistant sensors for the estimate."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CURRENCY_ZLOTY, UnitOfEnergy
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .core import money


@dataclass(frozen=True, kw_only=True)
class SaldoSensorDescription(SensorEntityDescription):
    value_path: str


DESCRIPTIONS = (
    SaldoSensorDescription(key="balance", translation_key="balance", value_path="balance", native_unit_of_measurement=CURRENCY_ZLOTY, device_class=SensorDeviceClass.MONETARY),
    SaldoSensorDescription(key="pending_export", translation_key="pending_export", value_path="pending_export", native_unit_of_measurement=CURRENCY_ZLOTY, device_class=SensorDeviceClass.MONETARY),
    SaldoSensorDescription(key="projected_balance", translation_key="projected_balance", value_path="projected_balance", native_unit_of_measurement=CURRENCY_ZLOTY, device_class=SensorDeviceClass.MONETARY),
    SaldoSensorDescription(key="invoice_due", translation_key="invoice_due", value_path="invoice.cash_due", native_unit_of_measurement=CURRENCY_ZLOTY, device_class=SensorDeviceClass.MONETARY),
    SaldoSensorDescription(key="covered", translation_key="covered", value_path="invoice.covered_from_deposit", native_unit_of_measurement=CURRENCY_ZLOTY, device_class=SensorDeviceClass.MONETARY),
    SaldoSensorDescription(key="day_kwh", translation_key="day_kwh", value_path="power.day_kwh", native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR, device_class=SensorDeviceClass.ENERGY),
    SaldoSensorDescription(key="night_kwh", translation_key="night_kwh", value_path="power.night_kwh", native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR, device_class=SensorDeviceClass.ENERGY),
    SaldoSensorDescription(key="profiled_kwh", translation_key="profiled_kwh", value_path="power.profiled_kwh", native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR, device_class=SensorDeviceClass.ENERGY),
    SaldoSensorDescription(key="day_cash_per_kwh", translation_key="day_cash_per_kwh", value_path="power.cash_cost_per_day_kwh", native_unit_of_measurement="PLN/kWh"),
    SaldoSensorDescription(key="night_cash_per_kwh", translation_key="night_cash_per_kwh", value_path="power.cash_cost_per_night_kwh", native_unit_of_measurement="PLN/kWh"),
    SaldoSensorDescription(key="quality", translation_key="quality", value_path="quality", entity_category=EntityCategory.DIAGNOSTIC),
    SaldoSensorDescription(key="forecast_base_balance", translation_key="forecast_base_balance", value_path="forecast.base.closing_deposit", native_unit_of_measurement=CURRENCY_ZLOTY, device_class=SensorDeviceClass.MONETARY),
    SaldoSensorDescription(key="forecast_pessimistic_balance", translation_key="forecast_pessimistic_balance", value_path="forecast.pessimistic.closing_deposit", native_unit_of_measurement=CURRENCY_ZLOTY, device_class=SensorDeviceClass.MONETARY),
    SaldoSensorDescription(key="forecast_optimistic_balance", translation_key="forecast_optimistic_balance", value_path="forecast.optimistic.closing_deposit", native_unit_of_measurement=CURRENCY_ZLOTY, device_class=SensorDeviceClass.MONETARY),
    SaldoSensorDescription(key="forecast_base_cash", translation_key="forecast_base_cash", value_path="forecast.base.total_cash_due", native_unit_of_measurement=CURRENCY_ZLOTY, device_class=SensorDeviceClass.MONETARY),
    SaldoSensorDescription(key="forecast_zero_date", translation_key="forecast_zero_date", value_path="forecast.base.zero_balance_date", device_class=SensorDeviceClass.DATE),
    SaldoSensorDescription(key="forecast_expired", translation_key="forecast_expired", value_path="forecast.base.total_expired", native_unit_of_measurement=CURRENCY_ZLOTY, device_class=SensorDeviceClass.MONETARY),
)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(SaldoSensor(coordinator, entry, description) for description in DESCRIPTIONS)


class SaldoSensor(CoordinatorEntity, SensorEntity):
    entity_description: SaldoSensorDescription
    _attr_has_entity_name = True

    def __init__(self, coordinator, entry: ConfigEntry, description: SaldoSensorDescription) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": "Net billing saldo",
            "manufacturer": "Community",
            "model": "RCEm estimator",
        }

    @property
    def native_value(self):
        value = self.coordinator.data
        for part in self.entity_description.value_path.split("."):
            if value is None:
                return None
            value = value[part] if isinstance(value, dict) else getattr(value, part)
        return money(value) if isinstance(value, Decimal) else value

    @property
    def extra_state_attributes(self):
        if self.entity_description.key != "invoice_due":
            return None
        invoice = self.coordinator.data["invoice"]
        return {
            "active_energy": money(invoice.active_energy),
            "covered_from_deposit": money(invoice.covered_from_deposit),
            "uncovered_energy": money(invoice.uncovered_energy),
            "day_distribution": money(invoice.day_distribution),
            "night_distribution": money(invoice.night_distribution),
            "other_variable": money(invoice.other_variable),
            "fixed_costs": money(invoice.fixed_costs),
            "unofficial_estimate": True,
        }
