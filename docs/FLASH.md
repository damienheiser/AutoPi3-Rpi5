# Flash Procedure — i3AutoPi5

## Option A — Flash Pre-Built Image (recommended)

### Requirements
- 32 GB SD card (Class 10 / A2 rated — Samsung Endurance Pro or SanDisk Max Endurance recommended)
- [Raspberry Pi Imager](https://www.raspberrypi.com/software/) or `dd`

### Using Raspberry Pi Imager (GUI)

1. Open Raspberry Pi Imager
2. Click **Choose OS** → **Use custom** → select `i3autopi5.img` or `i3autopi5.img.xz`
3. Click **Choose Storage** → select your 32 GB SD card
4. Click the **gear icon** (⚙) to pre-configure:
   - Set hostname: `i3autopi`
   - Enable SSH (password auth or key)
   - Set username `pi` / password `i3autopi` *(change after first boot)*
   - Optionally set WiFi SSID + password
5. Click **Write** and wait for verification

### Using `dd` (Linux/macOS)

```bash
# macOS: find SD card device
diskutil list
# → e.g. /dev/disk4

diskutil unmountDisk /dev/disk4

# Write image (compressed)
xzcat i3autopi5.img.xz | sudo dd of=/dev/rdisk4 bs=4m status=progress conv=fsync

# macOS: eject
diskutil eject /dev/disk4
```

```bash
# Linux
lsblk          # → e.g. /dev/sdb
sudo umount /dev/sdb*
xzcat i3autopi5.img.xz | sudo dd of=/dev/sdb bs=4M status=progress conv=fsync
sync
sudo eject /dev/sdb
```

---

## Option B — Manual Installation on Existing Pi OS

If you have Raspberry Pi OS Bookworm (64-bit) already running:

```bash
# Clone repo
git clone https://github.com/<you>/i3AutoPi5Port /opt/i3autopi-src
cd /opt/i3autopi-src

# Run setup
chmod +x scripts/setup.sh
sudo scripts/setup.sh

# Reboot
sudo reboot
```

---

## First Boot

1. Insert SD card into Raspberry Pi 5
2. Connect power (12V → 5V adapter wired to Pi USB-C)
3. The `i3autopi-first-boot` service runs automatically:
   - Regenerates SSH host keys
   - Installs device tree overlays + config.txt block
   - Expands filesystem to fill SD card
   - Enables all i3AutoPi services
4. Pi reboots automatically after first-boot completes
5. After reboot, access the dashboard:
   ```
   http://i3autopi.local:8080
   ```
   or replace `i3autopi.local` with the Pi's IP address.

---

## Verifying CAN Interfaces

After boot, SSH into the Pi and check:

```bash
# Should show can0 and can1
ip link show type can

# Bring up manually if needed (normally done by systemd-networkd)
sudo ip link set can0 up type can bitrate 500000
sudo ip link set can1 up type can bitrate 100000

# Monitor live CAN traffic
candump can0
candump can1
```

---

## Service Status

```bash
systemctl status i3autopi-can
systemctl status i3autopi-decoder
systemctl status i3autopi-enet
systemctl status i3autopi-dashboard

# View live logs
journalctl -u i3autopi-decoder -f
```

---

## Building the Image Yourself

Requires a Linux host (or Docker):

```bash
git clone https://github.com/RPi-Distro/pi-gen /tmp/pi-gen
cd /tmp/pi-gen
ln -s /path/to/i3AutoPi5Port/image/stage-i3autopi ./stage-i3autopi
cp /path/to/i3AutoPi5Port/image/config ./config
./build-docker.sh
# Image lands in: deploy/i3autopi5-*.img
```

Build time: ~30–60 minutes depending on host CPU and download speed.

---

## Default Credentials

| Item       | Value      |
|------------|------------|
| Username   | `pi`       |
| Password   | `i3autopi` |
| Hostname   | `i3autopi` |
| Dashboard  | `:8080`    |
| SSH port   | `22`       |

**Change the password immediately after first boot:**
```bash
passwd pi
```
