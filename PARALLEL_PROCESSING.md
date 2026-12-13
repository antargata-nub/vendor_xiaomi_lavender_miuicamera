# Parallel processing: native integration and device validation

Investigated on 2026-12-12/13 for the Leica Universal 5.0 Beta 8.3 APK in this tree.

## Report from device testing

The user reports successful parallel captures with intermittent closes after
taking a photo, including captures whose output was saved. The subsequently
supplied `lavender-camera-log.txt` was recorded while taking photos with parallel
processing enabled. It contains nine identical Java crashes in
`com.android.camera` / `JpegEncoderThread`, from device time 01:30:29.514 to
01:57:27.787 on 12-13:

```text
ReprocessorFactory: reprocessorType = VIRTUAL_CAMERA
CAM_Camera2CompatAdapterRole: All available camera ids: [0, 1]
VirtualCameraReprocessor: setVTCameraIds: backId=-1 frontId=-1
VirtualCameraReprocessor: openVTCamera: -1
java.lang.IllegalArgumentException: getCameraCharacteristics:786:
Unable to retrieve camera characteristics for unknown device -1:
No such file or directory (-2)
```

For the 01:53:53 crash, the postprocessor has already received processed YUV and
started JPEG reprocessing before `VirtualCameraReprocessor.openVTCamera` fails.
The reported exception identifies a JPEG encoder selection failure. Other modes,
native algorithms and stable repeated capture still need device validation; no
phone is connected to this host through ADB.

### JPEG reprocessor fix

This APK's `ReprocessorFactory.init(Context)` does not read the resource named
`integer/preferred_image_reprocessor_type`. It selects `ReprocessorType.values()[0]`
with a literal constant. That enum entry is `VIRTUAL_CAMERA`; index `2` is
`SOFTWARE_CODEC`. An overlay for the integer would therefore have no effect.

`tools/patch_miuicamera_reprocessor.py` changes that constant from `0` to `2` in
`classes4.dex`. The software reprocessor already included in the APK queues the
processed YUV and compresses it using `YuvImage.compressToJpeg`, then invokes the
existing JPEG result callback. It does not open another camera. The native
parallel engine and the main parallel switch still operate as before this fix.
Software JPEG compression can increase capture latency and CPU/memory use.

The Soong genrule `lavender_leica_camera_apk` applies the patch before the existing
`MiuiCamera` app import signs it with the ROM platform certificate. The script
requires the pinned source APK and DEX SHA-256, checks the instruction context
and original block hashes, and recomputes the DEX SHA-1 and Adler-32 fields.
In addition to the factory constant, the follow-ups below replace four instruction
blocks in `classes4.dex` and one capture-selection block in `classes.dex`,
NOP-padding them to retain both DEX layouts. All other ZIP
member contents are preserved. The checked-in APK and
`camera-blob-provenance.sha256` continue to identify the original payload.

Run the host regression checks from the port root with:

```bash
python3 tools/test_patch_miuicamera_reprocessor.py
```

For the initial factory-only patch, all five host tests passed. That `MiuiCamera`
module build completed with
exit code `0` in 338.1 seconds (187 steps). The installed output's factory was
disassembled and differs only by `const/4 v2, 0x0` becoming `const/4 v2, 0x2`.
Its patched DEX SHA-256 is
`ba89b1c0fe5368862aa1f7612d3eb35e98af4f6f7fe63fca1a85bcdef16f87e1`.
All 11,680 other source member contents match, ZIP CRC checks pass, and
`apksigner verify` accepts the final v3 signature. The installed APK is at
`out/target/product/lavender/system/priv-app/MiuiCamera/MiuiCamera.apk` relative
to the Android root. Local reports are
`/tmp/opencode/lavender-reprocessor-build-check.json`, its companion `.log`,
and `/tmp/opencode/lavender-reprocessor-output-check.json`. This builds the APK;
the complete ROM still needs packaging/flashing for the next device test.

