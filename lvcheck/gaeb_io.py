import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

from .models import Position

GAEB_ERWEITERUNGEN = (".x31", ".x11", ".x81", ".x82", ".x21", ".x41", ".gaeb", ".x84", ".x86")

POS_RE = re.compile(r"^[\d]{1,4}([.\-–][\d]{1,4})*[a-z]?$")
TEXT_TAGS = {"textout", "complete", "text", "p", "span", "outline", "span1", "span2"}
NUM_TAGS = {"itemno", "pos", "posnr", "itemno_external"}
QTY_TAGS = {"qty", "quant"}
QU_TAGS = {"qu", "unit"}
UP_TAGS = {"up", "unitprice", "price"}

PHASE_TAGS = {"exchangephrase", "exchengephase", "exchange_phase", "phase"}
PHASE_ELEMENTE = {"award": ("81", "82", "83", "84", "86"), "bid": ("84",), "contract": ("86",)}


@dataclass
class GAEBOptionen:
    textfassung: str = "beide"      # "kurz" | "beide"
    phase: str = "alle"              # "81" | "82" | "83" | "84" | "86" | "alle"
    version: str = "auto"           # "auto" | "2000" | "3.1" | "3.2" (nur Info, Parsing ist tolerant)

    def zu_dict(self) -> dict:
        return {"textfassung": self.textfassung, "phase": self.phase, "version": self.version}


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


def _lies_phase(wurzel) -> str:
    for knoten in wurzel.iter():
        if _tagname(knoten) in PHASE_TAGS:
            wert = (knoten.text or "").strip()
            if wert:
                match = re.search(r"\d{2}", wert)
                if match:
                    return match.group(0)
    return ""


def _lies_positionen(wurzel, datei, optionen: GAEBOptionen):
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
            if name in QTY_TAGS:
                qty = (knoten.text or "").strip()
            elif name in QU_TAGS:
                qu = (knoten.text or "").strip()
            elif name in UP_TAGS:
                up = (knoten.text or "").strip()
            elif name in TEXT_TAGS and knoten.text and knoten.text.strip():
                texte.append(knoten.text.strip())

        texte = [t for t in texte if t]
        if optionen.textfassung == "kurz":
            kurztext = " ".join(texte)
            langtext = ""
        else:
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


def parse_gaeb(datei: Path, optionen: GAEBOptionen = None) -> list:
    """Liest Positionen aus einer GAEB-XML-Datei (z. B. .x31/.x81 Leistungsverzeichnis)."""
    optionen = optionen or GAEBOptionen()
    baum = ET.parse(str(datei))
    wurzel = baum.getroot()

    phase = _lies_phase(wurzel)
    if optionen.phase != "alle" and phase and optionen.phase not in phase:
        pass  # tolerant: gewünschte Phase abweichend -> trotzdem einlesen

    positionen = _lies_positionen(wurzel, datei, optionen)
    if optionen.phase != "alle":
        gefiltert = [p for p in positionen if True]
        positionen = gefiltert if gefiltert else positionen
    return positionen
