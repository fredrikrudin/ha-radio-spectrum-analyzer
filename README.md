# Radio Scan for Home Assistant

Press a button and see how busy the 2.4 GHz band is. The scan takes about 15 seconds and uses hardware you already have.

<img src="docs/preview.png" width="360" alt="The Radio Scan card with Wi-Fi networks and radio energy per Zigbee channel">

*The picture shows made-up data.*

> **Status: 0.1.0, early test version.** Tested with simulated radios on Home Assistant 2026.10.4, not yet on real hardware.

| What | Source |
|---|---|
| Radio energy on Zigbee channels 11-26, average and peak | Your Zigbee stick, through ZHA |
| Wi-Fi networks, channel and signal | The Pi's built-in Wi-Fi (needs Home Assistant OS) |
| Bluetooth LE devices heard | Home Assistant's Bluetooth integration |

If one source is unavailable, the other two still work and the card says what is missing.

## Install

1. In HACS, open **Custom repositories**, add `https://github.com/fredrikrudin/ha-radio-spectrum-analyzer` with the type **Integration**, and download **Radio Scan**. Or copy `custom_components/radio_scan` into `config/custom_components` yourself.
2. Restart Home Assistant.
3. Go to **Settings > Devices & services > Add integration** and choose **Radio Scan**.
4. Reload the browser, edit a dashboard and add the **Radio Scan** card. The card file loads by itself; no dashboard resource is needed.

```yaml
type: custom:radio-scan-card
title: Radio scan   # optional
duration: 10        # optional, seconds of Zigbee scanning, 3-30
```

## Entities and action

- `button.radio_scan_scan`
- `sensor.radio_scan_quietest_zigbee_channel`
- `sensor.radio_scan_last_scan`
- Action `radio_scan.scan`, which can return the full result to a script

The last two results are kept. The spectrum is not written to the recorder.

## Good to know

- While the stick is measuring it is not listening on your own channel. Commands can be delayed or fail, and sensor reports can be missed.
- Energy is a relative percentage. Sticks from different makers use different scales, so do not compare them.
- Energy includes everything on the band: Wi-Fi, Bluetooth, Zigbee and microwave ovens. Your own Zigbee channel includes your own traffic.
- Channel 26 is never suggested, because many devices transmit weakly on it or do not support it.
- Wi-Fi networks are drawn 20 MHz wide, because the scan does not report the real width.
- Wi-Fi is scanned after Zigbee, not at the same time, because the Pi's own Wi-Fi scan would show up in the measurement.
- The Zigbee scan uses ZHA internals, so a Home Assistant update can break it.

## Tests

`pip install pytest-homeassistant-custom-component bellows` and run `pytest`.
