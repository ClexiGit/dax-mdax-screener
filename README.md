# Aktien-Screener für DAX und MDAX

Welche deutschen Aktien laufen gerade gut und sind trotzdem fair bewertet? Dieser Screener wertet jede Woche 80 Firmen
aus DAX und MDAX mit fünf Kennzahlen aus, erstellt eine Rangliste und schickt sie zusammen mit den Auffälligkeiten der
Woche per E-Mail.

![Bericht vom 27.12.2026](beispiel/bericht.png)

*Ausschnitt aus dem Bericht vom 27.12.2026. Der ganze Bericht mit allen 80 Firmen liegt in
[beispiel/bericht-komplett.png](beispiel/bericht-komplett.png). Quelle der Daten: Yahoo Finance.*

## Die fünf Kennzahlen

| Kennzahl | Rechnung | Frage dahinter |
|---|---|---|
| Woche gegen DAX | Kursveränderung in sieben Tagen − Veränderung des DAX | Bewegt sich nur diese Aktie oder der ganze Markt? |
| Abstand zum Jahreshoch | Kurs / höchster Schlusskurs der letzten zwölf Monate − 1 | Wie weit ist die Aktie von ihrem Hoch entfernt? |
| Abstand zur 200-Tage-Linie | Kurs / Durchschnittskurs der letzten 200 Börsentage − 1 | Zeigt der längere Trend nach oben oder unten? |
| Volumen | Handel der letzten fünf Börsentage / Durchschnitt des Jahres | Wird die Aktie ungewöhnlich viel gehandelt? |
| Bewertung (EV/EBIT) | (Börsenwert + Schulden − Bargeld + Minderheiten) / EBIT | Wie teuer ist die Firma? |

EBIT ist der operative Gewinn aus dem letzten Jahresabschluss, also vor Zinsen und Steuern.

## So entsteht die Note

1. In jeder Kennzahl bekommt die beste Firma 100 Punkte und die schlechteste 0. Kurskennzahlen werden mit allen
   80 Firmen verglichen, die Bewertung nur mit der eigenen Branche.
2. Die Note ist der Durchschnitt aus Woche, Jahreshoch, 200-Tage-Linie und Bewertung. Alle vier zählen gleich viel.
3. Das Volumen steht im Bericht, zählt aber nicht für die Note: Viel Handel kann eine gute oder eine schlechte
   Nachricht bedeuten.

Oben stehen damit Aktien, die gut laufen und trotzdem fair bewertet sind.

## Umgang mit fehlerhaften Daten

- Fehlt der Gewinn des neuesten Jahres, zählt das letzte Jahr mit einer Angabe.
- Firmen mit Verlust gelten nie als günstig, sondern bekommen bei der Bewertung die schlechteste Wertung.
- Dividenden werden aus den Kursen herausgerechnet, damit eine Auszahlung nicht wie ein Kursverlust aussieht.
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

- Die Rangliste sagt, welche Aktien gerade gut laufen und wie teuer sie sind. Ob eine Firma gut geführt ist, zeigt sie nicht.
- Was gut gelaufen ist, muss nicht weiter gut laufen. Der Bericht misst deshalb mit, wie sich die Top 10 gegen den DAX schlagen.
- Drei der vier Notenbausteine hängen am Kurs. Der Trend zählt also stärker als die Bewertung.
- Bei Autoherstellern enthalten die Schulden auch das Leasing- und Kreditgeschäft. Ihre Bewertung wirkt deshalb höher.
- Banken, Versicherer und andere Finanzfirmen (Deutsche Börse, DWS, flatexDEGIRO) fehlen, weil EV/EBIT dort nicht passt.
  Die Porsche SE fehlt, weil sie nur Beteiligungen hält.
- DAX und MDAX ändern sich mehrmals im Jahr. `firmen.csv` muss dann angepasst werden.

Die Liste liefert Ideen zum Prüfen und ist keine Anlageberatung.
