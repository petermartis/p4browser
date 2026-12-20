# Install p4browser — no firmware build required

**Supported hardware:** Guition JC8012P4A1: ESP32-P4, 16 MB flash, 32 MB PSRAM,
10.1-inch MIPI panel and GSL3680 touch, with its working factory ESP32-C6
ESP-Hosted Wi-Fi firmware. This is not a generic ESP32 image. A completely
blank or incompatible C6 must be programmed separately; the P4 installer
cannot provision a blank C6 over SDIO. Do not erase the C6.

## 1. Download the complete release

Open <https://github.com/petermartis/p4browser/releases/latest> and download
**`p4browser-jc8012p4a1-<version>.zip`** from **Assets** — not GitHub's automatic
"Source code" archives and not the app-only `p4browser.bin`. Extract the ZIP.
It contains all four P4 flash components, a merged factory image, installers
for macOS/Linux/Windows, SHA-256 checksums, and a Docker-ready renderer.
No ESP-IDF, compiler, Node installation or source clone is needed.

You need Python **3.9 or newer**, a USB **data** cable, Internet access for the
initial installer dependencies, and a host for the renderer (an existing
renderer can be reused). Linux may need the distribution's `python3-venv`
package and serial-device group access. Windows/macOS may need the CH340
USB serial driver if no serial port appears. Install Python first if absent;
on Windows use the Python installer that provides the `py` launcher.

## 2. First-flash the board

Connect to a serial-capable USB-C port: CH340 UART or P4 USB Serial/JTAG.
Close serial monitors first. Open a terminal in the extracted folder.

**macOS/Linux:**

```sh
sh install.sh
```

**Windows (Command Prompt or PowerShell):**

```bat
.\install.cmd
```

The helper creates a private `.flash-venv`, installs pinned esptool 4.12.0,
verifies the package, and asks you to type **FLASH** before writing anything.
If multiple USB devices are present it refuses to guess. List ports with
`sh install.sh --list-ports` (Windows: `.\install.cmd --list-ports`), then pass
`--port /dev/cu.usbserial-110`, `--port /dev/ttyUSB0`, or `--port COM3`.
You can inspect the planned command with `--dry-run --port YOUR_PORT`.
`python3 flash.py --check` checks the extracted package without installing
anything or accessing hardware (Windows: `py -3 flash.py --check`).

> **Factory install erases ALL P4 flash, including Wi-Fi, saved settings and
> any existing application.** It does not erase the separate C6. For an existing
> p4browser installation, use OTA below instead. This release's installer never
> uses esptool's `--force` security override and explicitly targets ESP32-P4.

The factory binary is flashed at **0x0**. Its internal images are already
placed at the correct offsets: bootloader **0x2000**, partition table **0x8000**,
initial OTA data **0xd000**, and application **0x10000**. Never flash the merged
factory image at the application offset. esptool verifies the write and resets
the board. If automatic reset does not start the app, briefly press RESET or
power-cycle. If connecting fails, hold BOOT, tap RESET, release BOOT and retry.

## 3. Start the renderer (or reuse your existing one)

The ESP is a display/touch client, not a standalone full web browser. It needs
an always-on renderer host on the LAN. Install Docker with Compose v2 on that
host (Docker Desktop or Docker Engine; Synology Container Manager also works).
The included Dockerfile supports Linux amd64 and arm64 via Debian Chromium.
The tested container build is amd64; ARM64 and native Windows flashing require
hardware/platform validation. Docker builds download Node, Chromium, fonts and
locked npm dependencies; first build needs Internet and roughly 1 GB of disk.

In the extracted package's `renderer` directory, copy `.env.example` to `.env`
and set `DASHBOARD_URL` to your dashboard's actual URL. The default renders
Example Domain for an initial smoke test. Then:

```sh
docker compose up -d --build
```

This starts the renderer with restart-on-reboot behavior, WebSocket port
**9100**, and control/status port **5052**. The host's Docker engine must also
start at boot. Do not start a second renderer on an occupied port: if you
already have one, skip this step. Logs: `docker compose logs --tail=100`.
Stop this deployment with `docker compose down`.

