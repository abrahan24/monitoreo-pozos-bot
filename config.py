import os
from zoneinfo import ZoneInfo

USERNAME = os.getenv("LEM_USERNAME")
PASSWORD = os.getenv("LEM_PASSWORD")
TOKEN = os.getenv("TELEGRAM_TOKEN")
CHATS = [c.strip() for c in os.getenv("CHAT_IDS", "").split(",") if c.strip()]
ADMIN_ID = os.getenv("ADMIN_ID")
_chat_id = os.getenv("TELEGRAM_ALERT_CHAT_ID")
TELEGRAM_ALERT_CHAT_ID = int(_chat_id) if _chat_id else None

LOGIN_URL = "http://login.lemsystem.cl/"
PANEL_URL = "http://optimus.lemsystem.cl/LemSense.php"
AGROCLIMA_URL = "https://www.agroclima.cl/InfoInforme/Evapotranspiracion?codigo=270026"

T365_USERNAME = os.getenv("T365_USERNAME")
T365_PASSWORD = os.getenv("T365_PASSWORD")
T365_LOGIN_URL = os.getenv("T365_LOGIN_URL", "https://telemetria365.com/_t365/login.php")
T365_DATA_URL = os.getenv("T365_DATA_URL", "https://telemetria365.com/_t365/index1_last_tx.php")
T365_TITLE = os.getenv("T365_TITLE", "Bomba piscina")
T365_CAUDAL_MINIMO = float(os.getenv("T365_CAUDAL_MINIMO", "40"))
T365_CAUDAL_BAJA_DELTA = float(os.getenv("T365_CAUDAL_BAJA_DELTA", "1.0"))
T365_CHECK_INTERVAL = int(os.getenv("T365_CHECK_INTERVAL", "120"))
T365_REPORTE_INTERVAL = int(os.getenv("T365_REPORTE_INTERVAL", "3600"))
T365_RESTART_BROWSER_INTERVAL = int(os.getenv("T365_RESTART_BROWSER_INTERVAL", "86400"))
T365_ALERTA_INTERVALO = int(os.getenv("T365_ALERTA_INTERVALO", "120"))
T365_PROXY_SERVER = os.getenv("T365_PROXY_SERVER")
T365_PROXY_USERNAME = os.getenv("T365_PROXY_USERNAME")
T365_PROXY_PASSWORD = os.getenv("T365_PROXY_PASSWORD")

CHECK_INTERVAL = int(os.getenv("LEM_CHECK_INTERVAL", "300"))
REPORTE_INTERVAL = 3600
RESTART_BROWSER_INTERVAL = 86400

FACTOR_LAVADO = 0.10
LLUVIA_EFECTIVA_MM = 0.0

CHILE_TZ = ZoneInfo("America/Santiago")
