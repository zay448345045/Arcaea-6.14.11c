from io import BytesIO
from os import path
from time import time

from PIL import Image, ImageDraw, ImageFont

from .config_manager import Config
from .error import NoData
from .sql import Connect

# 布局常量
CANVAS_W, CANVAS_H = 2400, 3800
COLS = 3
ENTRY_H = 280
ENTRIES_START_Y = 850
COVER_SIZE = 200
ENTRY_W = 800

# 颜色
C_BLACK = (10, 10, 10)
C_WHITE = (255, 255, 255)
C_GRAY = (100, 100, 100)
C_LIGHT_GRAY = (200, 200, 200)
C_PURPLE = (114, 73, 118)
C_YELLOW = (172, 149, 58)
C_MISS_GRAY = (120, 120, 120)
C_STAT_BG = (230, 230, 230)
C_STAT_BORDER = (100, 100, 100)
C_WATERMARK = (230, 230, 230)
C_WM_BORDER = (100, 100, 255)

# 难度颜色
DIFF_COLORS = {
    0: (102, 153, 204),   # PST
    1: (102, 187, 102),   # PRS
    2: (204, 102, 102),   # FTR
    3: (170, 102, 204),   # BYD
    4: (204, 153, 102),   # ETR
}
DIFF_NAMES = {0: 'PST', 1: 'PRS', 2: 'FTR', 3: 'BYD', 4: 'ETR'}

# PTT 徽章阈值
PTT_BADGES = [(3.5, 0), (7.0, 1), (10.0, 2), (11.0, 3), (12.0, 4), (12.5, 5), (13.0, 6)]

ASSET_DIR = path.join(path.dirname(path.dirname(__file__)), 'assets', 'renderer')


def _try_load_font(names, size):
    for name in names:
        font_path = path.join(ASSET_DIR, name)
        if path.exists(font_path):
            try:
                return ImageFont.truetype(font_path, size)
            except Exception:
                continue
    return ImageFont.load_default()


def _load_cover(song_id):
    song_dir = Config.SONG_FILE_FOLDER_PATH
    for p in [
        path.join(ASSET_DIR, 'covers', f'{song_id}.jpg'),
        path.join(song_dir, song_id, 'base_256.jpg'),
        path.join(song_dir, song_id, 'base.jpg'),
    ]:
        if path.exists(p):
            try:
                return Image.open(p).convert('RGB').resize((COVER_SIZE, COVER_SIZE))
            except Exception:
                continue
    return Image.new('RGB', (COVER_SIZE, COVER_SIZE), (25, 25, 25))


def _load_character_icon(character_id):
    for p in [
        path.join(ASSET_DIR, 'char', f'{character_id}_icon.png'),
        path.join(ASSET_DIR, 'char', '0_icon.png'),
    ]:
        if path.exists(p):
            try:
                return Image.open(p).convert('RGBA').resize((250, 250))
            except Exception:
                continue
    return None


def _get_ptt_badge_index(ptt):
    ptt_val = ptt / 100.0
    badge = 0
    for threshold, idx in PTT_BADGES:
        if ptt_val >= threshold:
            badge = idx
    if ptt_val >= 13.0:
        badge = 7
    return badge


def _draw_text_outlined(draw, pos, text, font, fill, outline_fill=(0, 0, 0), outline_width=2):
    x, y = pos
    for dx in range(-outline_width, outline_width + 1):
        for dy in range(-outline_width, outline_width + 1):
            if dx != 0 or dy != 0:
                draw.text((x + dx, y + dy), text, font=font, fill=outline_fill)
    draw.text(pos, text, font=font, fill=fill)


def _load_b30_entries(c, user_id, limit=30):
    c.execute('''
        SELECT b.song_id, b.difficulty, b.score, b.shiny_perfect_count,
               b.perfect_count, b.near_count, b.miss_count, b.time_played, b.rating
        FROM best_score b
        WHERE b.user_id = ?
        ORDER BY b.rating DESC, b.score DESC
        LIMIT ?
    ''', (user_id, limit))
    return c.fetchall()


