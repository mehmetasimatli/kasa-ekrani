# Tema verisinden kasa ekraninin onizlemesini cizer, arka plani uretir
# ve her ogenin ekrandaki kutusunu (tiklama/surukleme icin) dondurur.
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFont, ImageOps

KOK = Path(__file__).resolve().parent.parent
FONTLAR = KOK / "res" / "fonts"
GRAFIK_ANAHTARLARI = ("GRAPH", "RADIAL", "LINE_GRAPH")

_font_cache = {}


# ------------------------------------------------------------ genel yardimcilar
def renk(s, varsayilan=(255, 255, 255)):
    try:
        if isinstance(s, (tuple, list)):
            return tuple(int(v) for v in s)[:3]
        return tuple(int(v) for v in str(s).split(","))[:3]
    except (ValueError, TypeError):
        return varsayilan


def font(ad, boyut):
    k = (ad, int(boyut))
    if k not in _font_cache:
        try:
            _font_cache[k] = ImageFont.truetype(str(FONTLAR / ad), int(boyut))
        except OSError:
            _font_cache[k] = ImageFont.truetype(str(FONTLAR / "roboto/Roboto-Bold.ttf"), int(boyut))
    return _font_cache[k]


def ekran_boyutu(tema):
    if tema["display"]["DISPLAY_ORIENTATION"] == "portrait":
        return 320, 480
    return 480, 320


def dugum(tema, yol):
    d = tema
    for p in yol:
        d = d[p]
    return d


def ornek_deger(yol):
    """Onizlemede gosterilecek ornek deger."""
    y = [p for p in yol if p not in ("TEXT",)]
    s = "/".join(y)
    tablo = [
        ("FPS", "144"), ("PING", "12ms"), ("HOUR", "21:37"), ("DAY", "17.11.2026"), ("UPTIME", "2d 04:12"),
        ("FREQUENCY", "4.2GHz"), ("FAN_SPEED", "38%"), ("TEMPERATURE", "63°C"),
        ("MEMORY_PERCENT", "35%"), ("MEMORY_USED", "4.2G"), ("MEMORY_TOTAL", "12G"),
        ("PERCENT_TEXT", "57%"), ("DISK/USED", "512G"), ("DISK/FREE", "1.3T"), ("DISK/TOTAL", "1.8T"),
        ("USED", "18.2G"), ("FREE", "13.8G"), ("TOTAL", "32G"), ("PERCENTAGE", "42%"),
    ]
    for anahtar, deger in tablo:
        if anahtar in s:
            return deger
    return "123"


# ------------------------------------------------------------ arka plan
VARSAYILAN_AYAR = {
    "STIL": "kart",                 # kart / duz / resim
    "ZEMIN": "12, 12, 22",
    "KART": "26, 24, 44",
    "KENAR": "60, 50, 100",
    "UST_RENK": "155, 89, 255",
    "UST_YUKSEKLIK": 74,
    "RESIM": "",
    "KARARTMA": 45,
    "KARTLAR": [],
}


def ayarlar(tema):
    if "KASA_EKRANI" not in tema:  # baskasinin yaptigi hazir tema: kendi arka planini kullan
        tema["KASA_EKRANI"] = {"STIL": "sablon", "UST_YUKSEKLIK": 0, "KARTLAR": [], "GOCTU": True}
    a = tema["KASA_EKRANI"]
    for k, v in VARSAYILAN_AYAR.items():
        a.setdefault(k, v if not isinstance(v, list) else list(v))
    return a


