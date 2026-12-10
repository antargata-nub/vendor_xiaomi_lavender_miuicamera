LOCAL_PATH := $(call my-dir)

ifeq ($(TARGET_DEVICE),lavender)
ifneq ($(WITH_LAVENDER_LEICA_CAMERA),false)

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
$(EXTRAPHOTOLIB_SYMLINKS):
	@echo "Creating MiuiExtraPhoto lib link: $@"
	@mkdir -p $(dir $@)
	@rm -f $@
	$(hide) ln -sf /system/lib64/$(notdir $@) $@

ALL_DEFAULT_INSTALLED_MODULES += $(EXTRAPHOTOLIB_SYMLINKS)

endif
endif
