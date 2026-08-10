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

# Хранилище истории очков для расчёта скорости в час
points_history = []  # Список кортежей: (datetime, points)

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

def calculate_points_per_hour(current_points):
    """Вычисляет прирост очков клана за последний час"""
    now = datetime.now()
    points_history.append((now, current_points))
    
    # Удаляем записи старше 1 часа
    one_hour_ago = now - timedelta(hours=1)
    while points_history and points_history[0][0] < one_hour_ago:
        points_history.pop(0)

    # Если есть данные хотя бы за пару минут, считаем прирост и экстраполируем на час
    if len(points_history) > 1:
        oldest_time, oldest_points = points_history[0]
        time_diff_seconds = (now - oldest_time).total_seconds()
        points_diff = current_points - oldest_points

        if time_diff_seconds > 0 and points_diff >= 0:
            # Переводим в почасовой темп
            pph = int((points_diff / time_diff_seconds) * 3600)
            formatted_pph = f"{pph:,}".replace(",", " ")
            return f"🚀 **Очки в час:** `+{formatted_pph}`/ч\n"
            
    return "🚀 **Очки в час:** `Сбор данных...`\n"

def get_clan_text():
    try:
        response = requests.get(API_URL, timeout=15).json()
        if response.get("status") == "ok":
            data = response["data"]
            name = data.get("Name", CLAN_NAME)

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

            # Считаем скорость набора очков
            pph_info = calculate_points_per_hour(points)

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

            formatted_points = f"{points:,}".replace(",", " ")

            text = (
                f"📊 **СТАТУС КЛАНА [{name}]**\n"
                f"───────────────────\n"
                f"🏆 **Очки клана:** `{formatted_points}`\n"
                f"📍 **Место клана:** `{place}`\n"
                f"{pph_info}"
                f"👥 **Участники:** `{members_count}/{max_members}`\n\n"
                f"👑 **СПИСОК ВСЕХ ИГРОКОВ:**\n"
                f"{all_players_text}\n"
                f"🔄 *Авто-обновление каждые 30 секунд*"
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
        time.sleep(30)

if __name__ == "__main__":
    threading.Thread(target=bot_loop, daemon=True).start()
    run_web_server()
    
