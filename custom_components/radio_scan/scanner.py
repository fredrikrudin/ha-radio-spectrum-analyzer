"""Runs a one-time scan of Zigbee, Wi-Fi and Bluetooth."""

import asyncio
import logging
import time
from collections.abc import Callable
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.hassio import is_hassio
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import (
    DOMAIN,
    SCAN_DURATION_EXP,
    SWEEP_PAUSE,
    SWEEP_TIMEOUT,
    WIFI_TIMEOUT,
    ZIGBEE_CHANNELS,
)

_LOGGER = logging.getLogger(__name__)


class ScanError(HomeAssistantError):
    """One of the radios could not be scanned."""


def wifi_channel(frequency: int) -> int | None:
    """Convert a Wi-Fi centre frequency in MHz to a channel number."""
    if frequency == 2484:
        return 14
    if 2412 <= frequency <= 2472:
        return (frequency - 2407) // 5
    if 5150 <= frequency <= 5895:
        return (frequency - 5000) // 5
    if 5955 <= frequency <= 7115:
        return (frequency - 5950) // 5
    return None


def summarise(sweeps: list[dict[int, float]]) -> list[dict[str, Any]]:
    """Turn raw sweeps (energy 0-255) into average and peak percent."""
    result = []
    for channel in ZIGBEE_CHANNELS:
        values = [s[channel] * 100 / 255 for s in sweeps if channel in s]
        if values:
            result.append(
                {
                    "channel": channel,
                    "average": round(sum(values) / len(values), 1),
                    "peak": round(max(values), 1),
                }
            )
    return result


def quietest_channel(channels: list[dict[str, Any]]) -> int | None:
    """Pick the quietest channel.

    Channel 26 is left out: many devices transmit weakly on it or lack it.
    """
    usable = [c for c in channels if c["channel"] != 26]
    if not usable:
        return None
    best = min(usable, key=lambda c: 0.6 * c["average"] + 0.4 * c["peak"])
    return best["channel"]


