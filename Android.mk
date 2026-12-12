LOCAL_PATH := $(call my-dir)

ifeq ($(TARGET_DEVICE),lavender)
ifneq ($(WITH_LAVENDER_LEICA_CAMERA),false)

include $(LOCAL_PATH)/parallel-processing.mk

EXTRAPHOTOLIBS := \
    libdoc_photo.so \
    libdoc_photo_c++_shared.so \
    libgallery_arcsoft_dualcam_refocus.so \
    libgallery_arcsoft_portrait_lighting.so \
    libgallery_arcsoft_portrait_lighting_c.so \
    libgallery_mpbase.so \
    libmibokeh_gallery.so \
    librefocus.so \
    librefocus_mibokeh.so

EXTRAPHOTOLIB_SYMLINKS := $(addprefix $(TARGET_OUT)/priv-app/MiuiExtraPhoto/lib/arm64/,$(EXTRAPHOTOLIBS))
$(EXTRAPHOTOLIB_SYMLINKS): $(TARGET_OUT)/priv-app/MiuiExtraPhoto/lib/arm64/%.so: $(TARGET_OUT)/lib64/%.so
	@echo "Creating MiuiExtraPhoto lib link: $@"
	@mkdir -p $(dir $@)
	@rm -f $@
	$(hide) ln -sf /system/lib64/$(notdir $@) $@

ALL_DEFAULT_INSTALLED_MODULES += $(EXTRAPHOTOLIB_SYMLINKS)
MiuiExtraPhoto: $(EXTRAPHOTOLIB_SYMLINKS)

# The ARM64 calibration library needs libmpbase.so. The gallery variant in
# this port supplies the same MMem implementation; keep the stock vendor
# ARM32 libmpbase separate for QCamera.
MIUICAMERA_MPBASE_SYMLINK := $(TARGET_OUT)/lib64/libmpbase.so
$(MIUICAMERA_MPBASE_SYMLINK): $(TARGET_OUT)/lib64/libgallery_mpbase.so
	@echo "Creating MiuiCamera mpbase link: $@"
	@mkdir -p $(dir $@)
	@rm -f $@
	$(hide) ln -sf libgallery_mpbase.so $@

ALL_DEFAULT_INSTALLED_MODULES += $(MIUICAMERA_MPBASE_SYMLINK)

endif
endif
