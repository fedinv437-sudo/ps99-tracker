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
THREAD_ID = 37  # ID темы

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

      if "NinjaBattle2026" in battles:
        ninja = battles["NinjaBattle2026"]
        points = ninja.get("Points", 0)
        place = ninja.get("Place", "N/A")
      elif battles:
        last_battle = list(battles.values())[-1]
        points = last_battle.get("Points", 0)
        place = last_battle.get("Place", "N/A")

      members_list = data.get("Members", [])
      members_count = len(members_list)
      max_members = data.get("MemberCapacity", 50)

      # Сортировка участников по очкам (от бóльшего к меньшему)
      def get_user_points(m):
        return m.get("Points", 0) or m.get("PointContribution", 0)

      sorted_members = sorted(members_list, key=get_user_points, reverse=True)

      # Формируем список ВСЕХ игроков
      all_players_text = ""
      for i, member in enumerate(sorted_members, start=1):
        username = member.get("Name", f"User_{i}")
        p = get_user_points(member)
        p_formatted = f"{p:,}".replace(",", " ")
        all_players_text += f"{i}. `{username}` — **{p_formatted}**\n"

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
      print("Сообщение отправлено!")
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
  print("Трекер клана SESR запущен...")
  while True:
    update_tracker()
    time.sleep(30)


if __name__ == "__main__":
  threading.Thread(target=bot_loop, daemon=True).start()
  run_web_server()
  
