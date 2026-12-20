#!/bin/sh
# macOS/Linux: isolate the serial flashing dependency from system Python.
set -eu
cd "$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
PYTHON="${PYTHON:-python3}"
"$PYTHON" -c 'import sys; sys.version_info >= (3, 9) or sys.exit("Python 3.9 or newer is required")'
"$PYTHON" -m venv .flash-venv
.flash-venv/bin/python -m pip install --disable-pip-version-check -r requirements.txt
exec .flash-venv/bin/python flash.py "$@"
