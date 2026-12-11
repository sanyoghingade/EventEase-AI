import os
import subprocess
import sys
from pathlib import Path


def _reexec_in_venv_if_needed() -> None:
    """If run directly via global python while ./venv exists, re-launch inside ./venv."""
    if __name__ != "__main__":
        return
    root_dir = Path(__file__).resolve().parent
    candidates = [
        root_dir / "venv" / "Scripts" / "python.exe",  # Windows
        root_dir / "venv" / "bin" / "python",          # Linux/macOS
    ]
    for venv_py in candidates:
        if venv_py.exists() and Path(sys.executable).resolve() != venv_py.resolve():
            raise SystemExit(subprocess.call([str(venv_py), str(Path(__file__).resolve()), *sys.argv[1:]]))


_reexec_in_venv_if_needed()

from app import create_app  # noqa: E402

env_name = os.getenv("FLASK_ENV", "development")
if env_name not in {"development", "testing", "production"}:
    env_name = "development"

app = create_app(env_name)

if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=app.config.get("DEBUG", False))
