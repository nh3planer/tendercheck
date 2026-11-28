# TenderCheck – LV-Prüfung für Eckert & Partner

Interaktives Prüfwerkzeug für Leistungsverzeichnisse: vergleicht das Standard-LV mit dem Projekt-LV, korrigiert die Rechtschreibung automatisch, prüft die Plausibilität gegen den technischen Bericht und exportiert das Ergebnis als PDF – im Original-Branding von [kaelteplaner.de](https://www.kaelteplaner.de/).

## Funktionen

- **LV-Vergleich:** Standard-LV ↔ Projekt-LV pro Position (Text, Menge, Einheit, Preis). Kennzeichnung als *OK / Abweichung / Fehlt / Zusätzlich*.
- **Formate:** Excel (.xlsx/.xlsm), **PDF** (LVs und Berichte) und **GAEB-XML** (.x31/.x11/.x81/.x82/.gaeb). Bearbeitete LVs werden immer als Excel gespeichert.
- **Einlese-Optionen (GAEB):** Dialog mit Textfassung (nur Kurztext / Kurz- und Langtext), Austauschphase (81/82/83/84/86/alle) und GAEB-Version – öffnet sich automatisch beim Auswählen einer GAEB-Datei, dauerhaft über Button **„Einlese-Optionen…“**.
- **Rechtschreibkorrektur (deutsch):** automatische Korrektur eindeutiger Fehler; Fachbegriffe aus dem Standard-LV gelten als korrekt und werden als Vorschläge genutzt.
- **Plausibilitätsprüfung:** Abgleich des technischen Berichts (.docx oder .txt) mit den LVs – Fachbegriffe ohne LV-Bezug, LV-Positionen ohne Berichts-Bezug, im Bericht genannte Zahlen ohne LV-Bezug.
- **Interaktive Bearbeitung:** Doppelklick auf eine Position → Text/Menge/Einheit/Preis bearbeiten, Rechtschreibung korrigieren, Standard wiederherstellen oder Position **löschen**.
- **Speichern:** korrigiertes LV wird als `*_geprüft.xlsx` gespeichert (gelöschte Positionen werden entfernt).
- **PDF-Export:** Prüfprotokoll mit allen Markierungen in den E&P-Farben, wahlweise nur mit Befunden oder vollständig.

## Installation (Windows)

**Variante A – als EXE (empfohlen für alle Mitarbeiter):**
1. Auf einem Windows-PC mit Python: `build_exe.bat` doppelklicken.
2. Die erzeugte Datei `dist\TenderCheck.exe` an alle verteilen – **eine einzelne Datei, kein Python nötig** auf den Ziel-PCs.

**Variante B – mit Python:**

1. [Python 3.10+](https://www.python.org/downloads/) installieren („Add python.exe to PATH" aktivieren).
2. Diesen Ordner herunterladen/zkopieren.
3. `install_windows.bat` doppelklicken.
4. Start jederzeit über `start_windows.bat`.

Mac/Linux: `pip install -r requirements.txt`, dann `./start_mac_linux.sh`.

## Projektordner-Struktur

Pro Projekt ein Ordner mit:

```
MeinProjekt/
├── Standard-LV.xlsx          (Excel, PDF oder GAEB .x31 – oder eine Datei mit „Standard" im Namen,
│                               oder Unterordner „Standard-LV/")
├── Projekt-LV.xlsx            (das zu prüfende LV; Excel, PDF oder GAEB)
└── Technischer Bericht.pdf   (optional; auch .docx/.txt, Name enthält „Bericht"/„Report")
```

Falls Dateien nicht automatisch erkannt werden: Buttons **„Standard-LV wählen…“**, **„Projekt-LV wählen…“**, **„Bericht wählen…“** – die Auswahl wird pro Ordner gespeichert.

## Bedienung

1. **Projektordner wählen…** – die Prüfung startet automatisch.
2. Tabelle zeigt alle Positionen mit farbigen Status (Filter „nur Befunde" standardmäßig aktiv).
3. **Doppelklick** auf eine Position öffnet den Editor: bearbeiten, korrigieren, Standard übernehmen oder löschen.
4. **Rechtschreibung automatisch korrigieren** übernimmt eindeutige Vorschläge für alle Positionen.
5. **LV speichern** schreibt `Projekt-LV_geprüft.xlsx` in den Projektordner.
6. **Als PDF exportieren…** erzeugt das Prüfprotokoll mit Markierungen.

## Entwicklung

```bash
pip install -r requirements.txt
python -m pytest tests/
python main.py --selftest
```

EXE-Neubau: `python -m PyInstaller --clean --noconfirm TenderCheck.spec` (oder `build_exe.bat`).

Logo austauschen: `lvcheck/assets/ep_logo.png` durch die gewünschte Datei ersetzen (PNG, transparent, breit ~2000 px).
