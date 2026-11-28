import datetime
import json
from pathlib import Path

from . import plausibility, spellcheck
from .config import LV_EXTENSIONS, REPORT_HINTS, STANDARD_HINTS
from .lv_io import parse_lv, vergleiche
from .models import PruefErgebnis


def _log(ordner: Path, text: str) -> None:
    try:
        eintrag = f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S} {text}\n"
        (Path.home() / "TenderCheck_log.txt").open("a", encoding="utf-8").write(eintrag)
    except OSError:
        pass


def _alle_dateien(ordner: Path) -> list:
    dateien = [p for p in ordner.rglob("*") if p.is_file()]
    dateien.sort(key=lambda p: (len(p.parts), str(p).lower()))
    return dateien


def diagnose(ordner: Path) -> dict:
    """Sammelt alles Erkennbare im Ordner – auch für die Anzeige in der Oberfläche."""
    info = {"xlsx": [], "berichte": [], "andere": [], "alle_dateien": []}
    for p in _alle_dateien(ordner):
        rel = str(p.relative_to(ordner))
        info["alle_dateien"].append(rel)
        n = p.name.lower()
        if p.suffix.lower() in (".docx", ".txt", ".pdf") and any(h in n for h in REPORT_HINTS):
            info["berichte"].append(p)
        elif p.suffix.lower() in LV_EXTENSIONS:
            info["xlsx"].append(p)
        elif p.suffix.lower() in (".doc", ".xls"):
            info["andere"].append(p)
    return info


def finde_dateien(ordner: Path, standard_name: str = None,
                  projekt_name: str = None, bericht_name: str = None) -> dict:
    info = diagnose(ordner)
    xlsx = info["xlsx"]
    berichte = info["berichte"]

    dateien = {"standard": None, "lv": [], "bericht": None}
    if bericht_name:
        treffer = [p for p in berichte + info["andere"] if p.name == bericht_name]
        if treffer:
            dateien["bericht"] = treffer[0]
    elif len(berichte) == 1:
        dateien["bericht"] = berichte[0]

    if standard_name:
        treffer = [p for p in xlsx if p.name == standard_name]
        if treffer:
            dateien["standard"] = treffer[0]
    if dateien["standard"] is None:
        for p in xlsx:
            if any(h in p.name.lower() for h in STANDARD_HINTS):
                dateien["standard"] = p
                break
    if dateien["standard"] is None:
        unterordner = [p for p in xlsx if "standard" in str(p.parent.relative_to(ordner)).lower()]
        if len(unterordner) == 1:
            dateien["standard"] = unterordner[0]

    rest = [p for p in xlsx if p != dateien["standard"]]
    if not projekt_name:
        bericht_namen = {p.name for p in berichte}
        if len(rest) > 1:
            rest = [p for p in rest if p.name not in bericht_namen]
    if projekt_name:
        treffer = [p for p in rest if p.name == projekt_name]
        if treffer:
            dateien["lv"] = [treffer[0]]
        else:
            dateien["lv"] = rest
    else:
        dateien["lv"] = rest

    if dateien["standard"] is None and len(xlsx) == 1:
        dateien["standard"] = xlsx[0]
        dateien["lv"] = []
    _log(ordner, f"finde_dateien: standard={dateien['standard']} lv={dateien['lv']} bericht={dateien['bericht']}")
    return dateien


def fehlertext_standard(ordner: Path) -> str:
    info = diagnose(ordner)
    if not info["xlsx"]:
        extra = ""
        if info["andere"]:
            extra = ("\n\nHinweis: Diese Dateien könnten Excel/Word enthalten, "
                     "sind aber im falschen Format:\n  · " + "\n  · ".join(
                         f"{p.name} ({p.suffix})" for p in info["andere"]) +
                     "\nBitte in Excel als .xlsx speichern – oder als PDF verwenden (wird jetzt unterstützt).")
        return ("Keine Excel-Datei (.xlsx) im Projektordner gefunden.\n"
                "Ordnerinhalt:\n  · " + ("\n  · ".join(info["alle_dateien"][:20]) or "(leer)") + extra)
    namen = "\n".join(f"  · {p.relative_to(ordner)}" for p in info["xlsx"])
    return ("Kein Standard-LV eindeutig erkannt.\n\n"
            f"Excel-Dateien im Ordner:\n{namen}\n\n"
            "Lösung: Standard-LV-Datei manuell auswählen (nächster Dialog) "
            "oder Datei mit „Standard“ im Namen versehen bzw. in einen "
            "Unterordner „Standard-LV“ legen.")


def _lade_standard(datei, gaeb_optionen, standard_fix):
    if standard_fix:
        from .lv_io import parse_lv_fest
        return parse_lv_fest(datei, standard_fix.get("blatt", ""), standard_fix.get("mapping", {}))
    return parse_lv(datei, optionen=gaeb_optionen)


def _lade_projekt(datei, gaeb_optionen, projekt_fix):
    if projekt_fix:
        from .lv_io import parse_lv_fest
        return parse_lv_fest(datei, projekt_fix.get("blatt", ""), projekt_fix.get("mapping", {}))
    return parse_lv(datei, optionen=gaeb_optionen)


