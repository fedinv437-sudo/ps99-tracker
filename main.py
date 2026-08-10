import os
import threading
import time
from flask import Flask
import requests

# Простейший веб-сервер для удержания порта на Render Web Service
app = Flask(__name__)


@app.route('/')
def home():
  return 'Bot is running!'


def run_web_server():
  port = int(os.environ.get('PORT', 10000))
  app.run(host='0.0.0.0', port=port)


# --- НАСТРОЙКИ БОТА ---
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
      name = data.get('Name', CLAN_NAME)

      # 1. Пробуем взять очки из основного поля
      points = data.get('Points', 0)

      # 2. Если там 0, ищем очки текущей клановой битвы (Battles)
      if points == 0 and 'Battles' in data:
        battles = data.get('Battles', {})
        for battle_id, battle_data in battles.items():
          p = battle_data.get('Points', 0)
          if p > 0:
            points = p
            break

      members = len(data.get('Members', []))
      max_members = data.get('MemberCapacity', 50)

      text = (
          f'📊 **СТАТУС КЛАНА [{name}]**\n'
          f'───────────────────\n'
          f'🏆 **Очки (Points):** `{points:,}`\n'
          f'👥 **Участники:** `{members}/{max_members}`\n\n'
          f'🔄 *Авто-обновление каждые 15 минут*'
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
      print('Первое сообщение отправлено!')
  else:
    url = f'https://api.telegram.org/bot{BOT_TOKEN}/editMessageText'
    payload = {
        'chat_id': CHAT_ID,
        'message_id': MESSAGE_ID,
        'text': text,
        'parse_mode': 'Markdown',
    }
    requests.post(url, json=payload)
    print('Сообщение успешно обновлено!')


def bot_loop():
  print('Трекер клана SESR запущен...')
  while True:
    update_tracker()
    time.sleep(900)


if __name__ == '__main__':
  # Запускаем трекер в отдельном потоке
  threading.Thread(target=bot_loop, daemon=True).start()
  # Запускаем веб-сервер в основном потоке
  run_web_server()
  
