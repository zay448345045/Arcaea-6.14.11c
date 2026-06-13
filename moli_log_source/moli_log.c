#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdarg.h>
#include <dlfcn.h>
#include <unistd.h>
#include <sys/mman.h>
#include <elf.h>
#include <android/log.h>
#include <jni.h>
#include <sys/socket.h>
#include <netinet/in.h>
#include <arpa/inet.h>
#include <netdb.h>
#include <fcntl.h>
#include <ctype.h>
#include <time.h>
#include <errno.h>

#include <GLES2/gl2.h>
#include <GLES2/gl2ext.h>

#define LOG_TAG "MoliLog"
#define LOGI(...) __android_log_print(ANDROID_LOG_INFO, LOG_TAG, __VA_ARGS__)
#define LOGE(...) __android_log_print(ANDROID_LOG_ERROR, LOG_TAG, __VA_ARGS__)
#define LOGW(...) __android_log_print(ANDROID_LOG_WARN, LOG_TAG, __VA_ARGS__)

#define MAX_LOG_LEN 512
#define PEEK_LEN 128

static JavaVM *g_jvm = NULL;
static jclass g_overlay_class = NULL;
static jmethodID g_append_log_method = NULL;
static int g_hooks_installed = 0;
static volatile int wallhack_enabled = 0;
static volatile int auto_play_enabled = 0;

#define PURE_THRESH_D_OFF  0x55A810
#define FAR_THRESH_D_OFF   0x55A840
#define LOST_THRESH_D_OFF  0x5599F0
#define PURE_THRESH_F_OFF  0x55A074
#define FAR_THRESH_F_OFF   0x559AB8
#define LOST_THRESH_F_OFF  0x55A070

#define NOTE_UPDATE_FUNC_OFF 0x16EC084

static void *note_update_trampoline = NULL;
static void (*touches_begin_func)(int, float, float, float, long) = NULL;
static void (*touches_end_func)(int, float, float, float, long) = NULL;
static int next_touch_id = 1000;
static float screen_w = 1080.0f;
static float screen_h = 1920.0f;

static int (*orig_android_log_print)(int, const char *, const char *, ...) = NULL;
static int (*orig_connect)(int, const struct sockaddr *, socklen_t) = NULL;
static void (*orig_SSL_CTX_set_verify)(void *, int, void *) = NULL;
static int (*orig_X509_verify_cert)(void *) = NULL;
static int (*orig_SSL_read)(void *, void *, int) = NULL;
static int (*orig_SSL_write)(void *, const void *, int) = NULL;
static int (*orig_open)(const char *, int, ...) = NULL;
static FILE *(*orig_fopen)(const char *, const char *) = NULL;
static void *(*orig_dlopen)(const char *, int) = NULL;
static int (*orig_getaddrinfo)(const char *, const char *, const void *, void *) = NULL;
static ssize_t (*orig_send)(int, const void *, size_t, int) = NULL;
static ssize_t (*orig_recv)(int, void *, size_t, int) = NULL;

static void (*orig_glEnable)(GLenum) = NULL;
static void (*orig_glDisable)(GLenum) = NULL;
static void (*orig_glDepthMask)(GLboolean) = NULL;
static void (*orig_glDepthFunc)(GLenum) = NULL;
static void (*orig_glBlendFunc)(GLenum, GLenum) = NULL;

static int is_printable(const char *data, int len) {
    int printable = 0;
    for (int i = 0; i < len && i < PEEK_LEN; i++) {
        if (isprint((unsigned char)data[i]) || data[i] == '\n' || data[i] == '\r' || data[i] == '\t') {
            printable++;
        }
    }
    return len > 0 && printable > (len > PEEK_LEN ? PEEK_LEN : len) / 2;
}

static void *get_module_base(const char *module_name) {
    FILE *fp = fopen("/proc/self/maps", "r");
    if (!fp) return NULL;

    char line[512];
    void *base = NULL;
    while (fgets(line, sizeof(line), fp)) {
        if (strstr(line, module_name)) {
            unsigned long addr, offset;
            char perms[5];
            if (sscanf(line, "%lx-%*x %4s %lx", &addr, perms, &offset) == 3) {
                if (offset == 0) {
                    base = (void *)addr;
                    break;
                }
            }
        }
    }
    fclose(fp);
    return base;
}

