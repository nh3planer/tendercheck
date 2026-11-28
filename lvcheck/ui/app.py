import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from pathlib import Path

from .. import spellcheck
from ..config import COLORS, LOGO_FILE, load_settings, save_settings
from ..gaeb_io import GAEBOptionen
from ..lv_io import liefere_blaetter

FELD_AUSWAHL = [("", "– ignorieren –"), ("pos", "Pos-Nr"), ("kurztext", "Kurztext"),
                ("langtext", "Langtext"), ("menge", "Menge"), ("einheit", "Einheit"), ("ep", "EP")]


class SpaltenDialog(tk.Toplevel):
    """Interaktiver Import: LV am Bildschirm zeigen, Spalten per Dropdown zuordnen."""

    def __init__(self, parent, datei, hinweis=""):
        super().__init__(parent)
        self.title(f"LV einlesen: {Path(datei).name}")
        self.configure(bg=COLORS["bg"])
        self.geometry("980x640")
        self.transient(parent)
        self.grab_set()
        self.datei = datei
        self.result = None
        self.blaetter = liefere_blaetter(Path(datei))
        if not self.blaetter:
            messagebox.showerror(
                "Nicht lesbar",
                "Diese Datei kann nicht geöffnet werden.\n"
                "Für GAEB-Dateien ist keine Spaltenauswahl nötig.", parent=self)
            self.after(10, self.destroy)
            return
        self._build(hinweis)

    def _build(self, hinweis):
        c = COLORS
        head = tk.Frame(self, bg=c["primary"])
        head.pack(fill="x")
        tk.Label(head, text=f"LV einlesen: {Path(self.datei).name}", bg=c["primary"],
                 fg="white", font=("Segoe UI", 13, "bold")).pack(anchor="w", padx=14, pady=6)
        tk.Label(head, text=hinweis or "Bitte zuordnen, welche Spalte was enthält – danach wird das LV geladen.",
                 bg=c["primary"], fg=c["accent"], font=("Segoe UI", 9)).pack(anchor="w", padx=14, pady=(0, 6))

        top = tk.Frame(self, bg=c["card"])
        top.pack(fill="x", padx=14, pady=(10, 0))
        blatt_namen = list(self.blaetter)
        if len(blatt_namen) > 1:
            tk.Label(top, text="Tabellenblatt:", bg=c["card"], fg=c["muted"],
                     font=("Segoe UI", 10)).pack(side="left", padx=(6, 4), pady=6)
            self.blatt_var = tk.StringVar(value=blatt_namen[0])
            cb = ttk.Combobox(top, textvariable=self.blatt_var, values=blatt_namen,
                              state="readonly", width=28)
            cb.pack(side="left", pady=6)
            cb.bind("<<ComboboxSelected>>", lambda e: self._build_spalten())
        else:
            self.blatt_var = tk.StringVar(value=blatt_namen[0])

        self.spalten_frame = tk.Frame(self, bg=c["card"])
        self.spalten_frame.pack(fill="both", expand=True, padx=14, pady=10)
        self._build_spalten()

        unten = tk.Frame(self, bg=c["bg"])
        unten.pack(fill="x", padx=14, pady=(0, 12))
        tk.Button(unten, text="LV einlesen", bg=c["success"], fg="white", relief="flat",
                  font=("Segoe UI", 10, "bold"), padx=18, pady=6, cursor="hand2",
                  command=self._uebernehmen).pack(side="right")
        tk.Button(unten, text="Abbrechen", bg=c["muted"], fg="white", relief="flat",
                  font=("Segoe UI", 10), padx=14, pady=6, cursor="hand2",
                  command=self.destroy).pack(side="right", padx=6)

    def _build_spalten(self):
        for w in self.spalten_frame.winfo_children():
            w.destroy()
        c = COLORS
        zeilen = self.blaetter.get(self.blatt_var.get()) or []
        n_cols = max((len(z) for z in zeilen[:200]), default=0)
        n_cols = min(n_cols, 20)

        tk.Label(self.spalten_frame, text="Spaltenzuordnung", bg=c["card"], fg=c["primary"],
                 font=("Segoe UI", 11, "bold")).grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 4))
        self.kombos = {}
        from ..lv_io import _detect_columns_row
        vorschlag = {}
        for zeile in zeilen[:60]:
            vorschlag = _detect_columns_row(zeile)
            if vorschlag:
                break
        for spalte in range(1, n_cols + 1):
            buchstabe = chr(64 + spalte) if spalte <= 26 else str(spalte)
            beispiele = [z[spalte - 1] for z in zeilen[:120]
                         if len(z) >= spalte and str(z[spalte - 1]).strip()][:4]
            aktuell = next((f for f, col in vorschlag.items() if col == spalte), "")
            box = ttk.Combobox(self.spalten_frame, values=[label for _, label in FELD_AUSWAHL],
                               state="readonly", width=18, font=("Segoe UI", 10))
            box.set(dict(FELD_AUSWAHL).get(aktuell, "– ignorieren –"))
            box.grid(row=spalte, column=1, sticky="w", padx=4, pady=2)
            self.kombos[spalte] = box
            tk.Label(self.spalten_frame, text=f"Spalte {buchstabe}", bg=c["card"], fg=c["primary"],
                     font=("Segoe UI", 10, "bold"), width=10).grid(row=spalte, column=0, sticky="w")
            tk.Label(self.spalten_frame, text="  ·  ".join(beispiele)[:80] or "(leer)", bg=c["card"],
                     fg=c["muted"], font=("Segoe UI", 9), anchor="w", width=52).grid(
                row=spalte, column=2, sticky="w", padx=4)

    def _uebernehmen(self):
        mapping = {}
        for spalte, box in self.kombos.items():
            label = box.get()
            for feld, f_label in FELD_AUSWAHL:
                if f_label == label and feld:
                    mapping[feld] = spalte
        if "pos" not in mapping:
            messagebox.showwarning("Pos-Nr fehlt",
                                   "Bitte mindestens die Spalte „Pos-Nr“ zuordnen.", parent=self)
            return
        self.result = {"blatt": self.blatt_var.get(), "mapping": mapping}
        self.destroy()
