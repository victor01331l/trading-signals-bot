"""
signal_generator.py - Genera señales de trading usando IA (Groq / Llama 3)
Combina análisis técnico + Groq gratuito para señales de alta calidad
"""
import json
import logging
import requests
from config import GROQ_API_KEY
from src.data_fetcher import (
    fetch_asset_data, add_indicators, analyze_trend,
    calculate_sl_tp, get_current_price, format_price,
    ASSETS  # re-export para uso externo si hace falta
)
# Re-importar ASSETS desde config
from config import ASSETS, TIMEFRAMES, SIGNALS_FACEBOOK_COUNT, SIGNALS_TELEGRAM_VIP_COUNT

logger = logging.getLogger(__name__)


def ask_groq(prompt: str, system: str = "") -> str:
    """
    Llama a Groq API con Llama 3.3 70B.
    Completamente GRATIS: 14,400 req/día, 6,000 tokens/min.
    Documentación: https://console.groq.com/docs/openai
    """
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {GROQ_API_KEY}",
    }
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})

    body = {
        "model": "llama-3.3-70b-versatile",
        "messages": messages,
        "max_tokens": 512,
        "temperature": 0.3,
        "response_format": {"type": "json_object"},
    }

    try:
        r = requests.post(
            "https://api.groq.com/openai/v1/chat/completions",
            json=body, headers=headers, timeout=30
        )
        r.raise_for_status()
        data = r.json()
        return data["choices"][0]["message"]["content"]
    except Exception as e:
        logger.error(f"Error calling Groq: {e}")
        return ""

ask_claude = ask_groq  # alias de compatibilidad


def generate_signal_for_asset(asset: dict, category: str) -> dict | None:
    """
    Genera una señal completa para un activo:
    1. Descarga datos históricos
    2. Calcula indicadores técnicos
    3. Pide a Claude que interprete y genere el análisis
    4. Calcula SL/TP con ATR
    
    Returns:
        dict con todos los datos de la señal, o None si no hay señal clara
    """
    symbol  = asset["symbol"]
    display = asset["display"]

    logger.info(f"Analizando {display} ({symbol})...")

    # ── 1. Obtener datos en el mejor timeframe ────────────────
    timeframe_map = {"1h": ("5d", "1h"), "4h": ("1mo", "1h"), "1d": ("3mo", "1d")}
    best_tf = "4h"
    period, interval = timeframe_map[best_tf]

    df = fetch_asset_data(symbol, period=period, interval=interval)
    if df is None or len(df) < 30:
        return None

    df = add_indicators(df)
    if df is None or df.empty:
        return None

    # ── 2. Análisis técnico local ─────────────────────────────
    trend    = analyze_trend(df)
    direction = trend["direction"]

    if direction == "NEUTRAL" or trend["strength_pct"] < 25:
        logger.info(f"  → {display}: señal débil, descartado")
        return None

    levels = calculate_sl_tp(df, direction)
    if not levels:
        return None

    price = levels["entry"]
    fp = lambda x: format_price(x, symbol)

    # ── 3. Claude interpreta la señal ────────────────────────
    indicators_summary = "\n".join(trend["signals"])
    system_prompt = (
        "Eres un analista técnico experto en trading con 15 años de experiencia. "
        "Analizas señales de mercado de forma objetiva y concisa. "
        "Responde SOLO en JSON válido, sin texto adicional ni bloques de código."
    )

    user_prompt = f"""
Analiza esta señal de trading y genera un análisis breve y profesional.

ACTIVO: {display} ({category.upper()})
DIRECCIÓN: {direction}
PRECIO ENTRADA: {fp(price)}
STOP LOSS:      {fp(levels['sl'])}  ({levels['sl_pct']}%)
TP1:            {fp(levels['tp1'])} ({levels['tp1_pct']}%)
TP2:            {fp(levels['tp2'])} ({levels['tp2_pct']}%)
FUERZA SEÑAL:   {trend['strength_label']} ({trend['strength_pct']}%)
TIMEFRAME:      4H

INDICADORES QUE CONFIRMAN:
{indicators_summary}

Devuelve un JSON con esta estructura exacta:
{{
  "analysis_short": "análisis en 1-2 líneas (máx 120 chars)",
  "analysis_long":  "análisis detallado en 3-4 líneas para suscriptores VIP",
  "reason_emoji":   "1-2 emojis que representan el motivo principal",
  "confidence":     85,
  "risk_reward":    "1:2.3",
  "best_timeframe": "4H",
  "market_context": "frase corta sobre el contexto del mercado"
}}
"""
    raw = ask_claude(user_prompt, system_prompt)

    try:
        # Limpiar posibles bloques de código
        clean = raw.strip().lstrip("```json").lstrip("```").rstrip("```").strip()
        ai_data = json.loads(clean)
    except Exception:
        ai_data = {
            "analysis_short":  f"Señal {direction} con confluencia de indicadores técnicos.",
            "analysis_long":   "RSI, MACD y EMAs confirman la dirección. Gestión de riesgo con ATR dinámico.",
            "reason_emoji":    "📊",
            "confidence":      trend["strength_pct"],
            "risk_reward":     f"1:{round(levels['tp2_pct']/levels['sl_pct'], 1)}",
            "best_timeframe":  "4H",
            "market_context":  "Mercado en tendencia definida.",
        }

    # ── 4. Construir señal final ──────────────────────────────
    signal = {
        "symbol":       symbol,
        "display":      display,
        "category":     category,
        "emoji":        asset["emoji"],
        "color":        asset.get("color", "#00FF88"),
        "direction":    direction,
        "entry":        price,
        "sl":           levels["sl"],
        "tp1":          levels["tp1"],
        "tp2":          levels["tp2"],
        "tp3":          levels["tp3"],
        "sl_pct":       levels["sl_pct"],
        "tp1_pct":      levels["tp1_pct"],
        "tp2_pct":      levels["tp2_pct"],
        "tp3_pct":      levels["tp3_pct"],
        "timeframe":    ai_data.get("best_timeframe", "4H"),
        "strength":     trend["strength_label"],
        "strength_pct": trend["strength_pct"],
        "confidence":   ai_data.get("confidence", 70),
        "risk_reward":  ai_data.get("risk_reward", "1:2"),
        "analysis_short": ai_data.get("analysis_short", ""),
        "analysis_long":  ai_data.get("analysis_long", ""),
        "reason_emoji":   ai_data.get("reason_emoji", "📊"),
        "market_context": ai_data.get("market_context", ""),
        "format_entry":   fp(price),
        "format_sl":      fp(levels["sl"]),
        "format_tp1":     fp(levels["tp1"]),
        "format_tp2":     fp(levels["tp2"]),
        "format_tp3":     fp(levels["tp3"]),
    }

    logger.info(f"  ✅ {display}: {direction} | {trend['strength_label']} | RR {signal['risk_reward']}")
    return signal


