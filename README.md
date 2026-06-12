# Arcaea Moli 私服 - 备份说明

## 关于协议

This project was initially licensed under the MIT License while it remained a private repository. From the moment it was made public, it has strictly adhered to the terms of the [GPLv3 License](https://choosealicense.com/licenses/gpl-3.0/). For more information, please refer to the official GPLv3 website.

## 目录结构

```
server/              # 服务端源码（Python + Flask + SQLite）
  config.py          # 服务端配置（API前缀、SSL、端口等）
  main.py            # 入口文件
  server.pem/key     # SSL 自签证书
  api/               # Web API 模块
  core/              # 核心逻辑（用户、分数、角色等）
  database/          # 数据库初始化脚本和歌曲数据
  linkplay_server/   # 联机服务器
  server/            # Flask 蓝图路由
  web/               # Web 管理后台
  templates/         # HTML 模板

patch/               # 客户端 Patch 相关
  Arcaea_6.14.11c_moli_patched.apk  # 已签名的 Patched APK
  moli_release.jks   # APK 签名密钥库（密码: moli123456）
  apktool.jar        # APK 反编译工具
  scripts/           # Patch 脚本
    patch_urls.py    # 替换 .so 中的域名
    patch_ssl_bypass.py  # Patch native SSL 验证函数
    gen_cert.py      # 生成自签 SSL 证书
  apk_patched/       # Patch 产物（关键修改文件）
    smali_classes2/  # Java 层 SSL Pinning 绕过
    lib/arm64-v8a/   # Native 层 URL 替换 + SSL bypass

reference/           # 参考资源
  Arcaea_6.14.11c.apk  # 原始 APK
  jadx/              # Java 反编译参考
  libcocos2dcpp-so/  # Native .so 字符串/导出参考
  ida/               # IDA 反编译参考
```

## 关键修改

### 服务端
- config.py: GAME_API_PREFIX = ['/', '/steeptennis/40', '/arghena/71', '/arghena/72']
- config.py: ALLOW_APPVERSION = [] （关闭版本检查）
- server/auth.py: 登录即注册（NoData 时自动创建账号）
- core/user.py: set_name() 长度限制放宽到 1-128

### 客户端
- Cocos2dxHttpURLConnection.smali: setVerifySSL -> return-void, verifySSLPins -> return 1
- libcocos2dcpp.so: arcapi-v3.lowiro.com -> 192.168.31.250, auth.lowiro.com -> 192.168.31.250
- libcocos2dcpp.so: SSL_CTX_set_verify/SSL_set_verify -> RET, X509_verify_cert -> return 1

## 部署步骤
1. 启动服务端: cd server && pip install -r requirements.txt && python main.py
2. 客户端安装 patched APK
3. 模拟器设置 hosts: 192.168.31.250 arcapi-v3.lowiro.com / auth.lowiro.com
4. 登录即注册，任意用户名密码

## 感谢
1, https://github.com/Lost-MSth/Arcaea-server (base)

## todo
1. 使用kt或rust重新实现核心底层代码
