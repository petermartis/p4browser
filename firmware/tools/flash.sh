#!/bin/sh
# Developer-only first flash from an ESP-IDF build. Prefer the release installer.
# Usage: sh tools/flash.sh SERIAL_PORT [BUILD_DIRECTORY]
set -eu
ROOT="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
if [ "$#" -lt 1 ] || [ "$#" -gt 2 ]; then
    printf 'Usage: sh tools/flash.sh SERIAL_PORT [BUILD_DIRECTORY]\n' >&2
    exit 2
fi
PORT="$1"
BUILD="${2:-$ROOT/build}"
for FILE in bootloader/bootloader.bin partition_table/partition-table.bin ota_data_initial.bin p4browser.bin; do
    if [ ! -f "$BUILD/$FILE" ]; then
        printf 'Missing build artifact: %s\n' "$BUILD/$FILE" >&2
        exit 1
    fi
done
printf 'FIRST INSTALL: rewrites bootloader, partition table, OTA state and app.\nUse /ota for an existing installation. Type FLASH to continue: '
read -r ANSWER
[ "$ANSWER" = FLASH ] || exit 1
exec python3 -m esptool --chip esp32p4 --port "$PORT" --baud 460800 \
    --before default_reset --after hard_reset write_flash \
    --flash_mode dio --flash_size 16MB --flash_freq 80m \
    0x2000 "$BUILD/bootloader/bootloader.bin" \
    0x8000 "$BUILD/partition_table/partition-table.bin" \
    0xd000 "$BUILD/ota_data_initial.bin" \
    0x10000 "$BUILD/p4browser.bin"