class RadioScanner:
    """Owns the scan, its live progress and the stored results."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialise."""
        self.hass = hass
        self.running = False
        self.phase: str | None = None
        self.progress = 0.0
        self.live: list[dict[str, Any]] = []
        self.last: dict[str, Any] | None = None
        self.previous: dict[str, Any] | None = None
        self._store: Store[dict[str, Any]] = Store(hass, 1, DOMAIN)
        self._listeners: set[Callable[[], None]] = set()

    async def async_load(self) -> None:
        """Load the last two results."""
        if data := await self._store.async_load():
            self.last = data.get("last")
            self.previous = data.get("previous")

    @callback
    def async_listen(self, listener: Callable[[], None]) -> Callable[[], None]:
        """Call listener on every change."""
        self._listeners.add(listener)
        return lambda: self._listeners.discard(listener)

    @callback
    def _notify(self) -> None:
        for listener in list(self._listeners):
            listener()

    def as_dict(self) -> dict[str, Any]:
        """Return the state the card needs."""
        return {
            "running": self.running,
            "phase": self.phase,
            "progress": round(self.progress, 3),
            "live": self.live,
            "last": self.last,
            "previous": self.previous,
        }

    async def async_scan(self, duration: float) -> dict[str, Any]:
        """Run one scan and return its result."""
        if self.running:
            raise HomeAssistantError("A radio scan is already running")
        self.running = True
        self.progress = 0.0
        self.live = []
        started = time.monotonic()
        try:
            # Zigbee goes first and alone. A Wi-Fi scan transmits, and the Pi's
            # antenna is close enough to the stick to show up in the result.
            self.phase = "zigbee"
            self._notify()
            zigbee = await self._guard("Zigbee", self._scan_zigbee(duration))

            self.phase = "wifi"
            self.progress = 0.7
            self._notify()
            wifi = await self._guard("Wi-Fi", self._scan_wifi())

            bluetooth = await self._guard("Bluetooth", self._read_bluetooth(started))

            result = {
                "time": dt_util.utcnow().isoformat(),
                "zigbee": zigbee,
                "wifi": wifi,
                "bluetooth": bluetooth,
            }
            # A scan that got nothing at all must not replace a good result.
            if all("error" in part for part in (zigbee, wifi, bluetooth)):
                raise HomeAssistantError(f"Radio scan failed: {zigbee['error']}")
            self.previous, self.last = self.last, result
            await self._store.async_save(
                {"last": self.last, "previous": self.previous}
            )
            return result
        finally:
            self.running = False
            self.phase = None
            self.live = []
            self._notify()

    async def _guard(self, name: str, job: Any) -> dict[str, Any]:
        """Let one radio fail without losing the other two."""
        try:
            return await job
        except ScanError as err:
            _LOGGER.warning("%s scan unavailable: %s", name, err)
            return {"error": str(err)}
        except Exception as err:
            _LOGGER.exception("%s scan failed", name)
            return {"error": f"{name} scan failed: {err or type(err).__name__}"}

    async def _scan_zigbee(self, duration: float) -> dict[str, Any]:
        """Sweep channels 11-26 through ZHA's own radio connection."""
        try:
            from homeassistant.components.zha.helpers import (
                get_zha_gateway,
            )
            from zigpy.types import Channels

            app = get_zha_gateway(self.hass).application_controller
        except (ImportError, KeyError, ValueError, AttributeError) as err:
            raise ScanError("ZHA is not set up or not running") from err

        mask = Channels.from_channel_list(ZIGBEE_CHANNELS)
        sweeps: list[dict[int, float]] = []
        failures = 0
        longest = 0.0
        started = time.monotonic()

        while True:
            sweep_started = time.monotonic()
            try:
                async with asyncio.timeout(SWEEP_TIMEOUT):
                    energy = await app.energy_scan(
                        channels=mask, duration_exp=SCAN_DURATION_EXP, count=1
                    )
            except Exception as err:
                failures += 1
                _LOGGER.debug("Sweep failed", exc_info=True)
                if failures >= 2:
                    if sweeps:
                        break
                    raise ScanError(
                        f"The Zigbee stick did not complete a scan: "
                        f"{err or type(err).__name__}"
                    ) from err
            else:
                failures = 0
                # zigpy answers all zeros for radios that cannot scan.
                if not any(energy.values()):
                    raise ScanError("This Zigbee stick does not support energy scans")
                sweeps.append({int(ch): float(val) for ch, val in energy.items()})
                self.live = summarise(sweeps)

            now = time.monotonic()
            longest = max(longest, now - sweep_started)
            self.progress = min(0.7, 0.7 * (now - started) / duration)
            self._notify()
            await asyncio.sleep(SWEEP_PAUSE)
            # Stop when another sweep would run past the requested time.
            if time.monotonic() - started + longest > duration and sweeps:
                break

        channels = summarise(sweeps)
        return {
            "channels": channels,
            "sweeps": len(sweeps),
            "current_channel": int(app.state.network_info.channel) or None,
            "quietest_channel": quietest_channel(channels),
        }

    async def _scan_wifi(self) -> dict[str, Any]:
        """Ask the Supervisor to scan with the built-in Wi-Fi."""
        if not is_hassio(self.hass):
            raise ScanError("Wi-Fi scanning needs Home Assistant OS")
        from homeassistant.components.hassio.handler import (
            get_supervisor_client,
        )

        client = get_supervisor_client(self.hass)
        async with asyncio.timeout(WIFI_TIMEOUT):
            info = await client.network.info()
            interface = next(
                (i.interface for i in info.interfaces if i.type == "wireless"), None
            )
            if interface is None:
                raise ScanError("No Wi-Fi adapter found")
            found = await client.network.access_points(interface)

        networks = [
            {
                "ssid": ap.ssid,
                "frequency": ap.frequency,
                "channel": wifi_channel(ap.frequency),
                # NetworkManager reports 0-100 %, not dBm.
                "signal": ap.signal,
            }
            for ap in found
        ]
        networks.sort(key=lambda n: -n["signal"])
        return {"networks": networks}

    async def _read_bluetooth(self, since: float) -> dict[str, Any]:
        """List BLE devices Home Assistant heard since the scan began."""
        if "bluetooth" not in self.hass.config.components:
            raise ScanError("The Bluetooth integration is not set up")
        from homeassistant.components import bluetooth

        if not bluetooth.async_scanner_count(self.hass, connectable=False):
            raise ScanError("No Bluetooth adapter is active")
        devices = [
            {
                "name": info.name if info.name != info.address else None,
                "rssi": info.rssi,
            }
            for info in bluetooth.async_discovered_service_info(
                self.hass, connectable=False
            )
            if info.time >= since
        ]
        devices.sort(key=lambda d: -d["rssi"])
        return {"count": len(devices), "devices": devices[:20]}
