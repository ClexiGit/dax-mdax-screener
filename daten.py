"""Holt Kurse und Geschäftszahlen von Yahoo Finance."""

import time

import pandas as pd
import yfinance as yf


def lies_wert(tabelle, zeile, jahr):
    """Liest eine Zahl aus einem Geschäftsbericht. Fehlt sie, kommt None zurück."""
    if zeile not in tabelle.index:
        return None
    zahl = tabelle.loc[zeile, jahr]
    if pd.isna(zahl):
        return None
    return float(zahl)


def lies_jahr(guv, bilanz, jahr):
    """Liest die Zahlen eines Geschäftsjahrs. Fehlt eine davon, kommt None zurück."""
    ebit = lies_wert(guv, "Operating Income", jahr)
    if ebit is None:
        ebit = lies_wert(guv, "Total Operating Income As Reported", jahr)
    abschreibungen = lies_wert(guv, "Reconciled Depreciation", jahr)
    bilanzsumme = lies_wert(bilanz, "Total Assets", jahr)
    kurzfristige_schulden = lies_wert(bilanz, "Current Liabilities", jahr)

    if None in [ebit, abschreibungen, bilanzsumme, kurzfristige_schulden]:
        return None

    minderheiten = lies_wert(bilanz, "Minority Interest", jahr)
    if minderheiten is None:
        minderheiten = 0

    return {
        "ebit": ebit,
        "ebitda": ebit + abschreibungen,
        "bilanzsumme": bilanzsumme,
        "kurzfristige_schulden": kurzfristige_schulden,
        "minderheiten": minderheiten,
    }


def finde_neuestes_jahr(guv, bilanz):
    """Sucht das neueste Jahr mit vollständigen Zahlen. Neue Jahre sind bei Yahoo oft lückenhaft."""
    for jahr in guv.columns:   # das neueste Jahr steht vorne
        if jahr in bilanz.columns and lies_jahr(guv, bilanz, jahr) is not None:
            return jahr
    raise ValueError("kein vollständiges Geschäftsjahr")


def lies_umsaetze(guv, neuestes_jahr):
    """Liest bis zu vier Jahresumsätze, der neueste steht vorne.

    Yahoo hat zwei Zeilen für den Umsatz, und manchmal ist eine davon falsch
    (Schaeffler 2025: 23 Millionen statt 23 Milliarden). Deshalb zählt der größere Wert.
    """
    umsaetze = []
    for jahr in guv.columns:
        if jahr > neuestes_jahr or len(umsaetze) == 4:
            continue
        gefunden = []
        for zeile in ["Total Revenue", "Operating Revenue"]:
            umsatz = lies_wert(guv, zeile, jahr)
            if umsatz is not None:
                gefunden.append(umsatz)
        if len(gefunden) > 0:
            umsaetze.append(max(gefunden))
        elif jahr == neuestes_jahr:
            raise ValueError("aktueller Umsatz fehlt")
    return umsaetze


def hole_letzten_kurs(ticker):
    """Letzter Schlusskurs, zum Beispiel für den DAX oder einen Wechselkurs."""
    kurse = yf.Ticker(ticker).history(period="5d")["Close"].dropna()
    return float(kurse.iloc[-1])


def hole_firma(ticker):
    """Holt alle Zahlen einer Firma in Euro."""
    aktie = yf.Ticker(ticker)
    info = aktie.info
    guv = aktie.income_stmt        # Gewinn- und Verlustrechnung
    bilanz = aktie.balance_sheet

    jahr = finde_neuestes_jahr(guv, bilanz)
    zahlen = lies_jahr(guv, bilanz, jahr)
    zahlen["umsaetze"] = lies_umsaetze(guv, jahr)

    # Schulden und Bargeld kommen aus der Übersicht, weil sie in der Bilanz
    # bei manchen Firmen fehlen (zum Beispiel bei E.ON).
    if info.get("totalDebt") is None or info.get("totalCash") is None:
        raise ValueError("Schulden oder Bargeld fehlen")
    zahlen["schulden"] = info["totalDebt"]
    zahlen["bargeld"] = info["totalCash"]

    # Manche Firmen berichten in Dollar, zum Beispiel Qiagen.
    waehrung = info.get("financialCurrency", "EUR")
    if waehrung != "EUR":
        wechselkurs = hole_letzten_kurs(waehrung + "EUR=X")
        for name in zahlen:
            if name == "umsaetze":
                zahlen[name] = [umsatz * wechselkurs for umsatz in zahlen[name]]
            else:
                zahlen[name] = zahlen[name] * wechselkurs

    # Kurs und Börsenwert sind schon in Euro.
    zahlen["kurs"] = info["currentPrice"]
    zahlen["boersenwert"] = info.get("marketCap")
    if zahlen["boersenwert"] is None:
        anzahl_aktien = bilanz.loc["Ordinary Shares Number"].dropna().iloc[0]
        zahlen["boersenwert"] = zahlen["kurs"] * float(anzahl_aktien)

    zahlen["geschaeftsjahr"] = str(jahr.date())
    return zahlen


def hole_firma_mit_geduld(ticker):
    """Wie hole_firma, wartet aber und versucht es noch einmal, wenn Yahoo überlastet ist."""
    for wartezeit in [30, 60]:
        try:
            return hole_firma(ticker)
        except yf.exceptions.YFRateLimitError:
            print("Yahoo bremst, warte", wartezeit, "Sekunden")
            time.sleep(wartezeit)
    return hole_firma(ticker)
