# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 maxlinux2000
"""Cliente de mcp-translate para otros módulos. Un solo fichero, sin dependencias: cópialo en tu módulo.

    from kasaii_translate import translate
    translate("Low battery", "es")                      -> "Batería baja"
    translate(["Door open", "Rain at 6 pm"], "de")      -> lista, en el mismo orden

Si el traductor no está instalado, está parado o falla, devuelve el texto original:
un aviso en inglés es mejor que ningún aviso. Con strict=True lanza TranslateError.
"""
import json
import os
import urllib.error
import urllib.request
from pathlib import Path


class TranslateError(Exception):
    def __init__(self, code: str, message: str = ""):
        super().__init__(message or code)
        self.code = code


def _folder() -> Path:
    ia = Path(os.environ.get("IA_DIR") or Path.home() / "IA")
    return ia / "MCP" / "translate"


def _connection() -> tuple[str, str]:
    """Se lee en cada llamada: el puerto puede cambiar entre arranques."""
    folder = _folder()
    try:
        info = json.loads((folder / "mcp.json").read_text(encoding="utf-8"))
        url = info["services"]["translate"]["url"]
        token = os.environ.get("MCP_TRANSLATE_TOKEN", "")
        if not token:
            for line in (folder / "mcp-translate.env").read_text(encoding="utf-8").splitlines():
                if line.startswith("MCP_TRANSLATE_TOKEN="):
                    token = line.partition("=")[2].strip()
        if info.get("enabled") is False:
            raise TranslateError("disabled")
        return url, token
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise TranslateError("not_installed", str(e)) from e


def request(path: str, body: dict | None = None, timeout: float = 60) -> dict:
    url, token = _connection()
    req = urllib.request.Request(url + path, None if body is None else json.dumps(body).encode(), {
        "Content-Type": "application/json", "Authorization": f"Bearer {token}"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(req, timeout=timeout) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        try:
            err = json.loads(e.read())["error"]
        except (ValueError, KeyError, OSError):
            err = {"code": f"http_{e.code}"}
        raise TranslateError(err["code"], err.get("message", "")) from e
    except (OSError, ValueError) as e:
        raise TranslateError("unreachable", str(e)) from e


def translate(text, target: str, source: str = "auto", *, fmt: str = "text", quality: str = "auto",
              keep=(), timeout: float = 60, strict: bool = False):
    many = not isinstance(text, str)
    if not text:
        return text
    body = {"texts" if many else "text": list(text) if many else text, "target": target, "source": source,
            "format": fmt, "quality": quality, "keep": list(keep), "timeout": timeout}
    try:
        return request("/translate", body, timeout + 5)["texts" if many else "text"]
    except TranslateError:
        if strict:
            raise
        return text


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 3:
        sys.exit("uso: kasaii_translate.py <idioma> <texto>")
    print(translate(" ".join(sys.argv[2:]), sys.argv[1], strict=True))
