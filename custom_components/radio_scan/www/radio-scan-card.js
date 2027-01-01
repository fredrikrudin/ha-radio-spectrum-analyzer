/* Radio Scan card: one-time view of the 2.4 GHz band. */
const F0 = 2398;
const F1 = 2486;
const W = 600;
const LEFT = 30;
const RIGHT = 8;
const x = (f) => LEFT + ((f - F0) / (F1 - F0)) * (W - LEFT - RIGHT);
const zigbeeFreq = (ch) => 2405 + 5 * (ch - 11);
const esc = (s) =>
  String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);

const CSS = `
  :host { --rs-zigbee: #257de0; --rs-wifi: #00b894; }
  :host([dark]) { --rs-zigbee: #338ced; --rs-wifi: #00a888; }
  ha-card { display: block; container-type: inline-size; }
  .wrap { padding: 16px; color: var(--primary-text-color); }
  .head { display: flex; align-items: center; gap: 12px; }
  .head > div { flex: 1; min-width: 0; }
  h2 { font-size: 18px; font-weight: 500; margin: 0; }
  .sub, .panel small, .note { color: var(--secondary-text-color); font-size: 13px; }
  button.scan {
    border: 0; border-radius: 18px; padding: 0 18px; height: 36px; font: inherit;
    font-weight: 500; cursor: pointer; white-space: nowrap;
    background: var(--primary-color); color: var(--text-primary-color, #fff);
  }
  button.scan:disabled { opacity: .55; cursor: default; }
  button.scan:focus-visible { outline: 2px solid var(--primary-text-color); outline-offset: 2px; }
  .bar { height: 3px; margin: 12px 0 4px; border-radius: 2px; overflow: hidden; }
  .bar.on { background: var(--divider-color); }
  .bar i { display: block; height: 100%; background: var(--primary-color); transition: width .8s linear; }
  .panel { margin-top: 10px; }
  .panel b { font-weight: 500; font-size: 14px; }
  svg { display: block; width: 100%; height: auto; overflow: visible; }
  text { fill: var(--secondary-text-color); font-size: 12px; }
  @container (max-width: 430px) { text { font-size: 16px; } }
  text.strong { fill: var(--primary-text-color); font-weight: 600; }
  .grid { stroke: var(--divider-color); stroke-width: 1; }
  .hump { fill: var(--rs-wifi); fill-opacity: .14; stroke: var(--rs-wifi); stroke-width: 2; }
  .avg { fill: var(--rs-zigbee); }
  .peak { stroke: var(--primary-text-color); stroke-width: 2; }
  .prev { stroke: var(--secondary-text-color); stroke-width: 2; stroke-dasharray: 2 2; }
  .hit { fill: transparent; }
  .hit:hover { fill: var(--primary-text-color); fill-opacity: .06; }
  .key { display: flex; flex-wrap: wrap; gap: 4px 16px; font-size: 12px; color: var(--secondary-text-color); margin-top: 4px; }
  .key span::before { content: ""; display: inline-block; width: 12px; margin-right: 6px; vertical-align: middle; }
  .k-avg::before { height: 10px; border-radius: 2px; background: var(--rs-zigbee); }
  .k-peak::before { height: 2px; background: var(--primary-text-color); }
  .k-prev::before { border-top: 2px dashed var(--secondary-text-color); }
  .advice { margin-top: 12px; font-size: 14px; line-height: 1.45; }
  .err { color: var(--error-color); font-size: 13px; margin-top: 6px; }
  details { margin-top: 12px; font-size: 13px; }
  summary { cursor: pointer; }
  table { border-collapse: collapse; width: 100%; margin-top: 8px; }
  th, td { text-align: left; padding: 4px 8px 4px 0; border-bottom: 1px solid var(--divider-color); }
  th { font-weight: 500; color: var(--secondary-text-color); }
  .scroll { max-height: 260px; overflow: auto; }
`;

class RadioScanCard extends HTMLElement {
  static getStubConfig() {
    return {};
  }

  static getConfigForm() {
    return {
      schema: [
        { name: "title", selector: { text: {} } },
        {
          name: "duration",
          selector: { number: { min: 3, max: 30, unit_of_measurement: "s" } },
        },
      ],
    };
  }

  setConfig(config) {
    this._config = config;
    this._render();
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    this.toggleAttribute("dark", Boolean(hass.themes?.darkMode));
    if (first) this._subscribe();
  }

  connectedCallback() {
    this._subscribe();
  }

  disconnectedCallback() {
    this._unsub?.then((stop) => stop?.());
    this._unsub = undefined;
  }

