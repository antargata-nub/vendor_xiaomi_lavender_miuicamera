#!/usr/bin/env python3
"""Print hashes and ELF dependencies from a ZIP without installing its contents."""

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import struct
import subprocess
import tempfile
import zipfile


def inspect_elf(data, temporary_file):
    if len(data) < 20 or data[4] not in (1, 2) or data[5] not in (1, 2):
        raise ValueError("Invalid ELF header")
    temporary_file.write_bytes(data)
    output = subprocess.check_output(
        ["readelf", "-dW", "--dyn-syms", str(temporary_file)],
        text=True,
        env=dict(os.environ, LC_ALL="C"),
    )
    byte_order = "<" if data[5] == 1 else ">"
    machine = struct.unpack_from(byte_order + "H", data, 18)[0]
    soname = re.search(r"\(SONAME\).*\[(.*?)\]", output)
    return {
        "class": {1: "ELF32", 2: "ELF64"}[data[4]],
        "machine": {40: "ARM", 183: "AArch64"}.get(machine, str(machine)),
        "soname": soname.group(1) if soname else None,
        "needed": re.findall(r"\(NEEDED\).*\[(.*?)\]", output),
        "exports_mi_open_lib": any(
            " UND " not in line
            and line.split()[-1:]
            and line.split()[-1].split("@")[0] == "MI_open_lib"
            for line in output.splitlines()
        ),
    }


def audit(archive):
    with archive.open("rb") as stream:
        checksum = hashlib.sha256()
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            checksum.update(chunk)
        digest = checksum.hexdigest()
    report = {"archive": archive.name, "sha256": digest, "files": []}
    with zipfile.ZipFile(archive) as package, tempfile.TemporaryDirectory() as temp:
        names = set()
        for entry in sorted(package.infolist(), key=lambda item: item.filename):
            if entry.is_dir():
                continue
            path = PurePosixPath(entry.filename)
            if path.is_absolute() or ".." in path.parts or entry.filename in names:
                raise ValueError("Ambiguous or unsafe ZIP path: " + entry.filename)
            names.add(entry.filename)
            # zipfile checks each member's CRC while reading. Store ELF bytes
            # under our own temporary filename, never under an archive path.
            data = package.read(entry)
            record = {
                "path": entry.filename,
                "size": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
            }
            if data.startswith(b"\x7fELF"):
                record["elf"] = inspect_elf(data, Path(temp) / "input.elf")
            elif entry.filename in ("module.prop", "customize.sh", "post-fs-data.sh"):
                record["text"] = data.decode("utf-8")
            report["files"].append(record)
    report["crc"] = "passed"
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    try:
        report = audit(args.archive)
    except (OSError, ValueError, KeyError, struct.error, zipfile.BadZipFile,
            subprocess.CalledProcessError) as error:
        parser.exit(1, f"Audit failed: {error}\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
