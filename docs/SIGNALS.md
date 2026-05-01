# BMW i3 CAN Signal Reference

All signals decoded from the BMW i3 DBC database (`dbc/bmw_i3.dbc`).
Signal names in the dashboard and API follow the pattern `<ECU>.<Signal>`.

> **Warning:** All signals are reverse-engineered by the community.
> Accuracy and availability vary by model year (2014–2022) and trim (BEV / REx).
> Do not use for safety-critical decisions.

---

## Battery (SME — Speichermanagementelektronik)

| Signal name              | CAN ID (dec) | Description                  | Unit  | Range       |
|--------------------------|-------------|------------------------------|-------|-------------|
| `SME_01.SOC_Display`     | 1164        | State of Charge (display)    | %     | 0–100       |
| `SME_01.SOC_Raw`         | 1164        | State of Charge (raw BMS)    | %     | 0–100       |
| `SME_02.SOH`             | 1165        | State of Health              | %     | 0–100       |
| `SME_02.BattTemp_Max`    | 1165        | Pack maximum cell temp       | °C    | −40 to 150  |
| `SME_02.BattTemp_Min`    | 1165        | Pack minimum cell temp       | °C    | −40 to 150  |
| `SME_02.BattVoltage`     | 1165        | Pack voltage                 | V     | 0–500       |
| `SME_03.PackCurrent`     | 1166        | Pack current (+ = discharge) | A     | −1000–1000  |
| `SME_03.PackPower`       | 1166        | Pack power (+ = discharge)   | kW    | −200–200    |
| `SME_CellVolt.CellVolt_N`| 1520        | Individual cell voltages     | V     | 2.0–4.5     |

---

## Charge Control (LIM — Ladung Integration Modul)

| Signal name              | CAN ID | Description                  | Unit | Notes                    |
|--------------------------|--------|------------------------------|------|--------------------------|
| `LIM_01.ChargeState`     | 1568   | Charging state               | enum | 0=off 1=AC 2=DC 3=fault  |
| `LIM_01.ChargeType`      | 1568   | Charger type                 | enum |                          |
| `LIM_01.TargetSOC`       | 1568   | Target charge SOC            | %    |                          |
| `LIM_01.ChargeAmps`      | 1568   | AC charge current            | A    |                          |
| `LIM_01.ChargeVolts`     | 1568   | AC charge voltage            | V    |                          |
| `LIM_02.DC_ChargeAmps`   | 1569   | DC fast charge current       | A    | CCS only                 |
| `LIM_02.DC_ChargeVolts`  | 1569   | DC fast charge voltage       | V    | CCS only                 |
| `LIM_02.LIM_Temp`        | 1569   | LIM module temperature       | °C   |                          |

---

## Drive / Motor (EME — Elektromotoreinheit)

| Signal name                | CAN ID | Description          | Unit | Range         |
|----------------------------|--------|----------------------|------|---------------|
| `EME_Status.MotorSpeed`    | 166    | Motor speed          | rpm  | 0–20,000      |
| `EME_Status.MotorTorque`   | 166    | Motor torque (±)     | Nm   | −500 to 500   |
| `EME_Status.DriveReady`    | 166    | Drive-ready flag     | bool | 0/1           |
| `EME_Status.Recuperation`  | 166    | Recuperation active  | bool | 0/1           |

---

## Vehicle / DSC (Dynamic Stability Control)

| Signal name                | CAN ID | Description        | Unit  | Notes              |
|----------------------------|--------|--------------------|-------|--------------------|
| `DSC_01.VehicleSpeed`      | 416    | Vehicle speed      | km/h  | 0.01 km/h per bit  |
| `DSC_01.Odometer`          | 416    | Total odometer     | km    |                    |
| `DSC_WheelSpeeds.WheelFL`  | 418    | Front-left wheel   | km/h  |                    |
| `DSC_WheelSpeeds.WheelFR`  | 418    | Front-right wheel  | km/h  |                    |
| `DSC_WheelSpeeds.WheelRL`  | 418    | Rear-left wheel    | km/h  |                    |
| `DSC_WheelSpeeds.WheelRR`  | 418    | Rear-right wheel   | km/h  |                    |

---

## HVAC (IHKA)

| Signal name                  | CAN ID | Description            | Unit | Range  |
|------------------------------|--------|------------------------|------|--------|
| `IHKA_01.CabinTemp_Set`      | 1344   | Set cabin temperature  | °C   | 16–30  |
| `IHKA_01.CabinTemp_Act`      | 1344   | Actual cabin temp      | °C   | 0–50   |
| `IHKA_01.HVACActive`         | 1344   | HVAC on/off            | bool |        |
| `IHKA_01.HeatPumpActive`     | 1344   | Heat pump on/off       | bool |        |

---

## Range / Energy (KOMBI)

| Signal name                  | CAN ID | Description        | Unit | Notes          |
|------------------------------|--------|--------------------|------|----------------|
| `KOMBI_Range.ElecRange`      | 1632   | Electric range     | km   |                |
| `KOMBI_Range.TotalRange`     | 1632   | Total range (REx)  | km   | REx only       |
| `KOMBI_Range.EnergyUsed`     | 1632   | Energy consumed    | kWh  | Since last full |
| `KOMBI_12V.AuxBatt_V`        | 1056   | 12V aux battery    | V    | Normal 12.6–14.4|

---

## Gear Selector (SMG)

| Signal name                | CAN ID | Description      | Unit | Values            |
|----------------------------|--------|------------------|------|-------------------|
| `SMG_GearPos.GearSelector` | 168    | Gear position    | enum | 0=P 1=R 2=N 3=D 4=B |

---

## OBD-II Standard PIDs (D-CAN, Mode 01)

Queried via ISO 15765-4 on can0 (500 kbps), broadcast ID 0x7DF.

| Signal name            | PID (hex) | Description         | Unit  |
|------------------------|-----------|---------------------|-------|
| `OBD.EngineLoad`       | 0x04      | Calculated load     | %     |
| `OBD.CoolantTemp`      | 0x05      | Engine coolant temp | °C    |
| `OBD.EngineRPM`        | 0x0C      | Engine RPM          | rpm   |
| `OBD.VehicleSpeed`     | 0x0D      | Vehicle speed       | km/h  |
| `OBD.RunTime`          | 0x1F      | Run time since start| s     |
| `OBD.OilTemp`          | 0x5C      | Oil temperature     | °C    |
| `OBD.ActualEngTorque`  | 0x62      | Actual torque       | %     |
| `OBD.VIN`              | Mode 09 PID 02 | Vehicle VIN   | string|

---

## eNet / DoIP DIDs (UDS ReadDataByIdentifier)

Accessed via the ENET cable + `src/enet/service.py`.

| DID (hex) | Description                     | Notes                        |
|-----------|---------------------------------|------------------------------|
| 0xF190    | VIN                             | 17-char ASCII                |
| 0xF18C    | ECU serial number               | 20-char ASCII                |
| 0xF187    | ECU part number                 | 11-char ASCII                |
| 0xF410    | Odometer (BMW proprietary)      | 3-byte big-endian km         |
| Any       | ECU coding data                 | Use E-sys or extended session |

---

## Dashboard Thresholds (default alerts)

| Signal                   | Warning    | Alert      |
|--------------------------|------------|------------|
| SOC                      | < 20%      | < 10%      |
| Battery pack max temp    | > 40°C     | > 50°C     |
| Electric range           | < 30 km    | < 15 km    |
| 12V aux battery          | < 11.8V    | < 11.5V    |
