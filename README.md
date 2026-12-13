# Leica Universal 5.0 Beta 8.3 for Redmi Note 7 (lavender)

Adaptation of [hirokixd's ginkgo port](https://codeberg.org/hirokixd/vendor_xiaomi_miuicamera/src/commit/ccfa7f8c1f30836d850d44855c3fd46bdb642094)
for ArrowOS 13 / Android 13 on lavender. The APK is Leica Universal 5.0 Beta 8.3
by ItzDFPlayer. This repository supplies the application, ARM64 JNI libraries,
resources and SELinux policy. The camera HAL, sensor blobs, chromatix and firmware
come from the lavender device/vendor trees.

## Integration

Place this repository at `vendor/xiaomi/lavender/miuicamera`. It is a separate Git
repository from `vendor/xiaomi/lavender`; both it and the device tree changes must
be published/synced to reproduce the port. APKs and shared libraries use Git LFS.
After cloning, run:

```bash
git -C vendor/xiaomi/lavender/miuicamera lfs pull
git -C vendor/xiaomi/lavender/miuicamera lfs fsck
```

Only `device/xiaomi/lavender/device.mk` inherits `config.mk`, after setting
`PRODUCT_DEVICE := lavender`. Only `device/xiaomi/lavender/BoardConfig.mk` includes
this repository's `BoardConfig.mk`. The Make symlink rules also check
`TARGET_DEVICE := lavender`. The device tree's `Android.mk` explicitly includes
the port's `Android.mk`, because Make's directory scan stops at the parent
`vendor/xiaomi/lavender/Android.mk`. Do not inherit these files from
`sdm660-common` or place the repository at the common tree's optional `vendor/xiaomi/MiuiCamera`
path. Other products do not export this Soong namespace or install its modules.

The device tree enables the port by default. Set
`WITH_LAVENDER_LEICA_CAMERA=false` for a build using the original Aperture camera:

```bash
WITH_LAVENDER_LEICA_CAMERA=false m bacon
```

Use a separate output directory when checking this port while another product is
building. Build the complete lavender ROM for on-device tests; installing only the
APK omits required libraries, permissions, properties and policy.

On a shared build host, choose parallelism using the account's CPU and memory
limits. The host may expose more CPUs to Soong than the account is allowed to use.
On the current ServerHive account, the limits are about 16.8 CPUs and 48 GiB RAM,
while plain `m bacon` selects 98 local jobs. From the source root after lunch,
use the following local build command on this host:

```bash
USE_RBE=false taskset -c 0-15 build/soong/soong_ui.bash --make-mode -j12 bacon
```

CPU affinity also limits Blueprint's analysis threads; `-j12` alone controls
Ninja jobs. Keep `USE_RBE` consistent between validation and the ROM build to
avoid regenerating the graph when compiler wrappers change. Replace `bacon` with
`nothing` to check Soong/Kati without compiling the ROM. Adjust the CPU list on
other hosts to match their allowed CPUs. A `Terminated` message without a source
diagnostic indicates the process received a termination signal; it does not by
itself establish an out-of-memory kill. Wait for any build using the same `out`
directory to finish before starting another one.

## Lavender adaptations

- Removed the `vendor/xiaomi/ginkgo` namespace dependency.
- Added `lavender.xml` and `MiuiCameraOverlayLavender`.
- Enabled Universal settings by default so the port uses the configured sensor
  defaults and handles the 1x/2x zoom buttons. The APK's built-in Lavender profile
  uses a two-ratio configuration that its multi-button click handler skips.
- Disabled forced ultrawide, macro, telephoto, SAT, parallel processing and 60 fps
  defaults. Rear video defaults to 1080p30 with EIS enabled; front EIS, 4K EIS and
  60 fps EIS are disabled by default. The HAL still checks sensor support.
- Matched the legacy Qualcomm DSP SELinux types used by the lavender tree.
- Enabled ArrowOS's lavender-only MIUI camera service mode, which updates the
  camera property used by the legacy QTI camera path while `com.android.camera`
  is open.
- Put the camera privileged package allowlist in vendor properties and removed
  the inherited system assignment for this product only, avoiding duplicate
  property assignments. Existing GCam auxiliary access is retained.
- Installed watermark fonts directly in `/vendor/camera/fonts`.
- Scoped MiuiExtraPhoto native library symlinks to lavender and the enable flag.
- Explicitly included the nested Make install rules from the device tree and
  made the MiuiExtraPhoto symlinks depend on their installed library targets.
- Retained the upstream jemalloc configuration for lavender's 64-bit JNI code.
- Completed SNPE's ARM64 vendor C++ dependency using the runtime already included
  in the camera APK, and enabled Soong ELF checks for both libraries.
- Supplied the ARM64 calibration library's `libmpbase.so` lookup through the
  port's existing `libgallery_mpbase.so` implementation.
- Installed the legacy ARM64 parallel engine, its algorithm dependency set and
  bokeh data from the pinned Raphael donor, with ELF checks and SP-HAL labels.
  Parallel capture remains an opt-in device test until verified on lavender.

Google Photos is the default thumbnail viewer, following the upstream port.
Install Google Photos to use that integration. The camera settings can select a
different viewer if available.

## EIS on lavender

The device tree must include the matching changes in
`device/xiaomi/lavender/properties/vendor.prop` and
`camera/QCamera2/HAL3/QCamera3HWI.cpp`. HAL3 checks both
`persist.vendor.camera.eis.enable` and `persist.vendor.camera.is_type`; enabling
the first property alone leaves EIS off when the second defaults to `0`.
Lavender now selects EIS 2.0 (`is_type=4`, `is_type_preview=4`). The capability
flag is also initialized and reset before scanning the sensor's supported modes.

The RRO enables `pref_eis_default` (Universal EIS support) and
`pref_camera_movie_solid_default` (the normal stabilization preference).
`support_camera_movie_solid` in the device feature XML agrees with these defaults.
The supplied APK's normal rear video path can request EIS without a newer Xiaomi
EIS quality vendor tag; its request builder writes the standard Android
`CONTROL_VIDEO_STABILIZATION_MODE`. This uses lavender's existing QCamera EIS
implementation and does not need a new HyperOS library.

Start device testing in **rear Video, 1080p, 30 fps**, with Universal settings and
image stabilization enabled, normal speed, and video beauty/AI effects off.
Record the same walking/panning scene with stabilization off and on, then compare
the saved videos, crop, audio sync and preview. Repeat after switching to Photo,
returning to Video and reopening the app. Check the log for the application's
`videoStabilization: EIS` and the HAL's `setEis 1` when debug logging is available;
a cropped preview or an enabled switch alone does not prove stabilized output.

An existing app preference or imported `.XiaomiCamera` configuration can override
the new defaults. Existing persistent properties can also survive an update:

```bash
adb shell getprop persist.vendor.camera.eis.enable
adb shell getprop persist.vendor.camera.is_type
adb shell getprop persist.vendor.camera.is_type_preview
```

Expected values are `1`, `4`, `4`. If an old installation retains `is_type=0`,
set the following on a rooted/userdebug device and reopen the camera:

```bash
adb root
adb shell setprop persist.vendor.camera.is_type 4
adb shell setprop persist.vendor.camera.is_type_preview 4
adb shell am force-stop com.android.camera
```

See [BLOB_AUDIT.md](BLOB_AUDIT.md) for the supplied ZIP analysis and exact native
library provenance, and [CHANGELOG.md](CHANGELOG.md) for the files to publish in
each repository. [PUSH_GUIDE.md](PUSH_GUIDE.md) provides the repository/branch
inventory, commit messages and manual Git/LFS push steps. On-device EIS results
are still pending.

## Parallel processing and zoom

The initial capture log contains nine identical crashes in the JPEG stage:
`VirtualCameraReprocessor` tries to open camera ID `-1` while the HAL reports
only IDs `0` and `1`. The build now patches both the APK's hardcoded default and
the separate capture encoder selection to its existing `SOFTWARE_CODEC`
implementation. This keeps parallel processing
available and compresses processed YUV without a virtual camera. The source APK
is hash-checked and the generated APK is signed by the normal platform app import.
Changing `preferred_image_reprocessor_type` in an overlay cannot fix this APK,
because its factory ignores that resource. See [PARALLEL_PROCESSING.md](PARALLEL_PROCESSING.md)
for the patch and regression checks. Software JPEG encoding may cost more CPU,
memory and time; runtime stability still needs testing on the phone.

The build patch now normalizes all three Y/U/V planes using their row and pixel
strides before software JPEG encoding and watermark-region extraction. It also
uses the image crop dimensions and translates watermark coordinates accordingly.
Device testing of commit `7eab12e` now reports incorrect colors with the Leica
watermark but no close; normal watermark and watermark off give normal colors
but force close with parallel enabled. All three settings work with parallel off.

The newer `parallel-watermark-off.txt` log confirms that startup selects software,
but `LocalParallelService` overrides it with `VIRTUAL_CAMERA` during setup and
capture. The build patch now forces software at that selection too. Leica uses a
separate I420 converter whose Qualcomm fallback reverses U/V when a Xiaomi
capability is absent. It now reads Android's standard Y/U/V plane order using
each plane's strides, without consuming buffer positions. It preserves the full
frame dimensions expected by Leica's watermark crop. These follow-up changes
still need device testing for colors, capture latency and repeated-photo stability;
see [PARALLEL_PROCESSING.md](PARALLEL_PROCESSING.md).

This tree now installs `/vendor/lib64/libmialgoengine.so`, its ARM64 algorithm
dependencies, single-camera ClearShot and the bokeh engine's two data files.
This fixes the missing native payload identified in the earlier investigation.
The libraries come from ArrowOS Raphael at revision
`3fc6b089bb7c75aee10afc58107d6bddc18a88d3`; the existing Leica APK C++ runtime is
reused. See [PARALLEL_PROCESSING.md](PARALLEL_PROCESSING.md) for the exact sources,
checksums, build rules and remaining mode/HAL requirements.

After building and flashing the complete ROM, run:

```bash
adb shell /system/bin/leica_parallel_probe
```

The probe must load the engine and ClearShot through SP-HAL and resolve their
entry points. It does not process a frame or test the camera app's SELinux domain.
Start with rear **Photo**, normal resolution, Universal settings enabled and
HDR/AI/beauty off. Enable only the main **Parallel processing** switch and restart
the app. Check startup logs for `reprocessorType = SOFTWARE_CODEC` and capture
logs for `SoftwareCodecReprocessor` JPEG completion. Test saved JPEGs, repeated
captures, 1x/2x, rotation, and reopening the app with SELinux enforcing. Defaults
remain off until this test succeeds on lavender.

Keep front/portrait/night/ultra parallel processing and MiVi2 disabled for this
initial test. Dual-camera ClearShot, lavender ClearShot tuning and the Raphael
DSP implementation have not been validated. If capture stalls, collect diagnostics
while the mode is still open, then disable the main switch and force-stop/reopen
the app. If settings cannot be opened, clearing the camera application's storage
resets preferences and permissions; it does not delete photos in DCIM.

For the 1x/2x buttons, enable **Enable universal settings (BETA)** in the camera
settings and restart the app. This is also the default for new app data in this
tree. Keep ultrawide, telephoto, super-telephoto, macro and SAT disabled. Lavender's
2x shortcut uses digital zoom from the main sensor; its depth sensor is not a
telephoto lens. Test both the shortcut and pinch zoom in normal Photo mode.

The application can also read device overrides from `Download/.XiaomiCamera/`.
When testing the built-in device profile, temporarily rename that directory if
it contains an older or imported configuration; clearing app storage alone does
not remove those files.

## Validation and device testing

Build validation and physical-device validation are separate. A successful module
or policy build does not establish that capture, processing or video works on
every lavender sensor variant. No physical-device result is implied by this port.

After flashing a complete build, check rear/front preview and capture, autofocus,
flash, saved JPEGs, rotation, switching cameras, 1080p30 video with audio, thumbnail
viewing, and opening from the lock screen. Repeat after reboot and after restoring
SELinux enforcing. Test portrait, HDR, night, 48 MP and higher video modes
separately; they depend on the exposed vendor tags, sensor and processing paths.
Leica UI/filter support does not imply Xiaomi's newer ISP processing is present.

When reporting a problem, include the mode, sensor variant, whether Universal
settings is enabled and whether pinch zoom works.

If development runs on a remote server without access to the phone, collect a
report directly on the phone: reproduce the crash, note its time, then open
**Settings > System > Developer options > Take bug report** ("Ambil laporan bug").
Wait for the completion notification and save/share the ZIP, then transfer it to
the server for analysis. Root and a ROM rebuild are not required. Collect it
promptly before rebooting, while the relevant logs remain buffered.

The ADB commands below require a computer that can communicate with the phone;
run the collector on that computer. Record the problem from app startup (stop
with Ctrl+C after reproducing it):

```bash
adb shell am force-stop com.android.camera
adb logcat -b all -v threadtime > lavender-camera-logcat.txt
```

After reproducing the issue, collect the current camera dump, EIS properties,
package information, resource defaults and buffered logcat with:

```bash
bash tools/collect_camera_diagnostics.sh /tmp/lavender-camera-diagnostics
```

Keep the failing mode open while collecting. The output directory must be new.
Use `ANDROID_SERIAL` when multiple devices are connected. This script reads the
device state; it does not reset preferences or clear logs.

For an intermittent crash after taking a photo, start recording **before** opening
Leica, reproduce it, and press Ctrl+C in the recording terminal:

```bash
bash tools/collect_camera_diagnostics.sh --record /tmp/lavender-camera-crash
```

Keep the device connected while it collects the final reports. Record the
mode/resolution, HDR/AI/beauty/filter and watermark settings, capture speed and
whether the photo was saved. Start analysis with `logcat-live.txt`,
`logcat-crash.txt` and `camera-exit-info.txt`; exit history distinguishes a Java
crash, native crash, ANR or low-memory termination. The script also collects
system-app crash reports from DropBox when available. Reopening or force-stopping
the camera before collection can add another exit record, so preserve the crash
evidence first. This script update runs on the host and needs no ROM rebuild.

While the camera is frozen or the failing mode is still open, use another
terminal to capture:

```bash
adb shell getenforce
adb shell pm path com.android.camera
adb shell cmd overlay lookup com.android.camera com.android.camera:bool/use_universal_settings
adb shell cmd overlay lookup com.android.camera com.android.camera:bool/pref_camera_parallel_process_enable_default
adb shell dumpsys media.camera > lavender-camera-dump.txt
```

The overlay lookups show resource defaults, not saved user preferences. A package
path under `/data/app` indicates an installed camera update; include that path and
its version when reporting a problem with the prebuilt port.

If upgrading an earlier camera port with the same package name, reset camera app
settings before evaluating these defaults. Existing preferences override the RRO.
