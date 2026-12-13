#!/usr/bin/env python3
"""Validate the pinned APK patch and preserve every unrelated archive member."""

import hashlib
from pathlib import Path
import struct
import tempfile
from types import SimpleNamespace
import unittest
import zipfile
import zlib

import patch_miuicamera_reprocessor as patcher


SOURCE_APK = (Path(__file__).resolve().parents[1]
              / "proprietary/system/priv-app/MiuiCamera/MiuiCamera.apk")


def dex_method_names(data):
    """Resolve invoke operands against the APK's actual DEX method table."""
    string_count, string_offset = struct.unpack_from("<II", data, 56)
    strings = []
    for index in range(string_count):
        offset = struct.unpack_from("<I", data, string_offset + index * 4)[0]
        while data[offset] & 0x80:
            offset += 1
        offset += 1
        strings.append(data[offset:data.index(0, offset)].decode("utf-8", "replace"))
    type_count, type_offset = struct.unpack_from("<II", data, 64)
    types = [strings[struct.unpack_from("<I", data, type_offset + index * 4)[0]]
             for index in range(type_count)]
    proto_count, proto_offset = struct.unpack_from("<II", data, 72)
    protos = []
    for index in range(proto_count):
        _, result, params = struct.unpack_from("<III", data, proto_offset + index * 12)
        arguments = []
        if params:
            count = struct.unpack_from("<I", data, params)[0]
            arguments = struct.unpack_from("<" + "H" * count, data, params + 4)
        protos.append("(" + "".join(types[arg] for arg in arguments) + ")" + types[result])
    method_count, method_offset = struct.unpack_from("<II", data, 88)
    methods = []
    for index in range(method_count):
        owner, proto, name = struct.unpack_from("<HHI", data, method_offset + index * 8)
        methods.append(types[owner] + "->" + strings[name] + protos[proto])
    return methods, strings


def run_i420_method(dex, methods, strings, image):
    """Execute the patched f(Image) instructions with bounds-checked plane stubs.

    This exercises the emitted register operands, method references and branches,
    including the retained validation and return. It is not an ART runtime test.
    """
    start = patcher.I420_OFFSET - 56
    code = struct.unpack_from("<" + "H" * 264, dex, start)
    registers = [None] * 18
    registers[17] = image
    pc = 0
    result = None
    steps = 0

    def invoke(name, args):
        if name == "Ld/m/f/a/d;->a(ZLjava/lang/String;)V":
            if not args[0]:
                raise ValueError(args[1])
        elif name == "Landroid/media/Image;->getFormat()I":
            return args[0].format
        elif name == "Landroid/media/Image;->getWidth()I":
            return args[0].width
        elif name == "Landroid/media/Image;->getHeight()I":
            return args[0].height
        elif name == "Landroid/media/Image;->getPlanes()[Landroid/media/Image$Plane;":
            return args[0].planes
        elif name == "Ld/c/a/v5/a;->c()Ld/c/a/v5/a;":
            return "pool"
        elif name == "Ld/c/a/v5/a;->get(I)[B":
            return bytearray(args[1])
        elif name == "Landroid/media/Image$Plane;->getBuffer()Ljava/nio/ByteBuffer;":
            return args[0].buffer
        elif name == "Landroid/media/Image$Plane;->getRowStride()I":
            return args[0].row_stride
        elif name == "Landroid/media/Image$Plane;->getPixelStride()I":
            return args[0].pixel_stride
        elif name == "Ljava/nio/ByteBuffer;->get(I)B":
            return args[0].data[args[1]]
        else:
            raise AssertionError("Unexpected method in I420 converter: " + name)

    def signed(value, bits):
        return value - (1 << bits) if value & (1 << (bits - 1)) else value

    while steps < 100000:
        steps += 1
        word = code[pc]
        op, a, b = word & 255, (word >> 8) & 15, word >> 12
        dest = word >> 8
        if op == 0x00:  # nop
            pc += 1
        elif op == 0x12:  # const/4
            registers[a] = signed(b, 4)
            pc += 1
        elif op == 0x13:  # const/16
            registers[dest] = signed(code[pc + 1], 16)
            pc += 2
        elif op == 0x1a:  # const-string
            registers[dest] = strings[code[pc + 1]]
            pc += 2
        elif op == 0x01:  # move
            registers[a] = registers[b]
            pc += 1
        elif op in (0x0a, 0x0c):  # move-result / move-result-object
            registers[dest] = result
            pc += 1
        elif op == 0x21:  # array-length
            registers[a] = len(registers[b])
            pc += 1
        elif op in (0x38, 0x33, 0x35):  # if-eqz / if-ne / if-ge
            if op == 0x38:
                condition = not registers[dest]
            elif op == 0x33:
                condition = registers[a] != registers[b]
            else:
                condition = registers[a] >= registers[b]
            pc += signed(code[pc + 1], 16) if condition else 2
        elif op == 0x28:  # goto
            pc += signed(dest, 8)
        elif op in (0x46, 0x4f):  # aget-object / aput-byte
            array = registers[code[pc + 1] & 255]
            index = registers[code[pc + 1] >> 8]
            if index < 0 or index >= len(array):
                raise AssertionError("Array index outside converted image")
            if op == 0x46:
                registers[dest] = array[index]
            else:
                array[index] = registers[dest] & 255
            pc += 2
        elif op in (0x92, 0xb0, 0xda, 0xdb, 0xe1, 0xd8):
            if op == 0xb0:  # add-int/2addr
                registers[a] += registers[b]
                pc += 1
                continue
            operand = code[pc + 1]
            left = registers[operand & 255]
            right = (registers[operand >> 8] if op == 0x92
                     else signed(operand >> 8, 8))
            if op in (0x92, 0xda):  # mul-int / mul-int/lit8
                registers[dest] = left * right
            elif op == 0xdb:  # div-int/lit8
                registers[dest] = left // right
            elif op == 0xe1:  # shr-int/lit8
                registers[dest] = left >> right
            else:  # add-int/lit8
                registers[dest] = left + right
            pc += 2
        elif op in (0x6e, 0x71, 0x74):  # invoke-virtual/static/virtual-range
            if op == 0x74:
                args = list(range(code[pc + 2], code[pc + 2] + dest))
            else:
                packed = code[pc + 2]
                args = [(packed >> (index * 4)) & 15 for index in range(4)] + [a]
                args = args[:b]
            result = invoke(methods[code[pc + 1]], [registers[arg] for arg in args])
            pc += 3
        elif op == 0x11:  # return-object
            return bytes(registers[dest])
        else:
            raise AssertionError("Unsupported I420 instruction: " + hex(op))
    raise AssertionError("I420 converter did not terminate")


