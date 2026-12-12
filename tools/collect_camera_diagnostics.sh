#!/usr/bin/env bash
# Run after reproducing a camera/EIS issue while the failing mode is still open.
# This collects existing state and logs; it does not reset camera data or settings.
set -euo pipefail

if ! command -v adb >/dev/null 2>&1; then
    printf 'adb is required. Install Android platform-tools first.\n' >&2
    exit 1
fi
if ! adb get-state >/dev/null 2>&1; then
    printf 'Connect and authorize one device, or select it with ANDROID_SERIAL.\n' >&2
    exit 1
fi

destination=${1:-lavender-camera-diagnostics-$(date +%Y%m%d-%H%M%S)}
if [[ -e "$destination" ]]; then
    printf 'Output already exists: %s\n' "$destination" >&2
    exit 1
fi
mkdir -p -- "$destination"

capture() {
    local filename=$1
    shift
    if "$@" >"$destination/$filename" 2>&1; then
        return 0
    else
        local result=$?
        printf '\nCommand exit status: %s\n' "$result" >>"$destination/$filename"
        printf 'Could not fully collect %s; see its output.\n' "$filename" >&2
    fi
}

capture camera-dump.txt adb shell dumpsys media.camera
capture camera-package.txt adb shell dumpsys package com.android.camera
capture camera-package-path.txt adb shell pm path com.android.camera
capture selinux.txt adb shell getenforce
capture camera-properties.txt adb shell '
for camera_property in ro.product.device ro.build.fingerprint persist.vendor.camera.eis.enable persist.vendor.camera.is_type persist.vendor.camera.is_type_preview sys.camera.miui.apk; do
    printf "%s=%s\n" "$camera_property" "$(getprop "$camera_property")"
done'
capture native-libraries.txt adb shell ls -l \
    /vendor/lib/hw/camera.sdm660.so \
    /vendor/lib64/libSNPE.so \
    /vendor/lib64/libc++_shared.so \
    /system/lib64/libmpbase.so \
    /system/lib64/libgallery_mpbase.so \
    /system/lib64/libarcsoft_single_chart_calibration.so

for resource in use_universal_settings pref_eis_default pref_camera_movie_solid_default pref_camera_parallel_process_enable_default; do
    capture "overlay-$resource.txt" adb shell cmd overlay lookup \
        com.android.camera "com.android.camera:bool/$resource"
done
capture logcat.txt adb logcat -b all -d -v threadtime

printf 'Camera diagnostics saved in %s\n' "$destination"
