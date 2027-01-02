# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 maxlinux2000
"""mcp-translate: servidor MCP y API HTTP de traducción local para KASAII."""
import argparse
import hmac
import html
import json
import os
import re
import signal
import socket
import socketserver
import sys
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import downloads
import languages
from common import (BASE_LANGS, ENV_FILE, NAMES, MCP_JSON, VERSION, ApiError, env_int, every, load_env, log, norm_lang,
                    read_json, tr, ui_lang, write_atomic)
from translator import Translator

PORT = 10030
PROTOCOLS = ("2025-11-25", "2025-06-18", "2025-03-26")
LOCAL = re.compile(r"^(127\.0\.0\.1|localhost)(:\d+)?$")
MAX_BODY = 1_000_000
QUALITIES = ("auto", "fast", "high")

TOOLS = [
    {"name": "translate_text", "title": "Translate text",
     "description": "Translate a short text between the installed languages. Runs locally. "
                    "Return the translation to the user as is.",
     "inputSchema": {"type": "object", "required": ["text", "target"], "properties": {
         "text": {"type": "string", "description": "Text to translate"},
         "target": {"type": "string", "description": "Target language code"},
         "source": {"type": "string", "default": "auto"},
         "quality": {"type": "string", "enum": list(QUALITIES), "default": "auto",
                     "description": "Leave as auto unless the user asks for a better translation (high)"}}}},
    {"name": "detect_language", "title": "Detect language",
     "description": "Detect the language of a text.",
     "inputSchema": {"type": "object", "required": ["text"], "properties": {"text": {"type": "string"}}}},
    {"name": "list_languages", "title": "List languages",
     "description": "List the translation languages and pairs that are ready to use.",
     "inputSchema": {"type": "object", "properties": {}}},
]
for _t in TOOLS:
    _t["annotations"] = {"readOnlyHint": True, "openWorldHint": False}


