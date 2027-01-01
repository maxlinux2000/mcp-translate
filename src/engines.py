# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 maxlinux2000
"""Los dos motores: Bergamot (rápido, por defecto) y Hy-MT3 (alta calidad, opcional).

Los dos viven en un proceso hijo que se cierra tras un rato sin uso: así no ocupan memoria.
"""
import ctypes
import json
import os
import queue
import shutil
import socket
import subprocess
import threading
import time
import urllib.request
from pathlib import Path

import downloads
from common import IA_DIR, ApiError, env_int, log

NAMES = {"es": "Spanish", "en": "English", "fr": "French", "it": "Italian", "de": "German"}
NO_WINDOW = {"creationflags": 0x08000000} if os.name == "nt" else {}
MISSING = "Faltan los modelos de traducción. Abre el panel «Traductor» y pulsa «Descargar»."


def ram_gb() -> float:
    try:
        if os.name == "nt":
            class Mem(ctypes.Structure):
                _fields_ = [("len", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
                    (n, ctypes.c_ulonglong) for n in ("total", "free", "tp", "fp", "tv", "fv", "ex")]
            m = Mem()
            m.len = ctypes.sizeof(Mem)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
            return m.total / 2**30
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30
    except (OSError, ValueError, AttributeError):
        return 8.0


def stop_process(p) -> None:
    if p and p.poll() is None:
        p.terminate()
        try:
            p.wait(5)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait(5)


class Engine:
    name = ""

    def __init__(self):
        self.lock = threading.RLock()
        self.proc = None
        self.last = 0.0
        self.closed = False

    def stop(self) -> None:
        p, self.proc = self.proc, None
        stop_process(p)

    def close(self) -> None:
        self.closed = True
        self.stop()

    def reap(self, idle: int) -> None:
        if self.proc and time.monotonic() - self.last > idle and self.lock.acquire(blocking=False):
            try:
                log(f"{self.name}: sin uso, se libera la memoria")
                self.stop()
            finally:
                self.lock.release()


class Bergamot(Engine):
    name = "bergamot"

    def __init__(self):
        super().__init__()
        # Cada modelo ocupa unos 250 MB: con poca RAM solo se tiene uno cargado a la vez.
        self.max_models = max(1, env_int("MCP_TRANSLATE_MAX_MODELS", 2 if ram_gb() > 12 else 1))
        self.loaded: set[str] = set()
        self.lines: queue.Queue = queue.Queue()

    @staticmethod
    def node() -> str:
        if exe := os.environ.get("MCP_TRANSLATE_NODE"):
            return exe
        try:
            import nodejs_wheel
            base = Path(nodejs_wheel.__file__).parent
            for p in (base / "bin" / "node", base / "node.exe", base / "bin" / "node.exe"):
                if p.is_file():
                    return str(p)
        except ImportError:
            pass
        if exe := shutil.which("node"):
            return exe
        raise ApiError("engine_missing", 503, "Falta el motor de traducción. Reinstala el servidor desde la tienda.")

    @staticmethod
    def route(src: str, dst: str) -> list[str]:
        return [f"{src}-{dst}"] if "en" in (src, dst) else [f"{src}-en", f"en-{dst}"]

    def _spawn(self) -> None:
        if self.closed:
            raise ApiError("shutting_down", 503, "El traductor se está cerrando.")
        self.stop()
        self.loaded.clear()
        self.lines = q = queue.Queue()
        self.proc = p = subprocess.Popen(
            [self.node(), str(Path(__file__).parent / "bergamot" / "worker.cjs")],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, encoding="utf-8", bufsize=1, **NO_WINDOW)

        def pump():
            for line in p.stdout:
                q.put(line)
            q.put(None)
        threading.Thread(target=pump, daemon=True).start()
        self._read(30)

    def _read(self, timeout: float) -> dict:
        try:
            line = self.lines.get(timeout=max(0.1, timeout))
        except queue.Empty:
            self.stop()
            raise ApiError("timeout", 504, "La traducción ha tardado demasiado.") from None
        if line is None:
            self.stop()
            raise RuntimeError("el proceso de Bergamot se ha cerrado")
        return json.loads(line)

    def load(self, pair: str) -> str:
        item = downloads.FAST[pair]
        if not downloads.present(item):
            raise ApiError("model_missing", 503, MISSING)
        alive = self.proc and self.proc.poll() is None
        if not alive or (pair not in self.loaded and len(self.loaded) >= self.max_models):
            self._spawn()
        self.loaded.add(pair)
        return str(downloads.dest(item))

    def _hop(self, pair: str, texts: list[str], deadline: float) -> list[str]:
        for attempt in (1, 2):
            try:
                path = self.load(pair)
                self.proc.stdin.write(json.dumps({"id": 1, "file": path, "texts": texts}) + "\n")
                self.proc.stdin.flush()
                r = self._read(deadline - time.monotonic())
                if "texts" in r:
                    return r["texts"]
                raise RuntimeError(r.get("error"))
            except (RuntimeError, OSError) as e:
                log(f"bergamot {pair}: {e}")
                self.stop()
                if attempt == 2:
                    raise ApiError("engine_error", 500, "El motor de traducción ha fallado.") from e

    def translate(self, texts, src, dst, deadline):
        with self.lock:
            try:
                for pair in self.route(src, dst):
                    texts = self._hop(pair, texts, deadline)
                return texts
            finally:
                self.last = time.monotonic()

    def preload(self, src, dst):
        self.translate(["."], src, dst, time.monotonic() + 60)


def llama_server() -> str | None:
    """Se resuelve en cada arranque: KASAII borra la versión anterior al actualizar el motor."""
    for v in (os.environ.get("LLAMA_SERVER"), os.environ.get("KASAII_LLAMA_SERVER")):
        if v and Path(v).is_file():
            return v
    exe = "llama-server.exe" if os.name == "nt" else "llama-server"
    dirs = [os.environ.get("KASAII_ENGINE_DIR") or os.environ.get("MAPLE_ENGINE_DIR")]
    try:
        dirs.append(json.loads((IA_DIR / "engine" / "current.json").read_text(encoding="utf-8"))["bin_dir"])
    except (OSError, ValueError, KeyError):
        pass
    build = IA_DIR / "llama.cpp" / "build" / "bin"
    for d in filter(None, [*dirs, build, build / "Release"]):
        if (Path(d) / exe).is_file():
            return str(Path(d) / exe)
    return shutil.which("llama-server")


class HyMT(Engine):
    name = "hy-mt3"

    def __init__(self):
        super().__init__()
        self.port = 0

    def available(self) -> bool:
        return downloads.present(downloads.HIGH) and llama_server() is not None

    def _post(self, path, body, timeout):
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", json.dumps(body).encode() if body else None,
                                     {"Content-Type": "application/json"})
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=max(0.5, timeout)) as r:
            return json.loads(r.read())

    def _ensure(self, deadline):
        if self.proc and self.proc.poll() is None:
            return
        if self.closed:
            raise RuntimeError("cerrando")
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        cmd = [llama_server(), "-m", str(downloads.dest(downloads.HIGH)), "--host", "127.0.0.1",
               "--port", str(self.port), "-c", "4096", "-np", "1", "--jinja"]
        if n := env_int("MCP_TRANSLATE_THREADS", 0):
            cmd += ["-t", str(n)]
        self.proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, **NO_WINDOW)
        while time.monotonic() < deadline:
            if self.proc.poll() is not None:
                raise RuntimeError(f"llama-server ha terminado con código {self.proc.returncode}")
            try:
                if self._post("/health", None, 2).get("status") == "ok":
                    return
            except (OSError, ValueError):
                time.sleep(0.3)
        raise TimeoutError("llama-server no ha arrancado a tiempo")

    def translate(self, texts, src, dst, deadline):
        with self.lock:
            try:
                self._ensure(deadline)
                out = []
                for t in texts:
                    prompt = (f"Translate the following text into {NAMES[dst]}. Note that you should only output the "
                              f"translated result without any additional explanation:\n\n{t}")
                    r = self._post("/v1/chat/completions", {
                        "messages": [{"role": "user", "content": prompt}], "temperature": 0,
                        "max_tokens": min(2048, 64 + len(t))}, deadline - time.monotonic())
                    choice = r["choices"][0]
                    text = (choice["message"]["content"] or "").strip()
                    if not text or choice.get("finish_reason") == "length":
                        raise RuntimeError("respuesta vacía o cortada")
                    out.append(text)
                return out
            except (OSError, ValueError, KeyError, RuntimeError) as e:
                if not isinstance(e, TimeoutError):
                    self.stop()
                raise
            finally:
                self.last = time.monotonic()
