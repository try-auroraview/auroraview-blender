"""Run the source and distribution checks with the current interpreter."""

import argparse
import subprocess
import sys


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-python")
    args = parser.parse_args()
    actual = ".".join(str(value) for value in sys.version_info[:3])
    if args.expected_python and actual != args.expected_python:
        raise RuntimeError(f"Expected Python {args.expected_python}, got {actual}")
    print(f"Source check Python: {actual}", flush=True)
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