def _load_r10_entries(c, user_id, limit=10):
    c.execute('''
        WITH ranked_songs AS (
            SELECT r.*, ROW_NUMBER() OVER (
                PARTITION BY r.song_id
                ORDER BY r.rating DESC, r.score DESC
            ) AS song_rank
            FROM recent30 r
            WHERE r.user_id = ? AND r.song_id != ''
        )
        SELECT song_id, difficulty, score, shiny_perfect_count,
               perfect_count, near_count, miss_count, time_played, rating
        FROM ranked_songs
        WHERE song_rank = 1
        ORDER BY rating DESC, score DESC
        LIMIT ?
    ''', (user_id, limit))
    return c.fetchall()


def _load_chart_map(c, song_ids):
    if not song_ids:
        return {}
    c.execute(f'''
        SELECT song_id, name, rating_pst, rating_prs, rating_ftr, rating_byn, rating_etr
        FROM chart WHERE song_id IN ({','.join(['?'] * len(song_ids))})
    ''', list(song_ids))
    result = {}
    for row in c.fetchall():
        result[row[0]] = {
            'name': row[1] or row[0],
            'ratings': [row[2], row[3], row[4], row[5], row[6]]
        }
    return result


def _load_profile(c, user_id):
    c.execute('SELECT name, user_code, rating_ptt, character_id FROM user WHERE user_id=?', (user_id,))
    row = c.fetchone()
    if not row:
        raise NoData('No user.', 108, -3)
    return {
        'name': row[0],
        'user_code': row[1],
        'rating_ptt': row[2],
        'character_id': row[3],
    }


