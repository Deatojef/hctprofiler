#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DEST="$ROOT/vendor"
mkdir -p "$DEST"
VERSION="${1:-V3.3.0}"
BIN="$DEST/Argyll_${VERSION}/bin/colprof"
if [[ -x "$BIN" ]]; then
  echo "Argyll ${VERSION} already present at $DEST/Argyll_${VERSION}"
  "$BIN" 2>&1 | head -3 || true
  exit 0
fi
ARCHIVE="Argyll_${VERSION}_linux_x86_64_bin.tgz"
URL="https://www.argyllcms.com/${ARCHIVE}"
echo "Downloading $URL"
curl -fL "$URL" -o "/tmp/${ARCHIVE}"
tar -xzf "/tmp/${ARCHIVE}" -C "$DEST"
echo "Argyll extracted to $DEST/Argyll_${VERSION}"
"$BIN" 2>&1 | head -3 || true