def arka_plan_uret(tema, klasor):
    """KASA_EKRANI ayarlarindan background.png goruntusunu uretir."""
    klasor = Path(klasor)
    W, H = ekran_boyutu(tema)
    a = ayarlar(tema)
    zemin = renk(a["ZEMIN"], (12, 12, 22))
    img = Image.new("RGB", (W, H), zemin)
    if a["STIL"] == "sablon":
        arka_yol = a.get("RESIM") or ((tema.get("static_images") or {}).get("BACKGROUND") or {}).get("PATH")
        if arka_yol and (klasor / arka_yol).exists():
            try:
                img = Image.open(klasor / arka_yol).convert("RGB").resize((W, H), Image.LANCZOS)
            except OSError:
                pass
        return img
    if a["STIL"] == "resim" and a.get("RESIM"):
        try:
            r = ImageOps.fit(Image.open(klasor / a["RESIM"]).convert("RGB"), (W, H), Image.LANCZOS)
            img = ImageEnhance.Brightness(r).enhance(1 - int(a["KARARTMA"]) / 100)
        except OSError:
            pass
    if a["STIL"] == "duz" or (a["STIL"] == "resim" and not a.get("KARTLAR_RESIMDE", True)):
        return img

    katman = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(katman)
    seffaf = 210 if a["STIL"] == "resim" else 255
    ust = int(a["UST_YUKSEKLIK"])
    ust_renk = renk(a["UST_RENK"])
    if ust > 0:
        for i in range(ust):
            oran = 0.25 * (1 - i / ust)
            if a["STIL"] == "resim":
                d.line((0, i, W, i), fill=ust_renk + (int(255 * oran),))
            else:
                c = tuple(int(zemin[k] + (ust_renk[k] - zemin[k]) * oran) for k in range(3))
                d.line((0, i, W, i), fill=c + (255,))
        d.line((0, ust, W, ust), fill=ust_renk + (255,), width=2)
    kart = renk(a["KART"])
    kenar = renk(a["KENAR"])
    for k in a["KARTLAR"]:
        x, y, w, h = int(k["X"]), int(k["Y"]), int(k["WIDTH"]), int(k["HEIGHT"])
        d.rounded_rectangle((x, y, x + w, y + h), radius=12, fill=kart + (seffaf,), outline=kenar + (255,), width=1)
        if k.get("SERIT", True) and h > 24:
            d.rounded_rectangle((x, y + 10, x + 4, y + h - 10), radius=2, fill=renk(k.get("RENK", "155,89,255")) + (255,))
    img = img.convert("RGBA")
    img.alpha_composite(katman)
    return img.convert("RGB")


def birlestir(klasor, arka_plan, bilgi):
    """Resmi kaynak dosyasindan arka planin ustune oturtur (ekran seffafligi desteklemiyor)."""
    w, h = int(bilgi["WIDTH"]), int(bilgi["HEIGHT"])
    x, y = int(bilgi["X"]), int(bilgi["Y"])
    zemin = arka_plan.crop((x, y, x + w, y + h)).convert("RGB")
    try:
        r = Image.open(Path(klasor) / bilgi.get("KAYNAK", bilgi["PATH"])).convert("RGBA").resize((w, h), Image.LANCZOS)
        zemin.paste(r, (0, 0), r)
    except (OSError, ValueError):
        pass
    return zemin


# ------------------------------------------------------------ ogeler
def ogeler(tema):
    """Ekrandaki tum duzenlenebilir ogelerin yollarini cizim sirasiyla dondurur."""
    sonuc = [("KASA_EKRANI", "KARTLAR", i) for i in range(len(ayarlar(tema)["KARTLAR"]))]
    for k in (tema.get("static_images") or {}):
        if k != "BACKGROUND":
            sonuc.append(("static_images", k))
    for k in (tema.get("static_text") or {}):
        sonuc.append(("static_text", k))

    def gez(d, yol):
        for k, v in d.items():
            if not isinstance(v, dict):
                continue
            if "X" in v and "Y" in v:
                if v.get("SHOW", True) not in (False, "False", "false"):
                    sonuc.append(yol + (k,))
            else:
                gez(v, yol + (k,))

    gez(tema.get("STATS") or {}, ("STATS",))
    return sonuc


def oge_turu(yol):
    if yol[0] == "KASA_EKRANI":
        return "kart"
    if yol[0] == "static_images":
        return "resim"
    if yol[0] == "static_text":
        return "sabit_yazi"
    son = yol[-1]
    if son == "GRAPH":
        return "cubuk"
    if son == "RADIAL":
        return "daire"
    if son == "LINE_GRAPH":
        return "cizgi"
    return "yazi"


