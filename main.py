import sys
import tempfile
from pathlib import Path

from lvcheck.config import LOGO_FILE


def _selftest() -> int:
    base = Path(tempfile.mkdtemp(prefix="tendercheck_selftest_"))
    from openpyxl import Workbook

    def lv(pfad, zeilen):
        wb = Workbook()
        ws = wb.active
        ws.append(["Pos-Nr", "Kurztext", "Langtext", "Menge", "Einheit", "EP"])
        for z in zeilen:
            ws.append(z)
        wb.save(pfad)

    lv(base / "Standard-LV.xlsx", [
        ("1.1", "Kühlraum Kühldecken", "Verbundplatten-Kühlraum", "12", "m²", "310,00"),
    ])
    lv(base / "Projekt-LV.xlsx", [
        ("1.1", "Külraumm Kühldecken", "Verbundplatten-Kühlraum", "12", "m²", "310,00"),
    ])
    (base / "Technischer_Bericht.txt").write_text(
        "Der Kühlraum wird über Kühldecken versorgt.", encoding="utf-8")

    from lvcheck.pruefung import pruefe_ordner, auto_korrektur
    from lvcheck.pdf_export import export_pdf

    ergebnis = pruefe_ordner(base)
    auto_korrektur(ergebnis)
    pdf = export_pdf(ergebnis, base / "protokoll.pdf")
    counts = ergebnis.status_counts()
    ok = LOGO_FILE.exists() and pdf.exists() and counts["ABWEICHUNG"] >= 1
    print(f"Logo: {LOGO_FILE} ({'ok' if LOGO_FILE.exists() else 'FEHLT'})")
    print(f"PDF: {pdf} ({pdf.stat().st_size if pdf.exists() else 0} Bytes)")
    print(f"Status: {counts}")
    print("SELFTEST " + ("OK" if ok else "FEHLER"))
    return 0 if ok else 1


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(_selftest())
    from lvcheck.ui.app import start
    start()
