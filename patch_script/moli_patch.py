#!/usr/bin/env python3

import glob
import os
import re
import shutil
import struct
import subprocess
import sys

try:
    import yaml
except ImportError:
    subprocess.run([sys.executable, "-m", "pip", "install", "pyyaml"], check=True)
    import yaml

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
TOOLS_DIR = os.path.dirname(SCRIPT_DIR)
PROJECT_ROOT = os.path.dirname(TOOLS_DIR)
MOLI_LOG_DIR = os.path.join(SCRIPT_DIR, "moli_log")
if not os.path.isdir(MOLI_LOG_DIR):
    MOLI_LOG_DIR = os.path.join(TOOLS_DIR, "moli_log")
LIB_DIR = os.path.join(SCRIPT_DIR, "lib")
if not os.path.isdir(LIB_DIR):
    LIB_DIR = os.path.join(TOOLS_DIR)
BUILD_TOOLS_DIR = os.path.join(SCRIPT_DIR, "build-tools")
if not os.path.isdir(BUILD_TOOLS_DIR):
    BUILD_TOOLS_DIR = os.path.join(TOOLS_DIR, "build-tools")

_COLOR_ENABLED = False
_PROGRESS_ENABLED = False

_C = {
    'reset': '\033[0m', 'bold': '\033[1m', 'dim': '\033[2m',
    'red': '\033[31m', 'green': '\033[32m', 'yellow': '\033[33m',
    'cyan': '\033[36m', 'white': '\033[37m',
}


def _supports_color():
    if sys.platform == 'win32':
        try:
            import ctypes
            kernel32 = ctypes.windll.kernel32
            handle = kernel32.GetStdHandle(-11)
            mode = ctypes.c_ulong()
            if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
                return (mode.value & 0x0004) != 0
        except Exception:
            pass
        return False
    return hasattr(sys.stdout, 'isatty') and sys.stdout.isatty()


def _supports_unicode():
    if sys.platform == 'win32':
        try:
            import ctypes
            return ctypes.windll.kernel32.GetConsoleOutputCP() == 65001
        except Exception:
            return False
    return True


def init_ui(cfg):
    global _COLOR_ENABLED, _PROGRESS_ENABLED
    ui_cfg = cfg.get('ui', {})
    _COLOR_ENABLED = ui_cfg.get('color', True) and _supports_color()
    _PROGRESS_ENABLED = ui_cfg.get('progress', True)


def c(color, text):
    if _COLOR_ENABLED and color in _C:
        return f"{_C[color]}{text}{_C['reset']}"
    return text


def log_info(msg):
    print(f"  {c('cyan', 'INFO')} {msg}")


def log_ok(msg):
    print(f"  {c('green', '  OK')} {msg}")


def log_warn(msg):
    print(f"  {c('yellow', 'WARN')} {msg}")


def log_error(msg):
    print(f"  {c('red', 'FAIL')} {msg}")


def log_detail(msg):
    print(f"  {c('dim', '  ..')} {msg}")


def print_progress_bar(current, total, width=30):
    if not _PROGRESS_ENABLED:
        return
    fill = '\u2588' if _supports_unicode() else '#'
    empty = '\u2591' if _supports_unicode() else '-'
    pct = current / total
    filled = int(width * pct)
    bar = fill * filled + empty * (width - filled)
    sys.stdout.write(f"\r  {c('cyan', bar)} {pct * 100:5.1f}%")
    sys.stdout.flush()
    if current == total:
        sys.stdout.write('\n')
        sys.stdout.flush()


def load_config():
    config_path = os.path.join(SCRIPT_DIR, "config.yaml")
    if not os.path.exists(config_path):
        log_error(f"配置文件不存在 {config_path}")
        sys.exit(1)
    with open(config_path, 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)


def resolve_path(path):
    if os.path.isabs(path):
        return path
    return os.path.join(SCRIPT_DIR, path)


def validate_config(cfg):
    api_host = cfg['server']['api_host']
    auth_host = cfg['server']['auth_host']

    if len(api_host.encode()) > 19:
        log_error(f"api_host 长度超过 19 字节: '{api_host}' ({len(api_host.encode())} bytes)")
        sys.exit(1)
    if len(auth_host.encode()) > 14:
        log_error(f"auth_host 长度超过 14 字节: '{auth_host}' ({len(auth_host.encode())} bytes)")
        sys.exit(1)

    input_apk = resolve_path(cfg['input_apk'])
    if not os.path.exists(input_apk):
        log_error(f"输入 APK 不存在: {input_apk}")
        sys.exit(1)

    keystore = resolve_path(cfg['signing']['keystore'])
    if not os.path.exists(keystore):
        log_error(f"签名密钥库不存在: {keystore}")
        sys.exit(1)

    build_mode = cfg['moli_log']['build_mode']
    if build_mode not in ('prebuilt', 'build'):
        log_error(f"build_mode 必须为 'prebuilt' 或 'build': '{build_mode}'")
        sys.exit(1)

    if build_mode == 'build':
        ndk_path = cfg['moli_log'].get('ndk_path', '')
        if not ndk_path or not os.path.exists(ndk_path):
            log_error(f"NDK 路径不存在: {ndk_path}")
            sys.exit(1)

    android_jar = cfg['moli_log'].get('android_jar', '')
    if not os.path.isabs(android_jar):
        android_jar = os.path.join(SCRIPT_DIR, android_jar)
    if not os.path.exists(android_jar):
        log_error(f"android.jar 不存在: {android_jar}")
        sys.exit(1)

    if build_mode == 'prebuilt':
        prebuilt_so = os.path.join(MOLI_LOG_DIR, "prebuilt", "arm64-v8a", "libmoli_log.so")
        if not os.path.exists(prebuilt_so):
            prebuilt_so = os.path.join(MOLI_LOG_DIR, "libs", "arm64-v8a", "libmoli_log.so")
        if not os.path.exists(prebuilt_so):
            log_error(f"预编译 SO 不存在: {prebuilt_so}")
            sys.exit(1)


