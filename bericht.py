"""Vergleicht mit der Vorwoche und schreibt den Bericht als HTML."""

import math
from html import escape

GUENSTIGER_AB = -0.10    # Hinweis, wenn die Bewertung um mindestens 10 % fällt
GUTE_QUALITAET = 60      # ab so vielen Qualitätspunkten gilt eine Firma als "gut"


def prozent(wert):
    return f"{wert * 100:.1f} %".replace(".", ",")


def zahl(wert):
    return "negativ" if math.isinf(wert) else f"{wert:.1f}".replace(".", ",")


def finde_hinweise(neu, alt):
    """Sucht nach Veränderungen, die einen zweiten Blick wert sind."""
    hinweise = []
    if alt is None:
        return hinweise
    alt = alt.set_index("ticker")

    top_vorher = set(alt[alt["rang"] <= 10].index)
    for _, f in neu.iterrows():
        if f["ticker"] not in alt.index:
            continue
        v = alt.loc[f["ticker"]]

        if f["rang"] <= 10 and f["ticker"] not in top_vorher:
            hinweise.append(f"{f['name']} ist neu in den Top 10 (vorher Rang {int(v['rang'])}).")
        if f["rang"] > 10 and f["ticker"] in top_vorher:
            hinweise.append(f"{f['name']} ist aus den Top 10 gefallen (jetzt Rang {f['rang']}).")

        neue_zahlen = f["geschaeftsjahr"] != v["geschaeftsjahr"]
        if neue_zahlen:
            hinweise.append(
                f"{f['name']} hat neue Geschäftszahlen. Marge {prozent(v['marge'])} → {prozent(f['marge'])}, "
                f"Verschuldung {zahl(v['verschuldung'])} → {zahl(f['verschuldung'])}."
            )
        elif not math.isinf(v["ev_ebit"]) and not math.isinf(f["ev_ebit"]) and v["ev_ebit"] > 0:
            aenderung = f["ev_ebit"] / v["ev_ebit"] - 1
            if aenderung <= GUENSTIGER_AB and f["qualitaet"] >= GUTE_QUALITAET:
                hinweise.append(
                    f"{f['name']} ist eine gute Firma und seit dem letzten Lauf {prozent(-aenderung)} günstiger bewertet."
                )
    return hinweise


def vergleiche_mit_dax(verlauf):
    """Wie liefen die jeweiligen Top 10 von Lauf zu Lauf, verglichen mit dem DAX?

    Kauft gedanklich bei jedem Lauf die Top 10 zu gleichen Teilen und hält sie bis zum nächsten.
    Ohne Dividenden und Gebühren. Gibt None zurück, solange es erst einen Lauf gibt.
    """
    tage = sorted(verlauf["datum"].unique())
    if len(tage) < 2:
        return None
    top10, dax = 1.0, 1.0
    for start, ende in zip(tage, tage[1:]):
        a = verlauf[verlauf["datum"] == start].set_index("ticker")
        b = verlauf[verlauf["datum"] == ende].set_index("ticker")
        gekauft = a[a["rang"] <= 10]
        renditen = (b["kurs"].reindex(gekauft.index) / gekauft["kurs"]).dropna()
        if len(renditen) > 0:
            top10 *= renditen.mean()
        dax *= b["dax"].iloc[0] / a["dax"].iloc[0]
    return {"seit": tage[0], "top10": top10 - 1, "dax": dax - 1}


