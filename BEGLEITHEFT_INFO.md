# Energie-Architekt — Info für das Begleitheft

Dieses Dokument fasst zusammen, **was die Schülerinnen und Schüler (SuS) im Programm tun**, welche Daten und Annahmen dahinterstehen und welche Lernziele die vier Missionen verfolgen. Es ist als Grundlage für das Begleitheft gedacht — der vollständige Programmcode liegt in `index.html`.

---

## 1. Worum geht es?

Die SuS dimensionieren die Strom- (und optional Wärme-)Versorgung eines typischen deutschen Einfamilienhauses. Sie stellen über Regler/Schalter eine Anlage zusammen und sehen sofort, wie gut sich das Haus damit selbst versorgt (**Autarkiegrad**) und was es **kostet**.

Die Simulation basiert durchgängig auf **echten Messdaten** (keine erfundenen Kurven):
- **Wetter/Erzeugung:** reale Stundendaten für **Bensheim** (bei Darmstadt), Jahr 2019, von Renewables.ninja.
- **Stromverbrauch:** reale gemessene Lastprofile aus dem **WPuQ-Datensatz** (33 Einfamilienhäuser in Niedersachsen, gemittelt).

---

## 2. Was können die SuS einstellen?

| Komponente | Einstellung | Kosten | Technische Grundlage |
|---|---|---|---|
| **Solarzellen (PV)** | 0–25 Panels (Regler) | 3.000 € Grundkosten + 300 €/Panel | je Panel 0,4 kWp, 35° Süd, 14 % Verlust |
| **Klein-Windkraftanlage** | an/aus (1 Turbine) | 4.000 € | Vestas V27, 1,2 kW, 20 m Nabenhöhe |
| **Akku-Batteriespeicher** | 0–15 kWh (Regler) | 600 €/kWh | speichert Eigenstrom für später |
| **Wärmepumpe (Heizung)** | an/aus | 13.000 € (gefördert; nur in Mission 4 als Investition) | ersetzt Gasheizung; erhöht Stromverbrauch stark |

**Wichtiger Zusammenhang Solar-Kosten:** Durch die Grundkosten (Wechselrichter, Montage) ist das *erste* Panel teuer (3.300 €), jedes weitere günstig (300 €). Das lehrt den **Skaleneffekt**: eine Mini-Anlage lohnt kaum, Ausbauen ist günstig pro Panel.

**Erzeugung pro Einheit übers Jahr (zur Einordnung):**
- 1 Solar-Panel: ca. **460 kWh/Jahr**
- 1 Windturbine: ca. **990 kWh/Jahr**

**Verbrauch des Modellhauses übers Jahr:**
- Haushalt: ca. **3.040 kWh/Jahr** (entspricht dem Durchschnitt im WPuQ-Datensatz, ~2.829 kWh)
- Wärmepumpe (zusätzlich): ca. **5.382 kWh/Jahr** Strom

---

## 3. Die zentrale Kennzahl: Autarkiegrad

Der **Autarkiegrad** gibt an, welcher Anteil des Verbrauchs durch die eigene Anlage gedeckt wird (direkt oder über den Akku). Der Rest wird aus dem Netz zugekauft.

- 100 % = komplett selbstversorgt
- 0 % = alles aus dem Netz

Dazu wird ein **Tagesverlauf-Diagramm** gezeigt: Verbrauch, Erzeugung und Akkuladung über 24 Stunden.

---

## 4. Die vier Missionen

Die ersten drei Missionen sind **einzelne, repräsentative Wetter-Tage** (echte Tage aus 2019). Der Akku startet morgens leer. Ziel: möglichst hohe Autarkie bei begrenztem Budget (**15.000 €**).

### ☀️ Mission 1 — Sonniger Sommertag (10.07.2019)
- Viel Sonne, kaum Wind.
- **Lektion:** Solar ist im Sommer die beste Quelle; abends hilft ein Akku, den Tagstrom in die Nacht zu retten.
- Max. erreichbare Autarkie (im Budget, ohne WP): **~84 %**

### 💨 Mission 2 — Turbulenter Herbststurm (28.11.2019)
- Wenig Sonne, aber kräftiger Wind.
- **Lektion:** Jetzt trägt die Windturbine die Hauptlast; Solar bringt wenig.
- Max. erreichbare Autarkie: **100 %** (Wind + kleiner Akku reichen)

### ☁️ Mission 3 — Kalte Dunkelflaute (03.12.2019)
- Kaum Sonne UND kaum Wind — der realistische Extremfall im Winter.
- **Lektion:** Erneuerbare allein reichen an so einem Tag nicht; man bleibt auf das Netz angewiesen. Das ist die ehrliche, wichtige Erkenntnis.
- Max. erreichbare Autarkie: **nur ~51 %**

