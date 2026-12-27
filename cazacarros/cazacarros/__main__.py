"""`python -m cazacarros` y punto de entrada del ejecutable (PyInstaller)."""
import os
import sys
from pathlib import Path

if getattr(sys, "frozen", False):
    # En el .exe: la base, config.toml y .env van al lado del ejecutable, no en la carpeta temporal.
    os.chdir(Path(sys.executable).resolve().parent)

from cazacarros.cli import main  # noqa: E402 (import absoluto: así funciona también dentro del .exe)

if __name__ == "__main__":
    raise SystemExit(main())
