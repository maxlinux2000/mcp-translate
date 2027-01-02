# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 maxlinux2000
"""Cola de descargas: los modelos de serie («fast»), Hy-MT3 («high») y los idiomas que se añaden («pl», «pt»…)."""
import hashlib
import io
import json
import os
import shutil
import tarfile
import threading
import urllib.request
import zlib
from pathlib import Path

import languages
from common import IA_DIR, MODELS_DIR, ROOT, log

CATALOG = json.loads((Path(__file__).parent / "catalog.json").read_text(encoding="utf-8"))
FAST = {d["id"]: d for d in CATALOG["fast"]}
HIGH = CATALOG["high"][0]


class Cancelled(Exception):
    pass


def dest(item: dict) -> Path:
    return Path(item["dest"].replace("{target}", str(ROOT)).replace("{models}", str(IA_DIR / "Modelos")))


def present(item: dict) -> bool:
    try:
        return dest(item).stat().st_size == item["size"]
    except OSError:
        return False


def missing(group: str) -> list[dict]:
    return [d for d in CATALOG[group] if not present(d)]


def check_space(folder: Path, size: int) -> None:
    if shutil.disk_usage(folder).free < size + 50_000_000:
        raise OSError(28, "disco lleno")


def open_url(url: str, **headers):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "mcp-translate", **headers}), timeout=60)


