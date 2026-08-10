      import os
import threading
import time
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


def get_clan_text():
  try:
    response = requests.get(API_URL, timeout=15).json()
    if response.get("status") == "ok":
      data = response["data"]
      name = data.get("Name", CLAN_NAME)

      points = 0
      place = "N/A"
      battles = data.get("Battles", {})

      # Пробуем достать участков из NinjaBattle2026
      ninja_battle = battles.get("NinjaBattle2026", {})
      if ninja_battle:
        points = ninja_battle.get("Points", 0)
        place = ninja_battle.get("Place", "N/A")
      elif battles:
        ninja_battle = list(battles.values())[-1]
        points = ninja_battle.get("Points", 0)
        place = ninja_battle.get("Place", "N/A")

      members_list = data.get("Members", [])
      members_count = len(members_list)
      max_members = data.get("MemberCapacity", 50)

      # Достаем вкладку с очками игроков в конкретной битве
      user_battle_points = {}
      if "PointData" in ninja_battle:
        user_battle_points = ninja_battle.get("PointData", {})
      elif "Users" in ninja_battle:
        user_battle_points = ninja_battle.get("Users", {})

      parsed_members = []
      for m in members_list:
        # Имя может быть в Name, Username или RobloxID
        user_name = m.get("Name") or m.get("Username") or str(m.get("UserID", m.get("ID", "Игрок")))

        # Ищем очки игрока: сначала в турнирном массиве, потом в общем профиле
        u_id = str(m.get("UserID", m.get("ID", "")))
        p = user_battle_points.get(u_id, 0)
        if not p:
          p = m.get("Points", 0) or m.get("PointContribution", 0)

        parsed_members.append({"name": user_name, "points": p})

      # Сортировка по очкам от большего к меньшему
      parsed_members.sort(key=lambda x: x["points"], reverse=True)

      all_players_text = ""
      for i, m in enumerate(parsed_members, start=1):
        p_formatted = f"{m['points']:,}".replace(",", " ")
        all_players_text += f"{i}. `{m['name']}` — **{p_formatted}**\n"

      formatted_points = f"{points:,}".replace(",", " ")

      text = (
          f"📊 **СТАТУС КЛАНА [{name}]**\n"
          f"───────────────────\n"
          f"🏆 **Очки клана:** `{formatted_points}`\n"
          f"🥇 **Место клана:** `{place}`\n"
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
  