def generate_score_image(user_id, mode='b30'):
    with Connect() as c:
        profile = _load_profile(c, user_id)

        if mode == 'b30':
            entries = _load_b30_entries(c, user_id, 30)
            title = 'Player Bests'
            limit = 30
        elif mode == 'r10':
            entries = _load_r10_entries(c, user_id, 10)
            title = 'Player Recents'
            limit = 10
        else:
            entries = _load_b30_entries(c, user_id, 30)
            title = 'Player Bests'
            limit = 30

        song_ids = list(set(e[0] for e in entries if e[0]))
        chart_map = _load_chart_map(c, song_ids)

    # 字体加载
    font_main = _try_load_font(['Exo-Regular.ttf'], 36)
    font_score = _try_load_font(['Exo-Regular.ttf'], 42)
    font_title = _try_load_font(['GeosansLight.ttf'], 80)
    font_stat = _try_load_font(['Exo-SemiBold.ttf'], 48)
    font_small = _try_load_font(['Exo-Regular.ttf'], 28)
    font_rank = _try_load_font(['Exo-Regular.ttf'], 32)
    font_name = _try_load_font(['Exo-Regular.ttf', 'yahei.ttf'], 32)
    font_diff = _try_load_font(['Exo-Regular.ttf'], 24)
    font_wm = _try_load_font(['NotoSansCJKsc-Regular.otf', 'yahei.ttf'], 28)

    canvas = Image.new('RGB', (CANVAS_W, CANVAS_H), C_WHITE)
    draw = ImageDraw.Draw(canvas)

    # 标题栏
    draw.rectangle([(0, 50), (CANVAS_W, 250)], fill=(40, 40, 60))
    _draw_text_outlined(draw, (100, 80), title, font_title, C_WHITE)

    # 角色头像
    char_icon = _load_character_icon(profile['character_id'])
    if char_icon:
        canvas.paste(char_icon, (100, 275), char_icon if char_icon.mode == 'RGBA' else None)

    # PTT 徽章区域
    ptt_val = profile['rating_ptt'] / 100.0
    badge_idx = _get_ptt_badge_index(profile['rating_ptt'])
    badge_path = path.join(ASSET_DIR, f'rating_{badge_idx}.png')
    if path.exists(badge_path):
        try:
            badge = Image.open(badge_path).convert('RGBA').resize((160, 160))
            canvas.paste(badge, (380, 330), badge)
        except Exception:
            pass

    # PTT 数值
    _draw_text_outlined(draw, (560, 360), f'{ptt_val:.2f}', font_stat, C_WHITE, (70, 70, 70))

    # 玩家名和 ID
    _draw_text_outlined(draw, (100, 540), profile['name'], font_stat, C_WHITE)
    _draw_text_outlined(draw, (100, 600), f'ID: {profile["user_code"]}', font_main, C_LIGHT_GRAY)

    # 汇总统计
    if mode == 'b30' and entries:
        ptt_sum = sum((e[8] or 0) for e in entries)
        b30_avg = ptt_sum / 30.0
        # 反推 R10 均值
        total_ptt = profile['rating_ptt'] / 100.0
        r10_avg = (total_ptt * 40 - ptt_sum / 100.0) / 10.0 if total_ptt > 0 else 0
        # 理论最高 PTT
        top10_sum = sum((e[8] or 0) for e in entries[:10])
        max_ptt = (ptt_sum / 100.0 + top10_sum / 100.0) / 40.0

        stat_y = 660
        for label, val in [('Best 30 Avg', b30_avg / 100.0), ('Recent 10 Avg', r10_avg), ('Max PTT', max_ptt)]:
            draw.rectangle([(100, stat_y), (700, stat_y + 50)], fill=C_STAT_BG, outline=C_STAT_BORDER)
            draw.text((110, stat_y + 5), f'{label}: {val:.3f}', font=font_small, fill=C_BLACK)
            stat_y += 55

    # 成绩条目
    for idx, entry in enumerate(entries):
        song_id, difficulty, score, shiny_p, perfect, near, miss, time_played, rating = entry
        col = idx % COLS
        row = idx // COLS
        base_x = col * ENTRY_W
        base_y = ENTRIES_START_Y + row * ENTRY_H

        if base_y + ENTRY_H > CANVAS_H - 100:
            break

        # 条目底板
        draw.rectangle(
            [(base_x + 10, base_y + 5), (base_x + ENTRY_W - 10, base_y + ENTRY_H - 5)],
            fill=(245, 245, 250), outline=(220, 220, 225)
        )

        # 封面图
        cover = _load_cover(song_id)
        canvas.paste(cover, (base_x + 30, base_y + 40))

        # 排名
        rank_text = f'#{idx + 1}'
        draw.text((base_x + 250, base_y + 15), rank_text, font=font_rank, fill=C_GRAY)

        # 歌曲名
        chart_info = chart_map.get(song_id, {})
        song_name = chart_info.get('name', song_id)
        if len(song_name) > 22:
            song_name = song_name[:20] + '..'
        draw.text((base_x + 260, base_y + 40), song_name, font=font_name, fill=C_BLACK)

        # 分数
        score_text = f'{score:09d}'
        draw.text((base_x + 260, base_y + 78), score_text, font=font_score, fill=C_BLACK)

        # 难度标签
        diff = difficulty if difficulty in DIFF_COLORS else 0
        diff_color = DIFF_COLORS[diff]
        diff_name = DIFF_NAMES.get(diff, '???')
        draw.rectangle(
            [(base_x + 260, base_y + 135), (base_x + 350, base_y + 165)],
            fill=diff_color
        )
        draw.text((base_x + 270, base_y + 136), diff_name, font=font_diff, fill=C_WHITE)

        # 定数 >> Rating
        ratings = chart_info.get('ratings', [0, 0, 0, 0, 0])
        chart_const = ratings[diff] / 10.0 if ratings[diff] and ratings[diff] > 0 else 0
        rating_val = (rating or 0) / 100.0
        draw.text((base_x + 360, base_y + 130), f'{chart_const:.1f} >> {rating_val:.3f}', font=font_small, fill=C_BLACK)

        # 判定详情
        judge_y = base_y + 180
        draw.text((base_x + 260, judge_y), f'P: {perfect}', font=font_small, fill=C_PURPLE)
        draw.text((base_x + 400, judge_y), f'({shiny_p})', font=font_small, fill=C_PURPLE)
        draw.text((base_x + 260, judge_y + 28), f'F: {near}', font=font_small, fill=C_YELLOW)
        draw.text((base_x + 400, judge_y + 28), f'L: {miss}', font=font_small, fill=C_MISS_GRAY)

        # 游玩天数
        if time_played and time_played > 0:
            days = int((time() * 1000 - time_played) / 86400000)
            draw.text((base_x + 650, base_y + 240), f'{days}d', font=font_small, fill=C_GRAY)

    # 底部水印
    _draw_text_outlined(
        draw, (100, CANVAS_H - 60),
        f'Moli Arcaea Server | Generated at {int(time())}',
        font_wm, C_WATERMARK, C_WM_BORDER
    )

    buf = BytesIO()
    canvas.save(buf, format='PNG')
    buf.seek(0)
    return buf
