#
# Copyright (C) 2023-2025 The LineageOS Project
#
# SPDX-License-Identifier: Apache-2.0
#

ifeq ($(TARGET_DEVICE),lavender)

LAVENDER_MIUICAMERA_PATH := $(patsubst %/,%,$(dir $(lastword $(MAKEFILE_LIST))))

# Malloc
MALLOC_SVELTE := true

# Properties
TARGET_SYSTEM_PROP += $(LAVENDER_MIUICAMERA_PATH)/system.prop

# Sepolicy
SYSTEM_EXT_PRIVATE_SEPOLICY_DIRS += $(LAVENDER_MIUICAMERA_PATH)/sepolicy/private
BOARD_VENDOR_SEPOLICY_DIRS += $(LAVENDER_MIUICAMERA_PATH)/sepolicy/vendor

endif
