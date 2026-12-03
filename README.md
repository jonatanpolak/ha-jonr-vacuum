# Jonr P20 Pro (`xtl.vacuum.xm2216`) for Home Assistant

[![Validate](https://github.com/jonatanpolak/ha-jonr-vacuum/actions/workflows/validate.yaml/badge.svg)](https://github.com/jonatanpolak/ha-jonr-vacuum/actions/workflows/validate.yaml)

Dedicated, zero-dependency Home Assistant custom integration for local **miIO UDP/54321 (MIoT v4)** control of the **JONR P20 Pro** (`xtl.vacuum.xm2216`) robot vacuum & base station, built for Home Assistant `2026.1+` with optional Xiaomi Cloud map rendering.

## Features

- **100% local LAN control via AES-128-CBC miIO (`UDP/54321`):** Uses Home Assistant's bundled `cryptography` library with chunked `get_properties` polling (`chunk_size=8` by default) and automatic single-property fallback.
- **Full `vacuum` entity (`StateVacuumEntity` + `VacuumActivity` + HA `2026.12` `Segment` support):**
  - `start`, `pause` (`2.7`), `stop` (`17.3 stop-clean` so open tasks are properly closed), `return_to_base` (`16.1`), `locate` (`17.4`), `clean_spot` (`17.1 [6, ""]`), `set_fan_speed` (`quiet`, `standard`, `strong`, `turbo`), `async_get_segments` / `async_clean_segments` for native room cleaning, and `vacuum.send_command`.
- **Complete Robot & Base Station Controls:**
  - `select`: Clean mode, Suction power, Mop water level, Clean passes (`1`/`2`), Mop route precision, Carpet strategy, Auto dust empty frequency, Mop wash interval, Mop wash water temperature, Mop drying duration.
  - `switch`: Auto mop drying, Mop augment, Auto detergent solution, Do Not Disturb, Resume after recharge, Child lock, Carpet suction boost, Clean carpets twice, Clean carpets first, Save map, Multi-floor maps, ErP power saving.
  - `number`: Voice volume (`0–100%`).
  - `button`: Stop & clear task, Locate robot, Quick map build, Wash mop pads, Dry mop pads, Empty dustbin, Refresh cloud map, and Consumable reset buttons.
- **Telemetry, Error/Message Decoding & Consumables:**
  - Battery, Detailed status, Task state, Return status, Dock activity, Clean time/area + Total counters, Decoded Robot error (`17.35`), Dock error (`17.79`), Status message (`17.36`), Tank/Dust bag/Tray statuses (`17.51–17.54`), Remaining % for all 7 consumables (`17.32`), and `binary_sensor` problem alerts.
- **Optional Xiaomi Cloud Map (`image` entity):** When optional Xiaomi Cloud tokens are added in **Configure**, fetches and decodes the XTL LZ4 floor plan and renders it to PNG in pure Python.
- **UI Configuration & Translations:** English and Polish (`en`, `pl`), Reconfigure flow, Options flow (`rooms_map`, chunk size, polling interval, optional cloud map credentials), and redacted Diagnostics.

## Network Note for Cross-VLAN Setups

Jonr P20 Pro firmware (`4.5.6_0805`) ignores local `UDP/54321` packets originating outside its own subnet. If Home Assistant runs in a different VLAN from the robot, add a router **SNAT / Masquerade** rule for Home Assistant traffic toward `<robot_ip>:54321/udp`.

## Installation

### Home Assistant Marketplace / HACS (Custom Repository)

1. Open **Settings -> Marketplace** (or **HACS -> Integrations**).
2. Add custom repository `https://github.com/jonatanpolak/ha-jonr-vacuum` with category **Integration**.
3. Install **Jonr Vacuum (P20 Pro / MIoT v4 Local)** and restart Home Assistant.
4. Go to **Settings -> Devices & Services -> Add Integration -> Jonr Vacuum** and enter the robot's local IP address and 32-character miIO token.

## Service Examples

```yaml
action: jonr_vacuum.clean_rooms
data:
  room_ids: [3, 4]
  clean_count: 2
  stop_first: true
```

```yaml
action: jonr_vacuum.clean_zone
data:
  coordinates: [305, 402, 354, 422]
  clean_count: 1
  stop_first: true
```
