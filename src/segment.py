# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 maxlinux2000
"""Separa lo que se traduce de lo que no: código, enlaces, marcas de Markdown, emojis y términos fijos."""
import re

FENCE = re.compile(r"^\s*(?:>\s*)*(```+|~~~+)")
PREFIX = re.compile(r"^(\s*(?:>\s*)*(?:#{1,6}\s+)?(?:(?:[-*+•]|\d{1,3}[.)])\s+)?(?:\[[ xX]\]\s+)?)")
RULE = re.compile(r"^\s*(?:[-*_]\s*){3,}$|^\s*\|?[\s:|-]*-{2,}[\s:|-]*$")
EMOJI = "\u2190-\u21ff\u2300-\u27bf\u2b00-\u2bff\ufe0f\u200d\u20e3\U0001f000-\U0001faff"
EDGE = re.compile(rf"^([\s{EMOJI}]*)(.*?)([\s{EMOJI}]*)$", re.S)
CJK = "\u3000-\u9fff\uac00-\ud7af\uff00-\uffef"     # sin espacios entre palabras: el enlace acaba donde empieza el texto
URL = rf"(?:https?://|www\.)[^\s<>()\"'{CJK}]+[^\s<>()\"'.,;:!?¿¡{CJK}]"
MAIL = r"[A-Za-z0-9._+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+"
COMMON = rf"{URL}|{MAIL}|\{{\{{?\w+\}}?\}}|%[sd]\b|[{EMOJI}]+"
PATHS = r"(?<!\w)(?:~|\.{1,2})?/[\w.-]+(?:/[\w.-]*)+|\b[A-Za-z]:\\[^\s]+"
IN_TEXT = re.compile(rf"(?:`[^`\n]+`|{COMMON}|{PATHS})")
IN_MD = re.compile(
    r"(?P<code>(`+)(?!`).+?(?<!`)\2(?!`))|(?P<math>\$\$.+?\$\$|\\\(.+?\\\)|\\\[.+?\\\])"
    r"|(?P<img>!\[[^\]]*\]\([^)]*\))|\[(?P<text>[^\]]+)\]\((?P<url>[^)\s]+(?:\s+\"[^\"]*\")?)\)"
    rf"|(?P<tag></?[A-Za-z][^>]*>|<{URL}>)|(?P<raw>{COMMON}|{PATHS})")
BOLD = re.compile(r"(\*\*|__)(?=\S)(.+?)(?<=\S)\1")
ITAL = re.compile(r"(?<![\w*])([*_])(?=[^\s*_])([^*_]+?)(?<=\S)\1(?![\w*])")
LETTER = re.compile(r"[^\W\d_]")


