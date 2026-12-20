# Build & flash

**Installing rather than developing?** Use the [complete-release deployment guide](deploy.md).
The GitHub release ZIP includes every P4 first-flash image, a factory installer,
and a Docker-ready renderer; no firmware compilation is needed. The remainder
of this document covers building and advanced/manual deployment.

## Firmware

### Toolchain

ESP-IDF **5.5** (`idf.py set-target esp32p4`). The `tools/idf55` wrapper shows
the manual-env approach used on the Synology NAS (its `export.sh`
`detect_python.sh` clobbers `"$@"`, so the env is exported by hand — see the
script for the exact exports and two IDF 5.5 compatibility notes:
`IDF_MAINTAINER=1` to demote the toolchain-version gate, and the
`esp_hosted` Kconfig `$(ESP_IDF_VERSION)` macro neutralized for 5.5).

On a normal dev machine:

```sh
. ~/esp/esp-idf/export.sh
cd firmware
idf.py set-target esp32p4
idf.py build
```

Component manager downloads LVGL 9.3.0, `esp_wifi_remote`, `esp_hosted`
2.12.12 and the GSL3680 driver into `managed_components/` (gitignored;
pinned in `dependencies.lock`).

### Flash

The P4's USB serial is usually on a machine with a free USB port (in this
deployment: a Mac, over the CH340). The build artifacts live on the build
machine; copy them to the flashing machine (e.g. `tools/macssh.py put`), then:

```sh
esptool --chip esp32p4 -b 460800 --before default_reset --after hard_reset \
  write_flash --flash_mode dio --flash_size 16MB --flash_freq 80m \
  0x2000 bootloader.bin \
  0x8000 partition-table.bin \
  0xd000 ota_data_initial.bin \
  0x10000 p4browser.bin
```

(`tools/flash.sh SERIAL_PORT [BUILD_DIRECTORY]` performs a confirmed developer first flash; `tools/macssh.py`
wraps `ssh`/`sftp` to the Mac with credentials from the environment —
`MAC_SSH_HOST` / `MAC_SSH_USER` / `MAC_SSH_PASSWORD`.)

Expected: ~3.0 MB written, hash verified, then `hard_reset`. Boot takes ~15 s
(Wi-Fi + renderer connect). Verify:

```sh
curl http://<board-ip>/state
```

Board IP in the reference deployment: `192.168.3.129` (DHCP on the home
LAN). The serial console (`cu.usbserial*` on the Mac) is **ground truth** for
boot problems — see troubleshooting.

### Prebuilt application updates (existing installations)

`firmware/prebuilt/p4browser.bin` is the latest **application-only** image. Its
`SHA256` sidecar contains the expected SHA-256 digest; `VERSION` records the build
date, byte count and feature summary. It does not contain per-device NVS
credentials. Verify before uploading:

```sh
cd firmware/prebuilt
# Linux; on macOS replace sha256sum with shasum -a 256
sha256sum p4browser.bin
cat SHA256
curl --fail --max-time 300 -X POST --data-binary @p4browser.bin http://<board-ip>/ota
```

Compare the digest outputs before uploading. `/ota` writes the inactive slot,
verifies the image and changes the boot selection only after a complete upload.
It preserves Wi-Fi and renderer settings. This path requires an already-running
p4browser with the repository's A/B partition layout; a blank device needs the
full first-flash build artifacts listed above. USB recovery can write the app
only to the active slot, but first determine that slot from the boot log or OTA
metadata—do not assume it is always `0x10000`.

After an update, verify `GET /boot`, `/bootlog`, and `/state`. The console hands
over only after the first successful JPEG decode; a single initial connection
failure before DHCP completes is expected and is not a reboot loop.

### Firmware regression checks

From `firmware/`:

```sh
python3 tools/test_wifi_recovery.py
python3 tools/test_boot_config_contract.py
cc -std=gnu11 -Wall -Wextra -Werror -fsanitize=address,undefined \
  -DBOOT_STATUS_HOST_TEST -Imain \
  tools/test_boot_status.c main/boot_status.c -o /tmp/p4browser-boot-status-test
/tmp/p4browser-boot-status-test
```

The Python tests check source-ordering contracts; they are **not** a substitute
for real Wi-Fi tests. The native C test exercises the actual boot-log buffer:
timestamps, control-character sanitization, rolling rows, small destination
buffers, long-line truncation and history freeze at video handoff. On hosts
whose `/tmp` is noexec, choose an executable output directory instead.

Hardware acceptance: a normal reboot reconnects and decodes frames; a boot with
the renderer unavailable keeps console status visible, opens configuration after
the grace period, then automatically returns to video when the renderer is
restored. Compare `/boot` across a dashboard reload to ensure it does not reboot.
A human must confirm LCD readability and touch behavior.

