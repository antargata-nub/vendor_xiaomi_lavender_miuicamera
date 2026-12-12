#!/usr/bin/env python3
"""Select the existing software JPEG reprocessor in the pinned lavender APK."""

import argparse
import hashlib
from pathlib import Path
import struct
import zipfile
import zlib


APK_SHA256 = "60966ca19120dd9ac31a24620da143cfbf2dfa2ddbe40565c319ff966ca02748"
DEX_MEMBER = "classes4.dex"
DEX_SHA256 = "2b1a2b3cbf13362c95e6e1860233897588927976ba6733fe9af5f160ca91dd89"

# ReprocessorFactory.init(Context), code_item at 0x454ee8, insns at 0x454ef8:
#   invoke-static {}, ReprocessorType.values()
#   move-result-object v1
#   const/4 v2, 0x0    -> const/4 v2, 0x2 (SOFTWARE_CODEC)
#   aget-object v0, v1, v2
# The original constant ignores integer/preferred_image_reprocessor_type.
# Both instructions have the same width; code offsets and handlers stay valid.
CHOICE_OFFSET = 0x454F0A
CHOICE_CONTEXT = bytes.fromhex("71 00 07 0d 00 00 0c 01 12 02 46 00 01 02")


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def patch_dex(original):
    if hashlib.sha256(original).hexdigest() != DEX_SHA256:
        raise ValueError("Unexpected classes4.dex SHA-256; re-audit the APK before patching")
    start = CHOICE_OFFSET - 8
    if original[start:start + len(CHOICE_CONTEXT)] != CHOICE_CONTEXT:
        raise ValueError("ReprocessorFactory.init instruction context does not match")

    patched = bytearray(original)
    patched[CHOICE_OFFSET + 1] = 0x22
    # DEX signature covers bytes 32..end; Adler-32 also covers the new signature.
    patched[12:32] = hashlib.sha1(patched[32:]).digest()
    struct.pack_into("<I", patched, 8, zlib.adler32(patched[12:]) & 0xFFFFFFFF)
    return bytes(patched)


def patch_apk(source, output):
    if source.resolve() == output.resolve():
        raise ValueError("Input and output APK paths must differ")
    if sha256_file(source) != APK_SHA256:
        raise ValueError("Unexpected MiuiCamera APK SHA-256; re-audit the APK before patching")

    with zipfile.ZipFile(source) as original:
        patched = patch_dex(original.read(DEX_MEMBER))
        # Repacking removes the old APK signing block. android_app_import signs
        # the generated APK with the ROM platform certificate after this step.
        with zipfile.ZipFile(output, "w") as result:
            result.comment = original.comment
            for entry in original.infolist():
                data = patched if entry.filename == DEX_MEMBER else original.read(entry)
                result.writestr(entry, data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        patch_apk(args.source, args.output)
    except (OSError, ValueError, zipfile.BadZipFile) as error:
        parser.exit(1, str(error) + "\n")


if __name__ == "__main__":
    main()