static int make_writable(void *addr, size_t size) {
    long page_size = sysconf(_SC_PAGESIZE);
    void *page_start = (void *)((long)addr & ~(page_size - 1));
    size_t page_count = ((long)addr + size - (long)page_start + page_size - 1) / page_size;
    int ret = mprotect(page_start, page_count * page_size, PROT_READ | PROT_WRITE | PROT_EXEC);
    if (ret != 0) {
        LOGE("mprotect RWX failed for %p size=%zu errno=%d", addr, size, errno);
    }
    return ret;
}

static int plt_hook(void *module_base, const char *symbol_name, void *new_func, void **orig_func) {
    if (!module_base || !symbol_name || !new_func) return -1;

    Elf64_Ehdr *ehdr = (Elf64_Ehdr *)module_base;

    Elf64_Phdr *phdr = (Elf64_Phdr *)((uint8_t *)module_base + ehdr->e_phoff);
    Elf64_Dyn *dyn = NULL;
    for (int i = 0; i < ehdr->e_phnum; i++) {
        if (phdr[i].p_type == PT_DYNAMIC) {
            dyn = (Elf64_Dyn *)((uint8_t *)module_base + phdr[i].p_vaddr);
            break;
        }
    }
    if (!dyn) {
        LOGE("No PT_DYNAMIC for %s", symbol_name);
        return -1;
    }

    Elf64_Sym *dynsym = NULL;
    const char *dynstr = NULL;
    Elf64_Rela *rela_plt = NULL;
    size_t rela_plt_size = 0;

    for (Elf64_Dyn *d = dyn; d->d_tag != DT_NULL; d++) {
        switch (d->d_tag) {
            case DT_SYMTAB:
                dynsym = (Elf64_Sym *)((uint8_t *)module_base + d->d_un.d_ptr);
                break;
            case DT_STRTAB:
                dynstr = (const char *)((uint8_t *)module_base + d->d_un.d_ptr);
                break;
            case DT_JMPREL:
                rela_plt = (Elf64_Rela *)((uint8_t *)module_base + d->d_un.d_ptr);
                break;
            case DT_PLTRELSZ:
                rela_plt_size = d->d_un.d_val;
                break;
        }
    }

    if (!dynsym || !dynstr || !rela_plt || !rela_plt_size) {
        LOGE("Failed to find dynamic entries for %s (sym=%p str=%p jmprel=%p sz=%zu)",
             symbol_name, dynsym, dynstr, rela_plt, rela_plt_size);
        return -1;
    }

    size_t rela_count = rela_plt_size / sizeof(Elf64_Rela);

    for (size_t i = 0; i < rela_count; i++) {
        uint32_t sym_idx = ELF64_R_SYM(rela_plt[i].r_info);
        const char *sym_name = dynstr + dynsym[sym_idx].st_name;

        if (strcmp(sym_name, symbol_name) == 0) {
            void **got_entry = (void **)((uint8_t *)module_base + rela_plt[i].r_offset);

            if (make_writable(got_entry, sizeof(void *)) != 0) {
                LOGE("mprotect failed for %s at %p", symbol_name, got_entry);
                return -1;
            }

            if (orig_func) {
                *orig_func = *got_entry;
            }

            *got_entry = new_func;
            LOGI("PLT hook: %s -> %p (GOT: %p)", symbol_name, new_func, got_entry);
            return 0;
        }
    }

    LOGW("Symbol not found in .rela.plt: %s", symbol_name);
    return -1;
}

static void send_to_overlay(const char *tag, const char *msg) {
    if (!g_jvm || !g_overlay_class || !g_append_log_method) return;

    JNIEnv *env = NULL;
    int need_detach = 0;

    int ret = (*g_jvm)->GetEnv(g_jvm, (void **)&env, JNI_VERSION_1_6);
    if (ret == JNI_EDETACHED) {
        if ((*g_jvm)->AttachCurrentThread(g_jvm, &env, NULL) != 0) return;
        need_detach = 1;
    } else if (ret != 0) {
        return;
    }

    char log_line[MAX_LOG_LEN];
    snprintf(log_line, sizeof(log_line), "[%s] %s", tag, msg);

    jstring j_log = (*env)->NewStringUTF(env, log_line);
    if (j_log) {
        (*env)->CallStaticVoidMethod(env, g_overlay_class, g_append_log_method, j_log);
        (*env)->DeleteLocalRef(env, j_log);
    }

    if (need_detach) {
        (*g_jvm)->DetachCurrentThread(g_jvm);
    }
}

