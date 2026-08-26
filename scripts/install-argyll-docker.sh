#!/usr/bin/env bash
# Install Argyll CMS into the image. Upstream publishes Linux x86_64 binaries;
# other architectures (Raspberry Pi aarch64) use the distro package.
set -euo pipefail
ARCH="${TARGETARCH:-$(uname -m)}"
VERSION="${ARGYLL_VERSION:-V3.3.0}"
PREFIX="${ARGYLL_PREFIX:-/opt/argyll}"

install_upstream_amd64() {
  local archive="Argyll_${VERSION}_linux_x86_64_bin.tgz"
  local url="https://www.argyllcms.com/${archive}"
  echo "Downloading $url"
  curl -fsSL "$url" -o "/tmp/${archive}"
  mkdir -p "$PREFIX"
  tar -xzf "/tmp/${archive}" -C "$PREFIX" --strip-components=1
  rm -f "/tmp/${archive}"
  ln -sf "$PREFIX/bin/colprof" /usr/local/bin/colprof
  ln -sf "$PREFIX/bin/profcheck" /usr/local/bin/profcheck
  ln -sf "$PREFIX/bin/xicclu" /usr/local/bin/xicclu
  ln -sf "$PREFIX/bin/icclu" /usr/local/bin/icclu
}

case "$ARCH" in
  amd64 | x86_64)
    install_upstream_amd64
    ;;
  arm64 | aarch64 | armhf | armv7l | *)
    echo "Installing distro Argyll for architecture $ARCH"
    apt-get update
    apt-get install -y --no-install-recommends argyll
    rm -rf /var/lib/apt/lists/*
    ;;
esac

colprof 2>&1 | head -3 || true
if ldd "$(command -v colprof)" | grep -q "not found"; then
  echo "colprof is missing shared libraries:" >&2
  ldd "$(command -v colprof)" >&2
  exit 1
fi
command -v colprof
command -v profcheck
command -v icclu || command -v xicclu
