"""
Configuration central - Trading Signals Bot
Carga variables de entorno para todos los módulos
"""
import os
from dotenv import load_dotenv

load_dotenv()

# ─── GROQ (Llama 3.3 70B — GRATIS) ────────────────────────────────
# Registro gratuito en: https://console.groq.com
# Límites free: 14,400 req/día | 6,000 tokens/min | 131,072 ctx
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")

# ─── FACEBOOK ─────────────────────────────────────────────────────
FACEBOOK_PAGE_TOKEN = os.getenv("FACEBOOK_PAGE_TOKEN", "")
FACEBOOK_PAGE_ID = os.getenv("FACEBOOK_PAGE_ID", "")

# ─── TELEGRAM ─────────────────────────────────────────────────────
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_FREE_CHANNEL = os.getenv("TELEGRAM_FREE_CHANNEL", "")   # @micanalgratis
TELEGRAM_VIP_CHANNEL = os.getenv("TELEGRAM_VIP_CHANNEL", "")     # @mivipcanal

# ─── UNSPLASH ─────────────────────────────────────────────────────
UNSPLASH_ACCESS_KEY = os.getenv("UNSPLASH_ACCESS_KEY", "")        # Free: 50 req/hora

# ─── BRANDING (actualiza cuando tengas el nombre del canal) ───────
BRAND_NAME       = os.getenv("BRAND_NAME",        "TRADING SIGNALS PRO")
BRAND_TELEGRAM   = os.getenv("BRAND_TELEGRAM",    "@TuCanalVIP")        # Ej: @MisSeñalesVIP
BRAND_TAGLINE    = os.getenv("BRAND_TAGLINE",     "Señales profesionales 24/7")
BRAND_COLOR_HEX  = os.getenv("BRAND_COLOR_HEX",  "#00FF88")             # Color principal


# ─── TIMEFRAMES POR CATEGORÍA DE ACTIVO ──────────────────────────
# Crypto: 1H disponible (mercado 24/7, buena liquidez)
# Forex/Stocks/Commodities: 4H mínimo (datos con 15 min retraso)
ASSET_TIMEFRAMES = {
    "crypto":      {"primary": "1H",  "confirm": "4H", "trend": "1D", "min_score": 28},
    "forex":       {"primary": "4H",  "confirm": "1D", "trend": "1D", "min_score": 30},
    "commodities": {"primary": "4H",  "confirm": "1D", "trend": "1D", "min_score": 30},
    "stocks":      {"primary": "4H",  "confirm": "1D", "trend": "1D", "min_score": 30},
    "indices":     {"primary": "4H",  "confirm": "1D", "trend": "1D", "min_score": 30},
}

# ─── TONO DE PUBLICACIÓN ──────────────────────────────────────────
# Facebook: educativo — "zona de interés", "el precio alcanzó..."
# Telegram Gratis: semi-directo — niveles indicativos
# Telegram VIP: directo — entrada exacta, SL, TP1/2/3
TONE_FACEBOOK  = "educational"   # nunca dice "compra ahora"
TONE_TG_FREE   = "indicative"    # dice los niveles pero con contexto
TONE_TG_VIP    = "direct"        # señal precisa, ejecutable

# ─── DISCLAIMER LEGAL ─────────────────────────────────────────────
DISCLAIMER_SHORT = "⚠️ Solo educativo. No es asesoramiento financiero."
DISCLAIMER_LONG  = (
    "⚠️ AVISO LEGAL: Este contenido es exclusivamente educativo e informativo. "
    "No constituye asesoramiento financiero, de inversión ni recomendación de compra/venta. "
    "Invertir conlleva riesgo de pérdida. Opera solo con capital que puedas permitirte perder."
)

# ─── MERCADOS A ANALIZAR ───────────────────────────────────────────
ASSETS = {
    "crypto": [
        {"symbol": "BTC-USD",  "display": "BTC/USDT",  "emoji": "₿",  "color": "#F7931A"},
        {"symbol": "ETH-USD",  "display": "ETH/USDT",  "emoji": "Ξ",  "color": "#627EEA"},
        {"symbol": "SOL-USD",  "display": "SOL/USDT",  "emoji": "◎",  "color": "#9945FF"},
        {"symbol": "BNB-USD",  "display": "BNB/USDT",  "emoji": "🔶", "color": "#F3BA2F"},
    ],
    "forex": [
        {"symbol": "EURUSD=X", "display": "EUR/USD", "emoji": "💶", "color": "#003399"},
        {"symbol": "GBPUSD=X", "display": "GBP/USD", "emoji": "💷", "color": "#C8102E"},
        {"symbol": "USDJPY=X", "display": "USD/JPY", "emoji": "💴", "color": "#BC002D"},
        {"symbol": "AUDUSD=X", "display": "AUD/USD", "emoji": "🦘", "color": "#00843D"},
    ],
    "commodities": [
        {"symbol": "GC=F",  "display": "GOLD",       "emoji": "🥇", "color": "#FFD700"},
        {"symbol": "SI=F",  "display": "SILVER",     "emoji": "🥈", "color": "#C0C0C0"},
        {"symbol": "CL=F",  "display": "OIL (WTI)",  "emoji": "🛢️",  "color": "#8B4513"},
        {"symbol": "NG=F",  "display": "NAT.GAS",    "emoji": "⚡", "color": "#4169E1"},
    ],
    "stocks": [
        {"symbol": "AAPL",  "display": "APPLE",   "emoji": "🍎", "color": "#555555"},
        {"symbol": "TSLA",  "display": "TESLA",   "emoji": "🚗", "color": "#CC0000"},
        {"symbol": "NVDA",  "display": "NVIDIA",  "emoji": "🎮", "color": "#76B900"},
        {"symbol": "MSFT",  "display": "MICROSOFT","emoji": "🪟", "color": "#00A4EF"},
        {"symbol": "AMZN",  "display": "AMAZON",  "emoji": "📦", "color": "#FF9900"},
    ],
    "indices": [
        {"symbol": "^GSPC",  "display": "S&P 500",   "emoji": "📊", "color": "#1E90FF"},
        {"symbol": "^DJI",   "display": "DOW JONES", "emoji": "🏦", "color": "#228B22"},
        {"symbol": "^IXIC",  "display": "NASDAQ",    "emoji": "💻", "color": "#9370DB"},
    ],
}

# ─── CONFIGURACIÓN DE SEÑALES ──────────────────────────────────────
SIGNALS_FACEBOOK_COUNT = 4      # Señales gratis en Facebook
SIGNALS_TELEGRAM_FREE_COUNT = 3 # Señales en canal gratuito de Telegram
SIGNALS_TELEGRAM_VIP_COUNT = 10 # Señales en canal VIP

TIMEFRAMES = ["1h", "4h", "1d"]  # Marcos temporales a analizar

# ─── IMAGEN ───────────────────────────────────────────────────────
IMAGE_WIDTH = 1080
IMAGE_HEIGHT = 1080
OUTPUT_DIR = "outputs"

# Temas de búsqueda en Unsplash por categoría
UNSPLASH_THEMES = {
    "crypto":     "cryptocurrency bitcoin blockchain dark",
    "forex":      "currency exchange finance trading",
    "commodities":"gold silver oil commodity natural",
    "stocks":     "stock market wall street finance",
    "indices":    "financial charts trading floor",
    "default":    "finance trading abstract dark",
}
