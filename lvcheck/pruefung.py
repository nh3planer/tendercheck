from pathlib import Path

from . import plausibility, spellcheck
from .config import LV_EXTENSIONS, REPORT_HINTS, STANDARD_HINTS
from .lv_io import parse_lv, vergleiche
from .models import PruefErgebnis


def finde_dateien(ordner: Path) -> dict:
    dateien = {"standard": None, "lv": [], "bericht": None}
    kandidaten = [p for p in ordner.iterdir() if p.is_file()]
    for p in kandidaten:
        n = p.name.lower()
        if p.suffix.lower() in LV_EXTENSIONS:
            if any(h in n for h in STANDARD_HINTS):
                dateien["standard"] = p
            else:
                dateien["lv"].append(p)
        elif p.suffix.lower() in (".docx", ".txt") and any(h in n for h in REPORT_HINTS):
            dateien["bericht"] = p
    unterordner = ordner / "Standard-LV"
    if unterordner.is_dir():
        for p in unterordner.iterdir():
            if p.suffix.lower() in LV_EXTENSIONS:
                dateien["standard"] = p
                dateien["lv"] = [f for f in dateien["lv"] if f != p]
    return dateien


def pruefe_ordner(ordner: Path) -> PruefErgebnis:
    dateien = finde_dateien(ordner)
    if dateien["standard"] is None:
        raise FileNotFoundError(
            "Kein Standard-LV gefunden. Die Datei muss „Standard“ im Namen tragen "
            "oder im Unterordner „Standard-LV“ liegen.")
    if not dateien["lv"]:
        raise FileNotFoundError("Kein Projekt-LV (.xlsx) im Ordner gefunden.")

    standard = parse_lv(dateien["standard"])
    if not standard:
        raise ValueError(f"Standard-LV enthält keine erkennbaren Positionen: {dateien['standard'].name}")

    spellcheck.set_whitelist(
        [w for p in standard for w in (p.kurztext, p.langtext, p.einheit)])

    projekt_datei = dateien["lv"][0]
    projekt = parse_lv(projekt_datei)

    positionen = vergleiche(standard, projekt)
    ergebnis = PruefErgebnis(
        projekt_datei=str(projekt_datei),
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

    if dateien["bericht"]:
        bericht_text = plausibility.lies_bericht(dateien["bericht"])
        global_befunde = plausibility.pruefe(bericht_text, projekt, standard)
        ergebnis.global_befunde = global_befunde
        for b in global_befunde:
            if b.pos_nr:
                for pp in positionen:
                    if pp.pos_nr == b.pos_nr:
                        pp.plausibilitaet.append(b)
    return ergebnis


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