def find_symbol(data, ei_class, symbol_name):
    if ei_class == 2:
        e_shoff = struct.unpack_from('<Q', data, 0x28)[0]
        e_shentsize = struct.unpack_from('<H', data, 0x3A)[0]
        e_shnum = struct.unpack_from('<H', data, 0x3C)[0]
        e_shstrndx = struct.unpack_from('<H', data, 0x3E)[0]
    else:
        e_shoff = struct.unpack_from('<I', data, 0x20)[0]
        e_shentsize = struct.unpack_from('<H', data, 0x2E)[0]
        e_shnum = struct.unpack_from('<H', data, 0x30)[0]
        e_shstrndx = struct.unpack_from('<H', data, 0x32)[0]

    if ei_class == 2:
        shstr_off = e_shoff + e_shstrndx * e_shentsize
        shstr_offset = struct.unpack_from('<Q', data, shstr_off + 0x18)[0]
        shstr_size = struct.unpack_from('<Q', data, shstr_off + 0x20)[0]
    else:
        shstr_off = e_shoff + e_shstrndx * e_shentsize
        shstr_offset = struct.unpack_from('<I', data, shstr_off + 0x10)[0]
        shstr_size = struct.unpack_from('<I', data, shstr_off + 0x14)[0]

    shstrtab = data[shstr_offset:shstr_offset + shstr_size]

    dynsym_offset = dynsym_size = dynstr_offset = dynstr_size = 0
    for i in range(e_shnum):
        sh_off = e_shoff + i * e_shentsize
        sh_name_idx = struct.unpack_from('<I', data, sh_off)[0]
        sh_link = struct.unpack_from('<I', data, sh_off + 0x28 if ei_class == 2 else sh_off + 0x18)[0]

        name_end = shstrtab.find(b'\x00', sh_name_idx)
        name = shstrtab[sh_name_idx:name_end].decode('ascii', errors='replace')

        if name == '.dynsym':
            if ei_class == 2:
                dynsym_offset = struct.unpack_from('<Q', data, sh_off + 0x18)[0]
                dynsym_size = struct.unpack_from('<Q', data, sh_off + 0x20)[0]
                link_sh_off = e_shoff + sh_link * e_shentsize
                dynstr_offset = struct.unpack_from('<Q', data, link_sh_off + 0x18)[0]
                dynstr_size = struct.unpack_from('<Q', data, link_sh_off + 0x20)[0]
            else:
                dynsym_offset = struct.unpack_from('<I', data, sh_off + 0x10)[0]
                dynsym_size = struct.unpack_from('<I', data, sh_off + 0x14)[0]
                link_sh_off = e_shoff + sh_link * e_shentsize
                dynstr_offset = struct.unpack_from('<I', data, link_sh_off + 0x10)[0]
                dynstr_size = struct.unpack_from('<I', data, link_sh_off + 0x14)[0]

    if not dynsym_offset:
        return None

    dynstr = data[dynstr_offset:dynstr_offset + dynstr_size]
    entry_size = 24 if ei_class == 2 else 16
    num_syms = dynsym_size // entry_size

    for i in range(num_syms):
        sym_off = dynsym_offset + i * entry_size
        st_name = struct.unpack_from('<I', data, sym_off)[0]
        if ei_class == 2:
            st_value = struct.unpack_from('<Q', data, sym_off + 8)[0]
        else:
            st_value = struct.unpack_from('<I', data, sym_off + 4)[0]

        name_end = dynstr.find(b'\x00', st_name)
        name = dynstr[st_name:name_end].decode('ascii', errors='replace')

        if name == symbol_name:
            return st_value

    return None


def run_cmd(cmd, cwd=None):
    result = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd)
    if result.returncode != 0:
        log_error(f"命令失败: {' '.join(str(c) for c in cmd)}")
        if result.stdout.strip():
            log_detail(f"stdout: {result.stdout[:500]}")
        if result.stderr.strip():
            log_detail(f"stderr: {result.stderr[:500]}")
        sys.exit(1)
    return result


WORK_DIR = ""
DECODED_DIR = ""


def init_paths(cfg):
    global WORK_DIR, DECODED_DIR
    WORK_DIR = os.path.join(SCRIPT_DIR, "work")
    DECODED_DIR = os.path.join(WORK_DIR, "Arcaea_decoded")


def phase1_prepare(cfg):
    os.makedirs(WORK_DIR, exist_ok=True)
    if os.path.exists(DECODED_DIR):
        shutil.rmtree(DECODED_DIR)
    input_apk = resolve_path(cfg['input_apk'])
    apktool = os.path.join(LIB_DIR, "apktool.jar")
    log_detail(f"反编译: {os.path.basename(input_apk)}")
    run_cmd(["java", "-jar", apktool, "d", input_apk, "-o", DECODED_DIR, "-f"])


def phase2_binary_patch(cfg):
    api_host = cfg['server']['api_host']
    auth_host = cfg['server']['auth_host']

    so_paths = [os.path.join(DECODED_DIR, "lib", "arm64-v8a", "libcocos2dcpp.so")]
    armeabi_so = os.path.join(DECODED_DIR, "lib", "armeabi-v7a", "libcocos2dcpp.so")
    if os.path.exists(armeabi_so):
        so_paths.append(armeabi_so)

    url_replacements = {
        b'arcapi-v3.lowiro.com': api_host.encode() + b'\x00' * (20 - len(api_host.encode())),
        b'auth.lowiro.com': auth_host.encode() + b'\x00' * (15 - len(auth_host.encode())),
        b'arcaea.lowiro.com': auth_host.encode() + b'\x00' * (17 - len(auth_host.encode())),
    }

    for so_path in so_paths:
        with open(so_path, 'rb') as f:
            data = bytearray(f.read())

        for old, new in url_replacements.items():
            assert len(old) == len(new), f"URL 长度不匹配: {len(old)} != {len(new)}"
            count = data.count(old)
            if count > 0:
                data = bytearray(data.replace(old, new))
                log_ok(f"URL 替换: {old.decode()} -> {api_host} ({count} 处)")

        ei_class = data[4]
        is_arm64 = (ei_class == 2)
        arch = 'arm64-v8a' if is_arm64 else 'armeabi-v7a'

        if is_arm64:
            ret_bytes = b'\xC0\x03\x5F\xD6'
            return_success = b'\x20\x00\x80\x52' + ret_bytes
        else:
            ret_bytes = b'\x1E\xFF\x2F\xE1'
            return_success = b'\x01\x00\xA0\xE3' + ret_bytes

        for sym_name in ['SSL_CTX_set_verify', 'SSL_set_verify']:
            addr = find_symbol(data, ei_class, sym_name)
            if addr is None:
                log_warn(f"[{arch}] {sym_name}: 未找到")
                continue
            current = bytes(data[addr:addr + 4])
            if current == ret_bytes:
                log_detail(f"[{arch}] {sym_name} @ 0x{addr:X}: 已 patch")
                continue
            data[addr:addr + 4] = ret_bytes
            log_ok(f"[{arch}] {sym_name} @ 0x{addr:X}: patch -> RET")

        for sym_name in ['X509_verify_cert']:
            addr = find_symbol(data, ei_class, sym_name)
            if addr is None:
                log_warn(f"[{arch}] {sym_name}: 未找到")
                continue
            patch_len = len(return_success)
            current = bytes(data[addr:addr + patch_len])
            if current == return_success:
                log_detail(f"[{arch}] {sym_name} @ 0x{addr:X}: 已 patch")
                continue
            data[addr:addr + patch_len] = return_success
            log_ok(f"[{arch}] {sym_name} @ 0x{addr:X}: patch -> return 1")

        with open(so_path, 'wb') as f:
            f.write(data)


