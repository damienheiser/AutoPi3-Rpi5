#!/bin/bash
# ─────────────────────────────────────────────────────────────────────────────
# i3AutoPi5 — Manual installation script
# Run this on a vanilla Raspberry Pi 5 running Raspberry Pi OS Bookworm 64-bit.
# Alternatively, flash the pre-built image and skip this script.
# ─────────────────────────────────────────────────────────────────────────────
set -euo pipefail

INSTALL_DIR="/opt/i3autopi"
REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"

echo "Installing i3AutoPi5 from $REPO_DIR → $INSTALL_DIR"

# System packages
sudo apt-get update -qq
sudo apt-get install -y --no-install-recommends \
    python3 python3-venv python3-pip \
    can-utils iproute2 \
    device-tree-compiler \
    git build-essential \
    libopenblas-dev        # required by asammdf/numpy on aarch64

# Create install directory
sudo mkdir -p "$INSTALL_DIR"
sudo rsync -a --delete "$REPO_DIR/" "$INSTALL_DIR/"

# Build and install device tree overlays
cd "$INSTALL_DIR/overlays"
make
make install

# Python venv
sudo python3 -m venv "$INSTALL_DIR/venv"
sudo "$INSTALL_DIR/venv/bin/pip" install --upgrade pip -q
sudo "$INSTALL_DIR/venv/bin/pip" install -r "$INSTALL_DIR/requirements.txt" -q

# systemd units
sudo cp "$INSTALL_DIR/systemd"/*.service /etc/systemd/system/
sudo cp "$INSTALL_DIR/systemd"/*.network /etc/systemd/network/
sudo cp "$INSTALL_DIR/systemd"/*.link    /etc/systemd/network/

# Ownership
sudo chown -R pi:pi "$INSTALL_DIR"
sudo mkdir -p /run/i3autopi /var/log/i3autopi
sudo chown pi:pi /run/i3autopi /var/log/i3autopi

# Apply config.txt snippet
BOOT="/boot/firmware/config.txt"
if ! grep -q "i3AutoPi5" "$BOOT"; then
    sudo tee -a "$BOOT" < "$INSTALL_DIR/overlays/config.txt.snippet"
    echo "config.txt updated"
fi

# Enable services
sudo systemctl daemon-reload
sudo systemctl enable i3autopi-can i3autopi-decoder i3autopi-enet i3autopi-dashboard
sudo systemctl enable systemd-networkd

echo ""
echo "Installation complete."
echo "Reboot to activate CAN overlays, then services will start automatically."
echo "Dashboard will be available at http://$(hostname -I | awk '{print $1}'):8080"
