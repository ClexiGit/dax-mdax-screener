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
<b>Note:</b> 0 bis 100, im Vergleich zur eigenen Branche. <b>Kapitalrendite:</b> Gewinn auf das eingesetzte Kapital.
<b>Marge:</b> Gewinn je Euro Umsatz. <b>Wachstum:</b> Umsatz pro Jahr. <b>Verschuldung:</b> Schulden in Jahresgewinnen
(EBITDA), 0 heißt: mehr Bargeld als Schulden. <b>Bewertung:</b> Preis der Firma in Jahresgewinnen (EBIT), niedrig heißt günstig.
<b>Vorwoche:</b> derselbe Wert beim letzten Bericht. Ist er jetzt niedriger, ist die Firma günstiger geworden.
"""


def als_prozent(wert):
    """0.123 wird zu '12,3 %'."""
    return f"{wert * 100:.1f} %".replace(".", ",")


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


def finde_hinweise(rangliste, vorwoche):
    """Sammelt Veränderungen, die einen zweiten Blick wert sind."""
    hinweise = []
    for firma in rangliste:
        name = firma["name"]
        vorher = finde_firma(vorwoche, firma["ticker"])
        if vorher is None:
            continue

        if firma["rang"] <= 10 and vorher["rang"] > 10:
            hinweise.append(f"{name} ist neu in den Top 10 (vorher Rang {vorher['rang']}).")
        if firma["rang"] > 10 and vorher["rang"] <= 10:
            hinweise.append(f"{name} ist aus den Top 10 gefallen (jetzt Rang {firma['rang']}).")

        if firma["geschaeftsjahr"] != vorher["geschaeftsjahr"]:
            hinweise.append(
                f"{name} hat neue Geschäftszahlen. "
                f"Marge {als_prozent(vorher['marge'])} → {als_prozent(firma['marge'])}, "
                f"Verschuldung {als_zahl(vorher['verschuldung'])} → {als_zahl(firma['verschuldung'])}."
            )
        elif firma["ev_ebit"] != UNENDLICH and vorher["ev_ebit"] != UNENDLICH and vorher["ev_ebit"] > 0:
            veraenderung = firma["ev_ebit"] / vorher["ev_ebit"] - 1
            if veraenderung <= -0.10 and firma["qualitaet"] >= 60:
                hinweise.append(
                    f"{name} ist eine gute Firma und seit dem letzten Lauf "
                    f"{als_prozent(-veraenderung)} günstiger bewertet."
                )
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
    ueberschriften = ["Rang", "Firma", "Kurs", "Note", "Kapital-<br>rendite", "Marge", "Wachstum",
                      "Verschul-<br>dung", "Bewertung", "Bewertung<br>Vorwoche"]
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
        html += f"<td>{als_prozent(firma['roce'])}</td>"
        html += f"<td>{als_prozent(firma['marge'])}</td>"
        html += f"<td>{als_prozent(firma['wachstum'])}</td>"
        html += f"<td>{als_zahl(firma['verschuldung'])}</td>"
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
        hinweis_text = "<p>Das ist der erste Lauf. Veränderungen erscheinen ab dem nächsten Bericht.</p>"
        dax_text = "<p>Der Vergleich mit dem DAX startet mit dem zweiten Lauf.</p>"
    else:
        vorwoche = laeufe[-2]
        hinweise = finde_hinweise(rangliste, vorwoche)
        if len(hinweise) == 0:
            hinweis_text = "<p>Keine auffälligen Veränderungen seit dem letzten Lauf.</p>"
        else:
            hinweis_text = "<ul>"
            for hinweis in hinweise:
                hinweis_text += f"<li>{escape(hinweis)}</li>"
            hinweis_text += "</ul>"

        top10, dax = vergleiche_mit_dax(laeufe)
        start = laeufe[0][0]["datum"]
        dax_text = f"<p>Seit {start}: Top 10 <b>{als_prozent(top10)}</b>, DAX <b>{als_prozent(dax)}</b>.</p>"

    fehlt_text = ""
    if len(fehlende_firmen) > 0:
        fehlt_text = "<p>Nicht bewertet, weil Daten fehlen: " + ", ".join(sorted(fehlende_firmen)) + ".</p>"

    return f"""<!DOCTYPE html>
<html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Aktien-Screener {datum}</title><style>{STIL}</style></head><body>
<h1>Aktien-Screener vom {datum}</h1>
<p>{len(rangliste)} Firmen aus DAX und MDAX, verglichen mit ihrer Branche.</p>
<h2>Was hat sich verändert?</h2>{hinweis_text}
<h2>Top 10 gegen DAX</h2>{dax_text}
<h2>Rangliste</h2>{schreibe_tabelle(rangliste, vorwoche)}
<div class="klein"><h2>So liest du die Tabelle</h2>
<p>{ERKLAERUNG}</p>
{fehlt_text}<p>Quelle: Yahoo Finance</p></div>
</body></html>"""