def phase3_moli_log_native(cfg):
    build_mode = cfg['moli_log']['build_mode']
    dst = os.path.join(DECODED_DIR, "lib", "arm64-v8a", "libmoli_log.so")

    if build_mode == 'prebuilt':
        src = os.path.join(MOLI_LOG_DIR, "prebuilt", "arm64-v8a", "libmoli_log.so")
        if not os.path.exists(src):
            src = os.path.join(MOLI_LOG_DIR, "libs", "arm64-v8a", "libmoli_log.so")
        shutil.copy2(src, dst)
        log_detail(f"复制预编译 SO: {os.path.basename(src)}")
    else:
        ndk_path = cfg['moli_log']['ndk_path']
        ndk_build = os.path.join(ndk_path, "ndk-build.cmd")
        run_cmd([
            ndk_build,
            f"NDK_PROJECT_PATH={MOLI_LOG_DIR}",
            f"APP_BUILD_SCRIPT={os.path.join(MOLI_LOG_DIR, 'Android.mk')}",
            f"NDK_APPLICATION_MK={os.path.join(MOLI_LOG_DIR, 'Application.mk')}",
            "-j4",
        ])
        src = os.path.join(MOLI_LOG_DIR, "libs", "arm64-v8a", "libmoli_log.so")
        shutil.copy2(src, dst)
        log_detail(f"编译并复制: {os.path.basename(src)}")


def phase4_moli_log_java(cfg):
    moli_log_dir = MOLI_LOG_DIR
    overlay_cfg = cfg.get('overlay', {})
    android_jar = cfg['moli_log']['android_jar']

    for d in ["build", "dex_out", "smali_out"]:
        p = os.path.join(moli_log_dir, d)
        if os.path.exists(p):
            shutil.rmtree(p)

    java_src = os.path.join(moli_log_dir, "MoliLogOverlay.java")
    with open(java_src, 'r', encoding='utf-8') as f:
        java_content = f.read()

    collapsed_size = overlay_cfg.get('collapsed_size', 64)
    expanded_width = overlay_cfg.get('expanded_width', 360)
    expanded_height = overlay_cfg.get('expanded_height', 280)
    log_text_size = overlay_cfg.get('log_text_size', 10)
    title_text_size = overlay_cfg.get('title_text_size', 18)
    button_text_size = overlay_cfg.get('button_text_size', 14)
    max_lines = overlay_cfg.get('max_lines', 500)

    java_content = java_content.replace('dp(64), dp(64),', f'dp({collapsed_size}), dp({collapsed_size}),')
    java_content = java_content.replace('layoutParams.width = dp(64)', f'layoutParams.width = dp({collapsed_size})')
    java_content = java_content.replace('layoutParams.height = dp(64)', f'layoutParams.height = dp({collapsed_size})')
    java_content = java_content.replace('layoutParams.width = dp(360)', f'layoutParams.width = dp({expanded_width})')
    java_content = java_content.replace('layoutParams.height = dp(280)', f'layoutParams.height = dp({expanded_height})')
    java_content = java_content.replace('logTextView.setTextSize(10)', f'logTextView.setTextSize({log_text_size})')
    java_content = java_content.replace('title.setTextSize(18)', f'title.setTextSize({title_text_size})')
    java_content = java_content.replace('clearBtn.setTextSize(14)', f'clearBtn.setTextSize({button_text_size})')
    java_content = java_content.replace('MAX_LINES = 500', f'MAX_LINES = {max_lines}')

    colors_cfg = overlay_cfg.get('colors', {})
    color_map = {
        'COLOR_NET': colors_cfg.get('net', '0xFF00FFFF'),
        'COLOR_SSL': colors_cfg.get('ssl', '0xFFFFFF00'),
        'COLOR_JNI': colors_cfg.get('jni', '0xFFFF00FF'),
        'COLOR_MOD': colors_cfg.get('mod', '0xFF00FF00'),
        'COLOR_ACT': colors_cfg.get('act', '0xFF3399FF'),
        'COLOR_SYSTEM': colors_cfg.get('system', '0xFFFFFFFF'),
        'COLOR_ERROR': colors_cfg.get('error', '0xFFFF4444'),
    }
    for field, value in color_map.items():
        pattern = re.compile(rf'({field}\s*=\s*)0x[0-9A-Fa-f]+')
        java_content = pattern.sub(rf'\g<1>{value}', java_content)

    target_ip = cfg['server'].get('api_host', '192.168.10.3')
    java_content = java_content.replace('targetServerIp = "192.168.10.3"',
                                        f'targetServerIp = "{target_ip}"')

    tmp_java = os.path.join(moli_log_dir, "build_tmp", "MoliLogOverlay.java")
    os.makedirs(os.path.dirname(tmp_java), exist_ok=True)
    with open(tmp_java, 'w', encoding='utf-8') as f:
        f.write(java_content)

    build_dir = os.path.join(moli_log_dir, "build")
    os.makedirs(build_dir, exist_ok=True)

    run_cmd([
        "javac", "-source", "1.8", "-target", "1.8",
        "-bootclasspath", android_jar,
        "-cp", os.path.join(moli_log_dir, "stubs"),
        "-d", build_dir,
        os.path.join(moli_log_dir, "stubs", "low", "moe", "AppActivity.java"),
        os.path.join(moli_log_dir, "stubs", "low", "moe", "MoliTrustManager.java"),
        tmp_java,
    ])

    class_build_dir = os.path.join(build_dir, "low", "moe")
    class_files = glob.glob(os.path.join(class_build_dir, "*.class"))
    if not class_files:
        log_error("未找到编译输出的 .class 文件")
        sys.exit(1)

    dex_out = os.path.join(moli_log_dir, "dex_out")
    os.makedirs(dex_out, exist_ok=True)
    d8_jar = os.path.join(BUILD_TOOLS_DIR, "android-14", "lib", "d8.jar")
    run_cmd([
        "java", "-cp", d8_jar,
        "com.android.tools.r8.D8",
        "--output", dex_out,
    ] + class_files)

    smali_out = os.path.join(moli_log_dir, "smali_out")
    baksmali_jar = os.path.join(LIB_DIR, "baksmali.jar")
    run_cmd([
        "java", "-jar", baksmali_jar,
        "disassemble",
        os.path.join(dex_out, "classes.dex"),
        "-o", smali_out,
    ])

    src_dir = os.path.join(smali_out, "low", "moe")
    dst_dir = os.path.join(DECODED_DIR, "smali_classes2", "low", "moe")
    os.makedirs(dst_dir, exist_ok=True)

    copied = 0
    for f in os.listdir(src_dir):
        if (f.startswith("MoliLogOverlay") or f.startswith("MoliTrustManager")) and f.endswith(".smali"):
            shutil.copy2(os.path.join(src_dir, f), os.path.join(dst_dir, f))
            copied += 1

    log_ok(f"复制 {copied} 个 MoliLog/MoliTrustManager smali 文件")
    shutil.rmtree(os.path.join(moli_log_dir, "build_tmp"), ignore_errors=True)


def phase5_smali_inject(cfg):
    _patch_manifest(cfg)
    _patch_app_activity()
    _patch_app_activity_inner()
    _patch_purchase_handler()
    _patch_multiplayer_manager()
    _patch_motion_manager()
    _patch_achievement_manager()
    _patch_cocos2dx_http()
    _copy_icon()
    _replace_app_icon(cfg)


