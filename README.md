# PI Bridge — Universal Industrial Protocol Gateway

> Python-based multi-protocol industrial data gateway to OSIsoft PI System.  
> Supports Modbus TCP, OPC UA, OPC DA, MQTT, Serial RS-485, REST API.

---

## Architecture

```
Field Devices (PLC / DCS / Sensor)
        │
   Protocol Layer
   Modbus │ OPC UA │ OPC DA │ MQTT │ Serial │ REST
        │
  [PI Bridge — Python]
   Engine + Buffer + Validator + Watchdog
        │
  PI Data Archive (Windows/AF SDK)
  OR Mock Archive (SQLite — Linux/Android)
        │
  FastAPI Dashboard :8000
```

---

## Quick Start

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Edit tag config

```bash
nano config/tags.yaml
# atau untuk testing simulator:
# nano config/tags_simulator.yaml
```

### 3. Run (with simulator — no hardware needed)

```bash
# Terminal 1: start Modbus simulator
python scripts/modbus_simulator.py

# Terminal 2: start bridge
python main.py
```

### 4. Open dashboard

```
http://localhost:8000
```

---

## Running on Android (Userland)

```bash
# Setup environment
apt update && apt install python3 python3-pip git -y
pip3 install -r requirements.txt

# Run simulator + bridge
python3 scripts/modbus_simulator.py &
python3 main.py
```

> On Android/Linux: automatically runs in **Mock Mode** (SQLite instead of PI Archive).  
> All data visible in dashboard. Deploy to Windows + PI Server for production.

---

## Tag Configuration (`config/tags.yaml`)

Each tag entry:

```yaml
- pi_tag: "PLANT_DEMO.Pump01.Speed"   # PI tag name
  protocol: modbus                     # modbus|opcua|opcda|mqtt|serial|rest
  host: "192.168.1.10"                 # device IP
  port: 502                            # device port
  address: 0                           # register address
  slave_id: 1                          # Modbus slave ID
  scale: 1.0                           # raw * scale = engineering value
  unit: RPM                            # engineering unit
  interval: 1.0                        # polling interval (seconds)
  range_lo: 0                          # validation: min value
  range_hi: 3600                       # validation: max value
  max_rate_of_change: 500              # validation: spike detection
  description: "Pump 01 Speed"
```

---

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/` | Web dashboard |
| GET | `/health` | Health check |
| GET | `/status` | Engine + connection status |
| GET | `/tags` | All tag values (snapshot) |
| GET | `/tags/{pi_tag}` | Single tag value |
| POST | `/tags/write` | Manual write to PI |
| GET | `/history/{pi_tag}` | Historical data (mock mode) |
| GET | `/audit` | Audit trail |
| WS | `/ws/live` | Realtime WebSocket stream |

---

## Protocol Support

| Protocol | Library | Platform | Device Examples |
|----------|---------|----------|-----------------|
| Modbus TCP | pymodbus | Win/Linux | PLC, VFD, Smart Meter |
| Modbus RTU | pymodbus | Win/Linux | Serial RS-485 devices |
| OPC UA | asyncua | Win/Linux | Modern DCS (Honeywell, ABB) |
| OPC DA | openopc | **Windows only** | Legacy DCS ABB 800xA |
| MQTT | paho-mqtt | Win/Linux | IoT sensors, Edge devices |
| Serial | pyserial | Win/Linux | Legacy analyzer, RS-485 |
| REST API | httpx | Win/Linux | Modern DCS, cloud sensors |

---

## Production Deployment (Windows + PI Server)

```batch
# Install as Windows Service
pip install nssm
nssm install PIBridge python main.py
nssm set PIBridge AppDirectory C:\pi-bridge
nssm start PIBridge
```

---

## Project Structure

```
pi-bridge/
├── main.py                   Entry point
├── requirements.txt
├── config/
│   ├── tags.yaml             Tag configuration (edit this!)
│   └── tags_simulator.yaml   Testing without hardware
├── protocols/
│   ├── base.py               Abstract base class
│   ├── modbus_client.py      Modbus TCP
│   ├── opcua_client.py       OPC UA
│   ├── opcda_client.py       OPC DA (Windows)
│   ├── mqtt_client.py        MQTT
│   ├── serial_client.py      Serial RS-485
│   └── rest_client.py        REST API
├── pi/
│   ├── writer.py             PI write (AFSDK or mock)
│   └── reader.py             PI read
├── core/
│   ├── engine.py             Polling engine
│   ├── buffer.py             Store & Forward
│   ├── validator.py          Data validation
│   ├── watchdog.py           Auto-reconnect
│   ├── audit.py              Audit trail
│   └── logger.py             Structured logging
├── dashboard/
│   └── app.py                FastAPI + WebSocket
├── scripts/
│   └── modbus_simulator.py   Testing simulator
└── logs/
    ├── bridge.log
    └── audit.db
```

---

## License

MIT — built by Malik Abdul Azis / PT Cistech Alpha Indonesia
