# Changelog

All notable changes to this project are documented in this file.

## [0.3.1] - 2026-12-30

### Changed

- The config entry no longer goes into `setup_retry` when the station is not
  reachable at startup: it stays loaded and the entities recover on their own.
- Wait up to 10 s for the station to appear in BLE advertisements before
  failing a read ("Device not found").
- After 5 failed updates in a row polling slows to 60 s until the station
  answers again (logged at INFO on reconnect).

## [0.3.0] - 2026-12-01

Fork of davidhdz/ha_growatt_vita 0.2.1 for the Growatt INFINITY 2000 PRO.

### Added

- Protocol **v5** (header `0001 0005`, payload XOR-masked with `"Growatt"`,
  key-request token), selected by `PROTOCOL = 5`. v7 code is kept.
- Expansion battery sensors: SoC (reg 189), temperature (192), output power
  (191), remaining runtime (204), plus total remaining runtime (39).
- Expansion battery input power (reg 190), time-to-full sensors (regs 30, 203, 38) and battery voltage (17).
- `number` platform: AC charging power limit (holding register 44, FC6).
- Holding-register reads (FC3) in the BLE client.
- `FrameAssembler` for replies split over several notifications.

### Changed

- Remaining runtime is now named "Main battery remaining runtime" (reg 31).
- Polling retries up to 3 times (with reconnect) before marking entities
  unavailable.

### Fixed

- Switching an output off wrote the "on" value, so the output turned back on.
  Off now writes `0`.

## [0.2.1] - 2026-10-30

### Added

- CI workflow running hassfest and the HACS validation action.
- `icon@2x.png` (512×512) alongside the standard integration icon.

### Changed

- Brand icon optimized (800×800 16-bit → 256×256 8-bit) for faster loading.
- Device identifiers in `PROTOCOL.md` (MAC addresses, BLE name and serial)
  redacted.

### Fixed

- `manifest.json` keys sorted as required by hassfest.
- Removed `cryptography` from `requirements`: it is already provided by Home
  Assistant and must not be listed by a custom integration.

## [0.2.0] - 2026-10-29

### Added

- Energy counters (kWh) computed by integrating the power sensors over time:
  AC output, AC input, solar input, DC output and USB.
- `RestoreSensor`-backed accumulation: values survive Home Assistant restarts.
- Gaps longer than 90 s (HA stopped, BLE outage) are skipped so they do not
  create false jumps in the accumulated energy.

### Changed

- Remaining runtime is now exposed in hours (`h`) so Home Assistant renders it
  as `Xh Ym` (e.g. `6h 27m`) instead of a raw minute count.

## [0.1.0] - 2026-10-15

### Added

- Initial release.
- BLE (v7 AES) transport with automatic Bluetooth discovery.
- Read-only sensors: battery SoC, temperature, AC/DC/USB/solar power, AC input
  and output voltage/frequency, remaining runtime, fault/warning flags and the
  emergency-LED mode.
- Switches for the AC, USB and DC outputs plus Power boost (Watt+).
- Config flow (Bluetooth discovery + manual MAC address entry).