def _patch_manifest(cfg):
    manifest = os.path.join(DECODED_DIR, "AndroidManifest.xml")
    with open(manifest, 'r', encoding='utf-8') as f:
        content = f.read()

    if 'SYSTEM_ALERT_WINDOW' not in content:
        content = content.replace(
            '<uses-permission android:name="android.permission.INTERNET"/>',
            '<uses-permission android:name="android.permission.INTERNET"/>\n    <uses-permission android:name="android.permission.SYSTEM_ALERT_WINDOW"/>'
        )

    new_pkg = cfg.get('package', {}).get('name', 'moe.moli.arc')
    content = re.sub(r'package="[^"]+"', f'package="{new_pkg}"', content, count=1)

    with open(manifest, 'w', encoding='utf-8') as f:
        f.write(content)
    log_ok(f"Package name set to: {new_pkg}")


def _patch_app_activity():
    smali_path = os.path.join(DECODED_DIR, "smali_classes2", "low", "moe", "AppActivity.smali")
    with open(smali_path, 'r', encoding='utf-8') as f:
        content = f.read()

    content = _fix_smali_registers(content)

    old_init = '    invoke-super {p0, p1}, Lorg/cocos2dx/lib/Cocos2dxActivity;->onCreate(Landroid/os/Bundle;)V'
    new_init = old_init + '''

    const-string v{FREE1}, "moli_log"
    invoke-static/range {v{FREE1} .. v{FREE1}}, Ljava/lang/System;->loadLibrary(Ljava/lang/String;)V
    invoke-static {}, Llow/moe/MoliLogOverlay;->showOpenSourceDialogIfNeeded()V
    invoke-static {}, Llow/moe/MoliLogOverlay;->init()V
    invoke-static {}, Llow/moe/MoliLogOverlay;->installHooks()V
'''
    content = content.replace(old_init, new_init, 1)

    lifecycle_methods = {
        'onCreate': '[ACT] onCreate',
        'onResume': '[ACT] onResume',
        'onPause': '[ACT] onPause',
        'onDestroy': '[ACT] onDestroy',
        'onStart': '[ACT] onStart',
        'onStop': '[ACT] onStop',
    }

    for method_name, log_msg in lifecycle_methods.items():
        if method_name == 'onCreate':
            pattern = r'\.method\s+(?:public|protected)\s+' + re.escape(method_name) + r'\(Landroid/os/Bundle;\)V\s*\n\s*\.locals\s+\d+\n'
        else:
            pattern = r'\.method\s+(?:public|protected)\s+' + re.escape(method_name) + r'\(\)V\s*\n\s*\.locals\s+\d+\n'

        m = re.search(pattern, content)
        if m:
            inject = f'''    const-string v{{FREE1}}, "{log_msg}"
    invoke-static/range {{v{{FREE1}} .. v{{FREE1}}}}, Llow/moe/MoliLogOverlay;->appendLog(Ljava/lang/String;)V
'''
            content = content.replace(m.group(0), m.group(0) + inject, 1)

    pattern = r'\.method\s+public\s+onWindowFocusChanged\(Z\)V\s*\n\s*\.locals\s+\d+\n'
    m = re.search(pattern, content)
    if m:
        inject = '''    const-string v{FREE1}, "[ACT] onWindowFocusChanged("
    move/from16 v{FREE2}, p1
    invoke-static/range {v{FREE1} .. v{FREE2}}, Llow/moe/MoliLogOverlay;->appendLogWithBool(Ljava/lang/String;Z)V
'''
        content = content.replace(m.group(0), m.group(0) + inject, 1)

    jni_no_arg = [
        ('setStateStart', 'invoke-direct'),
        ('setStateStop', 'invoke-direct'),
        ('nativeDestroy', 'invoke-virtual'),
        ('nativePause', 'invoke-virtual'),
        ('nativeResume', 'invoke-virtual'),
        ('initJVMAnalytics', 'invoke-virtual'),
        ('initJVMPlatformUtils', 'invoke-virtual'),
        ('notifyNativeStartupComplete', 'invoke-virtual'),
        ('pollForMultiplayerInvites', 'invoke-virtual'),
    ]

    for method_name, invoke_type in jni_no_arg:
        log_msg = f'[JNI] {method_name}()'
        pattern = re.escape(invoke_type) + r'\s+\{[^}]+\},\s*Llow/moe/AppActivity;->' + re.escape(method_name) + r'\(\)V'
        for m in re.finditer(pattern, content):
            invoke_line = m.group(0)
            inject = f'''    const-string v{{FREE1}}, "{log_msg}"
    invoke-static/range {{v{{FREE1}} .. v{{FREE1}}}}, Llow/moe/MoliLogOverlay;->appendLog(Ljava/lang/String;)V
'''
            content = content.replace(invoke_line, inject + invoke_line, 1)

    jni_string_arg = [
        ('setAppVersion', '[JNI] setAppVersion('),
        ('setDeviceId', '[JNI] setDeviceId('),
        ('finishWaitingAndSetOauthToken', '[JNI] finishWaitingAndSetOauthToken('),
        ('notifyFcmTokenUpdateNative', '[JNI] notifyFcmTokenUpdateNative('),
        ('parseRoomCodeFromShareToken', '[JNI] parseRoomCodeFromShareToken('),
    ]

    for method_name, log_msg in jni_string_arg:
        pattern = r'invoke-virtual\s+\{([^}]+)\},\s*Llow/moe/AppActivity;->' + re.escape(method_name) + r'\(Ljava/lang/String;\)V'
        for m in re.finditer(pattern, content):
            regs = [r.strip() for r in m.group(1).split(',')]
            arg_reg = regs[1] if len(regs) >= 2 else 'p1'
            invoke_line = m.group(0)
            inject = f'''    const-string v{{FREE1}}, "{log_msg}"
    move-object/from16 v{{FREE2}}, {arg_reg}
    invoke-static/range {{v{{FREE1}} .. v{{FREE2}}}}, Llow/moe/MoliLogOverlay;->appendLogWithArg(Ljava/lang/String;Ljava/lang/String;)V
'''
            content = content.replace(invoke_line, inject + invoke_line, 1)

    spoof_injects = [
        ('Llow/moe/AppActivity;->setDeviceId(Ljava/lang/String;)V', 'getSpoofedDeviceId', 'spoof_dev'),
        ('Llow/moe/AppActivity;->setAppVersion(Ljava/lang/String;)V', 'getSpoofedAppVersion', 'spoof_ver'),
    ]

    for target_invoke, getter, label in spoof_injects:
        pattern = r'invoke-virtual\s+\{([^}]+)\},\s*' + re.escape(target_invoke)
        for m in re.finditer(pattern, content):
            regs = [r.strip() for r in m.group(1).split(',')]
            if len(regs) >= 2:
                arg_reg = regs[1]
                spoof_code = f'''    invoke-static {{}}, Llow/moe/MoliLogOverlay;->{getter}()Ljava/lang/String;
    move-result-object v{{FREE1}}
    if-eqz v{{FREE1}}, :{label}
    move-object {arg_reg}, v{{FREE1}}
    :{label}
'''
                invoke_line = m.group(0)
                content = content.replace(invoke_line, spoof_code + invoke_line, 1)

    jni_bool_arg = [
        ('finishWaitingAndThrowOauthError', '[JNI] finishWaitingAndThrowOauthError('),
    ]

    for method_name, log_msg in jni_bool_arg:
        pattern = r'invoke-virtual\s+\{([^}]+)\},\s*Llow/moe/AppActivity;->' + re.escape(method_name) + r'\(Z\)V'
        for m in re.finditer(pattern, content):
            regs = [r.strip() for r in m.group(1).split(',')]
            arg_reg = regs[1] if len(regs) >= 2 else 'p1'
            invoke_line = m.group(0)
            inject = f'''    const-string v{{FREE1}}, "{log_msg}"
    move/from16 v{{FREE2}}, {arg_reg}
    invoke-static/range {{v{{FREE1}} .. v{{FREE2}}}}, Llow/moe/MoliLogOverlay;->appendLogWithBool(Ljava/lang/String;Z)V
'''
            content = content.replace(invoke_line, inject + invoke_line, 1)

    jni_int_arg = [
        ('setAndroidAudioProperties', '[JNI] setAndroidAudioProperties('),
    ]

    for method_name, log_msg in jni_int_arg:
        pattern = r'invoke-virtual\s+\{([^}]+)\},\s*Llow/moe/AppActivity;->' + re.escape(method_name) + r'\(IIZ\)V'
        for m in re.finditer(pattern, content):
            regs = [r.strip() for r in m.group(1).split(',')]
            arg_reg = regs[1] if len(regs) >= 2 else 'p1'
            invoke_line = m.group(0)
            inject = f'''    const-string v{{FREE1}}, "{log_msg}"
    move/from16 v{{FREE2}}, {arg_reg}
    invoke-static/range {{v{{FREE1}} .. v{{FREE2}}}}, Llow/moe/MoliLogOverlay;->appendLogWithInt(Ljava/lang/String;I)V
'''
            content = content.replace(invoke_line, inject + invoke_line, 1)

    with open(smali_path, 'w', encoding='utf-8') as f:
        f.write(_resolve_free_regs(content))

    # Process AppActivity inner classes for OAuth Token capture
    inner_pattern = os.path.join(DECODED_DIR, "smali_classes2", "low", "moe", "AppActivity$*.smali")
    for inner_file in glob.glob(inner_pattern):
        with open(inner_file, 'r', encoding='utf-8') as f:
            inner_content = f.read()

        if 'finishWaitingAndSetOauthToken' not in inner_content:
            continue

        inner_content = _fix_smali_registers(inner_content)

        pattern = r'invoke-virtual\s+\{([^}]+)\},\s*Llow/moe/AppActivity;->finishWaitingAndSetOauthToken\(Ljava/lang/String;\)V'
        for m in re.finditer(pattern, inner_content):
            regs = [r.strip() for r in m.group(1).split(',')]
            arg_reg = regs[1] if len(regs) >= 2 else 'p1'
            invoke_line = m.group(0)
            inject = f'''    const-string v{{FREE1}}, "[JNI] finishWaitingAndSetOauthToken("
    move-object/from16 v{{FREE2}}, {arg_reg}
    invoke-static/range {{v{{FREE1}} .. v{{FREE2}}}}, Llow/moe/MoliLogOverlay;->appendLogWithArg(Ljava/lang/String;Ljava/lang/String;)V
'''
            inner_content = inner_content.replace(invoke_line, inject + invoke_line, 1)
            print(f"  [OK] OAuth Token logging injected in {os.path.basename(inner_file)}")

        with open(inner_file, 'w', encoding='utf-8') as f:
            f.write(_resolve_free_regs(inner_content))