  getCardSize() {
    return 8;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6 };
  }

  _subscribe() {
    if (!this._hass || !this.isConnected || this._unsub) return;
    this._unsub = this._hass.connection
      .subscribeMessage(
        (state) => {
          this._state = state;
          this._error = undefined;
          this._render();
        },
        { type: "radio_scan/subscribe" },
      )
      .catch((err) => {
        this._unsub = undefined;
        this._error = err.message || "Radio Scan is not available";
        this._render();
        setTimeout(() => this._subscribe(), 10000);
      });
  }

  async _scan() {
    this._error = undefined;
    const data = this._config?.duration
      ? { duration: this._config.duration }
      : {};
    try {
      await this._hass.callService("radio_scan", "scan", data);
    } catch (err) {
      this._error = err.message || "The scan failed";
      this._render();
    }
  }

  _wifiPanel(wifi) {
    if (wifi?.error) return this._failed("Wi-Fi networks", wifi.error);
    const H = 150;
    const base = 120;
    const top = 24;
    const y = (v) => base - (v / 100) * (base - top);
    const nets = (wifi?.networks || []).filter((n) => n.frequency < 2500);
    let svg = this._grid(y);
    for (const n of [...nets].reverse()) {
      // 20 MHz channel: flat top with sloped shoulders.
      const [a, b, c, d] = [-11, -8.5, 8.5, 11].map((o) => x(n.frequency + o));
      const h = y(n.signal);
      svg += `<path class="hump" d="M${a},${base} L${b},${h} L${c},${h} L${d},${base}"><title>${esc(n.ssid || "Hidden network")} · channel ${n.channel} · ${n.signal}%</title></path>`;
    }
    // Name the strongest network per channel, skipping labels that would collide.
    const placed = [];
    for (const n of nets) {
      const name = (n.ssid || "Hidden").slice(0, 16);
      const half = name.length * 3.4 + 4;
      const px = Math.min(Math.max(x(n.frequency), LEFT + half), W - RIGHT - half);
      const py = y(n.signal) - 5;
      if (placed.some((p) => Math.abs(p.px - px) < p.half + half && Math.abs(p.py - py) < 15)) continue;
      if (placed.some((p) => p.ch === n.channel) || placed.length >= 5) continue;
      placed.push({ px, py, half, ch: n.channel });
      svg += `<text class="strong" x="${px}" y="${py}" text-anchor="middle">${esc(name)}</text>`;
    }
    for (let ch = 1; ch <= 13; ch++) {
      svg += `<text x="${x(2407 + 5 * ch)}" y="${base + 16}" text-anchor="middle">${ch}</text>`;
    }
    const other = (wifi?.networks || []).length - nets.length;
    const note = wifi
      ? `${nets.length} network${nets.length === 1 ? "" : "s"}${other ? `, plus ${other} on 5/6 GHz` : ""}`
      : "";
    return `<div class="panel"><b>Wi-Fi networks</b> <small>${note}</small>
      <svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Wi-Fi networks by channel and signal strength">${svg}</svg>
      <small>Signal % by Wi-Fi channel, drawn as 20 MHz wide</small></div>`;
  }

  _zigbeePanel(channels, zigbee, previous) {
    if (zigbee?.error) return this._failed("Measured radio energy", zigbee.error);
    const H = 165;
    const base = 130;
    const top = 18;
    const y = (v) => base - (v / 100) * (base - top);
    const bw = x(2405 + 3.6) - x(2405);
    const old = new Map((previous?.channels || []).map((c) => [c.channel, c.average]));
    let svg = this._grid(y);
    for (let ch = 11; ch <= 26; ch++) {
      const cx = x(zigbeeFreq(ch));
      const current = ch === zigbee?.current_channel;
      svg += `<text class="${current ? "strong" : ""}" x="${cx}" y="${base + 16}" text-anchor="middle">${ch}</text>`;
      if (current) {
        svg += `<text class="strong" x="${cx}" y="${base + 31}" text-anchor="middle">yours</text>`;
      }
      const c = channels.find((i) => i.channel === ch);
      if (!c) continue;
      const h = y(c.average);
      const r = Math.min(4, base - h);
      const l = cx - bw / 2;
      svg += `<path class="avg" d="M${l},${base} V${h + r} Q${l},${h} ${l + r},${h} H${l + bw - r} Q${l + bw},${h} ${l + bw},${h + r} V${base} Z"/>`;
      svg += `<line class="peak" x1="${l}" x2="${l + bw}" y1="${y(c.peak)}" y2="${y(c.peak)}"/>`;
      if (old.has(ch)) {
        const py = y(old.get(ch));
        svg += `<line class="prev" x1="${l - 3}" x2="${l + bw + 3}" y1="${py}" y2="${py}"/>`;
      }
      const was = old.has(ch) ? `, previous scan ${old.get(ch)}%` : "";
      svg += `<rect class="hit" x="${cx - bw * 0.69}" y="${top}" width="${bw * 1.38}" height="${base - top}"><title>Zigbee channel ${ch} (${zigbeeFreq(ch)} MHz): average ${c.average}%, peak ${c.peak}%${was}</title></rect>`;
    }
    return `<div class="panel"><b>Measured radio energy</b> <small>${zigbee?.sweeps ? `${zigbee.sweeps} sweeps` : ""}</small>
      <svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Radio energy per Zigbee channel">${svg}</svg>
      <small>Energy % by Zigbee channel, from all sources</small>
      <div class="key"><span class="k-avg">Average</span><span class="k-peak">Peak</span>${old.size ? '<span class="k-prev">Previous average</span>' : ""}</div></div>`;
  }

  _failed(title, error) {
    return `<div class="panel"><b>${title}</b><div class="err">${esc(error)}</div></div>`;
  }

  _grid(y) {
    return [0, 50, 100]
      .map(
        (v) =>
          `<line class="grid" x1="${LEFT}" x2="${W - RIGHT}" y1="${y(v)}" y2="${y(v)}"/><text x="${LEFT - 5}" y="${y(v) + 4}" text-anchor="end">${v}</text>`,
      )
      .join("");
  }

  _advice(z) {
    if (!z?.quietest_channel) return "";
    const best = z.quietest_channel;
    if (best === z.current_channel) {
      return `<div class="advice">Your Zigbee channel, <b>${best}</b>, was the quietest in this scan.</div>`;
    }
    const now = z.current_channel
      ? ` You use channel ${z.current_channel}, which also shows your own Zigbee traffic, so scan a few times before you change it.`
      : "";
    return `<div class="advice">Quietest Zigbee channel: <b>${best}</b>.${now}</div>`;
  }

  _details(last) {
    const ble = last.bluetooth;
    const wifi = last.wifi.networks || [];
    const zigbee = last.zigbee.channels || [];
    const table = (head, rows) =>
      `<div class="scroll"><table><tr>${head.map((h) => `<th>${h}</th>`).join("")}</tr>${rows
        .map((r) => `<tr>${r.map((c) => `<td>${esc(c)}</td>`).join("")}</tr>`)
        .join("")}</table></div>`;
    const block = (id, title, body) =>
      `<details data-id="${id}" ${this._open?.has(id) ? "open" : ""}><summary>${title}</summary>${body}</details>`;
    return [
      ble.error
        ? `<div class="err">${esc(ble.error)}</div>`
        : block(
            "ble",
            `Bluetooth: ${ble.count} device${ble.count === 1 ? "" : "s"} heard`,
            table(["Device", "Signal"], ble.devices.map((d) => [d.name || "Unnamed", `${d.rssi} dBm`])),
          ),
      wifi.length
        ? block(
            "wifi",
            `All Wi-Fi networks (${wifi.length})`,
            table(["Network", "Channel", "MHz", "Signal"], wifi.map((n) => [n.ssid || "Hidden", n.channel ?? "?", n.frequency, `${n.signal}%`])),
          )
        : "",
      zigbee.length
        ? block(
            "zigbee",
            "Energy values",
            table(["Zigbee channel", "Average", "Peak"], zigbee.map((c) => [c.channel, `${c.average}%`, `${c.peak}%`])),
          )
        : "",
    ].join("");
  }

  _render() {
    if (!this._config) return;
    if (!this.shadowRoot) {
      this.attachShadow({ mode: "open" });
      this.shadowRoot.innerHTML = `<style>${CSS}</style><ha-card><div class="wrap"></div></ha-card>`;
      this.shadowRoot.addEventListener("click", (ev) => {
        if (ev.target.closest?.("button.scan")) this._scan();
      });
      // "toggle" does not bubble, so listen in the capture phase.
      this.shadowRoot.addEventListener(
        "toggle",
        (ev) => {
          this._open ??= new Set();
          const id = ev.target.dataset.id;
          if (ev.target.open) this._open.add(id);
          else this._open.delete(id);
        },
        true,
      );
    }
    const s = this._state || {};
    const last = s.last;
    const running = Boolean(s.running);
    const sub = running
      ? s.phase === "zigbee"
        ? "Measuring radio energy…"
        : "Scanning Wi-Fi…"
      : last
        ? `Last scan ${new Date(last.time).toLocaleString(this._hass?.locale?.language, { dateStyle: "medium", timeStyle: "short" })}`
        : "Takes about 15 seconds. Zigbee devices can respond slowly meanwhile.";
    let body = "";
    if (running) {
      body = this._zigbeePanel(s.live || [], null, null);
    } else if (last) {
      body =
        this._wifiPanel(last.wifi) +
        this._zigbeePanel(last.zigbee.channels || [], last.zigbee, s.previous?.zigbee) +
        this._advice(last.zigbee) +
        this._details(last);
    }
    this.shadowRoot.querySelector(".wrap").innerHTML = `
      <div class="head"><div><h2>${esc(this._config.title || "Radio scan")}</h2><div class="sub" aria-live="polite">${sub}</div></div>
      <button class="scan" ${running ? "disabled" : ""}>${running ? "Scanning…" : "Scan"}</button></div>
      <div class="bar ${running ? "on" : ""}"><i style="width:${running ? Math.max(3, (s.progress || 0) * 100) : 0}%"></i></div>
      ${this._error ? `<div class="err">${esc(this._error)}</div>` : ""}${body}`;
  }
}

if (!customElements.get("radio-scan-card")) {
  customElements.define("radio-scan-card", RadioScanCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "radio-scan-card",
    name: "Radio Scan",
    description: "One-time scan of Zigbee, Wi-Fi and Bluetooth on 2.4 GHz",
  });
}
