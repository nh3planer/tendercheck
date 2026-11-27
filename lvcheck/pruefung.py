from pathlib import Path

from . import plausibility, spellcheck
from .config import LV_EXTENSIONS, REPORT_HINTS, STANDARD_HINTS
from .lv_io import parse_lv, vergleiche
from .models import PruefErgebnis


def _alle_dateien(ordner: Path) -> list:
    dateien = [p for p in ordner.rglob("*") if p.is_file()]
    dateien.sort(key=lambda p: (len(p.parts), str(p).lower()))
    return dateien


def finde_dateien(ordner: Path, standard_name: str = None) -> dict:
    dateien = {"standard": None, "lv": [], "bericht": None}
    xlsx = []
    for p in _alle_dateien(ordner):
        n = p.name.lower()
        if p.suffix.lower() in LV_EXTENSIONS:
            xlsx.append(p)
        elif p.suffix.lower() in (".docx", ".txt") and any(h in n for h in REPORT_HINTS):
            dateien["bericht"] = p

    if standard_name:
        treffer = [p for p in xlsx if p.name == standard_name]
        if treffer:
            dateien["standard"] = treffer[0]
            dateien["lv"] = [p for p in xlsx if p != dateien["standard"]]
            return dateien

    for p in xlsx:
        n = p.name.lower()
        if any(h in n for h in STANDARD_HINTS):
            dateien["standard"] = p
            break
    if dateien["standard"] is None:
        unterordner = [p for p in xlsx if "standard" in str(p.parent.relative_to(ordner)).lower()]
        if len(unterordner) == 1:
            dateien["standard"] = unterordner[0]
    dateien["lv"] = [p for p in xlsx if p != dateien["standard"]]

    if dateien["standard"] is None and len(xlsx) == 1:
        dateien["standard"] = xlsx[0]
    return dateien


def fehlertext_standard(ordner: Path) -> str:
    xlsx = [p for p in _alle_dateien(ordner) if p.suffix.lower() in LV_EXTENSIONS]
    if not xlsx:
        return ("Keine Excel-Datei (.xlsx) im Projektordner gefunden. "
                "Bitte das Standard-LV und das Projekt-LV als .xlsx ablegen.")
    namen = "\n".join(f"  · {p.name}" + (f"  (Ordner: {p.parent.name})" if p.parent != ordner else "")
                      for p in xlsx)
    return ("Kein Standard-LV eindeutig erkannt.\n\n"
            "Gefundene Excel-Dateien:\n"
            f"{namen}\n\n"
            "Bitte im nächsten Schritt die Standard-LV-Datei manuell auswählen.\n"
            "Tipp: Alternativ die Datei mit „Standard“ im Namen versehen "
            "oder in einen Unterordner „Standard-LV“ legen.")


def pruefe_ordner(ordner: Path, standard_datei: Path = None) -> PruefErgebnis:
    standard_name = standard_datei.name if standard_datei else None
    dateien = finde_dateien(ordner, standard_name)
    if dateien["standard"] is None:
        raise FileNotFoundError(fehlertext_standard(ordner))
    if not dateien["lv"]:
        raise FileNotFoundError(
            "Kein Projekt-LV (.xlsx) gefunden. Der Ordner muss zusätzlich zum "
            "Standard-LV noch das zu prüfende LV enthalten.")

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
