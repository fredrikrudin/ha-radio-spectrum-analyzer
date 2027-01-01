"""Scan button."""

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import RadioScanConfigEntry
from .const import DEFAULT_DURATION, DOMAIN


async def async_setup_entry(
    hass: HomeAssistant,
    entry: RadioScanConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the button."""
    async_add_entities([ScanButton(entry)])


class ScanButton(ButtonEntity):
    """Starts one scan with the default length."""

    _attr_has_entity_name = True
    _attr_translation_key = "scan"
    _attr_icon = "mdi:radar"

    def __init__(self, entry: RadioScanConfigEntry) -> None:
        """Initialise."""
        self._scanner = entry.runtime_data
        self._attr_unique_id = f"{DOMAIN}_scan"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="Radio Scan",
            entry_type=DeviceEntryType.SERVICE,
        )

    async def async_press(self) -> None:
        """Run the scan."""
        await self._scanner.async_scan(DEFAULT_DURATION)
