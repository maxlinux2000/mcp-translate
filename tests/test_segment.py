# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 maxlinux2000
"""Pruebas sin modelos: con un traductor que no cambia nada, el texto sale igual (salvo la negrita suelta)."""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import segment  # noqa: E402


def same(text, fmt="markdown", keep=(), f=lambda s: s):
    d = segment.parse(text, fmt, keep)
    for s in d.walk():
        s["out"] = f(s["text"])
        assert segment.marks_ok(s["out"], s["marks"]), s
    return d.render()


class Segment(unittest.TestCase):
    def test_identity(self):
        for t in ("# Title\n\nHello `x = 1` and [a link](https://a.b/c?d=1).\n", "- one\n- [ ] two\n  1. three\n",
                  "| A | B |\n|---|:-:|\n| yes | `no` |\n", "```py\nprint('hi')\n```\nEnd", "> quote\n\n---\n",
                  "**Note:** be careful.", "**All bold**", "✅ Done 🎉", "", "\n\n", "123", "Uses X1 and `y`", "a\r\nb\r\n",
                  "![img](a.png)", "Path /home/user/IA/x.txt and C:\\Temp\\a", "![a](b) [c d](e)", "~~~\nno end"):
            self.assertEqual(same(t), t)
            self.assertEqual(same(t, "text"), t)

    def test_code_untouched(self):
        up = lambda s: re.sub(r"[a-z]+", lambda m: m[0].upper(), s)  # noqa: E731
        got = same("Run `pip install x` now.\n```\nkeep me\n```\n", f=up)
        self.assertEqual(got, "RUN `pip install x` NOW.\n```\nkeep me\n```\n")

    def test_inline_bold(self):
        self.assertEqual(same("Press **Start** and *wait* for 2*3*4."), "Press Start and wait for 2*3*4.")

    def test_keep(self):
        d = segment.parse("Open Maple Studio now", "text", ["Maple Studio"])
        self.assertEqual(d.segments[0]["text"], "Open X1 now")

    def test_join_lines(self):
        t = "This is a paragraph that somebody wrapped by hand at a\nfixed width."
        self.assertEqual(len(segment.parse(t, "markdown").segments), 1)


class Fixes(unittest.TestCase):
    def test_left(self):
        from translator import prepare
        for t, want in (("Disk almost full: 3% left.", "Disk almost full: 3% remaining."),
                        ("12 % left on the disk", "12 % remaining on the disk"),
                        ("10 minutes left", "10 minutes remaining")):
            self.assertEqual(prepare(t, "en", "es"), want)
        for t in ("Turn left after 200 metres.", "5% left the company.", "She left 3 hours ago.", "3% left-aligned"):
            self.assertEqual(prepare(t, "en", "es"), t)
        self.assertEqual(prepare("3% left.", "en", "de"), "3% left.")


class Cjk(unittest.TestCase):
    def test_url_ends_at_text(self):
        d = segment.parse("访问https://a.b/c下载文件，联系a@b.com谢谢", "text")
        self.assertEqual(list(d.segments[0]["marks"].values()), ["https://a.b/c", "a@b.com"])


class Registry(unittest.TestCase):
    H = "a" * 64

    def entry(self, arch="base-memory", status="Release", path="models/x/model.gz", **files):
        f = {"model": {"path": path, "uncompressedSize": 1000, "uncompressedHash": self.H}, "vocab": {"path": "models/x/v.gz"}}
        return {"architecture": arch, "releaseStatus": status, "files": {**f, **files}}

    def test_parse(self):
        from languages import parse
        got = parse({"models": {
            "pl-en": [self.entry("tiny", path="models/t"), self.entry(path="models/b")],
            "en-ko": [self.entry("base", "Release Desktop")],
            "en-zh_hant": [self.entry(vocab=None, srcVocab={"path": "models/s"}, trgVocab={"path": "models/t"})],
            "az-en": [self.entry(status="Nightly")], "sr-en": [self.entry(status=None)],
            "xx-en": [self.entry(path="models/../../etc")], "yy-en": [self.entry(path="https://evil/x")],
            "es-fr": [self.entry()], "../a-en": [self.entry()], "zz-en": "roto", "en-qq": [self.entry(vocab=None)]}})
        self.assertEqual(set(got), {"pl-en", "en-ko", "en-zh-Hant"})
        self.assertEqual(got["pl-en"]["files"]["model"]["path"], "models/b")

    def test_route(self):
        from languages import route
        have = {"es-en", "en-es", "hbs-en", "en-hr"}
        self.assertEqual(route("hr", "es", have), ["hbs-en", "en-es"])
        self.assertEqual(route("en", "hr", have), ["en-hr"])
        self.assertIsNone(route("es", "pl", have))


class Startup(unittest.TestCase):
    def test_no_dns(self):
        """Abrir el puerto no consulta el DNS: en macOS tardaba más de los 25 s que espera KASAII."""
        from unittest import mock
        import server
        with mock.patch("socket.getfqdn", side_effect=AssertionError("consulta al DNS")):
            httpd = server.Server(("127.0.0.1", 0), server.Handler)
        self.assertGreater(httpd.server_port, 0)
        httpd.server_close()


class I18n(unittest.TestCase):
    def test_same_keys(self):
        used = set()
        for p in (*(ROOT / "src").glob("*.py"), ROOT / "tools" / "install.py"):
            src = p.read_text(encoding="utf-8")
            used |= set(re.findall(r'\b(?:tr|every)\("((?:[^"\\]|\\.)+)"', src))
            used |= set(re.findall(r'ApiError\("\w+", \d+, "((?:[^"\\]|\\.)+)"', src))
            used |= set(re.findall(r'^MISSING = "(.+)"', src, re.M))
        used |= set(re.findall(r"\{\{(.+?)\}\}", (ROOT / "src" / "page.html").read_text(encoding="utf-8")))
        for lg in ("en", "fr", "it", "de"):
            have = json.loads((ROOT / "i18n" / f"{lg}.json").read_text(encoding="utf-8"))
            self.assertEqual(used, set(have), lg)
            for k, v in have.items():
                self.assertEqual(sorted(re.findall(r"\{\w+\}", k)), sorted(re.findall(r"\{\w+\}", v)), (lg, k))

    def test_card(self):
        card = json.loads((ROOT / "kasaii.json").read_text(encoding="utf-8"))
        cat = json.loads((ROOT / "src" / "catalog.json").read_text(encoding="utf-8"))["fast"]
        self.assertEqual([{k: d[k] for k in cat[0]} for d in card["downloads"] if not d.get("optional")], cat)
        self.assertLessEqual(len(card["downloads"]), 16)
        from common import VERSION
        self.assertEqual(card["version"], VERSION)

        def walk(v):
            if isinstance(v, dict):
                if "es" in v:
                    self.assertEqual(set(v), {"es", "en", "fr", "it", "de"})
                [walk(x) for x in v.values()]
            elif isinstance(v, list):
                [walk(x) for x in v]
        walk(card)


if __name__ == "__main__":
    unittest.main()
