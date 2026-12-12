#
# Copyright (C) 2023-2025 The LineageOS Project
#
# SPDX-License-Identifier: Apache-2.0
#

LAVENDER_MIUICAMERA_PATH := $(patsubst %/,%,$(dir $(lastword $(MAKEFILE_LIST))))

# Soong namespaces
PRODUCT_SOONG_NAMESPACES += \
    $(LAVENDER_MIUICAMERA_PATH)

# Device features
PRODUCT_COPY_FILES += \
    $(LAVENDER_MIUICAMERA_PATH)/configs/device_features/lavender.xml:$(TARGET_COPY_OUT_SYSTEM)/etc/device_features/lavender.xml

# Overlay
PRODUCT_PACKAGES += \
    MiuiCameraOverlayLavender

# The common system.prop already defines this property. Remove that assignment
# for this product and provide the camera allowlist in the vendor partition.
PRODUCT_SYSTEM_PROPERTY_BLACKLIST += persist.vendor.camera.privapp.list
PRODUCT_VENDOR_PROPERTIES += \
    persist.vendor.camera.privapp.list=org.codeaurora.snapcam,com.android.camera \
    vendor.camera.aux.packagelist=com.google.android.GoogleCamera,com.android.camera,org.codeaurora.snapcam

# Priv-app permissions
PRODUCT_COPY_FILES += \
    $(LAVENDER_MIUICAMERA_PATH)/configs/privapp-permissions-mimoji.xml:$(TARGET_COPY_OUT_SYSTEM)/etc/permissions/privapp-permissions-mimoji.xml \
    $(LAVENDER_MIUICAMERA_PATH)/configs/privapp-permissions-miuicamera.xml:$(TARGET_COPY_OUT_SYSTEM)/etc/permissions/privapp-permissions-miuicamera.xml \
    $(LAVENDER_MIUICAMERA_PATH)/configs/privapp-permissions-miuiextraphoto.xml:$(TARGET_COPY_OUT_SYSTEM)/etc/permissions/privapp-permissions-miuiextraphoto.xml

# Sysconfig
PRODUCT_COPY_FILES += \
    $(LAVENDER_MIUICAMERA_PATH)/configs/miuicamera-hiddenapi-package-allowlist.xml:$(TARGET_COPY_OUT_SYSTEM)/etc/sysconfig/miuicamera-hiddenapi-package-allowlist.xml

# Proprietary blobs
PRODUCT_COPY_FILES += \
    $(LAVENDER_MIUICAMERA_PATH)/proprietary/system/lib64/libarcsoft_single_chart_calibration.so:$(TARGET_COPY_OUT_SYSTEM)/lib64/libarcsoft_single_chart_calibration.so \
    $(LAVENDER_MIUICAMERA_PATH)/proprietary/system/lib64/libdoc_photo.so:$(TARGET_COPY_OUT_SYSTEM)/lib64/libdoc_photo.so \
    $(LAVENDER_MIUICAMERA_PATH)/proprietary/system/lib64/libdoc_photo_c++_shared.so:$(TARGET_COPY_OUT_SYSTEM)/lib64/libdoc_photo_c++_shared.so \
    $(LAVENDER_MIUICAMERA_PATH)/proprietary/system/lib64/libgallery_arcsoft_dualcam_refocus.so:$(TARGET_COPY_OUT_SYSTEM)/lib64/libgallery_arcsoft_dualcam_refocus.so \
    $(LAVENDER_MIUICAMERA_PATH)/proprietary/system/lib64/libgallery_arcsoft_portrait_lighting.so:$(TARGET_COPY_OUT_SYSTEM)/lib64/libgallery_arcsoft_portrait_lighting.so \
    $(LAVENDER_MIUICAMERA_PATH)/proprietary/system/lib64/libgallery_arcsoft_portrait_lighting_c.so:$(TARGET_COPY_OUT_SYSTEM)/lib64/libgallery_arcsoft_portrait_lighting_c.so \
    $(LAVENDER_MIUICAMERA_PATH)/proprietary/system/lib64/libgallery_mpbase.so:$(TARGET_COPY_OUT_SYSTEM)/lib64/libgallery_mpbase.so \
    $(LAVENDER_MIUICAMERA_PATH)/proprietary/system/lib64/libmibokeh_gallery.so:$(TARGET_COPY_OUT_SYSTEM)/lib64/libmibokeh_gallery.so \
    $(LAVENDER_MIUICAMERA_PATH)/proprietary/system/lib64/librefocus.so:$(TARGET_COPY_OUT_SYSTEM)/lib64/librefocus.so \
    $(LAVENDER_MIUICAMERA_PATH)/proprietary/system/lib64/librefocus_mibokeh.so:$(TARGET_COPY_OUT_SYSTEM)/lib64/librefocus_mibokeh.so \
    $(call find-copy-subdir-files,*,$(LAVENDER_MIUICAMERA_PATH)/proprietary/vendor/etc,$(TARGET_COPY_OUT_VENDOR)/etc) \
    $(call find-copy-subdir-files,*,$(LAVENDER_MIUICAMERA_PATH)/proprietary/vendor/camera,$(TARGET_COPY_OUT_VENDOR)/camera)

PRODUCT_PACKAGES += \
    libc++_shared_miuicamera \
    libSNPE_miuicamera \
    libcamera_algoup_jni.xiaomi \
    libcamera_jpegutil_jni.xiaomi \
    libcamera_mianode_jni.xiaomi \
    MiuiCamera \
    MiuiExtraPhoto

# ARM64 parallel engine and its DT_NEEDED closure. The existing APK runtime
# supplies libc++_shared.so; keep the stock ARM32 QCamera libraries separate.
PRODUCT_PACKAGES += \
    leica_parallel_probe \
    libmialgoengine_miuicamera \
    libarcsoft_high_dynamic_range_miuicamera \
    libarcsoft_low_light_hdr_miuicamera \
    libmpbase_miuicamera \
    libarcsoft_beautyshot_miuicamera \
    libarcsoft_dualcam_refocus_miuicamera \
    libarcsoft_dualcam_refocus_rear_t_miuicamera \
    libarcsoft_dualcam_refocus_rear_w_miuicamera \
    libarcsoft_dualcam_refocus_front_miuicamera \
    libarcsoft_portrait_lighting_miuicamera \
    libarcsoft_portrait_lighting_c_miuicamera \
    libarcsoft_distortion_correction_miuicamera \
    libarcsoft_bodyslim_miuicamera \
    libalhLDC_miuicamera \
    libalAILDC_miuicamera \
    libalCFR_miuicamera \
    libmibokeh_855_miuicamera \
    libHalSuperSensorServer_miuicamera \
    libSuperSensor_miuicamera \
    libSuperSensorCPU_miuicamera \
    libVDClearShot_miuicamera
