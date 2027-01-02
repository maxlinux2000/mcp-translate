# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2027 maxlinux2000
"""Idiomas: los cinco de serie y los que se añaden desde el registro oficial de Mozilla.

Cada modelo traduce en un sentido, siempre desde o hacia el inglés: «pl-en», «en-pl». Entre otros dos idiomas
se encadenan dos. Los de serie son models/<par>.tgz; los añadidos, models/<par>.tar.
"""
import json
import os
import re
import time
import urllib.request

from common import BASE_LANGS, MODELS_DIR, NAMES, read_json, write_atomic

BUCKET = "https://storage.googleapis.com/moz-fx-translations-data--303e-prod-translations-data"
REGISTRY = "db/models.json"
CACHE = MODELS_DIR / "registry.json"
SOUTH_SLAVIC = ("bs", "hr", "sr")       # «hbs-en» traduce los tres al inglés
ARCH = ("base-memory", "base", "tiny")  # el mismo orden de preferencia que Firefox
ROLES = {"model": "model", "vocab": "vocab", "srcVocab": "srcvocab", "trgVocab": "trgvocab"}
CODE = re.compile(r"^[a-z]{2,3}(?:-[A-Z][a-z]{3})?$")
PATH = re.compile(r"^models/(?!.*\.\.)[\w./-]+$")
MAX_MODEL = 300_000_000


def bucket() -> str:
    return (os.environ.get("MCP_TRANSLATE_BUCKET") or BUCKET).rstrip("/")


def norm(code: str) -> str:
    """zh_hant -> zh-Hant"""
    a, _, b = code.replace("_", "-").partition("-")
    return f"{a.lower()}-{b.title()}" if b else a.lower()


def parse(data: dict) -> dict:
    """Del registro de Mozilla, el mejor modelo publicado de cada par. Lo que no encaja se ignora."""
    out = {}
    for key, entries in (data.get("models") or {}).items():
        a, sep, b = key.partition("-")
        a, b = norm(a), norm(b)
        if not sep or "en" not in (a, b) or a == b or not (CODE.match(a) and CODE.match(b)):
            continue
        best = None
        for e in entries if isinstance(entries, list) else []:
            files = e.get("files") or {}
            if not str(e.get("releaseStatus") or "").startswith("Release") or e.get("architecture") not in ARCH:
                continue
            got = {}
            for role, name in ROLES.items():
                f = files.get(role)
                if isinstance(f, dict) and PATH.match(str(f.get("path"))):
                    got[name] = {"path": f["path"], "size": f.get("uncompressedSize"), "sha256": f.get("uncompressedHash")}
            m = got.get("model")
            if not m or not isinstance(m["size"], int) or not 0 < m["size"] < MAX_MODEL:
                continue
            if not re.fullmatch(r"[0-9a-f]{64}", str(m["sha256"])):
                continue
            if "vocab" not in got and not {"srcvocab", "trgvocab"} <= set(got):
                continue
            rank = ARCH.index(e["architecture"])
            if best is None or rank < best[0]:
                best = (rank, got)
        if best:
            # Comprimido, un modelo ocupa unas tres cuartas partes; el vocabulario, menos de 1 MB.
            out[f"{a}-{b}"] = {"files": best[1], "size": int(best[1]["model"]["size"] * 0.75) + 500_000}
    return out


def refresh() -> dict:
    req = urllib.request.Request(f"{bucket()}/{REGISTRY}", headers={"User-Agent": "mcp-translate"})
    with urllib.request.urlopen(req, timeout=30) as r:
        raw = r.read(20_000_001)
    if len(raw) > 20_000_000:
        raise ValueError("registro demasiado grande")
    pairs = parse(json.loads(raw))
    if not pairs:
        raise ValueError("el registro no tiene modelos")
    MODELS_DIR.mkdir(exist_ok=True)
    write_atomic(CACHE, json.dumps({"updated": int(time.time()), "pairs": pairs}))
    return pairs


def registry() -> dict:
    return read_json(CACHE).get("pairs") or {}


def file_of(pair: str):
    for ext in ("tgz", "tar"):
        p = MODELS_DIR / f"{pair}.{ext}"
        if p.is_file():
            return p
    return None


def installed_pairs() -> set[str]:
    return {p.stem for p in MODELS_DIR.glob("*") if p.suffix in (".tgz", ".tar") and p.stem.count("-") >= 1}


def to_english(code: str, pairs) -> str | None:
    if f"{code}-en" in pairs:
        return f"{code}-en"
    return "hbs-en" if code in SOUTH_SLAVIC and "hbs-en" in pairs else None


def from_english(code: str, pairs) -> str | None:
    return f"en-{code}" if f"en-{code}" in pairs else None


def active() -> tuple[list[str], list[str]]:
    """Idiomas desde los que se puede traducir y a los que se puede traducir, con lo que hay descargado."""
    have = installed_pairs()
    dst = {p[3:] for p in have if p.startswith("en-")}
    src = {p[:-3] for p in have if p.endswith("-en") and p != "hbs-en"}
    if "hbs-en" in have:
        src |= dst & set(SOUTH_SLAVIC)
    if dst:
        src.add("en")
    if src - {"en"}:
        dst.add("en")
    key = lambda c: (c not in BASE_LANGS, BASE_LANGS.index(c) if c in BASE_LANGS else 0, c)  # noqa: E731
    return sorted(src, key=key), sorted(dst, key=key)


def route(src: str, dst: str, have) -> list[str] | None:
    steps = []
    if src != "en":
        steps.append(to_english(src, have))
    if dst != "en":
        steps.append(from_english(dst, have))
    return None if None in steps else steps


def extras() -> list[dict]:
    """Los idiomas que se pueden añadir, más los añadidos que ya no estén en el registro."""
    reg, have = registry(), installed_pairs()
    known = set(reg) | have
    codes = {c for p in known for c in (p[:-3] if p.endswith("-en") else p[3:],)} - {"hbs", *BASE_LANGS}
    if "nb" in codes and "no" in codes and "nb-en" not in have and "en-nb" not in have:
        codes.discard("nb")             # el mismo idioma dos veces
    out = []
    for c in sorted(codes):
        pairs = [p for p in (to_english(c, known), from_english(c, known)) if p]
        if not pairs:
            continue
        out.append({"code": c, "name": NAMES.get(c, c), "pairs": pairs, "reads": to_english(c, known) is not None,
                    "writes": from_english(c, known) is not None, "installed": all(p in have for p in pairs),
                    "size": sum(reg[p]["size"] if p in reg else file_of(p).stat().st_size for p in pairs),
                    "pending": sum(reg[p]["size"] for p in pairs if p not in have)})
    return out


def remove(code: str) -> None:
    have = installed_pairs()
    for p in (f"{code}-en", f"en-{code}"):
        (MODELS_DIR / f"{p}.tar").unlink(missing_ok=True)
    if code in SOUTH_SLAVIC and not any(f"en-{c}" in have for c in SOUTH_SLAVIC if c != code):
        (MODELS_DIR / "hbs-en.tar").unlink(missing_ok=True)