def firmen_tabelle(firmen, alt):
    """Eine HTML-Tabelle mit einer Zeile pro Firma."""
    alte_raenge = {} if alt is None else dict(zip(alt["ticker"], alt["rang"]))
    alte_bewertungen = {} if alt is None else dict(zip(alt["ticker"], alt["ev_ebit"]))
    kopf = ["Rang", "Firma", "Kurs", "Note", "Kapital-<br>rendite", "Marge", "Wachstum",
            "Verschul-<br>dung", "Bewertung", "Bewertung<br>Vorwoche"]
    zeilen = []
    for _, f in firmen.iterrows():
        vorher = alte_raenge.get(f["ticker"])
        if vorher is None or vorher == f["rang"]:
            pfeil = ""
        elif vorher > f["rang"]:
            pfeil = f' <span style="color:#1a7f37">▲{int(vorher - f["rang"])}</span>'
        else:
            pfeil = f' <span style="color:#b42318">▼{int(f["rang"] - vorher)}</span>'
        zellen = [
            f"{f['rang']}{pfeil}",
            f"<b>{escape(f['name'])}</b><br><small>{escape(f['branche'])}</small>",
            f"{f['kurs']:.2f} €".replace(".", ","),
            f"<b>{f['note']:.0f}</b>",
            prozent(f["roce"]), prozent(f["marge"]), prozent(f["wachstum"]),
            zahl(f["verschuldung"]), zahl(f["ev_ebit"]),
            zahl(alte_bewertungen[f["ticker"]]) if f["ticker"] in alte_bewertungen else "–",
        ]
        zeilen.append("<tr>" + "".join(f"<td>{z}</td>" for z in zellen) + "</tr>")
    return ('<div class="breit"><table><tr>' + "".join(f"<th>{k}</th>" for k in kopf) + "</tr>"
            + "".join(zeilen) + "</table></div>")


def schreibe_bericht(datum, neu, alt, vergleich, fehler):
    """Baut den kompletten Bericht als HTML-Text."""
    hinweise = finde_hinweise(neu, alt)
    if hinweise:
        hinweis_text = "<ul>" + "".join(f"<li>{escape(h)}</li>" for h in hinweise) + "</ul>"
    elif alt is None:
        hinweis_text = "<p>Das ist der erste Lauf. Veränderungen erscheinen ab dem nächsten Bericht.</p>"
    else:
        hinweis_text = "<p>Keine auffälligen Veränderungen seit dem letzten Lauf.</p>"

    if vergleich is None:
        vergleich_text = "<p>Der Vergleich mit dem DAX startet mit dem zweiten Lauf.</p>"
    else:
        vergleich_text = (f"<p>Seit {vergleich['seit']}: Top 10 <b>{prozent(vergleich['top10'])}</b>, "
                          f"DAX <b>{prozent(vergleich['dax'])}</b>.</p>")

    ausfall_text = ""
    if fehler:
        ausfall_text = "<p>Nicht bewertet, weil Daten fehlen: " + escape(", ".join(sorted(fehler))) + ".</p>"

    return f"""<!DOCTYPE html>
<html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Aktien-Screener {datum}</title><style>
body {{ font-family: Arial, sans-serif; color: #1f2933; max-width: 900px; margin: 24px auto; padding: 0 16px; }}
h1 {{ font-size: 24px; }} h2 {{ font-size: 18px; margin-top: 32px; }}
.breit {{ overflow-x: auto; }} table {{ border-collapse: collapse; width: 100%; font-size: 14px; }}
th, td {{ padding: 8px; text-align: right; border-bottom: 1px solid #d9dee4; white-space: nowrap; }}
th:nth-child(2), td:nth-child(2) {{ text-align: left; }} small, .klein {{ color: #5f6b7a; }} .klein {{ font-size: 13px; }}
</style></head><body>
<h1>Aktien-Screener vom {datum}</h1>
<p>{len(neu)} Firmen aus DAX und MDAX, verglichen mit ihrer Branche.</p>
<h2>Was hat sich verändert?</h2>{hinweis_text}
<h2>Top 10 gegen DAX</h2>{vergleich_text}
<h2>Rangliste</h2>{firmen_tabelle(neu, alt)}
<div class="klein"><h2>So liest du die Tabelle</h2>
<p><b>Note:</b> 0 bis 100, im Vergleich zur eigenen Branche. <b>Kapitalrendite:</b> Gewinn auf das eingesetzte Kapital.
<b>Marge:</b> Gewinn je Euro Umsatz. <b>Wachstum:</b> Umsatz pro Jahr. <b>Verschuldung:</b> Schulden in Jahresgewinnen
(EBITDA), 0 heißt: mehr Bargeld als Schulden. <b>Bewertung:</b> Preis der Firma in Jahresgewinnen (EBIT), niedrig heißt günstig.
<b>Vorwoche:</b> derselbe Wert beim letzten Bericht. Ist er jetzt niedriger, ist die Firma günstiger geworden.</p>
{ausfall_text}<p>Quelle: Yahoo Finance</p></div>
</body></html>"""
