"""Localisation minimale des messages, selon la langue de l'OS.

Les messages sont dans ``locales.json`` (une entrée par langue). La langue est
déduite de l'environnement (LC_ALL/LC_MESSAGES/LANG/LANGUAGE) puis de ``locale``,
avec repli sur l'anglais.
"""

from __future__ import annotations

import json
import locale
import os
from functools import lru_cache

from importlib.resources import files

DEFAULT_LANG = "en"


@lru_cache(maxsize=1)
def _messages() -> dict:
    raw = files("quieta_guardrail").joinpath("locales.json").read_text(encoding="utf-8")
    return json.loads(raw)


def detect_language() -> str:
    """Code langue 2 lettres (ex. 'fr'), repli 'en'."""
    for env in ("LC_ALL", "LC_MESSAGES", "LANG", "LANGUAGE"):
        val = os.environ.get(env)
        if val:
            code = val.split(".")[0].split("_")[0].split(":")[0].strip().lower()
            if code and code not in ("c", "posix"):
                return code
    try:
        loc = locale.getlocale()[0] or ""
    except Exception:
        loc = ""
    if loc:
        return loc.split("_")[0].lower()
    return DEFAULT_LANG


def t(key: str, *, lang: str | None = None, **kwargs) -> str:
    """Message localisé pour `key`, formaté avec `kwargs`. Repli en anglais puis clé brute."""
    msgs = _messages()
    resolved = lang or detect_language()
    table = msgs.get(resolved) or msgs.get(DEFAULT_LANG, {})
    template = table.get(key) or msgs.get(DEFAULT_LANG, {}).get(key) or key
    try:
        return template.format(**kwargs)
    except (KeyError, IndexError):
        return template
