"""Constants for Radio Scan."""

DOMAIN = "radio_scan"
VERSION = "0.2.0"

CONF_SHOW_PANEL = "show_panel"
PANEL_URL_PATH = "radio-scan"
ICON = "mdi:signal"

CARD_URL = "/radio_scan/radio-scan-card.js"

ATTR_DURATION = "duration"
DEFAULT_DURATION = 10  # seconds of Zigbee sweeping; Wi-Fi adds about 5 more
MIN_DURATION = 3
MAX_DURATION = 30

ZIGBEE_CHANNELS = list(range(11, 27))
# Time per channel is 15.36 ms * (2^n + 1): n=2 gives 77 ms, or 1.2 s per sweep.
SCAN_DURATION_EXP = 2
# Time back on the home channel between sweeps, so the mesh can catch up.
SWEEP_PAUSE = 0.3
SWEEP_TIMEOUT = 15
WIFI_TIMEOUT = 20
