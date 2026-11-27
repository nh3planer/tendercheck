import re

from spellchecker import SpellChecker

_spell = None
_whitelist = set()
_wortschatz = {}   # lowercase Fachwort -> Originalform (aus Standard-LV)

TOKEN_RE = re.compile(r"[A-Za-zÄÖÜäöüß][A-Za-zÄÖÜäöüß\-]{2,}")
VORSCHLAG_DISTANZ = 2
AUTO_DISTANZ = 1


def _get_spell():
    global _spell
    if _spell is None:
        _spell = SpellChecker(language="de")
    return _spell


def _levenshtein(a: str, b: str) -> int:
    if len(b) < len(a):
        a, b = b, a
    vor = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(vor[j] + 1, cur[j - 1] + 1, vor[j - 1] + (ca != cb)))
        vor = cur
    return vor[-1]


def set_whitelist(woerter) -> None:
    """Fachbegriffe aus dem Standard-LV gelten als korrekt und dienen als Vorschlagswortschatz."""
    for w in woerter:
        for token in TOKEN_RE.findall(w or ""):
            low = token.lower().strip("-")
            if len(low) >= 3:
                _whitelist.add(low)
                _wortschatz.setdefault(low, token)


def _fach_vorschlaege(wort: str):
    """Nächste Fachwörter aus dem Standard-LV (Distanz <= VORSCHLAG_DISTANZ)."""
    treffer = []
    for kandidat, original in _wortschatz.items():
        if abs(len(kandidat) - len(wort)) > VORSCHLAG_DISTANZ:
            continue
        d = _levenshtein(wort, kandidat)
        if d <= VORSCHLAG_DISTANZ:
            treffer.append((d, original))
    treffer.sort(key=lambda t: (t[0], -len(t[1])))
    return [o for _, o in treffer[:4]]


def pruefe_text(text: str) -> list:
    """Liefert [(wort, [vorschlaege])] für unbekannte Wörter."""
    spell = _get_spell()
    befunde = []
    gesehen = set()
    for token in TOKEN_RE.findall(text or ""):
        low = token.lower().strip("-")
        if len(low) < 3 or low in gesehen or low in _whitelist:
            continue
        gesehen.add(low)
        if spell.unknown([low]):
            vorschlaege = _fach_vorschlaege(low)
            for v in list(spell.candidates(low) or [])[:2]:
                if v.lower() not in {s.lower() for s in vorschlaege}:
                    vorschlaege.append(v.capitalize() if token[0].isupper() else v)
            befunde.append((token, vorschlaege[:4]))
    return befunde


def korrigiere_text(text: str) -> tuple:
    """Automatische Korrektur: nur eindeutige Vorschläge werden ersetzt."""
    spell = _get_spell()
    geaendert = False

    def ersetze(m):
        nonlocal geaendert
        token = m.group(0)
        low = token.lower().strip("-")
        if len(low) < 3 or low in _whitelist:
            return token
        if not spell.unknown([low]):
            return token
        fach = _fach_vorschlaege(low)
        fach_auto = [f for f in fach if _levenshtein(low, f.lower()) <= AUTO_DISTANZ]
        if len(set(f.lower() for f in fach_auto)) == 1:
            neu = fach_auto[0]
            geaendert = True
            return neu
        kandidaten = {k for k in (spell.candidates(low) or set()) if k not in _whitelist}
        if len(kandidaten) == 1:
            vorschlag = next(iter(kandidaten))
            neu = vorschlag.capitalize() if token[0].isupper() else vorschlag
            if neu != token:
                geaendert = True
                return neu
        return token

    neuer_text = TOKEN_RE.sub(ersetze, text or "")
    return neuer_text, geaendert
