# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2027 maxlinux2000
"""Descarga idiomas del registro de Mozilla y comprueba que traducen. Lo usa GitHub Actions.

    <carpeta instalada>/.venv/bin/python tools/check_languages.py <carpeta instalada> [códigos…]

Sin códigos, los prueba todos. Borra los que ha descargado.
"""
import os
import sys
import time
from pathlib import Path

HOME = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(HOME / "src"))
import languages  # noqa: E402
from downloads import Downloader  # noqa: E402
from engines import Bergamot  # noqa: E402

TEXT = "The house is big and the door is open. Tomorrow we will buy bread and milk."
WORDS = ("house", "big", "door", "open", "tomorrow", "buy", "bread", "milk")


def check(code: str) -> str:
    d, engine = Downloader(), Bergamot()
    try:
        d.add(code)
        while d.state["running"]:
            time.sleep(0.2)
        if code in d.errors:
            return f"ERROR: {d.errors[code]}"
        lang = next(x for x in languages.extras() if x["code"] == code)
        if not lang["writes"]:
            engine.translate(["Test 123."], code, "en", time.monotonic() + 120)
            return "solo lectura: carga bien"
        out = engine.translate([TEXT], "en", code, time.monotonic() + 120)[0]
        if not out.strip() or out == TEXT:
            return "ERROR: no traduce"
        if not lang["reads"]:
            return f"solo escritura: {out}"
        back = engine.translate([out], code, "en", time.monotonic() + 120)[0]
        hits = sum(w in back.lower() for w in WORDS)
        return f"{'bien' if hits >= 5 else 'REVISAR'} {hits}/{len(WORDS)}: {back}"
    except Exception as e:  # noqa: BLE001 - se sigue con el idioma siguiente
        return f"ERROR: {e!r}"
    finally:
        engine.close()


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    languages.refresh()
    before = {x["code"] for x in languages.extras() if x["installed"]}
    codes = sys.argv[2:] or [x["code"] for x in languages.extras()]
    rows = ["| Idioma | Resultado |", "| --- | --- |"]
    bad = 0
    for c in codes:
        r = check(c)
        bad += r.startswith("ERROR")
        rows.append(f"| {c} | {r} |")
        print(rows[-1], flush=True)
        if c not in before:
            languages.remove(c)
    if path := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(path, "a", encoding="utf-8") as f:
            f.write("\n".join(rows) + "\n")
    print(f"{len(codes)} idiomas, {bad} con errores")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
