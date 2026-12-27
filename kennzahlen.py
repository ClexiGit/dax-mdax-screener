"""Rechnet die fünf Kennzahlen aus und vergibt Punkte im Branchenvergleich."""

import pandas as pd

# Für jede Kennzahl: Ist ein hoher Wert gut (True) oder ein niedriger (False)?
HOCH_IST_GUT = {
    "roce": True,            # Kapitalrendite
    "marge": True,           # EBIT-Marge
    "wachstum": True,        # Umsatzwachstum pro Jahr
    "verschuldung": False,   # Nettoschulden / EBITDA
    "ev_ebit": False,        # Unternehmenswert / EBIT
}

# So stark zählt jeder Block in der Gesamtnote (Summe = 1).
GEWICHTE = {"qualitaet": 0.5, "soliditaet": 0.2, "preis": 0.3}

SCHLECHTESTER_WERT = float("inf")


def berechne_kennzahlen(zahlen):
    """Macht aus den Rohzahlen einer Firma (ein Dictionary) die fünf Kennzahlen."""
    umsaetze = zahlen["umsaetze"]   # neuestes Jahr zuerst
    ebit = zahlen["ebit"]
    ebitda = zahlen["ebitda"]

    # Kapitalrendite: Gewinn im Verhältnis zum langfristig gebundenen Kapital
    kapital = zahlen["bilanzsumme"] - zahlen["kurzfristige_schulden"]
    roce = ebit / kapital

    # EBIT-Marge: So viel bleibt von jedem Euro Umsatz übrig
    marge = ebit / umsaetze[0]

    # Schutz vor Datenfehlern: Mehr als 100 % Marge oder Rendite kann nicht stimmen.
    if abs(marge) > 1 or abs(roce) > 1:
        raise ValueError(f"unplausible Zahlen (Marge {marge:.0%}, Kapitalrendite {roce:.0%})")

    # Durchschnittliches Umsatzwachstum pro Jahr
    jahre = len(umsaetze) - 1
    if jahre >= 1:
        wachstum = (umsaetze[0] / umsaetze[-1]) ** (1 / jahre) - 1
    else:
        wachstum = None

    # Verschuldung: So viele Jahre müsste die Firma ihr EBITDA in die Tilgung stecken.
    nettoschulden = zahlen["schulden"] - zahlen["bargeld"]
    if nettoschulden <= 0:
        verschuldung = 0.0                  # mehr Geld auf dem Konto als Schulden
    elif ebitda > 0:
        verschuldung = nettoschulden / ebitda
    else:
        verschuldung = SCHLECHTESTER_WERT   # Schulden, aber kein Gewinn zum Tilgen

    # Bewertung: Preis der ganzen Firma im Verhältnis zum Gewinn
    firmenwert = zahlen["boersenwert"] + nettoschulden + zahlen["minderheiten"]
    ev_ebit = firmenwert / ebit if ebit > 0 else SCHLECHTESTER_WERT

    return {
        "roce": roce,
        "marge": marge,
        "wachstum": wachstum,
        "verschuldung": verschuldung,
        "ev_ebit": ev_ebit,
    }


def punkte_in_branche(werte, hoch_ist_gut):
    """Beste Firma der Branche = 100 Punkte, schlechteste = 0, der Rest gleichmäßig dazwischen."""
    anzahl = werte.notna().sum()
    if anzahl < 2:
        return werte.where(werte.isna(), 50.0)   # ohne Vergleich: neutral
    platz = werte.rank(ascending=hoch_ist_gut)    # 1 = schlechteste Firma
    return (platz - 1) / (anzahl - 1) * 100


def erstelle_rangliste(tabelle):
    """Ergänzt Punkte, Gesamtnote und Rang. Die beste Firma steht oben."""
    tabelle = tabelle.dropna(subset=list(HOCH_IST_GUT)).copy()

    for kennzahl, hoch_ist_gut in HOCH_IST_GUT.items():
        tabelle["punkte_" + kennzahl] = tabelle.groupby("branche")[kennzahl].transform(
            punkte_in_branche, hoch_ist_gut=hoch_ist_gut
        )

    tabelle["qualitaet"] = tabelle[["punkte_roce", "punkte_marge", "punkte_wachstum"]].mean(axis=1)
    tabelle["soliditaet"] = tabelle["punkte_verschuldung"]
    tabelle["preis"] = tabelle["punkte_ev_ebit"]
    tabelle["note"] = sum(tabelle[block] * gewicht for block, gewicht in GEWICHTE.items())

    tabelle = tabelle.sort_values(["note", "ticker"], ascending=[False, True])
    tabelle["rang"] = range(1, len(tabelle) + 1)
    return tabelle.reset_index(drop=True)
