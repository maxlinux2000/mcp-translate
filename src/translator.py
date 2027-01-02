# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 maxlinux2000
"""Traducción completa: detectar idioma, separar, traducir y recomponer."""
import re
import threading
import time

import languages
import segment
from common import BASE_LANGS, NAMES, SETTINGS_FILE, ApiError, env_int, log, read_json, write_atomic
from engines import Bergamot, HyMT

# Saludos y palabras sueltas: el detector estadístico no acierta con tan poco texto.
SHORT = {
    "es": "hola gracias adiós sí vale buenas ayuda perdón",
    "en": "hello hi thanks yes bye please help sorry ok okay",
    "fr": "bonjour salut merci oui aide pardon bonsoir",
    "it": "ciao grazie sì prego aiuto scusa buonasera",
    "de": "hallo danke ja tschüss bitte hilfe entschuldigung nein",
}
SHORT = {w: lg for lg, ws in SHORT.items() for w in ws.split()}


# El motor rápido confunde «3% left» (queda) con «left» (izquierda). Solo se corrige donde se ha
# comprobado que mejora: en francés y alemán ya lo traduce bien. No toca «turn left» ni «5% left the company».
_END = r"(?=\s*(?:[.,;:!?)\n]|$|on\b|in (?:the|your)\b|of\b|to\b|until\b|before\b))"
_PERCENT = re.compile(r"(\d\s?%|\bpercent) left\b" + _END, re.I)
_TIME = re.compile(r"(\d\s(?:seconds?|minutes?|hours?|days?)) left(?=\s*(?:[.,;:!?)\n]|$))", re.I)
FIXES = {("en", "es"): (_PERCENT, _TIME), ("en", "it"): (_PERCENT,)}


def prepare(text: str, src: str, dst: str) -> str:
    for rx in FIXES.get((src, dst), ()):
        text = rx.sub(r"\1 remaining", text)
    return text


ALIASES = (("zh", "zh-Hant"), ("no", "nb"), ("no", "nn"), ("hr", "bs"))


class Detector:
    def __init__(self):
        self._eld = None
        self.lock = threading.Lock()

    def load(self):
        with self.lock:
            if self._eld is None:
                from eld import LanguageDetector
                self._eld = LanguageDetector()
            return self._eld

    def detect(self, text: str) -> dict:
        """Mejor idioma entre los admitidos y, si el texto parece de otro, cuál es."""
        words = [w.strip(".,;:!?¡¿ ").lower() for w in text.split()]
        if len(words) <= 2:
            for w in words:
                if w in SHORT:
                    return {"language": SHORT[w], "reliable": True, "other": None}
        eld = self.load()
        with self.lock:
            scores = eld.detect(text[:2000]).scores()
        sources = languages.active()[0]
        for got, real in ALIASES:       # el detector no distingue estas variantes
            if got in scores and got not in sources and real in sources:
                scores[real] = scores.pop(got)
        known = {k: v for k, v in scores.items() if k in sources}
        if not known:
            top = max(scores, key=scores.get) if scores else None
            return {"language": None, "reliable": False, "other": top}
        best = max(known, key=known.get)
        top = max(scores, key=scores.get)
        rest = max((v for k, v in known.items() if k != best), default=0)
        other = top if top not in sources and len(text) >= 40 else None
        return {"language": best, "reliable": not other and known[best] - rest > 0.08, "other": other}


