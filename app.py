import logging
import os
import threading
from flask import Flask
from bot import main as bot_main  # Импортируем функцию main() из вашего bot.py

# --- Настройка Flask для Render ---
app_flask = Flask(__name__)

@app_flask.route('/')
def home():
    return "Bot is running!"

@app_flask.route('/health')
def health():
    return "OK", 200

def run_flask():
    port = int(os.environ.get('PORT', 5000))
    app_flask.run(host='0.0.0.0', port=port)

# --- Запуск бота и Flask в разных потоках ---
if __name__ == "__main__":
    # Запускаем Flask в отдельном потоке
    flask_thread = threading.Thread(target=run_flask)
    flask_thread.start()
    # Запускаем самого бота
    bot_main()