class App:
    def __init__(self, token: str):
        self.token = token
        self.tr = Translator()
        self.dl = downloads.Downloader()
        self.tool_max = env_int("MCP_TRANSLATE_MAX_CHARS", 1000)
        self.api_max = env_int("MCP_TRANSLATE_API_MAX_CHARS", 20000)
        self.page = (Path(__file__).parent / "page.html").read_text(encoding="utf-8")

    # --- operaciones ------------------------------------------------------------
    def status(self) -> dict:
        fast = downloads.missing("fast")
        src, dst = languages.active()
        return {"name": "translate", "version": VERSION, "api": 1, "ready": not fast,
                "languages": [c for c in src if c in dst],
                "sources": src, "targets": dst, "pairs": self.tr.pairs(), "quality": self.tr.quality,
                "high_available": self.tr.high.available(), "high_downloaded": downloads.present(downloads.HIGH),
                "high_size": downloads.HIGH["size"], "missing_bytes": sum(d["size"] for d in fast),
                "max_chars": self.api_max, "download": self.dl.state}

    def translate(self, body: dict, limit: int) -> dict:
        single = "texts" not in body
        texts = [body.get("text")] if single else body["texts"]
        if (not isinstance(texts, list) or not texts or len(texts) > 100
                or not all(isinstance(t, str) for t in texts)):
            raise ApiError("bad_request", 400, "Falta el texto que hay que traducir.")
        total = sum(map(len, texts))
        if total > limit:
            raise ApiError("too_long", 413, "El texto es demasiado largo: {n} caracteres. El máximo es {max}.",
                           n=total, max=limit)
        fmt, quality, keep = body.get("format", "text"), body.get("quality", "auto"), body.get("keep") or []
        if fmt not in ("text", "markdown") or quality not in QUALITIES or not isinstance(keep, list) or len(keep) > 200:
            raise ApiError("bad_request", 400, "La petición no es válida.")
        try:
            timeout = min(600.0, max(1.0, float(body.get("timeout", 120))))
        except (TypeError, ValueError):
            raise ApiError("bad_request", 400, "La petición no es válida.") from None
        r = self.tr.translate(texts, str(body.get("target")), str(body.get("source") or "auto"), fmt, quality,
                              [str(k) for k in keep], timeout)
        if single:
            r["text"] = r.pop("texts")[0]
        return r

    def api(self, method: str, path: str, body: dict):
        if (method, path) == ("GET", "/v1/status"):
            return self.status()
        if (method, path) == ("GET", "/v1/languages"):
            src, dst = languages.active()
            return {"languages": [{"code": c, "name": NAMES.get(c, c), "source": c in src, "target": c in dst}
                                  for c in dict.fromkeys(src + dst)], "pairs": self.tr.pairs()}
        if (method, path) == ("GET", "/v1/catalog"):
            return self.catalog()
        if (method, path) == ("POST", "/v1/catalog/refresh"):
            try:
                languages.refresh()
            except (OSError, ValueError) as e:
                log("lista de idiomas:", repr(e))
                raise ApiError("catalog_failed", 502, "No se ha podido actualizar la lista. Comprueba la conexión.") from e
            return self.catalog()
        if method == "POST" and path in ("/v1/languages/add", "/v1/languages/cancel", "/v1/languages/remove"):
            code = body.get("code")
            lang = next((x for x in languages.extras() if x["code"] == code), None)
            if not lang:
                raise ApiError("unsupported_language", 400, "Este idioma no está disponible: {name}.", name=code)
            if path.endswith("add"):
                if not lang["installed"]:
                    self.dl.add(code)
            else:
                self.dl.cancel(code)
                if path.endswith("remove"):
                    languages.remove(code)
            return self.status()
        if (method, path) == ("POST", "/v1/translate"):
            return self.translate(body, self.api_max)
        if (method, path) == ("POST", "/v1/detect"):
            return self.tr.detector.detect(str(body.get("text") or ""))
        if (method, path) == ("POST", "/v1/preload"):
            src, dst = body.get("source"), body.get("target")
            if f"{src}-{dst}" not in self.tr.pairs():
                raise ApiError("bad_request", 400, "La petición no es válida.")
            threading.Thread(target=self._preload, args=(src, dst), daemon=True).start()
            return {"ok": True}
        if (method, path) == ("POST", "/v1/settings"):
            if body.get("quality") not in ("fast", "high"):
                raise ApiError("bad_request", 400, "La petición no es válida.")
            self.tr.quality = body["quality"]
            return self.status()
        if (method, path) == ("POST", "/v1/download"):
            if body.get("group") not in ("fast", "high"):
                raise ApiError("bad_request", 400, "La petición no es válida.")
            self.dl.add(body["group"])
            return self.status()
        raise ApiError("not_found", 404, "Esa dirección no existe.")

    @staticmethod
    def catalog() -> dict:
        return {"updated": read_json(languages.CACHE).get("updated"), "languages": languages.extras()}

    @staticmethod
    def tools() -> list[dict]:
        """Las herramientas, con los idiomas que hay descargados en este momento."""
        src, dst = languages.active()
        out = json.loads(json.dumps(TOOLS))
        props = out[0]["inputSchema"]["properties"]
        props["target"]["enum"] = dst or list(BASE_LANGS)
        props["source"]["enum"] = ["auto", *(src or BASE_LANGS)]
        out[0]["description"] += " Languages: " + ", ".join(NAMES.get(c, c) for c in dst or BASE_LANGS) + "."
        return out

    def _preload(self, src, dst):
        try:
            self.tr.fast.preload(src, dst)
        except ApiError as e:
            log("preload:", e.code)

    # --- MCP (streamable HTTP, sin sesión) ----------------------------------------
    def rpc(self, msg, lang: str):
        if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0":
            return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid Request"}}
        if "id" not in msg or "method" not in msg:
            return None
        out = {"jsonrpc": "2.0", "id": msg["id"]}
        method, params = msg["method"], msg.get("params") or {}
        if method == "initialize":
            asked = params.get("protocolVersion")
            out["result"] = {"protocolVersion": asked if asked in PROTOCOLS else PROTOCOLS[0],
                             "capabilities": {"tools": {"listChanged": False}},
                             "serverInfo": {"name": "translate", "version": VERSION}}
        elif method == "ping":
            out["result"] = {}
        elif method == "tools/list":
            out["result"] = {"tools": self.tools()}
        elif method == "tools/call":
            args = params.get("arguments") or {}
            try:
                data, text = self.tool(params.get("name"), args)
                out["result"] = {"content": [{"type": "text", "text": text}], "structuredContent": data, "isError": False}
            except ApiError as e:
                out["result"] = {"content": [{"type": "text", "text": e.message(lang)}], "isError": True}
        else:
            out["error"] = {"code": -32601, "message": "Method not found"}
        return out

    def tool(self, name, args):
        if name == "translate_text":
            r = self.translate({k: args.get(k) for k in ("text", "target", "source")}
                               | {"quality": args.get("quality") or "auto"}, self.tool_max)
            return r, r["text"]
        if name == "detect_language":
            r = self.tr.detector.detect(str(args.get("text") or "")[:self.tool_max])
            return r, r["language"] or r["other"] or "unknown"
        if name == "list_languages":
            r = self.api("GET", "/v1/languages", {})
            return r, ", ".join(f"{x['code']} ({x['name']})" for x in r["languages"])
        raise ApiError("not_found", 404, "Esa herramienta no existe.")

    def render_page(self, lang: str, theme: str, embed: bool) -> bytes:
        text = re.sub(r"\{\{(.+?)\}\}", lambda m: html.escape(tr(m[1], lang)), self.page)
        for k, v in {"__LANG__": lang, "__THEME__": theme if theme in ("dark", "light") else "",
                     "__EMBED__": "embed" if embed else ""}.items():
            text = text.replace(k, v)
        return text.encode()


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "mcp-translate"
    sys_version = ""
    timeout = 75
    app: App

    def log_message(self, fmt, *args):
        pass  # no se registran textos ni peticiones

    def lang(self) -> str:
        h = self.headers.get("X-Kasaii-Lang") or self.headers.get("Accept-Language")
        return norm_lang(h) if h else ui_lang()

    def reply(self, status: int, data=None, ctype="application/json"):
        raw = b"" if data is None else data if isinstance(data, bytes) else json.dumps(data, ensure_ascii=False).encode()
        self.send_response(status)
        origin = self.headers.get("Origin")
        if origin and LOCAL.match(urlsplit(origin).netloc):
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
        if raw:
            self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def error(self, e: ApiError):
        self.reply(e.status, {"error": {"code": e.code, "message": e.message(self.lang())}})

    def local(self) -> bool:
        """Solo páginas y programas de este equipo (evita también el «DNS rebinding»)."""
        origin = self.headers.get("Origin")
        if not LOCAL.match(self.headers.get("Host") or ""):
            return False
        return origin is None or bool(LOCAL.match(urlsplit(origin).netloc))

    def has_token(self) -> bool:
        got = self.headers.get("Authorization") or ""
        return bool(self.app.token) and hmac.compare_digest(got.encode(), f"Bearer {self.app.token}".encode())

    def authorized(self) -> bool:
        if self.has_token():
            return True
        # La página propia: cabecera que otro origen no puede poner sin permiso, y mismo origen.
        origin = self.headers.get("Origin")
        same = origin is None or urlsplit(origin).netloc == self.headers.get("Host")
        return self.headers.get("X-Translate-UI") == "1" and same and self.headers.get("Sec-Fetch-Site", "same-origin") == "same-origin"

    def handle_any(self, method: str):
        try:
            size = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            size = -1
        if size < 0 or size > MAX_BODY or self.headers.get("Transfer-Encoding"):
            self.close_connection = True
            return self.reply(413, {"error": {"code": "too_long", "message": "body"}})
        raw = self.rfile.read(size) if size else b""
        url = urlsplit(self.path)
        try:
            # Con el token vale cualquier Host: es KASAII, que reenvía la petición de otro equipo de casa.
            if not (self.has_token() or self.local()):
                self.close_connection = True
                return self.reply(403, {"error": {"code": "forbidden", "message": "local only"}})
            if method == "GET" and url.path == "/":
                q = {k: v[0] for k, v in parse_qs(url.query).items()}
                page = self.app.render_page(norm_lang(q.get("lang")) if "lang" in q else self.lang(),
                                            q.get("theme", ""), q.get("embed") == "kasaii")
                return self.reply(200, page, "text/html")
            if not (self.authorized() or (method, url.path) == ("GET", "/v1/status")):
                raise ApiError("unauthorized", 401, "Falta el token o no es correcto.")
            try:
                body = json.loads(raw) if raw else {}
            except ValueError:
                raise ApiError("bad_request", 400, "La petición no es válida.") from None
            if url.path == "/mcp":
                if method != "POST":
                    return self.reply(405)
                if isinstance(body, list):
                    res = [r for m in body if (r := self.app.rpc(m, self.lang()))] or None
                else:
                    res = self.app.rpc(body, self.lang())
                return self.reply(202) if res is None else self.reply(200, res)
            if not isinstance(body, dict):
                raise ApiError("bad_request", 400, "La petición no es válida.")
            self.reply(200, self.app.api(method, url.path, body))
        except ApiError as e:
            self.error(e)
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True
        except Exception as e:  # noqa: BLE001 - un fallo no debe tumbar el servidor
            log("error interno:", repr(e))
            self.error(ApiError("internal", 500, "El motor de traducción ha fallado."))

    def do_GET(self):
        self.handle_any("GET")

    def do_POST(self):
        self.handle_any("POST")

    def do_DELETE(self):
        self.handle_any("DELETE")

    def do_OPTIONS(self):
        if not self.local():
            return self.reply(403)
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", self.headers.get("Origin") or "null")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers",
                         "Authorization, Content-Type, Accept, X-Kasaii-Lang, Mcp-Protocol-Version, Mcp-Session-Id")
        self.send_header("Access-Control-Max-Age", "600")
        self.send_header("Content-Length", "0")
        self.end_headers()


