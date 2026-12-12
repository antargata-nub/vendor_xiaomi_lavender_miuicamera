#!/usr/bin/env python3
"""Validate the pinned APK patch and preserve every unrelated archive member."""

import hashlib
from pathlib import Path
import struct
import tempfile
import unittest
import zipfile
import zlib

import patch_miuicamera_reprocessor as patcher


SOURCE_APK = (Path(__file__).resolve().parents[1]
              / "proprietary/system/priv-app/MiuiCamera/MiuiCamera.apk")


class ReprocessorPatchTest(unittest.TestCase):
    def test_only_reprocessor_choice_and_dex_integrity_fields_change(self):
        with zipfile.ZipFile(SOURCE_APK) as archive:
            original = archive.read(patcher.DEX_MEMBER)
        patched = patcher.patch_dex(original)
        self.assertEqual(len(original), len(patched))
        self.assertEqual(patched[:8], original[:8])
        self.assertEqual(patched[32:patcher.CHOICE_OFFSET + 1],
                         original[32:patcher.CHOICE_OFFSET + 1])
        self.assertEqual(patched[patcher.CHOICE_OFFSET + 2:],
                         original[patcher.CHOICE_OFFSET + 2:])
        self.assertEqual(original[patcher.CHOICE_OFFSET:patcher.CHOICE_OFFSET + 2],
                         bytes.fromhex("12 02"))
        self.assertEqual(patched[patcher.CHOICE_OFFSET:patcher.CHOICE_OFFSET + 2],
                         bytes.fromhex("12 22"))
        self.assertEqual(patched[12:32], hashlib.sha1(patched[32:]).digest())
        self.assertEqual(struct.unpack_from("<I", patched, 8)[0],
                         zlib.adler32(patched[12:]) & 0xFFFFFFFF)

    def test_unknown_dex_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Unexpected classes4.dex SHA-256"):
            patcher.patch_dex(b"unreviewed DEX")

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
                    if entry.filename == patcher.DEX_MEMBER:
                        self.assertEqual(patched.read(entry.filename),
                                         patcher.patch_dex(original.read(entry)))
                    else:
                        self.assertEqual(patched.read(entry.filename), original.read(entry),
                                         entry.filename)
            self.assertEqual(patcher.sha256_file(SOURCE_APK), patcher.APK_SHA256)


if __name__ == "__main__":
    unittest.main()
