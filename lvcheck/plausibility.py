import re

from docx import Document

from .models import PlausibilitaetsBefund

KEYWORDS_MIN_LEN = 4
STOPPWOERTER = {
    "der", "die", "das", "und", "oder", "mit", "für", "von", "zum", "zur", "den", "dem",
    "eine", "einen", "einem", "einer", "des", "im", "in", "an", "auf", "aus", "bei",
    "sowie", "durch", "ist", "sind", "wird", "werden", "kann", "muss", "soll", "haben",
    "hat", "nicht", "auch", "wieder", "dabei", "hierbei", "dies", "diese", "dieser",
    "alles", "alle", " Positionen", "Position", "Wartung", "Inspektion", "Anlage",
    "Anlagen", "System", "Systeme", "Bereich", "Bereiche", "Raum", "Räume",
}

NUMMER_RE = re.compile(r"\d+(?:[.,]\d+)?")


def lies_bericht(datei) -> str:
    if datei.suffix.lower() == ".pdf":
        from .pdf_io import lies_pdf_text
        return lies_pdf_text(datei)
    if datei.suffix.lower() == ".docx":
        doc = Document(str(datei))
        parts = [p.text for p in doc.paragraphs]
        for t in doc.tables:
            for row in t.rows:
                for cell in row.cells:
                    parts.append(cell.text)
        return "\n".join(parts)
    return datei.read_text(encoding="utf-8", errors="replace")


def _fachbegriffe(text: str) -> set:
    worte = set()
    for token in re.findall(r"[A-Za-zÄÖÜäöüß][A-Za-zÄÖÜäöüß\-]{2,}", text or ""):
        low = token.lower().strip("-")
        if len(low) >= KEYWORDS_MIN_LEN and low not in STOPPWOERTER:
            worte.add(low)
    return worte


def pruefe(bericht_text: str, positionen: list, standard: list) -> list:
    """Vergleicht den technischen Bericht mit den LV-Positionen."""
    befunde = []
    bericht_worte = _fachbegriffe(bericht_text)
    if not bericht_worte:
        return [PlausibilitaetsBefund("BERICHT_LEER", "Technischer Bericht enthält keinen auswertbaren Text.")]

    lv_text = " ".join(
        p.text() for p in positionen if not p.geloescht
    ) + " " + " ".join(p.text() for p in standard)
    lv_worte = _fachbegriffe(lv_text)

    # 1) Fachbegriffe im Bericht, die in keinem LV vorkommen
    fehlend = sorted(bericht_worte - lv_worte)
    for wort in fehlend[:40]:
        befunde.append(PlausibilitaetsBefund(
            "BERICHT_OHNE_LV",
            f'Im Bericht genannt, aber in keinem LV gefunden: „{wort}“.',
            quelle="bericht",
        ))

    # 2) LV-Positionen ohne Bezug im Bericht (kein gemeinsamer Fachbegriff)
    for pos in positionen:
        if pos.geloescht:
            continue
        pos_worte = _fachbegriffe(pos.text())
        if pos_worte and not (pos_worte & bericht_worte):
            befunde.append(PlausibilitaetsBefund(
                "LV_OHNE_BEZUG",
                f"Position {pos.pos_nr} hat keinen inhaltlichen Bezug zum technischen Bericht.",
                pos_nr=pos.pos_nr,
                quelle="lv",
            ))

    # 3) Zahlenwerte im Bericht (z. B. Temperaturen, Mengen) gegen LV-Mengen
    bericht_zahlen = set(NUMMER_RE.findall(bericht_text))
    lv_zahlen = set()
    for p in positionen + standard:
        lv_zahlen.update(NUMMER_RE.findall(p.menge or ""))
        lv_zahlen.update(NUMMER_RE.findall(p.text()))
    fehlende_zahlen = {z for z in bericht_zahlen if z not in lv_zahlen}
    for zahl in sorted(fehlende_zahlen)[:20]:
        befunde.append(PlausibilitaetsBefund(
            "Zahl_UNPLAUSIBEL",
            f"Im Bericht genannter Wert „{zahl}“ erscheint in keinem LV.",
            quelle="bericht",
        ))
    return befunde
