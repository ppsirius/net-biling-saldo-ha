"""Constants for Polish Net Billing Saldo."""

DOMAIN = "net_billing_saldo"
PLATFORMS = ["sensor"]

CONF_IMPORT_SENSOR = "import_sensor"
CONF_EXPORT_SENSOR = "export_sensor"
CONF_DAY_IMPORT_SENSOR = "day_import_sensor"
CONF_NIGHT_IMPORT_SENSOR = "night_import_sensor"
CONF_INITIAL_BALANCE = "initial_balance"
CONF_BALANCE_DATE = "balance_date"
CONF_DAY_ENERGY_PRICE = "day_energy_price"
CONF_NIGHT_ENERGY_PRICE = "night_energy_price"
CONF_DAY_DISTRIBUTION_PRICE = "day_distribution_price"
CONF_NIGHT_DISTRIBUTION_PRICE = "night_distribution_price"
CONF_OTHER_VARIABLE_PRICE = "other_variable_price"
CONF_MONTHLY_FIXED_COST = "monthly_fixed_cost"
CONF_DAY_SHARE = "day_share"
CONF_ANNUAL_IMPORT_KWH = "annual_import_kwh"
CONF_ANNUAL_EXPORT_KWH = "annual_export_kwh"

DEFAULTS = {
    # Optional, dated PGE Obrót regulated G12 + PGE Dystrybucja G12 preset.
    # Users must confirm all figures against their contract/invoice.
    CONF_DAY_ENERGY_PRICE: 0.7018,
    CONF_NIGHT_ENERGY_PRICE: 0.4635,
    CONF_DAY_DISTRIBUTION_PRICE: 0.4937,
    CONF_NIGHT_DISTRIBUTION_PRICE: 0.0941,
    CONF_OTHER_VARIABLE_PRICE: 0.05347,
    # Example: 1-phase, monthly billing, >2800 kWh capacity band.
    CONF_MONTHLY_FIXED_COST: 45.58,
    CONF_DAY_SHARE: 0.60,
    CONF_ANNUAL_IMPORT_KWH: 0.0,
    CONF_ANNUAL_EXPORT_KWH: 0.0,
}

PGE_PRESET_VALID_FROM = "2026-02-01"
PGE_PRESET_VALID_UNTIL = "2026-12-31"
RCEM_UPLIFT = "1.23"
