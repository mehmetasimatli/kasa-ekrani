# Ayri bir surecte calisir: LibreHardwareMonitor ile sicaklik/FPS okur, her saniye JSON satiri basar.
# Uygulama kapaninca kendisi de kapanir. Cokse bile ana uygulamayi etkilemez.
import json
import math
import os
import sys
import time
from pathlib import Path

import psutil

KOK = Path(__file__).resolve().parent.parent
os.chdir(KOK)
sys.path.insert(0, str(KOK))
ebeveyn = int(sys.argv[1]) if len(sys.argv) > 1 else os.getppid()

import library.sensors.sensors_librehardwaremonitor as lhm  # noqa: E402


def guvenli(f):
    try:
        v = f()
        return None if v is None or (isinstance(v, float) and math.isnan(v)) else v
    except Exception:
        return None


while psutil.pid_exists(ebeveyn):
    gpu = guvenli(lhm.Gpu.stats)
    veri = {
        "cpu_sicaklik": guvenli(lhm.Cpu.temperature),
        "gpu": [None if (isinstance(x, float) and math.isnan(x)) else x for x in gpu] if gpu else None,
        "fps": guvenli(lhm.Gpu.fps),
        "gpu_fan": guvenli(lhm.Gpu.fan_percent),
        "gpu_frekans": guvenli(lhm.Gpu.frequency),
    }
    try:
        print("VERI " + json.dumps(veri), flush=True)
    except OSError:
        break
    time.sleep(1)
