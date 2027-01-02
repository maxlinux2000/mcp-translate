# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 maxlinux2000
"""Rutas, configuración, textos por idioma y errores compartidos."""
import json
import os
import sys
import tempfile
from pathlib import Path

VERSION = "1.1.0"
ROOT = Path(__file__).resolve().parent.parent
IA_DIR = Path(os.environ.get("IA_DIR") or (ROOT.parent.parent if ROOT.parent.name == "MCP" else Path.home() / "IA"))
MODELS_DIR = ROOT / "models"
ENV_FILE = ROOT / "mcp-translate.env"
SETTINGS_FILE = ROOT / "settings.json"
MCP_JSON = ROOT / "mcp.json"
UI_LANGS = ("es", "en", "fr", "it", "de")
BASE_LANGS = ("es", "en", "fr", "it", "de")     # idiomas de serie; el resto se añade desde el panel
NAMES = {
    "af": "Afrikaans", "ar": "Arabic", "az": "Azerbaijani", "be": "Belarusian", "bg": "Bulgarian", "bn":
    "Bengali", "bs": "Bosnian", "ca": "Catalan", "cs": "Czech", "da": "Danish", "de": "German", "el": "Greek",
    "en": "English", "es": "Spanish", "et": "Estonian", "eu": "Basque", "fa": "Persian", "fi": "Finnish", "fr":
    "French", "gl": "Galician", "gu": "Gujarati", "he": "Hebrew", "hi": "Hindi", "hr": "Croatian", "hu":
    "Hungarian", "id": "Indonesian", "is": "Icelandic", "it": "Italian", "ja": "Japanese", "kn": "Kannada",
    "ko": "Korean", "lt": "Lithuanian", "lv": "Latvian", "ml": "Malayalam", "mr": "Marathi", "ms": "Malay",
    "mt": "Maltese", "nb": "Norwegian Bokmål", "nl": "Dutch", "nn": "Norwegian Nynorsk", "no": "Norwegian",
    "pl": "Polish", "pt": "Portuguese", "ro": "Romanian", "ru": "Russian", "sk": "Slovak", "sl": "Slovenian",
    "sq": "Albanian", "sr": "Serbian", "sv": "Swedish", "ta": "Tamil", "te": "Telugu", "th": "Thai", "tl":
    "Filipino", "tr": "Turkish", "ug": "Uyghur", "uk": "Ukrainian", "ur": "Urdu", "vi": "Vietnamese", "zh":
    "Chinese", "zh-Hant": "Traditional Chinese",
}


def write_atomic(path: Path, data: str) -> None:
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix="." + path.name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(data)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def load_env() -> None:
    """Lee mcp-translate.env. Lo que ya esté en el entorno tiene prioridad."""
    try:
        lines = ENV_FILE.read_text(encoding="utf-8").splitlines()
    except OSError:
        return
    for line in lines:
        key, sep, value = line.partition("=")
        if sep and not key.lstrip().startswith("#"):
            os.environ.setdefault(key.strip(), value.strip())


def env_int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name) or default)
    except ValueError:
        return default


def log(*args) -> None:
    print(*args, file=sys.stderr, flush=True)


# --- textos visibles: el español es la clave ---------------------------------
_I18N = {lg: read_json(ROOT / "i18n" / f"{lg}.json") for lg in UI_LANGS if lg != "es"}


def norm_lang(value) -> str:
    code = str(value or "").strip().lower().replace("_", "-")[:2]
    return code if code in UI_LANGS else "en"


def ui_lang() -> str:
    return norm_lang(os.environ.get("KASAII_LANG") or "en")


def tr(text: str, lang: str | None = None, **kw) -> str:
    lang = norm_lang(lang or ui_lang())
    if lang != "es":
        text = _I18N[lang].get(text) or _I18N["en"].get(text) or text
    return text.format(**kw) if kw else text


def every(text: str) -> dict:
    return {lg: tr(text, lg) for lg in UI_LANGS}


class ApiError(Exception):
    """Error con código estable (para programas) y mensaje traducible (para personas)."""

    def __init__(self, code: str, status: int, text: str, **kw):
        super().__init__(code)
        self.code, self.status, self.text, self.kw = code, status, text, kw

    def message(self, lang=None) -> str:
        return tr(self.text, lang, **self.kw)