def _patch_purchase_handler():
    smali_dir = os.path.join(DECODED_DIR, "smali_classes2", "low", "moe")
    ph_files = glob.glob(os.path.join(smali_dir, "PurchaseHandler*.smali"))
    ph_main = os.path.join(smali_dir, "PurchaseHandler.smali")

    ph_no_arg = [
        ('initJVMPurchaseManager()V', '[JNI] initJVMPurchaseManager()'),
        ('notifyPurchaseCancelled()V', '[JNI] notifyPurchaseCancelled()'),
        ('notifyPurchaseDeferred()V', '[JNI] notifyPurchaseDeferred()'),
        ('notifyPurchaseFailed()V', '[JNI] notifyPurchaseFailed()'),
        ('notifyPurchaseNeedsComplete()V', '[JNI] notifyPurchaseNeedsComplete()'),
        ('notifyQueryPurchasesFailed()V', '[JNI] notifyQueryPurchasesFailed()'),
    ]

    ph_multi_arg = [
        ('notifyPurchaseSuccess(Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;)V', '[JNI] notifyPurchaseSuccess(...)'),
        ('notifyQueryPurchasesComplete([Ljava/lang/String;[Ljava/lang/String;[Ljava/lang/String;)V', '[JNI] notifyQueryPurchasesComplete(...)'),
        ('setIAPPrices(Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;)V', '[JNI] setIAPPrices(...)'),
    ]

    ph_int_arg = [
        ('setBillingStatus(I)V', '[JNI] setBillingStatus('),
    ]

    for ph_file in ph_files:
        with open(ph_file, 'r', encoding='utf-8') as f:
            content = f.read()

        content = _fix_smali_registers(content)

        for sig, log_msg in ph_no_arg:
            pattern = r'(invoke-virtual\s+\{[^}]+\},\s*Llow/moe/PurchaseHandler;->' + re.escape(sig.split('(')[0]) + r'\()'
            for m in re.finditer(pattern, content):
                invoke_line = m.group(0)
                inject = f'''    const-string v{{FREE1}}, "{log_msg}"
    invoke-static/range {{v{{FREE1}} .. v{{FREE1}}}}, Llow/moe/MoliLogOverlay;->appendLog(Ljava/lang/String;)V
'''
                content = content.replace(invoke_line, inject + invoke_line, 1)

        if ph_file == ph_main:
            pattern = r'invoke-virtual\s+\{([^}]+)\},\s*Llow/moe/PurchaseHandler;->initJVMPurchaseManager\('
            for m in re.finditer(pattern, content):
                registers = [r.strip() for r in m.group(1).split(',')]
                if registers:
                    this_reg = registers[0]
                    inject = f'''    invoke-static/range {{{this_reg} .. {this_reg}}}, Llow/moe/MoliLogOverlay;->setPurchaseHandler(Ljava/lang/Object;)V
'''
                    invoke_line = m.group(0)
                    full_line_start = content.index(invoke_line)
                    full_line_end = content.index('\n', full_line_start)
                    full_invoke_line = content[full_line_start:full_line_end]
                    content = content.replace(full_invoke_line, full_invoke_line + '\n' + inject, 1)

        for sig, log_msg in ph_multi_arg:
            method_name = sig.split('(')[0]
            pattern = r'(invoke-virtual\s+\{[^}]+\},\s*Llow/moe/PurchaseHandler;->' + re.escape(method_name) + r'\()'
            for m in re.finditer(pattern, content):
                invoke_line = m.group(0)
                inject = f'''    const-string v{{FREE1}}, "{log_msg}"
    invoke-static/range {{v{{FREE1}} .. v{{FREE1}}}}, Llow/moe/MoliLogOverlay;->appendLog(Ljava/lang/String;)V
'''
                content = content.replace(invoke_line, inject + invoke_line, 1)

        for sig, log_msg in ph_int_arg:
            method_name = sig.split('(')[0]
            pattern = r'invoke-virtual\s+\{([^}]+)\},\s*Llow/moe/PurchaseHandler;->' + re.escape(method_name) + r'\('
            for m in re.finditer(pattern, content):
                registers = [r.strip() for r in m.group(1).split(',')]
                if len(registers) >= 2:
                    int_reg = registers[1]
                    invoke_line = m.group(0)
                    full_line_start = content.index(invoke_line)
                    full_line_end = content.index('\n', full_line_start)
                    full_invoke_line = content[full_line_start:full_line_end]

                    inject = f'''    const-string v{{FREE1}}, "{log_msg}"
    move/from16 v{{FREE2}}, {int_reg}
    invoke-static/range {{v{{FREE1}} .. v{{FREE2}}}}, Llow/moe/MoliLogOverlay;->appendLogWithInt(Ljava/lang/String;I)V
'''
                    content = content.replace(full_invoke_line, inject + full_invoke_line, 1)

        with open(ph_file, 'w', encoding='utf-8') as f:
            f.write(_resolve_free_regs(content))