class Doc:
    """Lista de trozos: textos literales y segmentos que hay que traducir."""

    def __init__(self, keep=()):
        self.parts: list = []            # str literal | int (índice de segmento)
        self.segments: list[dict] = []   # {"text": con marcas, "marks": {marca: str | Doc}}
        words = sorted({k for k in keep if k and k.strip()}, key=len, reverse=True)
        self.keep_words = words
        self.keep = re.compile(r"(?<!\w)(?:" + "|".join(map(re.escape, words)) + r")(?!\w)") if words else None

    def lit(self, s: str) -> None:
        if s:
            self.parts.append(s)

    def add(self, text: str, md: bool) -> None:
        lead, core, tail = EDGE.match(text).groups()
        if not LETTER.search(core):
            self.lit(text)
            return
        self.lit(lead)
        if md:
            m = re.match(r"^(\*\*|__)([^*_]+?)\1(\s*:?\s*)(.*)$", core, re.S)
            # «**Etiqueta:** resto» y «**todo en negrita**» conservan la negrita.
            if m and (not m[4] or m[2].rstrip().endswith(":") or ":" in m[3]):
                self.lit(m[1]); self.add(m[2], True); self.lit(m[1] + m[3])
                if m[4]:
                    self.add(m[4], True)
                self.lit(tail)
                return
        self._segment(core, md)
        self.lit(tail)

    def _segment(self, core: str, md: bool) -> None:
        prefix = next(p for p in ("X", "KX", "XQ", "QXZ") if not re.search(rf"(?<![A-Za-z0-9]){p}\d", core))
        marks: dict = {}

        def mark(value) -> str:
            key = f"{prefix}{len(marks) + 1}"
            marks[key] = value
            return key

        def md_sub(m):
            if m["text"] is not None:
                inner = Doc(self.keep_words)
                inner.lit("["); inner.add(m["text"], False); inner.lit(f"]({m['url']})")
                return mark(inner)
            return mark(m[0])

        text = IN_MD.sub(md_sub, core) if md else IN_TEXT.sub(lambda m: mark(m[0]), core)
        if md:  # la negrita suelta dentro de una frase se quita: el motor no sabe recolocarla
            text = ITAL.sub(r"\2", BOLD.sub(r"\2", text))
        if self.keep:
            text = self.keep.sub(lambda m: mark(m[0]), text)
        left = re.sub(rf"(?<![A-Za-z0-9]){prefix}\d+(?![A-Za-z0-9])", "", text)
        if not LETTER.search(left):
            self._emit_marks(text, marks)
            return
        self.parts.append(len(self.segments))
        self.segments.append({"text": text, "marks": marks})

    def _emit_marks(self, text, marks) -> None:
        for piece in split_marks(text, marks):
            value = marks.get(piece, piece)
            self.parts.append(value) if value else None

    def walk(self):
        """Todos los segmentos, incluidos los textos de los enlaces."""
        for s in self.segments:
            yield s
            for v in s["marks"].values():
                if isinstance(v, Doc):
                    yield from v.walk()
        for p in self.parts:
            if isinstance(p, Doc):
                yield from p.walk()

    def render(self) -> str:
        out = []
        for p in self.parts:
            if isinstance(p, Doc):
                out.append(p.render())
            elif isinstance(p, int):
                s = self.segments[p]
                for piece in split_marks(s["out"], s["marks"]):
                    v = s["marks"].get(piece, piece)
                    out.append(v.render() if isinstance(v, Doc) else v)
            else:
                out.append(p)
        return "".join(out)


def split_marks(text: str, marks: dict) -> list[str]:
    if not marks:
        return [text]
    rx = "|".join(re.escape(k) for k in sorted(marks, key=len, reverse=True))
    return [p for p in re.split(rf"(?<![A-Za-z0-9])({rx})(?![A-Za-z0-9])", text) if p]


def marks_ok(out: str, marks: dict) -> bool:
    pieces = split_marks(out, marks)
    return all(pieces.count(k) == 1 for k in marks)


def parse(text: str, fmt: str = "text", keep=()) -> Doc:
    doc = Doc(keep)
    lines = text.splitlines(keepends=True)
    if fmt != "markdown":
        for line in lines:
            doc.add(line, False)
        return doc
    fence = None
    i = 0
    while i < len(lines):
        line = lines[i]
        i += 1
        m = FENCE.match(line)
        if fence:
            doc.lit(line)
            if m and m[1].startswith(fence):
                fence = None
            continue
        if m:
            fence = m[1]
            doc.lit(line)
            continue
        if not line.strip() or RULE.match(line):
            doc.lit(line)
            continue
        if line.lstrip().startswith("|"):
            for cell in re.split(r"((?<!\\)\|)", line):
                doc.lit(cell) if cell == "|" else doc.add(cell, True)
            continue
        prefix = PREFIX.match(line)[1]
        body = line[len(prefix):]
        # Une las líneas de un párrafo cortado a mano, para no traducir medias frases.
        while (i < len(lines) and "#" not in prefix and len(body.rstrip()) >= 50
               and not body.endswith(("  \n", "\\\n")) and not re.search(r"[.!?:;…]\s*$", body)
               and lines[i].strip() and not PREFIX.match(lines[i])[1].strip()
               and not FENCE.match(lines[i]) and not lines[i].lstrip().startswith("|") and not RULE.match(lines[i])):
            body = body.rstrip() + " " + lines[i].lstrip()
            i += 1
        doc.lit(prefix)
        doc.add(body, True)
    return doc