static int hook_android_log_print(int prio, const char *tag, const char *fmt, ...) {
    va_list ap;
    char buf[MAX_LOG_LEN];

    va_start(ap, fmt);
    vsnprintf(buf, sizeof(buf), fmt, ap);
    va_end(ap);

    if (strstr(tag, "cocos2d") || strstr(tag, "Cocos") ||
        strstr(tag, "MoliLog") || strstr(tag, "low.moe") ||
        strstr(tag, "Online") || strstr(tag, "SSL") ||
        strstr(tag, "arcapi") || strstr(tag, "Arcaea") ||
        strstr(tag, "HTTP") || strstr(tag, "auth") ||
        strstr(tag, "JNI") || strstr(tag, "Native") ||
        strstr(tag, "Game") || strstr(tag, "Network") ||
        strstr(tag, "Request") || strstr(tag, "Response") ||
        strstr(tag, "API") || strstr(tag, "Login")) {
        send_to_overlay("N", buf);
    }

    if (orig_android_log_print) {
        va_start(ap, fmt);
        int r = orig_android_log_print(prio, tag, fmt, ap);
        va_end(ap);
        return r;
    }
    return 0;
}

static int hook_connect(int sockfd, const struct sockaddr *addr, socklen_t addrlen) {
    char addr_str[64] = {0};

    if (addr->sa_family == AF_INET) {
        struct sockaddr_in *sin = (struct sockaddr_in *)addr;
        inet_ntop(AF_INET, &sin->sin_addr, addr_str, sizeof(addr_str));
        char msg[MAX_LOG_LEN];
        snprintf(msg, sizeof(msg), "connect(%d) -> %s:%d", sockfd, addr_str, ntohs(sin->sin_port));
        send_to_overlay("NET", msg);
        LOGI("[NET] %s", msg);
    } else if (addr->sa_family == AF_INET6) {
        struct sockaddr_in6 *sin6 = (struct sockaddr_in6 *)addr;
        inet_ntop(AF_INET6, &sin6->sin6_addr, addr_str, sizeof(addr_str));
        char msg[MAX_LOG_LEN];
        snprintf(msg, sizeof(msg), "connect(%d) -> [%s]:%d", sockfd, addr_str, ntohs(sin6->sin6_port));
        send_to_overlay("NET", msg);
        LOGI("[NET] %s", msg);
    }

    if (orig_connect) {
        return orig_connect(sockfd, addr, addrlen);
    }
    return -1;
}

static void hook_SSL_CTX_set_verify(void *ctx, int mode, void *callback) {
    char msg[MAX_LOG_LEN];
    snprintf(msg, sizeof(msg), "SSL_CTX_set_verify(mode=%d)", mode);
    send_to_overlay("SSL", msg);
    LOGI("[SSL] %s", msg);
    if (orig_SSL_CTX_set_verify) {
        orig_SSL_CTX_set_verify(ctx, mode, callback);
    }
}

static int hook_X509_verify_cert(void *store_ctx) {
    int result = 0;
    if (orig_X509_verify_cert) {
        result = orig_X509_verify_cert(store_ctx);
    }
    char msg[MAX_LOG_LEN];
    snprintf(msg, sizeof(msg), "X509_verify_cert -> %s", result == 1 ? "OK" : "FAIL");
    send_to_overlay("SSL", msg);
    LOGI("[SSL] %s", msg);
    return result;
}

static int hook_SSL_read(void *ssl, void *buf, int num) {
    if (orig_SSL_read) {
        return orig_SSL_read(ssl, buf, num);
    }
    return 0;
}

static int hook_SSL_write(void *ssl, const void *buf, int num) {
    if (orig_SSL_write) {
        return orig_SSL_write(ssl, buf, num);
    }
    return -1;
}

