#!/usr/bin/env python3
"""
fetch_ninja.py — Holt echte Stunden-Daten von Renewables.ninja für den
"Energie-Architekt" Simulator und gibt einen fertigen JS-Block zum Einfügen
in index.html aus.

Standort: Bensheim (bei Darmstadt)
Erzeugt:  - kWh pro Solar-Panel (0,4 kWp) und Stunde
          - kWh pro Klein-Windturbine und Stunde
für je einen repräsentativen Sommer-, Herbst- und Wintertag.

------------------------------------------------------------------------
VORAUSSETZUNGEN
------------------------------------------------------------------------
1. Python 3.8+  und das Paket "requests":
       pip install requests

2. Einen kostenlosen API-Token von https://www.renewables.ninja
   (Konto anlegen -> Profilseite -> "API token").

   Den Token NICHT in dieses Skript schreiben. Stattdessen als
   Umgebungsvariable setzen:

       # Linux / macOS
       export NINJA_TOKEN="dein_token_hier"

       # Windows (PowerShell)
       $env:NINJA_TOKEN = "dein_token_hier"

   (Alternativ legst du eine Datei "ninja_token.txt" neben dieses Skript,
    die nur den Token enthält. Diese Datei dann NICHT ins Git einchecken!)

------------------------------------------------------------------------
BENUTZUNG
------------------------------------------------------------------------
    python fetch_ninja.py

Das Skript ruft die API auf, extrahiert die drei Tage und druckt am Ende
einen JS-Block. Diesen kopierst du in index.html (siehe Anleitung unten
in der Ausgabe).
------------------------------------------------------------------------
"""

import os
import sys
import json

try:
    import requests
except ImportError:
    sys.exit("Fehlt das Paket 'requests'. Bitte installieren mit:  pip install requests")


# ======================================================================
# 1. KONFIGURATION  (bei Bedarf hier anpassen)
# ======================================================================

# Standort Bensheim bei Darmstadt
LAT = 49.68
LON = 8.62

# Datenjahr. Renewables.ninja deckt ca. 1980-2019 (MERRA-2) ab.
# 2019 ist ein guter, aktueller Standardwert.
YEAR = 2019

# --- Solar-Anlage: EIN Panel ---
SOLAR_CAPACITY_KWP = 0.4      # 0,4 kWp pro Panel (~400 Wp Modul)
SOLAR_TILT = 35               # Neigung in Grad
SOLAR_AZIM = 180              # Ausrichtung: 180 = Süden
SOLAR_SYSTEM_LOSS = 0.14      # 14 % Systemverluste

# --- Wind-Anlage: EINE Klein-Windturbine ---
# Renewables.ninja braucht Nabenhöhe + Turbinenmodell.
# Für eine kleine Anlage passt eine niedrige Nabenhöhe.
WIND_CAPACITY_KW = 1.2        # Nennleistung der Turbine (kW) -> Skalierung
WIND_HEIGHT_M = 20            # Nabenhöhe in Metern (klein)
WIND_TURBINE_MODEL = "Vestas V27 225"  # Modell aus der ninja-Turbinenliste

# --- Die drei repräsentativen Tage (Monat, Tag) ---
# Sommer: sonnig | Herbst: windig | Winter: Dunkelflaute
MISSION_DAYS = {
    "sommer": (6, 21),   # 21. Juni  - langer, sonniger Tag
    "herbst": (10, 28),  # 28. Oktober - typisch windig/bewölkt
    "winter": (12, 15),  # 15. Dezember - wenig Sonne, wenig Wind
}

API_BASE = "https://www.renewables.ninja/api"


# ======================================================================
# 2. TOKEN LADEN  (aus Umgebungsvariable oder lokaler Datei)
# ======================================================================
def load_token():
    tok = os.environ.get("NINJA_TOKEN", "").strip()
    if tok:
        return tok
    here = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(here, "ninja_token.txt")
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            tok = f.read().strip()
        if tok:
            return tok
    sys.exit(
        "Kein API-Token gefunden.\n"
        "Setze die Umgebungsvariable NINJA_TOKEN oder lege eine Datei\n"
        "'ninja_token.txt' neben dieses Skript (nur der Token als Inhalt)."
    )


# ======================================================================
# 3. API-AUFRUFE
# ======================================================================
def make_session(token):
    s = requests.Session()
    s.headers = {"Authorization": "Token " + token}
    return s


def fetch_solar(session):
    """Holt ein Jahr Stunden-Daten für EIN 0,4-kWp-Panel.
    Rückgabe: dict  'YYYY-MM-DD HH:MM' -> kWh in dieser Stunde."""
    url = API_BASE + "/data/pv"
    params = {
        "lat": LAT,
        "lon": LON,
        "date_from": f"{YEAR}-01-01",
        "date_to": f"{YEAR}-12-31",
        "dataset": "merra2",
        "capacity": SOLAR_CAPACITY_KWP,   # kWp
        "system_loss": SOLAR_SYSTEM_LOSS,
        "tracking": 0,
        "tilt": SOLAR_TILT,
        "azim": SOLAR_AZIM,
        "format": "json",
    }
    print("  -> Rufe Solar-Daten ab ...")
    r = session.get(url, params=params, timeout=120)
    _check(r, "Solar")
    return _to_hourly_kwh(r.json(), "electricity")


