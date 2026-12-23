"""Constants for the GO DAIKIN (Nathanael) integration."""

DOMAIN = "godaikin_nathanael"

# GO DAIKIN Philippine-region cloud API gateways.
# Login/session is brokered by the "universal" gateway; device data and control
# live on the "international" gateway. Both are AWS API Gateway stages.
LOGIN_BASE_URL = "https://qr5sjbuvhd.execute-api.ap-southeast-1.amazonaws.com/prod/"
DEVICE_BASE_URL = "https://jm41kogy2b.execute-api.ap-southeast-1.amazonaws.com/prod/"

# Storage
STORAGE_KEY = "godaikin_nathanael_mold_proof"
STORAGE_VERSION = 1
ENERGY_STORAGE_KEY = "godaikin_nathanael_energy"
ENERGY_STORAGE_VERSION = 1
# Unit names, keys and addresses, so units can be reached without the cloud.
UNITS_STORAGE_KEY = "godaikin_nathanael_units"
UNITS_STORAGE_VERSION = 1
TIMERS_STORAGE_KEY = "godaikin_nathanael_timers"
TIMERS_STORAGE_VERSION = 1

# Configuration keys
CONF_MOLD_PROOF_DURATION = "mold_proof_duration"
CONF_MOLD_PROOF_ENABLED = "mold_proof_enabled"
CONF_ENERGY_RATE = "energy_rate"
CONF_ENERGY_CURRENCY = "energy_currency"
CONF_LOCAL_HOSTS = "local_hosts"

# Defaults
DEFAULT_MOLD_PROOF_DURATION = 60  # minutes
DEFAULT_MOLD_PROOF_ENABLED = False
DEFAULT_ENERGY_RATE = 1630.31  # PLN tariff, IDR per kWh
DEFAULT_ENERGY_CURRENCY = "IDR"

# Platforms
PLATFORMS = [
    "climate",
    "sensor",
    "binary_sensor",
    "light",
    "switch",
    "select",
    "number",
]

# HVAC modes
HVAC_MODES = ["off", "cool", "dry", "fan_only"]

# Temperature settings
MIN_TEMP = 16
MAX_TEMP = 31
TEMP_STEP = 1.0
PRECISION = 1.0