static ssize_t hook_send(int sockfd, const void *buf, size_t len, int flags) {
    if (orig_send) {
        return orig_send(sockfd, buf, len, flags);
    }
    return -1;
}

static ssize_t hook_recv(int sockfd, void *buf, size_t len, int flags) {
    if (orig_recv) {
        return orig_recv(sockfd, buf, len, flags);
    }
    return -1;
}

static int hook_open(const char *pathname, int flags, ...) {
    mode_t mode = 0;
    if (flags & O_CREAT) {
        va_list ap;
        va_start(ap, flags);
        mode = va_arg(ap, int);
        va_end(ap);
    }
    if (orig_open) {
        return orig_open(pathname, flags, mode);
    }
    return -1;
}

static FILE *hook_fopen(const char *pathname, const char *mode) {
    if (orig_fopen) {
        return orig_fopen(pathname, mode);
    }
    return NULL;
}

static void *hook_dlopen(const char *filename, int flags) {
    if (filename) {
        char msg[MAX_LOG_LEN];
        snprintf(msg, sizeof(msg), "dlopen(\"%s\", 0x%x)", filename, flags);
        send_to_overlay("LIB", msg);
        LOGI("[LIB] %s", msg);
    }
    if (orig_dlopen) {
        return orig_dlopen(filename, flags);
    }
    return NULL;
}

static int hook_getaddrinfo(const char *hostname, const char *servname,
                            const void *hints, void *res) {
    if (hostname) {
        char msg[MAX_LOG_LEN];
        snprintf(msg, sizeof(msg), "getaddrinfo(\"%s\")", hostname);
        send_to_overlay("DNS", msg);
        LOGI("[DNS] %s", msg);
    }
    if (orig_getaddrinfo) {
        return orig_getaddrinfo(hostname, servname, hints, res);
    }
    return EAI_FAIL;
}

static void hook_glEnable(GLenum cap) {
    if (wallhack_enabled && cap == GL_DEPTH_TEST) {
        return;
    }
    if (orig_glEnable) {
        orig_glEnable(cap);
    }
}

static void hook_glDisable(GLenum cap) {
    if (orig_glDisable) {
        orig_glDisable(cap);
    }
}

static void hook_glDepthMask(GLboolean flag) {
    if (wallhack_enabled) {
        flag = GL_FALSE;
    }
    if (orig_glDepthMask) {
        orig_glDepthMask(flag);
    }
}

static void hook_glDepthFunc(GLenum func) {
    if (wallhack_enabled) {
        func = GL_ALWAYS;
    }
    if (orig_glDepthFunc) {
        orig_glDepthFunc(func);
    }
}

static void hook_glBlendFunc(GLenum sfactor, GLenum dfactor) {
    if (wallhack_enabled) {
        sfactor = GL_SRC_ALPHA;
        dfactor = GL_ONE_MINUS_SRC_ALPHA;
    }
    if (orig_glBlendFunc) {
        orig_glBlendFunc(sfactor, dfactor);
    }
}

JNIEXPORT void Java_low_moe_MoliLogOverlay_nativeSetWallhack(JNIEnv *env, jclass cls, jboolean enabled) {
    wallhack_enabled = enabled ? 1 : 0;
    LOGI("Wallhack %s", wallhack_enabled ? "enabled" : "disabled");
}

static void patch_threshold(void *addr, double d_val, float f_val, int is_double) {
    if (make_writable(addr, is_double ? 8 : 4) != 0) {
        LOGE("patch_threshold: make_writable failed for %p", addr);
        return;
    }
    if (is_double) {
        *(double *)addr = d_val;
        if (*(double *)addr != d_val) {
            LOGE("patch_threshold: verify double failed at %p", addr);
        }
    } else {
        *(float *)addr = f_val;
        if (*(float *)addr != f_val) {
            LOGE("patch_threshold: verify float failed at %p", addr);
        }
    }
}

