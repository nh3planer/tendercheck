import re
import shutil
from pathlib import Path

from openpyxl import load_workbook

from .models import Abweichung, Position, PruefPosition

FELD_NAMEN = {
    "pos": ("pos", "pos-nr", "posnr", "position", "lfd", "nr", "lv-pos", "lfd-nr", "pos."),
    "kurztext": ("kurztext", "kurz-text", "bezeichnung", "leistung", "text", "pos-text",
                 "leistungsbeschreibung", "artikel", "titel"),
    "langtext": ("langtext", "lang-text", "beschreibung", "detailtext", "leistungstext",
                 "beschreibung der leistung"),
    "menge": ("menge", "anzahl", "mge", "qty", "mengen"),
    "einheit": ("einheit", "einheiten", "mengeneinheit", "meh", "einh", "einheiten"),
    "ep": ("ep", "einzelpreis", "einzel-preis", "preis", "unit-price"),
}

EINHEIT_TOKENS = ("m²", "m2", "qm", "m³", "m3", "m", "stk", "stück", "stck", "psch", "pausch",
                  "pos", "kg", "t", "h", "std", "mm", "cm", "kw", "mw", "kw", "ltr", "l",
                  "psch.", "raft", "schicht", "tag", "woche")

POS_RE = re.compile(r"^\d{1,4}([.\-–]\d{1,4})*[a-z]?$")
IGNORE_PREFIXES = ("gesamtbetrag", "summe", "zwischensumme", "gesamtsumme", "nettobetrag",
                   "seitenüberschrift", "gesamt")


def _norm(s: str) -> str:
    return re.sub(r"[\s\-_.:,;()]+", "", (s or "").strip().lower())


def _ist_pos_nr(wert: str) -> bool:
    return bool(wert) and bool(POS_RE.match(wert.strip()))


def _ist_zahl(wert) -> bool:
    try:
        float(str(wert).replace(".", "").replace(",", "."))
        return True
    except (ValueError, TypeError):
        return False


def _ist_einheit(wert: str) -> bool:
    n = _norm(wert)
    return bool(n) and any(_norm(t) == n for t in EINHEIT_TOKENS)


def _detect_columns(header: dict) -> dict:
    mapping = {}
    exakt = {}
    for idx, value in header.items():
        if value is None:
            continue
        n = _norm(str(value))
        for field_name, hints in FELD_NAMEN.items():
            if field_name in mapping:
                continue
            for h in hints:
                if n == h:
                    exakt[field_name] = idx
    mapping.update(exakt)
    for idx, value in header.items():
        if value is None:
            continue
        n = _norm(str(value))
        for field_name, hints in FELD_NAMEN.items():
            if field_name in mapping:
                continue
            if any(h in n for h in hints):
                mapping[field_name] = idx
    if "pos" not in mapping:
        return {}
    if "kurztext" not in mapping:
        mapping["kurztext"] = mapping.get("langtext")
    return {k: v for k, v in mapping.items() if v is not None}


