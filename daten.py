"""Holt Kurse und Geschäftszahlen von Yahoo Finance."""

import time

import pandas as pd
import yfinance as yf


def wert(bericht, jahr, *namen):
    """Erster vorhandener Wert aus einem Geschäftsbericht. Fehlt alles, ist das Ergebnis None."""
    for name in namen:
        if name in bericht.index and pd.notna(bericht.loc[name, jahr]):
            return float(bericht.loc[name, jahr])
    return None


def lies_jahr(guv, bilanz, jahr):
    """Alle Zahlen eines Geschäftsjahrs, die wir brauchen."""
    return {
        "ebit": wert(guv, jahr, "Operating Income", "Total Operating Income As Reported"),
        "abschreibungen": wert(guv, jahr, "Reconciled Depreciation"),
        "bilanzsumme": wert(bilanz, jahr, "Total Assets"),
        "kurzfristige_schulden": wert(bilanz, jahr, "Current Liabilities"),
    }


def neuestes_volles_jahr(guv, bilanz):
    """Yahoo zeigt neue Jahre oft zuerst nur teilweise. Wir nehmen das neueste vollständige."""
    for jahr in guv.columns:
        if jahr in bilanz.columns:
            zahlen = lies_jahr(guv, bilanz, jahr)
            if None not in zahlen.values():
                return jahr, zahlen
    raise ValueError("kein vollständiges Geschäftsjahr")


def lies_umsaetze(guv, jahr):
    """Umsätze ab dem gewählten Jahr rückwärts, höchstens vier (= drei Jahre Wachstum).

    Yahoo führt den Umsatz in zwei Zeilen, und manchmal ist eine leer oder falsch
    (Schaeffler 2025: 23 Millionen statt 23 Milliarden). Deshalb zählt der größere Wert.
    """
    zeilen = [name for name in ("Total Revenue", "Operating Revenue") if name in guv.index]
    umsaetze = guv.loc[zeilen].max().loc[jahr:].iloc[:4]
    if umsaetze.empty or umsaetze.isna().iloc[0]:
        raise ValueError("Umsatz fehlt")
    return [float(u) for u in umsaetze.dropna()]


def wechselkurs(von, nach):
    """Wechselkurs zwischen zwei Währungen, zum Beispiel USD nach EUR."""
    if von == nach:
        return 1.0
    return float(yf.Ticker(f"{von}{nach}=X").history(period="5d")["Close"].dropna().iloc[-1])


def hole_firma(ticker):
    """Rohzahlen einer Firma, alle Beträge in Euro."""
    aktie = yf.Ticker(ticker)
    info = aktie.info
    guv = aktie.income_stmt          # Gewinn- und Verlustrechnung
    bilanz = aktie.balance_sheet
    if guv.empty or bilanz.empty:
        raise ValueError("keine Geschäftszahlen")

    jahr, zahlen = neuestes_volles_jahr(guv, bilanz)
    faktor = wechselkurs(info.get("financialCurrency", "EUR"), "EUR")

    # Schulden und Bargeld kommen aus der Übersicht, weil sie in der Bilanz
    # bei manchen Firmen unvollständig sind (zum Beispiel E.ON und Fraport).
    if info.get("totalDebt") is None or info.get("totalCash") is None:
        raise ValueError("Schulden oder Bargeld fehlen")

    preis = float(info["currentPrice"])
    boersenwert = info.get("marketCap")
    if boersenwert is None:
        boersenwert = preis * float(bilanz.loc["Ordinary Shares Number"].dropna().iloc[0])

    return {
        "kurs": preis,
        "boersenwert": float(boersenwert),
        "geschaeftsjahr": jahr.date().isoformat(),
        "umsaetze": [u * faktor for u in lies_umsaetze(guv, jahr)],
        "ebit": zahlen["ebit"] * faktor,
        "ebitda": (zahlen["ebit"] + zahlen["abschreibungen"]) * faktor,
        "bilanzsumme": zahlen["bilanzsumme"] * faktor,
        "kurzfristige_schulden": zahlen["kurzfristige_schulden"] * faktor,
        "schulden": info["totalDebt"] * faktor,
        "bargeld": info["totalCash"] * faktor,
        "minderheiten": (wert(bilanz, jahr, "Minority Interest") or 0.0) * faktor,
    }


def hole_alle(firmen, pause=0.5):
    """Lädt alle Firmen. Gibt die Rohdaten und eine Liste der Ausfälle zurück."""
    ergebnisse, fehler = {}, {}
    for ticker in firmen["ticker"]:
        for versuch in range(3):
            try:
                ergebnisse[ticker] = hole_firma(ticker)
                fehler.pop(ticker, None)
                print("ok    ", ticker)
                break
            except yf.exceptions.YFRateLimitError:
                fehler[ticker] = "Yahoo hat zu viele Anfragen gemeldet"
                time.sleep(30 * (versuch + 1))
            except Exception as problem:   # eine kaputte Firma soll den Lauf nicht stoppen
                fehler[ticker] = str(problem)
                print("fehlt ", ticker, "-", problem)
                break
        time.sleep(pause)
    return ergebnisse, fehler


def hole_dax():
    """Aktueller Stand des DAX."""
    return float(yf.Ticker("^GDAXI").history(period="5d")["Close"].dropna().iloc[-1])
