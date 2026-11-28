import fitz


def lies_pdf_text(datei) -> str:
    """Volltext eines PDFs (für Berichte)."""
    doc = fitz.open(str(datei))
    parts = [page.get_text() for page in doc]
    doc.close()
    return "\n".join(parts)


def lies_pdf_zeilen(datei) -> list:
    """Tabellenzeilen aus allen Seiten eines PDFs; Fallback auf Textzeilen."""
    doc = fitz.open(str(datei))
    zeilen = []
    for page in doc:
        try:
            tabs = page.find_tables()
            for t in tabs:
                for row in t.extract():
                    zellen = ["" if c is None else str(c).strip() for c in row]
                    if any(zellen):
                        zeilen.append(zellen)
        except Exception:
            pass
    if not zeilen:
        for page in doc:
            for linie in (page.get_text() or "").splitlines():
                linie = linie.strip()
                if linie:
                    zeilen.append(linie.split("\t"))
    doc.close()
    return zeilen
