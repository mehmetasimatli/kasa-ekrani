# GitHub "Themes" tartismalarindan indirilen zip'lerden 3.5" temalari guvenli sekilde ice alir.
# Kod dosyalari (.py/.dll/.exe...) ASLA alinmaz; sadece theme.yaml, resimler ve yazi tipleri.
# Kullanim: venv\Scripts\python.exe -I tools\topluluk_al.py <zip_klasoru> <zipler.json>
import json
import posixpath
import re
import shutil
import sys
import zipfile
from pathlib import Path

import yaml

KOK = Path(__file__).resolve().parent.parent
TEMALAR = KOK / "res" / "themes"
FONTLAR = KOK / "res" / "fonts"
sys.path.insert(0, str(KOK / "uygulama"))
import onizleme as oz  # noqa: E402

RESIM_UZ = (".png", ".jpg", ".jpeg", ".gif", ".bmp")
FONT_UZ = (".ttf", ".otf")
YEDEK_FONT = "roboto-mono/RobotoMono-Bold.ttf"


def guvenli_ad(s):
    s = re.sub(r"[^\w\-. ()]+", "", s, flags=re.UNICODE).strip(" .")
    return s[:60] or "tema"


def gez(d, f):
    if isinstance(d, dict):
        for k, v in list(d.items()):
            f(d, k, v)
            gez(v, f)


def al(zip_yolu, bilgi, sonuc):
    with zipfile.ZipFile(zip_yolu) as z:
        uyeler = [m for m in z.namelist() if not m.endswith("/") and "__MACOSX" not in m]
        # zip icindeki yazi tipleri (ad -> uye)
        fontlar = {posixpath.basename(m).lower(): m for m in uyeler if m.lower().endswith(FONT_UZ)}
        for tema_uye in [m for m in uyeler if posixpath.basename(m).lower() == "theme.yaml"]:
            kok = posixpath.dirname(tema_uye)
            try:
                tema = yaml.safe_load(z.read(tema_uye).decode("utf-8", errors="replace"))
            except yaml.YAMLError:
                sonuc.append(("ATLANDI (bozuk yaml)", tema_uye))
                continue
            if not isinstance(tema, dict) or "display" not in tema:
                sonuc.append(("ATLANDI (tema degil)", tema_uye))
                continue
            boyut = str(tema["display"].get("DISPLAY_SIZE", '3.5"')).replace("'", '"')
            if not boyut.startswith("3.5"):
                sonuc.append((f"ATLANDI ({boyut})", tema_uye))
                continue
            tema["display"]["DISPLAY_SIZE"] = '3.5"'
            if tema["display"].get("DISPLAY_ORIENTATION") not in ("portrait", "landscape"):
                tema["display"]["DISPLAY_ORIENTATION"] = "portrait"

            ad = guvenli_ad(posixpath.basename(kok) or Path(bilgi["dosya"]).stem)
            hedef = TEMALAR / f"Topluluk - {ad}"
            n = 2
            while hedef.exists():
                hedef = TEMALAR / f"Topluluk - {ad} {n}"
                n += 1
            hedef.mkdir(parents=True)

            # resimler: sadece bu temanin klasorundekiler, yol disina cikmadan
            for m in uyeler:
                if not m.lower().endswith(RESIM_UZ) or (kok and not m.startswith(kok + "/")):
                    continue
                goreli = posixpath.normpath(m[len(kok) + 1:] if kok else m)
                if goreli.startswith("..") or posixpath.isabs(goreli):
                    continue
                cikti = hedef / Path(*goreli.split("/"))
                cikti.parent.mkdir(parents=True, exist_ok=True)
                cikti.write_bytes(z.read(m))

            # yazi tipleri: eksikse zipten al, yoksa yedek fonta cevir
            eksik_font = set()

            def font_duzelt(d, k, v):
                if k in ("FONT", "AXIS_FONT") and isinstance(v, str):
                    if (FONTLAR / v).exists():
                        return
                    b = posixpath.basename(v.replace("\\", "/")).lower()
                    if b in fontlar:
                        yeni = f"topluluk/{posixpath.basename(fontlar[b])}"
                        (FONTLAR / "topluluk").mkdir(exist_ok=True)
                        if not (FONTLAR / yeni).exists():
                            (FONTLAR / yeni).write_bytes(z.read(fontlar[b]))
                        d[k] = yeni
                    else:
                        eksik_font.add(v)
                        d[k] = YEDEK_FONT

            gez(tema, font_duzelt)

            # kod gerektiren ozel sensorler: cikar (ekran programini cokertir)
            if isinstance(tema.get("STATS"), dict):
                tema["STATS"].pop("CUSTOM", None)

            # eksik resim referanslari
            for k in list((tema.get("static_images") or {})):
                v = tema["static_images"][k]
                if not isinstance(v, dict) or not v.get("PATH") or not (hedef / v["PATH"]).exists():
                    tema["static_images"].pop(k)

            def resim_duzelt(d, k, v):
                if k == "BACKGROUND_IMAGE" and isinstance(v, str) and not (hedef / v).exists():
                    d.pop(k)
                    d.setdefault("BACKGROUND_COLOR", "0, 0, 0")

            gez(tema, resim_duzelt)

            # bos yazilar ekran programini cokertir
            for k in list((tema.get("static_text") or {})):
                if not str((tema["static_text"][k] or {}).get("TEXT", "")).strip():
                    tema["static_text"].pop(k)

            tema["TOPLULUK"] = {"baslik": bilgi["baslik"], "kaynak":
                                f"https://github.com/mathoudebine/turing-smart-screen-python/discussions/{bilgi['no']}",
                                "begeni": bilgi["oy"]}
            try:
                img, _ = oz.ciz(yaml.safe_load(yaml.safe_dump(tema)), hedef)
                if not (hedef / "preview.png").exists():
                    img.save(hedef / "preview.png")
            except Exception as e:
                shutil.rmtree(hedef)
                sonuc.append((f"ATLANDI (cizilemedi: {e})", tema_uye))
                continue
            (hedef / "theme.yaml").write_text(
                f"# Topluluk temasi: {bilgi['baslik']}\n# Kaynak: {tema['TOPLULUK']['kaynak']}\n"
                + yaml.safe_dump(tema, sort_keys=False, allow_unicode=True, width=200), encoding="utf-8")
            not_ = f" (eksik font yerine Roboto: {', '.join(sorted(eksik_font))[:60]})" if eksik_font else ""
            sonuc.append(("ALINDI" + not_, hedef.name))


def main():
    zip_klasoru, liste = Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    sonuc = []
    for i, bilgi in enumerate(liste):
        z = zip_klasoru / f"{i:02d}.zip"
        if not z.exists():
            continue
        try:
            al(z, bilgi, sonuc)
        except (zipfile.BadZipFile, OSError) as e:
            sonuc.append((f"ATLANDI ({e})", z.name))
    for durum, ad in sonuc:
        print(durum, "|", ad)
    print("TOPLAM ALINAN:", sum(1 for d, _ in sonuc if d.startswith("ALINDI")))


if __name__ == "__main__":
    main()
