# Kasa Ekrani - 3.5" kasa ici ekran icin kontrol paneli
import copy
import ctypes
import re
import subprocess
import sys
import time
import tkinter as tk
from pathlib import Path
from tkinter import colorchooser, filedialog, messagebox

import customtkinter as ctk
import psutil
import yaml
from PIL import Image, ImageOps, ImageTk

sys.path.insert(0, str(Path(__file__).resolve().parent))
import onizleme as oz  # noqa: E402
from canli import CanliVeri  # noqa: E402
from sablonlar import SablonSekmesi  # noqa: E402

KOK = Path(__file__).resolve().parent.parent
CONFIG = KOK / "config.yaml"
TEMALAR = KOK / "res" / "themes"
ORNEK_TEMA = TEMALAR / "theme_example.yaml"
PYW = KOK / "venv" / "Scripts" / "pythonw.exe"
MAIN = KOK / "main.py"
GOREV = "KasaEkrani"
TEMA_ADI = {"Yatay": "Benim-Yatay", "Dikey": "Benim-Dikey"}
NO_WINDOW = 0x08000000
VURGU = ["155, 89, 255", "0, 210, 255", "60, 230, 140", "255, 70, 140"]
MOR = "#7c4dff"

YAZI_TIPLERI = {
    "Roboto Kalın": "roboto/Roboto-Black.ttf",
    "Roboto Yarı Kalın": "roboto/Roboto-Bold.ttf",
    "Roboto": "roboto/Roboto-Medium.ttf",
    "Roboto İnce": "roboto/Roboto-Light.ttf",
    "Mono Kalın": "jetbrains-mono/JetBrainsMono-Bold.ttf",
    "Mono": "roboto-mono/RobotoMono-Regular.ttf",
    "Mono İnce": "jetbrains-mono/JetBrainsMono-Light.ttf",
    "GeForce": "geforce/GeForce-Bold.ttf",
    "GeForce İnce": "geforce/GeForce-Light.ttf",
    "Dijital Saat": "digital/DIGITAL-7.TTF",
    "Race Space": "racespace/RACESPACEREGULAR-Extended.otf",
    "Race Space Çizgili": "racespace/RACESPACESTRIPE-Extended.otf",
    "Generale Mono": "generale-mono/GeneraleMonoA.ttf",
}

SOZLUK = {
    "CPU": "CPU", "GPU": "GPU", "MEMORY": "RAM", "DISK": "Disk", "PING": "Ping", "DATE": "",
    "UPTIME": "Açık kalma süresi", "PERCENTAGE": "kullanım", "TEMPERATURE": "sıcaklık", "FREQUENCY": "frekans",
    "FAN_SPEED": "fan", "MEMORY_PERCENT": "bellek %", "MEMORY_USED": "bellek kullanılan",
    "MEMORY_TOTAL": "bellek toplam", "FPS": "FPS", "VIRTUAL": "", "SWAP": "sanal bellek", "USED": "kullanılan",
    "FREE": "boş", "TOTAL": "toplam", "PERCENT_TEXT": "%", "HOUR": "Saat", "DAY": "Tarih", "TEXT": "",
    "NET": "Ağ", "ETH": "Ethernet", "WLO": "Wi-Fi", "UPLOAD": "yükleme hızı", "DOWNLOAD": "indirme hızı", "UPLOADED": "toplam yüklenen", "DOWNLOADED": "toplam indirilen", "GRAPH": "· çubuk", "FORMATTED": "", "SECONDS": "(saniye)", "RADIAL": "· daire", "LINE_GRAPH": "· çizgi grafik",
}
KATALOG_DISI = {"WEATHER", "CUSTOM", "LOAD"}
SABIT_ISIM = {"KANAL_ADI": "Kanal adı", "SLOGAN": "Slogan", "FOTO": "Fotoğraf"}

# hizli C yaml (libyaml) varsa onu kullan: 10 kat hizli
YUKLE = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
YAZ = getattr(yaml, "CSafeDumper", yaml.SafeDumper)

BASLIK = ("# Bu dosya 'Kasa Ekrani' uygulamasi tarafindan yonetilir.\n"
          "# Elle de duzenleyebilirsin, ama uygulamada Kaydet'e basinca uzerine yazilir.\n")


# ================================================================ yardimcilar
def yonetici_mi():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def config_oku(anahtar):
    m = re.search(rf"(?m)^  {anahtar}: *(.*?)\s*$", CONFIG.read_text(encoding="utf-8"))
    return m.group(1).strip('"') if m else None


def config_yaz(degerler):
    metin = CONFIG.read_text(encoding="utf-8")
    for k, v in degerler.items():
        metin = re.sub(rf"(?m)^  {k}: .*$", f"  {k}: {v}", metin, count=1)
    CONFIG.write_text(metin, encoding="utf-8")


def tema_oku(ad):
    return yaml.load((TEMALAR / ad / "theme.yaml").read_text(encoding="utf-8"), Loader=YUKLE)


def tema_yaz(ad, veri):
    metin = BASLIK + yaml.dump(veri, Dumper=YAZ, sort_keys=False, allow_unicode=True, width=200)
    (TEMALAR / ad / "theme.yaml").write_text(metin, encoding="utf-8")


def hex_to_rgb(h):
    h = h.lstrip("#")
    return f"{int(h[0:2], 16)}, {int(h[2:4], 16)}, {int(h[4:6], 16)}"


def rgb_to_hex(s):
    r, g, b = oz.renk(s)
    return f"#{r:02x}{g:02x}{b:02x}"


def ekran_surecleri():
    """Ekran programini (main.py) calistiran surecler. Once isimle suzer: tum sureclerin
    komut satirini okumak yonetici iken cok yavas."""
    hedef = str(MAIN).lower()
    bulunan = []
    for p in psutil.process_iter(["name"]):
        if (p.info["name"] or "").lower() not in ("pythonw.exe", "python.exe"):
            continue
        try:
            if any(c.lower() == hedef for c in p.cmdline()):
                bulunan.append(p)
        except (psutil.Error, TypeError):
            pass
    return bulunan


def calistir(*komut):
    return subprocess.run(komut, capture_output=True, text=True, creationflags=NO_WINDOW)


def resim_ac(baslik):
    yol = filedialog.askopenfilename(title=baslik,
                                     filetypes=[("Resimler", "*.png *.jpg *.jpeg *.webp *.bmp *.gif")])
    if not yol:
        return None
    try:
        return ImageOps.exif_transpose(Image.open(yol)).convert("RGBA")
    except OSError:
        messagebox.showerror("Kasa Ekranı", "Bu dosya açılamadı.")
        return None


def gocur(ad, tema):
    """Eski surum temalari yeni ozelliklere uyarlar (kullanicinin ayarlarini koruyarak)."""
    a = oz.ayarlar(tema)
    if not a.get("GOCTU"):
        a["GOCTU"] = True
        if tema["display"]["DISPLAY_ORIENTATION"] == "portrait":
            kartlar, a["UST_YUKSEKLIK"] = [(8, 146, 148, 160), (164, 146, 148, 160),
                                           (8, 314, 148, 160), (164, 314, 148, 160)], 96
        else:
            kartlar, a["UST_YUKSEKLIK"] = [(8, 84, 228, 112), (244, 84, 228, 112),
                                           (8, 202, 228, 112), (244, 202, 228, 112)], 74
        a["KARTLAR"] = [{"X": x, "Y": y, "WIDTH": w, "HEIGHT": h, "RENK": VURGU[i], "SERIT": True}
                        for i, (x, y, w, h) in enumerate(kartlar)]
    tema.setdefault("GIZLI", {}).setdefault("static_text", {})
    tema["GIZLI"].setdefault("static_images", {})
    # bos yazilar ekran programini cokertir (yuksekligi 0 olan resim): gizle
    for k in list((tema.get("static_text") or {})):
        if not str(tema["static_text"][k].get("TEXT", "")).strip():
            tema["GIZLI"]["static_text"][k] = tema["static_text"].pop(k)
    return tema