def _increment_locals(content, n=1):
    return re.sub(r'(\.locals\s+)(\d+)', lambda m: m.group(1) + str(int(m.group(2)) + n), content)


def _fix_smali_registers(content):
    def _fix_method(m):
        header = m.group(1)
        locals_val = int(m.group(2))
        body = m.group(3)

        new_locals = locals_val + 2
        free_reg1 = str(locals_val)
        free_reg2 = str(locals_val + 1)

        def _replace_vreg(rm):
            reg_num = int(rm.group(1))
            if reg_num >= new_locals:
                param_idx = reg_num - new_locals
                return f'p{param_idx}'
            return rm.group(0)

        range_holder = []
        def _stash_range(rm):
            idx = len(range_holder)
            range_holder.append(rm.group(0))
            return f'\x00RANGE{idx}\x00'
        protected = re.sub(r'\{v\d+\s*\.\.\s*v\d+\}', _stash_range, body)
        fixed_body = re.sub(r'\bv(\d+)\b', _replace_vreg, protected)
        for idx, orig in enumerate(range_holder):
            fixed_body = fixed_body.replace(f'\x00RANGE{idx}\x00', orig)
        fixed_body = fixed_body.replace('{FREE1}', free_reg1)
        fixed_body = fixed_body.replace('{FREE2}', free_reg2)

        return f'{header}{new_locals}{fixed_body}.end method'

    return re.sub(
        r'(\.method\s+[^\n]+?\n\s*\.locals\s+)(\d+)(.*?)(\.end method)',
        _fix_method,
        content,
        flags=re.DOTALL
    )


def _resolve_free_regs(content):
    def _resolve_method(m):
        header = m.group(1)
        locals_val = int(m.group(2))
        body = m.group(3)
        free_reg1 = str(locals_val - 2)
        free_reg2 = str(locals_val - 1)
        resolved = body.replace('{FREE1}', free_reg1)
        resolved = resolved.replace('{FREE2}', free_reg2)
        return f'{header}{locals_val}{resolved}.end method'

    return re.sub(
        r'(\.method\s+[^\n]+?\n\s*\.locals\s+)(\d+)(.*?)(\.end method)',
        _resolve_method,
        content,
        flags=re.DOTALL
    )


def _patch_cocos2dx_http():
    smali_path = os.path.join(DECODED_DIR, "smali_classes2", "org", "cocos2dx", "lib", "Cocos2dxHttpURLConnection.smali")
    with open(smali_path, 'r', encoding='utf-8') as f:
        content = f.read()

    new_set_verify_ssl = '''.method static setVerifySSL(Ljava/net/HttpURLConnection;Ljava/lang/String;)V
    .locals 5

    const-string v0, "MoliLog"
    const-string v1, "[SSL] setVerifySSL called"
    invoke-static {v0, v1}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I

    instance-of v0, p0, Ljavax/net/ssl/HttpsURLConnection;
    if-eqz v0, :cond_done

    move-object v4, p0
    check-cast v4, Ljavax/net/ssl/HttpsURLConnection;

    :try_start_0
    new-instance v0, Llow/moe/MoliTrustManager;
    invoke-direct {v0}, Llow/moe/MoliTrustManager;-><init>()V

    const/4 v1, 0x1
    new-array v2, v1, [Ljavax/net/ssl/TrustManager;
    const/4 v3, 0x0
    aput-object v0, v2, v3

    const-string v0, "TLS"
    invoke-static {v0}, Ljavax/net/ssl/SSLContext;->getInstance(Ljava/lang/String;)Ljavax/net/ssl/SSLContext;
    move-result-object v0

    invoke-virtual {v0, v3, v2, v3}, Ljavax/net/ssl/SSLContext;->init([Ljavax/net/ssl/KeyManager;[Ljavax/net/ssl/TrustManager;Ljava/security/SecureRandom;)V

    invoke-virtual {v0}, Ljavax/net/ssl/SSLContext;->getSocketFactory()Ljavax/net/ssl/SSLSocketFactory;
    move-result-object v0
    invoke-virtual {v4, v0}, Ljavax/net/ssl/HttpsURLConnection;->setSSLSocketFactory(Ljavax/net/ssl/SSLSocketFactory;)V

    sget-object v0, Llow/moe/MoliTrustManager;->ALL_HOSTNAME_VERIFIER:Ljavax/net/ssl/HostnameVerifier;
    invoke-virtual {v4, v0}, Ljavax/net/ssl/HttpsURLConnection;->setHostnameVerifier(Ljavax/net/ssl/HostnameVerifier;)V
    :try_end_0
    .catch Ljava/lang/Exception; {:try_start_0 .. :try_end_0} :catch_0

    :cond_done
    return-void

    :catch_0
    move-exception v0
    const-string v1, "MoliLog"
    invoke-virtual {v0}, Ljava/lang/Exception;->toString()Ljava/lang/String;
    move-result-object v2
    invoke-static {v1, v2}, Landroid/util/Log;->e(Ljava/lang/String;Ljava/lang/String;)I
    return-void
.end method'''

    content = re.sub(
        r'\.method\s+static\s+setVerifySSL.*?\.end method',
        lambda m: new_set_verify_ssl,
        content,
        flags=re.DOTALL,
        count=1
    )

    content = re.sub(
        r'(\.method\s+static\s+verifySSLPins[^.]*\.locals\s+\d+\n)(.*?)(\.end method)',
        r'\1\n    const/4 v0, 0x1\n\n    return v0\n\3',
        content,
        flags=re.DOTALL
    )

    content = re.sub(
        r'(\.method\s+static\s+createHttpURLConnection\(Ljava/lang/String;\)Ljava/net/HttpURLConnection;\n\s*\.locals\s+\d+\n)',
        r'\1\n    const-string v0, "MoliLog"\n    invoke-static {v0, p0}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I\n',
        content,
        count=1
    )

    content = re.sub(
        r'(\.method\s+static\s+connect\(Ljava/net/HttpURLConnection;\)I\n\s*\.locals\s+\d+\n)',
        r'\1\n    const-string v0, "MoliLog"\n    const-string v1, "[NET] connect() called"\n    invoke-static {v0, v1}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I\n',
        content,
        count=1
    )

    content = content.replace(
        'const-string v0, "come in connect"\n    const-string v1, "cocos2d-x debug info"',
        'const-string v0, "come in connect"\n    const-string v1, "MoliLog"'
    )

    with open(smali_path, 'w', encoding='utf-8') as f:
        f.write(content)


