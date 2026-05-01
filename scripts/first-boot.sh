#!/bin/bash
# ─────────────────────────────────────────────────────────────────────────────
# i3AutoPi5 — First-boot initialization script
# Runs once after flashing the SD card image, then self-disables.
#
# Managed by: /etc/systemd/system/i3autopi-first-boot.service
# ─────────────────────────────────────────────────────────────────────────────
set -euo pipefail

LOG="/var/log/i3autopi-first-boot.log"
exec > >(tee -a "$LOG") 2>&1

echo "=== i3AutoPi5 first-boot: $(date) ==="

# ── 1. Hostname ───────────────────────────────────────────────────────────────
HOSTNAME="${I3_HOSTNAME:-i3autopi}"
echo "$HOSTNAME" > /etc/hostname
sed -i "s/127\.0\.1\.1.*/127.0.1.1\t$HOSTNAME/" /etc/hosts
hostnamectl set-hostname "$HOSTNAME"
echo "Hostname set to: $HOSTNAME"

# ── 2. SSH host keys (regenerate for security) ────────────────────────────────
rm -f /etc/ssh/ssh_host_*
dpkg-reconfigure openssh-server
echo "SSH host keys regenerated"

# ── 3. Device tree overlays ───────────────────────────────────────────────────
BOOT="/boot/firmware"
OVERLAY_SRC="/opt/i3autopi/overlays"
if [ -d "$OVERLAY_SRC" ]; then
    cp "$OVERLAY_SRC"/mcp2518fd-can0.dtbo "$BOOT/overlays/" 2>/dev/null || true
    cp "$OVERLAY_SRC"/mcp2518fd-can1.dtbo "$BOOT/overlays/" 2>/dev/null || true
    echo "Overlays installed"
fi

# ── 4. config.txt — append i3AutoPi block if not present ─────────────────────
CONFIG="$BOOT/config.txt"
if ! grep -q "i3AutoPi5" "$CONFIG"; then
    cat >> "$CONFIG" << 'CONFEOF'

# ── i3AutoPi5 ──────────────────────────────────────────────────────────────
[all]
dtparam=spi=on
dtoverlay=spi1-1cs
dtoverlay=mcp2518fd-can0,oscillator=40000000,interrupt=25
dtoverlay=mcp2518fd-can1,oscillator=40000000,interrupt=24
enable_uart=1
usb_max_current_enable=1
# ──────────────────────────────────────────────────────────────────────────
CONFEOF
    echo "config.txt updated"
fi

# ── 5. systemd-networkd for SocketCAN ────────────────────────────────────────
cp /opt/i3autopi/systemd/can0.link    /etc/systemd/network/
cp /opt/i3autopi/systemd/can1.link    /etc/systemd/network/
cp /opt/i3autopi/systemd/can0.network /etc/systemd/network/
cp /opt/i3autopi/systemd/can1.network /etc/systemd/network/
systemctl enable systemd-networkd
echo "systemd-networkd CAN units installed"

# ── 6. Runtime directory ──────────────────────────────────────────────────────
mkdir -p /run/i3autopi /var/log/i3autopi
chown pi:pi /run/i3autopi /var/log/i3autopi
echo "Runtime directories created"

# ── 7. Python venv + dependencies ────────────────────────────────────────────
VENV="/opt/i3autopi/venv"
if [ ! -d "$VENV" ]; then
    python3 -m venv "$VENV"
fi
"$VENV/bin/pip" install --upgrade pip --quiet
"$VENV/bin/pip" install -r /opt/i3autopi/requirements.txt --quiet
echo "Python dependencies installed"

# ── 8. Enable and start services ─────────────────────────────────────────────
for svc in i3autopi-can i3autopi-decoder i3autopi-enet i3autopi-dashboard; do
    systemctl enable "$svc" || true
done
echo "Services enabled (will start after reboot)"

# ── 9. Optional WiFi ─────────────────────────────────────────────────────────
WIFI_SSID="${I3_WIFI_SSID:-}"
WIFI_PASS="${I3_WIFI_PASS:-}"
if [ -n "$WIFI_SSID" ]; then
    wpa_passphrase "$WIFI_SSID" "$WIFI_PASS" >> /etc/wpa_supplicant/wpa_supplicant.conf
    echo "WiFi configured for SSID: $WIFI_SSID"
fi

# ── 10. Expand filesystem to fill SD card ────────────────────────────────────
raspi-config --expand-rootfs || true

# ── 11. Self-disable ──────────────────────────────────────────────────────────
systemctl disable i3autopi-first-boot.service
echo "=== First-boot complete: $(date) ==="
echo "Please REBOOT to activate all changes."