def _heuristic_mapping(ws, max_scan=200):
    """Erkennt die Spalten über den Inhalt, wenn keine Kopfzeile gefunden wird."""
    n_cols = min(ws.max_column or 1, 30)
    stats = {c: {"pos": 0, "text": 0.0, "zahl": 0, "einheit": 0, "n": 0} for c in range(1, n_cols + 1)}
    for row in ws.iter_rows(min_row=1, max_row=min(max_scan, ws.max_row)):
        for c in range(1, n_cols + 1):
            v = row[c - 1].value if len(row) >= c else None
            if v is None or str(v).strip() == "":
                continue
            s = str(v).strip()
            st = stats[c]
            st["n"] += 1
            if _ist_pos_nr(s):
                st["pos"] += 1
            elif _ist_einheit(s):
                st["einheit"] += 1
            elif _ist_zahl(s):
                st["zahl"] += 1
            else:
                st["text"] += len(s)

    if not stats:
        return None, 0
    pos_kand = [c for c, st in stats.items() if st["pos"] >= max(2, st["n"] * 0.5)]
    if not pos_kand:
        return None, 0
    pos_col = min(pos_kand)
    rechts = [c for c in stats if c > pos_col]
    mapping = {"pos": pos_col}
    einheit_col = None
    for c in rechts:
        if stats[c]["einheit"] >= max(2, stats[c]["n"] * 0.3):
            einheit_col = c
            break
    if einheit_col:
        mapping["einheit"] = einheit_col
    text_spalten = {mapping.get("kurztext"), mapping.get("langtext"), einheit_col, pos_col}
    # Menge: Zahlenspalte direkt links neben der Einheit
    if einheit_col and einheit_col - 1 > pos_col:
        links = stats[einheit_col - 1]
        if (links["zahl"] + links["pos"]) >= 2 and links["text"] == 0:
            mapping["menge"] = einheit_col - 1
    # Kurztext/Langtext: Textspalten ohne Zahlen
    text_kandidaten = [c for c in rechts
                       if c != einheit_col and stats[c]["n"] >= 2
                       and stats[c]["text"] > 0 and (stats[c]["zahl"] + stats[c]["pos"]) < stats[c]["n"]]
    if text_kandidaten:
        mapping["kurztext"] = min(text_kandidaten)
        weitere = [c for c in text_kandidaten if c != mapping["kurztext"]]
        if weitere:
            mapping["langtext"] = min(weitere)
    # EP: erste freie Zahlenspalte rechts der Menge/Einheit
    belegt = set(mapping.values())
    zahl_cols = [c for c in rechts
                 if c not in belegt and c not in text_kandidaten
                 and (stats[c]["zahl"] + stats[c]["pos"]) >= 2 and stats[c]["text"] == 0]
    if "menge" not in mapping and zahl_cols:
        mapping["menge"] = min(zahl_cols)
        belegt.add(mapping["menge"])
        zahl_cols = [c for c in zahl_cols if c != mapping["menge"]]
    if zahl_cols:
        mapping["ep"] = min(zahl_cols)
    return mapping, pos_col


def _parse_sheet(ws, datei):
    header = {}
    mapping = {}
    header_row = None
    for row in ws.iter_rows(min_row=1, max_row=min(60, ws.max_row)):
        header = {c.column: (str(c.value).strip() if c.value is not None else None) for c in row}
        mapping = _detect_columns(header)
        if mapping:
            header_row = row[0].row
            break
    if header_row is None:
        mapping, pos_col = _heuristic_mapping(ws)
        if mapping is None:
            return []
        start_row = 1
    else:
        start_row = header_row + 1

    positionen = []
    for row in ws.iter_rows(min_row=start_row, max_row=ws.max_row):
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
        kurztext = val("kurztext")
        langtext = val("langtext")
        if not pos_nr or not _ist_pos_nr(pos_nr):
            continue
        if not kurztext and not langtext:
            continue
        joined = _norm(f"{pos_nr}{kurztext}{langtext}")
        if any(_norm(p) in joined for p in IGNORE_PREFIXES):
            continue
        positionen.append(Position(
            pos_nr=pos_nr,
            kurztext=kurztext,
            langtext=langtext,
            menge=val("menge"),
            einheit=val("einheit"),
            ep=val("ep"),
            row=row[0].row,
            source_file=str(datei),
            sheet=ws.title,
            mapping=mapping,
        ))
    return positionen


def parse_lv(datei: Path) -> list:
    """Liest alle Tabellenblätter und liefert die Positionen des Blattes mit den meisten Positionen."""
    wb = load_workbook(datei, data_only=True, read_only=False)
    beste = []
    for ws in wb.worksheets:
        try:
            positionen = _parse_sheet(ws, datei)
        except Exception:
            continue
        if len(positionen) > len(beste):
            beste = positionen
        if len(beste) >= 5 and ws is wb.active:
            break
    return beste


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
    loeschen = [pos.row for pos in positionen if pos.geloescht]
    header = {}
    mapping = {}
    for row in ws.iter_rows(min_row=1, max_row=min(60, ws.max_row)):
        header = {c.column: (str(c.value).strip() if c.value is not None else None) for c in row}
        mapping = _detect_columns(header)
        if mapping:
            break
    if not mapping:
        mapping = positionen[0].mapping if positionen and positionen[0].mapping else {}
    for pos in positionen:
        if pos.geloescht:
            continue
        for feld in ("kurztext", "langtext", "menge", "einheit", "ep"):
            col = (pos.mapping or {}).get(feld) or mapping.get(feld)
            if col:
                ws.cell(row=pos.row, column=col, value=getattr(pos, feld))
    if loeschen:
        for row_nr in sorted(loeschen, reverse=True):
            ws.delete_rows(row_nr)
    wb.save(ziel)
    return ziel
