# Arcaea-server

一个基于 Python 和 Flask 的 Arcaea 本地服务器，可模拟游戏主要功能。

A local Arcaea server based on Python and Flask, simulating the main functions of the game.

## 简介 Introduction

本程序主要用于学习研究，不得用于任何商业行为，否则后果自负。

This program is mainly used for study and research. It shall not be used for any commercial activities, otherwise the consequences will be borne by oneself.

## 特性 Features

| 状态 Status | 说明 Description |
|:---:|---|
| :x: | 不支持 Not supported |
| :warning: | 可能存在问题 / 可能与官方不一样 Possible issues / may differ from official |

### 账户系统 Account

- 登录、注册 Login and registration
  - 多设备自动封号 Auto-ban of multiple devices
  - :warning: 多设备登录 Multi device login
  - 登录频次限制 Login rate limit
  - 注册频次限制 Register rate limit
  - :warning: 销号 Destroy account
- 云端存档 Cloud save
  - 尝试全剧情、曲目解锁 Try to unlock all the stories and songs

### 游戏核心 Gameplay

- 成绩上传 Score upload
  - 成绩校验 Score check
  - 成绩排名 Score rank (TOP20 / 自己 / 好友)
- 潜力值机制 Potential
  - Best 30
  - :warning: Recent Top 10
- 世界排名 Global rank
- 段位系统 Course system
- 新手任务 Missions
- Finale (Testify)
- Insight 系统 Insight system

### 世界模式 World Mode

- 体力系统 Stamina system
- :warning: 普通梯子强化和绳子强化 Normal steps boost & beyond boost
- :warning: 角色技能 Character skills

### 社交 Social

- :warning: Link Play 2.0
- 好友系统 Friends
  - :x: 好友位提升 Max friend number increase

### 角色系统 Character System

- 角色解锁与觉醒 Character unlock & uncap
- 等级与经验 Level & experience
- 角色技能 Character skills
- "光 (Fatalis)" 动态搭档数值 Dynamic partner values of "Hikari (Fatalis)"

### 歌曲与下载 Songs & Download

- 歌曲下载 Songs downloading
  - :x: 加密下载 Encrypted downloading
  - 下载校验 Download check
  - 下载频次限制 Download rate limit
- 内容捆绑包热更新 Content bundle hot update

### 购买系统 Purchase System

- 单曲和曲包 Single & Pack
- :x: 捆绑包 Pack bundle
- 折扣 Discount
- 五周年兑换券 5-th anniversary ticket
- 单曲兑换券 Pick ticket
- :x: Extend 包自动降价 Extend pack automatic price reduction

### 奖励与兑换 Presents & Redeem

- 奖励系统 Present system
- 兑换码系统 Redeem code system

### 管理后台 Management

- Web 管理后台 Web admin backend
  - 玩家管理 Player management
  - 歌曲/角色/物品/购买/奖励/兑换码增删改 CRUD for songs, characters, items, purchases, presents, redeems
  - 成绩管理 Score management
  - 数据库更新 Database update
- RESTful API (`/api/v1`)
  - Token 鉴权 + RBAC 角色权限 Token auth & RBAC
  - 用户/歌曲/物品/购买/奖励/兑换码/角色/联机管理 Full CRUD management
  - 成绩图片生成 Score image generation
  - 系统管理 System management

### 数据记录 Data Recording

- 用户成绩 Users' scores
- 用户每日潜力值 Users' daily potential
- 服务器日志 Server log

## 项目结构 Project Structure

```
latest version/
├── main.py                  # 主入口 Main entry
├── config.example.py        # 配置示例 Config example
├── requirements.txt         # Python 依赖 Dependencies
├── run.bat                  # Windows 启动脚本 Windows startup script
├── run_linkplay_server.py   # Link Play 独立启动 Independent Link Play startup
├── api/                     # 外部管理 API External management API
├── core/                    # 核心业务逻辑 Core business logic
├── server/                  # 游戏 API 路由 Game API routes
├── web/                     # Web 管理后台 Web admin backend
├── linkplay_server/         # Link Play 联机服务器 Link Play server
├── database/                # 数据库初始化与数据 Database init & data
│   ├── init/                # 建表 SQL 与初始数据 Table SQL & initial data
│   ├── map/                 # 世界模式地图 World mode maps
│   └── songs/               # 歌曲文件 Song files
├── static/                  # 静态文件 Static files
├── templates/               # HTML 模板 HTML templates
└── log/                     # 日志文件 Log files
tools/                       # 辅助工具 Auxiliary tools
├── update_song.py           # 歌曲数据库更新 Song database update
├── clean_logdb.py           # 日志数据库清理 Log database cleanup
└── server_maintenance.py    # 服务器维护模式 Server maintenance mode
```