def pruefe_ordner(ordner: Path, standard_datei: Path = None,
                  projekt_datei: Path = None, bericht_datei: Path = None,
                  gaeb_optionen=None, standard_fix=None, projekt_fix=None) -> PruefErgebnis:
    standard_name = standard_datei.name if standard_datei else None
    projekt_name = projekt_datei.name if projekt_datei else None
    bericht_name = bericht_datei.name if bericht_datei else None
    dateien = finde_dateien(ordner, standard_name, projekt_name, bericht_name)
    _log(ordner, f"pruefe_ordner: {json.dumps({k: str(v) for k, v in dateien.items()})}")
    if dateien["standard"] is None:
        raise FileNotFoundError(fehlertext_standard(ordner))
    if not dateien["lv"]:
        raise FileNotFoundError(
            "Kein Projekt-LV gefunden (.xlsx oder PDF). Der Ordner muss zusätzlich zum "
            "Standard-LV noch das zu prüfende LV enthalten.\n\n"
            "Lösung: „Projekt-LV wählen…“ in der Werkzeugleiste oder eine zweite "
            "Excel-Datei in den Ordner legen.")

    standard = _lade_standard(dateien["standard"], gaeb_optionen, standard_fix)
    if not standard:
        raise ValueError(
            f"Standard-LV enthält keine erkennbaren Positionen: {dateien['standard'].name}\n\n"
            "Mögliche Ursachen:\n"
            "  · Das LV steht nicht auf dem ersten Tabellenblatt\n"
            "  · Ungewöhnliche oder fehlende Spaltentitel\n"
            "  · Die Positionsspalte enthält keine Nummern wie 1.1, 01.001 o. Ä.\n\n"
            "Lösungen:\n"
            "  · LV zusätzlich als PDF verwenden (Button „Standard-LV wählen…“)\n"
            "  · Oder ein Screenshot der Tabellen-Kopfzeile an den Support")

    spellcheck.set_whitelist(
        [w for p in standard for w in (p.kurztext, p.langtext, p.einheit)])

    projekt_datei_pfad = dateien["lv"][0]
    projekt = _lade_projekt(projekt_datei_pfad, gaeb_optionen, projekt_fix)
    if not projekt:
        raise ValueError(
            f"Projekt-LV enthält keine erkennbaren Positionen: {projekt_datei_pfad.name}\n\n"
            "Bitte im nächsten Schritt die Spalten zuordnen.")

    positionen = vergleiche(standard, projekt)
    ergebnis = PruefErgebnis(
        projekt_datei=str(projekt_datei_pfad),
        standard_datei=str(dateien["standard"]),
        bericht_datei=str(dateien["bericht"]) if dateien["bericht"] else "",
        positionen=positionen,
    )

    for pp in positionen:
        pos = pp.projekt
        if pos is None or pos.geloescht:
            continue
        pp.rechtschreib_fehler = spellcheck.pruefe_text(pos.text())
        if pp.standard is not None:
            std_fehler = spellcheck.pruefe_text(pp.standard.text())
            pp.rechtschreib_fehler = [(w, v) for w, v in pp.rechtschreib_fehler
                                      if w not in {fw for fw, _ in std_fehler}]
    return ergebnis


def plausibilitaet_pruefen(ergebnis: PruefErgebnis, ordner: Path, bericht_datei: Path = None) -> list:
    """Schritt 2 auf Anstoß: Plausibilitätsprüfung LV ↔ technischer Bericht."""
    if not ergebnis or not ergebnis.positionen:
        raise ValueError("Bitte zuerst das LV laden und mit dem Standard-LV vergleichen.")
    if bericht_datei is None:
        dateien = finde_dateien(ordner)
        bericht_datei = dateien.get("bericht")
    if bericht_datei is None:
        raise FileNotFoundError(
            "Kein technischer Bericht gefunden (.docx, .pdf oder .txt mit „Bericht“/„Report“ im Namen).\n"
            "Bitte den Bericht über „Bericht wählen…“ auswählen.")

    projekt = [pp.projekt for pp in ergebnis.positionen if pp.projekt is not None]
    standard = [pp.standard for pp in ergebnis.positionen if pp.standard is not None]
    bericht_text = plausibility.lies_bericht(Path(bericht_datei))
    befunde = plausibility.pruefe(bericht_text, projekt, standard)
    ergebnis.bericht_datei = str(bericht_datei)
    ergebnis.global_befunde = befunde
    for pp in ergebnis.positionen:
        pp.plausibilitaet = []
    for b in befunde:
        if b.pos_nr:
            for pp in ergebnis.positionen:
                if pp.pos_nr == b.pos_nr:
                    pp.plausibilitaet.append(b)
    return befunde


def auto_korrektur(ergebnis: PruefErgebnis) -> int:
    """Rechtschreibkorrektur automatisch anwenden; Rückgabe = Anzahl geänderter Positionen."""
    geaendert = 0
    for pp in ergebnis.positionen:
        pos = pp.projekt
        if pos is None or pos.geloescht:
            continue
        neu, changed = spellcheck.korrigiere_text(pos.kurztext)
        pos.kurztext = neu
        if pos.langtext:
            neu2, changed2 = spellcheck.korrigiere_text(pos.langtext)
            pos.langtext = neu2
            changed = changed or changed2
        if changed:
            geaendert += 1
            pp.bearbeitet = True
        pp.rechtschreib_fehler = spellcheck.pruefe_text(pos.text())
    return geaendert
