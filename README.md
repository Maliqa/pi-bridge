# ⚡ PI Bridge — Universal Industrial Protocol Gateway

> Python-based multi-protocol industrial data gateway to OSIsoft PI System.  
> Supports **Modbus TCP, OPC UA, OPC DA, MQTT, Serial RS-485, REST API**.

![PI Bridge Dashboard](https://img.shields.io/badge/status-active-brightgreen)
![Python](https://img.shields.io/badge/python-3.11-blue)
![License](https://img.shields.io/badge/license-MIT-green)

---

## What is PI Bridge?

PI Bridge is a lightweight Python application that acts as a universal **industrial protocol gateway** — reading data from any field device (PLC, DCS, RTU, IoT sensor) and writing it to **OSIsoft PI Data Archive** via AF SDK or a local SQLite mock archive for testing.

```
Field Devices (PLC / DCS / Sensor)
        │
   Modbus TCP │ OPC UA │ OPC DA │ MQTT │ Serial │ REST
        │
  [PI Bridge — Python]
   Engine + Buffer + Validator + Watchdog
        │
  PI Data Archive (Windows/AF SDK)
  OR Mock Archive  (SQLite — Linux/Android/Testing)
        │
  FastAPI Web Dashboard :8000
```

---

## Features

- ✅ Multi-protocol: Modbus TCP/RTU, OPC UA, OPC DA, MQTT, Serial, REST API
- ✅ Auto-reconnect watchdog per protocol
- ✅ Store & Forward buffer — no data loss when PI offline
- ✅ Data validation — range check + spike detection
- ✅ Audit trail — log semua aksi write manual
- ✅ Real-time web dashboard via WebSocket
- ✅ REST API — GET/POST tag values
- ✅ Mock mode (SQLite) untuk testing tanpa PI Server
- ✅ Windows Service ready via NSSM

---

## Quick Start — Windows

### 1. Install Python 3.11
Download: https://python.org/downloads  
⚠️ Centang **"Add Python to PATH"** saat install

### 2. Download PI Bridge
```
https://github.com/Maliqa/pi-bridge/archive/refs/heads/main.zip
```
Extract ke folder pilihan, misalnya `C:\pi-bridge`

### 3. Install Dependencies
Buka **CMD sebagai Administrator**, jalankan:
```cmd
cd C:\pi-bridge
pip install fastapi uvicorn pymodbus==3.6.6 asyncua pyserial httpx pyyaml watchfiles paho-mqtt websockets
```

### 4. Jalankan Simulator (Testing tanpa hardware)

**CMD 1 — Modbus Simulator:**
```cmd
cd C:\pi-bridge
python scripts\modbus_simulator.py
```

Output:
```
Modbus TCP Simulator
Host: 0.0.0.0:502
Register Map (Holding Registers):
  HR 40001 = Pump Speed (RPM)
  HR 40002 = Motor Temp (degC x10)
  HR 40003 = Discharge Pressure (bar x100)
  HR 40004 = Vibration X (mm/s x100)
  HR 40005 = Flow Rate (m3/h x10)
  HR 40006 = Suction Pressure (bar x100)
Press Ctrl+C to stop
```

**CMD 2 — PI Bridge:**
```cmd
cd C:\pi-bridge
python main.py --config config\tags_simulator.yaml
```

### 5. Buka Dashboard
```
http://localhost:8000
```

---

## Quick Start — Linux / Android (Userland)

```bash
# Setup
apt update && apt install python3 python3-pip -y
cd ~/pi-bridge
python3 -m venv venv
source venv/bin/activate
pip install fastapi uvicorn pymodbus==3.6.6 asyncua pyserial httpx pyyaml watchfiles paho-mqtt websockets

# Terminal 1 — Simulator
python scripts/modbus_simulator.py

# Terminal 2 — Bridge  
python main.py --config config/tags_simulator.yaml
```

> Otomatis berjalan dalam **Mock Mode** (SQLite) karena PI AF SDK tidak tersedia di Linux.

---

## Connect ke Device Asli

Edit `config/tags.yaml` sesuai IP dan register map device:

```yaml
tags:
  - pi_tag: "PLANT.Pump01.Speed"
    protocol: modbus
    host: "192.168.1.10"    # ← IP PLC/DCS
    port: 502
    address: 0              # ← Holding register address
    slave_id: 1
    scale: 1.0
    unit: RPM
    interval: 1.0
```

Lalu jalankan:
```cmd
python main.py --config config\tags.yaml
```

---

## Connect ke PI Server (Windows + AF SDK)

Jika dijalankan di Windows yang sudah terinstall **PI AF SDK**, bridge otomatis menggunakan AF SDK dan menulis data ke **PI Data Archive** asli (bukan SQLite mock).

Pastikan `pi_server` di `config/tags.yaml` sesuai:
```yaml
pi_server: "PISRVCISDEMO"   # ← nama PI server
```

---

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/` | Web dashboard |
| GET | `/health` | Health check |
| GET | `/status` | Engine status |
| GET | `/tags` | Semua tag values |
| GET | `/tags/{pi_tag}` | Nilai satu tag |
| POST | `/tags/write` | Manual write ke PI |
| GET | `/history/{pi_tag}` | Historical data |
| GET | `/audit` | Audit trail |
| WS | `/ws/live` | Realtime WebSocket |

---

## Protocol Support

| Protocol | Library | Platform | Device |
|----------|---------|----------|--------|
| Modbus TCP | pymodbus | Win/Linux | PLC, VFD, Smart Meter |
| OPC UA | asyncua | Win/Linux | Modern DCS |
| OPC DA | openopc | Windows only | Legacy DCS ABB/Honeywell |
| MQTT | paho-mqtt | Win/Linux | IoT Sensor, Edge |
| Serial RS-485 | pyserial | Win/Linux | Legacy Analyzer |
| REST API | httpx | Win/Linux | Modern DCS, Cloud |

---

## Production Deployment (Windows Service)

```cmd
pip install nssm
nssm install PIBridge python main.py
nssm set PIBridge AppDirectory C:\pi-bridge
nssm set PIBridge AppStdout C:\pi-bridge\logs\service.log
nssm start PIBridge
```

PI Bridge akan otomatis start saat Windows boot.

---

## Project Structure

```
pi-bridge/
├── main.py                   Entry point
├── requirements.txt
├── config/
│   ├── tags.yaml             Tag config (edit ini!)
│   └── tags_simulator.yaml   Testing tanpa hardware
├── protocols/
│   ├── modbus_client.py
│   ├── opcua_client.py
│   ├── opcda_client.py
│   ├── mqtt_client.py
│   ├── serial_client.py
│   └── rest_client.py
├── pi/
│   ├── writer.py             PI write (AFSDK/mock)
│   └── reader.py
├── core/
│   ├── engine.py             Polling engine
│   ├── buffer.py             Store & Forward
│   ├── validator.py          Data validation
│   ├── watchdog.py           Auto-reconnect
│   ├── audit.py              Audit trail
│   └── logger.py             Structured logging
├── dashboard/
│   └── app.py                FastAPI + WebSocket
└── scripts/
    └── modbus_simulator.py   Modbus TCP simulator
```

---

## Built By

**Malik Abdul Azis** — IT Engineer @ PT Cistech Alpha Indonesia  
GitHub: [@Maliqa](https://github.com/Maliqa)  
LinkedIn: [malik-abdul-aziz](https://linkedin.com/in/malik-abdul-aziz-153129176/)

---

## License

MIT License — Free to use, modify, and distribute.
