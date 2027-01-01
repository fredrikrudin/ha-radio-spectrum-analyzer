"""Config flow for Radio Scan."""

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.core import callback

from .const import CONF_SHOW_PANEL, DOMAIN


def _schema(show_panel: bool) -> vol.Schema:
    return vol.Schema({vol.Required(CONF_SHOW_PANEL, default=show_panel): bool})


class RadioScanConfigFlow(ConfigFlow, domain=DOMAIN):
    """Setup: only asks about the control panel."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlowWithReload:
        """Return the settings dialog."""
        return RadioScanOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask, then create the entry."""
        if user_input is None:
            return self.async_show_form(step_id="user", data_schema=_schema(True))
        return self.async_create_entry(title="Radio Scan", data={}, options=user_input)


class RadioScanOptionsFlow(OptionsFlowWithReload):
    """Change the choice later."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show and save the settings."""
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        current = self.config_entry.options.get(CONF_SHOW_PANEL, False)
        return self.async_show_form(step_id="init", data_schema=_schema(current))
