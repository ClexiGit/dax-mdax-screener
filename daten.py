"""Holt Kurse und Geschäftszahlen von Yahoo Finance."""

import time

import pandas as pd
import yfinance as yf


def werte_kurse_aus(tabelle):
    """Macht aus den Tageskursen eines Jahres die Werte, die wir für die Kennzahlen brauchen."""
    tabelle = tabelle.dropna(subset=["Close"])
    if len(tabelle) < 200:
        raise ValueError("weniger als 200 Börsentage vorhanden")

    kurse = tabelle["Close"]         # Schlusskurse, der neueste steht hinten
    volumen = tabelle["Volume"]      # gehandelte Aktien pro Tag
    vor_einer_woche = tabelle.index[-1] - pd.Timedelta(days=7)

    return {
        "kurs": float(kurse.iloc[-1]),
        "kurs_vorwoche": float(kurse[kurse.index <= vor_einer_woche].iloc[-1]),
        "jahreshoch": float(kurse.max()),
        "durchschnitt_200": float(kurse.iloc[-200:].mean()),
        "volumen_woche": float(volumen.iloc[-5:].mean()),
        "volumen_jahr": float(volumen.mean()),
    }


def hole_kurse(ticker):
    """Holt die Tageskurse des letzten Jahres.

    auto_adjust rechnet Dividenden heraus. Sonst sähe der Tag der Auszahlung wie ein Kursverlust aus.
    """
    tabelle = yf.Ticker(ticker).history(period="1y", auto_adjust=True)
    return werte_kurse_aus(tabelle)


def lies_neuesten_wert(tabelle, zeile):
    """Neueste vorhandene Zahl aus einem Geschäftsbericht. Fehlt sie, kommt None zurück."""
    if zeile not in tabelle.index:
        return None
    werte = tabelle.loc[zeile].dropna()   # das neueste Jahr steht vorne
    if len(werte) == 0:
        return None
    return float(werte.iloc[0])


def lies_gewinn(guv):
    """Operativer Gewinn aus dem neuesten Jahresabschluss. Die Zeile heißt bei Yahoo nicht immer gleich."""
    for jahr in guv.columns:   # das neueste Jahr steht vorne
        for zeile in ["Operating Income", "Total Operating Income As Reported"]:
            if zeile in guv.index and pd.notna(guv.loc[zeile, jahr]):
                return float(guv.loc[zeile, jahr])
    raise ValueError("Gewinn fehlt")


def hole_wechselkurs(waehrung):
    """Wie viel Euro ist eine Einheit der Währung wert?"""
    kurse = yf.Ticker(waehrung + "EUR=X").history(period="5d")["Close"].dropna()
    return float(kurse.iloc[-1])


def hole_firma(ticker):
    """Holt alle Zahlen einer Firma in Euro."""
    zahlen = hole_kurse(ticker)
    aktie = yf.Ticker(ticker)
    info = aktie.info
    bilanz = aktie.balance_sheet

    ebit = lies_gewinn(aktie.income_stmt)

    if info.get("totalDebt") is None or info.get("totalCash") is None:
        raise ValueError("Schulden oder Bargeld fehlen")

    minderheiten = lies_neuesten_wert(bilanz, "Minority Interest")
    if minderheiten is None:
        minderheiten = 0

    # Manche Firmen berichten in Dollar, zum Beispiel Qiagen.
    waehrung = info.get("financialCurrency", "EUR")
    if waehrung == "EUR":
        wechselkurs = 1
    else:
        wechselkurs = hole_wechselkurs(waehrung)

    zahlen["ebit"] = ebit * wechselkurs
    zahlen["schulden"] = info["totalDebt"] * wechselkurs
    zahlen["bargeld"] = info["totalCash"] * wechselkurs
    zahlen["minderheiten"] = minderheiten * wechselkurs

    # Der Börsenwert ist schon in Euro. Fehlt er, rechnen wir ihn selbst aus.
    zahlen["boersenwert"] = info.get("marketCap")
    if zahlen["boersenwert"] is None:
        zahlen["boersenwert"] = zahlen["kurs"] * lies_neuesten_wert(bilanz, "Ordinary Shares Number")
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
