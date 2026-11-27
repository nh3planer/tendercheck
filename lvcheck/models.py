from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Position:
    pos_nr: str
    kurztext: str = ""
    langtext: str = ""
    menge: str = ""
    einheit: str = ""
    ep: str = ""
    row: int = 0
    source_file: str = ""
    sheet: str = ""
    mapping: dict = field(default_factory=dict)
    geloescht: bool = False

    def text(self) -> str:
        return " ".join(t for t in (self.kurztext, self.langtext) if t).strip()


@dataclass
class Abweichung:
    feld: str
    standard: str
    projekt: str


@dataclass
class PruefPosition:
    projekt: Optional[Position] = None
    standard: Optional[Position] = None
    status: str = "OK"  # OK | ABWEICHUNG | FEHLT | ZUSAETZLICH
    abweichungen: list = field(default_factory=list)
    rechtschreib_fehler: list = field(default_factory=list)
    plausibilitaet: list = field(default_factory=list)
    bearbeitet: bool = False

    @property
    def pos_nr(self) -> str:
        p = self.projekt or self.standard
        return p.pos_nr if p else ""

    @property
    def anzeige_text(self) -> str:
        p = self.projekt or self.standard
        if p is None:
            return ""
        return p.kurztext or p.langtext[:80]

    def status_label(self) -> str:
        return {
            "OK": "OK",
            "ABWEICHUNG": "Abweichung",
            "FEHLT": "Fehlt im Projekt-LV",
            "ZUSAETZLICH": "Zusätzlich im Projekt-LV",
        }.get(self.status, self.status)

    def hat_befunde(self) -> bool:
        return bool(self.abweichungen or self.rechtschreib_fehler or self.plausibilitaet)

    def projekt_absent(self) -> bool:
        return self.projekt is None or self.projekt.geloescht


@dataclass
class PlausibilitaetsBefund:
    typ: str  # LV_OHNE_BEZUG | BERICHTE_IST | NUMMER_UNPLAUSIBEL
    text: str
    pos_nr: str = ""
    quelle: str = "bericht"


@dataclass
class PruefErgebnis:
    projekt_datei: str = ""
    standard_datei: str = ""
    bericht_datei: str = ""
    positionen: list = field(default_factory=list)
    global_befunde: list = field(default_factory=list)

    def status_counts(self) -> dict:
        counts = {"OK": 0, "ABWEICHUNG": 0, "FEHLT": 0, "ZUSAETZLICH": 0}
        for p in self.positionen:
            counts[p.status] = counts.get(p.status, 0) + 1
        return counts

    def befund_positionen(self):
        return [p for p in self.positionen if p.hat_befunde() and not p.projekt_absent()]

    def aktiv_positionen(self):
        return [p for p in self.positionen if p.projekt is not None and not p.projekt.geloescht]