from ..lv_io import speichere_lv
from ..pdf_export import export_pdf
from ..pruefung import auto_korrektur, pruefe_ordner
from ..models import PruefErgebnis

STATUS_TAG = {
    "OK": "ok",
    "ABWEICHUNG": "abweichung",
    "FEHLT": "fehlt",
    "ZUSAETZLICH": "zusaetzlich",
}


class EinleseOptionenDialog(tk.Toplevel):
    """Einlese-Optionen für GAEB-Dateien – angelehnt an den GAEB-Export-Dialog."""

    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.title("Einlese-Optionen")
        self.configure(bg=COLORS["bg"])
        self.geometry("520x560")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()
        self._build()

    def _build(self):
        c = COLORS
        opts = self.app.gaeb_optionen

        head = tk.Frame(self, bg=c["primary"])
        head.pack(fill="x")
        tk.Label(head, text="Einlese-Optionen (GAEB & LV)", bg=c["primary"], fg="white",
                 font=("Segoe UI", 14, "bold")).pack(anchor="w", padx=14, pady=8)
        tk.Label(head, text="Gilt für Standard-LV und Projekt-LV · wird gespeichert",
                 bg=c["primary"], fg=c["accent"], font=("Segoe UI", 9)).pack(anchor="w", padx=14, pady=(0, 8))

        body = tk.Frame(self, bg=c["card"])
        body.pack(fill="both", expand=True, padx=14, pady=10)

        def gruppe(titel):
            tk.Label(body, text=titel, bg=c["card"], fg=c["primary"],
                     font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(8, 2))

        gruppe("GAEB-Version (Format wird automatisch erkannt)")
        self.version_var = tk.StringVar(value=opts.version)
        for wert, label in (("auto", "Automatisch (empfohlen)"), ("2000", "GAEB 2000"),
                            ("3.1", "GAEB DA XML 3.1"), ("3.2", "GAEB DA XML 3.2")):
            tk.Radiobutton(body, text=label, variable=self.version_var, value=wert,
                           bg=c["card"], activebackground=c["card"], font=("Segoe UI", 10)
                           ).pack(anchor="w", padx=8)

        gruppe("Textfassung")
        self.text_var = tk.StringVar(value=opts.textfassung)
        for wert, label in (("kurz", "Nur Kurztext"), ("beide", "Kurz- und Langtext")):
            tk.Radiobutton(body, text=label, variable=self.text_var, value=wert,
                           bg=c["card"], activebackground=c["card"], font=("Segoe UI", 10)
                           ).pack(anchor="w", padx=8)

        gruppe("Austauschphase")
        self.phase_var = tk.StringVar(value=opts.phase)
        for wert, label in (("alle", "Alle Phasen"), ("81", "81 – LV (ohne Preise)"),
                            ("82", "82 – Kostenansatz-LV (mit Preisen)"),
                            ("83", "83 – Angebotsaufforderung"),
                            ("84", "84 – Angebotsabgabe (Bietpreise)"),
                            ("86", "86 – Auftrags-LV")):
            tk.Radiobutton(body, text=label, variable=self.phase_var, value=wert,
                           bg=c["card"], activebackground=c["card"], font=("Segoe UI", 10)
                           ).pack(anchor="w", padx=8)

        tk.Label(body, text="Hinweis: LV wird beim Einlesen immer überprüft (Rechtschreibung, Vergleich, Plausibilität).",
                 bg=c["card"], fg=c["muted"], font=("Segoe UI", 9, "italic")
                 ).pack(anchor="w", pady=(8, 0))

        unten = tk.Frame(self, bg=c["bg"])
        unten.pack(fill="x", padx=14, pady=(0, 12))
        tk.Button(unten, text="Übernehmen", bg=c["success"], fg="white", relief="flat",
                  font=("Segoe UI", 10, "bold"), padx=16, pady=6, cursor="hand2",
                  command=self._uebernehmen).pack(side="right")
        tk.Button(unten, text="Abbrechen", bg=c["muted"], fg="white", relief="flat",
                  font=("Segoe UI", 10), padx=16, pady=6, cursor="hand2",
                  command=self.destroy).pack(side="right", padx=6)

    def _uebernehmen(self):
        self.app.gaeb_optionen = GAEBOptionen(
            textfassung=self.text_var.get(),
            phase=self.phase_var.get(),
            version=self.version_var.get(),
        )
        self.app._settings["gaeb_optionen"] = self.app.gaeb_optionen.zu_dict()
        save_settings(self.app._settings)
        self.destroy()
        self.app._pruefen()