After building and flashing, reopen the camera and verify startup logs contain
`ReprocessorFactory: reprocessorType = SOFTWARE_CODEC`. Enable the main parallel
switch, start with rear Photo at normal resolution and HDR/AI/beauty off, and
check `SoftwareCodecReprocessor` JPEG completion plus saved, readable photos.
Repeat captures, rotation, 1x/2x and reopening. Then retest the settings that
triggered the supplied crash, including filters/watermarks when applicable.
The later device log below shows that startup selection alone is insufficient:
`LocalParallelService` independently chooses the capture encoder. Both choices
are now patched. An installed app update can also override the system APK;
check its path with `adb shell pm path com.android.camera` when diagnosing a build.

### YUV colors and normal watermark follow-up

After the factory fix, the initial user report was that parallel Photo with the
Leica watermark saves successfully, colors are incorrect even without a watermark,
and the normal watermark still closes the app. The corrected device results below
supersede that initial color report. At this investigation stage, the available
device log predated these symptoms.

`SoftwareCodecReprocessor.doCompress()` bulk-copies the Y buffer and plane 2,
then presents them to `YuvImage` as NV21. This assumes interleaved VU and ignores
pixel stride. `Util.a(Image, Rect, boolean, int, byte[])`, used to save the region
under the normal watermark, also bulk-copies plane capacities from their current
positions and relies on a vendor chroma-order flag. These assumptions can produce
invalid color bytes or buffer-read failures with other valid YUV plane layouts.

The patch routes both readers through the APK's existing `ImageUtil.h(Image)`
converter. It reads the Y, U and V planes with their row/pixel strides and emits
tightly packed NV21 for `Image.getCropRect()`. The JPEG encoder uses that crop's
dimensions and default packed strides. Watermark extraction uses packed row width
and a local Rect translated by the image crop's origin, preserving the caller's
Rect. The existing JPEG callback and watermark JPEG compressor are retained.

The updated five host tests pass. The `MiuiCamera` module build completed with
exit code `0` in 221.5 seconds (189 steps). The installed APK's `classes4.dex`
matches the patcher output, with SHA-256
`fc989d6138c110b06cb2ca4c42dc84301accf3a688c5a516c7e9e99d8464d3f5`.
Disassembly/reassembly of the affected classes, ZIP CRC checks, all 11,680 other
source members and the final v3 signature pass verification. Reports are
`/tmp/opencode/lavender-yuv-build-check.json`, its companion `.log`, and
`/tmp/opencode/lavender-yuv-output-check.json`.

A comparative ART verifier run processed the affected classes without new hard
errors. Whole-APK verification exits `1` on both source and patched APKs because
of the same three existing `getFrontMaxFPS()` errors in the Mona, Pissaro and
Psyche profiles in `classes7.dex`; this is not a full ART verification pass.
The logs are `/tmp/opencode/lavender-yuv-source-art.log` and
`/tmp/opencode/lavender-yuv-patched-art.log`.

Build and bytecode checks cannot establish the device's actual output colors or
the cause of the reported normal-watermark close. After rebuilding and flashing,
compare the same scene with parallel enabled and (1) no watermark, (2) Leica
watermark and (3) normal watermark. Test repeated captures and rotation. If the
normal watermark still closes the app, collect a fresh log immediately afterward
using one of the methods below.

### Device results after commit 7eab12e

The user confirms testing a rebuilt/flashed ROM containing `7eab12e` and clarifies
the results as follows. This supersedes the earlier report that colors were also
incorrect without a watermark:

| Parallel processing | Watermark | Saved image colors | App behavior |
| --- | --- | --- | --- |
| On | Leica | Incorrect | No force close reported |
| On | Normal | Normal | Force closes |
| On | Off | Normal | Force closes |
| Off | Any of these settings | Normal | Normal |

The Leica route in `PostProcessor` uses `ImageUtil.f(Image)` and passes its bytes
to `CvWatermarkUtil` as I420. It bypasses the software JPEG encoder and the NV21
converter changed by `7eab12e`. `ImageUtil.f` selects U/V plane order using a Xiaomi
camera capability; a missing capability selects the opposite order from Android's
standard Y/U/V planes. This is a candidate for the remaining Leica color issue;
comparison photos have not been supplied to confirm it on the device.

