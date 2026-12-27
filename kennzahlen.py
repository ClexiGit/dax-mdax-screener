"""Rechnet die fünf Wochenkennzahlen aus und erstellt die Rangliste."""

UNENDLICH = float("inf")   # steht für "schlechter geht es nicht"

# Diese vier Kennzahlen zählen für die Note. Das Volumen zählt nicht mit, weil
# viel Handel sowohl eine gute als auch eine schlechte Nachricht bedeuten kann.
NOTEN_KENNZAHLEN = ["woche", "abstand_hoch", "abstand_200", "ev_ebit"]


def berechne_kennzahlen(zahlen, dax):
    """Berechnet aus den Zahlen einer Firma und des DAX die fünf Kennzahlen."""
    kurs = zahlen["kurs"]

    # 1. Woche: Wie viel besser oder schlechter als der DAX lief die Aktie?
    veraenderung_aktie = kurs / zahlen["kurs_vorwoche"] - 1
    veraenderung_dax = dax["kurs"] / dax["kurs_vorwoche"] - 1
    woche = veraenderung_aktie - veraenderung_dax

    # 2. Abstand zum Jahreshoch: 0 % heißt, die Aktie steht genau auf dem Hoch
    abstand_hoch = kurs / zahlen["jahreshoch"] - 1

    # 3. Abstand zur 200-Tage-Linie: Über null zeigt der längere Trend nach oben
    abstand_200 = kurs / zahlen["durchschnitt_200"] - 1

    # 4. Volumen: 2,0 heißt, die Aktie wurde doppelt so viel gehandelt wie sonst
    volumen = zahlen["volumen_woche"] / zahlen["volumen_jahr"]

    # 5. Bewertung: Preis der ganzen Firma geteilt durch den Jahresgewinn
    firmenwert = zahlen["boersenwert"] + zahlen["schulden"] - zahlen["bargeld"] + zahlen["minderheiten"]
    if zahlen["ebit"] <= 0:
        ev_ebit = UNENDLICH   # eine Firma mit Verlust gilt nie als günstig
    else:
        ev_ebit = firmenwert / zahlen["ebit"]

    return {
        "woche": woche,
        "abstand_hoch": abstand_hoch,
        "abstand_200": abstand_200,
        "volumen": volumen,
        "ev_ebit": ev_ebit,
    }


def berechne_punkte(firma, gruppe, kennzahl):
    """Vergibt 0 bis 100 Punkte: Welchen Anteil der Gruppe schlägt die Firma?

    Die beste Firma bekommt 100 Punkte, die schlechteste 0. Ein Gleichstand zählt halb.
    """
    if len(gruppe) == 1:
        return 50   # kein Vergleich möglich

    geschlagen = 0
    for andere in gruppe:
        if andere["ticker"] == firma["ticker"]:
            continue
        if andere[kennzahl] == firma[kennzahl]:
            geschlagen += 0.5
        elif kennzahl == "ev_ebit" and firma[kennzahl] < andere[kennzahl]:
            geschlagen += 1   # bei der Bewertung ist ein niedriger Wert gut
        elif kennzahl != "ev_ebit" and firma[kennzahl] > andere[kennzahl]:
            geschlagen += 1   # bei allen anderen ist ein hoher Wert gut

    return geschlagen / (len(gruppe) - 1) * 100


def finde_branche(firma, firmen):
    """Sucht alle Firmen, die zur selben Branche gehören."""
    branche = []
    for andere in firmen:
        if andere["branche"] == firma["branche"]:
            branche.append(andere)
    return branche


def sortierung(firma):
    """Beste Note zuerst, bei gleicher Note nach Alphabet."""
    return (-firma["note"], firma["ticker"])


def erstelle_rangliste(firmen):
    """Berechnet für jede Firma Punkte, Note und Rang."""
    for firma in firmen:
        summe = 0
        for kennzahl in NOTEN_KENNZAHLEN:
            # Kurse kann man über alle Firmen vergleichen, die Bewertung nur in der Branche.
            if kennzahl == "ev_ebit":
                gruppe = finde_branche(firma, firmen)
            else:
                gruppe = firmen
            punkte = berechne_punkte(firma, gruppe, kennzahl)
            firma["punkte_" + kennzahl] = punkte
            summe += punkte

        # Die Note ist der Durchschnitt, alle vier Kennzahlen zählen gleich viel.
        firma["note"] = round(summe / len(NOTEN_KENNZAHLEN), 2)

    rangliste = sorted(firmen, key=sortierung)
    rang = 1
    for firma in rangliste:
        firma["rang"] = rang
        rang += 1
    return rangliste
