#!/usr/bin/env python3
"""Import the pinned ARM64 Raphael engine, dependencies and bokeh assets."""

import argparse
import hashlib
from pathlib import Path
import struct
import urllib.request


ROOT = Path(__file__).resolve().parents[1]
SOURCE = (
    "https://raw.githubusercontent.com/ArrowOS-Devices/"
    "android_vendor_xiaomi_raphael/"
    "3fc6b089bb7c75aee10afc58107d6bddc18a88d3/proprietary/vendor/"
)
FIXUPS = {
    "libalhLDC.so": (
        "AHardwareBuffer_allocate", "AHardwareBuffer_describe", "AHardwareBuffer_lock",
        "AHardwareBuffer_release", "AHardwareBuffer_unlock",
    ),
    "libalAILDC.so": (
        "AHardwareBuffer_allocate", "AHardwareBuffer_describe", "AHardwareBuffer_lock",
        "AHardwareBuffer_release", "AHardwareBuffer_unlock",
    ),
    "libarcsoft_dualcam_refocus_front.so": (
        "remote_handle_close", "remote_handle_invoke", "remote_handle_open",
    ),
    "libarcsoft_dualcam_refocus_rear_t.so": (
        "remote_handle_close", "remote_handle_invoke", "remote_handle_open",
    ),
    "libarcsoft_dualcam_refocus_rear_w.so": (
        "remote_handle_close", "remote_handle_invoke", "remote_handle_open",
    ),
}


def entries(manifest):
    for line in (ROOT / manifest).read_text().splitlines():
        digest, name = line.split()
        yield digest, name


def normalize_versions(data, symbols):
    # The target LLNDK stubs and common CDSP library export these functions
    # without the donor's LIBNATIVEWINDOW / SDSPRPC versions. Bionic accepts
    # unversioned providers; clear only these requirements for strict ELF checks.
    section_offset = struct.unpack_from("<Q", data, 40)[0]
    section_size, section_count, names_index = struct.unpack_from("<HHH", data, 58)
    headers = [struct.unpack_from("<IIQQQQIIQQ", data, section_offset + i * section_size)
               for i in range(section_count)]
    names_header = headers[names_index]
    names = data[names_header[4]:names_header[4] + names_header[5]]
    sections = {names[h[0]:].split(b"\0", 1)[0].decode(): h for h in headers}
    dynsym = sections[".dynsym"]
    dynstr = sections[".dynstr"]
    versym = sections[".gnu.version"]
    strings = data[dynstr[4]:dynstr[4] + dynstr[5]]
    result = bytearray(data)
    found = set()
    for index in range(dynsym[5] // dynsym[9]):
        offset = dynsym[4] + index * dynsym[9]
        name_offset = struct.unpack_from("<I", data, offset)[0]
        name = strings[name_offset:].split(b"\0", 1)[0].decode()
        if name in symbols:
            if struct.unpack_from("<H", data, offset + 6)[0] != 0:
                raise SystemExit(f"Refusing to change an exported symbol: {name}")
            struct.pack_into("<H", result, versym[4] + index * 2, 1)  # VER_NDX_GLOBAL
            found.add(name)
    if found != set(symbols):
        raise SystemExit(f"Missing expected imported symbols: {set(symbols) - found}")
    # Only the selected 16-bit .gnu.version entries change; code, relocations,
    # SONAME, DT_NEEDED and segment layouts retain their original bytes.
    return bytes(result)


def install(digest, destination, source, cached=None, symbols=()):
    if destination.exists():
        installed = destination.read_bytes()
        expected = NORMALIZED[destination.name] if symbols else digest
        if hashlib.sha256(installed).hexdigest() == expected:
            print(f"Verified {destination.relative_to(ROOT)}")
            return
        if not symbols or hashlib.sha256(installed).hexdigest() != digest:
            raise SystemExit(f"Refusing to replace different content: {destination}")
        data = installed
    elif cached is not None and cached.is_file():
        data = cached.read_bytes()
    else:
        with urllib.request.urlopen(SOURCE + source, timeout=60) as response:
            data = response.read()
    if hashlib.sha256(data).hexdigest() != digest:
        raise SystemExit(f"SHA-256 mismatch: {source}")
    if destination.suffix == ".so" and (
        data[:6] != b"\x7fELF\x02\x01" or data[18:20] != b"\xb7\x00"
    ):
        raise SystemExit(f"Not an AArch64 ELF library: {source}")
    if symbols:
        data = normalize_versions(data, symbols)
        expected = NORMALIZED[destination.name]
        if hashlib.sha256(data).hexdigest() != expected:
            raise SystemExit(f"Normalized SHA-256 mismatch: {source}")
    destination.write_bytes(data)
    print(f"Imported {destination.relative_to(ROOT)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, help="Previously downloaded donor lib64 directory")
    args = parser.parse_args()
    for digest, name in entries("parallel-processing-donor.sha256"):
        # The APK's existing runtime also satisfies beautyshot's imports.
        if name == "libc++_shared.so":
            continue
        install(
            digest,
            ROOT / "proprietary/vendor/lib64" / name,
            "lib64/" + name,
            args.cache / name if args.cache else None,
            FIXUPS.get(name, ()),
        )
    for digest, name in entries("parallel-processing-assets.sha256"):
        install(digest, ROOT / name, name.removeprefix("proprietary/vendor/"))


if __name__ == "__main__":
    NORMALIZED = dict((name, digest) for digest, name in entries("parallel-processing-fixups.sha256"))
    main()
