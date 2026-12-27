"""Wöchentlicher Aktien-Screener für DAX und MDAX.

Start:            python screener.py
Mit E-Mail:       python screener.py --mail
"""

import os
import smtplib
import sys
from datetime import date
from email.message import EmailMessage
from pathlib import Path

import pandas as pd

from bericht import schreibe_bericht, vergleiche_mit_dax
from daten import hole_alle, hole_dax
from kennzahlen import berechne_kennzahlen, erstelle_rangliste

ORDNER = Path(__file__).parent
VERLAUF = ORDNER / "daten" / "verlauf.csv"
MINDESTANTEIL = 0.8   # unter 80 % der Firmen ist eine Rangliste nicht aussagekräftig


def sende_mail(betreff, html):
    """Verschickt den Bericht. Zugangsdaten kommen aus Umgebungsvariablen, nie aus dem Code."""
    absender = os.environ["MAIL_ABSENDER"]
    mail = EmailMessage()
    mail["Subject"] = betreff
    mail["From"] = absender
    mail["To"] = os.environ.get("MAIL_EMPFAENGER") or absender
    mail.set_content("Dieser Bericht ist als HTML formatiert.")
    mail.add_alternative(html, subtype="html")
    with smtplib.SMTP_SSL("mail.gmx.net", 465, timeout=30) as server:
        server.login(absender, os.environ["MAIL_PASSWORT"])
        server.send_message(mail)


def main():
    heute = date.today().isoformat()
    firmen = pd.read_csv(ORDNER / "firmen.csv")

    # 1. Daten holen und Kennzahlen berechnen
    rohdaten, fehler = hole_alle(firmen)
    if len(rohdaten) < MINDESTANTEIL * len(firmen):
        sys.exit(f"Nur {len(rohdaten)} von {len(firmen)} Firmen geladen. Lauf abgebrochen, nichts gespeichert.")

    zeilen = []
    for ticker, zahlen in rohdaten.items():
        try:
            kennzahlen = berechne_kennzahlen(zahlen)
        except ValueError as problem:
            fehler[ticker] = str(problem)
            print("fehlt ", ticker, "-", problem)
            continue
        zeilen.append({
            "ticker": ticker,
            "kurs": zahlen["kurs"],
            "boersenwert": zahlen["boersenwert"],
            "geschaeftsjahr": zahlen["geschaeftsjahr"],
            **kennzahlen,
        })
    tabelle = firmen.merge(pd.DataFrame(zeilen), on="ticker")

    # 2. Bewerten
    rangliste = erstelle_rangliste(tabelle)
    for ticker in set(tabelle["ticker"]) - set(rangliste["ticker"]):
        fehler[ticker] = "Kennzahl fehlt"
    rangliste.insert(0, "datum", heute)
    rangliste["dax"] = hole_dax()

    # 3. Mit dem letzten Lauf vergleichen und speichern
    vorher, verlauf = None, rangliste
    if VERLAUF.exists():
        alt = pd.read_csv(VERLAUF)
        alt = alt[alt["datum"] != heute]   # zweiter Lauf am selben Tag ersetzt den ersten
        if len(alt) > 0:
            vorher = alt[alt["datum"] == alt["datum"].max()]
            verlauf = pd.concat([alt, rangliste])
    VERLAUF.parent.mkdir(exist_ok=True)
    verlauf.to_csv(VERLAUF, index=False)

    # 4. Bericht schreiben und verschicken
    html = schreibe_bericht(heute, rangliste, vorher, vergleiche_mit_dax(verlauf), fehler)
    datei = ORDNER / "berichte" / f"{heute}.html"
    datei.parent.mkdir(exist_ok=True)
    datei.write_text(html, encoding="utf-8")
    print(rangliste[["rang", "name", "note"]].head(10).to_string(index=False))
    print("Bericht:", datei)

    if "--mail" in sys.argv:
        sende_mail(f"Aktien-Screener {heute}", html)
        print("E-Mail verschickt.")


if __name__ == "__main__":
    main()
