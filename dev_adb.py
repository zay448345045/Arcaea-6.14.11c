import os
import subprocess

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.normpath(os.path.join(SCRIPT_DIR, '..', '..'))
DEFAULT_APK = os.path.join(PROJECT_ROOT, 'tools', 'release', 'arcaea_6.15.0c_moli_patched.apk')


def _adb(args, device=None, timeout=120):
    cmd = ['adb']
    if device:
        cmd.extend(['-s', device])
    cmd.extend(args)
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.returncode == 0, r.stdout, r.stderr
    except FileNotFoundError:
        return False, '', 'adb not found in PATH'
    except subprocess.TimeoutExpired:
        return False, '', 'adb timeout'


def list_devices():
    ok, out, _ = _adb(['devices'])
    if not ok:
        print("[ERR] adb devices failed")
        return []
    devices = []
    for line in out.splitlines()[1:]:
        line = line.strip()
        if not line:
            continue
        parts = line.split('\t')
        if len(parts) >= 2:
            devices.append(parts[0])
    return devices


def install_apk(apk_path=None, device='127.0.0.1:7555'):
    if apk_path is None:
        apk_path = DEFAULT_APK
    if not os.path.exists(apk_path):
        print(f"[ERR] APK not found: {apk_path}")
        return
    if ':' in device:
        _adb(['connect', device])
    ok, out, err = _adb(['install', '-r', '-d', apk_path], device=device, timeout=300)
    if ok:
        print(f"[OK] Installed {os.path.basename(apk_path)} to {device}")
        _adb(['shell', 'pm', 'grant', 'moe.moli.arc', 'android.permission.SYSTEM_ALERT_WINDOW'], device=device)
    else:
        print(f"[ERR] Install failed: {err.strip()[:200]}")


def grab_molilog(device='127.0.0.1:7555', lines=2000):
    if ':' in device:
        _adb(['connect', device])
    ok, out, err = _adb(['logcat', '-d', '-t', str(lines), 'MoliLog:V', '*:S'], device=device)
    if ok:
        print(out)
    else:
        print(f"[ERR] logcat failed: {err.strip()[:200]}")


def clear_logcat(device='127.0.0.1:7555'):
    if ':' in device:
        _adb(['connect', device])
    ok, _, err = _adb(['logcat', '-c'], device=device)
    if ok:
        print("[OK] logcat cleared")
    else:
        print(f"[ERR] logcat -c failed: {err.strip()[:200]}")


def launch_app(device='127.0.0.1:7555', pkg='moe.moli.arc', activity='low.moe.AppActivity'):
    if ':' in device:
        _adb(['connect', device])
    ok, _, err = _adb(['shell', 'am', 'start', '-n', f'{pkg}/{activity}'], device=device)
    if ok:
        print(f"[OK] Launched {pkg}/{activity}")
    else:
        print(f"[ERR] launch failed: {err.strip()[:200]}")


def uninstall(pkg='moe.moli.arc', device='127.0.0.1:7555'):
    if ':' in device:
        _adb(['connect', device])
    ok, _, err = _adb(['uninstall', pkg], device=device)
    if ok:
        print(f"[OK] Uninstalled {pkg}")
    else:
        print(f"[ERR] uninstall failed: {err.strip()[:200]}")
