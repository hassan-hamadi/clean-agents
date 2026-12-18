#!/usr/bin/env sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
INSTALLER="$SCRIPT_DIR/scripts/installer.py"

if [ ! -f "$INSTALLER" ]; then
    echo "Error: installer script not found at $INSTALLER" >&2
    exit 1
fi

find_python() {
    for candidate in python3 python; do
        if command -v "$candidate" >/dev/null 2>&1; then
            if "$candidate" -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 8) else 1)" >/dev/null 2>&1; then
                printf '%s\n' "$candidate"
                return 0
            fi
        fi
    done
    return 1
}

if ! PYTHON_BIN=$(find_python); then
    echo "Error: Python 3.8 or newer is required to run clean-agents." >&2
    echo "Install Python 3 from https://www.python.org/downloads/ or your system package manager, then re-run this script." >&2
    exit 1
fi

exec "$PYTHON_BIN" "$INSTALLER" "$@"
