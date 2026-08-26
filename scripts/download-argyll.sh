#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DEST="$ROOT/vendor"
mkdir -p "$DEST"
VERSION="${1:-V3.3.0}"
ARCHIVE="Argyll_${VERSION}_linux_x86_64_bin.tgz"
URL="https://www.argyllcms.com/${ARCHIVE}"
echo "Downloading $URL"
curl -fL "$URL" -o "/tmp/${ARCHIVE}"
tar -xzf "/tmp/${ARCHIVE}" -C "$DEST"
echo "Argyll extracted to $DEST/Argyll_${VERSION}"
"$DEST/Argyll_${VERSION}/bin/colprof" | head -3 || true
