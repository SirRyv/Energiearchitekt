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

# Struktur (aus --inspect bekannt):
#   NO_PV/SFH{n}/HOUSEHOLD/table  und  NO_PV/SFH{n}/HEATPUMP/table
#   Spalten: index (UNIX-Sekunden), ..., P_TOT (Wirkleistung gesamt in W)
# Wir MITTELN über alle NO_PV-Haushalte (aggregiertes "typisches" Haus).
VALUE_COLUMN = "P_TOT"
TOP_GROUP = "NO_PV"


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
    """Mittelt P_TOT über ALLE NO_PV-Haushalte -> aggregiertes Jahresprofil.
    Rückgabe: (household_kwh[8760], heatpump_kwh[8760])."""
    import h5py
    import numpy as np

    def read_ptot(f, node_path):
        """Liest index (Zeit) und P_TOT (W) eines Tabellen-Knotens."""
        arr = f[node_path][()]
        names = arr.dtype.names
        t = np.array(arr[names[0]], dtype="int64")          # index = UNIX-Sekunden
        if VALUE_COLUMN not in names:
            return None, None
        v = np.array(arr[VALUE_COLUMN], dtype="float64")    # P_TOT in W
        return t, v

    def to_year_grid(t, v):
        """Legt Werte auf ein festes 8760-h-Raster (2019) als kWh (W/1000)."""
        import datetime as _dt
        grid = [np.nan] * 8760
        base = _dt.datetime(YEAR, 1, 1)
        for ts, val in zip(t, v):
            d = _dt.datetime.utcfromtimestamp(int(ts))
            if d.year != YEAR:
                continue
            idx = int((d - base).total_seconds() // 3600)
            if 0 <= idx < 8760:
                # abs(): seltene negative Messartefakte neutralisieren
                grid[idx] = abs(float(val)) / 1000.0
        return grid

    hh_stack, hp_stack, houses = [], [], []
    with h5py.File(path, "r") as f:
        grp = f[TOP_GROUP]
        for house in grp.keys():                 # SFH3, SFH4, ...
            hh_node = f"{TOP_GROUP}/{house}/HOUSEHOLD/table"
            hp_node = f"{TOP_GROUP}/{house}/HEATPUMP/table"
            if hh_node not in f or hp_node not in f:
                continue
            t_hh, v_hh = read_ptot(f, hh_node)
            t_hp, v_hp = read_ptot(f, hp_node)
            if v_hh is None or v_hp is None:
                continue
            hh_stack.append(to_year_grid(t_hh, v_hh))
            hp_stack.append(to_year_grid(t_hp, v_hp))
            houses.append(house)

    print(f"   Aggregiere {len(houses)} Haushalte: {', '.join(houses)}")

    # Pro Stunde über alle Häuser mitteln (NaN ignorieren -> füllt Lücken)
    hh_arr = np.array(hh_stack)   # shape (n_houses, 8760)
    hp_arr = np.array(hp_stack)
    hh_mean = np.nanmean(hh_arr, axis=0)
    hp_mean = np.nanmean(hp_arr, axis=0)
    # verbleibende NaN (Stunde, in der ALLE fehlten) -> 0
    hh_mean = np.nan_to_num(hh_mean, nan=0.0)
    hp_mean = np.nan_to_num(hp_mean, nan=0.0)

    hh = [round(float(x), 4) for x in hh_mean]
    hp = [round(float(x), 4) for x in hp_mean]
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
