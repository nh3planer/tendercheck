from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (Image, Paragraph, SimpleDocTemplate, Spacer, Table,
                                TableStyle)

from .config import COLORS, LOGO_FILE

STATUS_FARBEN = {
    "OK": (colors.HexColor(COLORS["success"]), colors.HexColor(COLORS["success_soft"])),
    "ABWEICHUNG": (colors.HexColor(COLORS["warning"]), colors.HexColor(COLORS["warning_soft"])),
    "FEHLT": (colors.HexColor(COLORS["danger"]), colors.HexColor(COLORS["danger_soft"])),
    "ZUSAETZLICH": (colors.HexColor(COLORS["info"]), colors.HexColor(COLORS["info_soft"])),
}

STATUS_LABEL = {
    "OK": "OK",
    "ABWEICHUNG": "Abweichung",
    "FEHLT": "Fehlt im Projekt-LV",
    "ZUSAETZLICH": "Zusätzlich im Projekt-LV",
}


def _styles():
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("t", parent=base["Title"], fontSize=18, textColor=colors.HexColor(COLORS["primary"])),
        "sub": ParagraphStyle("s", parent=base["Normal"], fontSize=9, textColor=colors.HexColor(COLORS["muted"])),
        "h2": ParagraphStyle("h", parent=base["Heading2"], textColor=colors.HexColor(COLORS["danger"]), fontSize=13),
        "cell": ParagraphStyle("c", parent=base["Normal"], fontSize=8.5, leading=11),
        "cell_b": ParagraphStyle("cb", parent=base["Normal"], fontSize=8.5, leading=11, fontName="Helvetica-Bold"),
    }


def export_pdf(ergebnis, ziel: Path, nur_befunde: bool = True) -> Path:
    st = _styles()
    doc = SimpleDocTemplate(str(ziel), pagesize=A4,
                            leftMargin=15 * mm, rightMargin=15 * mm,
                            topMargin=15 * mm, bottomMargin=15 * mm)
    story = []

    if LOGO_FILE.exists():
        story.append(Image(str(LOGO_FILE), width=48 * mm, height=48 * mm * (1297 / 2000)))
    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph("LV-Prüfprotokoll", st["title"]))
    story.append(Paragraph(
        f"Projekt-LV: {Path(ergebnis.projekt_datei).name} · "
        f"Standard-LV: {Path(ergebnis.standard_datei).name} · "
        f"Bericht: {Path(ergebnis.bericht_datei).name if ergebnis.bericht_datei else '—'}",
        st["sub"]))
    story.append(Spacer(1, 6 * mm))

    counts = ergebnis.status_counts()
    summary = [
        [Paragraph("OK", st["cell_b"]), Paragraph(str(counts.get("OK", 0)), st["cell"]),
         Paragraph("Abweichungen", st["cell_b"]), Paragraph(str(counts.get("ABWEICHUNG", 0)), st["cell"]),
         Paragraph("Fehlend", st["cell_b"]), Paragraph(str(counts.get("FEHLT", 0)), st["cell"]),
         Paragraph("Zusätzlich", st["cell_b"]), Paragraph(str(counts.get("ZUSAETZLICH", 0)), st["cell"])]
    ]
    t = Table(summary, colWidths=[28 * mm, 12 * mm, 32 * mm, 14 * mm, 22 * mm, 14 * mm, 26 * mm, 14 * mm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(COLORS["accent_soft"])),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor(COLORS["accent"])),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(t)
    story.append(Spacer(1, 6 * mm))

    if ergebnis.global_befunde:
        story.append(Paragraph("Plausibilitätsprüfung Bericht ↔ LV", st["h2"]))
        for b in ergebnis.global_befunde:
            farbe = colors.HexColor(COLORS["danger"]) if b.typ in ("BERICHT_OHNE_LV", "Zahl_UNPLAUSIBEL") else colors.HexColor(COLORS["warning"])
            story.append(Paragraph(
                f'<bullet color="{farbe.hexval()}">&#9679;</bullet> {b.text}', st["cell"]))
        story.append(Spacer(1, 6 * mm))

    story.append(Paragraph("Positionen", st["h2"]))
    for pp in ergebnis.positionen:
        if nur_befunde and not pp.hat_befunde():
            continue
        fg, bg = STATUS_FARBEN.get(pp.status, (colors.black, colors.white))
        pos = pp.projekt or pp.standard
        zeile1 = Paragraph(
            f'<b>{pp.pos_nr}</b> · <font color="{fg.hexval()}">{STATUS_LABEL.get(pp.status, pp.status)}</font>'
            f'{" · gelöscht" if (pos and pos.geloescht) else ""}{" · bearbeitet" if pp.bearbeitet else ""}',
            st["cell_b"])
        text = (pos.kurztext or "") + (("<br/>" + pos.langtext) if (pos and pos.langtext) else "")
        zeile2 = Paragraph(text if text else "—", st["cell"])
        zeilen = [zeile1, zeile2]
        for a in pp.abweichungen:
            zeilen.append(Paragraph(
                f'<font color="{colors.HexColor(COLORS["warning"]).hexval()}">Abweichung {a.feld}:</font> '
                f'Standard „{a.standard}“ → Projekt „{a.projekt}“', st["cell"]))
        for wort, vorschlaege in pp.rechtschreib_fehler:
            zeilen.append(Paragraph(
                f'<font color="{colors.HexColor(COLORS["danger"]).hexval()}">Rechtschreibung:</font> '
                f'„{wort}“ → {", ".join(vorschlaege) if vorschlaege else "kein Vorschlag"}', st["cell"]))
        for b in pp.plausibilitaet:
            zeilen.append(Paragraph(
                f'<font color="{colors.HexColor(COLORS["info"]).hexval()}">Plausibilität:</font> {b.text}', st["cell"]))
        t = Table([[z] for z in zeilen], colWidths=[165 * mm])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), bg),
            ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor(COLORS["card"])),
            ("LINEBELOW", (0, -1), (-1, -1), 0.4, colors.HexColor(COLORS["accent"])),
            ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        ]))
        story.append(t)
        story.append(Spacer(1, 2 * mm))

    doc.build(story)
    return ziel
