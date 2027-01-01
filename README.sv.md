# ha-radio-spectrum-analyzer – Radio Scan för Home Assistant

🇬🇧 [English](README.md) · 🇸🇪 **Svenska**

Tryck på en knapp och se hur upptaget 2,4 GHz-bandet är, med den Zigbee-sticka, det wifi och den Bluetooth som din Home Assistant redan har. En skanning tar ungefär 15 sekunder.

> **Obs:** Det här är ett fristående hobbyprojekt och en tidig version. Den är testad med simulerade radioenheter på Home Assistant 2026.10, **ännu inte på riktig hårdvara**. Se [friskrivningen](#friskrivning).
>
> Skapa gärna ett ärende om något ser fel ut.

<img src="docs/preview.png" width="360" alt="Radio Scan-kortet med wifi-nät och radioenergi per Zigbee-kanal">

*Bilden visar påhittade värden.*

- 📊 **Radioenergi** på Zigbee-kanal 11–26, medel och topp, uppmätt av din Zigbee-sticka genom ZHA. Staplarna uppdateras under skanningen.
- 📶 **Wifi-nät** med kanal och signal, på samma frekvensskala som staplarna.
- 🔵 **Bluetooth LE-enheter** som hörs under skanningen.
- 🎯 **Lugnaste Zigbee-kanalen**, med din egen kanal markerad.
- 🕑 **Jämförelse** med förra skanningen.
- 🖥️ **Kontrollpanel** i sidomenyn: en sida i full storlek med allt. Valfri, väljs vid installationen.
- 🃏 **Kort** (`custom:radio-scan-card`) för instrumentpaneler, följer med.

Texterna i kortet, panelen och integrationen är tills vidare bara på engelska.

---

## 1. Innan du börjar

| Vad | Kräver |
|---|---|
| Radioenergi | **ZHA** och en Zigbee-sticka som klarar energiskanning. Zigbee2MQTT stöds inte. |
| Wifi-nät | Home Assistant OS och inbyggt wifi, till exempel en Raspberry Pi 4 |
| Bluetooth | Home Assistants Bluetooth-integration |

Om något av dem saknas fungerar de andra två ändå, och kortet visar vad som är fel.

## 2. Installera integrationen

### Alternativ A – Marketplace (Home Assistant 2026.11 och senare, rekommenderas)

1. Gå till **Inställningar → Marketplace**.
2. Välj **Lägg till från länk** uppe till höger.
3. Ange `fredrikrudin/ha-radio-spectrum-analyzer` och välj **Lägg till**. Om du får frågan om typ, välj **Integration**.
4. Installera **Radio Scan** och starta om Home Assistant.

### Alternativ A2 – HACS (Home Assistant 2026.10)

1. Öppna **HACS** → menyn (⋮) → **Custom repositories**.
2. Lägg till `https://github.com/fredrikrudin/ha-radio-spectrum-analyzer` med typen **Integration**.
3. Sök efter **Radio Scan**, klicka på **Download** och starta om Home Assistant.

### Alternativ B – manuellt

1. Ladda ner repot.
2. Kopiera `custom_components/radio_scan` till `<config>/custom_components/`.
3. Starta om Home Assistant.

## 3. Installationsguide

**Inställningar → Enheter och tjänster → Lägg till integration → "Radio Scan"**

Välj om du vill ha **Show the control panel in the sidebar** (visa kontrollpanelen i sidomenyn). Ändra det senare under **Inställningar → Enheter och tjänster → Radio Scan → ⚙**.

Ladda om webbläsaren efteråt, så att kortet läses in.

Om du uppdaterar från 0.1.0 är panelen av tills du slår på den under ⚙.

## 4. Kontrollpanelen

<img src="docs/panel.png" width="800" alt="Kontrollpanelen med nyckeltal, wifi-nät, radioenergi och tabeller">

*Simulerade radioenheter.*

**Radio Scan** i sidomenyn visar nyckeltal, stora diagram och alla värden i tabeller. Välj hur länge Zigbee ska mätas (5, 10, 20 eller 30 sekunder) och välj **Scan**. Alla användare kan se sidan. Den fungerar även i mobilen.

## 5. Kortet

Det läses in automatiskt. Välj **Radio Scan** i kortväljaren, eller:

```yaml
type: custom:radio-scan-card
```

| Val | Standard | |
|---|---|---|
| `title` | Radio scan | |
| `duration` | 10 | Sekunder som Zigbee mäts, 3–30. Wifi tar ungefär 5 sekunder till. |

Välj **Scan** för att starta. Håll pekaren över en stapel eller ett nät för att se värdena, eller öppna listorna längst ner.

## 6. Tolka resultatet

- **Energin är allt som sänder på bandet**: wifi, Bluetooth, Zigbee och mikrovågsugnar. Den visar inte vilket det är, men ett upptaget område under ett wifi-nät är troligen det nätet.
- **Din egen kanal** innehåller din egen Zigbee-trafik och kan därför se mer upptagen ut än den är.
- **Energin är en relativ procentsats.** Olika fabrikat av stickor har olika skalor, så jämför inte två stickor.
- **Kanal 26** föreslås aldrig, eftersom många enheter sänder svagt på den eller inte stöder den.
- **Wifi-näten** ritas 20 MHz breda, eftersom skanningen inte ger den verkliga bredden. Signalen är i procent, inte dBm.

> [!IMPORTANT]
> Skanna några gånger, även på kvällen, innan du byter Zigbee-kanal. Vissa enheter kan behöva parkopplas igen efter ett byte.

## 7. Vad som händer med Zigbee under en skanning

När stickan mäter lyssnar den inte på din egen kanal. Kommandon kan bli fördröjda eller misslyckas, och sensorvärden kan utebli, i ungefär 10 sekunder. Mellan svepen går stickan tillbaka till din kanal en kort stund för att minska det.

Wifi skannas efter Zigbee. Wifi-skanningen sänder nära stickan och skulle annars synas i mätningen.

## 8. Entiteter och åtgärder

| Entitet | |
|---|---|
| `button.radio_scan_scan` | Startar en skanning. |
| `sensor.radio_scan_quietest_zigbee_channel` | Lugnaste kanalen i senaste skanningen. |
| `sensor.radio_scan_last_scan` | Tid för senaste skanningen. |

Åtgärden `radio_scan.scan` tar `duration` och kan lämna tillbaka hela resultatet:

```yaml
actions:
  - action: radio_scan.scan
    data:
      duration: 10
    response_variable: scan
  - action: notify.mobile_app_min_telefon
    data:
      message: "Lugnaste Zigbee-kanalen: {{ scan.zigbee.quietest_channel | default('okänd') }}"
```

De två senaste resultaten sparas. Mätvärdena skrivs inte till historikdatabasen.

## 9. Integritet

Allt stannar i din Home Assistant. Namnen på wifi-nät och Bluetooth-enheter i närheten sparas med de två senaste resultaten och kan ses av användare som kan öppna kortet eller kontrollpanelen.

## Felsökning

- **"ZHA is not set up or not running"** – Radio Scan använder ZHA:s anslutning till stickan. Kontrollera att ZHA fungerar.
- **"This Zigbee stick does not support energy scans"** – stickan eller dess firmware kan inte mäta energi.
- **"Wi-Fi scanning needs Home Assistant OS"** – containerinstallationer kan inte skanna wifi.
- **Kontrollpanelen finns inte i sidomenyn** – slå på den under ⚙ på integrationen och ladda om webbläsaren.
- **Kortet finns inte i kortväljaren** – ladda om webbläsaren och töm dess cache.
- **Det slutade fungera efter en uppdatering av Home Assistant** – skanningen använder ZHA:s interna funktioner, som kan ändras. Skapa gärna ett ärende med `radio_scan`-raderna från loggen.

## Utveckling

```bash
pip install pytest-homeassistant-custom-component bellows
pytest
```

Testerna behöver också paketen som Home Assistants integrationer ZHA och Bluetooth använder.

## Friskrivning

Radio Scan är ett fristående, icke-kommersiellt hobbyprojekt.

- Det är **inte utvecklat, godkänt, sponsrat eller supportat** av Open Home Foundation, Nabu Casa eller någon tillverkare av Zigbee-stickor. Namnen används bara för att beskriva vad det fungerar med.
- Det är **inget mätinstrument**. Värdena är en vägledning för att välja kanal.
- Kör inte en skanning när något viktigt är beroende av Zigbee, till exempel ett larm eller ett lås.
- Programvaran tillhandahålls utan garanti.

## Ändringslogg

Alla ändringar per version finns i [CHANGELOG.sv.md](CHANGELOG.sv.md) (engelska: [CHANGELOG.md](CHANGELOG.md)).

## Licens

[CC BY-NC 4.0](LICENSE) – fritt att använda, dela och anpassa för icke-kommersiella ändamål med angivande av upphov.

Ikonen `mdi:signal` kommer från [Material Design Icons](https://pictogrammers.com/library/mdi/).
