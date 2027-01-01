"""Radio Scan: a one-time look at Zigbee, Wi-Fi and Bluetooth."""

from pathlib import Path
from typing import Any

import voluptuous as vol
from homeassistant.components import panel_custom, websocket_api
from homeassistant.components.frontend import (
    add_extra_js_url,
    async_remove_panel,
)
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
    callback,
)
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from .const import (
    ATTR_DURATION,
    CARD_URL,
    CONF_SHOW_PANEL,
    DEFAULT_DURATION,
    DOMAIN,
    ICON,
    MAX_DURATION,
    MIN_DURATION,
    PANEL_URL_PATH,
    VERSION,
)
from .scanner import RadioScanner

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
MODULE_URL = f"{CARD_URL}?v={VERSION}"
PLATFORMS = [Platform.BUTTON, Platform.SENSOR]

type RadioScanConfigEntry = ConfigEntry[RadioScanner]

SCAN_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_DURATION, default=DEFAULT_DURATION): vol.All(
            vol.Coerce(float), vol.Range(min=MIN_DURATION, max=MAX_DURATION)
        )
    }
)


def _get_scanner(hass: HomeAssistant) -> RadioScanner:
    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    if not entries:
        raise HomeAssistantError("Radio Scan is not set up")
    return entries[0].runtime_data


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the card, the action and the WebSocket command."""
    await hass.http.async_register_static_paths(
        [
            StaticPathConfig(
                CARD_URL,
                str(Path(__file__).parent / "www" / "radio-scan-card.js"),
                False,
            )
        ]
    )
    add_extra_js_url(hass, MODULE_URL)
    websocket_api.async_register_command(hass, ws_subscribe)

    async def handle_scan(call: ServiceCall) -> ServiceResponse:
        result = await _get_scanner(hass).async_scan(call.data[ATTR_DURATION])
        return result if call.return_response else None

    hass.services.async_register(
        DOMAIN,
        "scan",
        handle_scan,
        schema=SCAN_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: RadioScanConfigEntry) -> bool:
    """Set up from a config entry."""
    scanner = RadioScanner(hass)
    await scanner.async_load()
    entry.runtime_data = scanner
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    # Entries from 0.1.0 have no choice stored; they stay without the panel.
    if entry.options.get(CONF_SHOW_PANEL, False):
        await panel_custom.async_register_panel(
            hass,
            frontend_url_path=PANEL_URL_PATH,
            webcomponent_name="radio-scan-panel",
            sidebar_title="Radio Scan",
            sidebar_icon=ICON,
            module_url=MODULE_URL,
        )
        entry.async_on_unload(
            lambda: async_remove_panel(hass, PANEL_URL_PATH, warn_if_unknown=False)
        )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: RadioScanConfigEntry) -> bool:
    """Unload."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


@websocket_api.websocket_command({vol.Required("type"): "radio_scan/subscribe"})
@callback
def ws_subscribe(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Send the state now and on every change."""
    try:
        scanner = _get_scanner(hass)
    except HomeAssistantError as err:
        connection.send_error(msg["id"], "not_loaded", str(err))
        return

    @callback
    def forward() -> None:
        connection.send_message(
            websocket_api.event_message(msg["id"], scanner.as_dict())
        )

    connection.subscriptions[msg["id"]] = scanner.async_listen(forward)
    connection.send_result(msg["id"])
    forward()
