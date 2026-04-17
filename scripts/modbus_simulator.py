"""
scripts/modbus_simulator.py
Jalankan Modbus TCP slave simulator untuk testing tanpa hardware PLC.
Simulate: Pump Speed, Temp, Vibration, Pressure, Flow

Run: python scripts/modbus_simulator.py
"""

import time
import math
import random
import threading
from pymodbus.server import StartTcpServer
from pymodbus.datastore import (
    ModbusSlaveContext,
    ModbusServerContext,
    ModbusSequentialDataBlock,
)

# ── Simulated process values ──────────────────────────────
# Register map (0-based holding registers):
# 0  = Pump Speed (RPM x1)       range: 0-3000
# 1  = Motor Temp (degC x10)     range: 200-1200 (20.0-120.0)
# 2  = Discharge Press (bar x100) range: 0-1000 (0-10.0)
# 3  = Vibration X (mm/s x100)   range: 0-2500 (0-25.0)
# 4  = Flow Rate (m3/h x10)      range: 0-5000 (0-500.0)
# 5  = Suction Press (bar x100)  range: 0-500 (0-5.0)

store = ModbusSlaveContext(
    hr=ModbusSequentialDataBlock(0, [1500, 700, 421, 342, 3125, 201])
)
context = ModbusServerContext(slaves=store, single=True)

RUNNING = True
t_start = time.time()


def update_registers():
    """Update register values dengan simulasi sinyal proses."""
    while RUNNING:
        t = time.time() - t_start

        # Pump speed: sinusoidal drift
        speed = int(1500 + 200 * math.sin(t / 30))

        # Motor temp: slow ramp + noise
        temp = int((70 + 5 * math.sin(t / 60) + random.uniform(-1, 1)) * 10)

        # Discharge pressure: correlated dengan speed
        press = int((4.0 + (speed / 1500) * 1.5 + random.uniform(-0.05, 0.05)) * 100)

        # Vibration: mostly low, occasional spike
        vib_base = 3.5 + random.uniform(-0.5, 0.5)
        if random.random() < 0.02:  # 2% chance spike
            vib_base = random.uniform(12, 20)
        vib = int(vib_base * 100)

        # Flow: correlated dengan speed
        flow = int((300 + (speed / 1500) * 100 + random.uniform(-5, 5)) * 10)

        # Suction pressure
        suct = int((2.0 + random.uniform(-0.1, 0.1)) * 100)

        values = [speed, temp, press, vib, flow, suct]
        store.setValues(3, 0, values)  # FC=3, start=0

        time.sleep(1.0)


def main():
    print("=" * 50)
    print("Modbus TCP Simulator")
    print("Host: 0.0.0.0:502")
    print("Register Map (Holding Registers):")
    print("  HR 40001 = Pump Speed (RPM)")
    print("  HR 40002 = Motor Temp (degC x10)")
    print("  HR 40003 = Discharge Pressure (bar x100)")
    print("  HR 40004 = Vibration X (mm/s x100)")
    print("  HR 40005 = Flow Rate (m3/h x10)")
    print("  HR 40006 = Suction Pressure (bar x100)")
    print("=" * 50)
    print("Press Ctrl+C to stop")

    # Start update thread
    t = threading.Thread(target=update_registers, daemon=True)
    t.start()

    # Start Modbus server (blocking)
    StartTcpServer(context=context, address=("0.0.0.0", 502))


if __name__ == "__main__":
    main()
