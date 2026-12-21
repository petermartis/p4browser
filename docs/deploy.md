# Install p4browser on a new device

This guide starts with a **new, factory-supplied Guition JC8012P4A1** and ends
with a web page displayed on its touchscreen. You do **not** need to compile
firmware or install ESP-IDF.

## Read this first

- **Supported device:** Guition **JC8012P4A1**, with ESP32-P4, 16 MB flash,
  32 MB PSRAM, the matching 10.1-inch screen/touch and working factory C6 Wi-Fi
  firmware. Do not use this package on another ESP32 board. A completely blank
  or incompatible C6 needs separate programming; this installer cannot do that.
- **Two jobs, which can use the same computer:** a computer writes the firmware
  over USB once; an always-on computer/NAS runs the **renderer**, which draws
  the web page and sends it to the screen. The ESP is not a standalone full
  web browser. If the renderer computer is off, the dashboard cannot update.
- **Erases the P4:** first installation removes its existing application and
  saved settings. It does not erase the separate C6. If p4browser is already
  installed, use [OTA updates](#updating-an-existing-installation) instead.

> **Current renderer security warning:** release v2026.12.20.1's renderer
> dependency audit reported **11 vulnerabilities: 10 high and 1 moderate**.
> The documentation refresh does not fix those dependencies. This package is
> for trusted-LAN evaluation, not Internet-facing or hardened production use.
> Do not forward board/renderer ports to the Internet, and render only trusted
> pages. Configuration, OTA and renderer control have no authentication/TLS.

## What you need

- The supported board and the manufacturer's recommended power supply.
- A **USB data cable**. A charging-only cable will not work for installation.
- A Windows, macOS or Linux computer, with Internet access for the first setup.
- **Python 3.9 or newer:** download it from <https://www.python.org/downloads/>.
  On Windows, install the Python launcher (`py`) when offered. Check with
  `py -3 --version` on Windows or `python3 --version` on macOS/Linux.
- A **2.4 GHz Wi-Fi network**, its name and password. The renderer computer
  must be reachable on the same local network; Ethernet or 5 GHz is fine for it.
- For a **new renderer**: Docker with Compose v2 on its host. Docker Desktop
  instructions: <https://docs.docker.com/get-started/get-docker/>. A NAS/Linux
  server can use Docker Engine/Compose or Synology Container Manager instead.
  If a working p4browser renderer already exists, you can reuse it.

## Step 1 — Download and extract the correct file

1. Open **[the latest GitHub release](https://github.com/petermartis/p4browser/releases/latest)**.
2. Under **Assets**, download **`p4browser-jc8012p4a1-<version>.zip`**.
3. Extract the ZIP completely. On Windows, right-click it and choose **Extract
   All**. Do not run the installer from inside the ZIP preview.
4. Open the extracted folder. You should see `START_HERE.md`, `install.sh`,
   `install.cmd`, `flash.py`, `p4browser-factory.bin` and a `renderer` folder.

**Do not download "Source code (zip)" for these instructions. Do not choose
`p4browser.bin` for a new device: it is an update-only application image.**
The complete ZIP includes the bootloader, partition table and initial OTA data
as well as the application. You do not need to choose flash addresses yourself.

## Step 2 — Start the renderer

**Already have a working p4browser renderer?** Skip to Step 3. Write down its
LAN IP address and WebSocket port (normally `9100`). Do not start a second
renderer on the same ports.

For a new renderer:

1. On the computer/NAS that will stay on, start Docker. Copy/extract the release
   there too if this is a different computer from the one used for USB flashing.
2. Open a terminal in the extracted package's **`renderer` folder**:
   - **Windows:** open that folder in File Explorer, type `powershell` in the
     address bar and press Enter.
   - **macOS:** open Terminal, type `cd ` (including the space), drag the folder
     into the Terminal window, then press Enter.
   - **Linux:** use the file manager's **Open in Terminal** action, or `cd` there.
3. Run:

   ```sh
   docker compose up -d --build
   ```

4. The first run downloads Chromium and dependencies, so allow it to finish.
   Check that the service is running:

   ```sh
   docker compose ps
   ```

5. In a browser **on that renderer computer**, open
   **http://localhost:5052/status**. Before a board connects, this normally
   returns `"ok": false` with `"no active page (board not connected)"` and HTTP
   status 503. **At this stage that is expected:** it proves the control server
   is reachable, not that rendering has started. After Step 5 establishes a
   rendered page, expect `"ok": true`. For a NAS or headless server, open
   `http://RENDERER_IP:5052/status` from another computer on your LAN instead,
   replacing `RENDERER_IP` with the NAS/server's LAN address.

The default page is **Example Domain** (`https://example.com/`). Use that for
first setup; connect your own dashboard only after the screen works.

**Write down the renderer computer's LAN IP address** from its network settings
or your router's device list. For example, if it is `192.168.1.50`, that is what
you will enter on the board. The IP in this guide is only an example: use yours.
**Do not enter `localhost`, `127.0.0.1`, `http://`, or a port in the Host field.**

## Step 3 — Install the firmware over USB

1. Connect the board using a **data-capable serial USB-C connection**: its CH340
   UART or P4 USB Serial/JTAG connection. If no serial port appears, try the
   other serial-capable USB-C connection and a known data cable. The power-only
   or USB OTG connection may not expose a flashing serial port.
2. Close Arduino/ESP-IDF serial monitors and any other app using that serial port.
3. Open a terminal in the **main extracted package folder**, the one containing
   `install.sh` and `install.cmd` — **not** in `renderer`. Use the same terminal
   opening instructions as Step 2, selecting the main folder this time.
4. Run the command for your computer:

   | Computer | Command |
   |---|---|
   | Windows (PowerShell or Command Prompt) | `.\install.cmd` |
   | macOS or Linux | `sh install.sh` |

5. The helper creates its own Python environment and installs the flashing tool.
   It then checks the downloaded files and displays the selected serial port.
6. Read the erase warning. Type **`FLASH`** exactly and press Enter to approve
   installation. Anything else cancels without writing the board.
7. Wait until it reports **“Flash completed and verified by esptool”**. Do not
   disconnect power or USB while it is writing. The board should restart and
   display the boot console. If it stays in download mode, press RESET or
   briefly power-cycle it after the installer has finished.

### If the installer asks you to choose a port

This is normal if multiple USB serial devices are connected. List them:

| Computer | List ports | Install using one port — replace the example |
|---|---|---|
| Windows | `.\install.cmd --list-ports` | `.\install.cmd --port COM3` |
| macOS | `sh install.sh --list-ports` | `sh install.sh --port /dev/cu.usbserial-110` |
| Linux | `sh install.sh --list-ports` | `sh install.sh --port /dev/ttyUSB0` |

Your port may have a different name. The installer deliberately does not guess
when several are connected. On macOS, `/dev/cu.usbmodem...` is another valid
kind of port. Never copy an example port without checking it exists.

## Step 4 — Enter Wi-Fi and renderer settings

After restart the screen shows boot messages. Tap **Configuration**. If no
frames arrive, configuration should also open automatically after about
30 seconds from renderer-client initialization.

Fill in these fields:

| Field | What to enter |
|---|---|
| Wi-Fi SSID | Your **2.4 GHz** Wi-Fi name, with the same spelling/capitalization |
| Wi-Fi password | Your Wi-Fi password, case-sensitive |
| Renderer Host | Your renderer computer's LAN IP, e.g. `192.168.1.50` — **replace this example** |
| Renderer Port | `9100`, unless you deliberately changed the renderer port |
| Dashboard URL | For a new Compose renderer, `https://example.com/` for the first test; for an existing renderer, its intended page URL |

Tap **Save & apply**. Changing Wi-Fi causes a reboot; wait for it to reconnect.
If you only changed the renderer fields and settings remains open, tap **Back**
to return to the display. Manual settings is intentionally not closed for you.

The compiled renderer defaults belong to the reference installation. **Do not
leave the default host unchanged unless it is actually your renderer's IP.**

### Prefer to type on a phone or laptop?

On a device with no saved Wi-Fi:

1. Join the board's Wi-Fi network **`p4browser`**.
2. Use password **`p4browser1`**.
3. If the phone warns that this network has no Internet, choose to stay connected.
4. Manually open **http://192.168.4.1** in a browser. Use `http`, not `https`;
   a captive-portal popup is not required.
5. Enter the same Wi-Fi and renderer settings and save them.
6. The board restarts onto your home Wi-Fi. Reconnect your phone/laptop to that
   network too; the temporary setup access point is no longer used.

That public setup password is shared, not a unique device security credential.

## Step 5 — Confirm the installation worked

For the new Compose renderer, the screen should now show **Example Domain**.
For an existing renderer, expect its configured page instead. The boot console
stays visible until a JPEG image has actually decoded successfully.

If you see the page, the USB installation, Wi-Fi and renderer connection are
working. USB is only needed for flashing; the board still needs normal power
and the renderer host must stay on. The Compose renderer restarts automatically
when Docker starts; enable Docker startup at login/boot on its host as needed.
Consider reserving the renderer's IP in your router so it does not change.

If you need diagnostics, find the board's IP in its boot messages or router's
DHCP/device list, then open **http://BOARD_IP/bootlog** or **http://BOARD_IP/state**.
Replace `BOARD_IP` with the actual address. Frame receive/decode counters should
advance during healthy streaming. **http://RENDERER_IP:5052/status** checks the
renderer. These endpoints are for trusted local networks only.

## Step 6 — Display your own dashboard

For the included Compose renderer:

1. In its `renderer` folder, copy `.env.example` to **`.env`**:

   | Computer | Command, run in `renderer` |
   |---|---|
   | Windows PowerShell | `Copy-Item .env.example .env` |
   | Windows Command Prompt | `copy .env.example .env` |
   | macOS/Linux | `cp .env.example .env` |

2. Edit `.env` in a plain-text editor. Change the line to your actual URL:

   ```dotenv
   DASHBOARD_URL=http://YOUR_DASHBOARD_SERVER_IP:PORT/PATH
   ```

   Replace the example with the **complete address of your working dashboard**.
   For example, a dashboard running on a NAS could be
   `http://192.168.1.50:5051/`, but only if you really have a server there.
   This installer does not install Homey Dashboard Studio or provide its login.
   A page requiring login may show a login screen; authenticated-dashboard
   setup is separate from this initial installation.

3. Save as **`.env`**, not `.env.txt`, and run:

   ```sh
   docker compose up -d
   ```

4. The renderer's URL setting overrides the board's Dashboard URL field. If the
   page does not change, check `.env`, the container logs and the saved URL.

**Important:** inside a container, `localhost`/`127.0.0.1` means the container
itself, not your NAS or computer. Use a dashboard address reachable from the
container, normally the dashboard server's LAN IP. Setting a URL in a normal
browser only proves that browser can reach it, not that the container can.

For an existing non-Compose renderer, follow that renderer's configuration;
its `PIN_URL` setting, if present, also overrides the board's Dashboard URL.
The included optional `dashboard-server.js` is a separate simple Homey toggle
dashboard, not Dashboard Studio, and is not started by this Compose service.

## If something goes wrong

| What you see | What to do next |
|---|---|
| `python3` / `py` is not found | Install Python from the link above, reopen the terminal and check its version. The minimum is 3.9. |
| Linux says `venv` or `ensurepip` is missing | Install your distribution's Python venv package, commonly `python3-venv`, and retry. |
| No USB serial port | Try a data cable and another serial-capable board port. Check your OS device list; install the CH340 driver if that adapter is present but unrecognized. |
| Port busy / permission denied | Close serial monitors. On Linux, ensure your account has access to that serial device (often the `dialout` group; distribution-dependent). Do not disable the system firewall globally. |
| esptool cannot connect | Hold BOOT, tap RESET, release BOOT, then retry. Check the selected port and cable. |
| A checksum error | Stop. Download and extract the release ZIP again. Do not bypass the check. |
| `docker compose` cannot connect to Docker | Start Docker Desktop/Engine and retry. |
| Docker reports a port is already in use | A service already uses 9100 or 5052. Reuse an existing renderer if appropriate; do not start a duplicate. |
| Docker build/download fails | Check the host's Internet access, available disk space and the error message. The first build downloads several large components. |
| Configuration keeps showing / no page | Check the renderer is running, its IP and port are correct, and tap Back if you opened settings manually. |
| Board never joins Wi-Fi | Recheck SSID/password and 2.4 GHz availability. Guest Wi-Fi/device isolation may prevent access to the renderer. |
| Renderer status works locally but the board cannot connect | Check LAN firewall rules and network isolation. Allow the renderer's TCP ports 9100/5052 only from trusted local devices. |
| It works until the renderer computer sleeps | Keep the renderer host awake and Docker running, or use an always-on NAS/server. |
| The new URL shows an error/login page | Check dashboard availability, the full URL, container reachability and any required dashboard login. |
| C6 is unreachable / panel is blank or all white | Check the exact hardware model and power. After flashing has finished, try a full power-cycle. A blank/incompatible C6 is outside this installer's scope. See the advanced troubleshooting guide. |

Container logs, run from the `renderer` folder: `docker compose logs --tail=100`.
Stop this Compose deployment with `docker compose down`. Preserve the exact
error message when asking for help; do not post Wi-Fi passwords or tokens.

## Updating an existing installation

**Do not rerun the factory installer just to update p4browser**: it erases saved
settings. Download the application-only **`p4browser.bin`** and **`SHA256SUMS`**
from the same release. Compare its SHA-256 against the `p4browser.bin` entry:
`sha256sum p4browser.bin` on Linux, `shasum -a 256 p4browser.bin` on macOS, or
`Get-FileHash .\p4browser.bin -Algorithm SHA256` in Windows PowerShell.

Upload only that application image to your board's actual IP:

```sh
curl --fail --max-time 300 -X POST --data-binary @p4browser.bin http://BOARD_IP/ota
```

In Windows PowerShell use `curl.exe` rather than `curl` if `curl` is an alias.
OTA preserves Wi-Fi and renderer settings. **Never send
`p4browser-factory.bin` to `/ota`.**

## Advanced details and validation limits

The complete ZIP includes bootloader at **0x2000**, partition table at **0x8000**,
initial OTA data at **0xd000**, and application at **0x10000**. The merged
`p4browser-factory.bin` is written at **0x0**. The installer handles this for you.
Checksums detect corruption, not an attacker replacing both files and hashes;
obtain the package from the trusted GitHub release.

Validated: Linux/Python 3.11 installer bootstrap and non-writing checks,
component/merged-image integrity, amd64 Docker build and real Chromium → JPEG →
WebSocket → touch-input smoke test. A destructive first-flash test on a fresh
board, native Windows flashing and ARM64 container hardware behavior have
**not** been validated by those checks. Firmware operation was previously
exercised on the reference panel. The renderer dependencies still need a tested
security update; this documentation-only release does not change them.

Developers can build from source using the repository's
[build-and-flash guide](https://github.com/petermartis/p4browser/blob/main/docs/build-and-flash.md).
Release maintainers: see the
[release packaging guide](https://github.com/petermartis/p4browser/blob/main/docs/release-packaging.md).
