# Hazir ve topluluk temalarini listeler, 5" temalari 3.5" ekrana uyarlar,
# secilen sablonu kullanicinin temasina (Benim-Yatay / Benim-Dikey) yukler.
import copy
import shutil
import time
import webbrowser
from pathlib import Path
from tkinter import messagebox

import tkinter as tk

import customtkinter as ctk
import yaml
from PIL import Image, ImageTk

import onizleme as oz

KOK = Path(__file__).resolve().parent.parent
TEMALAR = KOK / "res" / "themes"
YEDEK = KOK / "yedek"
HARIC = {"Benim-Yatay", "Benim-Dikey"}
ORIJINAL_COZUNURLUK = {"3.5": (480, 320), "5": (800, 480)}


def _yukle(klasor):
    try:
        t = yaml.load((klasor / "theme.yaml").read_text(encoding="utf-8", errors="replace"),
                      Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))
        return t if isinstance(t, dict) and isinstance(t.get("display"), dict) else None
    except (OSError, yaml.YAMLError):
        return None


def sablon_listesi():
    """[(ad, klasor, yon, kaynak_turu, boyut)]"""
    sonuc = []
    for k in sorted(TEMALAR.iterdir(), key=lambda p: p.name.lower()):
        if not k.is_dir() or k.name in HARIC or not (k / "theme.yaml").exists():
            continue
        t = _yukle(k)
        if not t:
            continue
        boyut = str(t["display"].get("DISPLAY_SIZE", '3.5"')).strip().strip('"').strip("'")
        if boyut not in ORIJINAL_COZUNURLUK:
            continue
        yon = "Dikey" if t["display"].get("DISPLAY_ORIENTATION") == "portrait" else "Yatay"
        if k.name.startswith("Topluluk - ") or "TOPLULUK" in t:
            tur, ad = "Topluluk", k.name.replace("Topluluk - ", "")
        else:
            tur, ad = ("Hazır" if boyut == "3.5" else '5" uyarlama'), k.name
        sonuc.append((ad, k, yon, tur, boyut))
    return sonuc


def olcekle(tema, boyut):
    """5" (800x480) temayi 3.5" (480x320) ekrana orantili kucultur."""
    tema = copy.deepcopy(tema)
    if boyut == "3.5":
        return tema
    dikey = tema["display"].get("DISPLAY_ORIENTATION") == "portrait"
    ow, oh = ORIJINAL_COZUNURLUK[boyut]
    if dikey:
        ow, oh = oh, ow
    W, H = (320, 480) if dikey else (480, 320)
    sx, sy = W / ow, H / oh
    sm = min(sx, sy)

    def gez(d, ust):
        for k, v in list(d.items()):
            if isinstance(v, dict):
                gez(v, k)
            elif isinstance(v, (int, float)) and not isinstance(v, bool):
                if k == "X":
                    d[k] = round(v * sx)
                elif k == "Y":
                    d[k] = round(v * sy)
                elif k == "WIDTH":
                    d[k] = max(1, round(v * (sm if ust == "RADIAL" else sx)))
                elif k == "HEIGHT":
                    d[k] = max(1, round(v * sy))
                elif k in ("RADIUS", "FONT_SIZE", "AXIS_FONT_SIZE", "LINE_WIDTH"):
                    d[k] = max(1, round(v * sm))

    gez(tema, "")
    tema["display"]["DISPLAY_SIZE"] = '3.5"'
    return tema


def hazirla(tema, klasor):
    """Sablonu kullanici temasina donusturur: arka plan sablon_arka.png olur, metin arka planlari background.png."""
    tema = copy.deepcopy(tema)
    W, H = oz.ekran_boyutu(tema)
    bg = ((tema.get("static_images") or {}).get("BACKGROUND") or {}).get("PATH")
    a = {"STIL": "sablon", "UST_YUKSEKLIK": 0, "KARTLAR": [], "GOCTU": True}
    if bg and (klasor / bg).exists():
        a["RESIM"] = "sablon_arka.png"
    else:
        a["STIL"], bg = "duz", None
        a["ZEMIN"] = "0, 0, 0"
    tema["KASA_EKRANI"] = a
    resimler = {"BACKGROUND": {"PATH": "background.png", "X": 0, "Y": 0, "WIDTH": W, "HEIGHT": H}}
    for k, v in (tema.get("static_images") or {}).items():
        if k != "BACKGROUND":
            resimler[k] = v
    tema["static_images"] = resimler

    def gez(d):
        for k, v in list(d.items()):
            if isinstance(v, dict):
                gez(v)
            elif k == "BACKGROUND_IMAGE":
                d[k] = "background.png"

    gez(tema)
    return tema, bg


