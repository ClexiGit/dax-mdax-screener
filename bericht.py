"""Vergleicht mit der Vorwoche und schreibt den Bericht als HTML-Seite."""

from html import escape

from kennzahlen import UNENDLICH

STIL = """
body { font-family: Arial, sans-serif; color: #1f2933; max-width: 900px; margin: 24px auto; padding: 0 16px; }
h1 { font-size: 24px; } h2 { font-size: 18px; margin-top: 32px; }
.breit { overflow-x: auto; } table { border-collapse: collapse; width: 100%; font-size: 14px; }
th, td { padding: 8px; text-align: right; border-bottom: 1px solid #d9dee4; white-space: nowrap; }
th:nth-child(2), td:nth-child(2) { text-align: left; } small, .klein { color: #5f6b7a; } .klein { font-size: 13px; }
"""

ERKLAERUNG = """
<b>Note:</b> 0 bis 100, Durchschnitt aus Woche, Jahreshoch, 200-Tage-Linie und Bewertung.
<b>Woche:</b> Kursveränderung in sieben Tagen minus Veränderung des DAX. <b>Jahreshoch:</b> Abstand zum höchsten
Schlusskurs der letzten zwölf Monate. <b>200 Tage:</b> Abstand zum Durchschnittskurs der letzten 200 Börsentage.
<b>Volumen:</b> 2,0 heißt doppelt so viel Handel wie im Jahresschnitt, zählt nicht für die Note.
<b>Bewertung:</b> Preis der Firma in Jahresgewinnen (EV/EBIT), niedrig heißt günstig, wird mit der Branche verglichen.
"""


def als_prozent(wert):
    """0.123 wird zu '+12,3 %'."""
    text = f"{wert * 100:+.1f} %".replace(".", ",")
    if text in ["+0,0 %", "-0,0 %"]:
        return "0,0 %"
    return text


def als_zahl(wert):
    """12.34 wird zu '12,3'."""
    if wert == UNENDLICH:
        return "negativ"
    return f"{wert:.1f}".replace(".", ",")


def finde_firma(liste, ticker):
    """Sucht eine Firma in einer Rangliste. Ist sie nicht dabei, kommt None zurück."""
    for firma in liste:
        if firma["ticker"] == ticker:
            return firma
    return None


def nach_woche(firma):
    """Hilfsfunktion zum Sortieren nach der Wochenentwicklung."""
    return firma["woche"]


def finde_hinweise(rangliste, vorwoche):
    """Sammelt, was diese Woche auffällig war."""
    sortiert = sorted(rangliste, key=nach_woche)
    schwaechste = []
    for firma in sortiert[:5]:
        schwaechste.append(f"{firma['name']} ({als_prozent(firma['woche'])})")
    staerkste = []
    for firma in sortiert[-5:]:
        staerkste.append(f"{firma['name']} ({als_prozent(firma['woche'])})")
    staerkste.reverse()   # die stärkste Aktie soll vorne stehen

    hinweise = [
        "Am stärksten gegen den DAX: " + ", ".join(staerkste),
        "Am schwächsten gegen den DAX: " + ", ".join(schwaechste),
    ]

    am_hoch = []
    viel_handel = []
    aufsteiger = []
    absteiger = []
    for firma in rangliste:
        if firma["abstand_hoch"] == 0:
            am_hoch.append(firma["name"])
        if firma["volumen"] >= 2:
            viel_handel.append(f"{firma['name']} ({als_zahl(firma['volumen'])}-mal so viel wie sonst)")

        vorher = finde_firma(vorwoche, firma["ticker"])
        if vorher is not None and firma["rang"] <= 10 and vorher["rang"] > 10:
            aufsteiger.append(firma["name"])
        if vorher is not None and firma["rang"] > 10 and vorher["rang"] <= 10:
            absteiger.append(firma["name"])

    if len(am_hoch) > 0:
        hinweise.append("Auf dem höchsten Stand seit einem Jahr: " + ", ".join(am_hoch))
    if len(viel_handel) > 0:
        hinweise.append("Ungewöhnlich viel gehandelt: " + ", ".join(viel_handel))
    if len(aufsteiger) > 0:
        hinweise.append("Neu in den Top 10: " + ", ".join(aufsteiger))
    if len(absteiger) > 0:
        hinweise.append("Nicht mehr in den Top 10: " + ", ".join(absteiger))
    return hinweise


