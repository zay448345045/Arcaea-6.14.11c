LOCAL_PATH := $(call my-dir)

include $(CLEAR_VARS)
LOCAL_MODULE    := moli_log
LOCAL_SRC_FILES := moli_log.c
LOCAL_LDLIBS    := -llog -ldl -lGLESv2
LOCAL_CFLAGS    := -Wall -Wextra -O2
include $(BUILD_SHARED_LIBRARY)
