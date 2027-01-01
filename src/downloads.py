# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 maxlinux2000
"""Modelos: dónde están, si faltan, y su descarga cuando no la hace KASAII."""
import hashlib
import json
import os
import shutil
import threading
import urllib.request
from pathlib import Path

from common import IA_DIR, ROOT, log

CATALOG = json.loads((Path(__file__).parent / "catalog.json").read_text(encoding="utf-8"))
FAST = {d["id"]: d for d in CATALOG["fast"]}
HIGH = CATALOG["high"][0]


def dest(item: dict) -> Path:
    return Path(item["dest"].replace("{target}", str(ROOT)).replace("{models}", str(IA_DIR / "Modelos")))


def present(item: dict) -> bool:
    try:
        return dest(item).stat().st_size == item["size"]
    except OSError:
        return False


def group(name: str) -> list[dict]:
    return CATALOG[name]


class Downloader:
    """Una descarga a la vez, con reanudación y comprobación de tamaño y sha256."""

    def __init__(self):
        self.lock = threading.Lock()
        self.state = {"running": False, "group": None, "done": 0, "total": 0, "error": None}

    def start(self, name: str) -> bool:
        with self.lock:
            if self.state["running"]:
                return False
            items = [d for d in group(name) if not present(d)]
            self.state = {"running": True, "group": name, "done": 0,
                          "total": sum(d["size"] for d in items), "error": None}
        threading.Thread(target=self._run, args=(items,), daemon=True).start()
        return True

    def _run(self, items):
        try:
            for d in items:
                self.fetch(d)
        except Exception as e:  # noqa: BLE001 - cualquier fallo se enseña en la página
            log("descarga:", repr(e))
            self.state["error"] = "no_space" if getattr(e, "errno", None) == 28 else "download_failed"
        self.state["running"] = False

    def fetch(self, item: dict) -> None:
        path = dest(item)
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_name(path.name + ".part")
        base, last = self.state["done"], None
        if shutil.disk_usage(path.parent).free < item["size"] + 50_000_000:
            raise OSError(28, "disco lleno")
        for url in item["urls"]:
            try:
                have = part.stat().st_size if part.exists() else 0
                if have > item["size"]:
                    part.unlink()
                    have = 0
                if have < item["size"]:
                    req = urllib.request.Request(url, headers={"User-Agent": "mcp-translate"})
                    if have:
                        req.add_header("Range", f"bytes={have}-")
                    with urllib.request.urlopen(req, timeout=60) as r:
                        if have and r.status != 206:
                            have = 0
                        with open(part, "ab" if have else "wb") as f:
                            self.state["done"] = base + have
                            while chunk := r.read(1 << 18):
                                f.write(chunk)
                                self.state["done"] += len(chunk)
                h = hashlib.sha256()
                with open(part, "rb") as f:
                    while chunk := f.read(1 << 20):
                        h.update(chunk)
                if h.hexdigest() != item["sha256"]:
                    part.unlink()
                    raise ValueError(f"{item['id']}: el sha256 no coincide")
                os.replace(part, path)
                self.state["done"] = base + item["size"]
                return
            except Exception as e:  # noqa: BLE001 - se prueba el siguiente espejo
                last = e
                self.state["done"] = base
        raise last or OSError(item["id"])
