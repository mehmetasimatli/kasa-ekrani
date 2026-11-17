# Onizleme icin bilgisayarin gercek degerlerini arka planda okur.
import ctypes
import math
import os
import subprocess
import sys
import threading
import time
from collections import deque
from datetime import datetime
from pathlib import Path

import psutil

KOK = Path(__file__).resolve().parent.parent
NO_WINDOW = 0x08000000


class CanliVeri:
    def __init__(self):
        self.yazi = {}      # "CPU/PERCENTAGE" -> "42%"
        self.oran = {}      # "CPU/PERCENTAGE" -> 0.42 (cubuk/daire icin)
        self.gecmis = {}    # "CPU/PERCENTAGE" -> deque (cizgi grafik icin)
        self.lhm = None
        self._lhm_zaman = 0
        self._surec = None
        self.durum = "Veriler okunuyor…"
        self._ping_zaman = 0
        threading.Thread(target=self._dongu, daemon=True).start()

    # ---------------------------------------------------------------- okuma
    def _yardimci_baslat(self):
        """Sicaklik/FPS icin ayri surec (sadece yonetici iken). Takilsa/cokse de uygulama etkilenmez."""
        if not ctypes.windll.shell32.IsUserAnAdmin():
            return False
        try:
            self._surec = subprocess.Popen(
                [sys.executable, "-u", str(Path(__file__).with_name("sensor_yardimci.py")), str(os.getpid())],
                cwd=str(KOK), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
                text=True, encoding="utf-8", errors="replace", creationflags=NO_WINDOW)
        except OSError:
            return False
        try:  # sensor okuma arka plan isi: arayuzun onune gecmesin
            psutil.Process(self._surec.pid).nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
        except psutil.Error:
            pass
        threading.Thread(target=self._yardimci_oku, daemon=True).start()
        return True

    def _yardimci_oku(self):
        import json
        for satir in self._surec.stdout:
            if satir.startswith("VERI "):
                try:
                    self.lhm = json.loads(satir[5:])
                    self._lhm_zaman = time.time()
                except ValueError:
                    pass
        self.lhm = None

    def _koy(self, anahtar, yazi, oran=None):
        self.yazi[anahtar] = yazi
        if oran is not None and not math.isnan(oran):
            oran = max(0.0, min(1.0, oran))
            self.oran[anahtar] = oran
            self.gecmis.setdefault(anahtar, deque(maxlen=40)).append(oran)

    @staticmethod
    def _gb(bayt):
        g = bayt / 1024 ** 3
        return f"{g / 1024:.1f}T" if g >= 1000 else f"{g:.1f}G"

    @staticmethod
    def _bayt(n):
        for birim in ("B", "K", "M", "G", "T"):
            if n < 1024 or birim == "T":
                return f"{n:.0f}{birim}" if birim in ("B", "K") else f"{n:.1f}{birim}"
            n /= 1024

    def _nvidia(self):
        try:
            r = subprocess.run(["nvidia-smi", "--query-gpu=utilization.gpu,temperature.gpu,memory.used,"
                                "memory.total,fan.speed,clocks.gr", "--format=csv,noheader,nounits"],
                               capture_output=True, text=True, timeout=3, creationflags=NO_WINDOW)
            p = [float(x) if x.strip().replace(".", "").isdigit() else math.nan
                 for x in r.stdout.splitlines()[0].split(",")]
            return p
        except Exception:
            return None

    def _oku(self):
        cpu = psutil.cpu_percent(interval=None)
        self._koy("CPU/PERCENTAGE", f"{cpu:.0f}%", cpu / 100)
        f = psutil.cpu_freq()
        if f:
            self._koy("CPU/FREQUENCY", f"{f.current / 1000:.2f}GHz", f.current / max(f.max or f.current, 1))

        m = psutil.virtual_memory()
        self._koy("MEMORY/VIRTUAL/PERCENT_TEXT", f"{m.percent:.0f}%", m.percent / 100)
        self._koy("MEMORY/VIRTUAL", f"{m.percent:.0f}%", m.percent / 100)
        self._koy("MEMORY/VIRTUAL/USED", self._gb(m.used))
        self._koy("MEMORY/VIRTUAL/FREE", self._gb(m.available))
        self._koy("MEMORY/VIRTUAL/TOTAL", self._gb(m.total))
        s = psutil.swap_memory()
        self._koy("MEMORY/SWAP", f"{s.percent:.0f}%", s.percent / 100)

        try:
            d = psutil.disk_usage(os.environ.get("SystemDrive", "C:") + "\\")
            self._koy("DISK/USED", self._gb(d.used), d.percent / 100)
            self._koy("DISK/USED/PERCENT_TEXT", f"{d.percent:.0f}%", d.percent / 100)
            self._koy("DISK/FREE", self._gb(d.free))
            self._koy("DISK/TOTAL", self._gb(d.total))
        except OSError:
            pass

        try:
            simdi_t = time.time()
            sayac = psutil.net_io_counters(pernic=True)
            onceki = getattr(self, "_ag_onceki", None)
            for anahtar, nic in (("ETH", "Ethernet"), ("WLO", "Wi-Fi")):
                c = sayac.get(nic)
                if not c:
                    continue
                self._koy(f"NET/{anahtar}/UPLOADED", self._bayt(c.bytes_sent))
                self._koy(f"NET/{anahtar}/DOWNLOADED", self._bayt(c.bytes_recv))
                if onceki and nic in onceki[1]:
                    dt = max(simdi_t - onceki[0], 0.1)
                    yuk = (c.bytes_sent - onceki[1][nic].bytes_sent) / dt
                    ind = (c.bytes_recv - onceki[1][nic].bytes_recv) / dt
                    self._koy(f"NET/{anahtar}/UPLOAD", self._bayt(yuk) + "/s", min(yuk / 12.5e6, 1))
                    self._koy(f"NET/{anahtar}/DOWNLOAD", self._bayt(ind) + "/s", min(ind / 12.5e6, 1))
            self._ag_onceki = (simdi_t, sayac)
        except Exception:
            pass

        simdi = datetime.now()
        self._koy("DATE/HOUR", simdi.strftime("%H:%M"))
        self._koy("DATE/DAY", simdi.strftime("%d.%m.%Y"))
        sure = int(time.time() - psutil.boot_time())
        self._koy("UPTIME/FORMATTED", f"{sure // 86400}d {sure % 86400 // 3600:02d}:{sure % 3600 // 60:02d}")
        self._koy("UPTIME/SECONDS", str(sure))

        gpu_tamam = False
        L = self.lhm if self.lhm and time.time() - self._lhm_zaman < 5 else None
        if L:
            g = L.get("gpu")
            if g and g[0] is not None:
                yuk, bel_y, bel_k, bel_t, sic = g
                gpu_tamam = True
                self._koy("GPU/PERCENTAGE", f"{yuk:.0f}%", yuk / 100)
                if sic is not None:
                    self._koy("GPU/TEMPERATURE", f"{sic:.0f}°C", sic / 100)
                if bel_y is not None:
                    self._koy("GPU/MEMORY_PERCENT", f"{bel_y:.0f}%", bel_y / 100)
                if bel_k is not None and bel_t:
                    self._koy("GPU/MEMORY_USED", f"{bel_k / 1024:.1f}G")
                    self._koy("GPU/MEMORY_TOTAL", f"{bel_t / 1024:.0f}G")
            fps = L.get("fps")
            if fps is not None:
                self._koy("GPU/FPS", str(int(fps)) if fps > 0 else "--", (fps / 240) if fps > 0 else 0)
            if L.get("cpu_sicaklik") is not None:
                t = L["cpu_sicaklik"]
                self._koy("CPU/TEMPERATURE", f"{t:.0f}°C", t / 100)
            if L.get("gpu_fan") is not None:
                self._koy("GPU/FAN_SPEED", f"{L['gpu_fan']:.0f}%", L["gpu_fan"] / 100)
            if L.get("gpu_frekans") is not None:
                self._koy("GPU/FREQUENCY", f"{L['gpu_frekans'] / 1000:.2f}GHz", L["gpu_frekans"] / 3000)
        if not gpu_tamam:
            n = self._nvidia()
            if n and len(n) >= 6:
                yuk, sic, bk, bt, fan, fr = n[:6]
                self._koy("GPU/PERCENTAGE", f"{yuk:.0f}%", yuk / 100)
                self._koy("GPU/TEMPERATURE", f"{sic:.0f}°C", sic / 100)
                self._koy("GPU/MEMORY_PERCENT", f"{bk / bt * 100:.0f}%", bk / bt)
                self._koy("GPU/MEMORY_USED", f"{bk / 1024:.1f}G")
                self._koy("GPU/MEMORY_TOTAL", f"{bt / 1024:.0f}G")
                if not math.isnan(fan):
                    self._koy("GPU/FAN_SPEED", f"{fan:.0f}%", fan / 100)
                self._koy("GPU/FREQUENCY", f"{fr / 1000:.2f}GHz", fr / 3000)
        if not self.lhm:
            self.yazi.setdefault("CPU/TEMPERATURE", "--°C")
            self.yazi.setdefault("GPU/FPS", "--")

        if time.time() - self._ping_zaman > 5:
            self._ping_zaman = time.time()
            threading.Thread(target=self._ping, daemon=True).start()

    def _ping(self):
        try:
            r = subprocess.run(["ping", "-n", "1", "-w", "1500", "8.8.8.8"], capture_output=True, text=True,
                               timeout=4, creationflags=NO_WINDOW)
            import re
            m = re.search(r"[=<](\d+)\s*ms", r.stdout)
            self._koy("PING", f"{m.group(1)}ms" if m else "--", int(m.group(1)) / 200 if m else 0)
        except Exception:
            self._koy("PING", "--")

    def _dongu(self):
        yardimci = self._yardimci_baslat()
        self.durum = ("Canlı veri: tüm sensörler" if yardimci
                      else "Canlı veri: sıcaklık/FPS için uygulamayı yönetici olarak aç")
        psutil.cpu_percent(interval=None)
        while True:
            try:
                self._oku()
            except Exception:
                pass
            time.sleep(1)

    # ---------------------------------------------------------------- erisim
    @staticmethod
    def anahtar(yol):
        """('STATS','CPU','PERCENTAGE','TEXT') -> 'CPU/PERCENTAGE'"""
        parca = list(yol[1:])
        if parca and parca[-1] in ("TEXT", "GRAPH", "RADIAL", "LINE_GRAPH"):
            parca = parca[:-1]
        return "/".join(parca)

    def deger(self, yol):
        k = self.anahtar(yol)
        oran_k = k
        if k.endswith("/PERCENT_TEXT"):
            oran_k = k[: -len("/PERCENT_TEXT")]
        return self.yazi.get(k), self.oran.get(oran_k, self.oran.get(k)), self.gecmis.get(oran_k, self.gecmis.get(k))
