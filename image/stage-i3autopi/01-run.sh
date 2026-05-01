#!/bin/bash -e
# pi-gen stage: i3AutoPi5 — installs app, overlays, systemd units, venv

INSTALL_DIR="${ROOTFS_DIR}/opt/i3autopi"
REPO_DIR="$(cd "$(dirname "$0")/../.." && pwd)"

# Copy application files into rootfs
mkdir -p "$INSTALL_DIR"
cp -r "$REPO_DIR/src"       "$INSTALL_DIR/"
cp -r "$REPO_DIR/dbc"       "$INSTALL_DIR/"
cp -r "$REPO_DIR/overlays"  "$INSTALL_DIR/"
cp -r "$REPO_DIR/systemd"   "$INSTALL_DIR/"
cp -r "$REPO_DIR/scripts"   "$INSTALL_DIR/"
cp    "$REPO_DIR/requirements.txt" "$INSTALL_DIR/"

# Compile device tree overlays inside rootfs (cross-compile via qemu)
on_chroot << EOF
cd /opt/i3autopi/overlays
dtc -@ -I dts -O dtb -o mcp2518fd-can0.dtbo mcp2518fd-can0-overlay.dts
dtc -@ -I dts -O dtb -o mcp2518fd-can1.dtbo mcp2518fd-can1-overlay.dts
cp mcp2518fd-can0.dtbo mcp2518fd-can1.dtbo /boot/firmware/overlays/
EOF

# Install Python venv
on_chroot << EOF
python3 -m venv /opt/i3autopi/venv
/opt/i3autopi/venv/bin/pip install --upgrade pip -q
/opt/i3autopi/venv/bin/pip install -r /opt/i3autopi/requirements.txt -q
chown -R pi:pi /opt/i3autopi
EOF

# Install systemd service units
install -m 644 "$REPO_DIR/systemd/i3autopi-can.service"         "${ROOTFS_DIR}/etc/systemd/system/"
install -m 644 "$REPO_DIR/systemd/i3autopi-decoder.service"     "${ROOTFS_DIR}/etc/systemd/system/"
install -m 644 "$REPO_DIR/systemd/i3autopi-enet.service"        "${ROOTFS_DIR}/etc/systemd/system/"
install -m 644 "$REPO_DIR/systemd/i3autopi-dashboard.service"   "${ROOTFS_DIR}/etc/systemd/system/"
install -m 644 "$REPO_DIR/systemd/i3autopi-first-boot.service"  "${ROOTFS_DIR}/etc/systemd/system/"
install -m 644 "$REPO_DIR/systemd/can0.network"                 "${ROOTFS_DIR}/etc/systemd/network/"
install -m 644 "$REPO_DIR/systemd/can1.network"                 "${ROOTFS_DIR}/etc/systemd/network/"
install -m 644 "$REPO_DIR/systemd/can0.link"                    "${ROOTFS_DIR}/etc/systemd/network/"
install -m 644 "$REPO_DIR/systemd/can1.link"                    "${ROOTFS_DIR}/etc/systemd/network/"

# Enable services
on_chroot << EOF
systemctl enable i3autopi-first-boot.service
systemctl enable i3autopi-can.service
systemctl enable i3autopi-decoder.service
systemctl enable i3autopi-enet.service
systemctl enable i3autopi-dashboard.service
systemctl enable systemd-networkd.service
mkdir -p /run/i3autopi /var/log/i3autopi
chown pi:pi /run/i3autopi /var/log/i3autopi
EOF

# Append i3AutoPi5 config.txt block
CONFIG="${ROOTFS_DIR}/boot/firmware/config.txt"
cat >> "$CONFIG" < "$REPO_DIR/overlays/config.txt.snippet"

# Make first-boot script executable
chmod +x "${ROOTFS_DIR}/opt/i3autopi/scripts/first-boot.sh"
chmod +x "${ROOTFS_DIR}/opt/i3autopi/scripts/setup.sh"
