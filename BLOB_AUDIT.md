# Native library audit for lavender

Date: 2026-12-12. Target: ArrowOS 13.1 / Android 13, SDM660 lavender,
Leica Universal 5.0 Beta 8.3. This records source and build findings; capture and
stabilization results still require a connected device.

## Supplied HyperOS archive

Input: `Blobs_Custom_HyperOS_NM_Module.zip`, supplied in the user's downloads.

SHA-256:

```text
9c31b88510e821c16984840b6d0bc1e960553378f98de57ec091772c642a550c
```

| Check | Result |
| --- | --- |
| ZIP CRC | All 129 file entries pass |
| Uncompressed content | 5,514,556 bytes |
| ELF binaries | 97: 42 ARM32 and 55 AArch64 |
| Module ID | `miui_hyperos_vndk33_blobs` |
| Version / author | `1.0` / `SonyRicardo #NM-GANK` |
| Camera algorithm or EIS libraries | None in the archive |
| Exported `MI_open_lib` entry point | No provider in any of the 97 ELF binaries |
| Imported into this camera port | None |

The files implement MIUI payment/FIDO, virtual SIM, displayfeature, touchfeature,
CIT sensor calibration, misys, charging and related services. The archive also
contains service init files, VINTF declarations, vendor framework/overlay APKs and
hostapd configuration. Its `customize.sh` prints module information;
`post-fs-data.sh` adjusts file permissions. Neither script installs or configures
a camera engine. They were inspected without running them.

The ZIP does not supply `libmialgoengine.so`, the Arcsoft capture dependency set,
ARM64 ClearShot, bokeh processing data or EIS implementation. The sensor CIT
service is a factory calibration service, not the missing camera processing
engine. Copying these services cannot complete Leica's parallel capture path.
The `VNDK33` module name is also not evidence that the full set matches lavender's
existing device HALs.

Reproduce the inventory, per-file SHA-256, architecture, SONAME, direct
`DT_NEEDED` dependencies and `MI_open_lib` search with Python 3 and GNU readelf:

```bash
python3 tools/audit_blob_zip.py /path/to/Blobs_Custom_HyperOS_NM_Module.zip > /tmp/hyperos-blob-audit.json
```

The tool reads archive members for CRC verification, uses a temporary filename
for readelf, and does not install files or run module scripts. The original
archive and the generated report are not required build inputs.

## SNPE's missing ARM64 NDK runtime

The port already installs `proprietary/vendor/lib64/libSNPE.so`, whose direct
dependencies are:

```text
libdl.so liblog.so libc++_shared.so libc.so libm.so
```

Lavender's base vendor tree supplies `libc++_shared.so` only under `vendor/lib`
(ARM32). A 64-bit SNPE load in the vendor namespace needs the ARM64 runtime under
`vendor/lib64`; the camera APK's private copy does not supply that namespace.

The new `proprietary/vendor/lib64/libc++_shared.so` is extracted without any binary
modification from the **existing camera APK in this repository**:

```text
APK member: lib/arm64-v8a/libc++_shared.so
Size:       911696 bytes
SHA-256:    f1ce8bc0759504421da60393b8654cce473973615416254e68255306ec913222
APK SHA256: 60966ca19120dd9ac31a24620da143cfbf2dfa2ddbe40565c319ff966ca02748
```

Its direct dependencies are `libc.so` and `libdl.so`. Of SNPE's 132 inspected
C++/exception-runtime imports, 130 are exported by this runtime; the remaining
`__cxa_atexit` and `__cxa_finalize` are supplied by Android's libc. Soong's ELF
checks additionally verify complete direct symbol resolution against the target
libraries during the module build.

`libSNPE_miuicamera` and `libc++_shared_miuicamera` are ARM64 vendor prebuilt
modules with the original SONAME/install names `libSNPE.so` and
`libc++_shared.so`. This replaces the unchecked SNPE `PRODUCT_COPY_FILES` entry.
The existing SP-HAL SELinux filename rules cover both names.

## Calibration's missing ARM64 mpbase lookup

`system/lib64/libarcsoft_single_chart_calibration.so` requires `libmpbase.so` and
imports four functions from it:

```text
MMemAlloc MMemFree MMemCpy MMemSet
```

The base lavender vendor copy is ARM32. This port's existing ARM64
`libgallery_mpbase.so` exports all four functions. Its `.text` content is identical
to the ARM64 `libmpbase.so` in the pinned Raphael donor recorded in
`parallel-processing-donor.sha256`. No donor binary is needed for this fix.

The lavender-only install rule now creates:

```text
/system/lib64/libmpbase.so -> libgallery_mpbase.so
```

This is a second filename for the same Arcsoft memory implementation. It does
not turn gallery bokeh into a capture engine. The stock QCamera libraries continue
to resolve their ARM32 dependency in `/vendor/lib`.

## Parallel processing

The APK also includes optional JNI wrappers whose direct dependencies are absent
from the current product. These are additional limits on advanced modes, not
evidence that normal Photo or Video uses these wrappers:

| APK library | Missing direct libraries |
| --- | --- |
| `libcamera_video_mein_algo_jni.so` | `libxmi_slow_motion_mein.so`, `libmialgo_utils.so` |
| `libmialgo_saliency.so` | `libmialgo_ai_vision.so` |
| `libmiocr_wrapper.so` | `libmiocr.so` |

Their runtime callers and compatible implementations must be established before
claiming interpolated slow motion, saliency processing or OCR support. The supplied
HyperOS ZIP does not contain these libraries either.

The missing engine and its complete mode/HAL contract are still not fulfilled by
this archive or these two native dependency fixes. Parallel processing and MiVi2
defaults remain disabled. See [PARALLEL_PROCESSING.md](PARALLEL_PROCESSING.md) for
the donor investigation and remaining integration requirements.

Verify the relevant source blobs from this repository root:

```bash
sha256sum -c camera-blob-provenance.sha256
git lfs fsck
```
