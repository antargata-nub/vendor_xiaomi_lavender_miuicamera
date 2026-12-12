#!/usr/bin/env bash
# Use --record before reproducing an intermittent crash, then press Ctrl+C.
# Without --record, collect existing state immediately after the failure.
# This does not reset camera data, preferences, exit history or log buffers.
set -euo pipefail

usage() {
    printf 'Usage: %s [--record] [new-output-directory]\n' "$0"
    printf '  --record  Stream all log buffers until Ctrl+C, then collect crash/state reports.\n'
}

record=false
if [[ ${1:-} == -h || ${1:-} == --help ]]; then
    usage
    exit 0
fi
if [[ ${1:-} == --record ]]; then
    record=true
    shift
fi
if (( $# > 1 )) || [[ ${1:-} == --* ]]; then
    usage >&2
    exit 2
fi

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

# Preserve evidence before dumps/probes add new messages or the app is reopened.
logcat_pid=
stop_recording() {
    if [[ -n $logcat_pid ]]; then
        kill "$logcat_pid" 2>/dev/null || true
        wait "$logcat_pid" 2>/dev/null || true
        logcat_pid=
    fi
}
trap stop_recording EXIT
trap 'exit 143' TERM

if [[ $record == true ]]; then
    adb logcat -b all -v threadtime >"$destination/logcat-live.txt" \
        2>"$destination/logcat-live-stderr.txt" &
    logcat_pid=$!
    printf 'Recording. Open Leica, reproduce the crash, then press Ctrl+C here.\n'
    printf 'Keep the phone connected; crash/state reports will be collected next.\n'
    trap ':' INT
    if wait "$logcat_pid"; then
        printf 'Live logcat ended; collecting buffered reports.\n'
    else
        result=$?
        if (( result < 128 )); then
            printf 'Live logcat exited with status %s; see logcat-live-stderr.txt.\n' "$result" >&2
        fi
    fi
    trap - INT
    stop_recording
fi

capture device-clock.txt adb shell date
capture logcat-crash.txt adb logcat -b crash -d -v threadtime
capture logcat.txt adb logcat -b all -d -v threadtime
capture camera-exit-info.txt adb shell dumpsys -t 15 activity exit-info com.android.camera
capture camera-native-crashes.txt adb shell dumpsys -t 15 dropbox --print system_app_native_crash
capture camera-java-crashes.txt adb shell dumpsys -t 15 dropbox --print system_app_crash
capture camera-memory.txt adb shell dumpsys -t 15 meminfo com.android.camera
capture system-memory.txt adb shell cat /proc/meminfo
capture camera-processes.txt adb shell ps -A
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

capture parallel-libraries.txt adb shell ls -lZ \
    /vendor/lib64/libmialgoengine.so \
    /vendor/lib64/libVDClearShot.so \
    /vendor/lib64/libVDDualCameraClearShot.so \
    /vendor/lib64/libmibokeh_855.so \
    /vendor/lib64/libOpenCL.so \
    /vendor/lib64/libcdsprpc.so \
    /vendor/etc/camera/mibokeh_855_opencl.bin \
    /vendor/etc/camera/mibokeh_855_parameter.bin \
    /vendor/etc/camera/visidon_clearshot_params_algoup.xml
capture parallel-loader.txt adb shell /system/bin/leica_parallel_probe

for resource in use_universal_settings pref_eis_default pref_camera_movie_solid_default pref_camera_parallel_process_enable_default; do
    capture "overlay-$resource.txt" adb shell cmd overlay lookup \
        com.android.camera "com.android.camera:bool/$resource"
done
printf 'Camera diagnostics saved in %s\n' "$destination"
