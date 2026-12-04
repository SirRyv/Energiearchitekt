#!/usr/bin/env python3
"""
fetch_wpuq.py — Holt ECHTE stündliche Haushalts- und Wärmepumpen-Lastdaten
aus dem WPuQ-Datensatz (Zenodo 5642902) und erzeugt wpuq_data.js für das Spiel.

Quelle: Schlemminger et al. 2022, "Dataset on electrical single-family house
and heat pump load profiles in Germany", Scientific Data 9:56 (CC BY 4.0).

Wir nehmen das räumlich AGGREGIERTE Profil (alle Haushalte gemittelt) ->
ein "typisches" Einfamilienhaus, ohne Macken einzelner Haushalte.

------------------------------------------------------------------------
VORAUSSETZUNGEN (in Colab alles schon vorhanden bzw. 1 pip install)
------------------------------------------------------------------------
    pip install h5py requests numpy

------------------------------------------------------------------------
ABLAUF (2 Schritte, weil wir die Dateistruktur erst sehen müssen)
------------------------------------------------------------------------
SCHRITT 1 (Diagnose):  python fetch_wpuq.py --inspect
    -> listet die Zenodo-Dateien, lädt die passende 60-min-Datei,
       und druckt die INNERE HDF5-Struktur (Gruppen/Datensätze).
    Schick mir diese Ausgabe - dann stelle ich Schritt 2 genau ein.

SCHRITT 2 (Extraktion): python fetch_wpuq.py
    -> extrahiert Haushalt + Wärmepumpe (aggregiert), Jahr 2019, stündlich,
       und schreibt wpuq_data.js (committen wie year_data.js).
------------------------------------------------------------------------
"""

import os
import sys
import json

try:
    import requests
except ImportError:
    sys.exit("Bitte zuerst: pip install requests h5py numpy")

ZENODO_RECORD = "5642902"
YEAR = 2019

# Diese Pfade werden nach dem Diagnose-Schritt (--inspect) gesetzt.
# Platzhalter - wir füllen sie, sobald wir die echte Struktur kennen.
HH_PATH = None      # z.B. "NO_PV/SUBSTATION/..." oder "SFH.../HOUSEHOLD/..."
HP_PATH = None
VALUE_COLUMN = None  # z.B. "P_TOT" (Wirkleistung gesamt)


# ======================================================================
# 1. ZENODO-DATEILISTE HOLEN + PASSENDE 60-MIN-DATEI WÄHLEN
# ======================================================================
def list_zenodo_files():
    url = f"https://zenodo.org/api/records/{ZENODO_RECORD}"
    r = requests.get(url, timeout=60)
    if r.status_code != 200:
        sys.exit(f"Zenodo-API Fehler {r.status_code}: {r.text[:200]}")
    data = r.json()
    files = []
    for f in data.get("files", []):
        # Zenodo-API-Felder können je nach Version variieren
        key = f.get("key") or f.get("filename") or ""
        size = f.get("size") or f.get("filesize") or 0
        link = (f.get("links", {}) or {}).get("self") \
            or (f.get("links", {}) or {}).get("download") \
            or f.get("download", "")
        files.append({"name": key, "size": size, "url": link})
    return files


def pick_file(files):
    """Wählt die 2019-Datei mit 60-min-Auflösung, bevorzugt die
    räumlich aggregierte ('spatial'), sonst die kleinste passende."""
    def score(f):
        n = f["name"].lower()
        s = 0
        if "2019" in n: s += 100
        if "60min" in n or "60_min" in n or "1h" in n: s += 50
        if "spatial" in n or "aggreg" in n: s += 40
        # kleinere Datei bevorzugen (Tie-Breaker)
        return s
    cands = [f for f in files if f["name"].lower().endswith((".hdf5", ".h5"))]
    if not cands:
        cands = files
    cands.sort(key=lambda f: (score(f), -(f["size"] or 0)), reverse=True)
    return cands