def vergleiche_mit_dax(laeufe):
    """Wie hätten sich die Top 10 entwickelt, verglichen mit dem DAX?

    laeufe ist eine Liste von Ranglisten, die älteste zuerst. Annahme: Wir kaufen bei jedem Lauf
    die Top 10 zu gleichen Teilen und behalten sie bis zum nächsten Lauf. Ohne Dividenden und Gebühren.
    """
    top10 = 1.0
    for nummer in range(len(laeufe) - 1):
        gekauft = laeufe[nummer][:10]
        naechster_lauf = laeufe[nummer + 1]

        ergebnisse = []
        for firma in gekauft:
            spaeter = finde_firma(naechster_lauf, firma["ticker"])
            if spaeter is not None:
                ergebnisse.append(spaeter["kurs"] / firma["kurs"])
        if len(ergebnisse) > 0:
            top10 = top10 * sum(ergebnisse) / len(ergebnisse)

    dax = laeufe[-1][0]["dax"] / laeufe[0][0]["dax"]
    return top10 - 1, dax - 1


def schreibe_pfeil(rang, rang_vorher):
    """Grüner Pfeil für Aufsteiger, roter Pfeil für Absteiger."""
    if rang < rang_vorher:
        return f' <span style="color:#1a7f37">▲{rang_vorher - rang}</span>'
    if rang > rang_vorher:
        return f' <span style="color:#b42318">▼{rang - rang_vorher}</span>'
    return ""


def schreibe_tabelle(rangliste, vorwoche):
    """Baut die HTML-Tabelle mit einer Zeile pro Firma."""
    ueberschriften = ["Rang", "Firma", "Kurs", "Note", "Woche<br>gegen DAX", "Abstand<br>Jahreshoch",
                      "Abstand<br>200 Tage", "Volumen", "Bewertung", "Bewertung<br>Vorwoche"]
    html = '<div class="breit"><table><tr>'
    for ueberschrift in ueberschriften:
        html += f"<th>{ueberschrift}</th>"
    html += "</tr>"

    for firma in rangliste:
        vorher = finde_firma(vorwoche, firma["ticker"])
        if vorher is None:
            pfeil = ""
            alte_bewertung = "–"
        else:
            pfeil = schreibe_pfeil(firma["rang"], vorher["rang"])
            alte_bewertung = als_zahl(vorher["ev_ebit"])

        kurs = f"{firma['kurs']:.2f} €".replace(".", ",")
        html += "<tr>"
        html += f"<td>{firma['rang']}{pfeil}</td>"
        html += f"<td><b>{escape(firma['name'])}</b><br><small>{escape(firma['branche'])}</small></td>"
        html += f"<td>{kurs}</td>"
        html += f"<td><b>{firma['note']:.0f}</b></td>"
        html += f"<td>{als_prozent(firma['woche'])}</td>"
        html += f"<td>{als_prozent(firma['abstand_hoch'])}</td>"
        html += f"<td>{als_prozent(firma['abstand_200'])}</td>"
        html += f"<td>{als_zahl(firma['volumen'])}</td>"
        html += f"<td>{als_zahl(firma['ev_ebit'])}</td>"
        html += f"<td>{alte_bewertung}</td>"
        html += "</tr>"
    return html + "</table></div>"


def schreibe_bericht(laeufe, fehlende_firmen):
    """Baut den ganzen Bericht. laeufe enthält alle Ranglisten, die neueste zuletzt."""
    rangliste = laeufe[-1]
    datum = rangliste[0]["datum"]

    if len(laeufe) == 1:
        vorwoche = []
        dax_text = "<p>Der Vergleich mit dem DAX startet mit dem zweiten Lauf.</p>"
    else:
        vorwoche = laeufe[-2]
        top10, dax = vergleiche_mit_dax(laeufe)
        start = laeufe[0][0]["datum"]
        dax_text = f"<p>Seit {start}: Top 10 <b>{als_prozent(top10)}</b>, DAX <b>{als_prozent(dax)}</b>.</p>"

    hinweis_text = "<ul>"
    for hinweis in finde_hinweise(rangliste, vorwoche):
        hinweis_text += f"<li>{escape(hinweis)}</li>"
    hinweis_text += "</ul>"

    fehlt_text = ""
    if len(fehlende_firmen) > 0:
        fehlt_text = "<p>Nicht bewertet, weil Daten fehlen: " + ", ".join(sorted(fehlende_firmen)) + ".</p>"

    return f"""<!DOCTYPE html>
<html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Aktien-Screener {datum}</title><style>{STIL}</style></head><body>
<h1>Aktien-Screener vom {datum}</h1>
<p>{len(rangliste)} Firmen aus DAX und MDAX mit fünf Wochenkennzahlen.</p>
<h2>Auffällig diese Woche</h2>{hinweis_text}
<h2>Top 10 gegen DAX</h2>{dax_text}
<h2>Rangliste</h2>{schreibe_tabelle(rangliste, vorwoche)}
<div class="klein"><h2>So liest du die Tabelle</h2>
<p>{ERKLAERUNG}</p>
{fehlt_text}<p>Quelle: Yahoo Finance</p></div>
</body></html>"""