## Renderer

### Setup

```sh
cd renderer
npm install                 # puppeteer-core, ws
python3 fetch_chrome.py     # downloads chrome-headless-shell (or point puppeteer at an existing Chrome)
```

Fonts: the reference deployment ships a font cache/config directory next to
the renderer (`fontcache/`, `fontconf/`) so the dashboard's webfonts render
deterministically headlessly.

### Run (development)

```sh
PORT=9100 PIN_URL=http://<homey>:5050/viewer.html RENDERER_LOG=/tmp/renderer.log node renderer.js
```

### Run as a systemd user service (Synology DSM)

Template in `systemd/nas-renderer.service`. Install:

```sh
mkdir -p ~/.config/systemd/user
cp renderer/systemd/nas-renderer.service ~/.config/systemd/user/
# edit: ExecStart path, PIN_URL, RENDERER_LOG
systemctl --user daemon-reload
systemctl --user enable nas-renderer
systemctl --user start nas-renderer
```

**DSM notes (hard-won):**

- DSM's user systemd needs `XDG_RUNTIME_DIR=/run/user/<uid>` in the calling
  shell: `XDG_RUNTIME_DIR=/run/user/1026 systemctl --user ...`.
- `journalctl --user` returns "No journal files were found" for user services
  on this DSM — **use `RENDERER_LOG`** (the renderer logs everything there,
  including the per-5 s `cap=` stats and watchdog events).
- The unit runs the watchdog (`renderer_watchdog.py`), which respawns node;
  `Restart=always` covers the watchdog itself.

### Run on a Raspberry Pi (no NAS needed)

The renderer is just a Node.js + headless Chromium process — it runs on **any**
always-on Linux box. A **Raspberry Pi** (4 or 5, 4 GB+ RAM recommended) is a
great fit and needs no NAS. `renderer_watchdog.py` is already host-agnostic: it
reads `NODE`, `SCRIPT`, `CHROME_PATH` and `PORT` from the environment and only
applies the NAS-specific lib/fontconfig overrides when those paths exist (a Pi
skips them and uses system defaults).

**1. Raspberry Pi OS** (64-bit bookworm) — install Node 22 + system Chromium:

```sh
curl -fsSL https://deb.nodesource.com/setup_22.x | sudo -E bash -
sudo apt update
sudo apt install -y nodejs chromium python3
```

**2. Clone the renderer and install its npm deps:**

```sh
git clone https://github.com/petermartis/p4browser.git ~/p4browser
cd ~/p4browser/renderer
npm install                 # puppeteer-core, ws
```

No `fetch_chrome.py` needed — you use the system Chromium at `/usr/bin/chromium`.

**3. Install the systemd user service:**

```sh
mkdir -p ~/.config/systemd/user
cp renderer/systemd/pi-renderer.service ~/.config/systemd/user/
# edit PIN_URL (and ExecStart/SCRIPT if you didn't clone to ~/p4browser)
systemctl --user daemon-reload
loginctl enable-linger $USER        # keep the user service alive after logout/boot
systemctl --user enable --now pi-renderer
```

**4. Point the board at the Pi** (board config screen: renderer host = the Pi's
IP, port 9100).

**Verify:**

```sh
curl http://<pi-ip>:5052/status        # control server: what it's rendering
journalctl --user -u pi-renderer -f    # renderer + watchdog logs
```

**Pi notes:**
- The 2 GB Pi5 runs it but is tight — a sustained-animating dashboard plus a
  page reload can exhaust RAM (a blank flash). 4 GB+ is comfortable; the code
  already caps Chrome to avoid the runaway that pegged the 2 GB model.
- `journalctl --user` works on Raspberry Pi OS (unlike DSM, where you must use
  `RENDERER_LOG`).
- Same env vars as the NAS deployment (see `renderer.md` §Environment
  variables); the Pi unit additionally sets `CHROME_PATH=/usr/bin/chromium`,
  `NODE` and `SCRIPT`.

## Configuration (board UI)

1. Long-press the screen for 3 s → config screen.
2. Set Wi-Fi (if not already on the right network), renderer host/port, and
   the dashboard URL.
3. **Save&apply** — Wi-Fi reconnects / renderer endpoint hot-restarts.
4. Brightness: slider on the config screen, or `GET /brightness?level=0-100`
   (persisted, LEDC PWM on GPIO23).

## Operational endpoints (board, port 80)

`/state` · `/health` · `/config` (POST) · `/url?u=` (local-mode nav) ·
`/brightness?level=` · `/screen?cfg=0|1` · `/boot` · `/bootlog` · `/reboot` · `/factory` · `/ota` (POST) · `/fill`
(panel fill test) — see `architecture.md` §Control & diagnostics.
