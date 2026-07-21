# Arcaea MoliPatch - 6.14.11c (Legacy)

[中文](#中文) | [English](#english)

---

## 中文

**Arcaea 6.14.11c 私服 + MOD 补丁工具（旧版本）**

> 这是 MoliPatch 的旧版本文档，适配 Arcaea 6.14.11c。  
> 最新版本（6.15.0c）请参阅 [主 README](../README.md)。

### 免责声明

本项目仅供学习研究目的，禁止用于任何商业用途。

### 功能列表

#### 服务端
- 登录即注册
- 全角色 / 歌曲 / 场景解锁
- Web 管理后台
- Link Play 联机支持
- 礼物 / 兑换码系统

#### 客户端 Patch
- SSL Pinning 绕过（Native 层）
- URL 重定向至私服（`auth.lowiro.com` / `arcapi-v3.lowiro.com`）
- MoliLog 悬浮窗（基础日志查看）

#### MOD 功能
| 功能 | 说明 | 状态 |
|------|------|------|
| Billing Bypass | 绕过支付验证 | 稳定 |
| High FPS | 高帧率模式 | 稳定 |
| Keep Awake | 屏幕常亮 | 稳定 |
| Device Spoof | 设备 ID 伪装 | 稳定 |
| Version Spoof | 版本号伪装 | 稳定 |

### 限制

- **不支持 Android 15+ 非 root 设备**（SSL 验证使用 `setVerifySSL → return-void`，系统默认 TrustManager 拒绝自签证书）
- **不支持 `arcaea.lowiro.com` 重定向**（仅 patch 了 `auth.lowiro.com` 和 `arcapi-v3.lowiro.com`）
- **悬浮窗不可拖拽**（固定位置）
- **无 Dev 工具包**
- **无曲包全解锁 / 残片归零**
- **无自定义包名 / 图标**
- **无开源声明对话框**
- **PLT Hook 仅 12 个**（无 GL hook，无 Wallhack 支持）

### 快速开始

```bash
cd patch/release
copy config.example.yaml config.yaml
# 编辑 config.yaml
python moli_patch.py
adb install -r Arcaea_6.14.11c_moli_patched.apk
```

### 升级到 6.15.0c

建议升级至 [6.15.0c 版本](../README.md)，获得：
- Android 15/16 兼容
- 三层 SSL Pinning 绕过
- 全域名重定向
- Dev 工具包
- 悬浮窗拖拽 + 颜色分级
- 曲包全解锁 / 残片归零

完整变更日志：[CHANGELOG.md](../CHANGELOG.md)

---

## English

**Arcaea 6.14.11c private server + MOD patch toolkit (Legacy)**

> This is the legacy version of MoliPatch, targeting Arcaea 6.14.11c.  
> For the latest version (6.15.0c), see [main README](../README.md).

### Disclaimer

This project is for educational and research purposes only. Commercial use is prohibited.

### Features

#### Server
- Auto-register on login
- Full character / song / scenery unlock
- Web admin panel
- Link Play multiplayer support
- Present / redeem code system

#### Client Patch
- SSL Pinning bypass (Native layer only)
- URL redirection to private server (`auth.lowiro.com` / `arcapi-v3.lowiro.com`)
- MoliLog floating overlay (basic log viewer)

#### MOD Features
| Feature | Description | Status |
|---------|-------------|--------|
| Billing Bypass | Bypass payment verification | Stable |
| High FPS | High frame rate mode | Stable |
| Keep Awake | Keep screen awake | Stable |
| Device Spoof | Spoof device ID | Stable |
| Version Spoof | Spoof app version | Stable |

### Limitations

- **No Android 15+ non-root support** (SSL verification uses `setVerifySSL → return-void`, system default TrustManager rejects self-signed certificates)
- **No `arcaea.lowiro.com` redirection** (only `auth.lowiro.com` and `arcapi-v3.lowiro.com` are patched)
- **Overlay is not draggable** (fixed position)
- **No Dev toolkit**
- **No pack unlock / fragment zero**
- **No custom package name / icon**
- **No open-source declaration dialog**
- **Only 12 PLT hooks** (no GL hooks, no Wallhack support)

### Quick Start

```bash
cd patch/release
copy config.example.yaml config.yaml
# Edit config.yaml
python moli_patch.py
adb install -r Arcaea_6.14.11c_moli_patched.apk
```

### Upgrade to 6.15.0c

It is recommended to upgrade to the [6.15.0c version](../README.md) for:
- Android 15/16 compatibility
- Three-layer SSL Pinning bypass
- Full domain redirection
- Dev toolkit
- Draggable overlay + color grading
- Pack unlock / fragment zero

Full changelog: [CHANGELOG.md](../CHANGELOG.md)
