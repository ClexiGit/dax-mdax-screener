"""Prüft die Rechenwege mit kleinen Zahlen, die man von Hand nachrechnen kann."""

import pandas as pd
import pytest

from bericht import finde_hinweise, schreibe_bericht, vergleiche_mit_dax
from daten import lies_gewinn, lies_neuesten_wert, werte_kurse_aus
from kennzahlen import UNENDLICH, berechne_kennzahlen, erstelle_rangliste
from screener import baue_mail, lade_verlauf, speichere_verlauf

DAX = {"kurs": 1020, "kurs_vorwoche": 1000}   # der DAX steigt um 2 %


def beispiel_zahlen():
    return {
        "kurs": 105, "kurs_vorwoche": 100, "jahreshoch": 140, "durchschnitt_200": 100,
        "volumen_woche": 3000, "volumen_jahr": 2000,
        "boersenwert": 900, "schulden": 500, "bargeld": 100, "minderheiten": 30, "ebit": 133,
    }


def beispiel_firma(ticker, woche, abstand_hoch, abstand_200, ev_ebit):
    return {
        "ticker": ticker, "name": "Firma " + ticker, "branche": "Test", "kurs": 100.0,
        "datum": "2026-01-04", "dax": 1000, "volumen": 1.0,
        "woche": woche, "abstand_hoch": abstand_hoch, "abstand_200": abstand_200, "ev_ebit": ev_ebit,
    }


def beispiel_rangliste():
    return erstelle_rangliste([
        beispiel_firma("C", -0.05, -0.40, -0.20, UNENDLICH),
        beispiel_firma("A", 0.04, 0.0, 0.10, 10.0),
        beispiel_firma("B", 0.01, -0.10, 0.05, 15.0),
    ])


def test_kennzahlen():
    ergebnis = berechne_kennzahlen(beispiel_zahlen(), DAX)
    assert ergebnis["woche"] == pytest.approx(0.03)            # Aktie +5 %, DAX +2 %
    assert ergebnis["abstand_hoch"] == pytest.approx(-0.25)    # 105 ist 25 % weniger als 140
    assert ergebnis["abstand_200"] == pytest.approx(0.05)      # 105 ist 5 % mehr als 100
    assert ergebnis["volumen"] == pytest.approx(1.5)           # 3000 / 2000
    assert ergebnis["ev_ebit"] == pytest.approx(10.0)          # (900 + 500 - 100 + 30) / 133


def test_verlust_ist_nicht_guenstig():
    zahlen = beispiel_zahlen()
    zahlen["ebit"] = -50
    assert berechne_kennzahlen(zahlen, DAX)["ev_ebit"] == UNENDLICH


def test_rangliste():
    erste, zweite, dritte = beispiel_rangliste()
    assert [erste["ticker"], zweite["ticker"], dritte["ticker"]] == ["A", "B", "C"]
    assert [erste["note"], zweite["note"], dritte["note"]] == [100, 50, 0]
    assert [erste["rang"], zweite["rang"], dritte["rang"]] == [1, 2, 3]


def test_bewertung_nur_in_der_branche():
    firmen = [
        beispiel_firma("A", 0.03, 0, 0, 10), beispiel_firma("B", 0.02, 0, 0, 15), beispiel_firma("C", 0.01, 0, 0, 5),
    ]
    firmen[2]["branche"] = "Andere"
    a, b, c = sorted(erstelle_rangliste(firmen), key=lambda firma: firma["ticker"])
    assert [a["punkte_ev_ebit"], b["punkte_ev_ebit"]] == [100, 0]   # nur A gegen B
    assert c["punkte_ev_ebit"] == 50                                # allein in der Branche
    assert [a["punkte_woche"], b["punkte_woche"], c["punkte_woche"]] == [100, 50, 0]   # alle gegen alle
    assert a["punkte_abstand_hoch"] == 50                           # alle gleich, also Mittelwert


def test_kurse_auswerten():
    tage = pd.bdate_range(end="2026-12-18", periods=250)   # endet an einem Freitag
    kurse = [100.0] * 250
    kurse[10] = 200.0      # das Jahreshoch liegt lange zurück
    kurse[-6] = 90.0       # Freitag der Vorwoche
    kurse[-1] = 99.0
    volumen = [1000] * 245 + [3000] * 5
    ergebnis = werte_kurse_aus(pd.DataFrame({"Close": kurse, "Volume": volumen}, index=tage))
    assert ergebnis["kurs"] == 99
    assert ergebnis["kurs_vorwoche"] == 90
    assert ergebnis["jahreshoch"] == 200
    assert ergebnis["durchschnitt_200"] == pytest.approx((198 * 100 + 90 + 99) / 200)
    assert ergebnis["volumen_woche"] == 3000
    assert ergebnis["volumen_jahr"] == 1040


def test_zu_wenige_kurse():
    tage = pd.bdate_range(end="2026-12-18", periods=50)
    with pytest.raises(ValueError):
        werte_kurse_aus(pd.DataFrame({"Close": [1.0] * 50, "Volume": [1] * 50}, index=tage))


def test_luecken_bei_yahoo():
    guv = pd.DataFrame([[None, None, 9], [None, -5, 8]], columns=[2026, 2025, 2024], dtype=float,
                       index=["Operating Income", "Total Operating Income As Reported"])
    assert lies_gewinn(guv) == -5                              # 2026 fehlt noch, 2025 steht in der zweiten Zeile
    assert lies_neuesten_wert(guv, "Operating Income") == 9
    assert lies_neuesten_wert(guv, "Gibt es nicht") is None
    with pytest.raises(ValueError):
        lies_gewinn(guv.drop(columns=[2025, 2024]))


def test_hinweise():
    vorwoche = beispiel_rangliste()
    heute = beispiel_rangliste()
    heute[1]["volumen"] = 2.5
    hinweise = finde_hinweise(heute, vorwoche)
    assert hinweise[0].startswith("Am stärksten gegen den DAX: Firma A (+4,0 %)")
    assert hinweise[1].startswith("Am schwächsten gegen den DAX: Firma C (-5,0 %)")
    assert "Auf dem höchsten Stand seit einem Jahr: Firma A" in hinweise
    assert "Ungewöhnlich viel gehandelt: Firma B (2,5-mal so viel wie sonst)" in hinweise
    heute[0]["rang"] = 11
    vorwoche[1]["rang"] = 12
    hinweise = finde_hinweise(heute, vorwoche)
    assert "Neu in den Top 10: Firma B" in hinweise
    assert "Nicht mehr in den Top 10: Firma A" in hinweise


def test_vergleich_mit_dax():
    vorher = [{"ticker": "A", "kurs": 100, "dax": 1000}]
    nachher = [{"ticker": "A", "kurs": 110, "dax": 1050}]
    top10, dax = vergleiche_mit_dax([vorher, nachher])
    assert top10 == pytest.approx(0.10)
    assert dax == pytest.approx(0.05)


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
    assert "Alpha &amp; Co" in html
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
