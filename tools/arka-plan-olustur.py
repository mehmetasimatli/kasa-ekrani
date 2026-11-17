# Kasa ekrani temalari icin arka plan + ornek foto olusturur.
# Renkleri degistirmek istersen asagidaki RENKLER kismini duzenle ve tekrar calistir:
#   venv\Scripts\python.exe tools\arka-plan-olustur.py
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

KOK = Path(__file__).resolve().parent.parent
TEMALAR = KOK / "res" / "themes"

# ---- RENKLER (R, G, B) ----
ZEMIN = (12, 12, 22)
KART = (26, 24, 44)
KENAR = (60, 50, 100)
VURGU = [(155, 89, 255), (0, 210, 255), (60, 230, 140), (255, 70, 140)]  # CPU, GPU, RAM, FPS


def kart(d, x, y, w, h, renk):
    d.rounded_rectangle((x, y, x + w, y + h), radius=12, fill=KART, outline=KENAR, width=1)
    d.rounded_rectangle((x, y + 10, x + 4, y + h - 10), radius=2, fill=renk)  # sol renk seridi


def arka_plan(w, h, ust_h, kartlar):
    img = Image.new("RGB", (w, h), ZEMIN)
    d = ImageDraw.Draw(img)
    # ust serit: hafif mor gecis
    for i in range(ust_h):
        a = 1 - i / ust_h
        c = tuple(int(ZEMIN[k] + (VURGU[0][k] - ZEMIN[k]) * 0.25 * a) for k in range(3))
        d.line((0, i, w, i), fill=c)
    d.line((0, ust_h, w, ust_h), fill=VURGU[0], width=2)
    for (x, y, kw, kh), renk in zip(kartlar, VURGU):
        kart(d, x, y, kw, kh, renk)
    return img


def ornek_foto(boyut, yol):
    if yol.exists():
        return  # kullanicinin kendi fotosunu ezme
    img = Image.new("RGB", (boyut, boyut), KART)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, boyut - 1, boyut - 1), radius=10, outline=VURGU[0], width=2)
    f = ImageFont.truetype(str(KOK / "res/fonts/roboto/Roboto-Bold.ttf"), boyut // 5)
    d.text((boyut / 2, boyut / 2), "FOTO", font=f, fill=VURGU[0], anchor="mm")
    img.save(yol)


# Yatay 480x320
yatay = TEMALAR / "Benim-Yatay"
yatay.mkdir(exist_ok=True)
arka_plan(480, 320, 74, [(8, 84, 228, 112), (244, 84, 228, 112),
                         (8, 202, 228, 112), (244, 202, 228, 112)]).save(yatay / "background.png")
ornek_foto(60, yatay / "foto.png")

# Dikey 320x480
dikey = TEMALAR / "Benim-Dikey"
dikey.mkdir(exist_ok=True)
arka_plan(320, 480, 96, [(8, 146, 148, 160), (164, 146, 148, 160),
                         (8, 314, 148, 160), (164, 314, 148, 160)]).save(dikey / "background.png")
ornek_foto(76, dikey / "foto.png")

print("Arka planlar hazir:", yatay, dikey)