class Server(ThreadingHTTPServer):
    daemon_threads = True
    # En Windows, SO_REUSEADDR deja que dos programas compartan el puerto.
    allow_reuse_address = os.name != "nt"

    def server_bind(self):
        if os.name == "nt":
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        # No se llama a HTTPServer.server_bind: busca el nombre del equipo en el DNS (socket.getfqdn), y en
        # macOS eso puede tardar más de 30 s. KASAII solo espera 25.
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]


def previous_port() -> int:
    try:
        return urlsplit(read_json(MCP_JSON).get("url") or "").port or PORT
    except ValueError:
        return PORT


def already_running(port: int) -> bool:
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(f"http://127.0.0.1:{port}/v1/status", timeout=2) as r:
            return json.loads(r.read()).get("name") == "translate"
    except (OSError, ValueError, AttributeError):
        return False


def bind(port: int) -> Server:
    for p in [port, *range(PORT, PORT + 20), 0]:
        try:
            return Server(("127.0.0.1", p), Handler)
        except OSError:
            continue
    raise SystemExit("no hay puertos libres")


def write_mcp_json(port: int) -> None:
    base = f"http://127.0.0.1:{port}"
    data = read_json(MCP_JSON)
    data.update({
        "name": "translate",
        "display_name": every("Traductor"),
        "description": every("Traduce textos cortos sin conexión y ofrece la traducción a otros módulos"),
        "url": f"{base}/mcp", "web_url": f"{base}/",
        "auth": {"type": "bearer", "token_env": "MCP_TRANSLATE_TOKEN"},
        "services": {"translate": {"version": 1, "url": f"{base}/v1"}},
    })
    data.setdefault("enabled", True)
    if data.get("icon") in (None, "🌐"):      # 🌐 era el de la 1.0.1 y coincidía con el de Wikipedia
        data["icon"] = "🔤"
    write_atomic(MCP_JSON, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def main() -> int:
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(prog="mcp-translate")
    ap.add_argument("--port", type=int)
    ap.add_argument("--download", choices=("fast", "high"), help="descarga los modelos y termina")
    ap.add_argument("--check", action="store_true", help="comprueba el motor y termina")
    args = ap.parse_args()
    load_env()
    if args.download:
        d = downloads.Downloader()
        d.add(args.download)
        while d.state["running"]:
            time.sleep(1)
            print(f"\r{d.state['done'] / 1e6:.0f} / {d.state['total'] / 1e6:.0f} MB", end="", flush=True)
        print()
        return 1 if d.state["error"] else 0
    app = App(os.environ.get("MCP_TRANSLATE_TOKEN", ""))
    if args.check:
        app.tr.detector.load()
        app.tr.fast._spawn()
        app.tr.close()
        print("ok")
        return 0
    if not app.token:
        log(tr("Falta MCP_TRANSLATE_TOKEN en {file}. Reinstala el servidor desde la tienda.", file=ENV_FILE.name))
        return 1
    port = args.port or previous_port()
    if already_running(port):
        log(tr("El traductor ya está en marcha en el puerto {port}.", port=port))
        return 1
    Handler.app = app
    httpd = bind(port)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    port = httpd.server_address[1]
    write_mcp_json(port)
    log(f"mcp-translate {VERSION} en http://127.0.0.1:{port}/mcp")
    stop = threading.Event()
    for sig in ("SIGTERM", "SIGINT", "SIGHUP", "SIGBREAK"):
        if hasattr(signal, sig):
            signal.signal(getattr(signal, sig), lambda *_: stop.set())
    threading.Thread(target=app.tr.detector.load, daemon=True).start()
    while not stop.wait(1):
        pass
    httpd.shutdown()
    httpd.server_close()
    app.tr.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
