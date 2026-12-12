# The engine depends on libgrallocutils, which this QCamera tree builds in Make.
# Keep these prebuilts here so ELF checks can resolve that vendor implementation.

lavender_leica_opencl := vendor/xiaomi/sdm660-common/proprietary/vendor/lib64/libOpenCL.so
lavender_leica_cdsprpc := vendor/xiaomi/sdm660-common/proprietary/vendor/lib64/libcdsprpc.so

# $(1): original library name, $(2): module dependencies, $(3): existing blobs.
# OpenCL and CDSP RPC are PRODUCT_COPY_FILES in sdm660-common, not modules.
# Include those exact ARM64 files in the ELF check without installing duplicates.
define lavender-leica-parallel-library
include $$(CLEAR_VARS)
LOCAL_MODULE := $(1)_miuicamera
LOCAL_MODULE_OWNER := xiaomi
LOCAL_MODULE_CLASS := SHARED_LIBRARIES
LOCAL_MODULE_SUFFIX := .so
LOCAL_MODULE_STEM := $(1)
LOCAL_MULTILIB := 64
LOCAL_VENDOR_MODULE := true
LOCAL_SRC_FILES := proprietary/vendor/lib64/$(1).so
LOCAL_STRIP_MODULE := false
LOCAL_CHECK_ELF_FILES := true
LOCAL_SHARED_LIBRARIES := $(2)
LOCAL_SYSTEM_SHARED_LIBRARIES := libc libm libdl
LOCAL_CXX_STL := none
include $$(BUILD_PREBUILT)
$$(dir $$(LOCAL_BUILT_MODULE))check_elf_files.timestamp: PRIVATE_SHARED_LIBRARY_FILES += $(3)
$$(dir $$(LOCAL_BUILT_MODULE))check_elf_files.timestamp: $(3)
endef

$(eval $(call lavender-leica-parallel-library,libmpbase))
$(eval $(call lavender-leica-parallel-library,libarcsoft_high_dynamic_range,libmpbase_miuicamera liblog))
$(eval $(call lavender-leica-parallel-library,libarcsoft_low_light_hdr,libmpbase_miuicamera liblog))
$(eval $(call lavender-leica-parallel-library,libarcsoft_beautyshot,libc++_shared_miuicamera libmpbase_miuicamera liblog))
$(eval $(call lavender-leica-parallel-library,libarcsoft_dualcam_refocus_rear_t,libmpbase_miuicamera liblog,$(lavender_leica_opencl) $(lavender_leica_cdsprpc)))
$(eval $(call lavender-leica-parallel-library,libarcsoft_dualcam_refocus_rear_w,libmpbase_miuicamera liblog,$(lavender_leica_opencl) $(lavender_leica_cdsprpc)))
$(eval $(call lavender-leica-parallel-library,libarcsoft_dualcam_refocus_front,libmpbase_miuicamera liblog,$(lavender_leica_opencl) $(lavender_leica_cdsprpc)))
$(eval $(call lavender-leica-parallel-library,libarcsoft_dualcam_refocus,libarcsoft_dualcam_refocus_rear_t_miuicamera libarcsoft_dualcam_refocus_rear_w_miuicamera libarcsoft_dualcam_refocus_front_miuicamera libmpbase_miuicamera liblog))
$(eval $(call lavender-leica-parallel-library,libarcsoft_portrait_lighting_c,liblog,$(lavender_leica_opencl)))
$(eval $(call lavender-leica-parallel-library,libarcsoft_portrait_lighting,libmpbase_miuicamera libarcsoft_portrait_lighting_c_miuicamera liblog))
$(eval $(call lavender-leica-parallel-library,libarcsoft_distortion_correction,libmpbase_miuicamera liblog))
$(eval $(call lavender-leica-parallel-library,libarcsoft_bodyslim,libmpbase_miuicamera liblog libEGL libGLESv3,$(lavender_leica_opencl)))
$(eval $(call lavender-leica-parallel-library,libalhLDC,liblog libGLESv3 libEGL libnativewindow,$(lavender_leica_opencl)))
$(eval $(call lavender-leica-parallel-library,libalAILDC,liblog libGLESv3 libEGL libnativewindow,$(lavender_leica_opencl)))
$(eval $(call lavender-leica-parallel-library,libalCFR,liblog,$(lavender_leica_opencl)))
$(eval $(call lavender-leica-parallel-library,libmibokeh_855,liblog libz,$(lavender_leica_opencl)))
$(eval $(call lavender-leica-parallel-library,libSuperSensor,liblog,$(lavender_leica_cdsprpc)))
$(eval $(call lavender-leica-parallel-library,libSuperSensorCPU,liblog))
$(eval $(call lavender-leica-parallel-library,libHalSuperSensorServer,libSuperSensor_miuicamera libSuperSensorCPU_miuicamera liblog,$(lavender_leica_cdsprpc)))
$(eval $(call lavender-leica-parallel-library,libVDClearShot,liblog))
$(eval $(call lavender-leica-parallel-library,libmialgoengine,\
    libarcsoft_high_dynamic_range_miuicamera \
    libarcsoft_low_light_hdr_miuicamera \
    liblog libutils libcutils libhardware libnativewindow libEGL libGLESv2 libgrallocutils \
    libmpbase_miuicamera \
    libarcsoft_beautyshot_miuicamera \
    libarcsoft_dualcam_refocus_miuicamera \
    libarcsoft_portrait_lighting_miuicamera \
    libarcsoft_portrait_lighting_c_miuicamera \
    libarcsoft_distortion_correction_miuicamera \
    libarcsoft_bodyslim_miuicamera \
    libalhLDC_miuicamera libalAILDC_miuicamera libalCFR_miuicamera \
    libmibokeh_855_miuicamera \
    libHalSuperSensorServer_miuicamera libSuperSensor_miuicamera libSuperSensorCPU_miuicamera \
    libc++))

lavender-leica-parallel-library :=
lavender_leica_opencl :=
lavender_leica_cdsprpc :=