class Translator:
    def __init__(self):
        self.fast, self.high, self.detector = Bergamot(), HyMT(), Detector()
        self.idle = env_int("MCP_TRANSLATE_IDLE_SECONDS", 120)
        threading.Thread(target=self._reaper, daemon=True).start()

    def _reaper(self):
        while True:
            time.sleep(5)
            self.fast.reap(self.idle)
            self.high.reap(self.idle)

    def close(self):
        self.fast.close()
        self.high.close()

    # --- ajustes --------------------------------------------------------------
    @property
    def quality(self) -> str:
        return "high" if read_json(SETTINGS_FILE).get("quality") == "high" else "fast"

    @quality.setter
    def quality(self, value: str):
        import json
        write_atomic(SETTINGS_FILE, json.dumps({**read_json(SETTINGS_FILE), "quality": value}, indent=2))

    def pairs(self) -> list[str]:
        src, dst = languages.active()
        return [f"{a}-{b}" for a in src for b in dst if a != b]

    @staticmethod
    def check(code: str, usable: list[str]) -> None:
        """Error claro si un idioma no está: no es lo mismo que falte descargarlo que no existir."""
        if code in usable:
            return
        if code in NAMES and (code in BASE_LANGS or any(x["code"] == code and not x["installed"] for x in languages.extras())):
            raise ApiError("model_missing", 503, "Falta descargar un idioma: {name}. Añádelo en el panel «Traductor».",
                           name=code)
        raise ApiError("unsupported_language", 400, "Este idioma no está disponible: {name}.", name=code)

    # --- traducción -----------------------------------------------------------
    def source_of(self, text: str) -> str:
        d = self.detector.detect(text)
        if d["other"]:
            self.check(d["other"], [])
        if not d["language"]:
            raise ApiError("undetected_language", 400, "No se reconoce el idioma. Indica cuál es el de origen.")
        return d["language"]

    def translate(self, texts, target, source="auto", fmt="text", quality="auto", keep=(), timeout=120) -> dict:
        t0 = time.monotonic()
        src_ok, dst_ok = languages.active()
        if source != target:
            self.check(target, dst_ok)
            if source != "auto":
                self.check(source, src_ok)
        info = {"target": target, "detected": source == "auto"}
        docs = [segment.parse(t, fmt, keep) for t in texts]
        segs = [s for d in docs for s in d.walk()]
        if source == "auto":
            if not segs:
                return {"texts": list(texts), "source": target, "engine": "none", "ms": 0, **info}
            source = self.source_of(" ".join(s["text"] for s in segs))
        info["source"] = source
        if source == target or not segs:
            return {"texts": list(texts), "engine": "none", "ms": 0, **info}
        deadline = t0 + timeout
        quality = self.quality if quality == "auto" else quality
        engine = None
        if quality == "high":
            if self.high.available():
                try:
                    self._run(self.high, segs, source, target, deadline)
                    engine = self.high.name
                except Exception as e:  # noqa: BLE001 - siempre queda el motor rápido
                    log("hy-mt3:", repr(e), "-> se usa bergamot")
            if not engine:
                info["warning"] = "high_unavailable"
                deadline = max(deadline, time.monotonic() + 60)
        if not engine:
            for s in segs:
                s["text"] = prepare(s["text"], source, target)
            self._run(self.fast, segs, source, target, deadline)
            engine = self.fast.name
        return {"texts": [d.render() for d in docs], "engine": engine,
                "ms": round((time.monotonic() - t0) * 1000), **info}

    @staticmethod
    def _run(engine, segs, src, dst, deadline):
        out = engine.translate([s["text"] for s in segs], src, dst, deadline)
        redo = []
        for s, o in zip(segs, out, strict=True):
            s["out"] = o
            if s["marks"] and not segment.marks_ok(o, s["marks"]):
                redo.append(s)
        if not redo:
            return
        # Se ha perdido una marca: se traduce por trozos, para que el código quede intacto.
        jobs = []
        for s in redo:
            s["pieces"] = segment.split_marks(s["text"], s["marks"])
            jobs += [p for p in s["pieces"] if p not in s["marks"] and segment.LETTER.search(p)]
        done = iter(engine.translate([j.strip() for j in jobs], src, dst, deadline) if jobs else [])
        for s in redo:
            res = []
            for p in s.pop("pieces"):
                if p in s["marks"] or not segment.LETTER.search(p):
                    res.append(p)
                else:
                    core = next(done)
                    res.append(p[:len(p) - len(p.lstrip())] + core.strip() + p[len(p.rstrip()):])
            s["out"] = "".join(res)
