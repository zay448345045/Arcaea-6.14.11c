# Changelog

[中文](#中文) | [English](#english)

---

## 中文

所有重要变更均记录于此文档。版本号遵循 Arcaea 客户端版本约定（添加 `c` 后缀表示私服兼容版本）。

### [6.15.0c] - 2026-07-21

相较于 6.14.11c 的重大更新。整体改用 **GPLv3** 协议开源。

#### 新增

- **Android 15/16 兼容性**
  - 修复非 root 设备 SSL 验证失败问题（系统默认 TrustManager 拒绝自签证书）
  - 修复 Android 16 悬浮窗 `BadTokenException` 崩溃（`TYPE_PHONE` fallback）
- **Native PLT Hook 框架**
  - 17 个 PLT Hook 全部成功安装：`__android_log_print` / `connect` / `getaddrinfo` / `SSL_CTX_set_verify` / `X509_verify_cert` / `glDrawElements` / `glDrawArrays` 等
  - 兼容 Android 15 W^X 策略：`make_writable()` 优先 `PROT_READ|PROT_WRITE`，失败 fallback 到 RWX
- **三层 SSL Pinning 绕过**
  - Native 层：`SSL_CTX_set_verify → return-void` + `X509_verify_cert → return 0`
  - Java 层：`MoliTrustManager` 实现 `X509TrustManager`（`checkServerTrusted` 空实现）+ `ALL_HOSTNAME_VERIFIER`
  - Patch 阶段：`moli_patch.py` 注入 `MoliTrustManager` 安装代码（含 try-catch 兼容非 HttpsURLConnection）
- **全域名重定向**
  - 新增 `arcaea.lowiro.com` 重定向（6.14.11c 仅 patch `auth.lowiro.com` 和 `arcapi-v3.lowiro.com`）
  - `hook_getaddrinfo` 拦截三域名 DNS 解析，重定向至私服 IP
  - `hook_connect` 拦截 TCP 连接，确保流量走私服
- **MoliLog 悬浮窗重构**
  - 可拖拽 / 可展开收起
  - 日志颜色分级（`[N]` / `[DNS]` / `[NET]` / `[ERR]` 等不同颜色）
  - 位置自动夹取（区分 `RIGHT/BOTTOM` 与 `CENTER` gravity）
  - 颜色可通过 `config.yaml` 自定义
- **Dev 工具包**（`tools/` 目录）
  - `dev_menu.py`：交互式命令行菜单
  - `dev_inspect.py`：用户 / 数据库查询
  - `dev_modify.py`：残片 / 曲包 / 密码 / 票据修改
  - `dev_adb.py`：ADB 设备管理 / APK 安装 / 日志抓取
- **曲包全解锁 & 残片归零**：服务端原生支持
- **自定义包名 & 图标**：可通过 `config.yaml` 配置替换（默认 `moe.moli.arc`）
- **开源声明对话框**：首次启动显示（仅一次），中文在上英文在下，含 GitHub 链接
- **ADB 容错**：非模拟器环境不再卡死（`_adb` 增加 `FileNotFoundError` / `TimeoutExpired` 处理）
- **JNI 异常检测**：`send_to_overlay` 检测 JNI 异常并 logcat 警告，防止 `g_append_log_method` 为 NULL 时静默日志丢失
- **Hook 安装诊断**：`plt_hook` 每个失败路径均输出 `send_to_overlay` 诊断；`nativeInstallHooks` 末尾输出 `=== Hooks: N OK, M FAIL ===` 汇总

#### 变更

- **协议**：MIT → **GPLv3**（保留原始版权声明，新增 Copyright (c) 2026 Moli13337）
- **服务端兼容性**：`GAME_API_PREFIX` 建议设置为 `/`，同时兼容 6.14.11c 和 6.15.0c 客户端
- **`moli_patch.py` URL 替换逻辑**：使用 `\x00` 填充至原域名长度，避免破坏 SO 二进制布局
- **`nativeInstallHooks` 重试逻辑**：`g_overlay_class` 或 `g_append_log_method` 为 NULL 时均重试（之前仅前者）

#### 修复

- **PLT Hook 全部返回 0x0**（核心 Bug）
  - 根因：`make_writable()` 使用 `PROT_READ|PROT_WRITE|PROT_EXEC`，Android 15 W^X 策略拒绝 GOT 数据页同时可写可执行
  - 修复：改为先尝试 `PROT_READ|PROT_WRITE`，失败再 fallback 到 RWX
- **`arcaea.lowiro.com` 未 patch**：添加 URL 替换 + DNS 重定向
- **`send_to_overlay` 静默失败**：添加 NULL 检查 + logcat 警告 + JNI 异常检测
- **Hook 安装日志缺失**：添加 `send_to_overlay` 直接调用诊断

#### 移除

- 无（保持向下兼容，6.14.11c 客户端仍可连接 6.15.0c 服务端）

---

### [6.14.11c] - 初始版本

#### 功能

- 登录即注册
- 全角色 / 歌曲 / 场景解锁
- Web 管理后台
- Link Play 联机支持
- 礼物 / 兑换码系统
- 世界模式
- SSL Pinning 绕过（Native 层 `setVerifySSL → return-void`）
- URL 重定向（`auth.lowiro.com` / `arcapi-v3.lowiro.com`）
- MoliLog 悬浮窗（基础日志查看，固定位置）
- MOD 功能：Billing Bypass / High FPS / Keep Awake / Device Spoof / Version Spoof

#### 限制

- 不支持 Android 15+ 非 root 设备
- 不支持 `arcaea.lowiro.com` 重定向
- 悬浮窗不可拖拽
- 无 Dev 工具包
- 无曲包全解锁 / 残片归零
- 无自定义包名 / 图标
- 无开源声明对话框
- PLT Hook 仅 12 个（无 GL hook，无 Wallhack 支持）

---

## English

All notable changes are documented here. Version numbers follow the Arcaea client convention (the `c` suffix denotes private-server compatible builds).

### [6.15.0c] - 2026-07-21

Major update over 6.14.11c. The entire project is now licensed under **GPLv3**.

#### Added

- **Android 15/16 compatibility**
  - Fixed SSL verification failure on non-root devices (system default TrustManager rejects self-signed certificates)
  - Fixed Android 16 overlay `BadTokenException` crash (`TYPE_PHONE` fallback)
- **Native PLT Hook framework**
  - All 17 PLT hooks installed successfully: `__android_log_print` / `connect` / `getaddrinfo` / `SSL_CTX_set_verify` / `X509_verify_cert` / `glDrawElements` / `glDrawArrays`, etc.
  - Compatible with Android 15 W^X policy: `make_writable()` tries `PROT_READ|PROT_WRITE` first, falls back to RWX
- **Three-layer SSL Pinning bypass**
  - Native: `SSL_CTX_set_verify → return-void` + `X509_verify_cert → return 0`
  - Java: `MoliTrustManager` implements `X509TrustManager` (empty `checkServerTrusted`) + `ALL_HOSTNAME_VERIFIER`
  - Patch stage: `moli_patch.py` injects `MoliTrustManager` installation code (with try-catch for non-HttpsURLConnection)
- **Full domain redirection**
  - Added `arcaea.lowiro.com` redirection (6.14.11c only patched `auth.lowiro.com` and `arcapi-v3.lowiro.com`)
  - `hook_getaddrinfo` intercepts DNS resolution for all three domains and redirects to private server IP
  - `hook_connect` intercepts TCP connections to ensure traffic flows through the private server
- **MoliLog overlay rebuilt**
  - Draggable / expandable / collapsible
  - Log color grading (`[N]` / `[DNS]` / `[NET]` / `[ERR]`, etc.)
  - Auto position clamping (distinguishes `RIGHT/BOTTOM` from `CENTER` gravity)
  - Colors customizable via `config.yaml`
- **Dev toolkit** (`tools/` directory)
  - `dev_menu.py`: interactive CLI menu
  - `dev_inspect.py`: user / database inspection
  - `dev_modify.py`: fragment / pack / password / ticket modification
  - `dev_adb.py`: ADB device management / APK install / log capture
- **Pack unlock & fragment zero**: native server-side support
- **Custom package name & icon**: configurable via `config.yaml` (default `moe.moli.arc`)
- **Open-source declaration dialog**: shown on first launch (once only), Chinese above English, with GitHub link
- **ADB fault tolerance**: no more hangs in non-emulator environments (`_adb` handles `FileNotFoundError` / `TimeoutExpired`)
- **JNI exception detection**: `send_to_overlay` detects JNI exceptions and warns via logcat, preventing silent log loss when `g_append_log_method` is NULL
- **Hook installation diagnostics**: `plt_hook` emits `send_to_overlay` diagnostics on every failure path; `nativeInstallHooks` prints a `=== Hooks: N OK, M FAIL ===` summary

#### Changed

- **License**: MIT → **GPLv3** (original copyright notice preserved, added Copyright (c) 2026 Moli13337)
- **Server compatibility**: `GAME_API_PREFIX` recommended to be `/` for compatibility with both 6.14.11c and 6.15.0c clients
- **`moli_patch.py` URL replacement logic**: uses `\x00` padding to original domain length to avoid breaking SO binary layout
- **`nativeInstallHooks` retry logic**: retries when either `g_overlay_class` or `g_append_log_method` is NULL (previously only the former)

#### Fixed

- **All PLT hooks returning 0x0** (critical bug)
  - Root cause: `make_writable()` used `PROT_READ|PROT_WRITE|PROT_EXEC`; Android 15 W^X policy rejects simultaneous writable+executable on GOT data pages
  - Fix: try `PROT_READ|PROT_WRITE` first, fall back to RWX
- **`arcaea.lowiro.com` not patched**: added URL replacement + DNS redirection
- **`send_to_overlay` silent failure**: added NULL check + logcat warning + JNI exception detection
- **Missing hook installation logs**: added direct `send_to_overlay` diagnostics

#### Removed

- None (backward compatible; 6.14.11c clients can still connect to 6.15.0c servers)

---

### [6.14.11c] - Initial release

#### Features

- Auto-register on login
- Full character / song / scenery unlock
- Web admin panel
- Link Play multiplayer support
- Present / redeem code system
- World mode
- SSL Pinning bypass (Native layer only, `setVerifySSL → return-void`)
- URL redirection (`auth.lowiro.com` / `arcapi-v3.lowiro.com`)
- MoliLog overlay (basic log viewer, fixed position)
- MOD features: Billing Bypass / High FPS / Keep Awake / Device Spoof / Version Spoof

#### Limitations

- No Android 15+ non-root support
- No `arcaea.lowiro.com` redirection
- Overlay not draggable
- No Dev toolkit
- No pack unlock / fragment zero
- No custom package name / icon
- No open-source declaration dialog
- Only 12 PLT hooks (no GL hooks, no Wallhack support)