### Capture encoder override confirmed by the newer log

`/home/ganendra4u/downloads/parallel-watermark-off.txt` covers the rebuilt/flashed
`7eab12e` ROM with parallel enabled and watermark off. In the same process,
PID 10035, it records:

```text
12-13 06:35:03.788 ReprocessorFactory: reprocessorType = SOFTWARE_CODEC
12-13 06:35:03.813 ReprocessorFactory: getReprocessor: type = VIRTUAL_CAMERA
12-13 06:35:12.589 ReprocessorFactory: getReprocessor: type = VIRTUAL_CAMERA
12-13 06:35:12.592 VirtualCameraReprocessor: openVTCamera: -1
12-13 06:35:12.595 AndroidRuntime: FATAL EXCEPTION: JpegEncoderThread
java.lang.IllegalArgumentException: getCameraCharacteristics:786:
Unable to retrieve camera characteristics for unknown device -1:
No such file or directory (-2)
```

The patched startup constant is therefore present. `LocalParallelService.l()` in
`classes.dex` selects the encoder independently: it caches `DataItemFeature.A9()`
(the `d7` configuration) and passes `ReprocessorType.values()[cachedChoice]` to
`getReprocessor`. This overrides the software default during setup and submit.
The follow-up replaces the index read at `0x76ec4e` with `const/4 v1, 2` and a
NOP, so every call through this service returns the software encoder. The
`classes.dex` source hash and the original instruction hash are required before
patching, and that DEX's integrity fields are recomputed independently.

This log establishes the watermark-off crash. The normal watermark uses the
same encoder selection, but its reported close still needs retesting to determine
whether an additional exception remains.

### Leica I420 color follow-up

The follow-up also replaces the conversion body of `ImageUtil.f(Image)` in
`classes4.dex`. It retains the existing null/`YUV_420_888` checks and return,
reads plane 0 as Y, plane 1 as U and plane 2 as V, and packs them consecutively
as I420. Each plane uses its own row/pixel strides. Absolute indexed reads
avoid bulk-copy assumptions about buffer capacity or position and do not consume
the caller's plane positions. The Xiaomi capability lookup is removed from this
conversion path.

This converter retains `Image.getWidth()`/`getHeight()` rather than returning
only `Image.getCropRect()`: `CvWatermarkUtil` interprets the buffer using the
task's full YUV dimensions and performs its own I420 crop, including square
photos. It allocates only the final I420 buffer through the existing byte-array
pool. There is no intermediate NV21 frame. Per-sample reads can affect capture
latency; device timing remains to be measured.

All eight host tests pass. The added behavioral checks execute the emitted DEX
instructions with synthetic planes, resolve invoke operands against the source
DEX method table, and compare the complete output against distinct Y/U/V values.
Cases cover planar and interleaved chroma, row padding, truncated final-row
padding, shared NV21 storage, nonzero buffer positions and a crop smaller than
the full frame. Null/format rejection, both DEX checksums, audited change bounds,
ZIP integrity, preservation of other members and source protection also pass.
The host instruction runner is not an Android runtime or a physical color test.

Disassembly/reassembly succeeds for all five affected classes. Comparative ART
verification processes those classes with no new hard errors; the same three
pre-existing Mona/Pissaro/Psyche errors keep whole-APK verification at exit `1`.
The local report is `/tmp/opencode/lavender-i420-bytecode-check.json`.

The `MiuiCamera` module build completed with exit `0` in 275.6 seconds (186
scheduled steps). The installed APK contains the exact tested output for both
DEX members:

| DEX member | Patched SHA-256 |
| --- | --- |
| `classes.dex` | `ad6c341d025a9e653622b7f05b51939ccfcfca0222f61c2f55d2b2dcedf2be32` |
| `classes4.dex` | `9e8c68fa83f3e59bca25cdf9adac0865642f79d2312841e09351d41b16a4e175` |

