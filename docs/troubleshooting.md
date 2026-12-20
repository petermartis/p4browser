# Troubleshooting

Hard-won lessons from bringing this system up. Order of trust for "what does
the screen actually show": **serial console > board `/state` > RTSP camera
still > vision model** (the last one hallucinated screen content repeatedly;
use OpenCV stills + a human instead).

## Diagnostic channels

| Channel | What it tells you | Gotcha |
|---|---|---|
| Board serial console (CH340 on the Mac) | Boot logs, task state, frame counters — **ground truth** | Need a serial reader (`pyserial` in a venv); the console is chatty, capture with a timeout |
| `GET /state` (board:80) | Remote client, frame age, touch gesture detector | `frame_age` growing = no frames arriving; see `firmware.md` §/state |
| LCD boot console / `GET /bootlog` | Latest 28 timestamped startup milestones, retained after video starts | Current boot only; early ROM logs still require UART |
| `GET /boot` | Reset reason and persisted total boot counter | Compare successive readings; the total is not a consecutive-crash counter |
| `RENDERER_LOG` (NAS) | `cap=` per-frame stats, `[TOUCH-IN]` CDP costs, PING lines, self-heal, watchdog | DSM `journalctl --user` is unreadable for user services — the file log is the only reliable one |
| RTSP camera still (OpenCV) | What the physical panel shows | Frame is often cropped (panel edges outside FOV); crop + upscale the region of interest; don't trust the vision model on this screen |

## Symptoms → causes

### Dashboard renders, but the config screen is rotated/mangled
The LVGL rotation mapping and the video-path rotation disagree. Check
`browser.c` flush: `lv_draw_sw_rotate` direction + the corner mapping
logical `(px,py)` → fb `(py, 1279−px)` must match `remote.c`. LVGL needs
`lv_display_set_rotation(ROTATION_90)` **and** the manual flush rotation
(PARTIAL mode).

### Black screen / garbage after a firmware change
Almost always the DSI init path was touched. `main.c`'s display path and the
`jc8012` base sequence are proven — restore them from git and bisect your
other changes.

### Panel shows stale colors after a CPU write to the framebuffer
Data cache not flushed before DMA2D read: `esp_cache_msync` (used by `/fill`).

### Tap latency: uniform ~1–1.7 s on every tap
On a dashboard that ticks (clock, auto-refresh): the **animation guard**
(`RENDERER_MIN_SEND_GAP_MS`) is permanently engaged because the change-streak
never drops below 3, queuing tap-result frames behind the gap. Verify:
renderer log sends exactly ~1 frame/s while the page changes; board
`frame_age` ≈ 1 s. Fix: the 3 s input-priority window in `renderer.js
input()` (watch for `input-bypass:` log lines after a tap). If latency is
bimodal (some taps instant, some ~1 s+), it is *not* the guard — check the
page's JS/CDN (dead widget request) or Homey API response times.

### Tap latency: nothing happens, screen looks frozen
Check in order: (1) board `/state` `input_sent` incrementing on taps;
(2) renderer log `[TOUCH-IN]` lines (board→CDP alive?); (3) renderer `cap=`
climbing (screenshot-bound loop → effective fps = 1/capMs); (4) board
`pong_age` growing (WS half-dead → lwIP, below).

### Board lwIP degrades under sustained animation
Symptom: after ~15–20 min of continuous frames, pongs stop, frames stall.
Cause: sustained ~2.5+ fps of 3 MB-equivalent traffic overwhelms the P4's
lwIP. Mitigations (in production): JPEG transport (not raw),
`RENDERER_MIN_SEND_GAP_MS=1000` animation guard, and the input-priority
window (keeps taps responsive without lifting the sustained cap). Do **not**
simply raise FPS or remove the guard to "fix" perceived sluggishness.
Tested boundary (2026-11-04): 500 ms (2 fps) under real sustained ~1.5 fps
page animation produced a near-freeze after ~10 min (50 s pong gap, 24 s
frame stall, backlog +37/5min) then self-recovered; 1000 ms (1 fps) shows
the backlog shrinking. The board's decode pipeline sustains ~1.5 fps under
load — 1 fps is the safe operating point with margin.

