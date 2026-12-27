"""Prüft die Rechenwege mit kleinen Zahlen, die man von Hand nachrechnen kann."""

import pandas as pd
import pytest

from bericht import finde_hinweise, schreibe_bericht, vergleiche_mit_dax
from daten import finde_neuestes_jahr, lies_jahr, lies_umsaetze
from kennzahlen import UNENDLICH, berechne_kennzahlen, erstelle_rangliste
from screener import baue_mail, lade_verlauf, speichere_verlauf


def beispiel_zahlen():
    return {
        "umsaetze": [1331, 1210, 1100, 1000], "ebit": 133.1, "ebitda": 200,
        "bilanzsumme": 1500, "kurzfristige_schulden": 169,
        "schulden": 500, "bargeld": 100, "boersenwert": 900, "minderheiten": 31,
    }


def beispiel_firma(ticker, roce, verschuldung, ev_ebit):
    return {
        "ticker": ticker, "name": "Firma " + ticker, "branche": "Test", "kurs": 100.0,
        "geschaeftsjahr": "2025-12-31", "datum": "2026-01-04", "dax": 1000,
        "roce": roce, "marge": 0.1, "wachstum": 0.1, "verschuldung": verschuldung, "ev_ebit": ev_ebit,
    }


def beispiel_rangliste():
    return erstelle_rangliste([
        beispiel_firma("C", -0.1, 9.0, UNENDLICH),
        beispiel_firma("A", 0.3, 0.0, 10.0),
        beispiel_firma("B", 0.2, 1.0, 15.0),
    ])


def test_kennzahlen():
    ergebnis = berechne_kennzahlen(beispiel_zahlen())
    assert ergebnis["roce"] == pytest.approx(0.10)           # 133,1 / (1500 - 169)
    assert ergebnis["marge"] == pytest.approx(0.10)          # 133,1 / 1331
    assert ergebnis["wachstum"] == pytest.approx(0.10)       # dreimal 10 % hintereinander
    assert ergebnis["verschuldung"] == pytest.approx(2.0)    # (500 - 100) / 200
    assert ergebnis["ev_ebit"] == pytest.approx(10.0)        # (900 + 400 + 31) / 133,1


def test_verlust_ist_nicht_guenstig():
    zahlen = beispiel_zahlen()
    zahlen["ebit"] = -50
    zahlen["ebitda"] = -10
    ergebnis = berechne_kennzahlen(zahlen)
    assert ergebnis["ev_ebit"] == UNENDLICH
    assert ergebnis["verschuldung"] == UNENDLICH


def test_mehr_bargeld_als_schulden():
    zahlen = beispiel_zahlen()
    zahlen["bargeld"] = 800
    assert berechne_kennzahlen(zahlen)["verschuldung"] == 0


def test_unplausible_zahlen():
    zahlen = beispiel_zahlen()
    zahlen["umsaetze"] = [23, 1000]
    with pytest.raises(ValueError):
        berechne_kennzahlen(zahlen)


def test_rangliste():
    erste, zweite, dritte = beispiel_rangliste()
    assert [erste["ticker"], zweite["ticker"], dritte["ticker"]] == ["A", "B", "C"]
    assert [erste["preis"], zweite["preis"], dritte["preis"]] == [100, 50, 0]
    assert erste["punkte_marge"] == 50                       # alle gleich, also Mittelwert


def test_vergleich_nur_in_der_branche():
    firmen = [beispiel_firma("A", 0.3, 0, 10), beispiel_firma("B", 0.2, 1, 15), beispiel_firma("C", 0.1, 2, 20)]
    firmen[2]["branche"] = "Andere"
    for firma in erstelle_rangliste(firmen):
        if firma["ticker"] == "B":
            assert firma["preis"] == 0                       # Letzter von zwei Firmen
        if firma["ticker"] == "C":
            assert firma["preis"] == 50                      # allein in der Branche


def test_hinweise():
    vorwoche = beispiel_rangliste()
    heute = beispiel_rangliste()
    assert finde_hinweise(heute, vorwoche) == []
    heute[0]["ev_ebit"] = 8.0                                # vorher 10, also 20 % günstiger
    assert "20,0 % günstiger" in finde_hinweise(heute, vorwoche)[0]
    heute[0]["rang"] = 11
    assert "aus den Top 10 gefallen" in finde_hinweise(heute, vorwoche)[0]
    heute[0]["geschaeftsjahr"] = "2026-12-31"
    assert "neue Geschäftszahlen" in finde_hinweise(heute, vorwoche)[1]


def test_vergleich_mit_dax():
    vorher = [{"ticker": "A", "kurs": 100, "dax": 1000}]
    nachher = [{"ticker": "A", "kurs": 110, "dax": 1050}]
    top10, dax = vergleiche_mit_dax([vorher, nachher])
    assert top10 == pytest.approx(0.10)
    assert dax == pytest.approx(0.05)


def test_luecken_bei_yahoo():
    jahre = pd.to_datetime(["2026-09-30", "2025-09-30", "2024-09-30"])
    guv = pd.DataFrame(
        [[23, None, 90], [120, 100, 90], [None, 10, 9], [None, 5, 5]], columns=jahre, dtype=float,
        index=["Total Revenue", "Operating Revenue", "Operating Income", "Reconciled Depreciation"],
    )
    bilanz = pd.DataFrame([[200, 180], [50, 40]], columns=jahre[1:], index=["Total Assets", "Current Liabilities"])

    jahr = finde_neuestes_jahr(guv, bilanz)
    assert jahr == jahre[1]                                  # 2026 ist noch unvollständig
    assert lies_jahr(guv, bilanz, jahr)["ebitda"] == 15
    assert lies_umsaetze(guv, jahr) == [100, 90]
    assert lies_umsaetze(guv, jahre[0])[0] == 120            # der falsche Wert 23 zählt nicht


def test_zwei_wochen(tmp_path):
    """Spielt zwei Wochen durch: speichern, wieder laden, Bericht schreiben."""
    datei = str(tmp_path / "daten" / "verlauf.csv")
    assert lade_verlauf(datei, "2026-01-04") == []
    speichere_verlauf(datei, [beispiel_rangliste()])

    laeufe = lade_verlauf(datei, "2026-01-11")
    neu = beispiel_rangliste()
    neu[0]["name"] = "Alpha & Co"
    neu[0]["ev_ebit"] = 8.0
    for firma in neu:
        firma["datum"] = "2026-01-11"
    laeufe.append(neu)
    speichere_verlauf(datei, laeufe)

    html = schreibe_bericht(laeufe, ["X.DE"])
    assert "Alpha &amp; Co ist eine gute Firma" in html
    assert "<td>8,0</td><td>10,0</td>" in html               # Bewertung jetzt und in der Vorwoche
    assert "<b>Firma B</b>" in html and "<b>Firma C</b>" in html
    assert "negativ" in html
    assert "Daten fehlen: X.DE" in html
    assert len(lade_verlauf(datei, "2026-01-18")) == 2
    assert len(lade_verlauf(datei, "2026-01-11")) == 1       # derselbe Tag wird ersetzt


def test_mail():
    mail = baue_mail("von@example.com", "an@example.com", "Betreff", "<p>Grüße</p>")
    assert mail["To"] == "an@example.com"
    assert "Grüße" in mail.get_body(["html"]).get_content()
