<img src="assets/logo.svg" alt="" width="88" height="88">

<div align="center">

# AutoPi3-RPi5

### BMW i3 · Raspberry Pi 5 · Automotive Intelligence Platform

**A complete port of the AutoPi Socketcan TMU firmware to Raspberry Pi 5,**  
**purpose-built for the BMW i3 — dual CAN bus + eNet/DoIP monitoring, diagnostics, and ECU coding.**

[![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-blue)](https://python.org)
[![Raspberry Pi 5](https://img.shields.io/badge/Hardware-Raspberry%20Pi%205-red)](https://www.raspberrypi.com/products/raspberry-pi-5/)
[![BMW i3](https://img.shields.io/badge/Vehicle-BMW%20i3%202014--2022-lightblue)](https://www.bmw.com/en/innovation/bmw-i3.html)

</div>

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [What This Is Not](#2-what-this-is-not)
3. [Feature Matrix](#3-feature-matrix)
4. [Hardware Requirements](#4-hardware-requirements)
   - 4.1 [Core Components](#41-core-components)
   - 4.2 [CAN HAT Selection Guide](#42-can-hat-selection-guide)
   - 4.3 [Power Supply Design](#43-power-supply-design)
   - 4.4 [Complete Bill of Materials](#44-complete-bill-of-materials)
5. [BMW i3 Architecture](#5-bmw-i3-architecture)
   - 5.1 [CAN Bus Topology](#51-can-bus-topology)
   - 5.2 [OBD2 Port Pinout](#52-obd2-port-pinout)
   - 5.3 [eNet Protocol Overview](#53-enet-protocol-overview)
   - 5.4 [ECU Map](#54-ecu-map)
6. [Wiring Guide](#6-wiring-guide)
   - 6.1 [CAN HAT to Pi 5](#61-can-hat-to-pi-5)
   - 6.2 [OBD2 to CAN Connection](#62-obd2-to-can-connection)
   - 6.3 [ENET Cable (eNet/DoIP)](#63-enet-cable-enetdoip)
   - 6.4 [Power Supply Wiring](#64-power-supply-wiring)
   - 6.5 [Complete Assembly Diagram](#65-complete-assembly-diagram)
7. [Software Architecture](#7-software-architecture)
   - 7.1 [Service Dependency Graph](#71-service-dependency-graph)
   - 7.2 [CAN Layer (src/can)](#72-can-layer-srccan)
   - 7.3 [OBD-II Service (src/obd)](#73-obd-ii-service-srcobd)
   - 7.4 [CAN Decoder Service (src/decoder)](#74-can-decoder-service-srcdecoder)
   - 7.5 [eNet/DoIP Service (src/enet)](#75-enetdoip-service-srcenet)
   - 7.6 [Web Dashboard (src/dashboard)](#76-web-dashboard-srcdashboard)
8. [Installation](#8-installation)
   - 8.1 [Flash Pre-Built Image](#81-flash-pre-built-image)
   - 8.2 [Manual Installation](#82-manual-installation)
   - 8.3 [Build the Image Yourself](#83-build-the-image-yourself)
9. [Configuration Reference](#9-configuration-reference)
   - 9.1 [config.txt / Device Tree](#91-configtxt--device-tree)
   - 9.2 [Environment Variables](#92-environment-variables)
   - 9.3 [Changing CAN Bitrates](#93-changing-can-bitrates)
   - 9.4 [eNet Host / Port](#94-enet-host--port)
10. [Dashboard](#10-dashboard)
    - 10.1 [Accessing the Dashboard](#101-accessing-the-dashboard)
    - 10.2 [Signal Cards & Thresholds](#102-signal-cards--thresholds)
    - 10.3 [REST API](#103-rest-api)
    - 10.4 [WebSocket Protocol](#104-websocket-protocol)
11. [CAN Signal Reference](#11-can-signal-reference)
    - 11.1 [Battery / BMS Signals (SME)](#111-battery--bms-signals-sme)
    - 11.2 [Charge Control (LIM)](#112-charge-control-lim)
    - 11.3 [Drive / Motor (EME)](#113-drive--motor-eme)
    - 11.4 [Vehicle Speed / Dynamics (DSC)](#114-vehicle-speed--dynamics-dsc)
    - 11.5 [HVAC (IHKA)](#115-hvac-ihka)
    - 11.6 [Range / Energy (KOMBI)](#116-range--energy-kombi)
    - 11.7 [Gear Selector (SMG)](#117-gear-selector-smg)
    - 11.8 [OBD-II Standard PIDs](#118-obd-ii-standard-pids)
12. [eNet / DoIP / UDS Usage](#12-enet--doip--uds-usage)
    - 12.1 [Connecting](#121-connecting)
    - 12.2 [Reading Data](#122-reading-data)
    - 12.3 [Reading DTCs](#123-reading-dtcs)
    - 12.4 [ECU Coding (Write)](#124-ecu-coding-write)
    - 12.5 [Session Control](#125-session-control)
    - 12.6 [Known DIDs](#126-known-dids)
13. [CAN Logging](#13-can-logging)
14. [Systemd Services](#14-systemd-services)
15. [Troubleshooting](#15-troubleshooting)
    - 15.1 [CAN Interface Not Coming Up](#151-can-interface-not-coming-up)
    - 15.2 [No Frames on candump](#152-no-frames-on-candump)
    - 15.3 [Dashboard Shows No Data](#153-dashboard-shows-no-data)
    - 15.4 [eNet Connection Refused](#154-enet-connection-refused)
    - 15.5 [Pi Reboots / Crashes in Car](#155-pi-reboots--crashes-in-car)
16. [AutoPi Upstream — What Was Kept vs Replaced](#16-autopi-upstream--what-was-kept-vs-replaced)
17. [Contributing & Extending](#17-contributing--extending)
18. [Roadmap](#18-roadmap)
19. [Credits & References](#19-credits--references)
20. [License](#20-license)

---

## 1. Project Overview

AutoPi3-RPi5 is a **fully open-source, standalone automotive intelligence platform** running on the Raspberry Pi 5, designed specifically for the BMW i3 (2014–2022, all variants: BEV and REx).

It forks and ports the last available **AutoPi Socketcan TMU** firmware (autopi-io/autopi-core, pinned at the last Socketcan-hardware-compatible commit), strips all proprietary AutoPi carrier board hardware dependencies, and replaces them with native Raspberry Pi 5 SPI SocketCAN drivers.

On top of the ported base, features from **autopi-core v1.28.0** are cherry-picked:
- CAN-FD dual-channel support
- DBC on-device frame decoding
- ASAM MDF4 log output
- Bitrate autodetect (passive + OBD active)
- SAE J1939 groundwork

Then a BMW i3-specific application stack is added:
- Community-sourced BMW i3 DBC signal database
- Full OBD-II PID polling over D-CAN (ISO 15765-4, no ELM327 chip required)
- eNet/DoIP/UDS diagnostic stack (ISO 13400 + ISO 14229) for ECU coding

The end deliverable is:
1. This GitHub repository — a clean, documented codebase you can read, extend, and build from
2. A **32 GB flashable SD card image** built by pi-gen — insert, boot, connect to your i3

> **No AutoPi cloud account needed. No subscription. No AutoPi hardware.**  
> Just a Raspberry Pi 5, a CAN HAT, an ENET cable, and a BMW i3.

---

## 2. What This Is Not

- **Not a replacement for E-sys/ISTA** for dealer-level coding. It can perform UDS write operations, but BMW's proprietary coding data format requires additional reverse engineering per-ECU.
- **Not guaranteed to work on all i3 variants.** CAN signal mappings are community-reverse-engineered. Verify signals with `candump` before relying on them.
- **Not a safety system.** Do not use decoded vehicle data for safety-critical decisions.
- **Not pre-configured for LTE/cellular.** The modem management stack from AutoPi (`ec2x.py`) was intentionally removed. Add a USB LTE dongle if needed.

---

## 3. Feature Matrix

| Feature | Status | Notes |
|---|---|---|
| Dual SocketCAN interfaces (can0, can1) | ✅ Complete | MCP2518FD via SPI |
| CAN-FD support | ✅ Complete | Up to 8 Mbps data, 1 Mbps arbitration |
| BMW i3 DBC signal decoder | ✅ Complete | SOC, SOH, temps, speed, charge, range, HVAC |
| OBD-II PID polling (ISO 15765-4) | ✅ Complete | No ELM327 needed — raw SocketCAN |
| Bitrate autodetect (passive + OBD) | ✅ Complete | Tries 500K, 250K, 125K, 1M |
| eNet/DoIP vehicle discovery (UDP) | ✅ Complete | ISO 13400 broadcast |
| UDS ReadDataByIdentifier | ✅ Complete | ISO 14229, any DID |
| UDS WriteDataByIdentifier (ECU coding) | ✅ Complete | Extended session required |
| UDS ReadDTCInformation | ✅ Complete | All stored DTCs |
| UDS ClearDiagnosticInformation | ✅ Complete | Group 0xFFFFFF |
| UDS ECUReset | ✅ Complete | Hard/soft/key-off |
| MDF4 log output | ✅ Complete | asammdf |
| ASC / BLF / CSV / SQLite log output | ✅ Complete | python-can built-in |
| Live web dashboard (FastAPI + WS) | ✅ Complete | :8080, auto-updates at 500ms |
| REST API for signal snapshot | ✅ Complete | GET /api/signals |
| pi-gen SD card image builder | ✅ Complete | 32 GB target |
| First-boot auto-configuration | ✅ Complete | Self-disabling oneshot service |
| systemd-networkd CAN interface bring-up | ✅ Complete | Persistent across reboots |
| CAN frame playback (.asc/.log/.blf) | ✅ Complete | For offline testing |
| SAE J1939 (groundwork) | 🔧 Stub | `_j1939_autodetect` not yet implemented |
| MQTT publisher (Home Assistant) | 📋 Planned | See Roadmap |
| GPS/GNSS integration | 📋 Planned | USB GPS dongle target |
| LTE/cellular | ❌ Removed | Use USB modem + NetworkManager |

---

## 4. Hardware Requirements

### 4.1 Core Components

| Component | Requirement | Recommended Model |
|---|---|---|
| Single-board computer | Raspberry Pi 5, any RAM | Pi 5 8GB for comfort |
| CAN controller | Dual MCP2518FD (SPI) | WaveShare 2-CH CAN FD HAT |
| CAN transceiver | NXP TJA1050 or TJA1044 | Included on most CAN HATs |
| SD card | 32 GB, A2, high-endurance | SanDisk Max Endurance 32GB |
| Power supply | 12V in → 5.1V / 5A out | Pololu D36V50F5 or DROK LM2596 |
| OBD2 cable | OBD2 16-pin male → wire leads | Generic OBD2 extension / pigtail |
| ENET cable | OBD2 16-pin → RJ45 crossover | DIY or commercial BMW ENET cable |
| Ethernet | 100BASE-TX adapter or Pi GbE | USB-to-100Mbps adapter recommended |
| Enclosure | Automotive-grade, vibration-resistant | Custom 3D print or DIN rail box |

### 4.2 CAN HAT Selection Guide

The Pi 5 has **no native CAN bus**. The RP1 peripheral chip handles GPIO/SPI/USB but not CAN. External SPI-attached controllers are required.

**Option A — WaveShare 2-CH CAN FD HAT** *(recommended)*
- Two independent MCP2518FD controllers
- Built-in 40 MHz XTAL, TJA1044 transceivers
- Direct 40-pin GPIO HAT, no soldering
- Supports CAN-FD up to 8 Mbps and classical CAN to 1 Mbps
- GPIO interrupt pins need to be configured in the device tree overlay

**Option B — Two separate MCP2515 HATs** *(budget / classical CAN only)*
- Classical CAN only (≤ 1 Mbps, 8-byte frames)
- Adequate for all current BMW i3 use cases (i3 does not use CAN-FD)
- Use `mcp2515-can0` / `mcp2515-can1` overlays in place of `mcp2518fd-*`

**Option C — Custom PCB**
- Use this repo's device tree overlays as reference
- One MCP2518FD per SPI bus (SPI0 CE0 → can0, SPI1 CE0 → can1)

> **Note:** The BMW i3 (2014–2022) uses classical CAN, not CAN-FD. MCP2518FD is recommended for future-proofing and higher accuracy, but MCP2515 works perfectly for all current i3 use cases.

### 4.3 Power Supply Design

The Pi 5 requires **5.1V at up to 5A** (25W) when running under full load with active CAN interfaces and WiFi. The BMW i3 OBD2 port supplies **battery voltage** (nominally 12.0–14.4V, pin 16) at up to 5A fused.

**Recommended circuit:**

```
OBD2 Pin 16 (Batt+) ──┬── [Fuse 5A] ── [12V→5.1V Buck] ── [USB-C] ── Pi 5
                        └── [Fuse 1A] ── [12V→5V LDO] ── CAN HAT VCC
OBD2 Pin 4/5 (GND)  ──────────────────────────────────── Common GND
```

**Surge protection:** Place a **100V 100µF electrolytic** capacitor across 12V and GND close to the OBD2 connector to absorb load dump transients from the vehicle electrical system.

**Deep sleep:** The Pi does not have a hardware watchdog to wake from vehicle ignition-on. Add a relay or MOSFET controlled by OBD2 pin 15 (battery wake signal on BMW) or sense ignition via a 12V→3.3V voltage divider on a Pi GPIO.

### 4.4 Complete Bill of Materials

| # | Item | Qty | Approximate Cost |
|---|---|---|---|
| 1 | Raspberry Pi 5 (4GB or 8GB) | 1 | $60–$80 |
| 2 | WaveShare 2-CH CAN FD HAT | 1 | $35 |
| 3 | SanDisk Max Endurance 32GB microSD | 1 | $15 |
| 4 | Pololu D36V50F5 (12V→5V 5A) | 1 | $20 |
| 5 | OBD2 16-pin male breakout pigtail | 1 | $8 |
| 6 | ENET cable (BMW OBD2→RJ45) | 1 | $15–$30 |
| 7 | USB 100BASE-TX Ethernet adapter | 1 | $12 |
| 8 | 100V 100µF capacitor | 1 | $1 |
| 9 | 5A automotive blade fuse + holder | 1 | $3 |
| 10 | USB-C PD cable (short, angled) | 1 | $8 |
| 11 | Weatherproof enclosure (120×80×55mm) | 1 | $15 |
| **Total** | | | **~$175–$200** |

---

## 5. BMW i3 Architecture

### 5.1 CAN Bus Topology

The BMW i3 uses a **multi-bus CAN architecture** with a central gateway (ZGW) routing messages between buses.

```
                        ┌─────────────────────────┐
                        │  ZGW (Central Gateway)   │
                        │   MPC5668 PowerPC        │
                        └────┬─────┬────┬──────────┘
                             │     │    │
           ┌─────────────────┘     │    └───────────────────────┐
           │                       │                            │
     ┌─────▼──────┐         ┌──────▼──────┐            ┌───────▼──────┐
     │  PT-CAN    │         │   K-CAN     │            │   F-CAN      │
     │ 500 kbps   │         │  100 kbps   │            │  500 kbps    │
     │ Powertrain │         │  Comfort    │            │  Chassis     │
     └─────┬──────┘         └──────┬──────┘            └──────────────┘
           │                       │
     ┌─────▼──────┐         ┌──────▼──────┐
     │    EME     │         │    IHKA     │ (Climate)
     │  (Motor)   │         │    FZD      │ (Roof)
     │    SME     │         │    SHD      │ (Sunroof)
     │   (BMS)    │         └─────────────┘
     │    LIM     │
     │  (Charge)  │
     └────────────┘

     D-CAN (Diagnostic CAN):
       500 kbps, OBD2 pins 6+14 — ISO 15765-4
       Gateway-accessible from external tool

     eNet (Ethernet Diagnostics):
       100BASE-TX, OBD2 pins 3,11,12,13
       DoIP (ISO 13400), TCP port 6801
       High-speed ECU coding, flash, UDS
```

### 5.2 OBD2 Port Pinout

The BMW i3 OBD2 port (SAE J1962 Type A, 16-pin) carries both CAN and eNet:

```
     OBD2 Connector (as seen from front)
     ┌───────────────────────────────────┐
     │  1   2   3   4   5   6   7   8   │
     │  9  10  11  12  13  14  15  16   │
     └───────────────────────────────────┘

Pin  1  — Manufacturer-specific (BMW: eNet Rx+ secondary path)
Pin  2  — Manufacturer-specific
Pin  3  — eNet Rx+  (connects to RJ45 pin 3)
Pin  4  — Chassis ground (GND)
Pin  5  — Signal ground (GND)
Pin  6  — CAN High — D-CAN / PT-CAN bus (500 kbps)
Pin  7  — K-Line (legacy, not used on i3)
Pin  8  — Manufacturer-specific
Pin  9  — Manufacturer-specific
Pin 10  — Manufacturer-specific
Pin 11  — eNet Rx−  (connects to RJ45 pin 6)
Pin 12  — eNet Tx+  (connects to RJ45 pin 1)
Pin 13  — eNet Tx−  (connects to RJ45 pin 2)
Pin 14  — CAN Low   — D-CAN / PT-CAN bus (500 kbps)
Pin 15  — Manufacturer-specific (BMW: ignition sense / wake signal)
Pin 16  — Battery voltage (12V+, always on, 5A fused at car)
```

### 5.3 eNet Protocol Overview

BMW eNet is a **100BASE-TX Ethernet** diagnostic interface exposed through the OBD2 port using a custom cable. It runs the **DoIP** (Diagnostic over IP, ISO 13400) protocol stack:

```
Application:   E-sys / ISTA-P / ISTA-D / AutoPi3-RPi5
                         ↓
UDS (ISO 14229):         ReadDataByIdentifier, WriteDataByIdentifier,
                         ECUReset, ReadDTCInformation, DiagnosticSessionControl
                         ↓
DoIP (ISO 13400):        Vehicle identification, routing activation,
                         entity addressing, TCP/UDP transport
                         ↓
TCP/IP:                  ZGW gateway at 169.254.1.1:6801
                         ↓
100BASE-TX Ethernet:     BMW ENET cable → Pi Ethernet adapter
```

The ZGW will not respond until the **activation resistor** (510 Ω between OBD2 pin 16 and RJ45 pin 8) is in place. This resistor signals to the car that a diagnostic tool is connected.

### 5.4 ECU Map

Key ECUs relevant to the i3 monitoring use case:

| ECU Abbreviation | Full Name (German) | Function |
|---|---|---|
| ZGW | Zentrales Gateway | Central gateway, routes all buses |
| SME | Speichermanagementelektronik | Battery management system (BMS) |
| EME | Elektromotoreinheit | Electric motor control |
| LIM | Ladung Integration Modul | Charge controller (AC + DC) |
| BDC | Body Domain Controller | Body electronics gateway |
| IHKA | Integriertes Heizungs-/Klima-Automatik | HVAC / heat pump |
| DSC | Dynamic Stability Control | ABS, traction, ESP |
| KOMBI | Kombiinstrument | Instrument cluster |
| FEM | Front Electronic Module | Lighting, wipers, rain sensor |
| SHD | Schiebedach | Sunroof module |

---

## 6. Wiring Guide

### 6.1 CAN HAT to Pi 5

The WaveShare 2-CH CAN FD HAT connects directly to the Pi 5 40-pin GPIO header.

```
Pi 5 GPIO Header          CAN HAT MCP2518FD × 2
═══════════════════       ════════════════════════
3.3V    (Pin 1)  ──────── VCC 3.3V
GND     (Pin 6)  ──────── GND
GPIO 11 (Pin 23) ──────── SPI0 CLK  (can0 clock)
GPIO 10 (Pin 19) ──────── SPI0 MOSI (can0 data out)
GPIO 9  (Pin 21) ──────── SPI0 MISO (can0 data in)
GPIO 8  (Pin 24) ──────── SPI0 CE0  (can0 chip select)
GPIO 25 (Pin 22) ──────── INT0       (can0 interrupt, active-LOW)
GPIO 21 (Pin 40) ──────── SPI1 CLK  (can1 clock, AUX SPI)
GPIO 20 (Pin 38) ──────── SPI1 MOSI (can1 data out)
GPIO 19 (Pin 35) ──────── SPI1 MISO (can1 data in)
GPIO 18 (Pin 12) ──────── SPI1 CE0  (can1 chip select)
GPIO 24 (Pin 18) ──────── INT1       (can1 interrupt, active-LOW)
```

> **Note:** If your HAT uses different interrupt GPIO pins, edit `interrupt=N` in `overlays/config.txt.snippet` before installing. The device tree overlay `__overrides__` block makes this configurable without recompiling.

### 6.2 OBD2 to CAN Connection

```
BMW i3 OBD2 Port          TJA1050 Transceiver        MCP2518FD
═════════════════          ════════════════════       ══════════
Pin 6  (CAN-H) ──────────── CANH ─────────────────── TXCAN/RXCAN
Pin 14 (CAN-L) ──────────── CANL                     (via transceiver)
Pin 4  (GND)   ──────────── GND
Pin 5  (GND)   ──────────── GND (signal ref)
Pin 16 (Batt+) ──── [Fuse 5A] ─────────────────────── Power supply input
```

**Termination:** BMW already has 120 Ω termination resistors built into the gateway ECU and end-node ECUs on each bus. **Do not add your own 120 Ω termination resistor.** Adding one in parallel reduces the total termination to 60 Ω which causes CAN errors.

The TJA1050 transceiver operates transparently — it does not add termination, only translates differential CAN signals to/from the MCP2518FD digital I/O.

### 6.3 ENET Cable (eNet/DoIP)

Build or purchase a BMW ENET cable (also called DCAN+ENET cable):

```
OBD2 Pin         RJ45 Pin (T568B)    Signal
═════════════    ════════════════    ══════════
Pin 12     ──── Pin 1             ── Tx+ (to BMW ZGW)
Pin 13     ──── Pin 2             ── Tx− (to BMW ZGW)
Pin 3      ──── Pin 3             ── Rx+ (from BMW ZGW)
Pin 11     ──── Pin 6             ── Rx− (from BMW ZGW)
Pin 16     ──┐
             ├── [510 Ω] ─────────── RJ45 Pin 8 (activation)
Pin 4/5 GND ─┘ (return)
```

**Activation resistor:** The ZGW checks for a load between battery voltage and RJ45 pin 8. Without the 510 Ω resistor the Ethernet interface stays dormant. Some commercial ENET cables include this internally.

After connecting, set a static link-local address on the Ethernet interface:

```bash
sudo ip addr add 169.254.1.2/16 dev eth1   # replace eth1 with your adapter
ping 169.254.1.1                           # ZGW should respond
```

### 6.4 Power Supply Wiring

```
OBD2 Pin 16 (Batt 12V) ─┬─ [5A Automotive Fuse] ─┬─ Pololu D36V50F5 IN+ ─── Pi 5 USB-C 5.1V/5A
                          │                         └─ CAN HAT Vin (if not powered from Pi GPIO)
                          └─ [100µF 100V cap] ─┐
OBD2 Pin 4/5 (GND) ─────────────────────────┴─ Common GND ──── Pi GND ──── CAN HAT GND
```

> **Voltage transients:** Car electrical systems produce spikes up to 120V during load dumps (e.g., alternator disconnection under load). The capacitor helps absorb these, but for permanent installation consider a dedicated automotive-grade TVS diode (e.g., P6KE18A) in parallel.

### 6.5 Complete Assembly Diagram

```
              ┌──────────────────────────────────────┐
              │           Weatherproof Enclosure      │
              │                                       │
              │   ┌─────────────────┐                 │
              │   │  Raspberry Pi 5  │                 │
              │   │                 │◄──── USB-C 5.1V  │
              │   └────────┬────────┘                 │
              │            │ GPIO 40-pin               │
              │   ┌────────▼────────┐                 │
              │   │  CAN FD HAT     │                 │
              │   │ (MCP2518FD ×2)  │                 │
              │   └────────┬────────┘                 │
              │            │                           │
              │   CAN0 ────┤       CAN1 ──────────────┤
              │            │                           │
              │   ┌────────▼────────┐  ┌────────────┐ │
              │   │ Buck 12V→5.1V   │  │ USB ETH    │ │
              │   │ Pololu D36V50F5 │  │ Adapter    │ │
              │   └────────┬────────┘  └─────┬──────┘ │
              └────────────┼─────────────────┼─────────┘
                           │                 │
                     ┌─────▼────────────────▼──────┐
                     │       OBD2 Pigtail           │
                     │  Pin 16 (12V) ← Fuse → Buck  │
                     │  Pin 4/5 (GND)               │
                     │  Pin 6 (CAN-H) → can0        │
                     │  Pin 14 (CAN-L) → can0       │
                     │  Pins 3,11,12,13 → ENET/RJ45 │
                     └──────────────────────────────┘
                                    │
                              BMW i3 OBD2
                              Port (under
                              dashboard)
```

---

## 7. Software Architecture

### 7.1 Service Dependency Graph

```
systemd-networkd
    │
    ├── can0.network (500 kbps) ─┐
    └── can1.network (100 kbps) ─┤
                                  │
                        i3autopi-can.service
                                  │
                    ┌─────────────┼─────────────┐
                    │             │              │
          i3autopi-decoder   i3autopi-enet   (can.manager
              .service           .service    unix socket)
                    │
          i3autopi-dashboard
              .service (:8080)
```

All services write to `journald`. The decoder service writes decoded signals to `/run/i3autopi/signals.json` as an atomic file replace every 500ms. The dashboard reads this file and pushes to WebSocket clients.

### 7.2 CAN Layer (`src/can`)

**`conn.py` — `CANConn` class**

The central CAN bus connection manager. Ported from `autopi-core/can_conn.py` with:

- Python 3 throughout (`queue`, f-strings, no `six`)
- All `iteritems()` calls replaced with `.items()`
- `bytearray.ljust(n, b"\x00")` for correct Python 3 bytes behavior
- `MDF4Writer` class added using `asammdf`
- No dependency on Salt minion `__salt__` globals — standalone Python

Key methods:
```python
conn = CANConn(channel="can0", bitrate=500000)
conn.open()

# OBD query (ISO 15765-4)
msgs = conn.obd_query(mode=0x01, pid=0x0D)  # vehicle speed

# Passive monitor for 5 seconds
conn.monitor_until(lambda msg: print(msg), duration=5.0)

# Dump to MDF4
conn.dump_until("/var/log/i3autopi/log.mf4", duration=30.0)

# Bitrate autodetect
conn.autodetect("passive", "obd")

conn.close()
```

**`manager.py` — `CANManager` service**

Unix domain socket server at `/run/i3autopi/can.sock`. Other services send JSON commands:

```json
{"cmd": "obd_query", "channel": "can0", "mode": 1, "pid": 13}
→ {"values": ["0d#0041 0d 1e 00 00 00 00 00"]}

{"cmd": "monitor", "channel": "can0", "duration": 2.0}
→ {"values": ["0d8#dead beef", ...]}

{"cmd": "status", "channel": "can0"}
→ {"is_open": true, "bus_state": "active", "iface_state": "up", ...}
```

### 7.3 OBD-II Service (`src/obd`)

Polls standard SAE J1979 PIDs over the D-CAN bus every 2 seconds using raw SocketCAN. No ELM327, STN1110, or serial chip of any kind.

- Sends OBD request frames directly to arbitration ID `0x7DF`
- Receives responses from `0x7E8`–`0x7EF` via CAN filter
- Handles single-frame (mode 01) and multi-frame (mode 09 VIN) responses
- Publishes decoded values into the shared `SignalState` dictionary

Polled PIDs by default:

| PID | Signal |
|-----|--------|
| 0x04 | Engine load (%) |
| 0x05 | Coolant temp (°C) |
| 0x0C | Engine RPM |
| 0x0D | Vehicle speed (km/h) |
| 0x1F | Run time since start (s) |
| 0x5C | Oil temperature (°C) |
| 0x62 | Actual engine torque (%) |
| Mode 09 PID 02 | VIN (17-char string) |

### 7.4 CAN Decoder Service (`src/decoder`)

Runs two listener threads (one per CAN interface) and decodes every received frame against `dbc/bmw_i3.dbc` using `cantools`. Unknown frame IDs are silently ignored.

Decoded signals are stored in a thread-safe `SignalState` dictionary and written to `/run/i3autopi/signals.json` at ≤ 2 Hz using atomic `os.replace()` to prevent partial reads.

**Adding signals:** Edit `dbc/bmw_i3.dbc` to add new message/signal definitions. The decoder will automatically pick them up on the next restart. The DBC format follows standard Vector/PEAK conventions.

### 7.5 eNet/DoIP Service (`src/enet`)

Uses:
- **`doipclient`** (jacobschaer/python-doipclient) — ISO 13400-2 DoIP TCP/UDP transport
- **`udsoncan`** (pylessard/python-udsoncan) — ISO 14229 UDS service layer

The service is not started automatically by default because it requires the ENET cable to be connected. Start it manually or enable the `i3autopi-enet.service` when needed.

### 7.6 Web Dashboard (`src/dashboard`)

Single-page FastAPI application:
- **GET /** — embedded dashboard HTML (no external CDN dependencies, works offline in car)
- **GET /api/signals** — JSON snapshot of all current decoded signals
- **GET /api/health** — health check
- **WS /ws** — WebSocket, pushes signal updates at 500ms intervals

The dashboard auto-discovers all signal keys in the state file and renders a card for each. Known signals (listed in `SIGNAL_META` in `app.py`) get human-readable labels, units, and color-coded thresholds.

---

## 8. Installation

### 8.1 Flash Pre-Built Image

**Requirements:** 32 GB SD card, Raspberry Pi Imager or `dd`

**Using Raspberry Pi Imager (recommended):**

1. Open [Raspberry Pi Imager](https://www.raspberrypi.com/software/)
2. **Choose OS** → **Use custom** → select `i3autopi5.img.xz`
3. **Choose Storage** → select your 32 GB SD card
4. Click the **gear icon ⚙** and optionally pre-fill:
   - Hostname: `i3autopi`
   - Enable SSH with password authentication
   - Username: `pi` / Password: `i3autopi` *(change after first boot)*
   - WiFi SSID and password (for remote access)
5. **Write** → confirm → wait for verification

**Using `dd` on macOS:**
```bash
diskutil list                              # find your SD card, e.g. /dev/disk4
diskutil unmountDisk /dev/disk4
xzcat i3autopi5.img.xz | sudo dd of=/dev/rdisk4 bs=4m status=progress conv=fsync
diskutil eject /dev/disk4
```

**Using `dd` on Linux:**
```bash
lsblk                                     # find your SD card, e.g. /dev/sdb
sudo umount /dev/sdb*
xzcat i3autopi5.img.xz | sudo dd of=/dev/sdb bs=4M status=progress conv=fsync
sync && sudo eject /dev/sdb
```

**First boot sequence:**
1. Insert SD into Pi 5, power on
2. `i3autopi-first-boot.service` runs automatically:
   - Regenerates SSH host keys
   - Installs compiled device tree overlays
   - Appends i3AutoPi block to `/boot/firmware/config.txt`
   - Expands filesystem to fill SD card
   - Enables all services
   - **Reboots the Pi automatically**
3. After reboot, access dashboard: `http://i3autopi.local:8080`

### 8.2 Manual Installation

Run this on a fresh **Raspberry Pi OS Bookworm 64-bit** install:

```bash
# Clone the repository
git clone https://github.com/damienheiser/AutoPi3-Rpi5 /opt/i3autopi-src
cd /opt/i3autopi-src

# Run the installer (requires sudo)
chmod +x scripts/setup.sh
sudo scripts/setup.sh

# Reboot to activate device tree overlays
sudo reboot
```

The installer:
1. Installs system packages: `can-utils`, `iproute2`, `device-tree-compiler`, `python3-venv`, `libopenblas-dev`
2. Compiles and installs device tree overlays (`make` in `overlays/`)
3. Creates Python venv at `/opt/i3autopi/venv` and installs all requirements
4. Installs systemd units and network config files
5. Appends `overlays/config.txt.snippet` to `/boot/firmware/config.txt`
6. Enables all services

### 8.3 Build the Image Yourself

Requires a Linux host (Ubuntu/Debian recommended) or Docker:

```bash
# Clone pi-gen
git clone https://github.com/RPi-Distro/pi-gen /tmp/pi-gen
cd /tmp/pi-gen

# Link our custom stage
ln -s /path/to/AutoPi3-Rpi5/image/stage-i3autopi ./stage-i3autopi

# Copy our config
cp /path/to/AutoPi3-Rpi5/image/config ./config

# Build using Docker (recommended — handles ARM cross-compilation)
./build-docker.sh
```

Output: `deploy/i3autopi5-YYYYMMDD-*.img`

> **Build time:** 30–60 minutes depending on CPU speed, download speed, and whether the Pi package cache is warm. The Python pip install inside QEMU is the slowest step.

---

## 9. Configuration Reference

### 9.1 config.txt / Device Tree

The following block is appended to `/boot/firmware/config.txt` by the installer:

```ini
# ── i3AutoPi5 ──────────────────────────────────────────────────────────────
[all]
dtparam=spi=on                                  # Enable SPI0 and SPI1
dtoverlay=spi1-1cs                              # Activate SPI1 auxiliary bus
dtoverlay=mcp2518fd-can0,oscillator=40000000,interrupt=25   # can0 on SPI0
dtoverlay=mcp2518fd-can1,oscillator=40000000,interrupt=24   # can1 on SPI1
enable_uart=1                                   # Debug serial on UART0
usb_max_current_enable=1                        # Allow >900mA USB current
# ──────────────────────────────────────────────────────────────────────────
```

**Changing the interrupt GPIO pins:**

If your HAT uses different GPIO pins for interrupts, edit the `interrupt=N` parameters in `config.txt`. If they differ from the defaults (25 and 24), also edit the overlay `.dts` files and recompile:

```bash
cd /opt/i3autopi/overlays
# Edit mcp2518fd-can0-overlay.dts: change "interrupts = <25 ...>" to your pin
make
sudo make install
sudo reboot
```

**Using MCP2515 instead of MCP2518FD:**

Replace the `dtoverlay=mcp2518fd-*` lines with:
```ini
dtoverlay=mcp2515-can0,oscillator=16000000,interrupt=25
dtoverlay=mcp2515-can1,oscillator=16000000,interrupt=24
```
(Adjust oscillator frequency — most MCP2515 boards use 16 MHz)

### 9.2 Environment Variables

All services respect these environment variables (set in the systemd unit `[Service]` section or `/etc/i3autopi.conf`):

| Variable | Default | Description |
|---|---|---|
| `I3_CAN0_CHANNEL` | `can0` | Primary CAN interface (PT-CAN/D-CAN) |
| `I3_CAN1_CHANNEL` | `can1` | Secondary CAN interface (K-CAN) |
| `I3_LOG_DIR` | `/var/log/i3autopi` | Directory for CAN log files |
| `I3_ENET_HOST` | `169.254.1.1` | BMW ZGW IP address |
| `I3_ENET_PORT` | `6801` | BMW DoIP TCP port |
| `I3_HOSTNAME` | `i3autopi` | Hostname set on first boot |
| `I3_WIFI_SSID` | *(empty)* | WiFi SSID for first-boot config |
| `I3_WIFI_PASS` | *(empty)* | WiFi password for first-boot config |

### 9.3 Changing CAN Bitrates

Bitrates are set in the systemd-networkd `.network` files:

```ini
# /etc/systemd/network/can0.network
[CAN]
BitRate=500K       # D-CAN / PT-CAN: always 500 kbps on BMW i3
SamplePoint=0.875
RestartSec=100ms
```

```ini
# /etc/systemd/network/can1.network
[CAN]
BitRate=100K       # K-CAN: always 100 kbps
SamplePoint=0.875
RestartSec=100ms
```

After changing:
```bash
sudo systemctl restart systemd-networkd
```

### 9.4 eNet Host / Port

BMW i3 ZGW typically responds on `169.254.1.1` (link-local). Ensure your Ethernet adapter is on the same `/16` subnet:

```bash
sudo ip addr add 169.254.1.2/16 dev eth1
```

For a permanent static address, add to `/etc/systemd/network/eth1.network`:
```ini
[Match]
Name=eth1

[Network]
Address=169.254.1.2/16
```

---

## 10. Dashboard

### 10.1 Accessing the Dashboard

After boot, navigate to:
```
http://i3autopi.local:8080
```
or
```
http://<pi-ip-address>:8080
```

The dashboard works on any device with a browser — phone, tablet, laptop. No installation required.

### 10.2 Signal Cards & Thresholds

Each decoded signal appears as a card. Colors:

| Color | Meaning |
|---|---|
| White | Normal |
| Orange (⚠) | Warning threshold crossed |
| Red (🔴) | Alert threshold crossed |
| Blue flash | Signal just updated |

Built-in thresholds:

| Signal | Warning | Alert |
|---|---|---|
| State of Charge | < 20% | < 10% |
| Battery temp max | > 40°C | > 50°C |
| Electric range | < 30 km | < 15 km |
| 12V aux battery | < 11.8V | < 11.5V |

To add or modify thresholds, edit `SIGNAL_META` in `src/dashboard/app.py`.

### 10.3 REST API

```bash
# All current signals as JSON
curl http://i3autopi.local:8080/api/signals

# Health check
curl http://i3autopi.local:8080/api/health
```

Example `/api/signals` response:
```json
{
  "SME_01.SOC_Display": 78.3,
  "SME_02.SOH": 94.0,
  "SME_02.BattTemp_Max": 22.5,
  "SME_02.BattVoltage": 389.4,
  "DSC_01.VehicleSpeed": 0.0,
  "KOMBI_Range.ElecRange": 142,
  "OBD.VIN": "WBYAL1C5XEV999999",
  "_ts": 1746123456.789
}
```

### 10.4 WebSocket Protocol

Connect to `ws://i3autopi.local:8080/ws`. The server pushes the full signal dictionary as a JSON string every 500ms (or whenever the signal file changes):

```javascript
const ws = new WebSocket('ws://i3autopi.local:8080/ws');
ws.onmessage = (event) => {
  const signals = JSON.parse(event.data);
  console.log('SOC:', signals['SME_01.SOC_Display']);
};
// Send any text to keep connection alive
setInterval(() => ws.send('ping'), 15000);
```

---

## 11. CAN Signal Reference

> All signals decoded from `dbc/bmw_i3.dbc`. Community-sourced. Verify with `candump` on your specific vehicle before trusting for any purpose.

### 11.1 Battery / BMS Signals (SME)

SME = Speichermanagementelektronik (Battery Management System)

| Dashboard Key | CAN ID | Signal | Unit | Scale | Notes |
|---|---|---|---|---|---|
| `SME_01.SOC_Display` | 1164 | SOC shown to driver | % | 0.1 | 0–100% |
| `SME_01.SOC_Raw` | 1164 | True BMS SOC | % | 0.1 | May differ from display |
| `SME_02.SOH` | 1165 | State of Health | % | 0.5 | 100% = new |
| `SME_02.BattTemp_Max` | 1165 | Maximum cell temp | °C | 1, offset −40 | |
| `SME_02.BattTemp_Min` | 1165 | Minimum cell temp | °C | 1, offset −40 | |
| `SME_02.BattVoltage` | 1165 | Pack voltage | V | 0.1 | 0–500V |
| `SME_03.PackCurrent` | 1166 | Pack current | A | 0.1 | + = discharge |
| `SME_03.PackPower` | 1166 | Pack power | kW | 0.01 | + = discharge |
| `SME_CellVolt.CellVolt_N` | 1520 | Cell voltage N (1–4) | V | 0.001, offset 2.0 | |

### 11.2 Charge Control (LIM)

LIM = Ladung Integration Modul

| Dashboard Key | CAN ID | Signal | Unit | Notes |
|---|---|---|---|---|
| `LIM_01.ChargeState` | 1568 | Charge state | enum | 0=off 1=AC 2=DC 3=fault |
| `LIM_01.ChargeType` | 1568 | Charger type | enum | |
| `LIM_01.TargetSOC` | 1568 | Target charge SOC | % | Set by user / timer |
| `LIM_01.ChargeAmps` | 1568 | AC charge current | A | |
| `LIM_01.ChargeVolts` | 1568 | AC charge voltage | V | |
| `LIM_02.DC_ChargeAmps` | 1569 | DC fast charge current | A | CCS only |
| `LIM_02.DC_ChargeVolts` | 1569 | DC fast charge voltage | V | CCS only |
| `LIM_02.LIM_Temp` | 1569 | LIM module temperature | °C | |

### 11.3 Drive / Motor (EME)

| Dashboard Key | CAN ID | Signal | Unit | Notes |
|---|---|---|---|---|
| `EME_Status.MotorSpeed` | 166 | Motor speed | rpm | 0–20,000 |
| `EME_Status.MotorTorque` | 166 | Motor torque | Nm | Signed, ± 500 Nm |
| `EME_Status.DriveReady` | 166 | Ready-to-drive flag | bool | |
| `EME_Status.Recuperation` | 166 | Regen braking active | bool | |

### 11.4 Vehicle Speed / Dynamics (DSC)

| Dashboard Key | CAN ID | Signal | Unit | Notes |
|---|---|---|---|---|
| `DSC_01.VehicleSpeed` | 416 | Vehicle speed | km/h | 0.01 scale |
| `DSC_01.Odometer` | 416 | Total odometer | km | |
| `DSC_WheelSpeeds.WheelFL` | 418 | Front-left wheel speed | km/h | |
| `DSC_WheelSpeeds.WheelFR` | 418 | Front-right wheel speed | km/h | |
| `DSC_WheelSpeeds.WheelRL` | 418 | Rear-left wheel speed | km/h | |
| `DSC_WheelSpeeds.WheelRR` | 418 | Rear-right wheel speed | km/h | |

### 11.5 HVAC (IHKA)

| Dashboard Key | CAN ID | Signal | Unit | Notes |
|---|---|---|---|---|
| `IHKA_01.CabinTemp_Set` | 1344 | Set cabin temperature | °C | 16–30°C |
| `IHKA_01.CabinTemp_Act` | 1344 | Actual cabin temperature | °C | |
| `IHKA_01.HVACActive` | 1344 | HVAC on/off | bool | |
| `IHKA_01.HeatPumpActive` | 1344 | Heat pump on/off | bool | |

### 11.6 Range / Energy (KOMBI)

| Dashboard Key | CAN ID | Signal | Unit | Notes |
|---|---|---|---|---|
| `KOMBI_Range.ElecRange` | 1632 | Electric range estimate | km | |
| `KOMBI_Range.TotalRange` | 1632 | Total range (BEV+REx) | km | REx only |
| `KOMBI_Range.EnergyUsed` | 1632 | Energy used since full | kWh | |
| `KOMBI_12V.AuxBatt_V` | 1056 | 12V auxiliary battery | V | Normal: 12.6–14.4V |

### 11.7 Gear Selector (SMG)

| Dashboard Key | CAN ID | Signal | Values |
|---|---|---|---|
| `SMG_GearPos.GearSelector` | 168 | Gear position | 0=P, 1=R, 2=N, 3=D, 4=B (regen) |

### 11.8 OBD-II Standard PIDs

Accessed via `src/obd/service.py`, D-CAN on can0 (ISO 15765-4).

| Dashboard Key | PID | Description | Unit |
|---|---|---|---|
| `OBD.EngineLoad` | 0x04 | Calculated engine load | % |
| `OBD.CoolantTemp` | 0x05 | Engine coolant temperature | °C |
| `OBD.EngineRPM` | 0x0C | Engine speed | rpm |
| `OBD.VehicleSpeed` | 0x0D | Vehicle speed | km/h |
| `OBD.RunTime` | 0x1F | Run time since engine start | s |
| `OBD.OilTemp` | 0x5C | Engine oil temperature | °C |
| `OBD.ActualEngTorque` | 0x62 | Actual engine torque | % |
| `OBD.VIN` | Mode 09 PID 02 | Vehicle Identification Number | string |

---

## 12. eNet / DoIP / UDS Usage

### 12.1 Connecting

```python
from src.enet.service import ENetService

svc = ENetService(host="169.254.1.1", port=6801)

# Discover what's on the network first
entities = svc.discover(timeout=3.0)
print(f"Found {len(entities)} DoIP entities: {entities}")

# Connect (opens DoIP + activates UDS routing)
if svc.connect():
    print("Connected to BMW i3 ZGW")
else:
    print("Connection failed — check ENET cable and activation resistor")
```

### 12.2 Reading Data

```python
# VIN
vin = svc.read_vin()
print(f"VIN: {vin}")    # "WBYAL1C5XEV..."

# Odometer (BMW proprietary DID 0xF410)
odo = svc.read_odometer()
print(f"Odometer: {odo} km")

# Any DID (raw bytes)
raw = svc.read_data(did=0xF187)   # Part number
print(f"Part number: {raw}")

svc.disconnect()
```

### 12.3 Reading DTCs

```python
dtcs = svc.read_dtcs()
for dtc in dtcs:
    print(f"DTC: {dtc['code']}  Status: {dtc['status']:08b}")

# Clear all DTCs (use carefully)
svc.clear_dtcs()
```

### 12.4 ECU Coding (Write)

> **⚠ WARNING:** Writing incorrect values to ECU coding DIDs can disable vehicle functions, trigger limp-home mode, or require dealer intervention to recover. Always back up the current value first and understand exactly what you are writing.

```python
# MUST enter extended session before writing
svc.enter_extended_session()

# Read current value first (backup)
current = svc.read_data(did=0xXXXX)
print(f"Current value: {current.hex()}")

# Write new value
success = svc.write_data(did=0xXXXX, value=bytes.fromhex("AABBCC"))
print(f"Write {'succeeded' if success else 'FAILED'}")

# Return to default session
svc.enter_default_session()
svc.disconnect()
```

### 12.5 Session Control

| Session | Use |
|---|---|
| Default (0x01) | Normal operation, read access |
| Extended (0x03) | Required for WriteDataByIdentifier |
| Programming (0x02) | ECU flashing — requires security access |

### 12.6 Known DIDs

| DID (hex) | Description | Length | Notes |
|---|---|---|---|
| 0xF190 | VIN | 17 bytes | ASCII |
| 0xF18C | ECU serial number | 20 bytes | ASCII |
| 0xF187 | ECU part number | 11 bytes | ASCII |
| 0xF410 | Odometer | 3 bytes | Big-endian km |
| 0xF15A | BMW coding index | varies | Vehicle-specific |
| 0xF111 | ECU software version | varies | |

---

## 13. CAN Logging

Log CAN traffic to multiple formats using `CANConn.dump_until()`:

```python
from src.can.conn import CANConn

conn = CANConn(channel="can0", bitrate=500000)
conn.open()

# MDF4 (ASAM standard, opens in ETAS, CANalyzer, etc.)
conn.dump_until("/var/log/i3autopi/session.mf4", duration=60.0)

# ASC (Vector ASCII format)
conn.dump_until("/var/log/i3autopi/session.asc", duration=60.0)

# BLF (Binary Logging Format — compact, industry standard)
conn.dump_until("/var/log/i3autopi/session.blf", duration=60.0)

# CSV (simple, human-readable)
conn.dump_until("/var/log/i3autopi/session.csv", duration=60.0)

conn.close()
```

Or from the command line using `can-utils`:
```bash
# Raw frame dump
candump can0 | tee /var/log/i3autopi/raw_$(date +%Y%m%d_%H%M%S).log

# Log to file in SocketCAN log format
candump -l can0    # produces candump-YYYY-MM-DD_HH.MM.SS.log

# Play back a log file onto the bus (useful for offline testing)
canplayer -I session.log
```

---

## 14. Systemd Services

| Service | Description | Default |
|---|---|---|
| `i3autopi-first-boot` | One-shot first-boot configurator | Enabled, self-disables |
| `i3autopi-can` | CAN manager unix socket server | Enabled |
| `i3autopi-decoder` | BMW i3 DBC decoder | Enabled |
| `i3autopi-enet` | eNet/DoIP/UDS diagnostic service | Enabled |
| `i3autopi-dashboard` | FastAPI web dashboard :8080 | Enabled |

```bash
# Check status of all services
systemctl status 'i3autopi-*'

# Follow live logs for a specific service
journalctl -u i3autopi-decoder -f

# Restart a service
sudo systemctl restart i3autopi-decoder

# Disable a service (e.g., eNet if no cable connected)
sudo systemctl disable i3autopi-enet
```

---

## 15. Troubleshooting

### 15.1 CAN Interface Not Coming Up

```bash
# Check if the overlay loaded
dmesg | grep -i "mcp\|can\|spi"

# Check if the device appears
ls /sys/bus/spi/devices/

# Try bringing up manually
sudo ip link set can0 up type can bitrate 500000
ip link show type can
```

If `mcp251xfd` driver is not found:
- Confirm `dtoverlay=mcp2518fd-can0,...` is in `/boot/firmware/config.txt`
- Confirm the `.dtbo` files are in `/boot/firmware/overlays/`
- Check `dtc` compilation produced valid output: `dtc -I dtb -O dts mcp2518fd-can0.dtbo`

### 15.2 No Frames on candump

```bash
candump can0
```

If no frames appear:
1. **CAN-H / CAN-L reversed** — swap the two wires at the OBD2 connector
2. **Bus off state** — try `sudo ip link set can0 down && sudo ip link set can0 up type can bitrate 500000 restart-ms 100`
3. **Wrong bitrate** — BMW D-CAN is 500 kbps, K-CAN is 100 kbps. Try the autodetect: `conn.autodetect("passive")`
4. **Termination issue** — ensure no external 120 Ω resistor was added
5. **Car asleep** — the ZGW and many ECUs sleep after ignition off. Ignition must be ON (position 2) or KL15 must be active

### 15.3 Dashboard Shows No Data

```bash
# Is the decoder running?
systemctl status i3autopi-decoder

# Is the signal file being written?
watch cat /run/i3autopi/signals.json

# Is the dashboard getting the file?
journalctl -u i3autopi-dashboard -f
```

If the signal file is empty: the decoder is running but no known CAN frames are being received. Check CAN connectivity first (section 15.2).

### 15.4 eNet Connection Refused

```bash
# Is the ENET interface up?
ip addr show eth1

# Can you reach the ZGW?
ping 169.254.1.1

# Is the activation resistor present?
# (510 Ω between OBD2 pin 16 and RJ45 pin 8 in ENET cable)
```

If `ping` fails:
- Check Ethernet adapter is detected: `lsusb` (USB adapter) or `ip link`
- Set static address: `sudo ip addr add 169.254.1.2/16 dev eth1`
- Confirm ENET cable wiring matches the pinout in [section 6.3](#63-enet-cable-enetdoip)
- Try both straight and crossover cable orientation (if no auto-MDIX on adapter)
- Some i3 model years require ignition ON for eNet to activate

### 15.5 Pi Reboots / Crashes in Car

Vehicle 12V systems are electrically hostile:
- **Load dump:** When a large load (starter motor, relay) switches off, voltage spikes up to 60–120V for microseconds
- **Ground offset:** Chassis ground can shift during cranking
- **Alternator ripple:** Up to ±2V ripple at 100–200 Hz

Mitigations:
1. Add 100µF 100V capacitor across 12V at OBD2 connector (see section 6.4)
2. Add TVS diode P6KE18A in parallel for fast transient suppression
3. Use a regulated buck converter with over-voltage protection, not a bare LDO
4. Ensure SD card is A2-rated with write acceleration; slow cards corrupt easily during power interruptions

---

## 16. AutoPi Upstream — What Was Kept vs Replaced

### Kept and Ported to Python 3

| Module | Upstream | This Repo | Changes |
|---|---|---|---|
| `can_conn.py` | `ext/_utils/can_conn.py` | `src/can/conn.py` | Python 3, MDF4 added, no Salt globals |
| `socketcan.py` | `ext/_modules/socketcan.py` | Inlined in `conn.py` | No Salt `__salt__` dependency |
| `can_manager.py` | `ext/_engines/can_manager.py` | `src/can/manager.py` | Unix socket instead of Salt IPC |
| `obd_conn.py` | `ext/_utils/obd_conn.py` | `src/obd/service.py` | Direct SocketCAN, no serial/ELM327 |

### Removed (AutoPi TMU Hardware-Specific)

| Module | Reason |
|---|---|
| `stn11xx.py` | STN1110 ELM327-compatible serial chip (not on Pi 5) |
| `spm.py` / `spm2_conn.py` / `spm3_conn.py` / `spm4_conn.py` | AutoPi proprietary power management microcontroller |
| `ec2x.py` / `ec2x_manager.py` / `le910cx_conn.py` | Quectel EC21/EC25 4G cellular modem (AutoPi carrier board) |
| `ble.py` / `ble_manager.py` | AutoPi BLE coprocessor chip |
| `acc.py` / `acc_manager.py` / `lsm6dsl_conn.py` / `mma8x5x_conn.py` | AutoPi onboard accelerometer |
| `dac.py` / `mcp4725_conn.py` | AutoPi DAC chip |
| `crypto.py` / `se05x_conn.py` / `atecc108a_conn.py` | NXP SE051 hardware secure element |
| `rfid.py` / `rfidreader_conn.py` | RFID reader (AutoPi OEM) |
| `key_fob.py` / `key_fob_manager.py` | Key fob integration (AutoPi OEM) |
| `cloud_manager.py` / `cloud_returner.py` | AutoPi cloud subscription service |
| `minionutil.py` / Salt pillar / Salt state | SaltStack configuration management |

### Cherry-Picked from autopi-core v1.28.0

| Feature | Source in upstream | Implementation here |
|---|---|---|
| CAN-FD (dbitrate + fd=on) | `socketcan.up()` fd param | `can_up()` in `conn.py` |
| DBC on-device decoding | Mentioned in changelog | `src/decoder/service.py` via cantools |
| MDF4 log format | Not in upstream | `MDF4Writer` in `conn.py` (new) |
| Bitrate autodetect | `CANConn.autodetect()` | Direct port to Py3 |
| SAE J1939 groundwork | `_j1939_autodetect` stub | Stub retained, not yet implemented |

---

## 17. Contributing & Extending

### Adding New CAN Signals

1. Identify the CAN frame ID and bit layout using `candump -td can0` while the vehicle is running
2. Add a `BO_` block to `dbc/bmw_i3.dbc` following the DBC format:
   ```
   BO_ <decimal-id> <message-name>: <length> <sender>
    SG_ <signal-name> : <start-bit>|<length>@<byte-order><signedness> (<scale>,<offset>) [<min>|<max>] "<unit>" <receivers>
   ```
3. Add a dashboard `SIGNAL_META` entry in `src/dashboard/app.py` for a human-readable label and optional thresholds
4. Restart `i3autopi-decoder`: `sudo systemctl restart i3autopi-decoder`

### Adding New OBD PIDs

Edit `PIDS` dictionary in `src/obd/service.py`:
```python
PIDS = {
    ...
    0x5E: ("FuelRate", lambda b: ((b[0] << 8) | b[1]) * 0.05, "L/h"),
}
```

### Adding a New UDS DID

In `src/enet/service.py`, add to `_uds_config()`:
```python
"data_identifiers": {
    ...
    0xXXXX: udsoncan.AsciiCodec(N),   # if it's a string of length N
    # or
    0xXXXX: udsoncan.DidCodec,        # raw bytes
}
```

### Pull Requests

Issues and PRs are welcome. Please:
- Test against a real BMW i3 or a CAN bus simulator before submitting DBC changes
- Keep the CAN layer free of BMW-specific logic (BMW i3 knowledge belongs in `src/decoder` and `dbc/`)
- Document any new signal with source (capture log, forum link, or OVMS reference)

---

## 18. Roadmap

| Feature | Priority | Status |
|---|---|---|
| MQTT publisher for Home Assistant integration | High | Planned |
| GPS/GNSS integration (USB dongle) | Medium | Planned |
| SAE J1939 full implementation | Medium | Stub exists |
| K-CAN gateway breakout (K-CAN4 access) | High | Research phase |
| Grafana + InfluxDB time-series dashboard option | Medium | Planned |
| OBD2 DTC decoder (translate codes to descriptions) | Low | Planned |
| Remote SSH tunnel via Cloudflare Tunnel / ngrok | Low | Planned |
| BimmerCode-style coding preset files | High | Research phase |
| Automatic log upload when WiFi available | Low | Planned |
| Wake-on-ignition via GPIO sense | Medium | Planned |

---

## 19. Credits & References

### Upstream Projects

| Project | Use |
|---|---|
| [autopi-io/autopi-core](https://github.com/autopi-io/autopi-core) | CAN connection layer ported from here |
| [damienmaguire/BMW-i3-CCS](https://github.com/damienmaguire/BMW-i3-CCS) | BMW i3 LIM DBC file and CAN captures |
| [openvehicles/Open-Vehicle-Monitoring-System-3](https://github.com/openvehicles/Open-Vehicle-Monitoring-System-3) | BMW i3 signal mapping reference |
| [hardbyte/python-can](https://github.com/hardbyte/python-can) | SocketCAN Python abstraction |
| [cantools/cantools](https://github.com/cantools/cantools) | DBC file decoding |
| [jacobschaer/python-doipclient](https://github.com/jacobschaer/python-doipclient) | DoIP ISO 13400 client |
| [pylessard/python-udsoncan](https://github.com/pylessard/python-udsoncan) | UDS ISO 14229 client |
| [asammdf](https://github.com/danielhrisca/asammdf) | ASAM MDF4 read/write |
| [RPi-Distro/pi-gen](https://github.com/RPi-Distro/pi-gen) | SD card image builder |

### Community Resources

- BMW i3 OVMS forum: [https://www.openvehicles.com/](https://www.openvehicles.com/)
- Bimmerfest eNet/ENET wiring threads
- BMW E/F-series CAN bus reverse engineering community (various forums)
- AutoPi documentation: [https://docs.autopi.io/](https://docs.autopi.io/)

### BMW Technical Documentation

- BMW i3 Technical Training Manual (available on ManualsLib)
- BMW ISTA-D / ISTA-P (BMW dealer diagnostic software — not open source)
- BMW E-sys (NCS Expert successor — not open source)

---

## 20. License

Apache License 2.0 — see [LICENSE](LICENSE).

This project forks [autopi-io/autopi-core](https://github.com/autopi-io/autopi-core), which is also Apache 2.0.

BMW i3 DBC signals sourced from community reverse engineering efforts. No BMW proprietary data or code is included. BMW, i3, and related trademarks are property of BMW AG.

---

<div align="center">

Built with 🐍 Python · 🥧 Raspberry Pi 5 · ⚡ BMW i3

*Not affiliated with AutoPi.io, BMW AG, or Raspberry Pi Ltd.*

</div>
