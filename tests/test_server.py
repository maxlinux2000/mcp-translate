# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 maxlinux2000
"""Prueba completa sobre una instalación real: python tests/test_server.py <carpeta instalada>

La carpeta es la de la instalación (por ejemplo ~/IA/MCP/translate), no la del código.
Traduce de verdad con los modelos descargados; lo que necesite uno que falta se salta. La alta calidad se prueba con un llama-server simulado.
"""
import gzip
import hashlib
import io
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tarfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
if len(sys.argv) < 2 or not (Path(sys.argv[1]) / ".venv").is_dir():
    sys.exit("Uso: python tests/test_server.py <carpeta instalada>, por ejemplo ~/IA/MCP/translate")
HOME = Path(sys.argv.pop(1)).resolve()
sys.path.insert(0, str(HERE.parent / "clients"))
import kasaii_translate as client  # noqa: E402

PY = HOME / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
POSIX = os.name != "nt"
client._folder = lambda: HOME
RUNNING = []
CATALOG = json.loads((HOME / "src" / "catalog.json").read_text(encoding="utf-8"))["fast"]


def have(src, dst):
    """¿Están los modelos para traducir de src a dst? Entre dos idiomas que no son el inglés hacen falta dos."""
    need = [f"{src}-{dst}"] if "en" in (src, dst) else [f"{src}-en", f"en-{dst}"]
    return all((HOME / "models" / f"{d['id']}.tgz").is_file() for d in CATALOG if d["id"] in need)


def needs(src, dst):
    return unittest.skipUnless(have(src, dst), f"falta el modelo {src}-{dst}")


def start(**env):
    old = (HOME / "mcp.json").stat().st_mtime_ns if (HOME / "mcp.json").exists() else 0
    cmd = ["/bin/sh", str(HOME / "start-mcp-translate.sh")] if POSIX else ["cmd", "/c", str(HOME / "start-mcp-translate.bat")]
    p = subprocess.Popen(cmd, cwd=HOME, stdin=subprocess.DEVNULL, start_new_session=POSIX,
                         env={**os.environ, "KASAII_LANG": "es", **env})
    RUNNING.append(p)
    for _ in range(250):
        if (HOME / "mcp.json").exists() and (HOME / "mcp.json").stat().st_mtime_ns != old:
            return p
        time.sleep(0.1)
    raise AssertionError("no arranca en 25 s")


def stop(p):
    if p in RUNNING:
        RUNNING.remove(p)
    if POSIX:
        os.killpg(p.pid, signal.SIGTERM)
    else:
        subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True)
    p.wait(15)