def fetch_wind(session):
    """Holt ein Jahr Stunden-Daten für EINE Klein-Windturbine.
    Rückgabe: dict  'YYYY-MM-DD HH:MM' -> kWh in dieser Stunde."""
    url = API_BASE + "/data/wind"
    params = {
        "lat": LAT,
        "lon": LON,
        "date_from": f"{YEAR}-01-01",
        "date_to": f"{YEAR}-12-31",
        "dataset": "merra2",
        "capacity": WIND_CAPACITY_KW,     # kW
        "height": WIND_HEIGHT_M,
        "turbine": WIND_TURBINE_MODEL,
        "format": "json",
    }
    print("  -> Rufe Wind-Daten ab ...")
    r = session.get(url, params=params, timeout=120)
    _check(r, "Wind")
    return _to_hourly_kwh(r.json(), "electricity")


def _check(resp, label):
    if resp.status_code == 429:
        sys.exit(f"[{label}] Zu viele Anfragen (Rate-Limit). Bitte 1 Minute warten "
                 "und erneut starten. (Die kostenlose API erlaubt nur wenige "
                 "Aufrufe pro Minute.)")
    if resp.status_code == 403:
        sys.exit(f"[{label}] Zugriff verweigert (403). Ist der API-Token korrekt?")
    if resp.status_code != 200:
        sys.exit(f"[{label}] API-Fehler {resp.status_code}: {resp.text[:300]}")


def _to_hourly_kwh(payload, col):
    """ninja liefert 'data' als dict Zeitstempel -> Zeile.
    Der Wert 'electricity' ist die mittlere Leistung in kW über die Stunde,
    was bei 1-Stunden-Schritten zahlenmäßig den kWh dieser Stunde entspricht."""
    data = payload.get("data", {})
    out = {}
    for ts, row in data.items():
        # Zeitstempel sehen z.B. so aus: "2019-06-21 12:00"
        key = ts[:16]
        out[key] = float(row.get(col, 0.0))
    return out


# ======================================================================
# 4. EINEN TAG EXTRAHIEREN (24 Stundenwerte)
# ======================================================================
def extract_day(hourly, month, day):
    prefix = f"{YEAR}-{month:02d}-{day:02d} "
    vals = []
    for h in range(24):
        key = prefix + f"{h:02d}:00"
        vals.append(round(hourly.get(key, 0.0), 4))
    return vals


# ======================================================================
# 5. JS-BLOCK ERZEUGEN
# ======================================================================
def js_array(vals):
    return "[" + ", ".join(f"{v:g}" for v in vals) + "]"


def main():
    token = load_token()
    session = make_session(token)

    print(f"Standort: Bensheim  (lat={LAT}, lon={LON}),  Jahr {YEAR}")
    print("Hinweis: Die kostenlose API ist langsam und limitiert "
          "(wenige Aufrufe/Minute). Bitte etwas Geduld.\n")

    solar_year = fetch_solar(session)
    wind_year = fetch_wind(session)

    solar_days = {k: extract_day(solar_year, m, d) for k, (m, d) in MISSION_DAYS.items()}
    wind_days = {k: extract_day(wind_year, m, d) for k, (m, d) in MISSION_DAYS.items()}

    # Rohdaten auch als JSON speichern (zur Sicherheit / zum Nachrechnen)
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "ninja_data.json"), "w", encoding="utf-8") as f:
        json.dump({"solar_kwh_per_panel": solar_days,
                   "wind_kwh_per_turbine": wind_days,
                   "meta": {"lat": LAT, "lon": LON, "year": YEAR,
                            "solar_kwp": SOLAR_CAPACITY_KWP,
                            "wind_kw": WIND_CAPACITY_KW,
                            "turbine": WIND_TURBINE_MODEL,
                            "days": MISSION_DAYS}}, f, indent=2)

    # --- Fertiger JS-Block ---
    print("\n" + "=" * 70)
    print("FERTIG!  Rohdaten gespeichert in: ninja_data.json")
    print("Kopiere den folgenden Block in index.html (siehe Anleitung unten).")
    print("=" * 70 + "\n")

    print("        // === Echte Stunden-Daten (Renewables.ninja, Bensheim) ===")
    print(f"        // Standort lat={LAT}, lon={LON} | Jahr {YEAR}")
    print(f"        // Solar: {SOLAR_CAPACITY_KWP} kWp/Panel, {SOLAR_TILT}° Süd, "
          f"{int(SOLAR_SYSTEM_LOSS*100)}% Verlust")
    print(f"        // Wind:  {WIND_TURBINE_MODEL}, {WIND_CAPACITY_KW} kW, "
          f"{WIND_HEIGHT_M} m Nabenhöhe")
    print("        // Werte = kWh pro Einheit und Stunde")
    print("        const SOLAR_KWH_PER_PANEL = {")
    for k in ("sommer", "herbst", "winter"):
        print(f"            {k}: {js_array(solar_days[k])},")
    print("        };")
    print("        const WIND_KWH_PER_TURBINE = {")
    for k in ("sommer", "herbst", "winter"):
        print(f"            {k}: {js_array(wind_days[k])},")
    print("        };")

    print("\n" + "-" * 70)
    print("TAGESSUMMEN (zur Kontrolle, kWh pro Einheit und Tag):")
    for k in ("sommer", "herbst", "winter"):
        print(f"  {k:7s}  Solar/Panel: {sum(solar_days[k]):5.2f} kWh   "
              f"Wind/Turbine: {sum(wind_days[k]):5.2f} kWh")
    print("-" * 70)


if __name__ == "__main__":
    main()
