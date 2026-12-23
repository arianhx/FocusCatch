"""Build a GUI-only desktop app without clearing the project's Android output."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib

import pefile


def build():
    root = Path(__file__).resolve().parents[1]
    version = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    installed = Path(os.environ["LOCALAPPDATA"]) / "Programs" / "FocusCatch" / "FocusCatch.exe"
    installed.parent.mkdir(parents=True, exist_ok=True)
    # Flet clears build/ and dist/ in the working directory. Use a fresh staging
    # directory on the destination volume so replacement is also atomic.
    with tempfile.TemporaryDirectory(dir=installed.parent) as work:
        subprocess.run([
            Path(sys.executable).with_name("flet.exe"), "pack", root / "tools" / "windows.py",
            "--name", "FocusCatch", "--icon", root / "FocusCatch.ico",
            "--product-name", "FocusCatch", "--product-version", version,
            "--file-description", "FocusCatch", "--file-version", version + ".0",
            "--add-data", f"{root / 'src' / 'assets'}:assets",
            f"--pyinstaller-build-args=--paths={root / 'src'}",
        ], cwd=work, check=True)
        output = Path(work) / "dist" / installed.name
        with pefile.PE(str(output), fast_load=True) as binary:
            if binary.OPTIONAL_HEADER.Subsystem != pefile.SUBSYSTEM_TYPE["IMAGE_SUBSYSTEM_WINDOWS_GUI"]:
                raise RuntimeError("Expected a GUI executable without a console.")
        os.replace(output, installed)
    print(f"Installed {installed}")
    subprocess.run(["cscript.exe", "//nologo", root / "tools" / "shortcut.js", installed], check=True)


if __name__ == "__main__":
    build()
