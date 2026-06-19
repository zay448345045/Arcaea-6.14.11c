# Arcaea MoliPatch

[中文](#中文) | [English](#english)

---

## 中文

Arcaea 6.14.11c 私服 + MOD 补丁工具

无需ROOT

### 免责声明

本项目仅供学习研究目的，禁止用于任何商业用途。使用本项目所产生的一切后果由使用者自行承担。

### 开源协议相关

本项目包含MIT和GPLv2两部分，请分别遵守对应协议

### MOD 功能警告

**MOD 功能（Auto Play、Wallhack 等）仍在测试阶段，不建议启用。** 启用可能导致游戏异常、崩溃或数据损坏。

### 悬浮窗权限

安装 Patch 后的 APK 后，需要**手动授予**悬浮窗权限：

> 设置 → 应用 → Arcaea → 悬浮窗权限 → 开启

如果未授予悬浮窗权限，MoliLog 浮窗将无法显示。

### 服务端致谢

服务端源代码基于 [Lost-MSth/Arcaea-server](https://github.com/Lost-MSth/Arcaea-server)（11 个月前的提交）改动而来，已适配支持 Arcaea 6.14.11c 最新版本。

### 功能列表

#### 服务端
- 登录即注册
- 全角色 / 歌曲 / 场景解锁
- Web 管理后台
- Link Play 联机支持
- 礼物 / 兑换码系统
- 世界模式

#### 客户端 Patch
- SSL Pinning 绕过（Native + Java 双层）
- URL 重定向至私服
- MoliLog 悬浮窗（MOD 控制 + 日志查看）

#### MOD 功能
| 功能 | 说明 | 状态 |
|------|------|------|
| Billing Bypass | 绕过支付验证 | 稳定 |
| High FPS | 高帧率模式 | 稳定 |
| Keep Awake | 屏幕常亮 | 稳定 |
| Device Spoof | 设备 ID 伪装 | 稳定 |
| Version Spoof | 版本号伪装 | 稳定 |
| Token Copy | OAuth Token 复制到剪贴板 | 稳定 |
| Wallhack | 透视（OpenGL Hook） | 实验性 |
| Auto Play | 自动演奏 | 测试中 |

### 快速开始

#### 1. 部署服务端

```bash
cd server
pip install -r requirements.txt
# 复制并编辑配置文件
copy config.example.py config.py
# 编辑 config.py，设置 HOST、PORT、GAME_API_PREFIX 等
# 注意：GAME_API_PREFIX 需设置为 /steeptennis/40
python main.py
```

如需 HTTPS，使用 `patch/gen_cert.py` 生成自签名证书，并在 `config.py` 中配置 `SSL_CERT` 和 `SSL_KEY`。

#### 2. Patch 客户端 APK

```bash
cd patch/release
# 复制并编辑配置文件
copy config.example.yaml config.yaml
# 编辑 config.yaml，设置服务器地址、APK 路径等
python moli_patch.py
```

配置说明：
- `api_host`：API 服务器地址（最长 19 字节）
- `auth_host`：认证服务器地址（最长 14 字节）
- `build_mode`：`prebuilt`（使用预编译 SO）或 `build`（从源码编译，需 NDK）
- 签名密钥库密码：`moli123456`

#### 3. 安装并授权

```bash
adb install -r Arcaea_6.14.11c_moli_patched.apk
# 手动授予悬浮窗权限
adb shell pm grant moe.low.arc android.permission.SYSTEM_ALERT_WINDOW
```

### 项目结构

```
├── server/                 # 服务端源代码（基于 Arcaea-server 改动）
│   ├── api/                # API 路由层
│   ├── core/               # 核心业务逻辑
│   ├── server/             # 服务器路由处理
│   ├── linkplay_server/    # Link Play 联机服务器
│   ├── web/                # Web 管理后台
│   ├── templates/          # HTML 模板
│   ├── database/           # 数据库初始化及歌曲数据
│   └── config.example.py   # 配置模板
├── patch/                  # Patch 工具和源码
│   ├── moli_log/           # MoliLog 模块
│   │   ├── moli_log_source.zip  # SO 源码（C/Java/Makefile/Stubs）
│   │   └── prebuilt/       # 预编译 libmoli_log.so
│   ├── release/            # Patch 脚本和配置
│   │   ├── moli_patch.py   # 一键 Patch 主脚本
│   │   └── config.example.yaml
│   ├── build-tools/        # Android 构建工具（zipalign, d8, apksigner）
│   ├── apktool.jar         # APK 反编译/重编译
│   ├── baksmali.jar        # DEX 反汇编
│   ├── gen_cert.py         # TLS 证书生成
│   └── moli_release.jks    # APK 签名密钥库
├── release/                # Patch 成品
│   ├── Arcaea_6.14.11c_moli_patched.apk
│   └── Arcaea_6.14.11c_moli_patched.apk.sha256
└── .github/                # Issue 模板
```

### 贡献

- 有问题或 Bug 请提 [Issues](../../issues)
- 代码贡献请走 [Pull Request](../../pulls)

### License

MIT License - Copyright (c) 2024 Lost-MSth, 2026 Moli

---

## English

Arcaea 6.14.11c private server + MOD patch toolkit

### Disclaimer

This project is for educational and research purposes only. Commercial use is prohibited. Users are solely responsible for any consequences arising from the use of this project.

### MOD Feature Warning

**MOD features (Auto Play, Wallhack, etc.) are still in testing and NOT recommended to enable.** Enabling them may cause game anomalies, crashes, or data corruption.

### Overlay Permission

After installing the patched APK, you must **manually grant** the overlay permission:

> Settings → Apps → Arcaea → Display over other apps → Allow

Without this permission, the MoliLog overlay will not be visible.

### Server Acknowledgement

The server source code is based on [Lost-MSth/Arcaea-server](https://github.com/Lost-MSth/Arcaea-server) (commit from 11 months ago), modified to support Arcaea 6.14.11c (latest version).

### Features

#### Server
- Auto-register on login
- Full character / song / scenery unlock
- Web admin panel
- Link Play multiplayer support
- Present / redeem code system
- World mode

#### Client Patch
- SSL Pinning bypass (Native + Java dual-layer)
- URL redirection to private server
- MoliLog floating overlay (MOD controls + log viewer)

#### MOD Features
| Feature | Description | Status |
|---------|-------------|--------|
| Billing Bypass | Bypass payment verification | Stable |
| High FPS | High frame rate mode | Stable |
| Keep Awake | Keep screen awake | Stable |
| Device Spoof | Spoof device ID | Stable |
| Version Spoof | Spoof app version | Stable |
| Token Copy | Copy OAuth token to clipboard | Stable |
| Wallhack | See-through (OpenGL Hook) | Experimental |
| Auto Play | Auto play | Testing |

### Quick Start

#### 1. Deploy Server

```bash
cd server
pip install -r requirements.txt
# Copy and edit config
copy config.example.py config.py
# Edit config.py: set HOST, PORT, GAME_API_PREFIX, etc.
# Note: GAME_API_PREFIX must be set to /steeptennis/40
python main.py
```

For HTTPS, use `patch/gen_cert.py` to generate a self-signed certificate, and configure `SSL_CERT` and `SSL_KEY` in `config.py`.

#### 2. Patch Client APK

```bash
cd patch/release
# Copy and edit config
copy config.example.yaml config.yaml
# Edit config.yaml: set server address, APK path, etc.
python moli_patch.py
```

Configuration notes:
- `api_host`: API server address (max 19 bytes)
- `auth_host`: Auth server address (max 14 bytes)
- `build_mode`: `prebuilt` (use prebuilt SO) or `build` (compile from source, requires NDK)
- Signing keystore password: `moli123456`

#### 3. Install and Grant Permission

```bash
adb install -r Arcaea_6.14.11c_moli_patched.apk
# Manually grant overlay permission
adb shell pm grant moe.low.arc android.permission.SYSTEM_ALERT_WINDOW
```

### Project Structure

```
├── server/                 # Server source code (based on Arcaea-server)
│   ├── api/                # API routing layer
│   ├── core/               # Core business logic
│   ├── server/             # Server route handlers
│   ├── linkplay_server/    # Link Play multiplayer server
│   ├── web/                # Web admin panel
│   ├── templates/          # HTML templates
│   ├── database/           # Database init and song data
│   └── config.example.py   # Config template
├── patch/                  # Patch tools and source
│   ├── moli_log/           # MoliLog module
│   │   ├── moli_log_source.zip  # SO source (C/Java/Makefile/Stubs)
│   │   └── prebuilt/       # Prebuilt libmoli_log.so
│   ├── release/            # Patch script and config
│   │   ├── moli_patch.py   # One-click patch script
│   │   └── config.example.yaml
│   ├── build-tools/        # Android build tools (zipalign, d8, apksigner)
│   ├── apktool.jar         # APK decompile/recompile
│   ├── baksmali.jar        # DEX disassembler
│   ├── gen_cert.py         # TLS certificate generator
│   └── moli_release.jks    # APK signing keystore
├── release/                # Patch release
│   ├── Arcaea_6.14.11c_moli_patched.apk
│   └── Arcaea_6.14.11c_moli_patched.apk.sha256
└── .github/                # Issue templates
```

### Contributing

- Report bugs or ask questions via [Issues](../../issues)
- Code contributions via [Pull Request](../../pulls)

### License

GPLv2 License - Copyright (c) 2024 Lost-MSth, 2026 Moli
