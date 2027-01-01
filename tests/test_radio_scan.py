"""Tests with a real bellows energy_scan on a fake stick and a fake Supervisor."""

import asyncio
import sys
import time
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from aiohasupervisor.models.network import AccessPoint, WifiMode
from bellows.zigbee.application import ControllerApplication
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

import homeassistant.components.bluetooth  # noqa: F401
from homeassistant.components.frontend import DATA_PANELS
from homeassistant.exceptions import HomeAssistantError
from homeassistant.setup import async_setup_component

from custom_components.radio_scan.scanner import quietest_channel, wifi_channel

NOISE = {ch: -90 for ch in range(11, 27)} | {12: -45, 13: -40, 14: -48, 20: -60}


@pytest.fixture(autouse=True)
def _custom(enable_custom_integrations):
    yield


def fake_zha(monkeypatch, scan):
    app = SimpleNamespace(
        energy_scan=scan,
        state=SimpleNamespace(network_info=SimpleNamespace(channel=20)),
    )
    mod = ModuleType("homeassistant.components.zha.helpers")
    mod.get_zha_gateway = lambda hass: SimpleNamespace(application_controller=app)
    pkg = ModuleType("homeassistant.components.zha")
    pkg.helpers = mod
    monkeypatch.setitem(sys.modules, "homeassistant.components.zha", pkg)
    monkeypatch.setitem(sys.modules, "homeassistant.components.zha.helpers", mod)


def bellows_scan(calls):
    async def start_scan(scanType, channelMask, duration):
        calls.append((list(channelMask), duration))
        await asyncio.sleep(0.05)
        return [(ch, NOISE[ch]) for ch in channelMask]

    stick = SimpleNamespace(_ezsp=SimpleNamespace(startScan=start_scan))

    async def scan(channels, duration_exp, count):
        return await ControllerApplication.energy_scan(
            stick, channels, duration_exp, count
        )

    return scan


@pytest.fixture
def supervisor():
    client = MagicMock()
    client.network.info = AsyncMock(
        return_value=SimpleNamespace(
            interfaces=[
                SimpleNamespace(interface="end0", type="ethernet"),
                SimpleNamespace(interface="wlan0", type="wireless"),
            ]
        )
    )
    client.network.access_points = AsyncMock(
        return_value=[
            AccessPoint(WifiMode.INFRASTRUCTURE, "Far", 2462, 30, "aa"),
            AccessPoint(WifiMode.INFRASTRUCTURE, "Home", 2412, 90, "bb"),
            AccessPoint(WifiMode.INFRASTRUCTURE, "Home5", 5180, 80, "cc"),
        ]
    )
    with (
        patch("custom_components.radio_scan.scanner.is_hassio", return_value=True),
        patch(
            "homeassistant.components.hassio.handler.get_supervisor_client",
            return_value=client,
        ),
    ):
        yield client


async def setup(hass):
    hass.config.components.add("frontend")
    hass.data["frontend_extra_module_url"] = MagicMock()
    assert await async_setup_component(hass, "http", {})
    assert await async_setup_component(hass, "websocket_api", {})
    entry = MockConfigEntry(domain="radio_scan", title="Radio Scan")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def scan(hass, **data):
    return await hass.services.async_call(
        "radio_scan", "scan", data, blocking=True, return_response=True
    )


async def test_full_scan(hass, monkeypatch, supervisor, hass_ws_client, hass_client):
    calls = []
    fake_zha(monkeypatch, bellows_scan(calls))
    entry = await setup(hass)
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": "radio_scan/subscribe"})
    assert (await ws.receive_json())["success"]
    assert (await ws.receive_json())["event"]["last"] is None

    hass.config.components.add("bluetooth")
    ble = lambda name, rssi, t: SimpleNamespace(name=name, address="x", rssi=rssi, time=t)
    now = time.monotonic()
    with (
        patch("homeassistant.components.bluetooth.async_scanner_count", return_value=1),
        patch(
            "homeassistant.components.bluetooth.async_discovered_service_info",
            return_value=[ble("Old", -50, now - 99), ble("Ruuvi", -70, now + 99), ble("x", -60, now + 99)],
        ),
    ):
        result = await scan(hass, duration=3)

    assert 5 <= result["zigbee"]["sweeps"] <= 10
    assert calls[0] == (list(range(11, 27)), 2)
    assert result["zigbee"]["current_channel"] == 20
    assert result["zigbee"]["quietest_channel"] == 11
    assert [n["ssid"] for n in result["wifi"]["networks"]] == ["Home", "Home5", "Far"]
    assert [n["channel"] for n in result["wifi"]["networks"]] == [1, 36, 11]
    assert result["bluetooth"] == {
        "count": 2,
        "devices": [{"name": None, "rssi": -60}, {"name": "Ruuvi", "rssi": -70}],
    }
    events = []
    while not events or events[-1]["running"] or not events[-1]["last"]:
        events.append((await ws.receive_json())["event"])
    assert {e["phase"] for e in events} == {"zigbee", "wifi", None}
    assert any(e["live"] for e in events)

    states = {s.entity_id: s.state for s in hass.states.async_all()}
    assert sum(v == "11" for v in states.values()) == 1, states
    assert states["sensor.radio_scan_quietest_zigbee_channel"] == "11"
    assert "button.radio_scan_scan" in states and len(states) == 3

    http = await hass_client()
    card = await http.get("/radio_scan/radio-scan-card.js")
    assert card.status == 200 and "radio-scan-card" in await card.text()

    # The result survives a reload; then a second scan keeps the first.
    assert await hass.config_entries.async_reload(entry.entry_id)
    assert entry.runtime_data.last["time"] == result["time"]
    await scan(hass, duration=3)
    assert entry.runtime_data.previous["time"] == result["time"]