### 📅 Mission 4 — Der Jahres-Planer (20-Jahres-Perspektive)
- Keine Einzel-Tage mehr, sondern eine **Dimensionierung über das ganze Jahr** (alle 8.760 Stunden werden durchgerechnet, der Akku wird von Tag zu Tag weitergetragen).
- Statt des Tagesverlaufs wird die **Autarkie je Monat** (Jan–Dez) als Balkendiagramm gezeigt — man sieht den Sommer-Hochstand und den Winter-Einbruch.
- Zusätzlich erscheinen:
  - **20-Jahres-Gesamtkosten** (Investition + Stromkosten; Vergleich mit/ohne Anlage)
  - **CO₂-Ersparnis** in zwei Posten (Strom + Wärme)
  - **Wärmepumpen-Schalter** mit Wirtschaftlichkeitsvergleich Gas vs. Wärmepumpe
- Kein Budget-Limit — hier zählt die **cleverste langfristige Investition**.

---

## 5. Wirtschaftlichkeit (nur Mission 4)

Berechnet über **20 Jahre**.

| Parameter | Wert | Quelle |
|---|---|---|
| Strompreis (Netzbezug) | 0,40 €/kWh | dt. Haushaltsschnitt 2025 |
| Einspeisevergütung | 0,08 €/kWh | EEG, kleine PV 2025 |
| Gaspreis | 0,11 €/kWh | dt. Haushaltsschnitt 2025 |
| Gas-Wirkungsgrad | 90 % | Brennwertkessel |
| Wärmepumpe-Anschaffung | 13.000 € | gefördert |

**Zentrale Erkenntnis bei der Wärmepumpe:** Sie lohnt sich wirtschaftlich nur, wenn man genug **eigenen Solarstrom** erzeugt, um ihren hohen Winterbedarf zu decken. Ohne PV ist der teure Netzstrom (40 ct) teurer als die Gaswärme (11 ct), die sie ersetzt. Mit großer PV-Anlage dreht sich die Rechnung ins Plus.

---

## 6. CO₂-Ersparnis (nur Mission 4, zwei Posten)

| Posten | Berechnung | Faktor | Quelle |
|---|---|---|---|
| **Strom** | selbst gedeckter Verbrauch × Netzfaktor | 0,363 kg/kWh | UBA 2024 (dt. Strommix) |
| **Wärme** (nur mit WP) | WP-Strom × Arbeitszahl × Gasfaktor | JAZ 3,5 · 0,201 kg/kWh | vermiedene Gasheizung |

**Lektion:** Die Wärmepumpe spart große Mengen CO₂, weil sie die Gasheizung ersetzt — selbst wenn ihr Strom teils aus dem Netz kommt. Das ist der zentrale Klima-Vorteil.

---

## 7. Technische Annahmen & Vereinfachungen (Transparenz)

- **Arbeitszahl Wärmepumpe (JAZ) = 3,5** (1 kWh Strom → 3,5 kWh Wärme) — bewusst eher konservativ.
- **Akku:** verlustfrei angenommen (keine Lade-/Entladeverluste, keine Alterung). In den Tutorials startet er morgens leer; in Mission 4 wird der Ladestand übers Jahr fortgeschrieben, beginnend leer am 1. Januar.
- **20-Jahres-Rechnung:** Strom- und Gaspreise bleiben konstant (keine Preissteigerung modelliert).
- Die Mission-Tage sind reale Einzeltage; Mission 4 nutzt das vollständige Jahr 2019.

---

## 8. Datenquellen (für Quellenangaben im Heft)

- **Solar-/Winddaten:** Renewables.ninja (basierend auf MERRA-2 / SARAH), Standort Bensheim (49,68 N / 8,62 O), Jahr 2019.
- **Verbrauchsdaten:** Schlemminger, M., Ohrdes, T., Schneider, E., Knoop, M. (2022): *Dataset on electrical single-family house and heat pump load profiles in Germany.* Scientific Data 9:56. Lizenz CC BY 4.0. (Projekt WPuQ, 38 Häuser in Niedersachsen; hier genutzt: 33 Häuser ohne eigene PV, gemittelt.)
- **CO₂-Strommix:** Umweltbundesamt (UBA), Wert für 2024.

---

## 9. Programmdateien (technisch)

- `index.html` — das vollständige Programm (Oberfläche + gesamte Simulationslogik).
- `year_data.js` — 8.760 Stundenwerte Solar/Wind (Bensheim 2019).
- `wpuq_data.js` — 8.760 Stundenwerte Haushalt + Wärmepumpe (WPuQ, gemittelt).
- `fetch_ninja.py`, `fetch_wpuq.py` — nur zur einmaligen Datenbeschaffung, nicht Teil des laufenden Programms.
