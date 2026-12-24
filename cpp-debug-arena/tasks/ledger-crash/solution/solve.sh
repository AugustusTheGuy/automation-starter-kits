#!/usr/bin/env bash
# Reference solution. Run in /app.
set -euo pipefail
patch -p1 < "$(dirname "${BASH_SOURCE[0]}")/fix.patch"
make
