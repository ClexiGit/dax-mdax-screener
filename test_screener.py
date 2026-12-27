"""Prüft die Rechenwege mit kleinen Zahlen, die man im Kopf nachrechnen kann."""

import pandas as pd
import pytest

import screener
from daten import lies_umsaetze, neuestes_volles_jahr
from bericht import finde_hinweise, vergleiche_mit_dax
from kennzahlen import GEWICHTE, berechne_kennzahlen, erstelle_rangliste

FIRMA = {
    "umsaetze": [1331, 1210, 1100, 1000], "ebit": 133.1, "ebitda": 200, "bilanzsumme": 1500,
    "kurzfristige_schulden": 169, "schulden": 500, "bargeld": 100, "boersenwert": 900, "minderheiten": 31,
}


def test_kennzahlen_von_hand_nachgerechnet():
    k = berechne_kennzahlen(FIRMA)
    assert k["roce"] == pytest.approx(0.10)           # 133,1 / (1500 - 169)
    assert k["marge"] == pytest.approx(0.10)          # 133,1 / 1331
    assert k["wachstum"] == pytest.approx(0.10)       # dreimal 10 % hintereinander
    assert k["verschuldung"] == pytest.approx(2.0)    # (500 - 100) / 200
    assert k["ev_ebit"] == pytest.approx(10.0)        # (900 + 400 + 31) / 133,1


def test_verlust_ist_nicht_guenstig():
    k = berechne_kennzahlen({**FIRMA, "ebit": -50, "ebitda": -10})
    assert k["ev_ebit"] == float("inf")
    assert k["verschuldung"] == float("inf")


def test_mehr_bargeld_als_schulden_zaehlt_als_schuldenfrei():
    assert berechne_kennzahlen({**FIRMA, "bargeld": 800})["verschuldung"] == 0


def tabelle():
    basis = {"branche": "Test", "kurs": 100.0, "boersenwert": 1.0, "geschaeftsjahr": "2025-12-31", "marge": 0.1, "wachstum": 0.1}
    return pd.DataFrame([
        {**basis, "ticker": "A", "name": "Gut", "roce": 0.3, "verschuldung": 0.0, "ev_ebit": 10.0},
        {**basis, "ticker": "B", "name": "Mittel", "roce": 0.2, "verschuldung": 1.0, "ev_ebit": 15.0},
        {**basis, "ticker": "C", "name": "Verlust", "roce": -0.1, "verschuldung": 9.0, "ev_ebit": float("inf")},
    ])


def test_rangliste():
    r = erstelle_rangliste(tabelle())
    assert list(r["name"]) == ["Gut", "Mittel", "Verlust"]
    assert list(r["preis"]) == [100, 50, 0]
    assert sum(GEWICHTE.values()) == pytest.approx(1)


def test_vergleich_nur_innerhalb_der_branche():
    t = tabelle()
    t.loc[2, "branche"] = "Andere"
    r = erstelle_rangliste(t).set_index("ticker")
    assert r.loc["C", "preis"] == 50                  # allein in der Branche: neutral
    assert r.loc["B", "preis"] == 0


def test_hinweis_wenn_gute_firma_guenstiger_wird():
    alt = erstelle_rangliste(tabelle())
    neu = alt.copy()
    neu.loc[neu["ticker"] == "A", "ev_ebit"] = 8.0
    assert any("20,0 % günstiger" in h for h in finde_hinweise(neu, alt))
    assert finde_hinweise(alt, alt) == []


def test_vergleich_mit_dax():
    verlauf = pd.DataFrame({
        "datum": ["2026-01-04", "2026-01-04", "2026-01-11", "2026-01-11"], "ticker": ["A", "B", "A", "B"],
        "rang": [1, 11, 1, 11], "kurs": [100, 100, 110, 50], "dax": [1000, 1000, 1050, 1050],
    })
    v = vergleiche_mit_dax(verlauf)
    assert v["top10"] == pytest.approx(0.10)          # nur A war in den Top 10
    assert v["dax"] == pytest.approx(0.05)


