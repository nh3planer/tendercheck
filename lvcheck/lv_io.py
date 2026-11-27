import re
import shutil
from pathlib import Path

from openpyxl import load_workbook

from .models import Abweichung, Position, PruefPosition

FELD_NAMEN = {
    "pos": ("pos", "pos-nr", "posnr", "position", "lfd", "nr"),
    "kurztext": ("kurztext", "kurz-text", "bezeichnung", "leistung", "text"),
    "langtext": ("langtext", "lang-text", "beschreibung", "detailtext"),
    "menge": ("menge", "anzahl", "mge", "qty"),
    "einheit": ("einheit", "einheiten", "mengeneinheit", "meh", "einh"),
    "ep": ("ep", "einzelpreis", "einzel-preis", "preis"),
}

IGNORE_PREFIXES = ("gesamtbetrag", "summe", "zwischensumme", "gesamtsumme", "nettobetrag", "seitenüberschrift")


def _norm(s: str) -> str:
    return re.sub(r"[\s\-_.:,;()]+", "", (s or "").strip().lower())


def _detect_columns(header: dict) -> dict:
    mapping = {}
    for field_name, hints in FELD_NAMEN.items():
        for idx, value in header.items():
            if value is None:
                continue
            n = _norm(str(value))
            if any(n == h or h in n for h in hints):
                if field_name not in mapping:
                    mapping[field_name] = idx
    if "pos" not in mapping:
        return {}
    if "kurztext" not in mapping and "langtext" in mapping:
        mapping["kurztext"] = mapping.pop("langtext")
    return mapping


def parse_lv(datei: Path) -> list:
    wb = load_workbook(datei, data_only=True)
    ws = wb.active
    header = {}
    header_row = None
    mapping = {}
    for row in ws.iter_rows(min_row=1, max_row=min(40, ws.max_row)):
        header = {c.column: (str(c.value).strip() if c.value is not None else None) for c in row}
        mapping = _detect_columns(header)
        if mapping:
            header_row = row[0].row
            break
    if header_row is None:
        mapping = {"pos": 1, "kurztext": 2, "langtext": 3, "menge": 4, "einheit": 5, "ep": 6}
        header_row = 1

    positionen = []
    for row in ws.iter_rows(min_row=header_row + 1, max_row=ws.max_row):
        def val(key):
            col = mapping.get(key)
            if col is None:
                return ""
            v = row[col - 1].value if len(row) >= col else None
            if v is None:
                return ""
            if isinstance(v, float) and v == int(v):
                v = int(v)
            return str(v).strip()

        pos_nr = val("pos")
        text_raw = val("kurztext")
        if not pos_nr or not text_raw:
            continue
        joined = _norm(f"{pos_nr}{text_raw}")
        if joined.startswith(IGNORE_PREFIXES) or any(_norm(p) in joined for p in IGNORE_PREFIXES):
            continue
        if re.fullmatch(r"[0-9]+(\.[0-9]+)*", pos_nr or "") is None and not pos_nr[0].isdigit():
            continue
        positionen.append(Position(
            pos_nr=pos_nr,
            kurztext=text_raw,
            langtext=val("langtext"),
            menge=val("menge"),
            einheit=val("einheit"),
            ep=val("ep"),
            row=row[0].row,
            source_file=str(datei),
        ))
    return positionen


def _mengen_norm(wert: str) -> float:
    try:
        return float((wert or "").replace(".", "").replace(",", "."))
    except ValueError:
        return -1.0


def vergleiche(standard: list, projekt: list) -> list:
    std_map = {p.pos_nr: p for p in standard}
    proj_map = {p.pos_nr: p for p in projekt}
    ergebnis = []
    alle_nr = []
    for p in projekt:
        if p.pos_nr not in alle_nr:
            alle_nr.append(p.pos_nr)
    for p in standard:
        if p.pos_nr not in alle_nr:
            alle_nr.append(p.pos_nr)

    def sort_key(nr):
        parts = re.findall(r"\d+", nr)
        return [int(x) for x in parts] or [10 ** 9]

    for nr in sorted(alle_nr, key=sort_key):
        std = std_map.get(nr)
        prj = proj_map.get(nr)
        pp = PruefPosition(projekt=prj, standard=std)
        if prj is None:
            pp.status = "FEHLT"
        elif std is None:
            pp.status = "ZUSAETZLICH"
        else:
            abw = []
            for feld in ("kurztext", "langtext", "menge", "einheit", "ep"):
                s, p = getattr(std, feld), getattr(prj, feld)
                if feld in ("kurztext", "langtext"):
                    if _norm(s) != _norm(p):
                        abw.append(Abweichung(feld, s, p))
                elif feld == "menge":
                    if _mengen_norm(s) != _mengen_norm(p):
                        abw.append(Abweichung(feld, s, p))
                elif s != p:
                    abw.append(Abweichung(feld, s, p))
            pp.abweichungen = abw
            pp.status = "ABWEICHUNG" if abw else "OK"
        ergebnis.append(pp)
    return ergebnis


def speichere_lv(datei: Path, positionen: list, ziel: Path = None) -> Path:
    """Schreibt die bearbeitete LV: Textkorrekturen übernehmen, gelöschte Positionen entfernen."""
    ziel = ziel or datei.with_name(datei.stem + "_geprüft" + datei.suffix)
    shutil.copy2(datei, ziel)
    wb = load_workbook(ziel)
    ws = wb.active
    loeschen = []
    for pos in positionen:
        if pos.geloescht:
            loeschen.append(pos.row)
            continue
        ws.cell(row=pos.row, column=1)
    for pos in positionen:
        if pos.geloescht:
            continue
    # Spalten anhand Header erneut ermitteln
    header = {}
    mapping = {}
    for row in ws.iter_rows(min_row=1, max_row=min(40, ws.max_row)):
        header = {c.column: (str(c.value).strip() if c.value is not None else None) for c in row}
        from .lv_io import _detect_columns
        mapping = _detect_columns(header)
        if mapping:
            break
    for pos in positionen:
        if pos.geloescht:
            continue
        for feld in ("kurztext", "langtext", "menge", "einheit", "ep"):
            col = mapping.get(feld)
            if col:
                ws.cell(row=pos.row, column=col, value=getattr(pos, feld))
    if loeschen:
        for row_nr in sorted(loeschen, reverse=True):
            ws.delete_rows(row_nr)
    wb.save(ziel)
    return ziel