**Container networking matters:** `127.0.0.1` in a dashboard URL refers to the
container, not the NAS. Use the dashboard server's LAN address, for example
`http://192.168.1.100:5051/`, or another address reachable from the container.
The `.env` file is read by Compose; `PIN_URL` pins this URL regardless of the
board's stored dashboard URL. Changing it needs `docker compose up -d` again.
The renderer doesn't install Homey Dashboard Studio or provide credentials for
it. Your existing dashboard must be available and authenticated as required.
The optional `dashboard-server.js`/`dashboard.html` is a different, simple Homey
toggle dashboard; it is not started by this Compose service.

> **Trusted LAN only.** Board configuration/OTA and renderer control are not
> authenticated or TLS-protected. Restrict ports 80 (board), 9100 and 5052 to
> trusted devices; never port-forward them to the Internet. This renderer uses
> Chromium without its sandbox inside a non-root, capability-dropped container;
> only render trusted pages. The shared provisioning Wi-Fi password is public,
> not a unique device security credential.

## 4. Configure the new board

The boot console shows actual display, touch, C6, Wi-Fi and renderer progress.
Tap **Configuration**. Enter:

- **Wi-Fi SSID/password:** your 2.4 GHz network credentials.
- **Renderer host:** your renderer machine's LAN IP (not `localhost`).
- **Renderer port:** `9100`.
- **Dashboard URL:** the page reachable by the renderer. When using the included
  Compose service, its `DASHBOARD_URL` pin takes precedence.

Save. New Wi-Fi credentials cause a reboot. Without saved Wi-Fi the board also
creates access point **p4browser**, password **p4browser1**: join it and manually
open **http://192.168.4.1** to configure from a phone or laptop. Do not rely on a
captive-portal popup. When the board joins home Wi-Fi, reconnect the phone to
that network; the setup AP is replaced by station mode.

The console remains until the first successfully decoded JPEG, then the
dashboard takes over. Without frames, settings opens after approximately
30 seconds from remote initialization; a manual settings screen stays open
until you close it. During video, a 3-second hold opens settings. If a steady
hold is unreliable, reboot and use the explicit console Configuration button.
The compiled defaults point to the reference NAS `192.168.1.100:9100`; change
these on a different LAN. No personal Wi-Fi/Homey credentials are bundled.

## 5. Verify, then use OTA for future updates

The assigned IP appears during boot and can be found in your router's DHCP
leases. Open `http://BOARD_IP/bootlog` for the retained boot milestones and
`http://BOARD_IP/state` for runtime diagnostics. Expect connected Wi-Fi,
received/decoded frame counters increasing, and zero decode failures.
Renderer diagnostics: `http://RENDERER_IP:5052/status`.

For later updates use the separate **application-only** `p4browser.bin` asset,
not the factory binary:

```sh
curl --fail --max-time 300 -X POST --data-binary @p4browser.bin http://BOARD_IP/ota
```

Verify it against the release's `SHA256SUMS` first (`sha256sum` on Linux,
`shasum -a 256` on macOS, `Get-FileHash -Algorithm SHA256` on Windows). OTA
preserves settings and uses the existing A/B partitions. **Never send the
factory image to `/ota`.**

## Maintainers: produce the same package again

From the repository root, using a Python environment containing esptool 4.12.0:

```sh
python firmware/tools/test_release_package.py
python firmware/tools/make_release.py --build /path/to/validated/build \
  --output /path/to/NEW-output-directory --version v2026.12.20.1
```

The builder reads the real build's `flasher_args.json`, validates chip/settings
and offsets, checks source/prebuilt consistency, merges with esptool, compares
every embedded image byte-for-byte, and proves all intervening gaps are erased
FF bytes rather than a device's NVS dump. It copies only an explicit allowlist
from the sanitized repository, never a live deployment directory. It records
firmware source provenance, emits checksums for every bundled file, and runs
the installer integrity check. Package the reviewed, committed source tree;
release tag points to the packaging commit. Hashes detect corruption, not
malicious substitution of both a file and its checksum; obtain assets from
the trusted GitHub release.
