"""Build the Lambda deployment package without modifying the application.

Copies ``src/climegreen`` and the seed CSV into ``terraform/build/package``
(read-only use of the existing code and data), adds the Lambda handler from
``terraform/lambda`` and installs Flask for the Lambda arm64 runtime.
Run by Terraform, or manually: ``python build_package.py``.
"""

from __future__ import annotations

import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path

TERRAFORM_DIR = Path(__file__).resolve().parent
ROOT = TERRAFORM_DIR.parent
PACKAGE_DIR = TERRAFORM_DIR / "build" / "package"


def main() -> None:
    if PACKAGE_DIR.exists():
        shutil.rmtree(PACKAGE_DIR)
    PACKAGE_DIR.mkdir(parents=True)

    shutil.copytree(
        ROOT / "src" / "climegreen",
        PACKAGE_DIR / "climegreen",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    shutil.copy2(TERRAFORM_DIR / "lambda" / "handler.py", PACKAGE_DIR / "handler.py")
    shutil.copy2(
        ROOT / "data" / "raw" / "datos_meteorologicos_prueba.csv",
        PACKAGE_DIR / "seed.csv",
    )
    requirements = str(TERRAFORM_DIR / "lambda" / "requirements.txt")
    if importlib.util.find_spec("pip") is not None:
        command = [
            sys.executable,
            "-m",
            "pip",
            "install",
            "--quiet",
            "--target",
            str(PACKAGE_DIR),
            "--platform",
            "manylinux2014_aarch64",
            "--python-version",
            "3.13",
            "--implementation",
            "cp",
            "--only-binary=:all:",
            "-r",
            requirements,
        ]
    elif shutil.which("uv"):
        # uv-managed environments have no pip; uv installs the package.
        command = [
            "uv",
            "pip",
            "install",
            "--quiet",
            "--target",
            str(PACKAGE_DIR),
            "--python-platform",
            "aarch64-manylinux2014",
            "--python-version",
            "3.13",
            "-r",
            requirements,
        ]
    else:
        raise SystemExit("Se necesita pip o uv para empaquetar Flask")
    subprocess.run(command, check=True)
    print(f"Lambda package built at {PACKAGE_DIR}")


if __name__ == "__main__":
    main()
