#!/usr/bin/env python3
"""
fetch_ninja.py — Holt echte Stunden-Daten von Renewables.ninja für den
"Energie-Architekt" Simulator und gibt einen fertigen JS-Block zum Einfügen
in index.html aus.

Standort: Bensheim (bei Darmstadt)
Erzeugt:  - kWh pro Solar-Panel (0,4 kWp) und Stunde
          - kWh pro Klein-Windturbine und Stunde

Das Skript holt ein ganzes Jahr und schlägt je Mission die 5 am besten
passenden Tage vor:
  - Sommer: Tage mit VIEL Solar
  - Herbst: Tage mit VIEL Wind (Herbststurm)
  - Winter: Tage mit WENIG Solar UND WENIG Wind (echte Dunkelflaute)
Du wählst dann pro Mission einen Tag aus.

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
        "local_time": "true",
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
        "local_time": "true",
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
    """ninja liefert 'data' als dict. Je nach API-Version ist der Schlüssel
    entweder ein Zeitstring ('2019-06-21 12:00') ODER ein Unix-Millisekunden-
    Zeitstempel ('1561118400000'). Außerdem steht die echte Ortszeit oft im
    Feld 'local_time' der Zeile. Diese Funktion kommt mit allen Varianten klar.

    Der Wert 'electricity' ist die mittlere Leistung in kW über die Stunde,
    was bei 1-Stunden-Schritten zahlenmäßig den kWh dieser Stunde entspricht.
    Rückgabe: dict  'YYYY-MM-DD HH:MM' -> kWh."""
    import datetime as _dt

    # Je nach Einstellung steckt die Zeitreihe unter 'data' oder direkt im
    # Wurzel-Objekt (wenn metadata=false). Beides abfangen.
    data = payload.get("data")
    if not data:
        # Fallback: das Wurzel-Objekt selbst als Zeitreihe behandeln,
        # aber bekannte Nicht-Daten-Schlüssel ausfiltern.
        skip = {"metadata", "data"}
        candidate = {k: v for k, v in payload.items() if k not in skip}
        # nur verwenden, wenn die Werte wie Zeilen aussehen (dict oder Zahl)
        if candidate and all(isinstance(v, (dict, int, float)) for v in candidate.values()):
            data = candidate
        else:
            data = {}
    out = {}

    # --- Diagnose: ein Beispiel zeigen, falls etwas nicht passt ---
    sample_keys = list(data.keys())[:2]
    if sample_keys:
        print(f"     (Diagnose: Beispiel-Schlüssel = {sample_keys}, "
              f"Beispiel-Zeile = {data[sample_keys[0]]})")
    else:
        print("     (Diagnose: 'data' ist leer! Rohantwort-Schlüssel: "
              f"{list(payload.keys())})")

    for ts, row in data.items():
        # 1) Zeitstempel bestimmen - bevorzugt 'local_time' aus der Zeile
        tstr = None
        if isinstance(row, dict) and row.get("local_time"):
            tstr = str(row["local_time"])
        else:
            tstr = str(ts)

        # 2) In 'YYYY-MM-DD HH:MM' umwandeln
        key = None
        # a) reiner Zahlen-Zeitstempel (Unix ms oder s)?
        digits = tstr.replace(".", "")
        if digits.isdigit():
            num = int(digits)
            if num > 10_000_000_000:   # Millisekunden
                num = num // 1000
            key = _dt.datetime.utcfromtimestamp(num).strftime("%Y-%m-%d %H:%M")
        else:
            # b) ISO-ähnlicher String: '2019-06-21T12:00:00+0100' o. '2019-06-21 12:00'
            t = tstr.replace("T", " ")
            key = t[:16]  # 'YYYY-MM-DD HH:MM'

        # 3) Messwert holen
        if isinstance(row, dict):
            val = float(row.get(col, 0.0))
        else:
            val = float(row)   # manche Varianten liefern direkt die Zahl

        if key:
            out[key] = val
    return out


# ======================================================================
# 4. EINEN TAG EXTRAHIEREN (24 Stundenwerte)
# ======================================================================
def extract_day(hourly, month, day):
    prefix = f"{YEAR}-{month:02d}-{day:02d} "
    vals = []
    ok = True
    for h in range(24):
        key = prefix + f"{h:02d}:00"
        if key not in hourly:
            ok = False
        vals.append(round(hourly.get(key, 0.0), 4))
    return vals if ok else None


# ======================================================================
# 4b. KANDIDATEN-TAGE JE SZENARIO FINDEN
# ======================================================================
import calendar

# Monatsfenster + gewünschte Eigenschaften je Mission
# score(solar_sum, wind_sum) -> höher ist "besser passend" zur Mission
SEASON_WINDOWS = {
    # Sommer: sonnige Tage -> viel Solar
    "sommer": {"months": [6, 7, 8], "score": lambda s, w: s},
    # Herbst: Herbststurm -> viel Wind
    "herbst": {"months": [10, 11],  "score": lambda s, w: w},
    # Winter: Dunkelflaute -> WENIG Solar UND WENIG Wind (beides niedrig)
    "winter": {"months": [12, 1, 2], "score": lambda s, w: -(s + w)},
}


def find_candidates(solar_year, wind_year, n=5):
    """Für jede Mission die n am besten passenden Tage finden."""
    result = {}
    for mission, cfg in SEASON_WINDOWS.items():
        days = []
        for month in cfg["months"]:
            for day in range(1, calendar.monthrange(YEAR, month)[1] + 1):
                s = extract_day(solar_year, month, day)
                w = extract_day(wind_year, month, day)
                if s is None or w is None:
                    continue  # unvollständige Tage überspringen
                s_sum = sum(s)
                w_sum = sum(w)
                days.append({
                    "date": f"{YEAR}-{month:02d}-{day:02d}",
                    "month": month, "day": day,
                    "solar": s, "wind": w,
                    "solar_sum": round(s_sum, 2), "wind_sum": round(w_sum, 2),
                    "score": cfg["score"](s_sum, w_sum),
                })
        days.sort(key=lambda d: d["score"], reverse=True)
        result[mission] = days[:n]
    return result


# ======================================================================
# 5. JS-BLOCK ERZEUGEN
# ======================================================================
def js_array(vals):
    return "[" + ", ".join(f"{v:g}" for v in vals) + "]"


MISSION_LABELS = {
    "sommer": "Sonniger Sommertag  (Ziel: VIEL Solar)",
    "herbst": "Turbulenter Herbststurm  (Ziel: VIEL Wind)",
    "winter": "Kalte Dunkelflaute  (Ziel: WENIG Solar UND WENIG Wind)",
}

CANDIDATES_PER_MISSION = 5


# ======================================================================
# 6. GANZES JAHR ALS DATEI (für Mission 4: 365-Tage-Simulation)
# ======================================================================
def build_full_year(solar_year, wind_year):
    """Baut lückenlose, chronologische 365*24-Stundenreihen für 2019.
    Fehlende Stunden werden mit 0 gefüllt (kommt bei MERRA-2 praktisch nicht vor).
    Rückgabe: (solar_hours[], wind_hours[]) je 8760 Werte (kWh/Einheit/Stunde)."""
    import datetime as _dt
    solar_hours, wind_hours = [], []
    start = _dt.date(YEAR, 1, 1)
    for doy in range((_dt.date(YEAR, 12, 31) - start).days + 1):
        d = start + _dt.timedelta(days=doy)
        for h in range(24):
            key = f"{YEAR}-{d.month:02d}-{d.day:02d} {h:02d}:00"
            solar_hours.append(round(solar_year.get(key, 0.0), 4))
            wind_hours.append(round(wind_year.get(key, 0.0), 4))
    return solar_hours, wind_hours


def write_year_js(solar_hours, wind_hours):
    """Schreibt die Jahresdaten als committbare JS-Datei year_data.js.
    Diese Datei dann per git push committen - ich lese sie direkt aus."""
    here = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(here, "year_data.js")
    s_sum = sum(solar_hours)
    w_sum = sum(wind_hours)
    with open(path, "w", encoding="utf-8") as f:
        f.write("// === Volle Jahresdaten 2019 (Renewables.ninja, Bensheim) ===\n")
        f.write(f"// {len(solar_hours)} Stunden | Solar/Panel {s_sum:.0f} kWh/Jahr | "
                f"Wind/Turbine {w_sum:.0f} kWh/Jahr\n")
        f.write(f"// Solar: {SOLAR_CAPACITY_KWP} kWp, {SOLAR_TILT}deg Sued | "
                f"Wind: {WIND_TURBINE_MODEL}, {WIND_CAPACITY_KW} kW\n")
        f.write("const SOLAR_YEAR = [" + ",".join(f"{v:g}" for v in solar_hours) + "];\n")
        f.write("const WIND_YEAR = ["  + ",".join(f"{v:g}" for v in wind_hours)  + "];\n")
    return path, s_sum, w_sum


def main():
    token = load_token()
    session = make_session(token)

    print(f"Standort: Bensheim  (lat={LAT}, lon={LON}),  Jahr {YEAR}")
    print("Hinweis: Die kostenlose API ist langsam und limitiert "
          "(wenige Aufrufe/Minute). Bitte etwas Geduld.\n")

    solar_year = fetch_solar(session)
    wind_year = fetch_wind(session)

    cands = find_candidates(solar_year, wind_year, n=CANDIDATES_PER_MISSION)

    # Rohdaten (alle Kandidaten) speichern
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "ninja_candidates.json"), "w", encoding="utf-8") as f:
        json.dump({"candidates": cands,
                   "meta": {"lat": LAT, "lon": LON, "year": YEAR,
                            "solar_kwp": SOLAR_CAPACITY_KWP,
                            "wind_kw": WIND_CAPACITY_KW,
                            "turbine": WIND_TURBINE_MODEL}}, f, indent=2)

    print("\n" + "=" * 72)
    print("FERTIG!  Alle Kandidaten gespeichert in: ninja_candidates.json")
    print(f"Je Mission die besten {CANDIDATES_PER_MISSION} Tage. Suche dir pro Mission")
    print("EINEN Tag aus und schicke mir die Übersicht - ich baue die Daten dann ein.")
    print("=" * 72)

    for mission in ("sommer", "herbst", "winter"):
        print(f"\n########## MISSION: {mission.upper()}  -  {MISSION_LABELS[mission]} ##########\n")
        print(f"{'#':>2}  {'Datum':<12} {'Solar/Panel':>12} {'Wind/Turbine':>13}")
        print("  " + "-" * 42)
        for i, d in enumerate(cands[mission], 1):
            print(f"{i:>2}  {d['date']:<12} {d['solar_sum']:>10.2f} kWh {d['wind_sum']:>11.2f} kWh")

        print("\n   Fertige JS-Arrays (falls du einen Tag direkt nennst):")
        for i, d in enumerate(cands[mission], 1):
            print(f"   [{i}] {d['date']}")
            print(f"       solar: {js_array(d['solar'])}")
            print(f"       wind:  {js_array(d['wind'])}")

    # --- Volles Jahr für Mission 4 schreiben ---
    solar_hours, wind_hours = build_full_year(solar_year, wind_year)
    path, s_sum, w_sum = write_year_js(solar_hours, wind_hours)

    print("\n" + "=" * 72)
    print("ZUSÄTZLICH: Volle Jahresdaten (365 Tage) geschrieben nach:")
    print(f"   {os.path.basename(path)}")
    print(f"   {len(solar_hours)} Stunden | Solar/Panel {s_sum:.0f} kWh/Jahr | "
          f"Wind/Turbine {w_sum:.0f} kWh/Jahr")
    print("=" * 72)
    print("\nNÄCHSTER SCHRITT für die 365-Tage-Simulation (Mission 4):")
    print("Committe year_data.js in Colab mit diesen Zeilen:")
    print("   !cd Energiearchitekt && git add -f year_data.js \\")
    print("     && git -c user.email=you@example.com -c user.name=you \\")
    print("        commit -m 'Add full-year ninja data' && git push")
    print("(oder lade die Datei herunter und schick sie mir). Ich baue sie dann ein.")
    print("=" * 72)


if __name__ == "__main__":
    main()