## 运行环境与依赖 Requirements

- Windows / Linux / macOS / Android...
- Python >= 3.6
  - Flask >= 2.0.2
  - Cryptography >= 35.0.0
  - limits >= 2.7.0
  - prometheus-flask-instrumentator >= 6.0.0
  - Pillow >= 9.0.0
- 可选 Optional
  - gevent (异步 WSGI 部署 async WSGI deployment)
  - waitress (Windows 友好部署 Windows-friendly deployment)
  - flask-cors (跨域支持 CORS support)
- Charles, IDA, proxy app... (可选 optional)

## 下载 Download

[Releases](https://github.com/Lost-MSth/Arcaea-server/releases)

[Arcaea Official](https://arcaea.lowiro.com/)

## 更新日志 Changelog

只保留最新版本。Only the latest version is kept.

> 提醒：更新时请注意保留原先的数据库，以防数据丢失。
> Tips: When updating, please keep the original database in case of data loss.
>
> 其它小改动请参考各个 commit 信息。
> Please refer to the commit messages for other minor changes.

### Version 2.13.0

> 适用于 Arcaea 6.7.1 版本 For Arcaea 6.7.1

- 适配 Arcaea 6.7.1 客户端 Adapt to Arcaea 6.7.1 client
- 添加新搭档及觉醒形态，支持其技能 Add new partners, uncap some others, and support their skills
- 支持"光 (Fatalis)"由世界模式总台阶数决定的动态搭档数值 Add support for dynamic values of "Hikari (Fatalis)" based on world mode total steps
- 支持新版本客户端的账户注册和登录接口 Adapt to new account registration and login endpoints
- 实现 RESTful 管理 API (`/api/v1`)，支持 Token 鉴权与 RBAC 角色权限 Implement RESTful management API with Token auth & RBAC
- 实现成绩图片生成 API Implement score image generation API
- 修复 Link Play 房间中玩家历史分数异常的问题 Fix incorrect scores for players who haven't started the first play in a Link Play room
- 修复歌曲 idx 数值过大导致 Link Play 模块无法工作的问题 Fix Link Play failure caused by large song idx values
- 修复谱面难度 ETR 相关问题 Fix ETR difficulty related bugs

## 子项目 Sub Projects

- [Arcaea-Server-Wiki](https://arcaea.lost-msth.cn/Arcaea-Server/) — 项目文档 Project documentation
- [Arcaea-Bundler](https://github.com/Lost-MSth/Arcaea-Bundler) — 用于生成和解包内容捆绑包 Used to pack or unpack content bundles
- [Arcaea-Server-Frontend](https://github.com/Lost-MSth/arcaea_server_frontend) — 前端项目 Frontend project

## Wiki

- [使用说明 Instruction for use (中文)](https://github.com/Lost-MSth/Arcaea-server/wiki/%E4%BD%BF%E7%94%A8%E8%AF%B4%E6%98%8E) / [English](https://github.com/Lost-MSth/Arcaea-server/wiki/Instruction-for-use)
- [注意 Attentions (中文)](https://github.com/Lost-MSth/Arcaea-server/wiki/%E6%B3%A8%E6%84%8F) / [English](https://github.com/Lost-MSth/Arcaea-server/wiki/Attentions)
- [Q&A](https://github.com/Lost-MSth/Arcaea-server/wiki/Q&A)

## 鸣谢 Thanks

歌曲数据库来自 Song database from:
~~[BotArcAPI releases](https://github.com/TheSnowfield/BotArcAPI/releases)~~
[ArcaeaSongDatabase](https://github.com/Arcaea-Infinity/ArcaeaSongDatabase) |
[ArcaeaSongDatabase Fork](https://github.com/CuSO4Deposit/ArcaeaSongDatabase)

> 从 v2.9 开始不再提供歌曲数据
> Since v2.9, song data will not be provided.

网站图标来自 Favicon from [black fate - てんてん - pixiv](https://www.pixiv.net/artworks/82374369)

## 联系方式 Contact

地址: 你的心里❤

## 许可 License

[MIT](LICENSE) &copy; Lost