def _patch_app_activity_inner():
    smali_dir = os.path.join(DECODED_DIR, "smali_classes2", "low", "moe")
    inner_files = glob.glob(os.path.join(smali_dir, "AppActivity$*.smali"))

    jni_no_arg = [
        ('invoke-direct {p0}, Llow/moe/AppActivity;->setStateStart()V', '[JNI] setStateStart()'),
        ('invoke-direct {p0}, Llow/moe/AppActivity;->setStateStop()V', '[JNI] setStateStop()'),
        ('invoke-virtual {p0}, Llow/moe/AppActivity;->nativeDestroy()V', '[JNI] nativeDestroy()'),
        ('invoke-virtual {p0}, Llow/moe/AppActivity;->nativePause()V', '[JNI] nativePause()'),
        ('invoke-virtual {p0}, Llow/moe/AppActivity;->nativeResume()V', '[JNI] nativeResume()'),
        ('invoke-virtual {p0}, Llow/moe/AppActivity;->initJVMAnalytics()V', '[JNI] initJVMAnalytics()'),
        ('invoke-virtual {p0}, Llow/moe/AppActivity;->initJVMPlatformUtils()V', '[JNI] initJVMPlatformUtils()'),
        ('invoke-virtual {p0}, Llow/moe/AppActivity;->notifyNativeStartupComplete()V', '[JNI] notifyNativeStartupComplete()'),
        ('invoke-virtual {p0}, Llow/moe/AppActivity;->pollForMultiplayerInvites()V', '[JNI] pollForMultiplayerInvites()'),
    ]

    jni_string_arg = [
        ('invoke-virtual {p0, p1}, Llow/moe/AppActivity;->setAppVersion(Ljava/lang/String;)V', '[JNI] setAppVersion('),
        ('invoke-virtual {p0, p1}, Llow/moe/AppActivity;->setDeviceId(Ljava/lang/String;)V', '[JNI] setDeviceId('),
        ('invoke-virtual {p0, p1}, Llow/moe/AppActivity;->finishWaitingAndSetOauthToken(Ljava/lang/String;)V', '[JNI] finishWaitingAndSetOauthToken('),
        ('invoke-virtual {p0, p1}, Llow/moe/AppActivity;->notifyFcmTokenUpdateNative(Ljava/lang/String;)V', '[JNI] notifyFcmTokenUpdateNative('),
        ('invoke-virtual {p0, p1}, Llow/moe/AppActivity;->parseRoomCodeFromShareToken(Ljava/lang/String;)V', '[JNI] parseRoomCodeFromShareToken('),
    ]

    jni_bool_arg = [
        ('invoke-virtual {p0, p1}, Llow/moe/AppActivity;->finishWaitingAndThrowOauthError(Z)V', '[JNI] finishWaitingAndThrowOauthError('),
    ]

    for inner_file in inner_files:
        with open(inner_file, 'r', encoding='utf-8') as f:
            content = f.read()

        content = _fix_smali_registers(content)
        changed = False
        for invoke_line, log_msg in jni_no_arg:
            if invoke_line in content:
                inject = f'''    const-string v{{FREE1}}, "{log_msg}"
    invoke-static/range {{v{{FREE1}} .. v{{FREE1}}}}, Llow/moe/MoliLogOverlay;->appendLog(Ljava/lang/String;)V
'''
                content = content.replace(invoke_line, inject + invoke_line)
                changed = True

        for invoke_line, log_msg in jni_string_arg:
            if invoke_line in content:
                inject = f'''    const-string v{{FREE1}}, "{log_msg}"
    move-object/from16 v{{FREE2}}, p1
    invoke-static/range {{v{{FREE1}} .. v{{FREE2}}}}, Llow/moe/MoliLogOverlay;->appendLogWithArg(Ljava/lang/String;Ljava/lang/String;)V
'''
                content = content.replace(invoke_line, inject + invoke_line)
                changed = True

        for invoke_line, log_msg in jni_bool_arg:
            if invoke_line in content:
                inject = f'''    const-string v{{FREE1}}, "{log_msg}"
    move/from16 v{{FREE2}}, p1
    invoke-static/range {{v{{FREE1}} .. v{{FREE2}}}}, Llow/moe/MoliLogOverlay;->appendLogWithBool(Ljava/lang/String;Z)V
'''
                content = content.replace(invoke_line, inject + invoke_line)
                changed = True

        if changed:
            with open(inner_file, 'w', encoding='utf-8') as f:
                f.write(_resolve_free_regs(content))


def _inject_no_arg_native(smali_path, class_name, method_sigs):
    if not os.path.exists(smali_path):
        return
    with open(smali_path, 'r', encoding='utf-8') as f:
        content = f.read()

    content = _fix_smali_registers(content)
    changed = False
    for method_name, log_msg in method_sigs:
        pattern = r'(invoke-virtual\s+\{[^}]+\},\s*Llow/moe/' + re.escape(class_name) + r';->' + re.escape(method_name) + r'\()'
        for m in re.finditer(pattern, content):
            invoke_line = m.group(0)
            inject = f'''    const-string v{{FREE1}}, "{log_msg}"
    invoke-static/range {{v{{FREE1}} .. v{{FREE1}}}}, Llow/moe/MoliLogOverlay;->appendLog(Ljava/lang/String;)V
'''
            content = content.replace(invoke_line, inject + invoke_line, 1)
            changed = True

    if changed:
        with open(smali_path, 'w', encoding='utf-8') as f:
            f.write(_resolve_free_regs(content))


def _patch_multiplayer_manager():
    smali_dir = os.path.join(DECODED_DIR, "smali_classes2", "low", "moe")
    mm_files = glob.glob(os.path.join(smali_dir, "MultiplayerManager*.smali"))

    for mm_file in mm_files:
        _inject_no_arg_native(mm_file, 'MultiplayerManager', [
            ('initComplete', '[JNI] MultiplayerManager.initComplete()'),
        ])

    for mm_file in mm_files:
        with open(mm_file, 'r', encoding='utf-8') as f:
            content = f.read()

        content = _fix_smali_registers(content)
        changed = False
        pattern = r'invoke-virtual\s+\{([^}]+)\},\s*Llow/moe/MultiplayerManager;->receiveData\('
        for m in re.finditer(pattern, content):
            inject = '''    const-string v{FREE1}, "[JNI] MultiplayerManager.receiveData(...)"
    invoke-static/range {v{FREE1} .. v{FREE1}}, Llow/moe/MoliLogOverlay;->appendLog(Ljava/lang/String;)V
'''
            invoke_line = m.group(0)
            full_start = content.index(invoke_line)
            full_end = content.index('\n', full_start)
            full_line = content[full_start:full_end]
            content = content.replace(full_line, inject + full_line, 1)
            changed = True

        with open(mm_file, 'w', encoding='utf-8') as f:
            f.write(_resolve_free_regs(content))


