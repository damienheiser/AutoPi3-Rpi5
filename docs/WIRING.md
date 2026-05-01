# Wiring Guide — i3AutoPi5

## CAN Bus HAT (Dual MCP2518FD)

Two MCP2518FD-based SPI CAN controllers are required. You can use two separate
HATs, a dual-port board, or a custom PCB. Example products:
- WaveShare 2-CH CAN FD HAT (MCP2518FD, dual channel)
- Copperhill Technologies CAN-FD-Pi-Plus

### Pin Assignment

| Signal    | Pi 5 GPIO (BCM) | Physical Pin | Notes              |
|-----------|-----------------|-------------|---------------------|
| SPI0 CLK  | GPIO 11 (SCLK)  | 23          | can0 SPI clock      |
| SPI0 MOSI | GPIO 10 (MOSI)  | 19          | can0 data out       |
| SPI0 MISO | GPIO 9  (MISO)  | 21          | can0 data in        |
| SPI0 CE0  | GPIO 8          | 24          | can0 chip select    |
| can0 IRQ  | GPIO 25         | 22          | can0 interrupt (▼)  |
| SPI1 CLK  | GPIO 21 (AUX)   | 40          | can1 SPI clock      |
| SPI1 MOSI | GPIO 20 (AUX)   | 38          | can1 data out       |
| SPI1 MISO | GPIO 19 (AUX)   | 35          | can1 data in        |
| SPI1 CE0  | GPIO 18         | 12          | can1 chip select    |
| can1 IRQ  | GPIO 24         | 18          | can1 interrupt (▼)  |
| 3.3V      | 3V3 power       | 1, 17       | Logic power         |
| GND       | Ground          | 6, 9, 14…   | Common ground       |

> IRQ GPIO numbers are defaults. Change `interrupt=N` in config.txt and
> rebuild overlays if your board uses different pins.

### MCP2518FD Oscillator

The MCP2518FD requires an external crystal/oscillator. Most boards ship with
40 MHz. If yours uses 20 MHz, change `oscillator=20000000` in config.txt.

---

## OBD2 → CAN Connection (D-CAN / PT-CAN)

| OBD2 Pin | Signal       | CAN Wire |
|----------|--------------|----------|
| 4        | Chassis GND  | Shield / GND to TJA1050 |
| 5        | Signal GND   | GND                     |
| 6        | CAN-H (PT-CAN/D-CAN) | TJA1050 CANH  |
| 14       | CAN-L (PT-CAN/D-CAN) | TJA1050 CANL  |

Connect CAN-H/L to your can0 port (MCP2518FD → TJA1050 transceiver pair).

For K-CAN (100 kbps), a BMW-specific gateway breakout is needed —
not directly on the standard OBD2 16-pin connector.

---

## eNet / DoIP Connection

BMW i3 exposes DoIP over 100BASE-TX Ethernet through the OBD2 port
using a custom cable (commonly called an "ENET cable").

### ENET Cable Pinout (OBD2 16-pin → RJ45)

| OBD2 Pin | RJ45 Pin | Signal   |
|----------|----------|----------|
| 12       | 1        | Tx+      |
| 13       | 2        | Tx−      |
| 3        | 3        | Rx+      |
| 11       | 6        | Rx−      |
| 16 (Vbat)→ 8 | 8 ← via 510Ω | Activation/termination |

Add a 510 Ω resistor between OBD2 pin 16 and RJ45 pin 8 to activate
the BMW gateway's Ethernet interface.

Connect the RJ45 to a **dedicated USB 100BASE-TX Ethernet adapter** on
the Pi (or the Pi 5's native GbE port if nothing else needs it).

The BMW ZGW (Central Gateway) will be reachable at `169.254.1.1` on
a link-local address. Set your Ethernet interface to the same subnet:

```bash
sudo ip addr add 169.254.1.2/16 dev eth0
```

Then test with:

```bash
ping 169.254.1.1
```

---

## Power Supply

The BMW i3 OBD2 port supplies:
- Pin 16: Battery+ (12V, always on, up to 5A fused)
- Pin 4/5: Ground

A 12V → 5.1V / 5A buck converter is needed for the Pi 5 (USB-C PD 5V/5A).
Recommended: Pololu D36V50F5 or DROK mini-360.

The Pi 5 can draw up to 25W peak under full CPU + CAN + WiFi load.
Use at minimum a 3A converter; 5A is recommended.

---

## Termination

BMW CAN buses are already terminated at the ECU nodes inside the car.
**Do not add 120 Ω termination resistors** on your interface — it will
cause CAN errors. The TJA1050 transceiver operates in receive-only mode
when not transmitting; no additional termination is required on the Pi side.