def select_best_signals(n_facebook: int = 4, n_vip: int = 10) -> tuple[list, list]:
    """
    Analiza todos los activos configurados y selecciona las mejores señales.
    
    Returns:
        (signals_facebook, signals_vip)
        signals_facebook: subset de señales para Facebook (más claras)
        signals_vip:      todas las mejores señales para Telegram VIP
    """
    all_signals = []

    for category, assets_list in ASSETS.items():
        for asset in assets_list:
            try:
                signal = generate_signal_for_asset(asset, category)
                if signal:
                    all_signals.append(signal)
            except Exception as e:
                logger.error(f"Error con {asset['display']}: {e}")

    if not all_signals:
        logger.warning("No se generaron señales válidas")
        return [], []

    # Ordenar por confianza * fuerza
    all_signals.sort(key=lambda s: s["confidence"] * s["strength_pct"], reverse=True)

    # Diversificar categorías para Facebook (max 1 por categoría)
    fb_signals = []
    used_categories = set()
    for s in all_signals:
        if s["category"] not in used_categories and len(fb_signals) < n_facebook:
            fb_signals.append(s)
            used_categories.add(s["category"])

    # Si no hay suficiente diversidad, completar con los mejores
    if len(fb_signals) < n_facebook:
        remaining = [s for s in all_signals if s not in fb_signals]
        fb_signals.extend(remaining[:n_facebook - len(fb_signals)])

    vip_signals = all_signals[:n_vip]

    logger.info(f"📊 Señales generadas: {len(all_signals)} totales | {len(fb_signals)} FB | {len(vip_signals)} VIP")
    return fb_signals, vip_signals