def _patch_motion_manager():
    smali_dir = os.path.join(DECODED_DIR, "smali_classes2", "low", "moe")
    mm_files = glob.glob(os.path.join(smali_dir, "MotionManager*.smali"))

    for mm_file in mm_files:
        _inject_no_arg_native(mm_file, 'MotionManager', [
            ('initComplete', '[JNI] MotionManager.initComplete()'),
        ])


def _patch_achievement_manager():
    smali_dir = os.path.join(DECODED_DIR, "smali_classes2", "low", "moe")
    am_files = glob.glob(os.path.join(smali_dir, "AchievementManager*.smali"))

    for am_file in am_files:
        _inject_no_arg_native(am_file, 'AchievementManager', [
            ('initComplete', '[JNI] AchievementManager.initComplete()'),
        ])


def _copy_icon():
    icon_candidates = [
        os.path.join(PROJECT_ROOT, "icon", "moli_log_icon.png"),
        os.path.join(TOOLS_DIR, "icon", "moli_log_icon.png"),
        os.path.join(SCRIPT_DIR, "icon", "moli_log_icon.png"),
    ]
    icon_src = None
    for candidate in icon_candidates:
        if os.path.exists(candidate):
            icon_src = candidate
            break
    dst_dir = os.path.join(DECODED_DIR, "res", "drawable-xxhdpi")
    os.makedirs(dst_dir, exist_ok=True)
    if icon_src:
        shutil.copy2(icon_src, os.path.join(dst_dir, "moli_log_icon.png"))
    else:
        log_warn(f"图标文件不存在，已搜索: {icon_candidates}")


def _replace_app_icon(cfg):
    icon_cfg = cfg.get('icon', {})
    icon_path = icon_cfg.get('path', '')
    if not icon_path:
        return
    icon_path = resolve_path(icon_path)
    if not os.path.exists(icon_path):
        log_warn(f"自定义图标文件不存在: {icon_path}")
        return

    res_root = os.path.join(DECODED_DIR, "res")
    if not os.path.isdir(res_root):
        log_warn("res 目录不存在，跳过图标替换")
        return
    replaced = 0
    for dirname in os.listdir(res_root):
        if dirname.startswith("mipmap-") or dirname.startswith("drawable"):
            d = os.path.join(res_root, dirname)
            if not os.path.isdir(d):
                continue
            for fname in os.listdir(d):
                if fname == "ic_launcher.png":
                    shutil.copy2(icon_path, os.path.join(d, fname))
                    replaced += 1
    log_ok(f"应用图标替换 {replaced} 处")


def phase6_build(cfg):
    apktool = os.path.join(LIB_DIR, "apktool.jar")
    patched_apk = os.path.join(WORK_DIR, "Arcaea_patched.apk")
    aligned_apk = os.path.join(WORK_DIR, "Arcaea_aligned.apk")
    zipalign = os.path.join(BUILD_TOOLS_DIR, "android-14", "zipalign.exe")
    apksigner = os.path.join(BUILD_TOOLS_DIR, "android-14", "lib", "apksigner.jar")

    keystore = resolve_path(cfg['signing']['keystore'])
    alias = cfg['signing']['alias']
    ks_pass = cfg['signing']['keystore_password']
    key_pass = cfg['signing']['key_password']
    output_apk = resolve_path(cfg['output_apk'])

    run_cmd(["java", "-jar", apktool, "b", DECODED_DIR, "-o", patched_apk, "-f"])
    run_cmd([zipalign, "-f", "4", patched_apk, aligned_apk])
    run_cmd([
        "java", "-jar", apksigner, "sign",
        "--ks", keystore,
        "--ks-key-alias", alias,
        "--ks-pass", f"pass:{ks_pass}",
        "--key-pass", f"pass:{key_pass}",
        "--out", output_apk,
        aligned_apk,
    ])


def phase7_install(cfg):
    install_cfg = cfg.get('install', {})
    if not install_cfg.get('enabled', False):
        return

    device = install_cfg.get('device', '127.0.0.1:7555')
    output_apk = resolve_path(cfg['output_apk'])
    new_pkg = cfg.get('package', {}).get('name', 'moe.moli.arc')

    def _adb(args, allow_fail=False):
        try:
            r = subprocess.run(["adb"] + args, capture_output=True, text=True, timeout=60)
            if r.returncode != 0 and not allow_fail:
                log_warn(f"adb {' '.join(args)}: {r.stderr.strip()[:200]}")
            return r.returncode == 0
        except FileNotFoundError:
            log_error("adb 未找到，请确认 adb 在 PATH 中")
            sys.exit(1)
        except subprocess.TimeoutExpired:
            log_warn(f"adb {' '.join(args)} 超时")
            return False

    _adb(["start-server"], allow_fail=True)

    if ":" in device:
        _adb(["connect", device], allow_fail=True)
        target = device
    else:
        target = device

    try:
        devices = subprocess.run(["adb", "devices"], capture_output=True, text=True, timeout=15)
    except Exception:
        devices = None

    if devices is None or target not in devices.stdout:
        log_warn(f"设备 {target} 未连接，跳过安装（请手动 adb install）")
        return

    install_ok = _adb(["-s", target, "install", "-r", "-d", output_apk])
    _adb(["-s", target, "shell", "pm", "grant", new_pkg,
          "android.permission.SYSTEM_ALERT_WINDOW"], allow_fail=True)
    if install_ok:
        log_ok(f"已安装到 {target} (pkg={new_pkg})")
    else:
        log_warn(f"安装未完成，请手动 adb install -r {output_apk}")


def main():
    cfg = load_config()
    validate_config(cfg)
    init_paths(cfg)
    init_ui(cfg)

    output_apk = resolve_path(cfg['output_apk'])
    install_enabled = cfg.get('install', {}).get('enabled', False)

    print(c('bold', c('green', '  MoliPatch')) + c('dim', ' - Arcaea 一键 Patch 工具'))
    print()

    phases = [
        ("准备工作目录", lambda: phase1_prepare(cfg)),
        ("原生库二进制 Patch", lambda: phase2_binary_patch(cfg)),
        ("MoliLog 原生模块", lambda: phase3_moli_log_native(cfg)),
        ("MoliLog Java 模块", lambda: phase4_moli_log_java(cfg)),
        ("Smali 层注入", lambda: phase5_smali_inject(cfg)),
        ("构建 APK", lambda: phase6_build(cfg)),
    ]

    if install_enabled:
        phases.append(("安装到设备", lambda: phase7_install(cfg)))

    total = len(phases)
    for i, (name, func) in enumerate(phases, 1):
        phase_label = c('bold', f"[{i}/{total}]") + f" {name}"
        print(phase_label)
        print_progress_bar(i - 1, total)
        try:
            func()
            print_progress_bar(i, total)
        except SystemExit:
            log_error(name)
            sys.exit(1)
        except Exception as e:
            log_error(str(e))
            sys.exit(1)

    if os.path.exists(WORK_DIR):
        shutil.rmtree(WORK_DIR)
        log_detail("已清理 work 临时目录")

    print()
    print(c('bold', c('green', '  完成！')) + f" 输出: {c('cyan', os.path.basename(output_apk))}")


if __name__ == "__main__":
    main()
