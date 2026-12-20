"""Silent Windows launcher for VaultPDF using the isolated .venv."""

from __future__ import annotations

from pathlib import Path
import subprocess
import sys


def main() -> int:
    root = Path(__file__).resolve().parent
    venv_pythonw = root / ".venv" / "Scripts" / "pythonw.exe"
    if venv_pythonw.is_file() and Path(sys.executable).resolve() != venv_pythonw.resolve():
        creationflags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(
            subprocess, "CREATE_NO_WINDOW", 0
        )
        subprocess.Popen(
            [str(venv_pythonw), "-m", "vaultpdf", *sys.argv[1:]],
            cwd=str(root),
            creationflags=creationflags,
        )
        return 0

    src_dir = str(root / "src")
    if src_dir not in sys.path:
        sys.path.insert(0, src_dir)
    from vaultpdf.__main__ import main as run_app

    return run_app()


if __name__ == "__main__":
    raise SystemExit(main())
