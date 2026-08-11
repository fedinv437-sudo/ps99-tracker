import os
import threading
import time
from datetime import datetime, timedelta
from flask import Flask
import requests

app = Flask(__name__)

@app.route("/")
def home():
    return "Bot is running!"

def run_web_server():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)

# --- НАСТРОЙКИ ---
BOT_TOKEN = "8922936719:AAFd3M-3wC3CDl0NJt96ryPjQ6A8u1wLQUQ"
CHAT_ID = "-1004391125050"
THREAD_ID = 37

CLAN_NAME = "SESR"
API_URL = f"https://ps99.biggamesapi.io/api/clan/{CLAN_NAME}"
MESSAGE_ID = None

points_history = []

def format_number(num):
    if num >= 1_000_000:
        return f"{num / 1_000_000:.2f}m"
    elif num >= 1_000:
        return f"{num / 1_000:.2f}k"
    return str(num)

def format_time(seconds):
    if seconds <= 0 or seconds > 86400 * 30:
        return "Никогда / ∞"
    
    d = int(seconds // 86400)
    h = int((seconds % 86400) // 3600)
    m = int((seconds % 3600) // 60)
    
    if d > 0:
        return f"{d}д {h}ч {m}м"
    elif h > 0:
        return f"{h}ч {m}м"
    return f"{m}м"

def get_roblox_usernames(user_ids):
    if not user_ids:
        return {}
    try:
        url = "https://users.roblox.com/v1/users"
        payload = {"userIds": user_ids, "excludeBannedUsers": False}
        res = requests.post(url, json=payload, timeout=10).json()
        names_map = {}
        for user in res.get("data", []):
            names_map[str(user["id"])] = user.get("name") or user.get("displayName")
        return names_map
    except Exception as e:
        print(f"Ошибка получения ников Roblox: {e}")
        return {}

def fetch_leaderboard_around(target_place):
    """Скачивает нужную страницу топа с учетом пагинации Big Games"""
    page = ((target_place - 1) // 100) + 1
    url = f"https://ps99.biggamesapi.io/api/clans?page={page}&pageSize=100"
    try:
        res = requests.get(url, timeout=10).json()
        if res.get("status") == "ok":
            return res.get("data", [])
    except Exception as e:
        print(f"Ошибка загрузки страницы {page}: {e}")
    return []

def analyze_clan_race(current_place, current_points, current_speed_per_sec):
    try:
        clans_data = fetch_leaderboard_around(current_place)
        
        # Если соседи на стыке страниц (например, 100 и 101 место), докачаем соседнюю страницу
        if current_place % 100 == 1 or current_place % 100 == 0:
            prev_page_clans = fetch_leaderboard_around(current_place - 1)
            clans_data.extend(prev_page_clans)

        upper_clan = None
        lower_clan = None

        for index, item in enumerate(clans_data, start=1):
            p = item.get("Place") or item.get("place")
            # Если место не указано явно в объекте, высчитываем по порядку на странице
            if not p and "page" in item:
                p = (item["page"] - 1) * 100 + index

            if p == current_place - 1:
                upper_clan = item
            elif p == current_place + 1:
                lower_clan = item

        race_text = ""
        
        if upper_clan:
            up_name = upper_clan.get("Name") or upper_clan.get("Clan") or f"#{current_place - 1}"
            up_pts = upper_clan.get("Points") or upper_clan.get("points") or 0
            diff = up_pts - current_points + 1
            
            if diff > 0:
                race_text += f"⬆️ **Чтобы обогнать [{up_name}]:** нужно `{format_number(diff)}` очк.\n"
                if current_speed_per_sec > 0:
                    est_sec = diff / current_speed_per_sec
                    race_text += f"⏱ **Примерное время обгона:** `~{format_time(est_sec)}`\n"

        if lower_clan:
            low_name = lower_clan.get("Name") or lower_clan.get("Clan") or f"#{current_place + 1}"
            low_pts = lower_clan.get("Points") or lower_clan.get("points") or 0
            diff_back = current_points - low_pts
            
            if diff_back >= 0:
                race_text += f"🔻 **Опасность снизу:** [{low_name}] отстаёт на `{format_number(diff_back)}` очк.\n"

        return race_text
    except Exception as e:
        print(f"Ошибка расчёта гонки кланов: {e}")
    return ""

def calculate_speed_and_gain(current_points):
    now = datetime.now()
    points_history.append((now, current_points))
    
    one_day_ago = now - timedelta(hours=24)
    while points_history and points_history[0][0] < one_day_ago:
        points_history.pop(0)

    speed_per_sec = 0
    gain_24h_text = "Расчёт..."

    if len(points_history) > 1:
        oldest_time, oldest_points = points_history[0]
        time_diff = (now - oldest_time).total_seconds()
        pts_diff = current_points - oldest_points

        if time_diff > 0 and pts_diff >= 0:
            speed_per_sec = pts_diff / time_diff
            gain_24h = speed_per_sec * 86400
            gain_24h_text = f"+{format_number(gain_24h)}"

    return speed_per_sec, gain_24h_text

def get_clan_text():
    try:
        response = requests.get(API_URL, timeout=15).json()
        if response.get("status") == "ok":
            data = response["data"]
            name = data.get("Name", CLAN_NAME)
            clan_level = data.get("Level", 1)

            points = 0
            place_num = 0
            place = "N/A"
            battles = data.get("Battles", {})

            ninja_battle = battles.get("NinjaBattle2026", {})
            if ninja_battle:
                points = ninja_battle.get("Points", 0)
                place_num = ninja_battle.get("Place", 0)
                place = str(place_num)
            elif battles:
                ninja_battle = list(battles.values())[-1]
                points = ninja_battle.get("Points", 0)
                place_num = ninja_battle.get("Place", 0)
                place = str(place_num)

            speed_per_sec, gain_24h = calculate_speed_and_gain(points)
            
            race_info = ""
            if place_num > 1:
                race_info = analyze_clan_race(place_num, points, speed_per_sec)

            members_list = data.get("Members", [])
            members_count = len(members_list)
            max_members = data.get("MemberCapacity", 50)

            battle_points = {}
            point_data = ninja_battle.get("PointData") or ninja_battle.get("PointContributions", [])
            if isinstance(point_data, list):
                for item in point_data:
                    u_id = str(item.get("UserID", item.get("User", "")))
                    p = item.get("Points", item.get("PointContribution", 0))
                    if u_id:
                        battle_points[u_id] = p
            elif isinstance(point_data, dict):
                for u_id, p in point_data.items():
                    battle_points[str(u_id)] = p

            user_ids = []
            for m in members_list:
                u_id = m.get("UserID") or m.get("ID") or (m.get("User") if isinstance(m, dict) else None)
                if u_id and str(u_id).isdigit():
                    user_ids.append(int(u_id))

            names_map = get_roblox_usernames(user_ids)

            parsed_members = []
            for m in members_list:
                if isinstance(m, dict):
                    u_id_str = str(m.get("UserID") or m.get("ID") or m.get("User") or "")
                    p = battle_points.get(u_id_str, 0)
                    if not p:
                        p = m.get("Points", 0) or m.get("PointContribution", 0) or m.get("PointsContributed", 0)
                else:
                    u_id_str = str(m)
                    p = battle_points.get(u_id_str, 0)

                username = names_map.get(u_id_str, f"User_{u_id_str}")
                parsed_members.append({"name": username, "points": p})

            parsed_members.sort(key=lambda x: x["points"], reverse=True)

            all_players_text = ""
            for i, m in enumerate(parsed_members, start=1):
                p_formatted = f"{m['points']:,}".replace(",", " ")
                if i == 1:
                    prefix = "🥇 "
                elif i == 2:
                    prefix = "🥈 "
                elif i == 3:
                    prefix = "🥉 "
                else:
                    prefix = f"{i}. "

                all_players_text += f"{prefix}`{m['name']}` — **{p_formatted}**\n"

            formatted_points = format_number(points)

            text = (
                f"🛡️ **КЛАН [{name}]**\n"
                f"───────────────────\n"
                f"🛡️ **Место в Битве:** `#{place}`\n"
                f"🔷 **Уровень клана:** `{clan_level}`\n"
                f"⭐ **Очки битвы:** `{formatted_points}` (`{points:,}`)\n"
                f"📈 **Прирост за 24ч:** `{gain_24h}`\n"
                f"{race_info}"
                f"👥 **Участники:** `{members_count}/{max_members}`\n\n"
                f"👑 **ТОП ИГРОКОВ:**\n"
                f"{all_players_text}\n"
                f"🔄 *Обновление каждую минуту*"
            )
            return text
    except Exception as e:
        print(f"Ошибка получения данных API: {e}")
    return None

def update_tracker():
    global MESSAGE_ID
    text = get_clan_text()

    if not text:
        return

    if MESSAGE_ID is None:
        url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
        payload = {
            "chat_id": CHAT_ID,
            "message_thread_id": THREAD_ID,
            "text": text,
            "parse_mode": "Markdown",
        }
        res = requests.post(url, json=payload).json()
        if res.get("ok"):
            MESSAGE_ID = res["result"]["message_id"]
    else:
        url = f"https://api.telegram.org/bot{BOT_TOKEN}/editMessageText"
        payload = {
            "chat_id": CHAT_ID,
            "message_id": MESSAGE_ID,
            "text": text,
            "parse_mode": "Markdown",
        }
        requests.post(url, json=payload)

def bot_loop():
    while True:
        update_tracker()
        time.sleep(60)

if __name__ == "__main__":
    threading.Thread(target=bot_loop, daemon=True).start()
    run_web_server()
        
