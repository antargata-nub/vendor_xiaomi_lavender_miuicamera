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
`TARGET_DEVICE := lavender`. Do not inherit these files from `sdm660-common` or
place the repository at the common tree's optional `vendor/xiaomi/MiuiCamera`
path. Other products do not export this Soong namespace or install its modules.

The device tree enables the port by default. Set
`WITH_LAVENDER_LEICA_CAMERA=false` for a build using the original Aperture camera:

```bash
WITH_LAVENDER_LEICA_CAMERA=false m bacon
```

Use a separate output directory when checking this port while another product is
building. Build the complete lavender ROM for on-device tests; installing only the
APK omits required libraries, permissions, properties and policy.

## Lavender adaptations

- Removed the `vendor/xiaomi/ginkgo` namespace dependency.
- Added `lavender.xml` and `MiuiCameraOverlayLavender`.
- Disabled forced ultrawide, macro, telephoto, SAT, parallel processing, 60 fps
  and EIS defaults. Video defaults to 1080p30; optional modes still require HAL
  support. A preference does not create a sensor capability.
- Matched the legacy Qualcomm DSP SELinux types used by the lavender tree.
- Enabled ArrowOS's lavender-only MIUI camera service mode, which updates the
  camera property used by the legacy QTI camera path while `com.android.camera`
  is open.
- Put the camera privileged package allowlist in vendor properties and removed
  the inherited system assignment for this product only, avoiding duplicate
  property assignments. Existing GCam auxiliary access is retained.
- Installed watermark fonts directly in `/vendor/camera/fonts`.
- Scoped MiuiExtraPhoto native library symlinks to lavender and the enable flag.
- Retained the upstream jemalloc configuration for lavender's 64-bit JNI code.

Google Photos is the default thumbnail viewer, following the upstream port.
Install Google Photos to use that integration. The camera settings can select a
different viewer if available.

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

When reporting a problem, include the mode and sensor variant, plus:

```bash
adb shell getenforce
adb shell dumpsys media.camera > lavender-camera-dump.txt
adb logcat -b all -d > lavender-camera-logcat.txt
```

If upgrading an earlier camera port with the same package name, reset camera app
settings before evaluating these defaults. Existing preferences override the RRO.
