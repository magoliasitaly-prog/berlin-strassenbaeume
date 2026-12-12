# Linden, Linden, Linden – Wie vielfältig sind Berlins Straßenbäume?

Datengeschichte zu allen **434.765 Berliner Straßenbäumen** aus dem offenen Baumkataster, ausgewertet für alle **542 LOR-Planungsräume**.
Beitrag zum Open-Data-Ideenwettbewerb Berlin 2026/27.

**Webseite:** `index.html` (über GitHub Pages veröffentlicht) · **Poster (A1):** [`poster/poster_A1.pdf`](poster/poster_A1.pdf)

## Ergebnisse in Kürze

| Kennzahl | Wert |
|---|---|
| Anteil Linden (Gattung *Tilia*) an allen Straßenbäumen | 34,7 % |
| Anteil Winterlinde (*Tilia cordata*) | 17,6 % |
| Linde + Ahorn | 55 % |
| Planungsräume, die die 10-20-30-Faustregel erfüllen | 0 von 535 bewerteten |
| Planungsräume, in denen eine Gattung > 50 % stellt | 151 |
| Bäume seit ≥ 60 Jahren am Standort | 29 % (125.153) |
| Planungsräume mit Gattung > 50 % **und** > 40 % alten Bäumen | 41 |
| Lindenanteil unter Neupflanzungen seit 2015 (älterer Bestand) | 20 % (36 %) |
| Lindenanteil, wenn alle Bäume ≥ 60 Jahre im heutigen Mix ersetzt würden | 27 % |

## Daten

| Datensatz | Quelle | Lizenz |
|---|---|---|
| Baumbestand Berlin – [WFS], Layer `baumbestand:strassenbaeume` | [daten.berlin.de](https://daten.berlin.de/datensaetze/baumbestand-berlin-wfs-48ad3a23) · Senatsverwaltung für Mobilität, Verkehr, Klimaschutz und Umwelt | dl-de/zero-2.0 |
| Lebensweltlich orientierte Räume (LOR) (01.01.2021) – [WFS], Layer `lor_2021:a_lor_plr_2021` | [daten.berlin.de](https://daten.berlin.de/datensaetze/lebensweltlich-orientierte-raume-lor-01-01-2021-wfs-34c86848) · Amt für Statistik Berlin-Brandenburg | CC BY 3.0 DE |

Quellenvermerk LOR: *Amt für Statistik Berlin-Brandenburg / Lebensweltlich orientierte Räume (LOR) (01.01.2021)*.

## Ergebnisse (Ordner `data/`, CC BY 4.0)

- `planungsraeume_strassenbaeume.csv` / `.geojson` – Kennzahlen je Planungsraum (Bäume, Gattungen, häufigste Art/Gattung/Familie mit Anteil, Linden- und Ahornanteil, 10-20-30-Prüfung, Median-Pflanzjahr, Anteil ≥ 60 Jahre, Neupflanzungen ab 2015). GeoJSON in EPSG:25833, Geometrie vereinfacht (8 m).
- `gattungen_gesamt.csv`, `arten_gesamt.csv`, `familien_gesamt.csv`, `bezirke.csv`
- `bestand_nach_pflanzdekade.csv`, `neupflanzungen_vs_bestand.csv`, `kennzahlen.json`

## Reproduzieren

```bash
pip install numpy matplotlib opencv-python
python3 scripts/analyse.py --fetch   # lädt beide Datensätze vom WFS und rechnet alle Kennzahlen (data/)
python3 scripts/punktkarten.py       # Punktkarten (img/)
python3 scripts/seite.py             # baut index.html und poster/poster.html
node scripts/poster_pdf.js           # A1-PDF (benötigt Playwright/Chromium)
```

Ohne `--fetch` wird der lokale Cache `raw/berlin_trees_lor_raw.json.gz` verwendet (nicht im Repository; wird beim ersten Lauf erzeugt).

## Methode

1. Punkt-in-Polygon-Zuordnung jedes Straßenbaums zu seinem Planungsraum (72 Bäume liegen außerhalb).
2. Art = Gattung + Artepitheton aus `art_bot`, Sorten zusammengefasst; Familie über Zuordnungstabelle (APG IV) in `scripts/analyse.py`.
3. Standalter = 2026 − Pflanzjahr (entspricht `standalter`); Pflanzjahre außerhalb 1700–2026 werden ignoriert.
4. Planungsräume mit < 50 Straßenbäumen werden nicht bewertet (7).
5. 10-20-30-Regel nach Santamour (1990): häufigste Art ≤ 10 %, Gattung ≤ 20 %, Familie ≤ 30 %.

**Grenzen:** nur Straßenbäume mit Koordinate (keine Park-/Privatbäume); Pflanzjahr = Standalter, nicht biologisches Alter; gefällte Bäume fehlen (Dekadenverteilung = heutiger Bestand); keine Aussage zum Gesundheitszustand.

## Lizenzen

- Code (`scripts/`, `web/`): MIT, siehe `LICENSE`
- Texte, Grafiken, abgeleitete Daten: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.de), siehe `LICENSE-INHALTE.md`

## Hinweis zu KI

Bei Programmcode und Textentwürfen wurde ein KI-Assistent (Claude, Anthropic) unterstützend eingesetzt. Alle Zahlen werden durch den hier veröffentlichten Code aus den Originaldaten berechnet und sind nachprüfbar.