def raw(path, body=None, method=None, **headers):
    info = json.loads((HOME / "mcp.json").read_text(encoding="utf-8"))
    req = urllib.request.Request(info["web_url"].rstrip("/") + path, None if body is None else json.dumps(body).encode(),
                                 {k.replace("_", "-"): v for k, v in headers.items()}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


class Live(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p = start()
        cls.token = client._connection()[1]
        cls.auth = {"Authorization": f"Bearer {cls.token}", "Content_Type": "application/json"}

    @classmethod
    def tearDownClass(cls):
        stop(cls.p)

    def test_all_pairs(self):
        words = {"es": "La casa es grande.", "en": "The house is big.", "fr": "La maison est grande.",
                 "it": "La casa è grande.", "de": "Das Haus ist groß."}
        for a in words:
            for b in words:
                if a == b:
                    continue
                with self.subTest(par=f"{a}-{b}"):
                    if not have(a, b):
                        self.skipTest("falta el modelo")
                    out = client.translate(words[a], b, a, strict=True)
                    self.assertNotEqual(out, words[a], (a, b))
                    self.assertIn({"es": "casa", "en": "hous", "fr": "maison", "it": "casa", "de": "haus"}[b], out.lower())

    def test_auto_and_same(self):
        r = client.request("/translate", {"text": "¿Dónde está la estación?", "target": "es"})
        self.assertEqual((r["source"], r["engine"], r["text"]), ("es", "none", "¿Dónde está la estación?"))

    def test_percent_left(self):
        for lg, bad in (("es", "izquierda"), ("it", "sinistra")):
            if not have("en", lg):
                self.skipTest(f"falta el modelo en-{lg}")
            out = client.translate("Low battery: 12% left. Connect the charger.", lg, "en", strict=True)
            self.assertNotIn(bad, out)
            self.assertIn("12%", out)

    @needs("es", "en")
    def test_single_sentence(self):
        for text, word in (("Dame una receta fácil de lentejas para cuatro personas.", "lentil"),
                           ("¿Cuánto tiempo se cuece un huevo duro?", "cook")):
            self.assertIn(word, client.translate(text, "en", "es", strict=True).lower())

    def test_other_language(self):
        with self.assertRaises(client.TranslateError) as e:
            client.translate("Dzisiaj jest bardzo ładna pogoda i idziemy na spacer do lasu.", "es", strict=True)
        self.assertIn(e.exception.code, ("unsupported_language", "model_missing"))   # el segundo, si el registro ya lo ofrece

    def test_limits_and_lang(self):
        s, b = raw("/v1/translate", {"text": "a" * 20001, "target": "es"}, X_Kasaii_Lang="de", **self.auth)
        self.assertEqual(s, 413)
        self.assertIn("zu lang", b.decode())
        s, b = raw("/mcp", {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {
            "name": "translate_text", "arguments": {"text": "a" * 1001, "target": "es"}}}, **self.auth)
        self.assertTrue(json.loads(b)["result"]["isError"])

    def test_security(self):
        body = {"text": "hello", "target": "es"}
        self.assertEqual(raw("/v1/translate", body)[0], 401)
        self.assertEqual(raw("/mcp", body)[0], 401)
        self.assertEqual(raw("/v1/translate", body, Origin="https://evil.example", X_Translate_UI="1")[0], 403)
        self.assertEqual(raw("/v1/status", Host="evil.example")[0], 403)
        # KASAII reenvía peticiones de otros equipos de casa: con el token vale cualquier Host
        self.assertEqual(raw("/v1/status", Host="192.168.1.20:9999", **self.auth)[0], 200)
        self.assertEqual(raw("/v1/translate", body, X_Translate_UI="1", Origin="http://127.0.0.1:1")[0], 401)
        for bad in ([], {"texts": []}, {"texts": [1], "target": "es"}, {"text": "x", "target": "xx"},
                    {"text": "x", "target": "es", "keep": 3}, {"text": "x", "target": "es", "timeout": "z"}):
            self.assertEqual(raw("/v1/translate", bad, **self.auth)[0], 400, bad)

    @needs("en", "es")
    def test_concurrent(self):
        out = {}
        ts = [threading.Thread(target=lambda i=i: out.update({i: client.translate(f"I have {i} apples.", "es", "en")}))
              for i in range(8)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        self.assertTrue(all(str(i) in out[i] and "manzana" in out[i] for i in range(8)), out)

    def test_second_instance(self):
        r = subprocess.run([str(PY), "-X", "utf8", str(HOME / "src" / "server.py")], capture_output=True, timeout=20,
                           encoding="utf-8", env={**os.environ, "KASAII_LANG": "es"})
        self.assertEqual(r.returncode, 1)
        self.assertIn("ya está en marcha", r.stderr)


class Bucket(BaseHTTPRequestHandler):
    """Registro de Mozilla simulado: «gl» y «eu» son los modelos de español con otro nombre."""
    files: dict = {}

    def log_message(self, *a):
        pass

    def do_GET(self):
        data = self.files.get(self.path)
        self.send_response(200 if data else 404)
        self.send_header("Content-Length", str(len(data or b"")))
        self.end_headers()
        for i in range(0, len(data or b""), 1 << 18):
            self.wfile.write(data[i:i + (1 << 18)])
            time.sleep(0.005)

    @classmethod
    def build(cls):
        models = {}
        for pair, src in (("gl-en", "es-en"), ("en-gl", "en-es"), ("eu-en", "es-en")):
            with tarfile.open(HOME / "models" / f"{src}.tgz") as t:
                read = lambda n: t.extractfile(next(m for m in t if m.name.endswith("/" + n))).read()  # noqa: B023, E731
                man = json.load(io.BytesIO(read("manifest.json")))["files"]
                files = {}
                for role in ("model", "vocab"):
                    data = b"".join(read(p["path"].split("/")[-1]) for p in man[role]["parts"])
                    path = f"models/{pair}/{role}.gz"
                    cls.files["/" + path] = gzip.compress(data, 1)
                    files[role] = {"path": path, "uncompressedSize": len(data), "uncompressedHash": hashlib.sha256(data).hexdigest()}
            if pair == "eu-en":
                files["model"]["uncompressedHash"] = "0" * 64
            models[pair] = [{"architecture": "tiny", "releaseStatus": "Release", "files": files}]
        cls.files["/db/models.json"] = json.dumps({"models": models}).encode()


class Life(unittest.TestCase):
    def tearDown(self):
        for p in list(RUNNING):
            stop(p)

    def test_port_taken_and_keys(self):
        f = HOME / "mcp.json"
        d = json.loads(f.read_text(encoding="utf-8"))
        d["mi_clave"], d["enabled"] = 7, False
        f.write_text(json.dumps(d), encoding="utf-8")
        self.addCleanup(self._restore, f)
        port = int(d["url"].split(":")[2].split("/")[0])
        with socket.socket() as s:
            if POSIX:
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            s.bind(("127.0.0.1", port))
            s.listen()
            p = start()
            n = json.loads(f.read_text(encoding="utf-8"))
            stop(p)
        self.assertNotIn(f":{port}/", n["url"])
        self.assertEqual((n["mi_clave"], n["enabled"]), (7, False))

    @staticmethod
    def _restore(f):
        d = json.loads(f.read_text(encoding="utf-8"))
        d.pop("mi_clave", None)
        d["enabled"] = True
        f.write_text(json.dumps(d), encoding="utf-8")

    @needs("es", "fr")
    def test_add_languages(self):
        Bucket.build()
        srv = ThreadingHTTPServer(("127.0.0.1", 0), Bucket)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        cache = HOME / "models" / "registry.json"
        old = cache.read_bytes() if cache.exists() else None
        self.addCleanup(lambda: cache.write_bytes(old) if old else cache.unlink(missing_ok=True))
        for f in ("gl-en", "en-gl", "eu-en"):
            if (HOME / "models" / f"{f}.tar").exists():
                self.skipTest("ya hay idiomas añadidos en esta instalación")
        start(MCP_TRANSLATE_BUCKET=f"http://127.0.0.1:{srv.server_port}")
        got = {x["code"]: x for x in client.request("/catalog/refresh", {})["languages"] if x["code"] in ("gl", "eu")}
        self.assertEqual((got["gl"]["reads"], got["gl"]["writes"], got["eu"]["writes"]), (True, True, False))
        with self.assertRaises(client.TranslateError) as e:
            client.translate("Good morning", "gl", "en", strict=True)
        self.assertEqual(e.exception.code, "model_missing")
        client.request("/languages/add", {"code": "gl"})
        d = client.request("/languages/add", {"code": "eu"})["download"]
        self.assertEqual((d["group"], d["queue"]), ("gl", ["eu"]))
        for _ in range(300):
            s = client.request("/status")
            if not s["download"]["running"]:
                break
            time.sleep(0.1)
        self.assertEqual(s["download"]["errors"], {"eu": "download_failed"})     # sha256 falso
        self.assertIn("gl", s["languages"])
        self.assertEqual(client.translate("Good morning", "gl", "en", strict=True), "Buenos días")
        self.assertIn("maison", client.translate("La casa es grande.", "fr", "gl", strict=True))
        self.assertNotIn("gl", client.request("/languages/remove", {"code": "gl"})["languages"])
        self.assertFalse(list((HOME / "models").glob("*gl*")))

    @needs("en", "es")
    @unittest.skipUnless(POSIX, "pgrep")
    def test_clean_stop_and_idle(self):
        p = start(MCP_TRANSLATE_IDLE_SECONDS="1")
        client.translate("Hello", "es", "en", strict=True)
        find = lambda: subprocess.run(["pgrep", "-f", str(HOME / "src")], capture_output=True).stdout.split()  # noqa: E731
        self.assertTrue(find())
        time.sleep(8)
        self.assertFalse(find(), "el motor no se ha descargado")
        self.assertIn("Hola", client.translate("Hello", "es", "en", strict=True))
        stop(p)
        time.sleep(0.5)
        self.assertFalse(find())

    @needs("en", "es")
    @unittest.skipUnless(POSIX, "sh")
    def test_high_quality(self):
        ia = HOME.parent.parent / "test-ia"
        model = ia / "Modelos" / "Hy-MT3" / "Hy-MT3-1.8B-Q4_K_M.gguf"
        model.parent.mkdir(parents=True, exist_ok=True)
        with open(model, "wb") as f:
            f.truncate(1348432160)      # fichero vacío del tamaño justo
        fake = HERE / "fake_llama.py"
        fake.chmod(0o755)
        try:
            p = start(IA_DIR=str(ia), KASAII_LLAMA_SERVER=str(fake))
            r = client.request("/translate", {"text": "Run `ls` now", "target": "es", "source": "en", "quality": "high"})
            self.assertEqual((r["engine"], r["text"]), ("hy-mt3", "HQ Run `ls` now"))
            stop(p)
            p = start(IA_DIR=str(ia), KASAII_LLAMA_SERVER="/bin/false")
            r = client.request("/translate", {"text": "Good morning", "target": "es", "source": "en", "quality": "high"})
            self.assertEqual((r["engine"], r["warning"], r["text"]), ("bergamot", "high_unavailable", "Buenos días"))
            stop(p)
        finally:
            shutil.rmtree(ia)

    def test_missing_models(self):
        m, away = HOME / "models", HOME / "models-away"
        m.rename(away)
        try:
            p = start()
            self.assertFalse(client.request("/status")["ready"])
            self.assertEqual(client.translate("Low battery", "es"), "Low battery")
            with self.assertRaises(client.TranslateError) as e:
                client.translate("Low battery", "es", strict=True)
            self.assertEqual(e.exception.code, "model_missing")
            stop(p)
        finally:
            shutil.rmtree(m, ignore_errors=True)
            away.rename(m)


if __name__ == "__main__":
    unittest.main()
