"""
facebook_publisher.py — Publica señales en Facebook con tono EDUCATIVO
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Tono: educativo e informativo.
Nunca dice "compra ahora" o "entra aquí".
Dice "el precio se encuentra en una zona de interés técnico".
El CTA apunta siempre al canal VIP donde están las señales directas.
"""
import requests
import logging
from datetime import datetime
from config import (
    FACEBOOK_PAGE_TOKEN, FACEBOOK_PAGE_ID,
    BRAND_NAME, BRAND_TELEGRAM,
    DISCLAIMER_SHORT, DISCLAIMER_LONG,
)

logger   = logging.getLogger(__name__)
BASE_URL = "https://graph.facebook.com/v19.0"

CAT_MAP = {
    "crypto":      "₿ Criptomoneda",
    "forex":       "💱 Forex",
    "commodities": "🏅 Materia Prima",
    "stocks":      "📈 Acción",
    "indices":     "📊 Índice",
}
SETUP_MAP = {
    "TREND_FOLLOW": "seguimiento de tendencia",
    "REVERSAL":     "posible reversión",
    "BREAKOUT":     "ruptura de rango",
}


def build_caption_facebook(signals: list) -> str:
    """
    Caption educativo para el post resumen de Facebook.
    Muestra zonas técnicas, no señales directas de entrada.
    """
    now_str = datetime.now().strftime("%d/%m/%Y %H:%M UTC")

    lines = [
        f"📊 ANÁLISIS TÉCNICO DEL DÍA",
        f"🕐 {now_str}",
        "━" * 38,
        "",
        "Hoy identificamos estas zonas de interés técnico:",
        "",
    ]

    for i, sig in enumerate(signals, 1):
        is_buy = sig["direction"] == "BUY"
        bias   = "🟢 Sesgo alcista" if is_buy else "🔴 Sesgo bajista"
        cat    = CAT_MAP.get(sig.get("category", ""), "📌")
        setup  = SETUP_MAP.get(sig.get("setup_type", ""), "análisis técnico")
        conf   = sig.get("confidence", 75)
        tf     = sig.get("timeframe", "4H")
        short  = sig.get("analysis_short", "")

        lines.append(f"{i}. {sig['emoji']} {sig['display']} — {cat}")
        lines.append(f"   {bias} | Setup: {setup} | TF: {tf}")
        if short:
            lines.append(f"   💡 {short}")

        # Fear & Greed solo para crypto
        fng = sig.get("fear_greed", {})
        if sig.get("category") == "crypto" and fng.get("value"):
            v = fng["value"]
            emoji = "😱" if v < 30 else ("😎" if v > 70 else "😐")
            lines.append(f"   {emoji} Sentimiento: {fng.get('label','')} ({v}/100)")

        lines.append(f"   📐 Zona: {sig['format_entry']}  |  Objetivo: {sig['format_tp1']}")
        lines.append(f"   📊 Confluencia técnica: {conf}%")
        lines.append("")

    lines += [
        "━" * 38,
        "",
        "💡 Estas son zonas donde coinciden múltiples indicadores técnicos.",
        "No son recomendaciones de inversión — son puntos de análisis.",
        "",
        f"🔐 ¿Quieres entrada exacta, stop loss y 3 objetivos de ganancia?",
        f"📲 Canal VIP → {BRAND_TELEGRAM}",
        "",
        DISCLAIMER_LONG,
        "",
        "#TradingEducativo #AnálisisTécnico #Forex #Crypto #Bolsa",
    ]

    return "\n".join(lines)


def post_photo_to_facebook(image_path: str, caption: str) -> dict:
    """Publica foto con caption en la página de Facebook."""
    if not FACEBOOK_PAGE_TOKEN or not FACEBOOK_PAGE_ID:
        logger.error("Facebook: TOKEN o PAGE_ID no configurados")
        return {"error": "missing_config"}

    url = f"{BASE_URL}/{FACEBOOK_PAGE_ID}/photos"
    try:
        with open(image_path, "rb") as img_file:
            response = requests.post(
                url,
                data={"caption": caption, "access_token": FACEBOOK_PAGE_TOKEN},
                files={"source": img_file},
                timeout=60,
            )
        data = response.json()
        if "id" in data:
            logger.info(f"✅ Facebook publicado → id={data['id']}")
        else:
            logger.error(f"❌ Facebook error: {data.get('error', data)}")
        return data
    except Exception as e:
        logger.error(f"❌ Facebook exception: {e}")
        return {"error": str(e)}


def publish_signals_to_facebook(signals: list, summary_image_path: str) -> bool:
    """Publica el resumen diario con tono educativo."""
    if not signals:
        return False
    caption = build_caption_facebook(signals)
    result  = post_photo_to_facebook(summary_image_path, caption)
    return "error" not in result