### Renderer "crashes" — but node never crashed
Forensics (the `crash1` episode): three service-level kills within 6 minutes,
node's own logs clean — an external actor (DSM housekeeping / another
service) killed the unit. The watchdog + `Restart=always` recover it; the
kill's source is fingerprinted via the watchdog log (`WATCHDOG_LOG`) when the
next one lands. Companion failure class: **page hang** — screenshot timeouts
×60+, stale frame resends, board `frame_age` frozen for minutes; a hung
page (JS deadlock / dead CDN request) with no recovery. Fix deployed:
self-heal page reload after `RENDERER_SHOT_RELOAD_AFTER` (8) consecutive
timeouts — verify on next hang by the `reloading page (self-heal)` log line.

### Wi-Fi drops after a firmware flash / C6 re-init
Brief C6 re-init on boot can drop the STA for a few seconds; the board
recovers (watch `/state` come back). Persistent drop: check the embedded C6
firmware version matches `esp_hosted` (2.12.12 ↔ `c6_fw_2_12_12.bin`).

### Reboots every ~28 seconds while Wi-Fi never connects

Capture at least 60 seconds of UART output at **115200 baud** before resetting
or changing credentials. The confirmed firmware failure signature is:

```text
STA disconnected: reason=2
... C6 re-init ...
assert failed: netif_add ... (netif already added)
Rebooting...
```

This is a **host-side network-interface lifecycle bug**, not a renderer crash.
A disconnected interface can be DOWN but still registered with lwIP. The old
recovery stopped Wi-Fi, immediately removed hosted RPC event producers, then
restarted the C6 while retaining that registration. A lost/pending STOP event
followed by another START attempted to add the same interface again.

Current recovery attempts `esp_wifi_stop()` and `esp_wifi_deinit()`, deinitializes
hosted event producers, acknowledges a queue barrier on the default event loop,
and explicitly calls `esp_netif_action_stop()` on retained Wi-Fi interfaces
before initializing the next generation. The STA handle stays valid for remote
clients. A barrier timeout refuses the new generation; it does not bypass the
lwIP assertion. Do not patch lwIP to suppress the assertion, or condition cleanup
only on whether the interface is UP.

### Wi-Fi authentication fails although the SSID is unchanged

Check visibility, actual security and selected BSSID rather than assuming a
changed password. The ESP-IDF reason codes are:

- **2:** authentication expired.
- **202:** authentication failed/rejected.
- **211:** no AP satisfying the configured authentication-mode threshold.

Older firmware printed an incorrect reason-code legend. It also raised the
minimum security threshold on each retry: WPA2 → WPA2/WPA3 → WPA3. That excludes
a WPA2-only AP; it does not negotiate a better connection. All current retries
retain a WPA2 minimum. Scanning now happens **after** STA_START; scanning a
stopped driver returned 12290 (`ESP_ERR_WIFI_NOT_STARTED`), which was previously
mistaken for evidence of a wedged C6.

The P4's saved settings are authoritative, applied to C6 RAM, and read back for
an equality check without logging credential values. A scan collects matching
APs in signal order. Retries explicitly select a visible BSSID/channel and try
alternatives rather than repeatedly relying on the same automatic choice.

In hardware testing, unpinned attempts repeatedly returned 2/202 while explicit
selection of a strong WPA2 AP connected with the **unchanged saved credentials**.
This narrows the original failure to AP selection/configuration; it does not
prove why a particular AP rejected authentication. Identifying that requires an
AP-side log or a controlled A/B test. Preserve NVS and do not factory-reset or
change router security merely because one ESP cannot authenticate.

### Board black/garbled after a NAS reboot; config screen never appears

The board froze on its last frame when the NAS rebooted and, after a power
cycle, showed only a black screen or a few overlapping lines of boot text.
Three independent things, in the order to check:

1. **The renderer (or its boot autostart) is down.** The board retries the
   renderer forever. Older firmware gated the panel black before receiving a
   frame; current firmware keeps the live boot console visible.
   `ps -eo pid,lstart,args | grep '[r]enderer.js'` and compare the start time
   to `uptime -s`. If the renderer started long after boot (when someone
   started it by hand), the boot autostart didn't fire.

   **Enabling the systemd *user* unit + linger is necessary but not always
   sufficient.** On some Synology DSM releases the user session manager starts
   at boot but does not reliably pull `default.target` wants into it, so
   `nas-renderer.service` / `nas-dashboard.service` never start until a human
   logs in. The robust fix is a **root boot trigger** in `/usr/local/etc/rc.d/`
   that starts the user services explicitly. The DSM journal is `Storage=volatile`
   by default, so boot-time evidence is wiped by the very reboot you're
   debugging — switch journald to `persistent` (see `build-and-flash.md`) to get
   a readable log next time.

   The renderer is normally brought up this way:

   ```sh
   su - "$RUN_USER" -c 'XDG_RUNTIME_DIR=/run/user/<uid> \
     DBUS_SESSION_BUS_ADDRESS=unix:path:/run/user/<uid>/bus \
     systemctl --user start nas-dashboard.service nas-renderer.service'
   ```

2. **The board has no boot fallback (older firmware).** `remote_ui_ready()`
   hides the local UI and gates the LVGL flush black as soon as buffers
   allocate, *before* any connection exists — so "renderer down" looked like a
   dead black panel with no way to see what was wrong.

   **Fix (in `remote.c`): a boot watchdog.** After entering remote mode, if **no
   frame arrives within ~30 s**, it opens the **config screen with a
   mode-aware instruction line** — "No Wi-Fi, set SSID+password, tap SAVE" vs
   "No stream from `<host>:<port>`, check the renderer / fix the address, IP:
   …". The moment frames resume it closes itself and retires. It only closes the
   screen it opened, stops re-opening if you back out, and (by design) **retires
   permanently after the first frame ever lands** — so a renderer that dies
   *mid-session* keeps the last good frame (the socket watchdogs drive the
   reconnect); the config screen is a boot-time safety net, not a mid-session
   one. `curl http://<board>/state | grep settings:` shows `settings: open=1`
   when it is up.

   The "stream alive" signal must be **frames *received*, not frames decoded** —
   while the config screen is up the receive loop still counts frames but skips
   decoding, so a decoded-count would never detect recovery.

3. **The boot splash overlapped.** Physical panel dimensions are portrait
   800×1280, but LVGL uses **logical landscape 1280×800** coordinates after
   rotation. Independent centred title/body blocks overlapped. Current firmware
   uses a single full-screen flex column: header, 28-row monospace boot log,
   footer. Legacy/debug objects stay hidden. The console remains visible until
   the first JPEG **decodes successfully**, not merely until buffers allocate.
   See [firmware.md](firmware.md#boot-console-and-video-handoff).

### Board IP unknown / unreachable
It is DHCP on the home LAN. Reference deployment: `192.168.3.129`. If the
NAS is on a different subnet, scan for port 80 or use the serial console
(Wi-Fi IP is printed at boot).

## Environment gotchas

- **Synology DSM user services:** `XDG_RUNTIME_DIR=/run/user/<uid>` required;
  user `journalctl` empty (see build-and-flash.md); scratch dirs under
  `/volume1/hermes/cache/` are pruned after 24 h — keep persistent tools
  outside it.
- **`/tmp` on the NAS is noexec** — copy any downloaded binary to a
  `/volume1/` path before executing.
- **Mac SSH from the NAS:** use the paramiko venv + `tools/macssh.py`
  (credentials via env vars); the CH340 flash port is on the Mac.
- **esptool for the P4:** `--chip esp32p4`, 460800 baud works reliably;
  `--before default_reset --after hard_reset`.
