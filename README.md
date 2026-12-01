# Growatt Infinity 2000 Pro (BLE) — Home Assistant

> **Fork of [davidhdz/ha_growatt_vita](https://github.com/davidhdz/ha_growatt_vita)**
> (MIT). The original integration speaks the *v7 AES* BLE protocol and was
> validated on a VITA 500 PRO. This fork adds support for the
> **Growatt INFINITY 2000 PRO** (protocol **v5**, GATT `FF02` reads `GRT3`),
> its **expansion battery**, and an **AC charging power limit** control.
> Many thanks to David H for the original work, the register map and
> `PROTOCOL.md`.

> **AI-assisted:** the v5 support, expansion-battery registers and charge limit
> were reverse-engineered from a Bluetooth HCI capture of the official Growatt
> app and developed with the help of AI (Claude). Everything marked
> *confirmed* below was checked against the app on real hardware.

A Home Assistant custom integration for **Growatt portable power stations**
over Bluetooth LE — no cloud, no dongle.

> ⚠️ The device accepts **only one BLE connection at a time**. While Home
> Assistant is connected the phone app cannot connect, and vice-versa.

## What is different from upstream

| | upstream 0.2.1 | this fork |
|---|---|---|
| Protocol | v7 (AES) | **v5 (XOR `"Growatt"`)**, selected with `PROTOCOL = 5` in `protocol.py` (v7 code kept) |
| Expansion battery | – | SoC, temperature, output power, remaining runtime |
| Runtime | main battery only | per battery **and total** (matches the app) |
| Charge limit | – | `number` entity, AC charging power limit (400–1800 W) |
| Switch off | wrote the "on" value (turned it back on) | writes `0`; the Infinity 2000 Pro honours the value |
| Polling | one failure → unavailable | 3 attempts with reconnect |

The integration `domain` is still `growatt_vita`, so an existing config entry
keeps working. **Do not install this fork and the upstream integration at the
same time** — they share the domain.

## Requirements

- Home Assistant 2024.10 or newer.
- A Bluetooth adapter reachable by HA. An **ESPHome Bluetooth proxy**
  (ESP32, `bluetooth_proxy: active: true`) is recommended: replies are up to
  ~280 bytes and need an MTU of ~500, which proxies negotiate and some USB
  adapters do not (they stay at 23).
- The power station must be powered on and within range.

## Installation

### HACS

1. HACS → ⋮ → **Custom repositories**.
2. Add `https://github.com/AlexSoft132/ha-growatt-infinity-2000-pro`, category
   **Integration**.
3. Install **Growatt Infinity 2000 Pro (BLE)** and restart Home Assistant.

### Manual

Copy `custom_components/growatt_vita` into your HA `config` directory and
restart.

## Configuration

The device is auto-discovered over Bluetooth (`manufacturer_id 14919`), or add
it manually via **Settings → Devices & Services → Add Integration** with its
MAC address.

## Entities

Confirmed against the official app (Infinity 2000 Pro + 1 expansion battery):

| Entity | Type | Register | Notes |
|--------|------|---------:|-------|
| Battery | sensor | 18 | main battery SoC, % |
| Expansion battery | sensor | 189 | SoC, % |
| Temperature | sensor | 26 | main battery, 0.1 °C |
| Expansion battery temperature | sensor | 192 | °C |
| Expansion battery input power | sensor | 190 | W |
| Expansion battery output power | sensor | 191 | W |
| Main battery remaining runtime | sensor | 31 | min → h |
| Expansion battery remaining runtime | sensor | 204 | min → h |
| Total remaining runtime | sensor | 39 | min → h (= 31 + 204) |
| AC charging power limit | number | 44 (holding) | W, FC6 write |
| AC input voltage / frequency | sensor | 20 / 21 | V / Hz |
| AC output voltage / frequency | sensor | 22 / 23 | V / Hz |
| Input / Output power | sensor | 61 / 62 | W |
| Other power sensors, switches, energy counters | | see upstream | |

Time to full (unavailable / `0xFFFF` while discharging): main battery (reg 30)
and expansion battery (reg 203) matched the app while charging. Total time to
full (reg 38) is the sum of the two, not a parallel estimate.

Writing the charge limit and switching AC, DC and USB outputs on and off were
confirmed on real hardware. The charge-limit range (400–1800 W, step 100) is what
the official app wrote in a capture; the real limits of the firmware may be wider.

## Notes on control

On the **Infinity 2000 Pro the written value is honoured** (the app writes `1`
to switch DC output on and `0` to switch it off). The integration reads the
state register first and writes only when a change is needed.

The emergency LED is status-only (driven by the physical button).

## Do not switch off USB output on the power station

If your ESP32 Bluetooth proxy is powered from the station's USB port, switching
USB output off also switches the proxy off and Home Assistant loses control.

## Protocol

See [`PROTOCOL.md`](PROTOCOL.md); the v5 frame layout is documented there
(section *v5 (Infinity 2000 Pro)*).

## License and credits

MIT, see [`LICENSE`](LICENSE). Original work © David H
([davidhdz/ha_growatt_vita](https://github.com/davidhdz/ha_growatt_vita)).
Unofficial, not affiliated with Growatt. Use at your own risk.

---

## Українською

Це fork інтеграції [davidhdz/ha_growatt_vita](https://github.com/davidhdz/ha_growatt_vita),
переробений під **Growatt Infinity 2000 Pro**:

- протокол **v5** (XOR зі словом «Growatt», GATT `FF02` повертає `GRT3`);
- **додаткова батарея**: заряд, температура, потужність, час роботи окремо і
  загальний (збігається з додатком);
- повзунок **ліміту зарядки від мережі** (регістр 44);
- виправлено вимкнення виходів (раніше записувалось значення «увімкнено»);
- повторні спроби зв'язку, щоб короткий збій не робив сенсори `unavailable`.

Установка: HACS → Custom repositories → цей репозиторій, категорія Integration.
Рекомендується ESP32 як Bluetooth-проксі (потрібен MTU ≈ 500). Станція приймає
лише одне BLE-підключення, тож закривайте додаток Growatt. Домен лишається
`growatt_vita`, тому не ставте разом з оригіналом.
