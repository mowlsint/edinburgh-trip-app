# Edinburgh Trip App – Datenbasis

Statische HTML-App zur geplanten Edinburgh-Reise 19.–21.02.2027 (Gesamtreise 18.–22.02.2027). App v0.1.9 · Dorstan House als Unterkunftsoption · Schnellfilter für Frühstück, B&B → Innenstadt, Livemusik und freien Eintritt.

## Inhalt

- `data/edinburgh_master_v1_2.json` – aktiver POI-Masterdatensatz v1.3 inkl. Emergency-&-Help-Bereich (160 POIs)
- `data/edinburgh_master_v1_1.json` – historische Archivversion
- `data/emergency_contacts.json` – kompakter Datensatz nur für den Notfall-Screen
- `config/private.example.json` – Vorlage für persönliche Reisedaten
- `docs/EMERGENCY_SCREEN.md` – UI-Spezifikation des Notfallbuttons
- `docs/GITHUB.md` – Upload und GitHub-Pages-Anleitung

## Datenschutz

**Keine persönlichen Daten in ein öffentliches Repository committen.**
`config/private.json`, Buchungsunterlagen, Passdaten, Versicherungsnummern oder medizinische Informationen
werden durch `.gitignore` ausgeschlossen.

Öffentliche Kontaktinformationen wie NHS, Polizei, DFDS-Terminals oder die öffentliche Telefonnummer
der Unterkunft können im Repository liegen.

## Datenqualität

Alle 121 bisherigen POIs wurden am 25.12.2026 überprüft und 39 neue ergänzt. Öffnungszeiten sind Quellen-Snapshots, unklare oder reisespezifisch eingeschränkte Öffnungen sind markiert und müssen kurz vor der Reise 2027
nochmals geprüft werden. Crowd-Werte im POI-Datensatz sind Planungsprognosen, keine Live-Daten.

## Taschenstadtplan (A3)

[print-guide.html](print-guide.html) bietet eine feste zweitseitige A3-Hochformat-Druckansicht: Übersicht plus zwei Detailkarten, stabile Kategorienkennungen, Planquadrate, Nordpfeile und Maßstabsleisten. Standard 72 Orte; individuell bis 80 auswählbar (abhängig von Textlänge). PDF über Druckdialog oder Standard-PDF. Kartengrundlage liegt als lokale Vektorkarte unter `print-maps/`; Quellen, Rebuild und Lizenz siehe dort. Deckung: Zentrum bis Newington, keine Fernziele. Positionen und Öffnungszeiten bleiben vor Ort zu prüfen.
