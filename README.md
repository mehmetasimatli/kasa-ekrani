# Kasa Ekrani: control panel for a PC case display

A desktop app to design and run what a small USB display inside a PC case shows: CPU, GPU, memory,
network and other hardware sensors, in your own layout.

It is built on top of the open-source
[turing-smart-screen-python](https://github.com/mathoudebine/turing-smart-screen-python) library
(version 3.10.0), which talks to the display hardware. The original project's README is kept in
[README-upstream.md](README-upstream.md), and the project stays under its original licence (GPL-3.0,
see [LICENSE](LICENSE)).

## What I added

Everything in [`uygulama/`](uygulama/), plus my own themes and a few tools:

- **Visual layout editor** (`uygulama/kasa_ekrani.py`, customtkinter): drag and drop widgets onto
  the screen, add new gauges, choose fonts, colours and background styles, and undo changes, instead
  of editing YAML theme files by hand
- **Live preview** (`uygulama/onizleme.py`, `uygulama/canli.py`): the editor shows the layout with
  real sensor values, read by a separate helper process (`uygulama/sensor_yardimci.py`) so the UI
  never blocks
- **Template gallery** (`uygulama/sablonlar.py`): 82 community themes collected from the upstream
  project's theme discussions, ready to preview and apply. Only images and layouts were imported;
  code files and custom sensors were left out
- **Safe theme importer** (`tools/topluluk_al.py`): imports community theme archives without running
  any code they contain
- **Freeze detector**: when the UI stalls for more than 0.15 s, it logs where the main thread was at
  that moment, which made slow spots easy to find and fix
- **Two own themes** (`res/themes/Benim-Yatay`, `res/themes/Benim-Dikey`), landscape and portrait
- **Autostart** on Windows through a scheduled task

## Tech

Python, customtkinter, Pillow, psutil, PyYAML

## Running it

```
python -m venv venv
venv\Scripts\pip install -r requirements.txt
venv\Scripts\python uygulama\kasa_ekrani.py
```

Set the display's COM port and hardware revision in `config.yaml` first. The UI text is in Turkish.
