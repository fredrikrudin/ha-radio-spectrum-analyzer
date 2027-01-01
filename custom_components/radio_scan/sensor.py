"""Result sensors. The spectrum itself stays out of the recorder."""

from datetime import datetime

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from . import RadioScanConfigEntry
from .const import DOMAIN


async def async_setup_entry(
    hass: HomeAssistant,
    entry: RadioScanConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the sensors."""
    async_add_entities([QuietestChannel(entry), LastScan(entry)])


class _ScanSensor(SensorEntity):
    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, entry: RadioScanConfigEntry) -> None:
        self._scanner = entry.runtime_data
        self._attr_unique_id = f"{DOMAIN}_{self._attr_translation_key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="Radio Scan",
            entry_type=DeviceEntryType.SERVICE,
        )
        self._seen = self._scanner.last

    async def async_added_to_hass(self) -> None:
        """Follow the scanner."""
        self.async_on_remove(self._scanner.async_listen(self._changed))

    def _changed(self) -> None:
        # Progress updates arrive every second; only a new result matters here.
        if self._scanner.last is not self._seen:
            self._seen = self._scanner.last
            self.async_write_ha_state()


class QuietestChannel(_ScanSensor):
    """Quietest Zigbee channel in the last scan."""

    _attr_translation_key = "quietest_channel"
    _attr_icon = "mdi:zigbee"

    @property
    def native_value(self) -> int | None:
        """Return the channel."""
        if not self._scanner.last:
            return None
        return self._scanner.last["zigbee"].get("quietest_channel")


class LastScan(_ScanSensor):
    """Time of the last scan."""

    _attr_translation_key = "last_scan"
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    @property
    def native_value(self) -> datetime | None:
        """Return the time."""
        if not self._scanner.last:
            return None
        return dt_util.parse_datetime(self._scanner.last["time"])
