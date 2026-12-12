#include <dlfcn.h>
#include <stdio.h>
#include <vndksupport/linker.h>

template <size_t N>
static bool checkLibrary(const char* path, const char* const (&symbols)[N]) {
    dlerror();
    void* handle = android_load_sphal_library(path, RTLD_NOW | RTLD_LOCAL);
    if (handle == nullptr) {
        const char* error = dlerror();
        fprintf(stderr, "FAIL: %s: %s\n", path, error ? error : "SP-HAL load failed");
        return false;
    }
    printf("Loaded %s via SP-HAL\n", path);
    bool success = true;
    for (const char* symbol : symbols) {
        dlerror();
        void* address = dlsym(handle, symbol);
        const char* error = dlerror();
        if (error != nullptr || address == nullptr) {
            fprintf(stderr, "FAIL: %s: %s\n", symbol, error ? error : "null symbol");
            success = false;
        } else {
            printf("Resolved %s\n", symbol);
        }
    }
    android_unload_sphal_library(handle);
    return success;
}

int main() {
    constexpr const char* engineSymbols[] = {"MI_open_lib"};
    constexpr const char* clearshotSymbols[] = {
        "VDClearShot_GetVersion", "VDClearShot_Initialize", "VDClearShot_Process",
        "VDClearShot_Release", "VDClearShot_SetNRForBrightness",
    };
    const bool engine = checkLibrary("/vendor/lib64/libmialgoengine.so", engineSymbols);
    const bool clearshot = checkLibrary("/vendor/lib64/libVDClearShot.so", clearshotSymbols);
    puts("This checks loading and symbols only. Capture and app SELinux access require a camera test.");
    return engine && clearshot ? 0 : 1;
}
