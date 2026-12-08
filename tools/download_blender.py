"""Fetch an official CI archive, verify its SHA256, then extract it safely."""

import argparse
import hashlib
import tarfile
import tempfile
import urllib.request
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--destination", required=True, type=Path)
    args = parser.parse_args()
    release = ".".join(args.version.split(".")[:2])
    url = (
        f"https://download.blender.org/release/Blender{release}/"
        f"blender-{args.version}-linux-x64.tar.xz"
    )
    args.destination.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryFile() as archive:
        digest = hashlib.sha256()
        with urllib.request.urlopen(url, timeout=90) as response:
            while chunk := response.read(1024 * 1024):
                digest.update(chunk)
                archive.write(chunk)
        if digest.hexdigest() != args.sha256:
            raise RuntimeError("Official Blender archive checksum mismatch")
        archive.seek(0)
        with tarfile.open(fileobj=archive, mode="r:xz") as bundle:
            bundle.extractall(args.destination, filter="data")
    print(f"Verified Blender {args.version}: {args.sha256}")


if __name__ == "__main__":
    main()
