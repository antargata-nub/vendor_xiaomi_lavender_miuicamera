#!/usr/bin/env python3
"""Fix parallel JPEG routing and YUV conversion in the pinned lavender APK."""

import argparse
import hashlib
from pathlib import Path
import struct
import zipfile
import zlib


APK_SHA256 = "60966ca19120dd9ac31a24620da143cfbf2dfa2ddbe40565c319ff966ca02748"
DEX_MEMBER = "classes4.dex"
DEX_SHA256 = "2b1a2b3cbf13362c95e6e1860233897588927976ba6733fe9af5f160ca91dd89"
CAPTURE_DEX_MEMBER = "classes.dex"
CAPTURE_DEX_SHA256 = "04cf5e23152eacf980b20b5812d7f0e7fe0e5fa736f2e1f7638b82f17b2a1b26"

# LocalParallelService.l() independently selects the capture encoder using the
# device's cached d7 configuration, overriding the patched factory default.
# Replace sget v1, LocalParallelService.c:I with const/4 v1, 2 and a NOP.
# This covers both initial setup and submit() without opening a virtual camera.
CAPTURE_OFFSET = 0x76EC4E
CAPTURE_SIZE = 4
CAPTURE_SHA256 = "be250402d4f7b46b26c4422dfb4b21fc7dc08e5443e631cb01e5c2678e88f72a"
CAPTURE_REPLACEMENT = bytes.fromhex("12 21")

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


# ImageUtil.f(Image): read standard Android planes in Y/U/V order into I420.
# The original Qualcomm fallback swaps U/V when a Xiaomi capability is missing,
# and its bulk reads consume plane positions and include buffer padding.
# Keep the null/format checks and final return-object v3 at their original offsets.
# Read full-image dimensions: CvWatermarkUtil uses those dimensions and crops the
# I420 frame itself. Absolute ByteBuffer.get(index) leaves plane positions intact.
I420_OFFSET = 0x5B6038
I420_SIZE = 470
I420_SHA256 = "3b807530156edac23fd49fe8199a20da7078cd56bd5d9844608f7950314578bc"
I420_REPLACEMENT = bytes.fromhex(
    "74 01 56 02 11 00"  # invoke-virtual/range {p0}, Image.getWidth()
    "0a 00"              # move-result v0
    "74 01 53 02 11 00"  # invoke-virtual/range {p0}, Image.getHeight()
    "0a 01"              # move-result v1
    "74 01 54 02 11 00"  # invoke-virtual/range {p0}, Image.getPlanes()
    "0c 02"              # move-result-object v2
    "71 00 d2 4e 00 00"  # invoke-static {}, ByteArrayPool.c()
    "0c 03"              # move-result-object v3
    "92 04 00 01"        # mul-int v4, v0, v1
    "da 04 04 03"        # mul-int/lit8 v4, v4, 3
    "db 04 04 02"        # div-int/lit8 v4, v4, 2
    "6e 20 d3 4e 43 00"  # invoke-virtual {v3,v4}, ByteArrayPool.get(int)
    "0c 03"              # move-result-object v3
    "12 04"              # const/4 v4, 0 (plane)
    "12 05"              # const/4 v5, 0 (output offset)
    "21 26"              # plane: array-length v6, v2
    "35 64 34 00"        # if-ge v4, v6, done
    "46 06 02 04"        # aget-object v6, v2, v4
    "6e 10 4c 02 06 00"  # invoke-virtual {v6}, Plane.getBuffer()
    "0c 07"              # move-result-object v7
    "6e 10 4e 02 06 00"  # invoke-virtual {v6}, Plane.getRowStride()
    "0a 08"              # move-result v8
    "6e 10 4d 02 06 00"  # invoke-virtual {v6}, Plane.getPixelStride()
    "0a 09"              # move-result v9
    "01 0a"              # move v10, v0
    "01 1b"              # move v11, v1
    "38 04 06 00"        # if-eqz v4, rows
    "e1 0a 00 01"        # shr-int/lit8 v10, v0, 1
    "e1 0b 01 01"        # shr-int/lit8 v11, v1, 1
    "12 0c"              # rows: const/4 v12, 0
    "35 bc 18 00"        # row: if-ge v12, v11, next_plane
    "92 0e 0c 08"        # mul-int v14, v12, v8
    "12 0d"              # const/4 v13, 0
    "35 ad 10 00"        # column: if-ge v13, v10, next_row
    "92 0f 0d 09"        # mul-int v15, v13, v9
    "b0 ef"              # add-int/2addr v15, v14
    "6e 20 4d f6 f7 00"  # invoke-virtual {v7,v15}, ByteBuffer.get(int)
    "0a 0f"              # move-result v15
    "4f 0f 03 05"        # aput-byte v15, v3, v5
    "d8 05 05 01"        # add-int/lit8 v5, v5, 1
    "d8 0d 0d 01"        # add-int/lit8 v13, v13, 1
    "28 f1"              # goto column
    "d8 0c 0c 01"        # next_row: add-int/lit8 v12, v12, 1
    "28 e9"              # goto row
    "d8 04 04 01"        # next_plane: add-int/lit8 v4, v4, 1
    "28 cc"              # goto plane
    # done: NOP padding leads to the existing return-object v3.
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


def finish_dex(patched):
    # DEX signature covers bytes 32..end; Adler-32 also covers the new signature.
    patched[12:32] = hashlib.sha1(patched[32:]).digest()
    struct.pack_into("<I", patched, 8, zlib.adler32(patched[12:]) & 0xFFFFFFFF)
    return bytes(patched)


def patch_capture_dex(original):
    if hashlib.sha256(original).hexdigest() != CAPTURE_DEX_SHA256:
        raise ValueError("Unexpected classes.dex SHA-256; re-audit the APK before patching")
    patched = bytearray(original)
    replace_block(patched, CAPTURE_OFFSET, CAPTURE_SIZE, CAPTURE_SHA256,
                  CAPTURE_REPLACEMENT)
    return finish_dex(patched)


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
    replace_block(patched, I420_OFFSET, I420_SIZE, I420_SHA256, I420_REPLACEMENT)
    replace_block(patched, WATERMARK_OFFSET, WATERMARK_SIZE,
                  WATERMARK_SHA256, WATERMARK_REPLACEMENT)
    return finish_dex(patched)


DEX_PATCHERS = {CAPTURE_DEX_MEMBER: patch_capture_dex, DEX_MEMBER: patch_dex}


def patch_apk(source, output):
    if source.resolve() == output.resolve():
        raise ValueError("Input and output APK paths must differ")
    if sha256_file(source) != APK_SHA256:
        raise ValueError("Unexpected MiuiCamera APK SHA-256; re-audit the APK before patching")

    with zipfile.ZipFile(source) as original:
        patched = {name: transform(original.read(name))
                   for name, transform in DEX_PATCHERS.items()}
        # Repacking removes the old APK signing block. android_app_import signs
        # the generated APK with the ROM platform certificate after this step.
        with zipfile.ZipFile(output, "w") as result:
            result.comment = original.comment
            for entry in original.infolist():
                data = (patched[entry.filename] if entry.filename in patched
                        else original.read(entry))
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