def human(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


def download(url, name):
    here = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(here, name)
    if os.path.exists(path) and os.path.getsize(path) > 0:
        print(f"  (bereits vorhanden: {name}, {human(os.path.getsize(path))})")
        return path
    print(f"  Lade {name} ... (kann einige Minuten dauern)")
    with requests.get(url, stream=True, timeout=600) as r:
        r.raise_for_status()
        total = int(r.headers.get("content-length", 0))
        done = 0
        with open(path, "wb") as fh:
            for chunk in r.iter_content(chunk_size=1 << 20):
                fh.write(chunk)
                done += len(chunk)
                if total:
                    pct = done / total * 100
                    print(f"\r  ... {human(done)} / {human(total)} ({pct:.0f}%)", end="")
        print()
    return path


# ======================================================================
# 2. HDF5-STRUKTUR ANZEIGEN (Diagnose)
# ======================================================================
def inspect_hdf5(path, max_lines=400):
    import h5py
    print(f"\n=== HDF5-Struktur von {os.path.basename(path)} ===")
    count = [0]

    def visit(name, obj):
        if count[0] >= max_lines:
            return
        import h5py as _h5
        if isinstance(obj, _h5.Dataset):
            cols = ""
            try:
                if obj.dtype.names:
                    cols = "  Spalten: " + ", ".join(obj.dtype.names)
            except Exception:
                pass
            print(f"[DATASET] {name}  shape={obj.shape} dtype={obj.dtype}{cols}")
        else:
            print(f"[GRUPPE ] {name}/")
        count[0] += 1

    with h5py.File(path, "r") as f:
        f.visititems(visit)
    print(f"=== Ende (max {max_lines} Zeilen) ===")
    print("\nSchick mir diese Ausgabe. Ich sage dir dann die genauen Pfade\n"
          "für HH_PATH / HP_PATH / VALUE_COLUMN für Schritt 2.")


# ======================================================================
# 3. EXTRAKTION (Schritt 2 - erst nach Diagnose aktiv)
# ======================================================================
def extract_series(path):
    import h5py
    import numpy as np

    if not HH_PATH or not HP_PATH:
        sys.exit("HH_PATH/HP_PATH sind noch nicht gesetzt. Zuerst --inspect laufen "
                 "lassen und mir die Struktur schicken.")

    def read_node(f, node_path):
        ds = f[node_path]
        arr = ds[()]
        # Zeitstempel = erste Spalte (UNIX-Sekunden), Wert = VALUE_COLUMN
        if arr.dtype.names:
            names = arr.dtype.names
            tcol = names[0]
            vcol = VALUE_COLUMN if (VALUE_COLUMN in names) else names[1]
            t = np.array(arr[tcol], dtype="int64")
            v = np.array(arr[vcol], dtype="float64")
        else:
            # 2D-Array: Spalte 0 = Zeit, Spalte 1.. = Werte
            t = arr[:, 0].astype("int64")
            v = arr[:, 1].astype("float64")
        return t, v

    with h5py.File(path, "r") as f:
        t_hh, v_hh = read_node(f, HH_PATH)
        t_hp, v_hp = read_node(f, HP_PATH)

    # In stündliche kWh für 2019 umwandeln (W -> kWh bei 1h = /1000)
    def to_year_hours(t, v):
        import datetime as _dt
        out = {}
        for ts, val in zip(t, v):
            d = _dt.datetime.utcfromtimestamp(int(ts))
            if d.year != YEAR:
                continue
            key = (d.month, d.day, d.hour)
            # W -> kWh (1h-Schritt). Falls Werte schon kW sind, später anpassen.
            out[key] = float(val) / 1000.0
        # lückenlose 8760-Reihe bauen
        import calendar
        hours = []
        for month in range(1, 13):
            for day in range(1, calendar.monthrange(YEAR, month)[1] + 1):
                for h in range(24):
                    hours.append(round(abs(out.get((month, day, h), 0.0)), 4))
        return hours

    hh = to_year_hours(t_hh, v_hh)
    hp = to_year_hours(t_hp, v_hp)
    return hh, hp


def write_js(hh, hp):
    here = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(here, "wpuq_data.js")
    with open(path, "w", encoding="utf-8") as f:
        f.write("// === Echte Haushalts-/WP-Lastdaten 2019 (WPuQ, aggregiert) ===\n")
        f.write(f"// Quelle: Schlemminger et al. 2022, Scientific Data 9:56 (CC BY 4.0)\n")
        f.write(f"// {len(hh)} Stunden | Haushalt {sum(hh):.0f} kWh/Jahr | "
                f"Wärmepumpe {sum(hp):.0f} kWh/Jahr\n")
        f.write("const HOUSEHOLD_YEAR = [" + ",".join(f"{v:g}" for v in hh) + "];\n")
        f.write("const HEATPUMP_YEAR = ["  + ",".join(f"{v:g}" for v in hp)  + "];\n")
    return path


# ======================================================================
# MAIN
# ======================================================================
def main():
    inspect_mode = "--inspect" in sys.argv

    print(f"WPuQ-Datensatz (Zenodo {ZENODO_RECORD}), Jahr {YEAR}\n")
    print("1) Hole Dateiliste von Zenodo ...")
    files = list_zenodo_files()
    ranked = pick_file(files)

    print(f"\nGefundene Dateien ({len(files)}):")
    for f in files:
        print(f"   - {f['name']}  ({human(f['size'] or 0)})")

    chosen = ranked[0]
    print(f"\n==> Gewählte Datei: {chosen['name']}  ({human(chosen['size'] or 0)})")
    if not chosen["url"]:
        sys.exit("Kein Download-Link gefunden - bitte Ausgabe oben schicken.")

    path = download(chosen["url"], chosen["name"])

    if inspect_mode:
        inspect_hdf5(path)
        return

    print("\n2) Extrahiere Haushalt + Wärmepumpe ...")
    hh, hp = extract_series(path)
    out = write_js(hh, hp)
    print("\n" + "=" * 70)
    print(f"FERTIG! Geschrieben: {os.path.basename(out)}")
    print(f"   Haushalt {sum(hh):.0f} kWh/Jahr | Wärmepumpe {sum(hp):.0f} kWh/Jahr")
    print("   (Erwartung lt. Paper: ~2829 bzw. ~4993 kWh/Jahr)")
    print("=" * 70)
    print("Committe wpuq_data.js wie year_data.js und ich baue es ein.")


if __name__ == "__main__":
    main()
