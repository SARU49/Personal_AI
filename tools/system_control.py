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


def lock_instance(path: Path):
    """Hold an OS advisory lock; process exit releases it even after a crash."""
    stream = path.open('a+b')
    try:
        if WINDOWS:
            import msvcrt
            if stream.tell() == 0:
                stream.write(b'0')
                stream.flush()
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as exc:
        stream.close()
        raise RuntimeError('Another TARA scheduler owns this task database') from exc
    return stream