class SablonSekmesi:
    """Uygulama sinifina karisan (mixin) 'Sablonlar' sekmesi."""

    def _sekme_sablon(self, t):
        self.sablon = None
        self._galeri_kuruldu = False
        satir = ctk.CTkFrame(t, fg_color="transparent")
        satir.pack(fill="x", pady=(6, 0))
        self.sablon_filtre = ctk.CTkSegmentedButton(satir, values=["Hepsi", "Yatay", "Dikey"],
                                                    command=lambda _: self.galeri_doldur())
        self.sablon_filtre.set("Hepsi")
        self.sablon_filtre.pack(side="left")
        self.sablon_ara = ctk.CTkEntry(satir, placeholder_text="Ara…", width=150)
        self.sablon_ara.pack(side="right")
        self.sablon_ara.bind("<KeyRelease>", lambda e: self.galeri_doldur())
        cerceve = ctk.CTkFrame(t, fg_color="transparent")
        cerceve.pack(fill="both", expand=True, pady=6)
        # 134 ayri dugme yerine tek bir tuval: sekme degisimi ve kaydirma hafif kalir
        self.galeri = tk.Canvas(cerceve, bg="#2b2b2b", highlightthickness=0, cursor="hand2")
        kaydirma = ctk.CTkScrollbar(cerceve, command=self.galeri.yview)
        self.galeri.configure(yscrollcommand=kaydirma.set)
        kaydirma.pack(side="right", fill="y")
        self.galeri.pack(side="left", fill="both", expand=True)
        self.galeri.bind("<Button-1>", self._galeri_tikla)
        self.galeri.bind("<Configure>", lambda e: self._galeri_ciz_iste())
        self.galeri.bind("<Enter>", lambda e: self.galeri.bind_all(
            "<MouseWheel>", lambda ev: self.galeri.yview_scroll(-ev.delta // 120 * 2, "units")))
        self.galeri.bind("<Leave>", lambda e: self.galeri.unbind_all("<MouseWheel>"))
        self._galeri_sira = []
        self._galeri_secili = None

        self.sablon_bilgi = ctk.CTkLabel(t, text="Bir şablona tıkla, sağda canlı verilerle göster.",
                                         text_color="gray60", anchor="w", justify="left", wraplength=390)
        self.sablon_bilgi.pack(fill="x")
        satir = ctk.CTkFrame(t, fg_color="transparent")
        satir.pack(fill="x", pady=(4, 0))
        self.sablon_kullan_btn = ctk.CTkButton(satir, text="Bu şablonu kullan", state="disabled",
                                               fg_color="#7c4dff", hover_color="#5e35b1", command=self.sablon_kullan)
        self.sablon_kullan_btn.pack(side="left", fill="x", expand=True)
        self.sablon_kaynak_btn = ctk.CTkButton(satir, text="Kaynak", width=70, state="disabled",
                                               fg_color="gray30", hover_color="gray25", command=self.sablon_kaynak)
        self.sablon_kaynak_btn.pack(side="left", padx=(6, 0))
        ctk.CTkButton(t, text="Önceki tasarımıma geri dön (yedekten)", fg_color="gray30", hover_color="gray25",
                      command=self.yedekten_don).pack(fill="x", pady=(6, 0))

    def galeri_kur(self):
        if self._galeri_kuruldu:
            return
        self._galeri_kuruldu = True
        self._sablonlar = sablon_listesi()
        self._kucuk = {}
        self.galeri_doldur()

    def _kucuk_resim(self, klasor, boyut):
        if klasor in self._kucuk:
            return self._kucuk[klasor]
        try:
            img = Image.open(klasor / "preview.png").convert("RGB")
        except OSError:
            try:
                img = oz.ciz(olcekle(_yukle(klasor), boyut), klasor)[0]
            except Exception:
                img = Image.new("RGB", (160, 107), (40, 40, 40))
        img.thumbnail((170, 112), Image.BILINEAR)
        self._kucuk[klasor] = ImageTk.PhotoImage(img)
        return self._kucuk[klasor]

    def galeri_doldur(self):
        if not self._galeri_kuruldu:
            return
        filtre = self.sablon_filtre.get()
        ara = self.sablon_ara.get().strip().lower()
        self._galeri_sira = [s for s in self._sablonlar
                             if (filtre == "Hepsi" or s[2] == filtre) and (not ara or ara in s[0].lower())]
        self.galeri.yview_moveto(0)
        self._galeri_ciz()
        self._galeri_yukle_i = 0
        self.after(10, self._galeri_resim_yukle)

    def _galeri_hucre(self):
        gen = max(self.galeri.winfo_width(), 200)
        return (gen - 8) / 2, 158

    def _galeri_ciz_iste(self):
        if getattr(self, "_galeri_ciz_bekliyor", False):
            return
        self._galeri_ciz_bekliyor = True
        self.after(60, self._galeri_ciz)

    def _galeri_ciz(self):
        self._galeri_ciz_bekliyor = False
        g = self.galeri
        g.delete("all")
        hw, hh = self._galeri_hucre()
        if not self._galeri_sira:
            g.create_text(10, 10, anchor="nw", text="Sonuç yok.", fill="gray60", font=("Segoe UI", 11))
            g.configure(scrollregion=(0, 0, 1, 1))
            return
        for i, (ad, klasor, yon, tur, boyut) in enumerate(self._galeri_sira):
            x, y = 4 + (i % 2) * hw, 4 + (i // 2) * hh
            secili = klasor == self._galeri_secili
            g.create_rectangle(x + 2, y + 2, x + hw - 2, y + hh - 2, fill="#3a3550" if secili else "#333333",
                               outline="#7c4dff" if secili else "#333333", width=2)
            resim = self._kucuk.get(klasor)
            if resim:
                g.create_image(x + hw / 2, y + 62, image=resim, tags=(f"r{i}",))
            else:
                g.create_text(x + hw / 2, y + 62, text="…", fill="gray50", tags=(f"r{i}",))
            g.create_text(x + hw / 2, y + 128, text=ad[:24], fill="white", font=("Segoe UI", 9, "bold"))
            g.create_text(x + hw / 2, y + 144, text=f"{tur} · {yon}", fill="gray60", font=("Segoe UI", 8))
        g.configure(scrollregion=(0, 0, hw * 2 + 8, 8 + ((len(self._galeri_sira) + 1) // 2) * hh))

    def _galeri_resim_yukle(self):
        """Kucuk resimleri parca parca yukle (arayuz donmasin)."""
        liste = self._galeri_sira
        hw, hh = self._galeri_hucre()
        bas = self._galeri_yukle_i
        for i in range(bas, min(bas + 6, len(liste))):
            ad, klasor, yon, tur, boyut = liste[i]
            resim = self._kucuk_resim(klasor, boyut)
            self.galeri.delete(f"r{i}")
            x, y = 4 + (i % 2) * hw, 4 + (i // 2) * hh
            self.galeri.create_image(x + hw / 2, y + 62, image=resim, tags=(f"r{i}",))
        self._galeri_yukle_i = min(bas + 6, len(liste))
        if self._galeri_yukle_i < len(liste) and liste is self._galeri_sira:
            self.after(10, self._galeri_resim_yukle)

    def _galeri_tikla(self, e):
        hw, hh = self._galeri_hucre()
        x, y = self.galeri.canvasx(e.x) - 4, self.galeri.canvasy(e.y) - 4
        i = int(y // hh) * 2 + int(x // hw)
        if 0 <= x < hw * 2 and 0 <= i < len(self._galeri_sira):
            self._galeri_secili = self._galeri_sira[i][1]
            self._galeri_ciz()
            self.sablon_sec(self._galeri_sira[i])

    def sablon_sec(self, s):
        ad, klasor, yon, tur, boyut = s
        t = _yukle(klasor)
        if not t:
            return
        t = olcekle(t, boyut)
        self.sablon = {"ad": ad, "klasor": klasor, "tema": t, "yon": yon, "tur": tur,
                       "kaynak": (t.get("TOPLULUK") or {}).get("kaynak")}
        yazar = t.get("author")
        bilgi = f"{ad}  ·  {tur} · {yon}"
        if yazar:
            bilgi += f"\nYapan: {yazar}"
        if (t.get("TOPLULUK") or {}).get("baslik"):
            bilgi += f"\n“{t['TOPLULUK']['baslik'][:70]}”"
        if boyut == "5":
            bilgi += "\n5 inç ekran için yapılmış, senin ekranına küçültüldü."
        self.sablon_bilgi.configure(text=bilgi, text_color="gray80")
        self.sablon_kullan_btn.configure(state="normal",
                                         text=f"Bu şablonu kullan ({yon.lower()} tasarımımın yerine)")
        self.sablon_kaynak_btn.configure(state="normal" if self.sablon["kaynak"] else "disabled")
        self._arka_anahtar = None
        self.onizle()

    def sablon_kaynak(self):
        if self.sablon and self.sablon.get("kaynak"):
            webbrowser.open(self.sablon["kaynak"])

    def sablon_bitir(self):
        if self.sablon:
            self.sablon = None
            self._galeri_secili = None
            if self._galeri_kuruldu:
                self._galeri_ciz()
            self._arka_anahtar = None
            self.sablon_kullan_btn.configure(state="disabled", text="Bu şablonu kullan")
            self.sablon_kaynak_btn.configure(state="disabled")
            self.sablon_bilgi.configure(text="Bir şablona tıkla, sağda canlı verilerle göster.", text_color="gray60")
            self.onizle()

    def sablon_kullan(self):
        s = self.sablon
        if not s:
            return
        hedef_ad = "Benim-Dikey" if s["yon"] == "Dikey" else "Benim-Yatay"
        if not messagebox.askyesno("Kasa Ekranı", f"{s['yon']} tasarımın “{s['ad']}” şablonuyla değiştirilsin mi?\n\n"
                                   "Şu anki tasarımın yedeklenir, 'Önceki tasarımıma geri dön' ile dönebilirsin."):
            return
        hedef = TEMALAR / hedef_ad
        yedek = YEDEK / time.strftime("%Y-%m-%d_%H-%M-%S") / hedef_ad
        yedek.parent.mkdir(parents=True, exist_ok=True)
        from kasa_ekrani import tema_yaz  # dongusel import olmasin diye burada
        tema_yaz(hedef_ad, self.veri[hedef_ad])  # yedege son hali girsin
        shutil.copytree(hedef, yedek)

        tema, bg = hazirla(s["tema"], s["klasor"])
        for f in hedef.iterdir():
            if f.is_dir():
                shutil.rmtree(f)
            else:
                f.unlink()
        shutil.copytree(s["klasor"], hedef, dirs_exist_ok=True)
        if bg:
            Image.open(s["klasor"] / bg).convert("RGB").save(hedef / "sablon_arka.png")
        from kasa_ekrani import gocur, tema_yaz as yaz
        self.veri[hedef_ad] = gocur(hedef_ad, tema)
        yaz(hedef_ad, self.veri[hedef_ad])
        self.gecmis.clear()  # dosyalar degisti; eski geri alma adimlari gecersiz
        self.sablon_bitir()
        self.yon = s["yon"]
        self.yon_secim.set(self.yon)
        self.secili = None
        self._arka_anahtar = None
        self._kaydedilmedi = True
        self.hepsini_yenile()
        self.bilgi(f"“{s['ad']}” yüklendi. Düzenle sekmesinde istediğin gibi değiştirip Kaydet'e bas.", "#4caf50")

    def yedekten_don(self):
        hedef_ad = self.tema_ad
        yedekler = sorted(YEDEK.glob(f"*/{hedef_ad}"), reverse=True) if YEDEK.exists() else []
        if not yedekler:
            messagebox.showinfo("Kasa Ekranı", f"{self.yon} tasarımın için yedek yok.")
            return
        son = yedekler[0]
        if not messagebox.askyesno("Kasa Ekranı", f"{self.yon} tasarımın {son.parent.name} tarihli yedeğe "
                                                  "döndürülsün mü?"):
            return
        hedef = TEMALAR / hedef_ad
        shutil.rmtree(hedef)
        shutil.copytree(son, hedef)
        shutil.rmtree(son)  # kullanilan yedek silinir; bir oncekine tekrar donulebilir
        from kasa_ekrani import gocur, tema_oku
        self.veri[hedef_ad] = gocur(hedef_ad, tema_oku(hedef_ad))
        self.gecmis.clear()
        self.secili = None
        self._arka_anahtar = None
        self._kaydedilmedi = True
        self.hepsini_yenile()
        self.bilgi("Yedekten geri yüklendi. Ekrana göndermek için Kaydet'e bas.", "#4caf50")