# ================================================================ uygulama
class Uygulama(SablonSekmesi, ctk.CTk):
    def __init__(self, canli=True):
        super().__init__()
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")
        self.title("Kasa Ekranı")
        self.geometry("1220x740")
        self.minsize(1040, 640)
        ikon = Path(__file__).with_name("ikon.ico")
        if ikon.exists():
            self.iconbitmap(str(ikon))

        self.veri = {ad: gocur(ad, tema_oku(ad)) for ad in TEMA_ADI.values()}
        self.ornek = yaml.load(ORNEK_TEMA.read_text(encoding="utf-8"), Loader=YUKLE)
        self.yon = "Dikey" if config_oku("THEME") == "Benim-Dikey" else "Yatay"
        self.secili = None
        self.gecmis = []
        self._son_nokta = 0
        self._arka_anahtar = None
        self._arka = None
        self._kutular = {}
        self._surukle = None
        self._kaydedilmedi = False
        self.canli = CanliVeri() if canli else None

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self._sol_panel()
        self._sag_panel()
        self.hepsini_yenile()
        self.durum_kontrol()
        self._canli_dongu()

        for tus, (dx, dy) in {"Left": (-1, 0), "Right": (1, 0), "Up": (0, -1), "Down": (0, 1)}.items():
            self.bind_all(f"<KeyPress-{tus}>", lambda e, dx=dx, dy=dy: self.ok_tusu(e, dx, dy))
        self.bind_all("<Control-z>", lambda e: self.geri_al())
        self.bind_all("<Control-s>", lambda e: self.kaydet())
        self.protocol("WM_DELETE_WINDOW", self.kapat)

        if not yonetici_mi():
            self.bilgi("Yönetici olarak açılmadı: sıcaklık ve FPS görünmeyebilir.", "orange")

    # ------------------------------------------------------------ yardimci
    @property
    def tema_ad(self):
        return TEMA_ADI[self.yon]

    @property
    def tema(self):
        return self.veri[self.tema_ad]

    @property
    def klasor(self):
        return TEMALAR / self.tema_ad

    def ekran(self):
        return oz.ekran_boyutu(self.tema)

    def bilgi(self, metin, renk="gray70"):
        self.mesaj.configure(text=metin, text_color=renk)

    def nokta(self, zorla=False):
        """Geri alma icin anlik kopya (art arda gelen degisiklikleri birlestirir)."""
        simdi = time.time()
        if zorla or simdi - self._son_nokta > 0.8:
            self.gecmis.append(copy.deepcopy(self.veri))
            self.gecmis = self.gecmis[-60:]
        self._son_nokta = simdi
        self._kaydedilmedi = True

    def geri_al(self):
        if not self.gecmis:
            self.bilgi("Geri alınacak bir şey yok.")
            return
        self.veri = self.gecmis.pop()
        self._son_nokta = 0
        self.secili = None
        self.hepsini_yenile()
        self.bilgi("Geri alındı.")

    def isim(self, yol):
        if yol[0] == "KASA_EKRANI":
            return f"Kart {yol[2] + 1}"
        k = yol[-1]
        if yol[0] == "static_images":
            return SABIT_ISIM.get(k) or "Resim " + k.split("_")[-1]
        if yol[0] == "static_text":
            if k in SABIT_ISIM:
                return SABIT_ISIM[k]
            metin = str(oz.dugum(self.tema, yol).get("TEXT", ""))[:20]
            return f"“{metin}” yazısı"
        return " ".join(w for w in (SOZLUK.get(p, p) for p in yol[1:]) if w).strip()

    def _renk_boya(self, btn, rgb):
        hx = rgb_to_hex(rgb)
        r, g, b = oz.renk(rgb)
        btn.configure(fg_color=hx, hover_color=hx, text_color="black" if (r + g + b) > 380 else "white")

    def _baslik(self, ust, metin, ust_bosluk=14):
        ctk.CTkLabel(ust, text=metin, font=ctk.CTkFont(size=14, weight="bold"), anchor="w").pack(
            fill="x", pady=(ust_bosluk, 4))

    def _not(self, ust, metin):
        ctk.CTkLabel(ust, text=metin, text_color="gray60", anchor="w", justify="left",
                     font=ctk.CTkFont(size=11), wraplength=380).pack(fill="x", pady=(2, 0))

    # ------------------------------------------------------------ arayuz: sol
    def _sol_panel(self):
        self.sekmeler = ctk.CTkTabview(self, width=440, command=self.sekme_degisti)
        self.sekmeler.grid(row=0, column=0, sticky="nsew", padx=(14, 7), pady=14)
        for s in ("Düzenle", "Şablonlar", "Hızlı ayar", "Arka plan", "Ekran"):
            self.sekmeler.add(s)
        self._sekme_duzenle(self.sekmeler.tab("Düzenle"))
        self._sekme_sablon(self.sekmeler.tab("Şablonlar"))
        self._sekme_hizli(self.sekmeler.tab("Hızlı ayar"))
        self._sekme_arka(self.sekmeler.tab("Arka plan"))
        self._sekme_ekran(self.sekmeler.tab("Ekran"))
        self.sekmeler.set("Düzenle")

    def sekme_degisti(self):
        if self.sekmeler.get() == "Şablonlar":
            self.galeri_kur()
        else:
            self.sablon_bitir()

    def _sekme_duzenle(self, t):
        satir = ctk.CTkFrame(t, fg_color="transparent")
        satir.pack(fill="x", pady=(6, 0))
        ctk.CTkButton(satir, text="+ Yazı", width=90, command=self.yazi_ekle).pack(side="left", padx=(0, 6))
        ctk.CTkButton(satir, text="+ Resim", width=90, command=self.resim_ekle).pack(side="left", padx=(0, 6))
        ctk.CTkButton(satir, text="↶ Geri al", width=90, fg_color="gray30", hover_color="gray25",
                      command=self.geri_al).pack(side="right")

        self._baslik(t, "Gösterge ekle (CPU, GPU, RAM, disk…)", 10)
        satir = ctk.CTkFrame(t, fg_color="transparent")
        satir.pack(fill="x")
        self.katalog_menu = ctk.CTkOptionMenu(satir, values=["…"], dynamic_resizing=False)
        self.katalog_menu.pack(side="left", fill="x", expand=True)
        ctk.CTkButton(satir, text="Ekle", width=70, command=self.katalog_ekle).pack(side="left", padx=(6, 0))

        self._baslik(t, "Seçili öğe", 10)
        self.oge_menu = ctk.CTkOptionMenu(t, values=["…"], command=self.oge_menuden_sec, dynamic_resizing=False)
        self.oge_menu.pack(fill="x")
        self.editor = ctk.CTkScrollableFrame(t, fg_color="transparent")
        self.editor.pack(fill="both", expand=True, pady=(6, 0))

    def _sekme_hizli(self, t):
        self._not(t, "Buradaki ayarlar hem yatay hem dikey temaya uygulanır.")
        self._baslik(t, "Fotoğraf / logo")
        satir = ctk.CTkFrame(t, fg_color="transparent")
        satir.pack(fill="x")
        self.foto_kucuk = ctk.CTkLabel(satir, text="", width=64, height=64)
        self.foto_kucuk.pack(side="left")
        ctk.CTkButton(satir, text="Fotoğraf seç…", command=self.foto_sec).pack(side="left", padx=12)
        self._baslik(t, "Kanal adı")
        self.kanal = ctk.CTkEntry(t)
        self.kanal.pack(fill="x")
        self.kanal.bind("<KeyRelease>", lambda e: self.hizli_yazi("KANAL_ADI", self.kanal.get()))
        self._baslik(t, "Slogan (boş bırakırsan gizlenir)")
        self.slogan = ctk.CTkEntry(t)
        self.slogan.pack(fill="x")
        self.slogan.bind("<KeyRelease>", lambda e: self.hizli_yazi("SLOGAN", self.slogan.get()))
        self._baslik(t, "Yön değiştirirken")
        ctk.CTkButton(t, text="Bu yöndeki tasarımı diğer yöne kopyala", fg_color="gray30", hover_color="gray25",
                      command=self.diger_yone_kopyala).pack(fill="x")
        self._not(t, "Dikkat: diğer yöndeki tasarımın yerine geçer (Geri al ile dönebilirsin). "
                     "Ekran boyutları farklı olduğu için öğeler sığmazsa kenara çekilir.")

    def _sekme_arka(self, t):
        self._baslik(t, "Stil", 6)
        self.stil = ctk.CTkSegmentedButton(t, values=["Kartlı", "Düz renk", "Resim", "Şablon"], command=self.stil_degisti)
        self.stil.pack(fill="x")
        self._baslik(t, "Renkler")
        izgara = ctk.CTkFrame(t, fg_color="transparent")
        izgara.pack(fill="x")
        self.arka_renk_btn = {}
        for i, (k, etiket) in enumerate((("ZEMIN", "Zemin"), ("KART", "Kart"), ("KENAR", "Kart kenarı"),
                                         ("UST_RENK", "Üst şerit"))):
            b = ctk.CTkButton(izgara, text=etiket, width=180, command=lambda k=k: self.arka_renk(k))
            b.grid(row=i // 2, column=i % 2, padx=(0, 8), pady=4, sticky="ew")
            self.arka_renk_btn[k] = b
        self._baslik(t, "Üst şerit yüksekliği")
        self.ust_h = ctk.CTkSlider(t, from_=0, to=200, number_of_steps=200,
                                   command=lambda v: self.arka_ayar("UST_YUKSEKLIK", int(v)))
        self.ust_h.pack(fill="x")
        self._baslik(t, "Arka plan resmi")
        satir = ctk.CTkFrame(t, fg_color="transparent")
        satir.pack(fill="x")
        ctk.CTkButton(satir, text="Resim seç…", command=self.arka_resim_sec).pack(side="left")
        self.kart_resimde = ctk.CTkSwitch(satir, text="Resmin üstünde kartlar",
                                          command=lambda: self.arka_ayar("KARTLAR_RESIMDE",
                                                                         bool(self.kart_resimde.get())))
        self.kart_resimde.pack(side="left", padx=12)
        ctk.CTkLabel(t, text="Karartma (yazılar okunsun diye)", anchor="w").pack(fill="x", pady=(8, 0))
        self.karartma = ctk.CTkSlider(t, from_=0, to=90, number_of_steps=90,
                                      command=lambda v: self.arka_ayar("KARARTMA", int(v)))
        self.karartma.pack(fill="x")
        self._baslik(t, "Kartlar")
        ctk.CTkButton(t, text="+ Kart ekle", command=self.kart_ekle).pack(fill="x")
        self._not(t, "Kartı önizlemede sürüklediğinde içindeki yazılar ve çubuklar da onunla birlikte taşınır. "
                     "Renk ve boyut için karta tıkla.")

    def _sekme_ekran(self, t):
        self._baslik(t, "Ekran durumu", 6)
        satir = ctk.CTkFrame(t, fg_color="transparent")
        satir.pack(fill="x")
        self.durum_yazi = ctk.CTkLabel(satir, text="…", font=ctk.CTkFont(size=15, weight="bold"))
        self.durum_yazi.pack(side="left")
        self.baslat_btn = ctk.CTkButton(satir, text="Başlat", width=110, command=self.baslat_durdur)
        self.baslat_btn.pack(side="right")
        self._baslik(t, "Yön")
        self.yon_secim = ctk.CTkSegmentedButton(t, values=["Yatay", "Dikey"], command=self.yon_degisti)
        self.yon_secim.set(self.yon)
        self.yon_secim.pack(fill="x")
        self.ters = ctk.CTkSwitch(t, text="Ekranda görüntü baş aşağıysa çevir")
        if str(config_oku("DISPLAY_REVERSE")).lower() == "true":
            self.ters.select()
        self.ters.pack(anchor="w", pady=(8, 0))
        self._baslik(t, "Parlaklık")
        satir = ctk.CTkFrame(t, fg_color="transparent")
        satir.pack(fill="x")
        self.parlaklik = ctk.CTkSlider(satir, from_=5, to=100, number_of_steps=19,
                                       command=lambda v: self.parlaklik_yazi.configure(text=f"%{int(v)}"))
        self.parlaklik.set(int(config_oku("BRIGHTNESS") or 40))
        self.parlaklik.pack(side="left", fill="x", expand=True)
        self.parlaklik_yazi = ctk.CTkLabel(satir, text=f"%{int(self.parlaklik.get())}", width=48)
        self.parlaklik_yazi.pack(side="right")
        self._not(t, "Bu ekran yüksek parlaklıkta ısınabilir, %50 civarı idealdir.")
        self._baslik(t, "Otomatik başlatma")
        self.oto = ctk.CTkSwitch(t, text="Windows açılınca ekranı arka planda başlat", command=self.oto_degisti)
        if calistir("schtasks", "/query", "/tn", GOREV).returncode == 0:
            self.oto.select()
        self.oto.pack(anchor="w")
        self._not(t, "Bu açıkken hiçbir programı açık tutman gerekmez. Eski UsbMonitor'ü "
                     "Görev Zamanlayıcı'dan devre dışı bırakmayı unutma.")

    # ------------------------------------------------------------ arayuz: sag
    def _sag_panel(self):
        sag = ctk.CTkFrame(self)
        sag.grid(row=0, column=1, sticky="nsew", padx=(7, 14), pady=14)
        sag.grid_columnconfigure(0, weight=1)
        sag.grid_rowconfigure(1, weight=1)
        ust = ctk.CTkFrame(sag, fg_color="transparent")
        ust.grid(row=0, column=0, sticky="ew", padx=14, pady=(10, 0))
        ctk.CTkLabel(ust, text="Önizleme", font=ctk.CTkFont(size=16, weight="bold")).pack(side="left")
        self.canli_yazi = ctk.CTkLabel(ust, text="", text_color="gray60", font=ctk.CTkFont(size=11))
        self.canli_yazi.pack(side="right")
        self.tuval = tk.Canvas(sag, bg="#202020", highlightthickness=0, cursor="hand2")
        self.tuval.grid(row=1, column=0, sticky="nsew", padx=10, pady=8)
        self.tuval.bind("<Configure>", lambda e: self.onizle())
        self.tuval.bind("<ButtonPress-1>", self.fare_bas)
        self.tuval.bind("<B1-Motion>", self.fare_surukle)
        self.tuval.bind("<ButtonRelease-1>", self.fare_birak)
        ctk.CTkLabel(sag, text="İpucu: öğeye tıkla ve sürükle · ok tuşları 1 px, Shift + ok 10 px · "
                               "Ctrl+Z geri al · Ctrl+S kaydet",
                     text_color="gray60", font=ctk.CTkFont(size=11)).grid(row=2, column=0)
        self.mesaj = ctk.CTkLabel(sag, text="", text_color="gray70")
        self.mesaj.grid(row=3, column=0, pady=(2, 0))
        ctk.CTkButton(sag, text="Kaydet ve ekrana gönder", height=44, font=ctk.CTkFont(size=15, weight="bold"),
                      fg_color=MOR, hover_color="#5e35b1", command=self.kaydet).grid(
            row=4, column=0, sticky="ew", padx=16, pady=(6, 14))

    # ------------------------------------------------------------ yenileme
    def hepsini_yenile(self):
        if self.secili and not self._var_mi(self.secili):
            self.secili = None
        self.katalog_yenile()
        self.oge_menu_yenile()
        self.editor_kur()
        self.hizli_yenile()
        self.arka_formu_yenile()
        self.onizle()

    def _var_mi(self, yol):
        try:
            oz.dugum(self.tema, yol)
            return yol in oz.ogeler(self.tema)
        except (KeyError, IndexError, TypeError):
            return False

    def onizle(self):
        """Onizleme istegi: art arda gelen istekler tek cizimde birlestirilir (surukleme/kaydirici akici olsun)."""
        if not getattr(self, "_onizle_bekliyor", False):
            self._onizle_bekliyor = True
            self.after_idle(self._onizle_ciz)

    def _onizle_ciz(self):
        self._onizle_bekliyor = False
        cw, ch = self.tuval.winfo_width(), self.tuval.winfo_height()
        if cw < 20 or ch < 20:
            return
        sablon = getattr(self, "sablon", None)
        tema, klasor = (sablon["tema"], sablon["klasor"]) if sablon else (self.tema, self.klasor)
        a = oz.ayarlar(tema)
        resim = klasor / a["RESIM"] if a.get("RESIM") else None
        anahtar = (str(klasor), repr(a), resim.stat().st_mtime if resim and resim.exists() else 0)
        if anahtar != self._arka_anahtar:
            self._arka = oz.arka_plan_uret(tema, klasor)
            self._arka_anahtar = anahtar
        try:
            img, kutular = oz.ciz(tema, klasor, arka=self._arka, canli=self.canli)
            if not sablon:
                self._kutular = kutular
        except Exception as e:
            self.bilgi(f"Önizleme hatası: {e}", "orange")
            return
        W, H = img.size
        s = min((cw - 16) / W, (ch - 16) / H, 3.0)
        self._olcek = s
        gw, gh = max(1, int(W * s)), max(1, int(H * s))
        self._ofset = ((cw - gw) // 2, (ch - gh) // 2)
        filtre = Image.BILINEAR
        self._tk_img = ImageTk.PhotoImage(img.resize((gw, gh), filtre))
        self.tuval.delete("all")
        ox, oy = self._ofset
        self.tuval.create_rectangle(ox - 2, oy - 2, ox + gw + 1, oy + gh + 1, outline="#444", width=2)
        self.tuval.create_image(ox, oy, image=self._tk_img, anchor="nw")
        if sablon:
            self.tuval.create_text(ox + gw // 2, oy + gh + 4, anchor="n", fill="#ffd54f",
                                   text=f"Şablon önizlemesi: {sablon['ad']}  (henüz uygulanmadı)",
                                   font=("Segoe UI", 10, "bold"))
        elif self.secili in self._kutular:
            x1, y1, x2, y2 = self._kutular[self.secili]
            self.tuval.create_rectangle(ox + x1 * s - 2, oy + y1 * s - 2, ox + x2 * s + 2, oy + y2 * s + 2,
                                        outline="#ffd54f", width=2, dash=(5, 3))

    def _canli_dongu(self):
        if self.canli:
            self.canli_yazi.configure(text="● " + self.canli.durum)
            if not self._surukle:
                self.onizle()
        self.after(1000, self._canli_dongu)

    # ------------------------------------------------------------ fare / klavye
    def _ekran_noktasi(self, e):
        ox, oy = self._ofset
        return (e.x - ox) / self._olcek, (e.y - oy) / self._olcek

    def fare_bas(self, e):
        if not hasattr(self, "_olcek") or self.sablon:
            return
        self.tuval.focus_set()
        x, y = self._ekran_noktasi(e)
        bulunan = None
        for yol in reversed(oz.ogeler(self.tema)):
            k = self._kutular.get(yol)
            if k and k[0] - 3 <= x <= k[2] + 3 and k[1] - 3 <= y <= k[3] + 3:
                bulunan = yol
                break
        self.secili = bulunan
        self._surukle = None
        if bulunan:
            v = oz.dugum(self.tema, bulunan)
            tasinan = [(bulunan, int(v["X"]), int(v["Y"]))]
            if oz.oge_turu(bulunan) == "kart":  # kartin icindekiler de beraber gelsin
                kx1, ky1, kx2, ky2 = self._kutular[bulunan]
                for yol, (a1, b1, a2, b2) in self._kutular.items():
                    if yol[0] != "KASA_EKRANI" and kx1 <= (a1 + a2) / 2 <= kx2 and ky1 <= (b1 + b2) / 2 <= ky2:
                        d = oz.dugum(self.tema, yol)
                        tasinan.append((yol, int(d["X"]), int(d["Y"])))
            self._surukle = {"bas": (x, y), "tasinan": tasinan, "oynadi": False}
        self.onizle()
        if bulunan != getattr(self, "_editor_yolu", "yok"):
            self.after(1, self._secim_paneli)

    def _secim_paneli(self):
        self.oge_menu_yenile()
        self.editor_kur()

    def fare_surukle(self, e):
        if not self._surukle:
            return
        x, y = self._ekran_noktasi(e)
        dx, dy = round(x - self._surukle["bas"][0]), round(y - self._surukle["bas"][1])
        if not self._surukle["oynadi"]:
            if abs(dx) + abs(dy) < 2:
                return
            self.nokta(zorla=True)
            self._surukle["oynadi"] = True
        for yol, x0, y0 in self._surukle["tasinan"]:
            v = oz.dugum(self.tema, yol)
            v["X"], v["Y"] = x0 + dx, y0 + dy
            self.sinirla(yol)
        self.onizle()

    def fare_birak(self, e):
        oynadi = self._surukle and self._surukle["oynadi"]
        self._surukle = None
        if oynadi:
            self._xy_guncelle()
        self.onizle()

    def ok_tusu(self, e, dx, dy):
        odak = self.focus_get()
        if isinstance(odak, (tk.Entry, tk.Text)) or not self.secili:
            return
        adim = 10 if e.state & 0x1 else 1
        self.nokta()
        v = oz.dugum(self.tema, self.secili)
        v["X"], v["Y"] = int(v["X"]) + dx * adim, int(v["Y"]) + dy * adim
        self.sinirla(self.secili)
        self.onizle()
        self._xy_guncelle()
        return "break"

    # ------------------------------------------------------------ sinirlar
    def sinirla(self, yol):
        """Ogeyi ekran icinde tutar (ekran programi tasan ogelerde cokuyor)."""
        W, H = self.ekran()
        v = oz.dugum(self.tema, yol)
        tur = oz.oge_turu(yol)
        if tur == "daire":
            v["RADIUS"] = max(6, min(int(v["RADIUS"]), min(W, H) // 2))
            v["WIDTH"] = max(1, min(int(v["WIDTH"]), int(v["RADIUS"])))
            r = int(v["RADIUS"])
            v["X"] = max(r, min(int(v["X"]), W - r))
            v["Y"] = max(r, min(int(v["Y"]), H - r))
            return
        if tur in ("yazi", "sabit_yazi"):
            gen = int(v.get("WIDTH") or 0)
            if gen:
                v["WIDTH"] = gen = max(4, min(gen, W))
            v["X"] = max(0, min(int(v["X"]), W - max(gen, 1)))
            v["Y"] = max(0, min(int(v["Y"]), H - 2))
            return
        v["WIDTH"] = max(2, min(int(v["WIDTH"]), W))
        v["HEIGHT"] = max(2, min(int(v["HEIGHT"]), H))
        v["X"] = max(0, min(int(v["X"]), W - int(v["WIDTH"])))
        v["Y"] = max(0, min(int(v["Y"]), H - int(v["HEIGHT"])))

    # ------------------------------------------------------------ oge listesi / katalog
    def oge_menu_yenile(self):
        self._oge_isimleri = {}
        for yol in oz.ogeler(self.tema):
            ad = self.isim(yol)
            while ad in self._oge_isimleri:
                ad += " "
            self._oge_isimleri[ad] = yol
        degerler = list(self._oge_isimleri) or ["(öğe yok)"]
        self.oge_menu.configure(values=degerler)
        secili_ad = next((a for a, y in self._oge_isimleri.items() if y == self.secili), None)
        self.oge_menu.set(secili_ad or "— önizlemede bir öğeye tıkla —")

    def oge_menuden_sec(self, ad):
        self.secili = self._oge_isimleri.get(ad)
        self.editor_kur()
        self.onizle()

    def _ornek_yollar(self):
        sonuc = []

        def gez(d, yol):
            for k, v in d.items():
                if not isinstance(v, dict) or k in KATALOG_DISI:
                    continue
                if "X" in v and "Y" in v:
                    sonuc.append(yol + (k,))
                else:
                    gez(v, yol + (k,))

        gez(self.ornek["STATS"], ("STATS",))
        return sonuc

    def katalog_yenile(self):
        self._katalog = {}
        gorunen = set(oz.ogeler(self.tema))
        for yol in self._ornek_yollar():
            if yol not in gorunen:
                self._katalog[self.isim(yol)] = ("gosterge", yol)
        for tur in ("static_text", "static_images"):
            for k in self.tema["GIZLI"][tur]:
                ad = "Gizlenen: " + (SABIT_ISIM.get(k) or k)
                self._katalog[ad] = ("gizli", (tur, k))
        degerler = list(self._katalog) or ["(hepsi ekranda)"]
        self.katalog_menu.configure(values=degerler)
        if self.katalog_menu.get() not in self._katalog:
            self.katalog_menu.set(degerler[0])

    def katalog_ekle(self):
        secim = self._katalog.get(self.katalog_menu.get())
        if not secim:
            return
        self.nokta(zorla=True)
        tur, yol = secim
        if tur == "gizli":
            grup, k = yol
            v = self.tema["GIZLI"][grup].pop(k)
            if grup == "static_text" and not str(v.get("TEXT", "")).strip():
                v["TEXT"] = "Yeni yazı"
            self.tema.setdefault(grup, {})[k] = v
            self.secili = (grup, k)
        else:
            hedef, kaynak = self.tema, self.ornek
            for p in yol[:-1]:
                kaynak = kaynak[p]
                hedef = hedef.setdefault(p, {})
                if "INTERVAL" in kaynak and "INTERVAL" not in hedef:
                    hedef["INTERVAL"] = kaynak["INTERVAL"]
            if yol[-1] in hedef:
                hedef[yol[-1]]["SHOW"] = True
            else:
                v = copy.deepcopy(kaynak[yol[-1]])
                W, H = self.ekran()
                v["SHOW"] = True
                v["BACKGROUND_IMAGE"] = "background.png"
                v.pop("BACKGROUND_COLOR", None)
                v["X"], v["Y"] = W // 2 - 30, H // 2 - 15
                if "FONT_COLOR" in v:
                    v["FONT_COLOR"] = "240, 240, 250"
                for k in ("BAR_COLOR", "LINE_COLOR"):
                    if k in v:
                        v[k] = VURGU[1]
                if yol[-1] == "GRAPH":
                    v["BACKGROUND_COLOR"] = "45, 42, 70"
                if yol[-1] == "RADIAL":
                    v["X"], v["Y"] = W // 2, H // 2
                    v["RADIUS"], v["WIDTH"] = 40, 8
                if yol[-1] == "LINE_GRAPH":
                    v["AXIS_COLOR"] = "120, 115, 150"
                    v["WIDTH"], v["HEIGHT"] = 160, 60
                    v["X"], v["Y"] = W // 2 - 80, H // 2 - 30
                if yol[-1] not in ("GRAPH", "RADIAL", "LINE_GRAPH") and "FONT_SIZE" in v:
                    v["FONT"] = YAZI_TIPLERI["Mono Kalın"]
                    v["FONT_SIZE"] = 20
                    v["WIDTH"] = 110
                hedef[yol[-1]] = v
            self.secili = yol
            self.sinirla(yol)
        self.hepsini_yenile()
        self.bilgi("Eklendi. Önizlemede sürükleyerek yerleştir.", "#4caf50")

    # ------------------------------------------------------------ editor
    def editor_kur(self):
        self._editor_yolu = self.secili
        for w in self.editor.winfo_children():
            w.destroy()
        self._xy = {}
        if not self.secili:
            ctk.CTkLabel(self.editor, text="Önizlemede bir öğeye tıkla ya da yukarıdaki listeden seç.\n\n"
                                           "Seçtiğin öğenin rengini, boyutunu ve yazı tipini burada değiştirirsin.",
                         text_color="gray60", justify="left", wraplength=360).pack(anchor="w", pady=10)
            return
        yol = self.secili
        v = oz.dugum(self.tema, yol)
        tur = oz.oge_turu(yol)
        W, H = self.ekran()
        e = self.editor

        if tur == "sabit_yazi":
            ctk.CTkLabel(e, text="Yazı", anchor="w").pack(fill="x")
            giris = ctk.CTkEntry(e)
            giris.insert(0, str(v.get("TEXT", "")))
            giris.pack(fill="x")

            def yazi_degisti(_):
                self.nokta()
                v["TEXT"] = giris.get()
                self.onizle()
            giris.bind("<KeyRelease>", yazi_degisti)

        if tur in ("yazi", "sabit_yazi"):
            self._font_secici(e, v)
            self._kaydirici(e, "Yazı boyutu", v, "FONT_SIZE", 6, 120)
            self._renk_satiri(e, [("FONT_COLOR", "Yazı rengi")], v)
            if "WIDTH" in v and tur == "yazi":
                self._kaydirici(e, "Alan genişliği", v, "WIDTH", 10, W)
            if "SHOW_UNIT" in v:
                self._anahtar(e, "Birimi göster (%, °C…)", v, "SHOW_UNIT")
        elif tur == "cubuk":
            self._kaydirici(e, "Genişlik", v, "WIDTH", 4, W)
            self._kaydirici(e, "Kalınlık", v, "HEIGHT", 2, min(H, 120))
            self._renk_satiri(e, [("BAR_COLOR", "Dolu kısım"), ("BACKGROUND_COLOR", "Boş kısım")], v)
            self._anahtar(e, "Çerçeve çiz", v, "BAR_OUTLINE")
        elif tur == "daire":
            self._kaydirici(e, "Yarıçap", v, "RADIUS", 8, min(W, H) // 2)
            self._kaydirici(e, "Halka kalınlığı", v, "WIDTH", 1, 60)
            self._renk_satiri(e, [("BAR_COLOR", "Halka"), ("FONT_COLOR", "Yazı")], v)
            self._font_secici(e, v)
            self._kaydirici(e, "Yazı boyutu", v, "FONT_SIZE", 6, 80)
            self._anahtar(e, "Ortada değeri yaz", v, "SHOW_TEXT")
            self._anahtar(e, "Saat yönünde dolsun", v, "CLOCKWISE")
        elif tur == "cizgi":
            self._kaydirici(e, "Genişlik", v, "WIDTH", 20, W)
            self._kaydirici(e, "Yükseklik", v, "HEIGHT", 10, H)
            self._kaydirici(e, "Çizgi kalınlığı", v, "LINE_WIDTH", 1, 6)
            self._renk_satiri(e, [("LINE_COLOR", "Çizgi"), ("AXIS_COLOR", "Eksen")], v)
            self._anahtar(e, "Eksenleri göster", v, "AXIS")
        elif tur == "resim":
            self._kaydirici(e, "Boyut", v, "WIDTH", 8, W)
            ctk.CTkButton(e, text="Resmi değiştir…", command=self.secili_resmi_degistir).pack(fill="x", pady=4)
        elif tur == "kart":
            self._kaydirici(e, "Genişlik", v, "WIDTH", 20, W)
            self._kaydirici(e, "Yükseklik", v, "HEIGHT", 20, H)
            self._renk_satiri(e, [("RENK", "Yan şerit rengi")], v)
            self._anahtar(e, "Yan şeridi göster", v, "SERIT")

        self._xy["X"] = self._kaydirici(e, "Sağa-sola (X)", v, "X", 0, W)
        self._xy["Y"] = self._kaydirici(e, "Yukarı-aşağı (Y)", v, "Y", 0, H)

        sil_metin = "Sil" if (tur in ("kart",) or str(yol[-1]).startswith("EK_")) else "Gizle"
        ctk.CTkButton(e, text=sil_metin, fg_color="#a33", hover_color="#822",
                      command=self.secileni_kaldir).pack(fill="x", pady=(12, 4))
        if sil_metin == "Gizle":
            self._not(e, "Gizlediklerini 'Gösterge ekle' listesinden geri getirebilirsin.")

    def _kaydirici(self, ust, etiket, v, anahtar, en_az, en_cok):
        cerceve = ctk.CTkFrame(ust, fg_color="transparent")
        cerceve.pack(fill="x", pady=3)
        ctk.CTkLabel(cerceve, text=etiket, width=120, anchor="w").pack(side="left")
        deger_yazi = ctk.CTkLabel(cerceve, text="", width=40)
        en_cok = max(en_cok, en_az + 1)
        s = ctk.CTkSlider(cerceve, from_=en_az, to=en_cok, number_of_steps=int(en_cok - en_az))
        mevcut = int(v.get(anahtar, en_az) or en_az)
        s.set(mevcut)
        deger_yazi.configure(text=str(mevcut))

        def degisti(deger):
            self.nokta()
            deger = int(deger)
            if anahtar == "WIDTH" and oz.oge_turu(self.secili) == "resim":
                oran = int(v["HEIGHT"]) / max(int(v["WIDTH"]), 1)
                v["HEIGHT"] = max(2, round(deger * oran))
            v[anahtar] = deger
            self.sinirla(self.secili)
            deger_yazi.configure(text=str(v.get(anahtar, deger)))
            self.onizle()

        s.configure(command=degisti)
        s.pack(side="left", fill="x", expand=True)
        deger_yazi.pack(side="left")
        s.deger_yazi = deger_yazi
        return s

    def _xy_guncelle(self):
        if not self.secili:
            return
        v = oz.dugum(self.tema, self.secili)
        for k, s in self._xy.items():
            try:
                s.set(int(v[k]))
                s.deger_yazi.configure(text=str(int(v[k])))
            except tk.TclError:
                pass

    def _renk_satiri(self, ust, alanlar, v):
        satir = ctk.CTkFrame(ust, fg_color="transparent")
        satir.pack(fill="x", pady=4)
        for anahtar, etiket in alanlar:
            b = ctk.CTkButton(satir, text=etiket, width=150)
            b.configure(command=lambda a=anahtar, b=b: self._renk_sec(v, a, b))
            self._renk_boya(b, v.get(anahtar, "120, 120, 140"))
            b.pack(side="left", padx=(0, 8))

    def _renk_sec(self, v, anahtar, btn):
        sonuc = colorchooser.askcolor(color=rgb_to_hex(v.get(anahtar, "255,255,255")), title="Renk seç")[1]
        if sonuc:
            self.nokta(zorla=True)
            v[anahtar] = hex_to_rgb(sonuc)
            self._renk_boya(btn, v[anahtar])
            self.onizle()

    def _anahtar(self, ust, etiket, v, anahtar):
        sw = ctk.CTkSwitch(ust, text=etiket)
        if v.get(anahtar, True) in (True, "True", "true"):
            sw.select()

        def degisti():
            self.nokta(zorla=True)
            v[anahtar] = bool(sw.get())
            self.onizle()

        sw.configure(command=degisti)
        sw.pack(anchor="w", pady=3)

    def _font_secici(self, ust, v):
        ters = {b: a for a, b in YAZI_TIPLERI.items()}
        degerler = list(YAZI_TIPLERI)
        mevcut = ters.get(v.get("FONT"))
        if not mevcut:
            mevcut = "(özel) " + str(v.get("FONT", "")).split("/")[-1]
            degerler.append(mevcut)
        satir = ctk.CTkFrame(ust, fg_color="transparent")
        satir.pack(fill="x", pady=3)
        ctk.CTkLabel(satir, text="Yazı tipi", width=120, anchor="w").pack(side="left")

        def degisti(ad):
            if ad in YAZI_TIPLERI:
                self.nokta(zorla=True)
                v["FONT"] = YAZI_TIPLERI[ad]
                self.onizle()

        m = ctk.CTkOptionMenu(satir, values=degerler, command=degisti)
        m.set(mevcut)
        m.pack(side="left", fill="x", expand=True)

    # ------------------------------------------------------------ ekleme / silme
    def _yeni_ad(self, onek):
        mevcut = set(self.tema.get("static_text") or {}) | set(self.tema.get("static_images") or {})
        mevcut |= set(self.tema["GIZLI"]["static_text"]) | set(self.tema["GIZLI"]["static_images"])
        n = 1
        while f"{onek}_{n}" in mevcut:
            n += 1
        return f"{onek}_{n}"

    def yazi_ekle(self):
        self.nokta(zorla=True)
        W, H = self.ekran()
        ad = self._yeni_ad("EK_YAZI")
        self.tema.setdefault("static_text", {})[ad] = {
            "TEXT": "Yeni yazı", "X": W // 3, "Y": H // 2, "FONT": YAZI_TIPLERI["Roboto Kalın"],
            "FONT_SIZE": 22, "FONT_COLOR": "255, 255, 255", "BACKGROUND_IMAGE": "background.png",
            "ALIGN": "left", "ANCHOR": "lt"}
        self.secili = ("static_text", ad)
        self.hepsini_yenile()

    def resim_ekle(self):
        img = resim_ac("Resim seç")
        if img is None:
            return
        self.nokta(zorla=True)
        img.thumbnail((480, 480), Image.LANCZOS)
        ad = self._yeni_ad("EK_RESIM")
        dosya = ad.lower()
        img.save(self.klasor / f"{dosya}_kaynak.png")
        W, H = self.ekran()
        w = min(100, W)
        h = max(2, round(w * img.height / img.width))
        if h > H:
            h, w = H, max(2, round(H * img.width / img.height))
        self.tema.setdefault("static_images", {})[ad] = {
            "PATH": f"{dosya}.png", "KAYNAK": f"{dosya}_kaynak.png",
            "X": (W - w) // 2, "Y": (H - h) // 2, "WIDTH": w, "HEIGHT": h}
        self.secili = ("static_images", ad)
        self.hepsini_yenile()

    def secili_resmi_degistir(self):
        if not self.secili or self.secili[0] != "static_images":
            return
        img = resim_ac("Yeni resmi seç")
        if img is None:
            return
        self.nokta(zorla=True)
        img.thumbnail((480, 480), Image.LANCZOS)
        v = oz.dugum(self.tema, self.secili)
        kaynak = v.get("KAYNAK") or f"{self.secili[1].lower()}_kaynak.png"
        img.save(self.klasor / kaynak)
        v["KAYNAK"] = kaynak
        v["HEIGHT"] = max(2, round(int(v["WIDTH"]) * img.height / img.width))
        self.sinirla(self.secili)
        self._arka_anahtar = None
        self.hepsini_yenile()

    def kart_ekle(self):
        self.nokta(zorla=True)
        W, H = self.ekran()
        a = oz.ayarlar(self.tema)
        a["KARTLAR"].append({"X": W // 2 - 70, "Y": H // 2 - 50, "WIDTH": 140, "HEIGHT": 100,
                             "RENK": VURGU[len(a["KARTLAR"]) % 4], "SERIT": True})
        if a["STIL"] == "duz":
            a["STIL"] = "kart"
        self.secili = ("KASA_EKRANI", "KARTLAR", len(a["KARTLAR"]) - 1)
        self.sekmeler.set("Düzenle")
        self.hepsini_yenile()

    def secileni_kaldir(self):
        yol = self.secili
        if not yol:
            return
        self.nokta(zorla=True)
        tur = oz.oge_turu(yol)
        if tur == "kart":
            oz.ayarlar(self.tema)["KARTLAR"].pop(yol[2])
        elif yol[0] in ("static_text", "static_images"):
            v = self.tema[yol[0]].pop(yol[1])
            if not str(yol[1]).startswith("EK_"):
                self.tema["GIZLI"][yol[0]][yol[1]] = v
        else:
            oz.dugum(self.tema, yol)["SHOW"] = False
        self.secili = None
        self.hepsini_yenile()

    # ------------------------------------------------------------ hizli ayar
    def _sabit(self, tema, grup, k):
        return (tema.get(grup) or {}).get(k) or tema["GIZLI"][grup].get(k)

    def hizli_yenile(self):
        y = self.veri["Benim-Yatay"]
        for giris, k in ((self.kanal, "KANAL_ADI"), (self.slogan, "SLOGAN")):
            v = self._sabit(y, "static_text", k)
            metin = str(v.get("TEXT", "")).strip() if v else ""
            if giris.get() != metin and self.focus_get() is not getattr(giris, "_entry", None):
                giris.delete(0, "end")
                giris.insert(0, metin)
        f = self._sabit(y, "static_images", "FOTO")
        if f:
            try:
                img = Image.open(TEMALAR / "Benim-Yatay" / f.get("KAYNAK", f["PATH"])).convert("RGB")
                self.foto_kucuk.configure(image=ctk.CTkImage(img, size=(64, 64)))
            except OSError:
                pass

    def hizli_yazi(self, k, metin):
        self.nokta()
        for t in self.veri.values():
            gorunur = k in (t.get("static_text") or {})
            v = self._sabit(t, "static_text", k)
            if not v:
                if not metin.strip():
                    continue
                # sablonda bu yazi yok: sol uste ekle (sonra surukleyerek yerlestirilebilir)
                v = t["GIZLI"]["static_text"][k] = {
                    "TEXT": metin, "X": 8, "Y": 8 if k == "KANAL_ADI" else 36,
                    "FONT": YAZI_TIPLERI["Roboto Kalın"], "FONT_SIZE": 20 if k == "KANAL_ADI" else 13,
                    "FONT_COLOR": "240, 240, 250", "BACKGROUND_IMAGE": "background.png",
                    "ALIGN": "left", "ANCHOR": "lt"}
            v["TEXT"] = metin
            if metin.strip() and not gorunur:       # yazildi: geri getir
                t.setdefault("static_text", {})[k] = t["GIZLI"]["static_text"].pop(k)
            elif not metin.strip() and gorunur:     # bosaltildi: gizle
                t["GIZLI"]["static_text"][k] = t["static_text"].pop(k)
        self.katalog_yenile()
        self.oge_menu_yenile()
        self.onizle()

    def foto_sec(self):
        img = resim_ac("Fotoğraf seç")
        if img is None:
            return
        self.nokta(zorla=True)
        img = ImageOps.fit(img, (256, 256), Image.LANCZOS)  # ortadan kare kirp
        for ad, t in self.veri.items():
            img.save(TEMALAR / ad / "foto_kaynak.png")
            f = self._sabit(t, "static_images", "FOTO")
            if not f:  # sablonda foto yeri yok: sag uste kucuk ekle
                W, _ = oz.ekran_boyutu(t)
                f = t.setdefault("static_images", {})["FOTO"] = {
                    "PATH": "foto.png", "X": W - 60, "Y": 4, "WIDTH": 56, "HEIGHT": 56}
            if f:
                f["KAYNAK"] = "foto_kaynak.png"
                if "FOTO" in t["GIZLI"]["static_images"]:
                    t.setdefault("static_images", {})["FOTO"] = t["GIZLI"]["static_images"].pop("FOTO")
        self.hepsini_yenile()
        self.bilgi("Fotoğraf eklendi. Ekrana göndermek için Kaydet'e bas.")

    def diger_yone_kopyala(self):
        hedef_ad = TEMA_ADI["Dikey" if self.yon == "Yatay" else "Yatay"]
        if not messagebox.askyesno("Kasa Ekranı", "Diğer yöndeki tasarımın bu tasarımla değiştirilsin mi?"):
            return
        self.nokta(zorla=True)
        hedef = self.veri[hedef_ad]
        yeni = copy.deepcopy(self.tema)
        yeni["display"] = copy.deepcopy(hedef["display"])
        # resim dosyalarini da kopyala
        for f in self.klasor.glob("*_kaynak.png"):
            (TEMALAR / hedef_ad / f.name).write_bytes(f.read_bytes())
        self.veri[hedef_ad] = yeni
        eski_yon = self.yon
        self.yon = "Dikey" if eski_yon == "Yatay" else "Yatay"
        for yol in oz.ogeler(yeni):
            self.sinirla(yol)
        self.yon = eski_yon
        self.bilgi("Kopyalandı. Diğer yöne geçip yerleşimi kontrol et.", "#4caf50")

    # ------------------------------------------------------------ arka plan
    def arka_formu_yenile(self):
        a = oz.ayarlar(self.tema)
        self.stil.set({"kart": "Kartlı", "duz": "Düz renk", "resim": "Resim", "sablon": "Şablon"}.get(a["STIL"], "Kartlı"))
        for k, b in self.arka_renk_btn.items():
            self._renk_boya(b, a[k])
        W, H = self.ekran()
        self.ust_h.configure(to=H // 2, number_of_steps=H // 2)
        self.ust_h.set(int(a["UST_YUKSEKLIK"]))
        self.karartma.set(int(a["KARARTMA"]))
        if a.get("KARTLAR_RESIMDE", True):
            self.kart_resimde.select()
        else:
            self.kart_resimde.deselect()

    def arka_ayar(self, anahtar, deger, iki_yon=True):
        self.nokta()
        temalar = self.veri.values() if iki_yon and anahtar != "UST_YUKSEKLIK" else [self.tema]
        for t in temalar:
            oz.ayarlar(t)[anahtar] = deger
        self.onizle()

    def stil_degisti(self, ad):
        self.arka_ayar("STIL", {"Kartlı": "kart", "Düz renk": "duz", "Resim": "resim", "Şablon": "sablon"}[ad], iki_yon=False)
        if ad == "Resim" and not oz.ayarlar(self.tema).get("RESIM"):
            self.arka_resim_sec()

    def arka_renk(self, k):
        a = oz.ayarlar(self.tema)
        sonuc = colorchooser.askcolor(color=rgb_to_hex(a[k]), title="Renk seç")[1]
        if sonuc:
            self.arka_ayar(k, hex_to_rgb(sonuc))
            self._renk_boya(self.arka_renk_btn[k], hex_to_rgb(sonuc))

    def arka_resim_sec(self):
        img = resim_ac("Arka plan resmi seç")
        if img is None:
            return
        img.thumbnail((960, 960), Image.LANCZOS)
        for ad in self.veri:
            img.save(TEMALAR / ad / "arka_kaynak.png")
        self.arka_ayar("RESIM", "arka_kaynak.png")
        self.arka_ayar("STIL", "resim")
        self._arka_anahtar = None
        self.arka_formu_yenile()
        self.onizle()

    # ------------------------------------------------------------ olaylar
    def yon_degisti(self, deger):
        self.yon = deger
        self.secili = None
        self._arka_anahtar = None
        self._kaydedilmedi = True
        self.hepsini_yenile()

    # ------------------------------------------------------------ kaydet / ekran
    def kaydet(self):
        try:
            for ad, t in self.veri.items():
                klasor = TEMALAR / ad
                for yol in oz.ogeler(t):
                    eski_yon = self.yon
                    self.yon = "Dikey" if ad == "Benim-Dikey" else "Yatay"
                    self.sinirla(yol)
                    self.yon = eski_yon
                arka = oz.arka_plan_uret(t, klasor)
                arka.save(klasor / "background.png")
                for k, v in (t.get("static_images") or {}).items():
                    if k == "BACKGROUND":
                        continue
                    if "KAYNAK" in v:
                        oz.birlestir(klasor, arka, v).save(klasor / v["PATH"])
                tema_yaz(ad, t)
                oz.ciz(t, klasor, arka=arka)[0].save(klasor / "preview.png")
            config_yaz({
                "THEME": self.tema_ad,
                "DISPLAY_REVERSE": "true" if self.ters.get() else "false",
                "BRIGHTNESS": int(self.parlaklik.get()),
            })
        except Exception as e:
            messagebox.showerror("Kasa Ekranı", f"Kaydedilemedi:\n{e}")
            return
        self._kaydedilmedi = False
        if ekran_surecleri():
            self.bilgi("Kaydedildi, ekran yeniden başlatılıyor…", MOR)
            self.update()
            self.ekran_durdur()
            self.after(1500, self.ekran_baslat)
        else:
            self.bilgi("Kaydedildi. Ekranda görmek için Ekran sekmesinden Başlat'a bas.", "#4caf50")

    def ekran_baslat(self):
        calistir("taskkill", "/im", "UsbMonitor.exe", "/f")
        subprocess.Popen([str(PYW), str(MAIN)], cwd=str(KOK), creationflags=0x00000008 | 0x00000200)
        self.bilgi("Ekran başlatıldı.", "#4caf50")
        self.after(4000, self._calisti_mi)

    def _calisti_mi(self):
        self.durum_kontrol_bir_kez()
        if not ekran_surecleri():
            son = ""
            try:
                son = (KOK / "log.log").read_text(encoding="utf-8", errors="replace").strip().splitlines()[-1]
            except (OSError, IndexError):
                pass
            self.bilgi("Ekran programı kapandı. Son kayıt: " + son[-90:], "orange")

    def ekran_durdur(self):
        for p in ekran_surecleri():
            try:
                p.kill()
            except psutil.Error:
                pass
        psutil.wait_procs(ekran_surecleri(), timeout=3)

    def baslat_durdur(self):
        if ekran_surecleri():
            self.ekran_durdur()
            self.bilgi("Ekran durduruldu.")
        else:
            if self._kaydedilmedi:
                self.kaydet()
                if ekran_surecleri():
                    return
            self.ekran_baslat()
        self.durum_kontrol_bir_kez()

    def durum_kontrol_bir_kez(self):
        self._durum_goster(bool(ekran_surecleri()))

    def _durum_goster(self, calisiyor):
        if calisiyor:
            self.durum_yazi.configure(text="● Çalışıyor", text_color="#4caf50")
            self.baslat_btn.configure(text="Durdur")
        else:
            self.durum_yazi.configure(text="● Kapalı", text_color="#e57373")
            self.baslat_btn.configure(text="Başlat")

    def durum_kontrol(self):
        import threading
        # onceki taramanin sonucunu goster, yenisini arka planda baslat (arayuz beklemesin)
        if getattr(self, "_durum_sonuc", None) is not None:
            self._durum_goster(self._durum_sonuc)

        def kontrol():
            self._durum_sonuc = bool(ekran_surecleri())
        threading.Thread(target=kontrol, daemon=True).start()
        self.after(3000, self.durum_kontrol)

    def oto_degisti(self):
        if self.oto.get():
            r = calistir("schtasks", "/create", "/tn", GOREV, "/tr", f'"{PYW}" "{MAIN}"', "/sc", "onlogon",
                         "/rl", "highest", "/delay", "0000:20", "/f")
        else:
            r = calistir("schtasks", "/delete", "/tn", GOREV, "/f")
        if r.returncode != 0:
            messagebox.showerror("Kasa Ekranı", "Ayarlanamadı. Uygulamayı yönetici olarak açman gerekiyor.\n\n"
                                 + (r.stderr or r.stdout))
            if self.oto.get():
                self.oto.deselect()
            else:
                self.oto.select()
        else:
            self.bilgi("Otomatik başlatma " + ("açıldı." if self.oto.get() else "kapatıldı."), "#4caf50")

    def kapat(self):
        if self._kaydedilmedi:
            c = messagebox.askyesnocancel("Kasa Ekranı", "Kaydedilmemiş değişiklikler var. Kaydedilsin mi?")
            if c is None:
                return
            if c:
                self.kaydet()
        self.destroy()


HATA_LOG = Path(__file__).with_name("hata.log")
YAVAS_LOG = Path(__file__).with_name("yavaslik.log")


def takilma_dedektoru(app, esik=0.15):
    """Arayuz esikten uzun takilirsa, o an ana is parcaciginin nerede oldugunu yavaslik.log'a yazar."""
    import threading
    import traceback
    ana = threading.main_thread().ident
    durum = {"son": time.monotonic(), "yazildi": 0.0, "acik": True}

    def kalp():
        durum["son"] = time.monotonic()
        if durum["acik"]:
            app.after(50, kalp)

    def bekci():
        while durum["acik"]:
            time.sleep(0.05)
            gecikme = time.monotonic() - durum["son"]
            if gecikme > esik and time.monotonic() - durum["yazildi"] > 1.0:
                cerceve = sys._current_frames().get(ana)
                if cerceve is None:
                    continue
                yigin = "".join(traceback.format_stack(cerceve)[-8:])
                try:
                    with open(YAVAS_LOG, "a", encoding="utf-8") as f:
                        f.write(f"\n=== {time.strftime('%H:%M:%S')} arayuz {gecikme * 1000:.0f} ms "
                                f"takildi; o an:\n{yigin}")
                except OSError:
                    pass
                durum["yazildi"] = time.monotonic()

    app.after(50, kalp)
    threading.Thread(target=bekci, daemon=True).start()
    eski_kapat = app.destroy

    def kapat():
        durum["acik"] = False
        eski_kapat()
    app.destroy = kapat


def main():
    import faulthandler
    import traceback
    kayit = open(HATA_LOG, "a", encoding="utf-8", buffering=1)
    kayit.write(f"\n--- {time.strftime('%d.%m.%Y %H:%M:%S')} acildi (yonetici: {yonetici_mi()}) ---\n")
    faulthandler.enable(kayit)
    faulthandler.dump_traceback_later(25, exit=False, file=kayit)  # donarsa nerede dondugunu yaz
    if sys.stderr is None:  # pythonw: hatalar kaybolmasin
        sys.stderr = sys.stdout = kayit

    if not yonetici_mi() and "--yoneticisiz" not in sys.argv:
        r = ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, f'"{Path(__file__).resolve()}"',
                                                str(KOK), 1)
        if r > 32:
            faulthandler.cancel_dump_traceback_later()
            return
        kayit.write("yonetici izni verilmedi, normal acildi\n")
    try:
        psutil.Process().nice(psutil.ABOVE_NORMAL_PRIORITY_CLASS)  # arayuz, OCR/OBS yukunde de akici kalsin
    except psutil.Error:
        pass
    try:
        app = Uygulama()
        takilma_dedektoru(app)

        def geri_bildirim(tur, deger, iz):
            traceback.print_exception(tur, deger, iz, file=kayit)
            app.bilgi(f"Hata: {deger} (ayrıntı: uygulama\\hata.log)", "orange")

        app.report_callback_exception = geri_bildirim
        app.after(500, faulthandler.cancel_dump_traceback_later)
        kayit.write("pencere hazir\n")
        app.mainloop()
    except Exception:
        traceback.print_exc(file=kayit)
        try:
            messagebox.showerror("Kasa Ekranı", "Uygulama açılamadı:\n\n" + traceback.format_exc()[-800:]
                                 + f"\n\nAyrıntı: {HATA_LOG}")
        except Exception:
            pass


if __name__ == "__main__":
    main()
