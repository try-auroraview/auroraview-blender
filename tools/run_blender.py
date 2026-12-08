"""Run native host tests in a new, isolated Blender process."""

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blender", required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--gui", action="store_true")
    args, arguments = parser.parse_known_args()
    args.report = args.report.resolve()
    if args.report.exists():
        raise RuntimeError("Native checks require a new report path")
    with tempfile.TemporaryDirectory(prefix="auroraview-blender-") as directory:
        environment = os.environ.copy()
        for key in ("PYTHONHOME", "PYTHONPATH", "VIRTUAL_ENV", "CONDA_PREFIX"):
            environment.pop(key, None)
        for key in ("CONFIG", "SCRIPTS", "EXTENSIONS"):
            path = Path(directory) / key.lower()
            path.mkdir()
            environment["BLENDER_USER_" + key] = str(path)
        command = [args.blender, "--factory-startup"]
        if not args.gui:
            command.append("--background")
        command.extend(
            [
                "--python-exit-code",
                "1",
                "--python",
                str(Path(__file__).with_name("blender_checks.py")),
                "--",
                "--report",
                str(args.report),
            ]
        )
        if args.gui:
            command.append("--gui")
        command.extend(arguments)
        result = subprocess.run(command, env=environment, timeout=180)
        if result.returncode:
            return result.returncode
        report = json.loads(args.report.read_text(encoding="utf-8"))
        return 0 if report.get("accepted") else 1


if __name__ == "__main__":
    sys.exit(main())
