# Parallel processing: native dependency investigation

Investigated on 2026-12-12 for the Leica Universal 5.0 Beta 8.3 APK in this tree.

## Findings

The supplied ARM64 `libcamera_algoup_jni.xiaomi.so` calls
`android_load_sphal_library("/vendor/lib64/libmialgoengine.so", RTLD_NOW)` and
resolves `MI_open_lib`. The engine is absent from this product's vendor sources.
This is a concrete missing dependency; device logs are still needed to establish
the complete cause of a particular capture failure.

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

The current product's sources contain only the ARM32 `libVDClearShot.so`; the
ARM64 ClearShot libraries and that parameter XML are absent. A donor copy found
outside the product tree does not fulfill the application's runtime load.

The relevant stock lavender HDR, refocus, beauty and ClearShot libraries are
ARM32 under `/vendor/lib`. Copying or symlinking them into `/vendor/lib64` cannot
satisfy an ARM64 process. The ARM64 `libmibokeh_gallery.so` shares some factory
symbols with `libmibokeh_855.so`, but its object layout, virtual methods and data
format have not been validated as an engine replacement. Matching those exported
factory names alone does not establish interchangeability.

## Remaining integration requirements

Locating these files does not establish working parallel capture. In particular:

- `RTLD_NOW` loads the engine's dependencies before a processing mode is selected.
  Turning off portrait or distortion correction does not remove their ELF
  dependencies.
- The supplied JNI's SP-HAL namespace must be able to load the vendor libraries
  and their Android dependencies with SELinux enforcing. `libOpenCL.so` and
  `libcdsprpc.so` already have ARM64 sources in the common/lavender vendor trees;
  their symbols and actual linker visibility still need validation in a build.
- The port's `sepolicy/vendor/file_contexts` labels `libmibokeh_660.so`, but has
  no corresponding entry for the donor's `libmibokeh_855.so`. Integrating that
  donor requires checking its file label along with the rest of the dependency
  set; the existing 660 entry does not match the 855 filename.
- The Raphael bokeh binary explicitly reads
  `/vendor/etc/camera/mibokeh_855_opencl.bin` and
  `/vendor/etc/camera/mibokeh_855_parameter.bin`. These are SD855 donor assets;
  SD660 GPU and sensor compatibility is unverified. The SuperSensor libraries
  also involve DSP processing, although the wrapper contains a CPU fallback.
- The donor's [ClearShot parameter file](https://github.com/ArrowOS-Devices/android_vendor_xiaomi_raphael/blob/3fc6b089bb7c75aee10afc58107d6bddc18a88d3/proprietary/vendor/etc/camera/visidon_clearshot_params_algoup.xml)
  needs a checked lavender profile. Merely finding a parameter file is not proof
  that it describes lavender's sensors.
- The camera HAL must supply the expected YUV buffers, strides, operation modes
  and Xiaomi result metadata, and the engine must return and release frames
  correctly. Only an on-device capture test can establish that complete path.

The donor candidates are not installed by this tree. Parallel processing and
MiVi2 defaults remain disabled pending a validated integration. The separate
SNPE runtime and calibration mpbase fixes in [BLOB_AUDIT.md](BLOB_AUDIT.md) use
the port's existing APK/library payloads; they do not install this engine.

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

Validation so far consists of ELF architecture, hashes, dependencies, exported
loader symbols, inspection of the frame offsets above, APK code inspection and
overlay resource compilation. A static cross-check resolved 200 algorithm symbol
names in the inspected Arcsoft, Altek, bokeh and Almalence families within the
donor set. Platform imports, symbol versions, C++ object layouts and actual linker
namespace resolution are outside that cross-check.

No device was connected through ADB during this investigation. A full ROM build
and physical-device processing tests are still required before declaring parallel
processing supported.
