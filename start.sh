#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
python=.venv/bin/python

if [[ ! -x "$python" ]]; then
    python3 -m venv --without-pip .venv
fi

if ! "$python" -m pip --version >/dev/null 2>&1; then
    if "$python" -c 'import ensurepip' 2>/dev/null; then
        "$python" -m ensurepip
    else
        # Minimal Ubuntu installations may omit ensurepip.
        "$python" - <<'PYTHON'
import hashlib, os, subprocess, sys, tempfile
from pathlib import Path
from urllib.request import urlopen

with tempfile.TemporaryDirectory() as folder:
    wheel = Path(folder) / "pip-25.3-py3-none-any.whl"
    with urlopen("https://files.pythonhosted.org/packages/py3/p/pip/" + wheel.name, timeout=30) as response:
        data = response.read()
    if hashlib.sha256(data).hexdigest() != "9655943313a94722b7774661c21049070f6bbb0a1516bf02f7c8d5d9201514cd":
        raise SystemExit("pip checksum mismatch")
    wheel.write_bytes(data)
    subprocess.run([sys.executable, "-m", "pip", "install", "--no-index",
                    "--ignore-installed", str(wheel)], check=True,
                   env=dict(os.environ, PYTHONPATH=str(wheel)))
PYTHON
    fi
fi

# Fully installed environments can start offline.
"$python" -m pip --disable-pip-version-check install --quiet -r requirements.txt
echo "ThermalMaster P1 · http://127.0.0.1:8000 · Ctrl+C to stop"
exec "$python" -m workstation.server "$@"
