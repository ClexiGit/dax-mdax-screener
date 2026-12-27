# Aktien-Screener für DAX und MDAX

Welche deutschen Unternehmen sind gut geführt, solide finanziert und trotzdem fair bewertet? Dieser Screener bewertet
jede Woche 80 Firmen aus DAX und MDAX nach fünf Kennzahlen, vergleicht jede Firma mit ihrer Branche und schickt die
Rangliste mit allen Veränderungen zur Vorwoche per E-Mail.

![Bericht vom 27.12.2026](beispiel/bericht.png)

*Ausschnitt aus dem ersten echten Bericht vom 27.12.2026. Der ganze Bericht mit allen 80 Firmen liegt in
[beispiel/bericht-komplett.png](beispiel/bericht-komplett.png). Quelle der Daten: Yahoo Finance.*

## Die fünf Kennzahlen

| Kennzahl | Rechnung | Frage dahinter |
|---|---|---|
| Kapitalrendite (ROCE) | EBIT / (Bilanzsumme − kurzfristige Schulden) | Was verdient die Firma mit ihrem Kapital? |
| EBIT-Marge | EBIT / Umsatz | Was bleibt von einem Euro Umsatz übrig? |
| Umsatzwachstum | Durchschnitt pro Jahr, bis zu drei Jahre | Wächst die Firma? |
| Verschuldung | (Schulden − Bargeld) / EBITDA, mindestens 0 | Wie schwer wiegen die Schulden? |
| Bewertung (EV/EBIT) | (Börsenwert + Nettoschulden + Minderheiten) / EBIT | Wie teuer ist die Firma? |

EBIT ist hier der operative Gewinn: vor Zinsen, Steuern und den meisten Einmaleffekten. EBITDA rechnet zusätzlich die Abschreibungen heraus.

## So entsteht die Note

1. In jeder Kennzahl bekommt die beste Firma der Branche 100 Punkte und die schlechteste 0.
2. Kapitalrendite, Marge und Wachstum ergeben zusammen die Qualität.
3. Note = 50 % Qualität + 20 % Verschuldung + 30 % Bewertung.

## Umgang mit fehlerhaften Daten

Kostenlose Finanzdaten haben Lücken. Der Screener fängt die häufigsten Fälle ab:

- Ein neues Geschäftsjahr zählt erst, wenn alle nötigen Zahlen da sind.
- Umsätze stehen in zwei Quellzeilen. Fehlt eine oder ist sie offensichtlich zu klein, gilt die andere.
- Margen oder Kapitalrenditen über 100 % werden aussortiert.
- Fehlen Daten für mehr als 20 % der Firmen, bricht der Lauf ab, statt eine schiefe Rangliste zu verschicken.

## Ausprobieren

    pip install -r requirements.txt
    python screener.py      # echter Lauf, dauert einige Minuten
    pytest                  # prüft die Rechenwege

## Aufbau

- `screener.py`: startet alles
- `daten.py`: holt die Zahlen von Yahoo Finance
- `kennzahlen.py`: rechnet Kennzahlen und Note aus
- `bericht.py`: vergleicht mit der Vorwoche und schreibt den Bericht
- `firmen.csv`: die 80 Firmen mit Branche (Stand 27.12.2026)
- `beispiel/`: der Bericht vom 27.12.2026
- `test_screener.py`: prüft die Rechenwege

## Wochenbericht einrichten

`.github/workflows/woche.yml` startet den Screener jeden Sonntagmorgen. Das geht nur sinnvoll in einer privaten Kopie,
weil dabei jede Woche Kursdaten gespeichert werden.

Unter Settings → Secrets and variables → Actions braucht die Kopie:

- Variable `WOCHENBERICHT` mit dem Wert `an`
- Secret `MAIL_ABSENDER`: die vollständige GMX-Adresse
- Secret `MAIL_PASSWORT`: ein [App-Passwort von GMX](https://hilfe.gmx.net/sicherheit/2fa/anwendungsspezifisches-passwort.html)
- Secret `MAIL_EMPFAENGER`: optional, sonst geht der Bericht an den Absender

In GMX muss außerdem der [Zugriff per POP3 und IMAP](https://hilfe.gmx.net/pop-imap/einschalten.html) eingeschaltet sein.

## Grenzen

- Banken, Versicherer und andere Finanzfirmen (Deutsche Börse, DWS, flatexDEGIRO) fehlen, weil Schulden und Margen
  dort etwas anderes bedeuten. Die Porsche SE fehlt, weil sie nur Beteiligungen hält.
- Bei Autoherstellern enthalten die Schulden auch das Leasing- und Kreditgeschäft. Sie wirken deshalb höher.
- Einmaleffekte wie Abschreibungen auf Zukäufe zählen meist nicht mit. Delivery Hero sieht deshalb besser aus als im
  Geschäftsbericht.
- Hat eine Firma große Teile abgespalten oder verkauft (zum Beispiel Continental), wirkt ihr Umsatz geschrumpft.
- Wird ein großer Kredit bald fällig, sinkt das langfristige Kapital und die Kapitalrendite wirkt zu hoch (Ionos).
- Yahoo-Daten haben Lücken und Fehler. Der Screener nimmt nur vollständige Jahre und sortiert unmögliche Werte aus.
  Vor einer Entscheidung immer mit dem Geschäftsbericht vergleichen.
- Manche Branchengruppen sind mit vier Firmen klein. Ein Platz Unterschied macht dort viele Punkte aus.
- Gewinn, Umsatz und Bilanz stammen aus dem letzten Jahresabschluss und sind bis zu einem guten Jahr alt. Schulden und
  Bargeld sind der neueste Stand bei Yahoo und können sich deshalb auch unter dem Jahr ändern.
- Der Vergleich mit dem DAX lässt bei den Top 10 Dividenden weg, der DAX enthält sie. Er ist also eher streng.
- DAX und MDAX ändern sich mehrmals im Jahr. `firmen.csv` muss dann angepasst werden.

Die Liste liefert Ideen zum Prüfen und ist keine Anlageberatung.