class PositionDialog(tk.Toplevel):
    """Interaktiver Editor für eine einzelne LV-Position."""

    def __init__(self, parent, pp):
        super().__init__(parent)
        self.pp = pp
        pos = pp.projekt or pp.standard
        self.pos = pos
        self.result = {"geloescht": False, "geaendert": False}
        self.title(f"Position {pp.pos_nr}")
        self.configure(bg=COLORS["bg"])
        self.geometry("820x640")
        self.transient(parent)
        self.grab_set()
        self._build()

    def _build(self):
        c = COLORS
        head = tk.Frame(self, bg=c["primary"])
        head.pack(fill="x")
        status_text = self.pp.status_label() + (" · bearbeitet" if self.pp.bearbeitet else "")
        tk.Label(head, text=f"Position {self.pp.pos_nr}", bg=c["primary"], fg="white",
                 font=("Segoe UI", 14, "bold")).pack(anchor="w", padx=14, pady=8)
        tk.Label(head, text=status_text, bg=c["primary"], fg=c["accent"],
                 font=("Segoe UI", 10)).pack(anchor="w", padx=14, pady=(0, 8))

        body = tk.Frame(self, bg=c["card"])
        body.pack(fill="both", expand=True, padx=14, pady=10)

        self.felder = {}
        for feld, label in (("kurztext", "Kurztext"), ("langtext", "Langtext"),
                            ("menge", "Menge"), ("einheit", "Einheit"), ("ep", "Einzelpreis")):
            row = tk.Frame(body, bg=c["card"])
            row.pack(fill="x", pady=3)
            tk.Label(row, text=label, width=12, anchor="w", bg=c["card"],
                     fg=c["muted"], font=("Segoe UI", 10)).pack(side="left")
            entry = tk.Entry(row, font=("Segoe UI", 10), relief="solid", bd=1)
            entry.insert(0, getattr(self.pos, feld))
            entry.pack(side="left", fill="x", expand=True, ipady=3)
            self.felder[feld] = entry
            if self.pp.standard is not None:
                std_val = getattr(self.pp.standard, feld)
                prj_val = getattr(self.pp.projekt, feld) if self.pp.projekt else ""
                if std_val != prj_val:
                    tk.Label(row, text=f"Standard: {std_val}", bg=c["warning_soft"],
                             fg=c["primary"], font=("Segoe UI", 9, "italic")).pack(side="left", padx=6)

        bef = tk.Frame(body, bg=c["card"])
        bef.pack(fill="both", expand=True, pady=(8, 0))
        tk.Label(bef, text="Befunde", bg=c["card"], fg=c["primary"],
                 font=("Segoe UI", 11, "bold")).pack(anchor="w")
        self.befunde_box = tk.Text(bef, height=9, wrap="word", font=("Segoe UI", 10),
                                   bg=c["accent_soft"], fg=c["primary"], relief="flat")
        self.befunde_box.pack(fill="both", expand=True, pady=4)
        self._render_befunde()

        btns = tk.Frame(self, bg=c["bg"])
        btns.pack(fill="x", padx=14, pady=(0, 12))

        def styled(text, bg, cmd):
            b = tk.Button(btns, text=text, bg=bg, fg="white" if bg not in (c["card"],) else c["primary"],
                          relief="flat", font=("Segoe UI", 10, "bold"), padx=14, pady=6, cursor="hand2",
                          command=cmd)
            b.pack(side="left", padx=4)
            return b

        styled("Rechtschreibung korrigieren", c["info"], self._spell)
        styled("Standard übernehmen", c["sidebar_hover"], self._standard)
        styled("Löschen", c["danger"], self._delete)
        styled("Übernehmen", c["success"], self._ok)
        styled("Abbrechen", c["muted"], self.destroy)

    def _render_befunde(self):
        c = COLORS
        self.befunde_box.configure(state="normal")
        self.befunde_box.delete("1.0", "end")
        for a in self.pp.abweichungen:
            self.befunde_box.insert("end", f"Abweichung {a.feld}: Standard „{a.standard}“ → Projekt „{a.projekt}“\n")
        for wort, vorschlaege in self.pp.rechtschreib_fehler:
            self.befunde_box.insert("end", f"Rechtschreibung: „{wort}“ → {', '.join(vorschlaege) or 'kein Vorschlag'}\n")
        for b in self.pp.plausibilitaet:
            self.befunde_box.insert("end", f"Plausibilität: {b.text}\n")
        if not self.pp.hat_befunde():
            self.befunde_box.insert("end", "Keine Befunde.")
        self.befunde_box.tag_config("none", foreground=c["muted"])
        self.befunde_box.configure(state="disabled")

    def _spell(self):
        for feld in ("kurztext", "langtext"):
            entry = self.felder[feld]
            neu, _ = spellcheck.korrigiere_text(entry.get())
            entry.delete(0, "end")
            entry.insert(0, neu)

    def _standard(self):
        if self.pp.standard is None:
            messagebox.showinfo("Kein Standard", "Für diese Position gibt es keinen Standard-Eintrag.", parent=self)
            return
        for feld, entry in self.felder.items():
            entry.delete(0, "end")
            entry.insert(0, getattr(self.pp.standard, feld))

    def _delete(self):
        self.result["geloescht"] = True
        self.result["geaendert"] = True
        self.destroy()

    def _ok(self):
        for feld, entry in self.felder.items():
            setattr(self.pos, feld, entry.get().strip())
        self.result["geloescht"] = self.pos.geloescht
        self.result["geaendert"] = True
        self.pp.bearbeitet = True
        self.pp.rechtschreib_fehler = spellcheck.pruefe_text(self.pos.text())
        self.destroy()


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("TenderCheck – LV-Prüfung · Eckert & Partner")
        self.geometry("1280x800")
        self.configure(bg=COLORS["bg"])
        self.ergebnis = None
        self.ordner = None
        self._standard_datei = None
        self._projekt_datei = None
        self._bericht_datei = None
        self._settings = load_settings()
        ges = self._settings.get("gaeb_optionen") or {}
        self.gaeb_optionen = GAEBOptionen(
            textfassung=ges.get("textfassung", "beide"),
            phase=ges.get("phase", "alle"),
            version=ges.get("version", "auto"),
        )
        self._build()
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build(self):
        c = COLORS
        header = tk.Frame(self, bg=c["bg_gradient_start"])
        header.pack(fill="x")
        inner = tk.Frame(header, bg=c["bg_gradient_start"])
        inner.pack(fill="x", padx=18, pady=10)
        if LOGO_FILE.exists():
            try:
                logo = tk.PhotoImage(file=str(LOGO_FILE))
                logo = logo.subsample(logo.width() // 90 + 1)
                lbl = tk.Label(inner, image=logo, bg=c["bg_gradient_start"])
                lbl.image = logo
                lbl.pack(side="left", padx=(0, 16))
            except tk.TclError:
                pass
        tk.Label(inner, text="TenderCheck", bg=c["bg_gradient_start"], fg=c["primary"],
                  font=("Segoe UI", 20, "bold")).pack(side="left")
        tk.Label(inner, text="LV-Vergleich · Rechtschreibung · Plausibilität",
                  bg=c["bg_gradient_start"], fg=c["muted"], font=("Segoe UI", 10)).pack(side="left", padx=12)

        toolbar = tk.Frame(self, bg=c["sidebar"])
        toolbar.pack(fill="x")
        def btn(text, bg, cmd, fg="white"):
            b = tk.Button(toolbar, text=text, bg=bg, fg=fg, relief="flat",
                          font=("Segoe UI", 10, "bold"), padx=16, pady=8, cursor="hand2", command=cmd)
            b.pack(side="left", padx=6, pady=8)
            return b
        btn("Projektordner wählen…", c["primary"], self._waehle_ordner)
        btn("Standard-LV wählen…", c["sidebar_hover"], self._waehle_standard)
        btn("Projekt-LV wählen…", c["sidebar_hover"], self._waehle_projekt)
        btn("Bericht wählen…", c["sidebar_hover"], self._waehle_bericht)
        btn("Einlese-Optionen…", c["accent"], self._einlese_optionen)
        btn("Prüfen (Schritt 1)", c["success"], self._pruefen)
        btn("Plausibilität prüfen (Schritt 2)", c["info"], self._plausibilitaet)
        btn("Rechtschreibung automatisch korrigieren", c["info"], self._auto_spell)
        btn("LV speichern", c["accent"], self._speichern)
        btn("Als PDF exportieren…", c["warning"], self._pdf, fg=c["primary"])
        self.status_var = tk.StringVar(value="Bitte Projektordner wählen")
        tk.Label(toolbar, textvariable=self.status_var, bg=c["sidebar"], fg=c["muted"],
                 font=("Segoe UI", 9)).pack(side="right", padx=12, fill="x", expand=True)

        filterbar = tk.Frame(self, bg=c["card"])
        filterbar.pack(fill="x", padx=12, pady=(10, 0))
        self.nur_befunde_var = tk.BooleanVar(value=True)
        self.nur_befunde_var.trace_add("write", lambda *_: self._refresh_table())
        ttk.Checkbutton(filterbar, text="Nur Positionen mit Befunden anzeigen",
                        variable=self.nur_befunde_var).pack(side="left", pady=6)
        self.legende = tk.Label(filterbar, text="", bg=c["card"], fg=c["muted"], font=("Segoe UI", 9))
        self.legende.pack(side="right")

        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Treeview", font=("Segoe UI", 10), rowheight=30, background=c["card"])
        style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"),
                         background=c["accent_soft"], foreground=c["primary"])
        style.map("Treeview", background=[("selected", c["accent"])])

        container = tk.Frame(self, bg=c["bg"])
        container.pack(fill="both", expand=True, padx=12, pady=10)
        cols = ("pos", "status", "text", "menge", "befunde")
        self.tree = ttk.Treeview(container, columns=cols, show="headings")
        for col, text, width in (("pos", "Pos.", 70), ("status", "Status", 150),
                                 ("text", "Bezeichnung", 560), ("menge", "Menge", 90),
                                 ("befunde", "Befunde", 240)):
            self.tree.heading(col, text=text)
            self.tree.column(col, width=width, anchor="w")
        vsb = ttk.Scrollbar(container, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")
        for status, tag in STATUS_TAG.items():
            fg, bg = {
                "ok": (c["success"], c["success_soft"]),
                "abweichung": (c["primary"], c["warning_soft"]),
                "fehlt": (c["danger"], c["danger_soft"]),
                "zusaetzlich": (c["primary"], c["info_soft"]),
            }[tag]
            self.tree.tag_configure(tag, foreground=fg, background=bg)
        self.tree.bind("<Double-1>", self._edit_position)

        if self._settings.get("letzter_ordner"):
            self.ordner = Path(self._settings["letzter_ordner"])
            gespeichert = self._settings.get(f"standard::{self.ordner}")
            if gespeichert and Path(gespeichert).exists():
                self._standard_datei = Path(gespeichert)
            for was in ("projekt", "bericht"):
                g = self._settings.get(f"{was}::{self.ordner}")
                setattr(self, f"_{was}_datei", Path(g) if g and Path(g).exists() else None)
            self.status_var.set(f"Ordner: {self.ordner}")

    def _waehle_ordner(self):
        ordner = filedialog.askdirectory(initialdir=self.ordner or Path.home(),
                                         title="Projektordner mit Standard-LV und Projekt-LV wählen")
        if ordner:
            self.ordner = Path(ordner)
            self._settings["letzter_ordner"] = str(self.ordner)
            gespeichert = self._settings.get(f"standard::{self.ordner}")
            self._standard_datei = Path(gespeichert) if gespeichert and Path(gespeichert).exists() else None
            save_settings(self._settings)
            self.status_var.set(f"Ordner: {self.ordner}")
            self._pruefen()

    LV_FILTER = [("LV-Dateien (Excel/PDF/GAEB)", "*.xlsx *.xlsm *.pdf *.x31 *.x11 *.x81 *.x82 *.gaeb *.xml"),
                 ("Excel", "*.xlsx *.xlsm"), ("PDF", "*.pdf"), ("GAEB", "*.x31 *.x11 *.x81 *.x82 *.gaeb"),
                 ("Alle Dateien", "*.*")]
    BERICHT_FILTER = [("Berichte (Word/PDF/Text)", "*.docx *.pdf *.txt"),
                       ("Word", "*.docx"), ("PDF", "*.pdf"), ("Alle Dateien", "*.*")]

    def _waehle_standard(self):
        self._waehle_datei("standard", "Standard-LV-Datei auswählen (Excel oder PDF)", self.LV_FILTER)

    def _waehle_projekt(self):
        self._waehle_datei("projekt", "Projekt-LV-Datei auswählen (Excel oder PDF)", self.LV_FILTER)

    def _waehle_bericht(self):
        self._waehle_datei("bericht", "Technischen Bericht auswählen (Word, PDF oder Text)", self.BERICHT_FILTER)

    def _waehle_datei(self, was, titel, dateitypen):
        if not self.ordner:
            messagebox.showinfo("Erst Ordner wählen", "Bitte zuerst den Projektordner wählen.", parent=self)
            return
        datei = filedialog.askopenfilename(initialdir=self.ordner, title=titel, filetypes=dateitypen)
        if datei:
            setattr(self, f"_{was}_datei", Path(datei))
            self._settings[f"{was}::{self.ordner}"] = datei
            save_settings(self._settings)
            if was in ("standard", "projekt") and datei.lower().endswith(
                    (".x31", ".x11", ".x81", ".x82", ".gaeb", ".xml")):
                EinleseOptionenDialog(self, self)
            else:
                self._pruefen()

    def _einlese_optionen(self):
        EinleseOptionenDialog(self, self)

    def _pruefen(self):
        if not self.ordner:
            self._waehle_ordner()
            return
        if self._standard_datei is None or self._projekt_datei is None:
            self._finde_standard_pfade()
        standard_fix = None
        projekt_fix = None
        if self._standard_datei:
            standard_fix = self._settings.get(f"mapping::{self._standard_datei}")
        if self._projekt_datei:
            projekt_fix = self._settings.get(f"mapping::{self._projekt_datei}")
        try:
            self.ergebnis = pruefe_ordner(
                self.ordner,
                standard_datei=self._standard_datei,
                projekt_datei=self._projekt_datei,
                bericht_datei=self._bericht_datei,
                gaeb_optionen=self.gaeb_optionen,
                standard_fix=standard_fix,
                projekt_fix=projekt_fix)
        except FileNotFoundError as e:
            text = str(e)
            if text.startswith("Kein Standard-LV"):
                if messagebox.askyesno("Standard-LV auswählen", text + "\n\nJetzt Standard-LV manuell auswählen?"):
                    self._waehle_standard()
            elif text.startswith("Kein Projekt-LV"):
                if messagebox.askyesno("Projekt-LV auswählen", text + "\n\nJetzt Projekt-LV manuell auswählen?"):
                    self._waehle_projekt()
            else:
                messagebox.showerror("Prüfung nicht möglich", text)
            return
        except ValueError as e:
            text = str(e)
            datei = self._projekt_datei if text.startswith("Projekt-LV enthält") else self._standard_datei
            if datei is None:
                messagebox.showerror("Prüfung nicht möglich", text)
                return
            dialog = SpaltenDialog(self, datei, hinweis=text)
            self.wait_window(dialog)
            if dialog.result:
                self._settings[f"mapping::{datei}"] = dialog.result
                save_settings(self._settings)
                self._pruefen()
            return
        self._refresh_table()
        counts = self.ergebnis.status_counts()
        geladen = sum(1 for pp in self.ergebnis.positionen if pp.projekt is not None)
        self.status_var.set(
            f"Schritt 1 · LV geladen: {geladen} Pos. | "
            f"OK: {counts['OK']} · Abw.: {counts['ABWEICHUNG']} · Fehlt: {counts['FEHLT']} · "
            f"Zus.: {counts['ZUSAETZLICH']}")

    def _finde_standard_pfade(self):
        """Ergänzt Standard-/Projekt-LV aus dem Ordner, falls noch nicht gewählt."""
        from ..pruefung import finde_dateien
        dateien = finde_dateien(self.ordner)
        standard = self._standard_datei or dateien["standard"]
        projekt = self._projekt_datei or (dateien["lv"][0] if dateien["lv"] else None)
        if standard and self._standard_datei is None:
            self._standard_datei = Path(standard)
        if projekt and self._projekt_datei is None:
            self._projekt_datei = Path(projekt)
        return (standard, projekt)

    def _plausibilitaet(self):
        """Schritt 2 auf Anstoß: Plausibilitätsprüfung gegen den technischen Bericht."""
        if self.ergebnis is None:
            messagebox.showinfo("Erst Schritt 1",
                                "Bitte zuerst das Projekt-LV mit dem Standard-LV vergleichen.", parent=self)
            return
        from ..pruefung import plausibilitaet_pruefen
        try:
            befunde = plausibilitaet_pruefen(self.ergebnis, self.ordner,
                                            bericht_datei=self._bericht_datei)
        except (FileNotFoundError, ValueError) as e:
            messagebox.showerror("Plausibilitätsprüfung", str(e))
            return
        self._refresh_table()
        self.status_var.set(
            f"Schritt 2 · Plausibilität: {len(befunde)} Befunde | "
            f"Bericht: {Path(self.ergebnis.bericht_datei).name if self.ergebnis.bericht_datei else '—'}")

    def _visible(self):
        if self.ergebnis is None:
            return []
        posis = self.ergebnis.positionen
        if self.nur_befunde_var.get():
            posis = [p for p in posis if p.hat_befunde()]
        return [p for p in posis if p.projekt is None or not p.projekt.geloescht]

    def _refresh_table(self):
        self.tree.delete(*self.tree.get_children())
        for pp in self._visible():
            pos = pp.projekt or pp.standard
            n = (len(pp.abweichungen) + len(pp.rechtschreib_fehler) + len(pp.plausibilitaet))
            flags = []
            if pp.abweichungen:
                flags.append("Abweichung")
            if pp.rechtschreib_fehler:
                flags.append("Rechtschreibung")
            if pp.plausibilitaet:
                flags.append("Plausibilität")
            if pp.bearbeitet:
                flags.append("bearbeitet")
            self.tree.insert("", "end", tags=(STATUS_TAG[pp.status],), values=(
                pp.pos_nr, pp.status_label() + (" (gelöscht)" if pos.geloescht else ""),
                pos.kurztext or pos.langtext[:60], pos.menge, " · ".join(flags) or "—"))
        self.legende.configure(
            text=f"{len(self._visible())} Positionen · Doppelklick zum Bearbeiten/Löschen")

    def _edit_position(self, _event):
        sel = self.tree.selection()
        if not sel or self.ergebnis is None:
            return
        idx = self.tree.index(sel[0])
        pp = self._visible()[idx]
        if pp.projekt is None:
            messagebox.showinfo("Fehlende Position",
                                "Diese Position fehlt im Projekt-LV und kann dort nicht bearbeitet werden.",
                                parent=self)
            return
        PositionDialog(self, pp)
        if pp.projekt.geloescht:
            self.ergebnis.status_counts()
        self._refresh_table()

    def _auto_spell(self):
        if self.ergebnis is None:
            messagebox.showinfo("Kein Ergebnis", "Bitte zuerst prüfen.", parent=self)
            return
        n = auto_korrektur(self.ergebnis)
        self._refresh_table()
        messagebox.showinfo("Rechtschreibkorrektur",
                            f"{n} Position(en) automatisch korrigiert.\n"
                            "Nur eindeutige Vorschläge wurden übernommen.", parent=self)

    def _speichern(self):
        if self.ergebnis is None:
            messagebox.showinfo("Kein Ergebnis", "Bitte zuerst prüfen.", parent=self)
            return
        posis = [pp.projekt for pp in self.ergebnis.positionen if pp.projekt is not None]
        ziel = speichere_lv(Path(self.ergebnis.projekt_datei), posis)
        messagebox.showinfo("Gespeichert", f"Geprüfte LV gespeichert:\n{ziel}", parent=self)

    def _pdf(self):
        if self.ergebnis is None:
            messagebox.showinfo("Kein Ergebnis", "Bitte zuerst prüfen.", parent=self)
            return
        ziel = Path(self.ergebnis.projekt_datei).with_name("LV_Pruefprotokoll.pdf")
        ziel = filedialog.asksaveasfilename(
            defaultextension=".pdf", initialfile=ziel.name, initialdir=str(ziel.parent),
            filetypes=[("PDF", "*.pdf")])
        if not ziel:
            return
        export_pdf(self.ergebnis, Path(ziel), nur_befunde=self.nur_befunde_var.get())
        messagebox.showinfo("PDF erstellt", f"Prüfprotokoll gespeichert:\n{ziel}", parent=self)

    def _on_close(self):
        save_settings(self._settings)
        self.destroy()


def start():
    app = App()
    app.mainloop()