ZIP CRC checks, all 11,679 other source member contents and the platform v3
signature pass verification. The output is
`out/target/product/lavender/system/priv-app/MiuiCamera/MiuiCamera.apk` relative
to the Android root. Build/output reports are
`/tmp/opencode/lavender-i420-build-check.json`, its companion `.log`, and
`/tmp/opencode/lavender-i420-output-check.json`. This module build does not
package a new flashable ROM.

After building/flashing the follow-up, compare the same scene with parallel on
and (1) Leica watermark, (2) normal watermark and (3) watermark off. Include a
parallel-off photo as the color reference. Repeat captures, rotation and app
reopening, and check both startup and capture logs for software selection.
There is no connected ADB device on this host; the resulting photo colors and
runtime stability remain unverified.

### Collect directly on the phone when working from a remote server

The development server cannot use USB ADB to a phone connected to another
computer. Collect a report on the phone, then transfer the resulting file to the
server for analysis. No connection between server ADB and the phone is required.

1. Enable Developer options if needed (tap Build number seven times under About
   phone).
2. Reproduce the Leica crash and note the time and camera mode. Avoid rebooting
   before collecting the report.
3. Open Settings > System > Developer options > Take bug report (the name may be
   translated as "Ambil laporan bug").
4. Wait for the completion notification and use its share action to save or
   transfer the bug report ZIP. Upload it to the development server and provide
   its path, together with the crash time and settings used.

This uses Android's built-in reporting and does not require root or a ROM rebuild.
The report contains buffered logs and system diagnostics; collect it promptly so
the relevant messages are still available.

### Collect through a computer connected to the phone

The following commands run on a computer with ADB access to the phone. They are
not commands to run on a remote development server without that access. Copy the
collector there if necessary. Record from before opening Leica, then press Ctrl+C
immediately after the crash:

```bash
bash tools/collect_camera_diagnostics.sh --record /tmp/lavender-camera-crash
```

Keep the phone connected and let the script finish collecting its reports.
It saves the live stream, crash buffer, package exit history, system-app Java and
native DropBox reports, memory state and normal camera diagnostics. The output
directory must be new. It does not clear logs, force-stop the app, change
preferences or request root. Some DropBox data may be unavailable on the flashed
build; that failure is recorded while the other commands continue.

The most useful files are `logcat-live.txt`, `logcat-crash.txt` and
`camera-exit-info.txt`. Include the failing mode/resolution, HDR/AI/beauty/filter
and watermark settings, whether captures were rapid or spaced, and whether the
JPEG was saved. For a comparison, use rear Photo at normal resolution with only
the main parallel switch enabled and those extra features off. This comparison
is diagnostic, not a confirmed workaround.

## Current integration

The port now installs the Raphael engine and 20 companion ARM64 libraries from
the source below. `parallel-processing.mk` defines lavender-only vendor prebuilt
modules with ELF checks enabled. Make is used because `libgrallocutils` is built
by the SDM660 display Make rules. The checks use the existing common-tree ARM64
OpenCL/CDSP blobs and the target vendor/VNDK libraries. `config.mk` selects the
modules, and the installed filenames match the JNI's absolute vendor paths.

The two `mibokeh_855_*.bin` files are installed under `/vendor/etc/camera`, and
`libmibokeh_855.so` now has the `same_process_hal_file` label required for app
loading. The rest of the imported libraries already match the port's filename
rules. The common/platform policy labels OpenCL, CDSP RPC, gralloc and its DSP
interface libraries for SP-HAL access.

The donor `libc++_shared.so` is not imported: the existing APK-derived runtime
exports the beautyshot C++ imports, and the build checks it as the dependency.
Verify/import the pinned payload from the port root with:

```bash
python3 tools/import_parallel_blobs.py
```

Existing files are verified and differing content is rejected. Missing files are
downloaded from the pinned revision and checked before writing. Five libraries
receive only the symbol-version metadata fixes described below. The original
22-file investigation manifest remains `parallel-processing-donor.sha256`; 21 of
those libraries are imported. The two new assets are recorded separately in
`parallel-processing-assets.sha256`, the five modified file hashes are in
`parallel-processing-fixups.sha256`, and the reused runtime is recorded in
`camera-blob-provenance.sha256`.