def test_zwei_laeufe_ohne_internet(tmp_path, monkeypatch):
    """Spielt zwei Wochen durch: speichern, vergleichen, Bericht schreiben."""
    firmen = pd.DataFrame({"ticker": ["A", "B"], "name": ["Alpha & Co", "Beta"], "index": "DAX", "branche": "Test"})
    firmen.to_csv(tmp_path / "firmen.csv", index=False)
    monkeypatch.setattr(screener, "ORDNER", tmp_path)
    monkeypatch.setattr(screener, "VERLAUF", tmp_path / "daten" / "verlauf.csv")
    monkeypatch.setattr(screener, "hole_dax", lambda: 20000.0)
    monkeypatch.setattr(screener.sys, "argv", ["screener.py"])

    for tag, wert in [("2026-01-04", 900), ("2026-01-11", 700)]:
        class Tag:
            @staticmethod
            def today():
                return pd.Timestamp(tag).date()
        monkeypatch.setattr(screener, "date", Tag)
        a = {**FIRMA, "ebit": 200, "kurs": wert / 10, "boersenwert": wert, "geschaeftsjahr": "2025-12-31"}
        b = {**FIRMA, "ebit": -5, "kurs": 50.0, "geschaeftsjahr": "2025-12-31"}
        monkeypatch.setattr(screener, "hole_alle", lambda f: ({"A": a, "B": b}, {}))
        screener.main()

    verlauf = pd.read_csv(tmp_path / "daten" / "verlauf.csv")
    assert len(verlauf) == 4
    html = (tmp_path / "berichte" / "2026-01-11.html").read_text(encoding="utf-8")
    assert "Alpha &amp; Co ist eine gute Firma" in html
    assert "negativ" in html
    assert "<td>5,7</td><td>6,7</td>" in html   # Alpha: Bewertung jetzt und in der Vorwoche
    assert "<b>Alpha &amp; Co</b>" in html and "<b>Beta</b>" in html   # alle Firmen stehen in der Liste


def test_umgang_mit_luecken_bei_yahoo():
    jahre = pd.to_datetime(["2026-09-30", "2025-09-30", "2024-09-30"])
    leer = float("nan")
    guv = pd.DataFrame([[23, leer, 90], [120, 100, 90], [leer, 10, 9], [leer, 5, 5]], columns=jahre,
                       index=["Total Revenue", "Operating Revenue", "Operating Income", "Reconciled Depreciation"])
    bilanz = pd.DataFrame([[200, 180], [50, 40]], columns=jahre[1:], index=["Total Assets", "Current Liabilities"])
    jahr, zahlen = neuestes_volles_jahr(guv, bilanz)
    assert jahr == jahre[1]                            # 2026 ist noch unvollständig
    assert zahlen["ebit"] == 10
    assert lies_umsaetze(guv, jahr) == [100, 90]
    assert lies_umsaetze(guv, jahre[0])[0] == 120      # der falsche Wert 23 wird ignoriert


def test_unplausible_zahlen_fliegen_raus():
    with pytest.raises(ValueError):
        berechne_kennzahlen({**FIRMA, "umsaetze": [23]})


def test_mail_geht_ueber_gmx(monkeypatch):
    gesendet = {}

    class FalscherServer:
        def __init__(self, server, port, timeout):
            gesendet["server"] = server
        def __enter__(self):
            return self
        def __exit__(self, *fehler):
            return False
        def login(self, name, passwort):
            gesendet["login"] = (name, passwort)
        def send_message(self, mail):
            gesendet["mail"] = mail

    monkeypatch.setattr(screener.smtplib, "SMTP_SSL", FalscherServer)
    monkeypatch.setenv("MAIL_ABSENDER", "test@gmx.example")
    monkeypatch.setenv("MAIL_PASSWORT", "geheim")
    monkeypatch.setenv("MAIL_EMPFAENGER", "")          # leer: Bericht geht an den Absender
    screener.sende_mail("Betreff", "<p>Grüße</p>")
    assert gesendet["server"] == "mail.gmx.net"
    assert gesendet["login"] == ("test@gmx.example", "geheim")
    assert gesendet["mail"]["To"] == "test@gmx.example"
