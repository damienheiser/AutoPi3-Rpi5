# i3AutoPi5Port

A Raspberry Pi 5 port of the AutoPi Socketcan TMU firmware, purpose-built
for **BMW i3 monitoring, diagnostics, and vehicle manipulation** via two CAN
lines and eNet/DoIP.

## What this is

- **Fork** of [autopi-io/autopi-core](https://github.com/autopi-io/autopi-core)
  with hardware references to the AutoPi TMU carrier board stripped and
  replaced with native Raspberry Pi 5 SocketCAN drivers
- **Cherry-picked** from autopi-core v1.28.0: CAN-FD, DBC on-device decoding,
  MDF4 logging, bitrate autodetect, SAE J1939
- **BMW i3-specific** CAN signal database, OBD-II polling, eNet/DoIP stack
- **Deliverable**: a flashable 32 GB SD card image + GitHub repo

## Features

| Feature | Status |
|---|---|
| Dual CAN (can0 @ 500 kbps, can1 @ 100 kbps) | ✅ |
| CAN-FD support (MCP2518FD) | ✅ |
| BMW i3 DBC decoder (SOC, SOH, speed, temps…) | ✅ |
| OBD-II PID polling (D-CAN, ISO 15765-4) | ✅ |
| eNet/DoIP stack (ISO 13400 + ISO 14229 UDS) | ✅ |
| ECU coding via eNet WriteDataByIdentifier | ✅ |
| Live web dashboard (FastAPI + WebSocket) | ✅ |
| MDF4 / ASC / BLF CAN frame logging | ✅ |
| Bitrate autodetect (passive + OBD) | ✅ |
| Pi 5 device tree overlays (MCP2518FD × 2) | ✅ |
| Flashable SD image via pi-gen | ✅ |
| First-boot auto-configuration | ✅ |

## Hardware Required

- Raspberry Pi 5 (any RAM)
- Dual MCP2518FD CAN HAT (e.g. WaveShare 2-CH CAN FD HAT)
- ENET cable (OBD2 → RJ45 for eNet access)
- 12V → 5.1V/5A buck converter for vehicle power
- 32 GB A2-class SD card

See [docs/WIRING.md](docs/WIRING.md) for full pinout details.

## Quick Start

### Flash the image

```bash
# Download and flash (Linux/macOS)
xzcat i3autopi5.img.xz | sudo dd of=/dev/sdX bs=4M status=progress
```

See [docs/FLASH.md](docs/FLASH.md) for Raspberry Pi Imager instructions.

### Manual installation

```bash
git clone https://github.com/<you>/i3AutoPi5Port
cd i3AutoPi5Port
sudo ./scripts/setup.sh
sudo reboot
```

### Access the dashboard

After boot: `http://i3autopi.local:8080`

## Repository Layout

```
i3AutoPi5Port/
├── src/
│   ├── can/          # CAN connection layer (python-can, SocketCAN)
│   ├── obd/          # OBD-II PID service (ISO 15765-4, no ELM327 needed)
│   ├── decoder/      # BMW i3 DBC cantools decoder service
│   ├── enet/         # eNet/DoIP/UDS diagnostic service
│   └── dashboard/    # FastAPI + WebSocket live dashboard
├── dbc/              # BMW i3 CAN signal database
├── overlays/         # Device tree overlays (MCP2518FD × 2)
├── systemd/          # systemd units and network config
├── scripts/          # setup.sh, first-boot.sh
├── image/            # pi-gen image build configuration
└── docs/             # WIRING.md, FLASH.md, SIGNALS.md
```

## BMW i3 Connectivity

| Interface | CAN Bus   | OBD2 Pins | Bitrate   |
|-----------|-----------|-----------|-----------|
| can0      | D-CAN / PT-CAN | 6 (H), 14 (L) | 500 kbps |
| can1      | K-CAN     | gateway breakout | 100 kbps |
| eNet      | DoIP/UDS  | 3,11,12,13 + 510Ω | 100BASE-TX |

See [docs/SIGNALS.md](docs/SIGNALS.md) for the full signal reference table.

## eNet / DoIP Usage

```python
from src.enet.service import ENetService

svc = ENetService(host="169.254.1.1")
svc.connect()

print(svc.read_vin())          # "WBYAL1C5XEV..."
print(svc.read_odometer())     # 42318  (km)
print(svc.read_dtcs())         # []

# ECU coding (CAUTION — wrong values can disable ECU functions)
svc.enter_extended_session()
svc.write_data(0xXXXX, bytes.fromhex("..."))
svc.disconnect()
```

## Building the SD Image

```bash
git clone https://github.com/RPi-Distro/pi-gen /tmp/pi-gen
cd /tmp/pi-gen
ln -s /path/to/i3AutoPi5Port/image/stage-i3autopi ./stage-i3autopi
cp /path/to/i3AutoPi5Port/image/config ./config
./build-docker.sh
# Output: deploy/i3autopi5-*.img
```

## Upstream Credit

Based on [autopi-io/autopi-core](https://github.com/autopi-io/autopi-core)
(Apache 2.0 license). CAN signal data from:
- [damienmaguire/BMW-i3-CCS](https://github.com/damienmaguire/BMW-i3-CCS)
- OVMS3 BMW i3 community module
- Community CAN bus reverse engineering

## License

Apache 2.0 (same as autopi-core upstream). See [LICENSE](LICENSE).
