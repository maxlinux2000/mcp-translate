# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 maxlinux2000
"""Copia los modelos a las Releases de tu repositorio de GitHub y los pone como primera dirección de descarga.

    python tools/publish_models.py --dry-run      descarga y comprueba los ficheros, sin publicar nada
    python tools/publish_models.py                publica (necesita «gh auth login»)

Tras publicar, comprueba cada dirección y añade las nuevas a src/catalog.json y kasaii.json. npm queda de segundo espejo.
"""
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NOTES = """Modelos de Firefox Translations (Mozilla), sin cambios, para mcp-translate.

Licencia: MPL-2.0 (https://www.mozilla.org/MPL/2.0/).
Origen: https://github.com/mozilla/firefox-translations-models y https://github.com/mozilla/translations.
Empaquetados por los paquetes npm @langle/mt-*. SHA256SUMS contiene la suma de cada fichero.
"""


def digest(stream) -> str:
    h = hashlib.sha256()
    while chunk := stream.read(1 << 20):
        h.update(chunk)
    return h.hexdigest()


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", default="maxlinux2000/mcp-translate")
    ap.add_argument("--tag", default="models-1")
    ap.add_argument("--dir", default=str(ROOT / "dist-models"))
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    if not a.dry_run and not shutil.which("gh"):
        sys.exit("Falta el programa «gh»: https://cli.github.com")
    out = Path(a.dir)
    out.mkdir(parents=True, exist_ok=True)
    catalog_file, card_file = ROOT / "src" / "catalog.json", ROOT / "kasaii.json"
    catalog = json.loads(catalog_file.read_text(encoding="utf-8"))
    files = []
    for d in catalog["fast"]:
        path = out / f"{d['id']}.tgz"
        if not path.exists():
            with urllib.request.urlopen(d["urls"][-1], timeout=60) as r, open(path, "wb") as f:
                shutil.copyfileobj(r, f)
        with open(path, "rb") as f:
            if digest(f) != d["sha256"]:
                sys.exit(f"{path.name}: el sha256 no coincide. Borra el fichero y repite.")
        print("comprobado", path.name)
        files.append(path)
    sums = out / "SHA256SUMS"
    sums.write_text("".join(f"{d['sha256']}  {d['id']}.tgz\n" for d in catalog["fast"]), encoding="utf-8")
    if a.dry_run:
        print("Todo listo. No se ha publicado nada.")
        return
    subprocess.run(["gh", "release", "create", a.tag, *map(str, files), str(sums), "--repo", a.repo,
                    "--title", f"Modelos de traducción ({a.tag})", "--notes", NOTES, "--latest=false"], check=True)
    urls = {}
    for d in catalog["fast"]:
        url = f"https://github.com/{a.repo}/releases/download/{a.tag}/{d['id']}.tgz"
        with urllib.request.urlopen(url, timeout=120) as r:
            if digest(r) != d["sha256"]:
                sys.exit(f"{url}: el sha256 no coincide. No se ha cambiado el catálogo.")
        urls[d["id"]] = url
    card = json.loads(card_file.read_text(encoding="utf-8"))
    for d in (*catalog["fast"], *card["downloads"]):
        if d["id"] in urls:
            d["urls"] = [urls[d["id"]], *(u for u in d["urls"] if u != urls[d["id"]])]
    catalog_file.write_text(json.dumps(catalog, indent=2) + "\n", encoding="utf-8")
    card_file.write_text(json.dumps(card, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("Publicado. Guarda en git los cambios de src/catalog.json y kasaii.json.")


if __name__ == "__main__":
    main()