class ReprocessorPatchTest(unittest.TestCase):
    def test_only_audited_code_blocks_and_dex_integrity_fields_change(self):
        with zipfile.ZipFile(SOURCE_APK) as archive:
            original = archive.read(patcher.DEX_MEMBER)
        patched = patcher.patch_dex(original)
        self.assertEqual(len(original), len(patched))
        ranges = [
            (8, 32),
            (patcher.CHOICE_OFFSET + 1, patcher.CHOICE_OFFSET + 2),
            (patcher.YUV_OFFSET, patcher.YUV_OFFSET + patcher.YUV_SIZE),
            (patcher.JPEG_RECT_OFFSET, patcher.JPEG_RECT_OFFSET + patcher.JPEG_RECT_SIZE),
            (patcher.I420_OFFSET, patcher.I420_OFFSET + patcher.I420_SIZE),
            (patcher.WATERMARK_OFFSET, patcher.WATERMARK_OFFSET + patcher.WATERMARK_SIZE),
        ]
        previous_end = 0
        for start, end in ranges:
            self.assertEqual(patched[previous_end:start], original[previous_end:start],
                             "Unexpected change before " + hex(start))
            self.assertNotEqual(patched[start:end], original[start:end])
            previous_end = end
        self.assertEqual(patched[previous_end:], original[previous_end:])
        self.assertEqual(original[patcher.CHOICE_OFFSET:patcher.CHOICE_OFFSET + 2],
                         bytes.fromhex("12 02"))
        self.assertEqual(patched[patcher.CHOICE_OFFSET:patcher.CHOICE_OFFSET + 2],
                         bytes.fromhex("12 22"))
        self.assertEqual(patched[12:32], hashlib.sha1(patched[32:]).digest())
        self.assertEqual(struct.unpack_from("<I", patched, 8)[0],
                         zlib.adler32(patched[12:]) & 0xFFFFFFFF)

    def test_capture_choice_only_changes_audited_code_and_integrity_fields(self):
        with zipfile.ZipFile(SOURCE_APK) as archive:
            original = archive.read(patcher.CAPTURE_DEX_MEMBER)
        patched = patcher.patch_capture_dex(original)
        start, end = patcher.CAPTURE_OFFSET, patcher.CAPTURE_OFFSET + patcher.CAPTURE_SIZE
        self.assertEqual(len(original), len(patched))
        self.assertEqual(patched[:8], original[:8])
        self.assertEqual(patched[32:start], original[32:start])
        self.assertEqual(patched[end:], original[end:])
        self.assertEqual(original[start:end], bytes.fromhex("60 01 5f 86"))
        self.assertEqual(patched[start:end], bytes.fromhex("12 21 00 00"))
        self.assertEqual(patched[12:32], hashlib.sha1(patched[32:]).digest())
        self.assertEqual(struct.unpack_from("<I", patched, 8)[0],
                         zlib.adler32(patched[12:]) & 0xFFFFFFFF)

    def test_i420_colors_for_planar_and_interleaved_padded_planes(self):
        with zipfile.ZipFile(SOURCE_APK) as archive:
            original = archive.read(patcher.DEX_MEMBER)
        methods, strings = dex_method_names(original)
        dex = patcher.patch_dex(original)
        y = bytes(range(16, 48))
        u = bytes(range(64, 72))
        v = bytes(range(192, 200))

        def plane(values, width, height, pixel_stride, padding):
            row_stride = width * pixel_stride + padding
            # Omit padding after the last pixel: valid Android plane limits need
            # not include the last row's padding or a trailing interleaved byte.
            data = bytearray([0xee] * ((height - 1) * row_stride
                                     + (width - 1) * pixel_stride + 1))
            for row in range(height):
                for column in range(width):
                    data[row * row_stride + column * pixel_stride] = values[row * width + column]
            return SimpleNamespace(buffer=SimpleNamespace(data=data, position=3),
                                   row_stride=row_stride, pixel_stride=pixel_stride)

        for pixel_stride, padding in ((1, 0), (1, 3), (2, 0), (2, 5)):
            with self.subTest(pixel_stride=pixel_stride, padding=padding):
                image = SimpleNamespace(
                    width=8, height=4, format=35, crop=(2, 0, 6, 4),
                    planes=[plane(y, 8, 4, 1, padding),
                            plane(u, 4, 2, pixel_stride, padding),
                            plane(v, 4, 2, pixel_stride, padding)])
                self.assertEqual(run_i420_method(dex, methods, strings, image), y + u + v)
                self.assertEqual([p.buffer.position for p in image.planes], [3, 3, 3])

        # Shared NV21 storage: plane 1 starts at U, plane 2 starts at V.
        chroma = bytearray(byte for pair in zip(v, u) for byte in pair)
        image.planes[1] = SimpleNamespace(
            buffer=SimpleNamespace(data=memoryview(chroma)[1:], position=1),
            row_stride=8, pixel_stride=2)
        image.planes[2] = SimpleNamespace(
            buffer=SimpleNamespace(data=memoryview(chroma)[:-1], position=2),
            row_stride=8, pixel_stride=2)
        self.assertEqual(run_i420_method(dex, methods, strings, image), y + u + v)
        self.assertEqual([p.buffer.position for p in image.planes], [3, 1, 2])

    def test_i420_keeps_null_and_format_validation(self):
        with zipfile.ZipFile(SOURCE_APK) as archive:
            original = archive.read(patcher.DEX_MEMBER)
        methods, strings = dex_method_names(original)
        dex = patcher.patch_dex(original)
        with self.assertRaisesRegex(ValueError, "image can not be null"):
            run_i420_method(dex, methods, strings, None)
        with self.assertRaisesRegex(ValueError, "image format must be YUV_420_888"):
            run_i420_method(dex, methods, strings, SimpleNamespace(format=17))

    def test_unknown_dex_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Unexpected classes4.dex SHA-256"):
            patcher.patch_dex(b"unreviewed DEX")
        with self.assertRaisesRegex(ValueError, "Unexpected classes.dex SHA-256"):
            patcher.patch_capture_dex(b"unreviewed DEX")

    def test_unknown_apk_is_rejected_before_creating_output(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "unknown.apk"
            output = Path(directory) / "patched.apk"
            source.write_bytes(b"unreviewed APK")
            with self.assertRaisesRegex(ValueError, "Unexpected MiuiCamera APK SHA-256"):
                patcher.patch_apk(source, output)
            self.assertFalse(output.exists())

    def test_source_cannot_be_overwritten(self):
        with self.assertRaisesRegex(ValueError, "Input and output APK paths must differ"):
            patcher.patch_apk(SOURCE_APK, SOURCE_APK)

    def test_apk_round_trip_preserves_other_payloads(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "MiuiCamera.apk"
            patcher.patch_apk(SOURCE_APK, output)
            with zipfile.ZipFile(SOURCE_APK) as original, zipfile.ZipFile(output) as patched:
                self.assertEqual(original.namelist(), patched.namelist())
                self.assertEqual(original.comment, patched.comment)
                self.assertIsNone(patched.testzip())
                for entry in original.infolist():
                    if entry.filename in patcher.DEX_PATCHERS:
                        self.assertEqual(patched.read(entry.filename),
                                         patcher.DEX_PATCHERS[entry.filename](original.read(entry)))
                    else:
                        self.assertEqual(patched.read(entry.filename), original.read(entry),
                                         entry.filename)
            self.assertEqual(patcher.sha256_file(SOURCE_APK), patcher.APK_SHA256)


if __name__ == "__main__":
    unittest.main()
