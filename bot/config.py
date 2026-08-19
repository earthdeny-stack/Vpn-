import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
ADMIN_ID = int(os.getenv("ADMIN_ID", "7880558062"))
FAVORITE_CHANNEL_ID = os.getenv("FAVORITE_CHANNEL_ID", "")  # can be @username or -100...
FAVORITE_CHANNEL_ID_INT = None
try:
    if FAVORITE_CHANNEL_ID and FAVORITE_CHANNEL_ID.lstrip("-").isdigit():
        FAVORITE_CHANNEL_ID_INT = int(FAVORITE_CHANNEL_ID)
except:
    pass

DB_PATH = os.getenv("DB_PATH", "bot_data.db")

# Константы
PASSWORD = "Ember14"
BOT_USERNAME = os.getenv("BOT_USERNAME", "YourBot")  # будет обновляться из getMe

# Rich оформление
APP_NAME = "Ember VPN Activator"