### Android 13 symbol-version compatibility

The first strict build identified legacy symbol requirements that the current
providers export without versions:

| Libraries | Imports | Donor version |
| --- | --- | --- |
| `libalhLDC.so`, `libalAILDC.so` | `AHardwareBuffer_allocate`, `describe`, `lock`, `release`, `unlock` | `LIBNATIVEWINDOW` |
| `libarcsoft_dualcam_refocus_front.so`, `_rear_t.so`, `_rear_w.so` | `remote_handle_close`, `invoke`, `open` | `SDSPRPC` |

`libnativewindow`'s vendor LLNDK stub exports the AHardwareBuffer names without
versions (the system implementation has `LIBNATIVEWINDOW`). The common CDSP
library exports the three RPC names as unversioned globals. Android's linker
supports those unversioned providers, but the strict prebuilt checker requires
matching versions. The importer sets only these 19 imported `.gnu.version`
entries to `VER_NDX_GLOBAL`. It does not move ELF segments or change `.text`,
relocations, SONAME, DT_NEEDED or symbol names. The original source hashes and
the five resulting hashes remain recorded separately, and ELF checks stay enabled.

The main parallel switch remains off by default while the user tests this
integration. Enable it manually for rear Photo after flashing a full build.
Front/portrait/night/ultra parallel and MiVi2 remain off. These changes supply
the missing loader inputs; successful frame processing still requires a device
test. `leica_parallel_probe` tests the SP-HAL engine and single-camera ClearShot
load plus required exported entry points without calling the frame-processing API.

## Build validation

The module build completed with exit code `0` in 296.4 seconds (458 scheduled
steps). It covered all 21 imported libraries, the reused runtime and SNPE,
overlay, probe, both bokeh assets and `selinux_policy`. Strict ELF checks passed,
including the engine's imports against the target SDM660 gralloc implementation.
SELinux neverallow, context, freeze and Treble compatibility checks passed.

The installed output check verified 25 file hashes and followed the vendor
dependency graph through 29 ARM64 libraries, each matching a SP-HAL filename
label. The probe and overlay are installed. Local evidence is recorded in
`/tmp/opencode/lavender-parallel-build-check.json`, its companion `.log`, and
`/tmp/opencode/lavender-parallel-output-check.json`.

This validation builds modules and policy; it does not create a flashable ROM or
exercise the camera. Build the complete lavender ROM using the README command,
flash it, and then run the probe and rear Photo test below.

## Findings

The supplied ARM64 `libcamera_algoup_jni.xiaomi.so` calls
`android_load_sphal_library("/vendor/lib64/libmialgoengine.so", RTLD_NOW)` and
resolves `MI_open_lib`. The engine was absent before this integration, a concrete
missing dependency. The supplied capture log now identifies the subsequent
JPEG-stage failure described above. Engine compatibility across processing modes
still requires device validation.

Two downloadable engines were inspected:

| Candidate | Pinned source | SHA-256 |
| --- | --- | --- |
| Generic mi9_common Leica engine | [Evolution-X import](https://github.com/Evolution-X-Devices/vendor_xiaomi_miuicamera/blob/13a388bef71379acb0a5ff7c437c6072fec835ea/proprietary/vendor/lib64/leica/libmialgoengine.so) | `4ac16bcdc89b9d20f77182296e9b8b963319675a21570a2a758464545f839f1b` |
| Raphael engine with an available algorithm dependency set | [ArrowOS Raphael](https://github.com/ArrowOS-Devices/android_vendor_xiaomi_raphael/blob/3fc6b089bb7c75aee10afc58107d6bddc18a88d3/proprietary/vendor/lib64/libmialgoengine.so) | `f61285fa4cdd5fce4510609668722bcc334e255f33600bce568a7ed2b5268ad4` |

The Raphael engine is byte-identical to [the Raphael engine selected by the
Leica port](https://github.com/Evolution-X-Devices/vendor_xiaomi_miuicamera/commit/2a6e5f8f6fed7c1be9573fe980a119aa67c79c22).
Its companion libraries were downloaded from the same pinned ArrowOS revision.

Both engines are AArch64 ELF shared libraries, use the expected SONAME and export
`MI_open_lib`. Neither exports `MIAGetApiVersion`; the supplied JNI contains the
legacy `processFrameWithSync` v1 fallback. Absence of that optional symbol alone
does not rule out an engine.

Disassembly of the supplied JNI's `FrameDataUtil::getMiaFrame` and the Raphael
engine's `MiaImage(MiaFrame*)` agrees on the inspected frame fields:

| Field | Byte offset |
| --- | ---: |
| Stream index | 0 |
| Frame number | 8 |
| Request ID | 16 |
| Image list | 24 |
| Result metadata | 400 |
| Request metadata | 408 |

This is evidence for a candidate ABI match, not a complete ABI or runtime test.
The published [legacy interface header](https://github.com/VoidUI-Staging/packages_apps_MiuiCameraDaemon/blob/d812aa7190ad153891b36e32f654a454223c3668/jni/v11/include/MiaInterface_V10.h)
and [JNI implementation](https://github.com/VoidUI-Staging/packages_apps_MiuiCameraDaemon/blob/d812aa7190ad153891b36e32f654a454223c3668/jni/v11/com_xiaomi_engine_MiCamAlgoInterfaceJNI.cpp)
are useful references for the loader and callback contract.

## Located algorithm libraries

All 22 files listed in `parallel-processing-donor.sha256` were downloaded and
verified as AArch64 ELF shared libraries. Their common source directory is:

<https://github.com/ArrowOS-Devices/android_vendor_xiaomi_raphael/tree/3fc6b089bb7c75aee10afc58107d6bddc18a88d3/proprietary/vendor/lib64>

The engine has these 16 direct algorithm dependencies, in addition to Android
and graphics libraries:

```text
libarcsoft_high_dynamic_range.so
libarcsoft_low_light_hdr.so
libmpbase.so
libarcsoft_beautyshot.so
libarcsoft_dualcam_refocus.so
libarcsoft_portrait_lighting.so
libarcsoft_portrait_lighting_c.so
libarcsoft_distortion_correction.so
libarcsoft_bodyslim.so
libalhLDC.so
libalAILDC.so
libalCFR.so
libmibokeh_855.so
libHalSuperSensorServer.so
libSuperSensor.so
libSuperSensorCPU.so
```

Following their `DT_NEEDED` entries also requires these four donor files:

```text
libarcsoft_dualcam_refocus_rear_t.so
libarcsoft_dualcam_refocus_rear_w.so
libarcsoft_dualcam_refocus_front.so
libc++_shared.so
```

The 22nd file is `libVDClearShot.so`. It is a candidate for a separate runtime
load by `libcamera_mianode_jni.xiaomi.so`, rather than a direct dependency of the
engine. That JNI also references `libVDDualCameraClearShot.so` and
`/vendor/etc/camera/visidon_clearshot_params_algoup.xml`. The dual-camera library
was not located in this donor. Which node is used must be established per mode.

The base lavender vendor sources contain only ARM32 ClearShot. This port now
installs ARM64 `libVDClearShot.so`. `libVDDualCameraClearShot.so` and a checked
lavender parameter XML remain unavailable; they are not supplied by relabeling
or renaming the single-camera implementation.

The relevant stock lavender HDR, refocus, beauty and ClearShot libraries are
ARM32 under `/vendor/lib`. Copying or symlinking them into `/vendor/lib64` cannot
satisfy an ARM64 process. The ARM64 `libmibokeh_gallery.so` shares some factory
symbols with `libmibokeh_855.so`, but its object layout, virtual methods and data
format have not been validated as an engine replacement. Matching those exported
factory names alone does not establish interchangeability.

## Remaining integration requirements

Installing these files does not establish working parallel capture. In particular:

- `RTLD_NOW` loads the engine's dependencies before a processing mode is selected.
  Turning off portrait or distortion correction does not remove their ELF
  dependencies.
- The supplied JNI's SP-HAL namespace must be able to load the vendor libraries
  and their Android dependencies with SELinux enforcing. `libOpenCL.so` and
  `libcdsprpc.so` already have ARM64 sources in the common/lavender vendor trees;
  their direct imported symbols are checked by the build. Actual namespace
  loading and app access still require the on-device probe and logcat.
- The new `libmibokeh_855.so` label must be present in the flashed vendor policy,
  along with the other SP-HAL labels. Updating only the APK is insufficient.
- The Raphael bokeh binary explicitly reads
  `/vendor/etc/camera/mibokeh_855_opencl.bin` and
  `/vendor/etc/camera/mibokeh_855_parameter.bin`. Both are now installed. These
  are SD855 donor assets; SD660 GPU and sensor compatibility is unverified. The SuperSensor libraries
  also involve DSP processing, although the wrapper contains a CPU fallback.
- The donor's [ClearShot parameter file](https://github.com/ArrowOS-Devices/android_vendor_xiaomi_raphael/blob/3fc6b089bb7c75aee10afc58107d6bddc18a88d3/proprietary/vendor/etc/camera/visidon_clearshot_params_algoup.xml)
  needs a checked lavender profile. Merely finding a parameter file is not proof
  that it describes lavender's sensors. The APK's `ClearShotProcessor` invokes
  MiaNode type `2`; the native factory maps that to single-camera ClearShot,
  whose initialization reads this XML after zeroing its parameter table. This
  path can also be selected by multi-frame Photo, so the initial test uses
  HDR/AI/beauty off. The loader probe does not validate this parameter path.
- The camera HAL must supply the expected YUV buffers, strides, operation modes
  and Xiaomi result metadata, and the engine must return and release frames
  correctly. Only an on-device capture test can establish that complete path.

Parallel processing and MiVi2 defaults remain disabled pending device validation.
The separate SNPE runtime and calibration mpbase fixes in
[BLOB_AUDIT.md](BLOB_AUDIT.md) use the port's existing APK/library payloads.
They are reused alongside the newly installed engine.

## User-supplied HyperOS module

`Blobs_Custom_HyperOS_NM_Module.zip` was inspected on the same date. Its 129 files
contain 97 ARM/AArch64 service binaries but no camera algorithm engine, ClearShot,
EIS library or `MI_open_lib` export. It does not close the missing dependencies
above. The pinned archive checksum, inventory command and native fixes are
recorded in [BLOB_AUDIT.md](BLOB_AUDIT.md).

## Zoom status and device evidence

Zoom 1x/2x does not require this engine. The APK's Universal settings branch
generates `capture:1.0:2.0;supernight:1.0:2.0;video:1.0:2.0` when `pref_uw` is `0`.
Its `lensCount()` then satisfies the multi-button click handler's threshold of
three, while the generated ratios still represent main-camera digital zoom.
The existing overlay enables this branch by default.

Saved `pref_universal_settings` and lens preferences override those resource
defaults. Imported files in `Download/.XiaomiCamera/` are another configuration
input. Verify both when testing an existing installation; use the README's log
collection instructions to capture the actual failure.

The original investigation checked ELF architecture, hashes, dependencies,
exported loader symbols, frame offsets, APK code and overlay resources. Its
static cross-check resolved 200 algorithm symbol names in the inspected Arcsoft,
Altek, bokeh and Almalence families. The module build above now also checks
platform imports and symbol versions. C++ object layouts and actual linker
namespace resolution still require runtime validation.

No device is connected through ADB on this host. The user has reported successful
parallel captures with intermittent crashes as recorded above. Stable repeated
capture and the remaining modes still require device validation.
After flashing, run `adb shell /system/bin/leica_parallel_probe`, then use the
README's rear Photo test and diagnostic collector. A probe failure identifies a
loader/symbol problem; a successful probe does not prove HAL metadata, callback
lifetimes, GPU kernels, DSP execution or app SELinux access.
