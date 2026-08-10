import os
import threading
import time
from flask import Flask
import requests

app = Flask(__name__)


@app.route('/')
def home():
  return 'Bot is running!'


def run_web_server():
  port = int(os.environ.get('PORT', 10000))
  app.run(host='0.0.0.0', port=port)


BOT_TOKEN = '8922936719:AAFd3M-3wC3CDl0NJt96ryPjQ6A8u1wLQUQ'
CHAT_ID = '-1003973569356'
CLAN_NAME = 'SESR'

API_URL = f'https://ps99.biggamesapi.io/api/clan/{CLAN_NAME}'
MESSAGE_ID = None


def get_clan_text():
  try:
    response = requests.get(API_URL, timeout=15).json()
    if response.get('status') == 'ok':
      data = response['data']

      # Основные ключи верхнего уровня
      keys = list(data.keys())

      # Пробуем вытащить данные из Battles
      battles_summary = []
      battles = data.get('Battles', {})
      for b_id, b_data in battles.items():
        b_points = b_data.get('Points', 'N/A')
        b_place = b_data.get('Place', 'N/A')
        battles_summary.append(f'• {b_id}: P={b_points}, Place={b_place}')

      battles_text = '\n'.join(battles_summary) if battles_summary else 'Пусто'

      text = (
          f'🔍 **ДИАГНОСТИКА API [{CLAN_NAME}]**\n'
          f'───────────────────\n'
          f'📌 **Main Points:** `{data.get("Points", 0):,}`\n'
          f'📌 **Ключи в data:** `{keys}`\n\n'
          f'⚔️ **Вложенность Battles:**\n{battles_text}'
      )
      return text
  except Exception as e:
    print(f'Ошибка получения данных API: {e}')
  return None


def update_tracker():
  global MESSAGE_ID
  text = get_clan_text()

  if not text:
    return

  if MESSAGE_ID is None:
    url = f'https://api.telegram.org/bot{BOT_TOKEN}/sendMessage'
    payload = {'chat_id': CHAT_ID, 'text': text, 'parse_mode': 'Markdown'}
    res = requests.post(url, json=payload).json()
    if res.get('ok'):
      MESSAGE_ID = res['result']['message_id']
  else:
    url = f'https://api.telegram.org/bot{BOT_TOKEN}/editMessageText'
    payload = {
        'chat_id': CHAT_ID,
        'message_id': MESSAGE_ID,
        'text': text,
        'parse_mode': 'Markdown',
    }
    requests.post(url, json=payload)


def bot_loop():
  while True:
    update_tracker()
    time.sleep(30)  # Быстрое обновление для тестов


if __name__ == '__main__':
  threading.Thread(target=bot_loop, daemon=True).start()
  run_web_server()
  