# ------------------------------------------------------------ cizim
def ciz(tema, klasor, ters=False, arka=None, canli=None):
    """(goruntu, {yol: kutu}) dondurur. kutu = (x1, y1, x2, y2) ekran pikseli."""
    klasor = Path(klasor)
    W, H = ekran_boyutu(tema)
    if arka is None:
        arka = arka_plan_uret(tema, klasor)
    img = arka.copy()
    d = ImageDraw.Draw(img)
    kutular = {}

    for i, k in enumerate(ayarlar(tema)["KARTLAR"]):
        x, y = int(k["X"]), int(k["Y"])
        kutular[("KASA_EKRANI", "KARTLAR", i)] = (x, y, x + int(k["WIDTH"]), y + int(k["HEIGHT"]))

    for ad, v in (tema.get("static_images") or {}).items():
        if ad == "BACKGROUND":
            continue
        img.paste(birlestir(klasor, arka, v), (int(v["X"]), int(v["Y"])))
        kutular[("static_images", ad)] = (int(v["X"]), int(v["Y"]),
                                          int(v["X"]) + int(v["WIDTH"]), int(v["Y"]) + int(v["HEIGHT"]))

    def yaz(metin, v):
        f = font(v.get("FONT", "roboto-mono/RobotoMono-Regular.ttf"), v.get("FONT_SIZE", 10))
        x, y, a = int(v["X"]), int(v["Y"]), v.get("ANCHOR", "lt")
        gx = x
        if v.get("WIDTH"):
            if a.startswith("r"):
                gx = x + int(v["WIDTH"])
            elif a.startswith("m"):
                gx = x + int(v["WIDTH"]) // 2
        d.text((gx, y), str(metin), font=f, fill=renk(v.get("FONT_COLOR")), anchor=a)
        b = d.textbbox((gx, y), str(metin) or " ", font=f, anchor=a)
        if v.get("WIDTH"):
            b = (min(b[0], x), b[1], max(b[2], x + int(v["WIDTH"])), b[3])
        return b

    for ad, v in (tema.get("static_text") or {}).items():
        kutular[("static_text", ad)] = yaz(v.get("TEXT", ""), v)

    for yol in ogeler(tema):
        if yol[0] != "STATS":
            continue
        v = dugum(tema, yol)
        tur = oge_turu(yol)
        c_yazi, c_oran, c_gecmis = canli.deger(yol) if canli else (None, None, None)
        oran = 0.55 if c_oran is None else c_oran
        if c_yazi:
            ornek = c_yazi
        elif canli:  # canli veride karsiligi yok (or. hava durumu): uydurma sayi gosterme
            ornek = "--"
        else:
            ornek = ornek_deger(yol[:-1] if yol[-1] in ("TEXT",) + GRAFIK_ANAHTARLARI else yol)
        if tur == "yazi":
            if v.get("SHOW_UNIT") in (False, "False"):
                ornek = ornek.rstrip("%°CGHzTms ").rstrip("°") or ornek
            kutular[yol] = yaz(ornek, v)
        elif tur == "cubuk":
            x, y, w, h = int(v["X"]), int(v["Y"]), int(v["WIDTH"]), int(v["HEIGHT"])
            if v.get("BACKGROUND_COLOR"):
                d.rectangle((x, y, x + w, y + h), fill=renk(v["BACKGROUND_COLOR"]))
            d.rectangle((x, y, x + int(w * oran), y + h), fill=renk(v.get("BAR_COLOR")))
            if v.get("BAR_OUTLINE") in (True, "True"):
                d.rectangle((x, y, x + w, y + h), outline=renk(v.get("BAR_COLOR")))
            kutular[yol] = (x, y, x + w, y + h)
        elif tur == "daire":
            xc, yc, r, bw = int(v["X"]), int(v["Y"]), int(v["RADIUS"]), int(v["WIDTH"])
            bas, son = float(v.get("ANGLE_START", 0)) % 361, float(v.get("ANGLE_END", 360)) % 361
            fark = (son - bas) if son > bas else 360 - bas + son
            saat_yonu = v.get("CLOCKWISE", True) in (True, "True")
            kutu = (xc - r, yc - r, xc + r - 1, yc + r - 1)
            arka_renk = renk(v.get("BAR_BACKGROUND_COLOR", "45, 42, 70"), (45, 42, 70))
            d.arc(kutu, bas, bas + fark, fill=arka_renk, width=bw)
            if saat_yonu:
                d.arc(kutu, bas, bas + fark * oran, fill=renk(v.get("BAR_COLOR")), width=bw)
            else:
                d.arc(kutu, son - fark * oran, son, fill=renk(v.get("BAR_COLOR")), width=bw)
            if v.get("SHOW_TEXT", True) in (True, "True"):
                f = font(v.get("FONT", "roboto-mono/RobotoMono-Bold.ttf"), v.get("FONT_SIZE", 13))
                d.text((xc, yc), ornek, font=f, fill=renk(v.get("FONT_COLOR")), anchor="mm")
            kutular[yol] = (xc - r, yc - r, xc + r, yc + r)
        elif tur == "cizgi":
            x, y, w, h = int(v["X"]), int(v["Y"]), int(v["WIDTH"]), int(v["HEIGHT"])
            if c_gecmis and len(c_gecmis) > 1:
                g = list(c_gecmis)
                noktalar = [(x + w * i / (len(g) - 1), y + h - 1 - (h - 2) * g[i]) for i in range(len(g))]
            else:
                n = 40
                noktalar = [(x + w * i / (n - 1), y + h * (0.55 - 0.3 * math.sin(i / 4) - 0.1 * math.sin(i / 1.3)))
                            for i in range(n)]
            if v.get("AXIS", True) in (True, "True"):
                ar = renk(v.get("AXIS_COLOR"), (120, 120, 140))
                d.line((x, y, x, y + h - 1), fill=ar)
                d.line((x, y + h - 1, x + w, y + h - 1), fill=ar)
            d.line(noktalar, fill=renk(v.get("LINE_COLOR")), width=int(v.get("LINE_WIDTH", 2)))
            kutular[yol] = (x, y, x + w, y + h)

    if ters:
        img = img.rotate(180)
    return img, kutular
