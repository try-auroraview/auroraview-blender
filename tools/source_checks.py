"""Run the source and distribution checks with the current interpreter."""

import subprocess
import sys


def main() -> None:
    commands = (
        ("-m", "unittest", "discover", "-s", "tests", "-v"),
        ("-m", "ruff", "check", "src", "tests", "tools"),
        ("-m", "ruff", "format", "--check", "src", "tests", "tools"),
        ("-m", "build", "--no-isolation"),
        ("tools/verify_wheel.py",),
        ("tools/build_extension.py",),
        ("tools/verify_extension.py",),
    )
    for args in commands:
        subprocess.run((sys.executable, *args), check=True)


if __name__ == "__main__":
    main()
