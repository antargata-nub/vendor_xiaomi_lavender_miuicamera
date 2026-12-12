#!/usr/bin/env python3
"""Use software JPEG encoding with stride-aware NV21 in the pinned lavender APK."""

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

# SoftwareCodecReprocessor.doCompress(): use the APK's ImageUtil.h(Image)
# converter. It samples Y, U and V using their row/pixel strides and packs NV21.
# The old code copied all bytes from plane 2 and assumed interleaved VU data.
# Keep code sizes fixed with NOPs so branch, exception and debug offsets survive.
YUV_OFFSET = 0x4589E8
YUV_SIZE = 178
YUV_SHA256 = "7bf7de2ed64df9c46ee39bc384f6f705aab9bdc22374739582239afdd6ceb824"
YUV_REPLACEMENT = bytes.fromhex(
    "71 10 d4 80 05 00"  # invoke-static {v5}, ImageUtil.h(Image): byte[]
    "0c 0b"              # move-result-object v11
    "6e 10 50 02 05 00"  # invoke-virtual {v5}, Image.getCropRect(): Rect
    "0c 09"              # move-result-object v9
    "6e 10 a8 01 09 00"  # invoke-virtual {v9}, Rect.width(): int
    "0a 0d"              # move-result v13
    "6e 10 9f 01 09 00"  # invoke-virtual {v9}, Rect.height(): int
    "0a 0e"              # move-result v14
    "12 28"              # const/4 v8, 2 (used by JPEG completion logging)
    "13 10 01 00"        # const/16 v16, 1 (used by JPEG completion logging)
    "12 0f"              # const/4 v15, 0 (tightly packed NV21 strides)
    "22 02 76 00"        # new-instance v2, YuvImage
    "13 0c 11 00"        # const/16 v12, NV21
    "07 2a"              # move-object v10, v2
    "76 06 c5 01 0a 00"  # invoke-direct/range {v10..v15}, YuvImage.<init>
)

# Compress the normalized crop using its dimensions, rather than full-image
# dimensions when Image.getCropRect() is smaller than the backing buffer.
JPEG_RECT_OFFSET = 0x458AA4
JPEG_RECT_SIZE = 26
JPEG_RECT_SHA256 = "ddc0b4664a6a3b027301586070f286446c15986d6ea454ed77a1af6419211979"
JPEG_RECT_REPLACEMENT = bytes.fromhex(
    "22 09 6d 00"        # new-instance v9, Rect
    "01 da"              # move v10, v13 (crop width)
    "01 eb"              # move v11, v14 (crop height)
    "70 5b 9d 01 69 a6"  # invoke-direct {v9,v6,v6,v10,v11}, Rect.<init>
)

# Util.a(Image, Rect, boolean, int, byte[]): obtain the same packed NV21 before
# extracting the reversible watermark region. The old bulk copy read capacity
# bytes from the current buffer position and assumed vendor chroma ordering.
# The existing crop loops below this block remain intact; v2 is now packed width.
# Translate the region into Image.getCropRect() coordinates without modifying the
# caller's Rect, since ImageUtil.h() returns only that image crop.
WATERMARK_OFFSET = 0x60E0F0
WATERMARK_SIZE = 144
WATERMARK_SHA256 = "e8828b5070beb6d5d9a9e988a7359c87e5f4c3fc3ea5f9b019469b0b7faa98dd"
WATERMARK_REPLACEMENT = bytes.fromhex(
    "08 00 10 00"        # move-object/from16 v0, p1 (region Rect)
    "71 10 d4 80 0f 00"  # invoke-static {p0/v15}, ImageUtil.h(Image): byte[]
    "0c 05"              # move-result-object v5
    "6e 10 50 02 0f 00"  # invoke-virtual {p0/v15}, Image.getCropRect(): Rect
    "0c 0c"              # move-result-object v12
    "6e 10 a8 01 0c 00"  # invoke-virtual {v12}, Rect.width(): int
    "0a 02"              # move-result v2 (packed row stride)
    "6e 10 9f 01 0c 00"  # invoke-virtual {v12}, Rect.height(): int
    "0a 01"              # move-result v1
    "12 03"              # const/4 v3, 0 (crop destination offset)
    "12 26"              # const/4 v6, 2 (chroma subsampling)
    "52 07 31 00"        # iget v7, v0, Rect.left
    "52 08 33 00"        # iget v8, v0, Rect.top
    "52 09 32 00"        # iget v9, v0, Rect.right
    "52 0a 30 00"        # iget v10, v0, Rect.bottom
    "52 cb 31 00"        # iget v11, v12, Rect.left
    "52 cc 33 00"        # iget v12, v12, Rect.top
    "b1 b7"              # sub-int/2addr v7, v11
    "b1 c8"              # sub-int/2addr v8, v12
    "b1 b9"              # sub-int/2addr v9, v11
    "b1 ca"              # sub-int/2addr v10, v12
    "22 00 6d 00"        # new-instance v0, Rect
    "70 5a 9d 01 70 98"  # invoke-direct {v0,v7,v8,v9,v10}, Rect.<init>
)


def replace_block(data, offset, size, expected_hash, replacement):
    if hashlib.sha256(data[offset:offset + size]).hexdigest() != expected_hash:
        raise ValueError("Unexpected instruction block at " + hex(offset))
    if len(replacement) > size or len(replacement) % 2:
        raise ValueError("Replacement must fit the original DEX code units")
    data[offset:offset + size] = replacement.ljust(size, b"\0")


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
    replace_block(patched, YUV_OFFSET, YUV_SIZE, YUV_SHA256, YUV_REPLACEMENT)
    replace_block(patched, JPEG_RECT_OFFSET, JPEG_RECT_SIZE,
                  JPEG_RECT_SHA256, JPEG_RECT_REPLACEMENT)
    replace_block(patched, WATERMARK_OFFSET, WATERMARK_SIZE,
                  WATERMARK_SHA256, WATERMARK_REPLACEMENT)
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