async def test_only_one_at_a_time(hass, monkeypatch, supervisor):
    fake_zha(monkeypatch, bellows_scan([]))
    await setup(hass)
    first = hass.async_create_task(scan(hass, duration=3))
    await asyncio.sleep(0.1)
    with pytest.raises(HomeAssistantError, match="already running"):
        await scan(hass)
    await first


async def test_partial_failures(hass, monkeypatch, supervisor):
    async def zeros(channels, duration_exp, count):
        return dict.fromkeys(channels, 0)

    fake_zha(monkeypatch, zeros)
    await setup(hass)
    result = await scan(hass)
    assert "does not support" in result["zigbee"]["error"]
    assert "Bluetooth" in result["bluetooth"]["error"]
    assert result["wifi"]["networks"]


async def test_one_bad_sweep_is_tolerated(hass, monkeypatch, supervisor):
    good, n = bellows_scan([]), 0

    async def flaky(**kw):
        nonlocal n
        n += 1
        if n == 2:
            raise RuntimeError("busy")
        return await good(**kw)

    fake_zha(monkeypatch, flaky)
    await setup(hass)
    assert (await scan(hass, duration=3))["zigbee"]["sweeps"] >= 4


async def test_everything_fails(hass, monkeypatch):
    async def dead(**kw):
        raise RuntimeError("port closed")

    fake_zha(monkeypatch, dead)
    entry = await setup(hass)
    with pytest.raises(HomeAssistantError, match="port closed"):
        await scan(hass)
    assert entry.runtime_data.last is None
    assert not entry.runtime_data.running


async def _deps(hass):
    hass.config.components.add("frontend")
    hass.data["frontend_extra_module_url"] = MagicMock()
    return await async_setup_component(hass, "http", {})


def panels(hass):
    return hass.data.get(DATA_PANELS, {})


@pytest.mark.parametrize("show", [True, False])
async def test_panel_is_a_choice_at_setup_and_later(hass, show):
    await _deps(hass)
    flow = await hass.config_entries.flow.async_init(
        "radio_scan", context={"source": "user"}
    )
    assert flow["type"] == "form"
    done = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"show_panel": show}
    )
    await hass.async_block_till_done()
    entry = done["result"]
    assert ("radio-scan" in panels(hass)) is show
    if show:
        assert panels(hass)["radio-scan"].sidebar_icon == "mdi:signal"

    options = await hass.config_entries.options.async_init(entry.entry_id)
    await hass.config_entries.options.async_configure(
        options["flow_id"], {"show_panel": not show}
    )
    await hass.async_block_till_done()
    assert ("radio-scan" in panels(hass)) is not show

    assert await hass.config_entries.async_unload(entry.entry_id)
    assert "radio-scan" not in panels(hass)


async def test_entry_from_first_version_has_no_panel(hass):
    await setup(hass)
    assert "radio-scan" not in panels(hass)


def test_helpers():
    assert [wifi_channel(f) for f in (2412, 2472, 2484, 5180, 5955, 900)] == [1, 13, 14, 36, 1, None]
    only26 = [{"channel": 26, "average": 1, "peak": 1}]
    assert quietest_channel(only26) is None


async def test_real_zha_helper_when_zha_is_missing(hass, supervisor):
    """The import path must exist in Home Assistant itself."""
    from homeassistant.components.zha.helpers import get_zha_gateway

    assert callable(get_zha_gateway)
    await setup(hass)
    result = await scan(hass)
    assert result["zigbee"]["error"] == "ZHA is not set up or not running"
