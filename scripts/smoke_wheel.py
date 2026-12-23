"""Build the current checkout and run the installed CLI away from repository imports."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def smoke():
    with tempfile.TemporaryDirectory(prefix="institutional-smoke-") as workspace:
        scratch = Path(workspace)
        env = os.environ.copy()
        env.pop("VIRTUAL_ENV", None)
        env.pop("PYTHONPATH", None)
        env["UV_PROJECT_ENVIRONMENT"] = str(scratch / "venv")
        binaries = scratch / "venv" / ("Scripts" if os.name == "nt" else "bin")
        python = binaries / ("python.exe" if os.name == "nt" else "python")
        executable = binaries / ("ic.exe" if os.name == "nt" else "ic")

        def uv(*args):
            subprocess.run(["uv", *args], cwd=ROOT, env=env, check=True)

        def ic(*args, expected=0):
            result = subprocess.run(
                [executable, *args], cwd=scratch, env=env, stdout=subprocess.PIPE, text=True
            )
            if result.returncode != expected:
                raise RuntimeError(f"Expected {expected}, got {result.returncode}: {args}")
            return result.stdout

        uv("build", "--wheel", "--out-dir", scratch / "dist")
        (wheel,) = (scratch / "dist").glob("*.whl")
        uv("sync", "--locked", "--no-install-project", "--no-dev", "--python", sys.executable)
        uv("pip", "install", "--no-deps", "--python", python, wheel)
        ic("init", "my team")
        ic("test", "my team")
        ic("my team", "--as-of", "2026-01-01", "--explain", "Spend", expected=1)
        project = ROOT / "examples" / "teams"
        ic("test", project, "--coverage")
        ic("test", ROOT / "examples" / "delivery")
        archive = ic("archive", project, "--as-of", "2026-05-02")
        (scratch / "record.json").write_text(archive, encoding="utf-8")
        outcome = json.loads(ic("verify", "record.json"))
        if not outcome["reproduced"] or outcome["attention"] != ["Ship"]:
            raise RuntimeError(f"Unexpected review outcome: {outcome}")
        print(f"Verified {wheel.name} in a clean environment on Python {sys.version.split()[0]}")


if __name__ == "__main__":
    smoke()
