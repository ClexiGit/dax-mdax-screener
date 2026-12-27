"""Rechnet die fünf Kennzahlen aus und erstellt die Rangliste."""

UNENDLICH = float("inf")   # steht für "schlechter geht es nicht"

KENNZAHLEN = ["roce", "marge", "wachstum", "verschuldung", "ev_ebit"]

# Bei diesen Kennzahlen ist ein niedriger Wert gut, bei allen anderen ein hoher.
NIEDRIG_IST_GUT = ["verschuldung", "ev_ebit"]


def berechne_kennzahlen(zahlen):
    """Berechnet aus den Geschäftszahlen einer Firma die fünf Kennzahlen."""
    umsaetze = zahlen["umsaetze"]   # das neueste Jahr steht vorne
    ebit = zahlen["ebit"]
    ebitda = zahlen["ebitda"]
    nettoschulden = zahlen["schulden"] - zahlen["bargeld"]

    # 1. Kapitalrendite: Gewinn geteilt durch das eingesetzte Kapital
    kapital = zahlen["bilanzsumme"] - zahlen["kurzfristige_schulden"]
    roce = ebit / kapital

    # 2. Marge: Was bleibt von einem Euro Umsatz übrig?
    marge = ebit / umsaetze[0]

    # Mehr als 100 % ist unmöglich, dann stimmen die Daten nicht.
    if abs(roce) > 1 or abs(marge) > 1:
        raise ValueError("unplausible Zahlen")

    # 3. Wachstum: durchschnittliches Umsatzplus pro Jahr
    jahre = len(umsaetze) - 1
    if jahre == 0:
        raise ValueError("nur ein Umsatzjahr vorhanden")
    wachstum = (umsaetze[0] / umsaetze[-1]) ** (1 / jahre) - 1

    # 4. Verschuldung: Wie viele Jahresgewinne (EBITDA) kostet es, die Schulden zu tilgen?
    if nettoschulden <= 0:
        verschuldung = 0.0          # mehr Bargeld als Schulden
    elif ebitda <= 0:
        verschuldung = UNENDLICH    # Schulden, aber kein Gewinn
    else:
        verschuldung = nettoschulden / ebitda

    # 5. Bewertung: Preis der ganzen Firma geteilt durch den Gewinn
    firmenwert = zahlen["boersenwert"] + nettoschulden + zahlen["minderheiten"]
    if ebit <= 0:
        ev_ebit = UNENDLICH         # eine Firma mit Verlust gilt nie als günstig
    else:
        ev_ebit = firmenwert / ebit

    return {
        "roce": roce,
        "marge": marge,
        "wachstum": wachstum,
        "verschuldung": verschuldung,
        "ev_ebit": ev_ebit,
    }


def berechne_punkte(firma, branche, kennzahl):
    """Vergibt 0 bis 100 Punkte: Welchen Anteil der Branche schlägt die Firma?

    Die beste Firma bekommt 100 Punkte, die schlechteste 0. Ein Gleichstand zählt halb.
    """
    if len(branche) == 1:
        return 50   # kein Vergleich möglich

    geschlagen = 0
    for andere in branche:
        if andere["ticker"] == firma["ticker"]:
            continue
        if andere[kennzahl] == firma[kennzahl]:
            geschlagen += 0.5
        elif kennzahl in NIEDRIG_IST_GUT and firma[kennzahl] < andere[kennzahl]:
            geschlagen += 1
        elif kennzahl not in NIEDRIG_IST_GUT and firma[kennzahl] > andere[kennzahl]:
            geschlagen += 1

    return geschlagen / (len(branche) - 1) * 100


def sortierung(firma):
    """Beste Note zuerst, bei gleicher Note nach Alphabet."""
    return (-firma["note"], firma["ticker"])


def erstelle_rangliste(firmen):
    """Berechnet für jede Firma Punkte, Note und Rang."""
    for firma in firmen:
        # Alle Firmen derselben Branche heraussuchen
        branche = []
        for andere in firmen:
            if andere["branche"] == firma["branche"]:
                branche.append(andere)

        for kennzahl in KENNZAHLEN:
            firma["punkte_" + kennzahl] = berechne_punkte(firma, branche, kennzahl)

        firma["qualitaet"] = (firma["punkte_roce"] + firma["punkte_marge"] + firma["punkte_wachstum"]) / 3
        firma["soliditaet"] = firma["punkte_verschuldung"]
        firma["preis"] = firma["punkte_ev_ebit"]

        # Die Gewichte sind eine Annahme: Qualität zählt am meisten.
        note = 0.5 * firma["qualitaet"] + 0.2 * firma["soliditaet"] + 0.3 * firma["preis"]
        firma["note"] = round(note, 2)

    rangliste = sorted(firmen, key=sortierung)
    rang = 1
    for firma in rangliste:
        firma["rang"] = rang
        rang += 1
    return rangliste
