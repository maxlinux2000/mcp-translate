# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 maxlinux2000
"""Instalador común a los tres sistemas. Lo llaman install.sh e install.ps1. No pregunta nada."""
import argparse
import os
import secrets
import shutil
import subprocess
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SRC / "src"))
from common import tr  # noqa: E402

ITEMS = ("src", "i18n", "clients", "docs", "requirements.txt", "kasaii.json", "LICENSE", "THIRD_PARTY.md",
         "README.md", "README.en.md", "README.fr.md", "README.it.md", "README.de.md",
         "start-mcp-translate.sh", "start-mcp-translate.bat")


def run(*cmd, cwd=None):
    r = subprocess.run([str(c) for c in cmd], cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       encoding="utf-8", errors="replace")
    if r.returncode:
        print(r.stdout)
        last = (r.stdout.strip().splitlines() or [str(r.returncode)])[-1]
        raise RuntimeError(last)


def main() -> int:
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--home", "--target", dest="home")
    ap.add_argument("--service", action="store_true")
    ap.add_argument("--no-service", action="store_true")
    ap.add_argument("--no-models", action="store_true")
    ap.add_argument("-y", "--yes", action="store_true")
    a = ap.parse_args()
    ia = Path(os.environ.get("IA_DIR") or Path.home() / "IA")
    home = Path(a.home or os.environ.get("KASAII_TARGET") or ia / "MCP" / "translate").expanduser().resolve()
    print(tr("Instalando el traductor en {path}", path=home), flush=True)
    home.mkdir(parents=True, exist_ok=True)
    if home != SRC:
        for name in ITEMS:
            src, dst = SRC / name, home / name
            if src.is_dir():
                shutil.rmtree(dst, ignore_errors=True)
                shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__"))
            elif src.exists():
                shutil.copy2(src, dst)
    (home / "start-mcp-translate.sh").chmod(0o755)

    py = home / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    ok = py.exists() and subprocess.run([str(py), "-m", "pip", "--version"], capture_output=True).returncode == 0
    if not ok:
        print(tr("Creando el entorno de Python…"), flush=True)
        run(sys.executable, "-m", "venv", "--clear", home / ".venv")
    print(tr("Instalando dependencias…"), flush=True)
    run(py, "-m", "pip", "install", "--disable-pip-version-check", "--only-binary", ":all:",
        "-r", home / "requirements.txt")

    env = home / "mcp-translate.env"
    text = env.read_text(encoding="utf-8") if env.exists() else ""
    if "MCP_TRANSLATE_TOKEN=" not in text:
        env.touch(mode=0o600)
        env.write_text(text + ("\n" if text and not text.endswith("\n") else "")
                       + f"MCP_TRANSLATE_TOKEN={secrets.token_urlsafe(32)}\n", encoding="utf-8")
    if os.name != "nt":
        env.chmod(0o600)

    print(tr("Comprobando el motor…"), flush=True)
    run(py, "-X", "utf8", home / "src" / "server.py", "--check", cwd=home)
    if not (os.environ.get("KASAII") or a.no_models):      # con KASAII, los modelos los baja KASAII (downloads)
        print(tr("Descargando los modelos de traducción…"), flush=True)
        if subprocess.run([str(py), "-X", "utf8", str(home / "src" / "server.py"), "--download", "fast"]).returncode:
            print(tr("No se han podido descargar los modelos. Podrás hacerlo después desde el panel «Traductor»."))
    if a.service:
        print(tr("Este servidor no instala ningún servicio: lo arranca KASAII, o su lanzador start-mcp-translate."))
    print(tr("Listo. Abre KASAII o pulsa ▶ en 🧠 → Servidores MCP."))
    return 0


if __name__ == "__main__":
    if sys.version_info < (3, 10):
        print("Python 3.10+")
        sys.exit(1)
    try:
        sys.exit(main())
    except (OSError, RuntimeError, subprocess.SubprocessError) as e:
        print(tr("La instalación ha fallado: {error}", error=e))
        sys.exit(1)
