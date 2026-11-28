import json
import os
import sys
from pathlib import Path

APP_NAME = "TenderCheck"
_BASE = Path(getattr(sys, "_MEIPASS", "") or Path(__file__).resolve().parent.parent)
LOGO_FILE = _BASE / "lvcheck" / "assets" / "ep_logo.png"
SETTINGS_FILE = "tendercheck_einstellungen.json"

# Original-Farbwelt von Eckert & Partner (kaelteplaner.de)
COLORS = {
    "primary": "#1A1A1A",
    "primary_dark": "#000000",
    "accent": "#E8A0B4",
    "accent_soft": "#F6E3E8",
    "bg_gradient_start": "#E9C1C0",   # aus mitgeliefertem Farbverlauf
    "bg_gradient_end": "#DEC3CF",     # aus mitgeliefertem Farbverlauf
    "bg": "#E7D5DC",
    "sidebar": "#E3CDDC",
    "sidebar_hover": "#D5C2D2",
    "muted": "#6E5F6B",
    "card": "#FFFFFF",
    "success": "#2E9E5B",
    "success_soft": "#DFF2E7",
    "warning": "#E2A03F",
    "warning_soft": "#FBEEDA",
    "danger": "#B23A2E",
    "danger_soft": "#F7DCD9",
    "info": "#D98BA0",
    "info_soft": "#F6E3E8",
}

STANDARD_HINTS = ("standard", "standard-lv", "standardlv", "stlv", "referenz", "muster", "vorlage", "stamm")
REPORT_HINTS = ("bericht", "report", "technisch", "gutachten")
LV_EXTENSIONS = (".xlsx", ".xlsm", ".pdf", ".x31", ".x11", ".x81", ".x82", ".x21", ".x41", ".gaeb", ".xml")


def default_settings_path() -> Path:
    if os.name == "nt":
        base = Path(os.environ.get("APPDATA", Path.home())) / APP_NAME
    else:
        base = Path.home() / f".{APP_NAME.lower()}"
    return base / SETTINGS_FILE


def load_settings() -> dict:
    settings = {"letzter_ordner": ""}
    path = default_settings_path()
    if path.exists():
        try:
            with open(path, encoding="utf-8") as fh:
                saved = json.load(fh)
            if isinstance(saved, dict):
                settings.update(saved)
        except (OSError, json.JSONDecodeError):
            pass
    return settings


def save_settings(settings: dict) -> None:
    path = default_settings_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(settings, fh, indent=2, ensure_ascii=False)
        os.replace(tmp, path)
    except OSError:
        pass
