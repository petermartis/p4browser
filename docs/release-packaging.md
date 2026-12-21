# Build a complete GitHub release

This page is for maintainers. New users should follow
[Install p4browser on a new device](deploy.md); they do not need ESP-IDF.

## Inputs

- A reviewed firmware build for the supported JC8012P4A1.
- The sanitized public repository, including `firmware/prebuilt/p4browser.bin`
  matching that build, and current `docs/deploy.md`.
- A Python environment with **esptool 4.12.0**.
- An authenticated `gh` CLI with permission to push the repository and releases.

Do not package a device's flash dump, NVS backup, `.env`, diagnostic logs or a
live renderer directory. In particular, keep the public `dashboard-server.js`
that reads `HOMEY_TOKEN` from the environment, not any live credential-bearing
copy. The package builder uses an explicit allowlist of public source files.

## Validate

From the repository root:

```sh
python firmware/tools/test_release_package.py
python firmware/tools/test_boot_config_contract.py
python firmware/tools/test_wifi_recovery.py
```

For renderer changes, build `renderer/Dockerfile`, validate
`docker compose config`, and run `renderer/test_deployment.js` in the container
with `NODE_PATH=/app/node_modules` and that file mounted read-only. This smoke
test verifies real Chromium JPEG capture, WebSocket streaming and injected
input against a local test fixture. It does not touch the user's live board.
Run `npm audit --omit=dev` as well; do not treat a successful build or smoke test
as evidence that dependencies are free of known vulnerabilities. Disclose
outstanding audit findings in the deployment guide and release notes.

Get independent review, commit/push the packaging sources, and generate the
final package from the committed tree. Do not silently replace published assets
or checksums when documentation changes; publish a new version so downloaded
`START_HERE.md` stays consistent with that version's checksummed files.

## Generate

Use a new output directory and the intended release version:

```sh
python firmware/tools/make_release.py --build /path/to/validated/build \
  --output /path/to/NEW-output-directory --version v2026.12.20.2
```

The builder reads the real build's `flasher_args.json`, validates chip/settings
and offsets, checks source/prebuilt consistency, merges with esptool, compares
every embedded image byte-for-byte, and proves intervening gaps are erased FF
bytes rather than device NVS. It copies `docs/deploy.md` to `START_HERE.md`,
records source provenance and creates internal/external checksums.

Expected layout:

| Image | Offset |
|---|---|
| `bootloader.bin` | `0x2000` |
| `partition-table.bin` | `0x8000` |
| `ota_data_initial.bin` | `0xd000` |
| `p4browser.bin` | `0x10000` |
| Merged `p4browser-factory.bin` | `0x0` |

Bootstrap a fresh extracted candidate with supported Python (3.9+), run its
`flash.py --check` and `--dry-run --port UNCONNECTED_TEST_PORT`, and validate the
actual installed esptool/image parsing. Do **not** erase a working user board
to test packaging without explicit authorization. Hardware-free tests are not
a destructive first-flash test; label validation limits honestly.

## Publish and read back

Create a GitHub Release pointing at the **full commit SHA**, not an abbreviated
hash. Attach:

- `p4browser-jc8012p4a1-<version>.zip` — new users' complete package.
- `p4browser-factory.bin` — full P4 image; never send to `/ota`.
- `p4browser.bin` — application-only image for existing installations' OTA.
- `SHA256SUMS` — release asset digests.

Download the assets again from GitHub. Compare their bytes/digests with local
outputs, check every internal ZIP digest, confirm blank NVS and merged layout,
and verify the release tag/main/source commit and `releases/latest` target.
A successful upload command alone is not proof of correct downloadable files.

Keep the installer safety warning and requirement for a compatible factory C6
visible. A complete P4 first-install package is not a blank-C6 programmer or an
image for arbitrary ESP32 boards.
