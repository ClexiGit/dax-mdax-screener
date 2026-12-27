"""Wöchentlicher Aktien-Screener für DAX und MDAX.

Start:            python screener.py
Mit E-Mail:       python screener.py --mail
"""

import os
import smtplib
import sys
import time
from datetime import date
from email.message import EmailMessage

import pandas as pd

from bericht import schreibe_bericht
from daten import hole_firma_mit_geduld, hole_letzten_kurs
from kennzahlen import berechne_kennzahlen, erstelle_rangliste

VERLAUF = "daten/verlauf.csv"


def lade_firmen():
    """Lädt die Zahlen aller Firmen und berechnet ihre Kennzahlen."""
    firmen = pd.read_csv("firmen.csv").to_dict("records")   # eine Liste mit einem Dictionary pro Firma
    geladen = []
    fehlend = []
    for firma in firmen:
        try:
            zahlen = hole_firma_mit_geduld(firma["ticker"])
            firma["kurs"] = zahlen["kurs"]
            firma["boersenwert"] = zahlen["boersenwert"]
            firma["geschaeftsjahr"] = zahlen["geschaeftsjahr"]
            firma.update(berechne_kennzahlen(zahlen))
            geladen.append(firma)
            print("ok   ", firma["name"])
        except Exception as fehler:   # eine fehlerhafte Firma soll nicht alles stoppen
            fehlend.append(firma["ticker"])
            print("fehlt", firma["name"], "-", fehler)
        time.sleep(0.5)               # kurze Pause, damit Yahoo uns nicht sperrt
    return geladen, fehlend


def lade_verlauf(datei, heute):
    """Liest alle früheren Ranglisten, die älteste zuerst."""
    if not os.path.exists(datei):
        return []
    tabelle = pd.read_csv(datei)
    laeufe = []
    for datum in sorted(tabelle["datum"].unique()):
        if datum != heute:            # ein zweiter Lauf am selben Tag ersetzt den ersten
            lauf = tabelle[tabelle["datum"] == datum].sort_values("rang")
            laeufe.append(lauf.to_dict("records"))
    return laeufe


def speichere_verlauf(datei, laeufe):
    """Speichert alle Ranglisten untereinander in einer Datei."""
    zeilen = []
    for lauf in laeufe:
        zeilen.extend(lauf)
    os.makedirs(os.path.dirname(datei), exist_ok=True)
    pd.DataFrame(zeilen).to_csv(datei, index=False)


def baue_mail(absender, empfaenger, betreff, html):
    """Erstellt die E-Mail mit dem Bericht als Inhalt."""
    mail = EmailMessage()
    mail["Subject"] = betreff
    mail["From"] = absender
    mail["To"] = empfaenger
    mail.set_content("Dieser Bericht ist als HTML formatiert.")
    mail.add_alternative(html, subtype="html")
    return mail


def sende_mail(betreff, html):
    """Verschickt den Bericht über GMX. Die Zugangsdaten stehen nie im Code."""
    absender = os.environ["MAIL_ABSENDER"]
    passwort = os.environ["MAIL_PASSWORT"]
    empfaenger = os.environ.get("MAIL_EMPFAENGER")
    if not empfaenger:
        empfaenger = absender

    mail = baue_mail(absender, empfaenger, betreff, html)
    with smtplib.SMTP_SSL("mail.gmx.net", 465, timeout=30) as server:
        server.login(absender, passwort)
        server.send_message(mail)


def main():
    heute = str(date.today())

    # 1. Daten laden
    firmen, fehlend = lade_firmen()
    if len(fehlend) > 0.2 * (len(firmen) + len(fehlend)):
        sys.exit("Zu viele Firmen fehlen. Abbruch, nichts gespeichert.")

    # 2. Rangliste erstellen
    rangliste = erstelle_rangliste(firmen)
    dax = hole_letzten_kurs("^GDAXI")
    for firma in rangliste:
        firma["datum"] = heute
        firma["dax"] = dax

    # 3. Zu den früheren Ranglisten speichern
    laeufe = lade_verlauf(VERLAUF, heute)
    laeufe.append(rangliste)
    speichere_verlauf(VERLAUF, laeufe)

    # 4. Bericht schreiben
    html = schreibe_bericht(laeufe, fehlend)
    os.makedirs("berichte", exist_ok=True)
    with open(f"berichte/{heute}.html", "w", encoding="utf-8") as datei:
        datei.write(html)
    print("Bericht gespeichert.")

    # 5. Bericht verschicken
    if "--mail" in sys.argv:
        sende_mail(f"Aktien-Screener {heute}", html)
        print("E-Mail verschickt.")


if __name__ == "__main__":
    main()
