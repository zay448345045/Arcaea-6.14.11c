class Config():
    # 监听地址和端口（0.0.0.0 监听所有网卡，局域网可访问）
    HOST = '0.0.0.0'
    PORT = 80

    # 6.14.11c 客户端 API 前缀
    GAME_API_PREFIX = '/arghena/71'

    # 允许的客户端版本
    ALLOW_APPVERSION = ['6.14.11c']

    # 联机功能
    SET_LINKPLAY_SERVER_AS_SUB_PROCESS = True
    LINKPLAY_HOST = '0.0.0.0'
    LINKPLAY_UDP_PORT = 10900
    LINKPLAY_TCP_PORT = 10901
    LINKPLAY_AUTHENTICATION = 'my_link_play_server'
    LINKPLAY_DISPLAY_HOST = ''

    # HTTPS 自签证书（客户端已 patch 绕过 SSL 验证）
    SSL_CERT = 'server.pem'
    SSL_KEY = 'server.key'

    # Prometheus 监控（需要安装 prometheus-flask-instrumentator）
    ENABLE_PROMETHEUS = False

    IS_APRILFOOLS = True
    WORLD_RANK_MAX = 200
    AVAILABLE_MAP = []

    # Web 后台管理
    USERNAME = 'admin'
    PASSWORD = 'admin'
    SECRET_KEY = 'moli_arcaea_server_2026'

    API_TOKEN = ''

    # 下载设置
    DOWNLOAD_LINK_PREFIX = ''
    DOWNLOAD_TIMES_LIMIT = 3000
    DOWNLOAD_TIME_GAP_LIMIT = 1000

    # 登录设备限制（私服放宽）
    LOGIN_DEVICE_NUMBER_LIMIT = 5
    ALLOW_LOGIN_SAME_DEVICE = True
    ALLOW_BAN_MULTIDEVICE_USER_AUTO = False

    # 日志
    ALLOW_INFO_LOG = True
    ALLOW_WARNING_LOG = True

    # 注册默认记忆源点
    DEFAULT_MEMORIES = 114514

    UPDATE_WITH_NEW_CHARACTER_DATA = True

    # 全解锁
    CHARACTER_FULL_UNLOCK = True
    WORLD_SONG_FULL_UNLOCK = True
    WORLD_SCENERY_FULL_UNLOCK = True
    SAVE_FULL_UNLOCK = False
