# p4browser

A full web-rendering browser for the **Guition JC8012P4A1** (ESP32-P4, 10.1"
800×1280 MIPI-DSI touchscreen). A headless Chromium running on any always-on
Linux box — a Synology NAS in this deployment, but a **Raspberry Pi** or any
Linux server works just as well — renders any web page (in this project, the
**Homey Pro Dashboard Studio** home-automation dashboard) and streams the
frames over the LAN as JPEGs to the ESP32-P4, which decodes them in hardware
and drives the DSI panel. Touch input on the board travels back over the same
WebSocket and is injected into the page via Chrome DevTools Protocol, so the
dashboard's own controls (switches, sliders, widgets) work directly on the
wall display.

## Installing on a new device? Start here

**[Follow the step-by-step installation guide →](docs/deploy.md)**

It explains exactly what to download, how to open a terminal, the commands for
Windows/macOS/Linux, Wi-Fi setup, and what you should see at each step. No
firmware compilation is needed. You need the matching Guition JC8012P4A1 and
an always-on renderer computer/NAS; the flashing computer can be that same host.

**[Download the complete installation ZIP from Releases →](https://github.com/petermartis/p4browser/releases/latest)**
Choose `p4browser-jc8012p4a1-<version>.zip` under **Assets**, not "Source code"
or the update-only `p4browser.bin`. Extract it and open **`START_HERE.md`**.
Factory installation erases the P4's existing application/settings.

> **Security status:** the current renderer dependencies have known audit
> findings (10 high, 1 moderate). This documentation refresh does not fix them.
> Use only for trusted-LAN evaluation; do not expose it to the Internet or
> treat it as hardened production software. See the installation guide.

## How it works

```
   ┌──────────── Renderer: NAS / Pi ─────────────┐        ┌────────────────────── Board ──────────────────────┐
   │  headless Chrome 1280×800                    │  WS    │  remote.c                                          │
   │  renderer.js: capture → diff → JPEG q70  ────┼───────┼─▶ HW JPEG decode → RGB888 1280×800                │
   │         ▲ touch injected via CDP (CDP :9222) │  :9100 │         │  RGB888→RGB565 + 90° rotate (~150ms)    │
   │  control HTTP :5052 (/reload /nav /status)   │ ◀──────┼─── touch JSON (GSL3680, 5ms poll)                │
   │  puppeteer-core, ws, node 22                 │        │  DSI double-buffered fb (800×1280 RGB565)        │
   │  systemd user service (watchdog)             │        │  LVGL 9 (local UI: config screen, gestures)      │
   └──────────────────────────────────────────────┘        │  HTTP server :80 (/state /config /url /brightness)│
                                                            └──────────────────────────────────────────────────┘
```

## Repository layout

| Path | What it is |
|---|---|
| `firmware/` | ESP-IDF 5.5 project for the JC8012P4A1 (LVGL 9.3, esp_hosted C6 Wi-Fi, HW JPEG) |
| `firmware/main/` | `browser.c` (display + local text browser + config screen wiring), `remote.c` (remote render client + touch), `settings.c` (config screen), `main.c` (HTTP server, app_main, DSI init), `p4_jc8012.c` (board init sequence) |
| `firmware/tools/` | Build wrappers (`idf55`), flash scripts, `macssh.py` (remote flashing helper) |
| `firmware/prebuilt/` | Latest prebuilt `p4browser.bin` (+ `SHA256`, `VERSION`) for flashing without an ESP-IDF toolchain |
| `renderer/` | Node.js renderer: `renderer.js` (capture/diff/send loop + CDP touch injection + plain-HTTP control server on :5052 for `/reload` `/nav` `/status`), `dashboard-server.js` (optional Homey API bridge for a simple toggle dashboard), `renderer_watchdog.py` (respawning supervisor), `systemd/` service templates for a NAS and a Raspberry Pi |
| `docs/` | Architecture, firmware, renderer, build/flash, troubleshooting, and the original design documents |

## Installation and updates

For a **new device**, use the [beginner installation guide](docs/deploy.md).
The complete release contains installers, all first-flash images and a
Docker-ready renderer. The guide starts with a test page, then explains how
to point the working display at your own dashboard. It also covers USB port
selection, connection problems and the difference between the board and host.

For **an existing installation**, follow the guide's
[OTA update instructions](docs/deploy.md#updating-an-existing-installation).
OTA uses only `p4browser.bin` and preserves settings. Never send the factory
image to `/ota`, or rerun the factory installer just to update the application.

Developers: [build firmware from source](docs/build-and-flash.md) or
[produce a complete release](docs/release-packaging.md).

## Reliability

The board and renderer are built to survive a renderer host (or the whole NAS)
rebooting underneath them:

- **Live boot console.** A landscape, monospace terminal shows timestamped
  display/touch, C6 firmware, Wi-Fi/AP selection, DHCP and renderer status. It
  stays visible until the first JPEG decodes successfully; the latest 28 lines
  remain available at `http://<board>/bootlog`.
- **Wi-Fi recovery without a panic loop.** Recovery drains old network events
  and stops the retained network interface before restarting the C6. Retries
  keep WPA2 compatibility and select visible APs instead of repeatedly using an
  unsuccessful automatic choice. Saved credentials are preserved.
- **Boot config fallback.** If no frame reaches the board within ~30 s of remote initialization,
  it shows the config screen with the right instruction (no Wi-Fi → set SSID;
  Wi-Fi but no stream → check the renderer host/port) instead of a black panel,
  and resumes video the instant frames return. See
  [`docs/troubleshooting.md`](docs/troubleshooting.md) §Board black/garbled after
  a NAS reboot.
- **Renderer autostart after a host reboot.** systemd user units + linger are
  *necessary but not sufficient* on Synology DSM — the reliable mechanism is a
  root `rc.d` boot trigger that starts the user services explicitly. Make the
  volatile DSM journal persistent so a future boot is diagnosable.
- **Socket watchdogs + self-heal** keep a half-dead WebSocket or a hung page
  from wedging the display (see [docs/troubleshooting.md](docs/troubleshooting.md)).

## Documentation

- **[Install on a new device](docs/deploy.md)** — beginner walkthrough for Windows, macOS and Linux; prerequisites, download, renderer, USB install, Wi-Fi and troubleshooting
- [Package a release](docs/release-packaging.md) — maintainer-only checks and publication
- [Architecture](docs/architecture.md) — the two rendering modes, the frame pipeline, the touch pipeline, latency budget
- [Firmware](docs/firmware.md) — file-by-file tour, display/rotation, config screen & gestures, `/state` reference
- [Renderer](docs/renderer.md) — capture loop, change-detection, animation guard & input bypass, self-heal, the plain-HTTP control server (`/reload` `/nav` `/status`), env vars
- [Build & flash](docs/build-and-flash.md) — firmware build/flash, renderer deployment on a NAS **or a Raspberry Pi**, systemd services
- [Troubleshooting](docs/troubleshooting.md) — the hard-won lessons: DSI init, lwIP animation floods, tap-latency diagnosis, crash forensics
- [Design history](docs/assignment.md) and [Remote-render plan](docs/renderer-plan.md) — the original handoff documents

## Hardware notes

- Board: Guition JC8012P4A1 — ESP32-P4 (dual-core RISC-V @ 400 MHz, 32 MB
  PSRAM, 16 MB flash), ESP32-C6 co-processor over SDIO (Wi-Fi), 10.1"
  MIPI-DSI 800×1280 panel, GSL3680 capacitive touch.
- The physical panel is **portrait 800×1280**; the standard layout is
  **landscape 1280×800** — the video pipeline and LVGL both rotate 90°
  (see `docs/firmware.md` §Rotation).
- The renderer host needs Node 22+ and a headless Chromium. Any always-on
  Linux box works — see [`docs/build-and-flash.md`](docs/build-and-flash.md)
  §Raspberry Pi for a no-NAS deployment.

## License

MIT — see [LICENSE](LICENSE).