static int install_inline_hook(void *target, void *hook, void **trampoline) {
    void *tramp = mmap(NULL, 4096, PROT_READ | PROT_WRITE | PROT_EXEC,
                       MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    if (tramp == MAP_FAILED) {
        LOGE("inline_hook: mmap failed errno=%d", errno);
        return -1;
    }

    memcpy(tramp, target, 16);

    uint64_t src_addr = (uint64_t)tramp + 16;
    uint64_t dst_addr = (uint64_t)target + 16;
    int64_t jump_offset = (int64_t)(dst_addr - src_addr);

    if (jump_offset < -134217728 || jump_offset > 134217724) {
        LOGE("inline_hook: branch out of range (%lld)", (long long)jump_offset);
        munmap(tramp, 4096);
        return -1;
    }

    uint32_t b_insn = 0x14000000 | ((jump_offset >> 2) & 0x3FFFFFF);
    memcpy((uint8_t*)tramp + 16, &b_insn, 4);
    __builtin___clear_cache((char*)tramp, (char*)tramp + 20);

    uint32_t hook_insns[4];
    hook_insns[0] = 0x58000050;
    hook_insns[1] = 0xD61F0200;
    uint64_t hook_addr = (uint64_t)hook;
    memcpy(&hook_insns[2], &hook_addr, 8);

    if (make_writable(target, 16) != 0) {
        LOGE("inline_hook: make_writable failed");
        munmap(tramp, 4096);
        return -1;
    }

    memcpy(target, hook_insns, 16);
    __builtin___clear_cache((char*)target, (char*)target + 16);

    *trampoline = tramp;
    LOGI("inline_hook: %p -> %p (tramp: %p)", target, hook, tramp);
    return 0;
}

static void remove_inline_hook(void *target, void *trampoline) {
    memcpy(target, trampoline, 16);
    __builtin___clear_cache((char*)target, (char*)target + 16);
    munmap(trampoline, 4096);
}

static void note_update_hook(void *note_obj, float dt) {
    if (note_update_trampoline) {
        ((void (*)(void*, float))note_update_trampoline)(note_obj, dt);
    }

    if (!auto_play_enabled) return;

    uint8_t completed = *(uint8_t*)((uint8_t*)note_obj + 0x2F8);
    if (completed) return;

    float progress = *(float*)((uint8_t*)note_obj + 0x308);
    if (progress < 0.95f) return;

    void *note_sprite = *(void**)((uint8_t*)note_obj + 0x2D8);
    if (!note_sprite) return;

    float game_x = *(float*)((uint8_t*)note_sprite + 0x78);
    float game_y = *(float*)((uint8_t*)note_sprite + 0x7C);

    float sx = game_x * (screen_w / 450.0f);
    float sy = screen_h - game_y * (screen_h / 800.0f);

    if (touches_begin_func && touches_end_func) {
        int tid = next_touch_id++;
        struct timespec ts;
        clock_gettime(CLOCK_MONOTONIC, &ts);
        long timestamp = ts.tv_sec * 1000000000L + ts.tv_nsec;

        touches_begin_func(tid, sx, sy, 1.0f, timestamp);
        touches_end_func(tid, sx, sy, 1.0f, timestamp);

        LOGI("AutoPlay: touch (%.0f, %.0f) prog=%.3f", sx, sy, progress);
    }

    *(uint8_t*)((uint8_t*)note_obj + 0x2F8) = 1;
}

JNIEXPORT void Java_low_moe_MoliLogOverlay_nativeSetPureJudge(JNIEnv *env, jclass cls, jboolean enabled) {
    void *base = get_module_base("libcocos2dcpp.so");
    if (!base) { LOGE("AutoPlay: base not found"); return; }

    if (enabled && !auto_play_enabled) {
        if (!touches_begin_func) {
            touches_begin_func = (void (*)(int,float,float,float,long))
                dlsym(RTLD_DEFAULT, "Java_org_cocos2dx_lib_Cocos2dxRenderer_nativeTouchesBegin");
        }
        if (!touches_end_func) {
            touches_end_func = (void (*)(int,float,float,float,long))
                dlsym(RTLD_DEFAULT, "Java_org_cocos2dx_lib_Cocos2dxRenderer_nativeTouchesEnd");
        }
        if (!touches_begin_func || !touches_end_func) {
            LOGE("AutoPlay: touch functions not found (begin=%p end=%p)", touches_begin_func, touches_end_func);
            return;
        }

        void *target = (uint8_t*)base + NOTE_UPDATE_FUNC_OFF;
        if (install_inline_hook(target, note_update_hook, &note_update_trampoline) != 0) {
            LOGE("AutoPlay: inline hook failed");
            return;
        }

        patch_threshold((uint8_t*)base + PURE_THRESH_D_OFF, 10.0, 0, 1);
        patch_threshold((uint8_t*)base + FAR_THRESH_D_OFF, 10.0, 0, 1);
        patch_threshold((uint8_t*)base + LOST_THRESH_D_OFF, 10.0, 0, 1);
        patch_threshold((uint8_t*)base + PURE_THRESH_F_OFF, 0, 10.0f, 0);
        patch_threshold((uint8_t*)base + FAR_THRESH_F_OFF, 0, 10.0f, 0);
        patch_threshold((uint8_t*)base + LOST_THRESH_F_OFF, 0, 10.0f, 0);

        auto_play_enabled = 1;
        LOGI("AutoPlay: enabled (screen=%.0fx%.0f)", screen_w, screen_h);
    } else if (!enabled && auto_play_enabled) {
        if (note_update_trampoline) {
            void *target = (uint8_t*)base + NOTE_UPDATE_FUNC_OFF;
            remove_inline_hook(target, note_update_trampoline);
            note_update_trampoline = NULL;
        }

        patch_threshold((uint8_t*)base + PURE_THRESH_D_OFF, 0.05, 0, 1);
        patch_threshold((uint8_t*)base + FAR_THRESH_D_OFF, 0.1, 0, 1);
        patch_threshold((uint8_t*)base + LOST_THRESH_D_OFF, 0.2, 0, 1);
        patch_threshold((uint8_t*)base + PURE_THRESH_F_OFF, 0, 0.05f, 0);
        patch_threshold((uint8_t*)base + FAR_THRESH_F_OFF, 0, 0.1f, 0);
        patch_threshold((uint8_t*)base + LOST_THRESH_F_OFF, 0, 0.15f, 0);

        auto_play_enabled = 0;
        LOGI("AutoPlay: disabled");
    }
}

JNIEXPORT void Java_low_moe_MoliLogOverlay_nativeSetScreenSize(JNIEnv *env, jclass cls, jint width, jint height) {
    screen_w = (float)width;
    screen_h = (float)height;
    LOGI("Screen size: %dx%d", width, height);
}

JNIEXPORT void Java_low_moe_MoliLogOverlay_nativeInstallHooks(JNIEnv *env, jclass cls) {
    if (g_hooks_installed) {
        LOGI("Hooks already installed, skipping");
        return;
    }

    LOGI("=== Installing PLT Hooks ===");

    if (!g_overlay_class) {
        jclass local_cls = (*env)->FindClass(env, "low/moe/MoliLogOverlay");
        if (local_cls) {
            g_overlay_class = (*env)->NewGlobalRef(env, local_cls);
            g_append_log_method = (*env)->GetStaticMethodID(env, g_overlay_class, "appendLog", "(Ljava/lang/String;)V");
            if (g_append_log_method) {
                LOGI("appendLog method found!");
            } else {
                LOGE("appendLog method still not found!");
            }
        }
    }

    void *base = get_module_base("libcocos2dcpp.so");
    if (!base) {
        LOGE("libcocos2dcpp.so still not found!");
        return;
    }
    LOGI("libcocos2dcpp.so base: %p", base);

    if (plt_hook(base, "__android_log_print", hook_android_log_print, (void **)&orig_android_log_print) == 0)
        LOGI("Hooked __android_log_print");
    if (plt_hook(base, "connect", hook_connect, (void **)&orig_connect) == 0)
        LOGI("Hooked connect");
    if (plt_hook(base, "SSL_CTX_set_verify", hook_SSL_CTX_set_verify, (void **)&orig_SSL_CTX_set_verify) == 0)
        LOGI("Hooked SSL_CTX_set_verify");
    if (plt_hook(base, "X509_verify_cert", hook_X509_verify_cert, (void **)&orig_X509_verify_cert) == 0)
        LOGI("Hooked X509_verify_cert");
    if (plt_hook(base, "SSL_read", hook_SSL_read, (void **)&orig_SSL_read) == 0)
        LOGI("Hooked SSL_read");
    if (plt_hook(base, "SSL_write", hook_SSL_write, (void **)&orig_SSL_write) == 0)
        LOGI("Hooked SSL_write");
    if (plt_hook(base, "send", hook_send, (void **)&orig_send) == 0)
        LOGI("Hooked send");
    if (plt_hook(base, "recv", hook_recv, (void **)&orig_recv) == 0)
        LOGI("Hooked recv");
    if (plt_hook(base, "open", hook_open, (void **)&orig_open) == 0)
        LOGI("Hooked open");
    if (plt_hook(base, "fopen", hook_fopen, (void **)&orig_fopen) == 0)
        LOGI("Hooked fopen");
    if (plt_hook(base, "dlopen", hook_dlopen, (void **)&orig_dlopen) == 0)
        LOGI("Hooked dlopen");
    if (plt_hook(base, "getaddrinfo", hook_getaddrinfo, (void **)&orig_getaddrinfo) == 0)
        LOGI("Hooked getaddrinfo");
    if (plt_hook(base, "glEnable", hook_glEnable, (void **)&orig_glEnable) == 0)
        LOGI("Hooked glEnable");
    if (plt_hook(base, "glDisable", hook_glDisable, (void **)&orig_glDisable) == 0)
        LOGI("Hooked glDisable");
    if (plt_hook(base, "glDepthMask", hook_glDepthMask, (void **)&orig_glDepthMask) == 0)
        LOGI("Hooked glDepthMask");
    if (plt_hook(base, "glDepthFunc", hook_glDepthFunc, (void **)&orig_glDepthFunc) == 0)
        LOGI("Hooked glDepthFunc");
    if (plt_hook(base, "glBlendFunc", hook_glBlendFunc, (void **)&orig_glBlendFunc) == 0)
        LOGI("Hooked glBlendFunc");

    g_hooks_installed = 1;
    LOGI("=== PLT Hooks installed (17 hooks) ===");
}

JNIEXPORT jint JNI_OnLoad(JavaVM *vm, void *reserved) {
    LOGI("=== MoliLog JNI_OnLoad ===");
    g_jvm = vm;

    JNIEnv *env = NULL;
    if ((*vm)->GetEnv(vm, (void **)&env, JNI_VERSION_1_6) != 0) {
        LOGE("GetEnv failed");
        return JNI_ERR;
    }

    jclass cls = (*env)->FindClass(env, "low/moe/MoliLogOverlay");
    if (cls) {
        JNINativeMethod methods[] = {
            {"nativeInstallHooks", "()V", (void *)Java_low_moe_MoliLogOverlay_nativeInstallHooks},
            {"nativeSetWallhack", "(Z)V", (void *)Java_low_moe_MoliLogOverlay_nativeSetWallhack},
            {"nativeSetPureJudge", "(Z)V", (void *)Java_low_moe_MoliLogOverlay_nativeSetPureJudge},
            {"nativeSetScreenSize", "(II)V", (void *)Java_low_moe_MoliLogOverlay_nativeSetScreenSize},
        };
        if ((*env)->RegisterNatives(env, cls, methods, 4) != 0) {
            LOGE("RegisterNatives failed");
        } else {
            LOGI("nativeInstallHooks registered");
        }

        g_overlay_class = (*env)->NewGlobalRef(env, cls);
        g_append_log_method = (*env)->GetStaticMethodID(env, cls, "appendLog", "(Ljava/lang/String;)V");
        if (g_append_log_method) {
            LOGI("appendLog method found in JNI_OnLoad");
        } else {
            LOGW("appendLog method not found in JNI_OnLoad (will retry in nativeInstallHooks)");
            (*env)->ExceptionClear(env);
        }
    } else {
        LOGW("MoliLogOverlay class not found in JNI_OnLoad (will retry later)");
        (*env)->ExceptionClear(env);
    }

    LOGI("=== MoliLog JNI_OnLoad done (hooks deferred) ===");
    return JNI_VERSION_1_6;
}
