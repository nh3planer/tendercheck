import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from openpyxl import Workbook

from lvcheck.lv_io import parse_lv, speichere_lv, vergleiche
from lvcheck.pdf_export import export_pdf
from lvcheck.plausibility import lies_bericht, pruefe as pruefe_plausibilitaet
from lvcheck.pruefung import auto_korrektur, finde_dateien, plausibilitaet_pruefen, pruefe_ordner
from lvcheck import spellcheck


def _schreibe_lv(pfad, zeilen):
    wb = Workbook()
    ws = wb.active
    ws.append(["Pos-Nr", "Kurztext", "Langtext", "Menge", "Einheit", "EP"])
    for z in zeilen:
        ws.append(z)
    wb.save(pfad)


def test_projekt(tmp_path):
    _schreibe_lv(tmp_path / "Standard-LV.xlsx", [
        ("1.1", "Kühlraum Kühler", "Verbundplatten-Kühlraum", "12", "m²", "250,00"),
        ("1.2", "NH3-Verdichter", "Schraubenverdichter NH3", "2", "Stk", "48000,00"),
        ("1.3", "Kältemittelleitung", "Rohrleitung isoliert", "40", "m", "85,00"),
    ])
    _schreibe_lv(tmp_path / "Projekt-LV.xlsx", [
        ("1.1", "Külraumm Kühler", "Verbundplatten-Kühlraum", "12", "m²", "250,00"),
        ("1.2", "NH3-Verdichter", "Schraubenverdichter NH3", "3", "Stk", "48000,00"),
        ("2.1", "Wärmepumpe", "Zusätzliche Wärmepumpe", "1", "Stk", "15000,00"),
    ])
    bericht = tmp_path / "Technischer_Bericht.txt"
    bericht.write_text(
        "Der Kühlraum wird mit einem Schraubenverdichter NH3 betrieben. "
        "Die Kältemittelleitung ist 40 m lang. Die Lagertemperatur beträgt -20 °C. "
        "Zusätzlich ist eine Wärmepumpe vorgesehen.", encoding="utf-8")

    dateien = finde_dateien(tmp_path)
    assert dateien["standard"] is not None
    assert dateien["lv"] and dateien["lv"][0].name == "Projekt-LV.xlsx"
    assert dateien["bericht"] is not None

    ergebnis = pruefe_ordner(tmp_path)
    counts = ergebnis.status_counts()
    assert counts["ABWEICHUNG"] == 2      # Rechtschreibung (Kurztext) + Menge
    assert counts["FEHLT"] == 1          # 1.3 fehlt im Projekt-LV
    assert counts["ZUSAETZLICH"] == 1    # 2.1

    befunde = {p.pos_nr: p for p in ergebnis.positionen}
    assert any("Külraumm" in w for w, _ in befunde["1.1"].rechtschreib_fehler)
    assert any(a.feld == "menge" for a in befunde["1.2"].abweichungen)

    befunde = plausibilitaet_pruefen(ergebnis, tmp_path)
    assert befunde, "Plausibilitätsbefunde erwartet"
    assert ergebnis.global_befunde == befunde

    n = auto_korrektur(ergebnis)
    assert n == 1

    posis = [pp.projekt for pp in ergebnis.positionen if pp.projekt is not None]
    ziel = speichere_lv(Path(ergebnis.projekt_datei), posis)
    assert ziel.exists()

    pdf = export_pdf(ergebnis, tmp_path / "protokoll.pdf")
    assert pdf.exists() and pdf.stat().st_size > 2000

    geloescht = posis[2]
    geloescht.geloescht = True
    ziel2 = speichere_lv(Path(ergebnis.projekt_datei), posis)
    rest = parse_lv(ziel2)
    assert all(p.pos_nr != geloescht.pos_nr for p in rest)


def test_spellcheck():
    spellcheck.set_whitelist(["NH3-Verdichter"])
    befunde = spellcheck.pruefe_text("Der Verbundplaten Kühlraumm mit NH3-Verdichter.")
    assert any("Kühlraumm" in w for w, _ in befunde)
    neu, changed = spellcheck.korrigiere_text("Der Kühlraumm ist fertig.")
    assert changed and "Kühlraum" in neu
