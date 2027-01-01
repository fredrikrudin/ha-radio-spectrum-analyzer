# ha-radio-spectrum-analyzer – Radio Scan for Home Assistant

🇬🇧 **English** · 🇸🇪 [Svenska](README.sv.md)

Press a button and see how busy the 2.4 GHz band is, with the Zigbee stick, Wi-Fi and Bluetooth your Home Assistant already has. A scan takes about 15 seconds.

> **Note:** This is an independent hobby project and an early version. It is tested with simulated radios on Home Assistant 2026.10, **not yet on real hardware**. See the [disclaimer](#disclaimer).
>
> Please open an issue if something looks wrong.

<img src="docs/preview.png" width="360" alt="The Radio Scan card with Wi-Fi networks and radio energy per Zigbee channel">

*The picture shows made-up data.*

- 📊 **Radio energy** on Zigbee channels 11–26, average and peak, measured by your Zigbee stick through ZHA. The bars update during the scan.
- 📶 **Wi-Fi networks** with channel and signal, on the same frequency scale as the bars.
- 🔵 **Bluetooth LE devices** heard during the scan.
- 🎯 **Quietest Zigbee channel**, with your own channel marked.
- 🕑 **Comparison** with the previous scan.
- 🖥️ **Control panel** in the sidebar: a full-size page with everything. Optional, chosen at setup.
- 🃏 **Card** (`custom:radio-scan-card`) for dashboards, bundled.

---

## 1. Before you start

| What | Needs |
|---|---|
| Radio energy | **ZHA** and a Zigbee stick that supports energy scans. Zigbee2MQTT isn't supported. |
| Wi-Fi networks | Home Assistant OS and a built-in Wi-Fi adapter, for example a Raspberry Pi 4 |
| Bluetooth | Home Assistant's Bluetooth integration |

If one of them is missing, the other two still work and the card says what is wrong.

## 2. Install the integration

### Option A – Marketplace (Home Assistant 2026.11 and later, recommended)

1. Go to **Settings → Marketplace**.
2. Select **Add from link** in the upper right corner.
3. Enter `fredrikrudin/ha-radio-spectrum-analyzer` and select **Add**. If asked for a type, choose **Integration**.
4. Install **Radio Scan** and restart Home Assistant.

### Option A2 – HACS (Home Assistant 2026.10)

1. Open **HACS** → menu (⋮) → **Custom repositories**.
2. Add `https://github.com/fredrikrudin/ha-radio-spectrum-analyzer` with type **Integration**.
3. Search for **Radio Scan**, click **Download** and restart Home Assistant.

### Option B – manual

1. Download the repository.
2. Copy `custom_components/radio_scan` to `<config>/custom_components/`.
3. Restart Home Assistant.

## 3. Setup guide

**Settings → Devices & services → Add integration → "Radio Scan"**

Choose if you want **Show the control panel in the sidebar**. Change it later under **Settings → Devices & services → Radio Scan → ⚙**.

Reload the browser afterwards, so the card is loaded.

If you update from 0.1.0, the panel is off until you turn it on under ⚙.

## 4. The control panel

<img src="docs/panel.png" width="800" alt="The control panel with key figures, Wi-Fi networks, radio energy and tables">

*Simulated radios.*

**Radio Scan** in the sidebar shows the key figures, large charts and all values in tables. Choose how long Zigbee is measured (5, 10, 20 or 30 seconds) and select **Scan**. All users can see the page. It works on a phone too.

## 5. The card

It is loaded automatically. Pick **Radio Scan** in the card picker, or:

```yaml
type: custom:radio-scan-card
```

| Option | Default | |
|---|---|---|
| `title` | Radio scan | |
| `duration` | 10 | Seconds of Zigbee measuring, 3–30. Wi-Fi adds about 5 seconds. |

Select **Scan** to start. Hover over a bar or a network for its values, or open the lists at the bottom.

## 6. Reading the result

- **Energy is everything on the band**: Wi-Fi, Bluetooth, Zigbee and microwave ovens. It doesn't say which one it is, but a busy area under a Wi-Fi network is probably that network.
- **Your own channel** includes your own Zigbee traffic, so it can look busier than it is.
- **Energy is a relative percentage.** Different makes of stick use different scales, so don't compare two sticks.
- **Channel 26** is never suggested, because many devices transmit weakly on it or don't support it.
- **Wi-Fi networks** are drawn 20 MHz wide, because the scan doesn't give the real width. Signal is a percentage, not dBm.

> [!IMPORTANT]
> Scan a few times, also in the evening, before you change Zigbee channel. Some devices may have to be paired again after a change.

## 7. What happens to Zigbee during a scan

While the stick measures, it isn't listening on your own channel. Commands can be delayed or fail, and sensor reports can be missed, for about 10 seconds. There is a short pause on your own channel between sweeps to reduce this.

Wi-Fi is scanned after Zigbee. The Wi-Fi scan transmits close to the stick and would otherwise show up in the measurement.

## 8. Entities and actions

| Entity | |
|---|---|
| `button.radio_scan_scan` | Starts a scan. |
| `sensor.radio_scan_quietest_zigbee_channel` | From the last scan. |
| `sensor.radio_scan_last_scan` | Time of the last scan. |

The action `radio_scan.scan` takes `duration` and can return the whole result:

```yaml
actions:
  - action: radio_scan.scan
    data:
      duration: 10
    response_variable: scan
  - action: notify.mobile_app_my_phone
    data:
      message: "Quietest Zigbee channel: {{ scan.zigbee.quietest_channel | default('unknown') }}"
```

The last two results are saved. The measurements aren't written to the history database.

## 9. Privacy

Everything stays in your Home Assistant. The names of nearby Wi-Fi networks and Bluetooth devices are saved with the last two results and can be seen by users who can open the card or the control panel.

## Troubleshooting

- **"ZHA is not set up or not running"** – Radio Scan uses ZHA's connection to the stick. Check that ZHA works.
- **"This Zigbee stick does not support energy scans"** – the stick or its firmware can't measure energy.
- **"Wi-Fi scanning needs Home Assistant OS"** – container installations can't scan Wi-Fi.
- **The control panel isn't in the sidebar** – turn it on under ⚙ on the integration, then reload the browser.
- **The card isn't in the card picker** – reload the browser and clear its cache.
- **It stopped working after a Home Assistant update** – the scan uses ZHA's internal functions, which can change. Please open an issue with the `radio_scan` lines from the log.

## Development

```bash
pip install pytest-homeassistant-custom-component bellows
pytest
```

The tests also need the packages that Home Assistant's ZHA and Bluetooth integrations use.

## Disclaimer

Radio Scan is an independent, non-commercial hobby project.

- It is **not developed, endorsed, sponsored or supported** by the Open Home Foundation, Nabu Casa or any maker of Zigbee sticks. Names are used only to describe what it works with.
- It is **not a measuring instrument**. The values are a guide for choosing a channel.
- Don't run a scan while something important depends on Zigbee, such as an alarm or a lock.
- The software is provided without warranty.

## Changelog

All changes per version are in [CHANGELOG.md](CHANGELOG.md) (Swedish: [CHANGELOG.sv.md](CHANGELOG.sv.md)).

## License

[CC BY-NC 4.0](LICENSE) – free to use, share and adapt for non-commercial purposes with attribution.

Icon `mdi:signal` from [Material Design Icons](https://pictogrammers.com/library/mdi/).