class Downloader:
    def __init__(self):
        self.cond = threading.Condition()
        self.queue: list[str] = []
        self.current: str | None = None
        self.done = self.total = 0
        self.errors: dict[str, str] = {}
        self.cancelled = False
        self.worker: threading.Thread | None = None

    @property
    def state(self) -> dict:
        with self.cond:
            return {"running": self.current is not None, "group": self.current, "done": min(self.done, self.total),
                    "total": self.total, "queue": list(self.queue), "errors": dict(self.errors),
                    "error": self.errors.get("fast") or self.errors.get("high")}

    def add(self, name: str) -> None:
        with self.cond:
            self.errors.pop(name, None)
            if name == self.current or name in self.queue:
                return
            self.queue.append(name)
            if self.current is None:
                self._next()
                self.worker = threading.Thread(target=self._run, daemon=True)
                self.worker.start()

    def cancel(self, name: str) -> None:
        with self.cond:
            if name in self.queue:
                self.queue.remove(name)
            elif name == self.current:
                self.cancelled = True

    def _next(self) -> bool:
        self.current = self.queue.pop(0) if self.queue else None
        self.done = self.total = 0
        self.cancelled = False
        return self.current is not None

    def _run(self):
        while True:
            name = self.current
            try:
                if name in CATALOG:
                    items = missing(name)
                    self.total = sum(d["size"] for d in items)
                    for d in items:
                        self.fetch(d)
                else:
                    self.fetch_language(name)
            except Cancelled:
                pass
            except Exception as e:  # noqa: BLE001 - cualquier fallo se enseña en la página
                log(f"descarga de {name}:", repr(e))
                self.errors[name] = "no_space" if getattr(e, "errno", None) == 28 else "download_failed"
            with self.cond:
                if not self._next():
                    return

    def _step(self, done: float) -> None:
        if self.cancelled:
            raise Cancelled
        self.done = int(done)

    # --- ficheros con tamaño y sha256 fijos: se reanudan -----------------------------
    def fetch(self, item: dict) -> None:
        path = dest(item)
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_name(path.name + ".part")
        base, last = self.done, None
        check_space(path.parent, item["size"])
        for url in item["urls"]:
            try:
                have = part.stat().st_size if part.exists() else 0
                if have > item["size"]:
                    part.unlink()
                    have = 0
                if have < item["size"]:
                    with open_url(url, **({"Range": f"bytes={have}-"} if have else {})) as r:
                        if have and r.status != 206:
                            have = 0
                        with open(part, "ab" if have else "wb") as f:
                            while chunk := r.read(1 << 18):
                                f.write(chunk)
                                have += len(chunk)
                                self._step(base + have)
                h = hashlib.sha256()
                with open(part, "rb") as f:
                    while chunk := f.read(1 << 20):
                        h.update(chunk)
                if h.hexdigest() != item["sha256"]:
                    part.unlink()
                    raise ValueError(f"{item['id']}: el sha256 no coincide")
                os.replace(part, path)
                self.done = base + item["size"]
                return
            except Cancelled:
                raise
            except Exception as e:  # noqa: BLE001 - se prueba el siguiente espejo
                last = e
                self.done = base
        raise last or OSError(item["id"])

    # --- idiomas añadidos: del registro de Mozilla -------------------------------------
    def fetch_language(self, code: str) -> None:
        lang = next((x for x in languages.extras() if x["code"] == code), None)
        if not lang:
            raise ValueError("idioma desconocido")
        reg = languages.registry()
        todo = [p for p in lang["pairs"] if not languages.file_of(p)]
        self.total = sum(reg[p]["size"] for p in todo)
        MODELS_DIR.mkdir(exist_ok=True)
        check_space(MODELS_DIR, self.total)
        base = 0
        for pair in todo:
            self.fetch_pair(pair, reg[pair], base)
            base += reg[pair]["size"]

    def fetch_pair(self, pair: str, info: dict, base: int) -> None:
        manifest, members = {"v": 1, "files": {}}, []
        for name, f in sorted(info["files"].items()):       # primero el modelo, que es casi todo
            weight = info["size"] - 500_000 if name == "model" else 0
            data = self._get(f"{languages.bucket()}/{f['path']}", base, weight)
            plain = self._check(data, f)
            manifest["files"][name] = {"size": plain, "parts": [{"path": f"{name}.bin"}]}
            members.append((f"{name}.bin", data))
            base += weight
        path = MODELS_DIR / f"{pair}.tar"
        part = path.with_name(path.name + ".part")
        try:
            with tarfile.open(part, "w", format=tarfile.USTAR_FORMAT) as t:
                for name, data in [("manifest.json", json.dumps(manifest).encode()), *members]:
                    ti = tarfile.TarInfo(name)
                    ti.size = len(data)
                    t.addfile(ti, io.BytesIO(data))
            os.replace(part, path)
        finally:
            part.unlink(missing_ok=True)

    def _get(self, url: str, base: int, weight: int) -> bytes:
        for attempt in (1, 2, 3):
            try:
                buf = bytearray()
                with open_url(url) as r:
                    size = int(r.headers.get("Content-Length") or 0)
                    while chunk := r.read(1 << 18):
                        buf += chunk
                        if len(buf) > languages.MAX_MODEL:
                            raise ValueError("fichero demasiado grande")
                        self._step(base + weight * (min(1, len(buf) / size) if size else 0))
                if size and len(buf) != size:
                    raise OSError("descarga incompleta")
                return bytes(buf)
            except OSError:
                if attempt == 3:
                    raise

    @staticmethod
    def _check(data: bytes, f: dict) -> int:
        """Comprueba tamaño y sha256 del contenido sin comprimir y devuelve su tamaño."""
        h, size = hashlib.sha256(), 0
        if data[:2] == b"\x1f\x8b":
            z = zlib.decompressobj(31)
            pos = 0
            while not z.eof:
                block = z.unconsumed_tail or data[pos:pos + (1 << 20)]
                if not z.unconsumed_tail:
                    pos += 1 << 20
                if not block:
                    raise ValueError("fichero cortado")
                out = z.decompress(block, 1 << 22)
                size += len(out)
                if size > languages.MAX_MODEL:
                    raise ValueError("fichero demasiado grande")
                h.update(out)
        else:
            h.update(data)
            size = len(data)
        if (f.get("sha256") and h.hexdigest() != f["sha256"]) or (f.get("size") and size != f["size"]):
            raise ValueError("el sha256 no coincide")
        return size
