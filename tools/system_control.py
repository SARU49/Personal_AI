"""Isolated Windows application launching; never invoke a shell."""
import os
import subprocess
from pathlib import Path

WINDOWS = os.name == "nt"


def open_app(app: str) -> dict:
    """Launch a fixed Windows executable after backend authorization."""
    if not WINDOWS:
        raise OSError("Opening applications is supported on Windows only")
    executables = {"notepad": "notepad.exe", "calculator": "calc.exe"}
    executable = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / executables[app]
    subprocess.Popen([str(executable)], shell=False)
    return {"launched": app}
