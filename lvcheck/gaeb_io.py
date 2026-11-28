import re
import xml.etree.ElementTree as ET
from pathlib import Path

from .models import Position

GAEB_ERWEITERUNGEN = (".x31", ".x11", ".x81", ".x82", ".x21", ".x41", ".gaeb")

POS_RE = re.compile(r"^[\d]{1,4}([.\-–][\d]{1,4})*[a-z]?$")
TEXT_TAGS = {"textout", "complete", "text", "p", "span", "outline", "span1", "span2"}
NUM_TAGS = {"itemno", "pos", "posnr", "itemno_external"}


def _tagname(element) -> str:
    tag = element.tag if isinstance(element.tag, str) else ""
    return tag.split("}")[-1].lower() if tag else ""


def _ist_gaeb_xml(datei: Path) -> bool:
    if datei.suffix.lower() in GAEB_ERWEITERUNGEN:
        return True
    if datei.suffix.lower() != ".xml":
        return False
    try:
        kopf = datei.read_bytes()[:4096].decode("utf-8", errors="ignore").lower()
    except OSError:
        return False
    return "gaeb" in kopf


def _putz_nr(wert: str) -> str:
    return re.sub(r"\s+", "", (wert or "").strip())


def _lies_positionen(wurzel, datei):
    positionen = []
    for item in wurzel.iter():
        if _tagname(item) != "item":
            continue
        pos_nr = ""
        for kind in item:
            if _tagname(kind) in NUM_TAGS and kind.text:
                pos_nr = _putz_nr(kind.text)
                break
        if not pos_nr:
            pos_nr = item.get("Id") or ""
        if not pos_nr:
            continue

        qty = qu = up = ""
        texte = []
        for knoten in item.iter():
            name = _tagname(knoten)
            if name in NUM_TAGS:
                continue
            if name in ("qty", "quant"):
                qty = (knoten.text or "").strip()
            elif name in ("qu", "unit"):
                qu = (knoten.text or "").strip()
            elif name in ("up", "unitprice", "price"):
                up = (knoten.text or "").strip()
            elif name in TEXT_TAGS and knoten.text and knoten.text.strip():
                texte.append(knoten.text.strip())

        texte = [t for t in texte if t]
        kurztext = texte[0] if texte else ""
        langtext = " ".join(texte[1:]) if len(texte) > 1 else ""
        positionen.append(Position(
            pos_nr=pos_nr,
            kurztext=kurztext,
            langtext=langtext,
            menge=qty,
            einheit=qu,
            ep=up,
            source_file=str(datei),
            sheet="GAEB",
        ))
    return positionen


def parse_gaeb(datei: Path) -> list:
    """Liest Positionen aus einer GAEB-XML-Datei (z. B. .x31 Leistungsverzeichnis)."""
    baum = ET.parse(str(datei))
    wurzel = baum.getroot()
    positionen = _lies_positionen(wurzel, datei)
    return positionen
