"""
telegram_publisher.py — Publica en Telegram con tonos diferenciados
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Canal GRATIS:  señales indicativas, niveles orientativos
Canal VIP:     señal directa y ejecutable — entrada exacta, SL, TP1/TP2/TP3
               + análisis de los 3 timeframes + contexto de mercado
"""
import requests
import logging
from datetime import datetime
from config import (
    TELEGRAM_BOT_TOKEN,
    TELEGRAM_FREE_CHANNEL,
    TELEGRAM_VIP_CHANNEL,
    BRAND_NAME, BRAND_TELEGRAM,
    DISCLAIMER_SHORT, DISCLAIMER_LONG,
)

logger   = logging.getLogger(__name__)
BASE_URL = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}"

CAT_MAP = {
    "crypto":      "₿ CRIPTO",
    "forex":       "💱 FOREX",
    "commodities": "🏅 MATERIA PRIMA",
    "stocks":      "📈 ACCIÓN",
    "indices":     "📊 ÍNDICE",
}
SETUP_MAP = {
    "TREND_FOLLOW": "📈 Seguimiento de tendencia",
    "REVERSAL":     "🔄 Posible reversión",
    "BREAKOUT":     "💥 Ruptura de rango",
}


# ─────────────────────────────────────────────────────────────────
# CANAL GRATUITO — tono indicativo
# ─────────────────────────────────────────────────────────────────

def build_caption_free(signal: dict) -> str:
    """
    Señal indicativa para canal gratuito.
    Da los niveles pero con lenguaje de análisis, no de orden directa.
    Incluye CTA al canal VIP.
    """
    is_buy = signal["direction"] == "BUY"
    bias   = "🟢 SESGO ALCISTA ▲" if is_buy else "🔴 SESGO BAJISTA ▼"
    cat    = CAT_MAP.get(signal.get("category", ""), "📌")
    setup  = SETUP_MAP.get(signal.get("setup_type", ""), "📊 Análisis técnico")
    conf   = signal.get("confidence", 75)
    tf     = signal.get("timeframe", "4H")
    short  = signal.get("analysis_short", "")
    rr     = signal.get("risk_reward", "1:2")

    # MTF alignment
    tf_1d  = signal.get("tf_1d_direction", "?")
    tf_4h  = signal.get("tf_4h_direction", "?")
    tf_1h  = signal.get("tf_1h_direction", "?")
    tf_icon = lambda d: "🟢" if d=="BUY" else ("🔴" if d=="SELL" else "⚪")

    lines = [
        f"⚡ <b>{signal['emoji']} {signal['display']}</b> — {cat}",
        f"<i>{setup} | TF: {tf}</i>",
        "",
        f"<b>{bias}</b>",
        "",
        "📊 <b>Niveles técnicos orientativos:</b>",
        f"   📍 Zona de entrada: <code>{signal['format_entry']}</code>",
        f"   🎯 Objetivo 1:      <code>{signal['format_tp1']}</code>  <i>(+{signal['tp1_pct']}%)</i>",
        f"   🎯 Objetivo 2:      <code>{signal['format_tp2']}</code>  <i>(+{signal['tp2_pct']}%)</i>",
        f"   🛑 Invalidación:    <code>{signal['format_sl']}</code>  <i>(-{signal['sl_pct']}%)</i>",
        "",
        f"📐 Alineación MTF: {tf_icon(tf_1d)}1D  {tf_icon(tf_4h)}4H  {tf_icon(tf_1h)}1H",
        f"💪 Confluencia: <b>{conf}%</b>  |  ⚖️ R/R: <b>{rr}</b>",
        "",
        f"💡 <i>{short}</i>",
        "",
        "─────────────────────────────",
        f"🔐 <b>Canal VIP</b> → entrada exacta + SL preciso + TP3",
        f"   + análisis completo de los 3 timeframes",
        f"   📲 {BRAND_TELEGRAM}",
        "",
        f"<i>{DISCLAIMER_SHORT}</i>",
    ]
    return "\n".join(lines)


# ─────────────────────────────────────────────────────────────────
# CANAL VIP — señal directa y ejecutable
# ─────────────────────────────────────────────────────────────────

def build_caption_vip(signal: dict) -> str:
    """
    Señal directa y ejecutable para canal VIP de pago.
    Incluye: entrada exacta, SL, TP1/TP2/TP3,
    análisis de los 3 timeframes, contexto de mercado,
    y análisis extendido generado por IA.
    """
    is_buy    = signal["direction"] == "BUY"
    dir_label = "🟢 BUY — COMPRA ▲" if is_buy else "🔴 SELL — VENTA ▼"
    cat       = CAT_MAP.get(signal.get("category", ""), "📌")
    setup     = SETUP_MAP.get(signal.get("setup_type", ""), "📊 Análisis técnico")
    conf      = signal.get("confidence", 75)
    tf        = signal.get("timeframe", "4H")
    rr        = signal.get("risk_reward", "1:2")
    long_txt  = signal.get("analysis_long", signal.get("analysis_short", ""))
    entry_r   = signal.get("entry_reason", "")
    risk_note = signal.get("risk_note", "")
    emojis    = signal.get("reason_emoji", "📊")
    mkt_ctx   = signal.get("market_context", "")

    # MTF alignment detail
    tf_1d   = signal.get("tf_1d_direction", "?")
    tf_4h   = signal.get("tf_4h_direction", "?")
    tf_1h   = signal.get("tf_1h_direction", "?")
    rsi_1d  = signal.get("tf_1d_rsi", 0)
    rsi_4h  = signal.get("tf_4h_rsi", 0)
    tf_icon = lambda d: "🟢" if d=="BUY" else ("🔴" if d=="SELL" else "⚪")

    # Razones principales
    reasons_1d = signal.get("tf_1d_reasons", [])[:3]
    reasons_4h = signal.get("tf_4h_reasons", [])[:2]

    # Warnings de contexto
    warnings = signal.get("warnings", [])

    # Fear & Greed
    fng     = signal.get("fear_greed", {})
    fng_str = ""
    if fng.get("value"):
        v = fng["value"]
        emoji_fng = "😱" if v < 30 else ("😎" if v > 70 else "😐")
        fng_str = f"\n   {emoji_fng} Fear & Greed: <b>{fng.get('label','')} ({v})</b>"

    lines = [
        f"🔐 <b>VIP SIGNAL — {signal['emoji']} {signal['display']}</b>",
        f"<code>{cat}</code>  |  {setup}",
        f"🕐 {datetime.now().strftime('%d/%m/%Y %H:%M')} UTC",
        "",
        f"<b>{dir_label}</b>",
        "━━━━━━━━━━━━━━━━━━━━━━━━━",
        "",
        "💰 <b>NIVELES DE OPERACIÓN:</b>",
        f"   📍 Entrada:    <code>{signal['format_entry']}</code>",
        "",
        "   🎯 <b>Take Profits:</b>",
        f"   TP1 → <code>{signal['format_tp1']}</code>  <b>(+{signal['tp1_pct']}%)</b>",
        f"   TP2 → <code>{signal['format_tp2']}</code>  <b>(+{signal['tp2_pct']}%)</b>",
        f"   TP3 → <code>{signal.get('format_tp3','N/A')}</code>  <b>(+{signal.get('tp3_pct','?')}%)</b>",
        "",
        f"   🛑 Stop Loss: <code>{signal['format_sl']}</code>  <b>(-{signal['sl_pct']}%)</b>",
        "",
        "━━━━━━━━━━━━━━━━━━━━━━━━━",
        "",
        "📐 <b>ANÁLISIS MULTI-TIMEFRAME:</b>",
        f"   {tf_icon(tf_1d)} 1D → {tf_1d}  (RSI: {rsi_1d:.0f})",
        f"   {tf_icon(tf_4h)} 4H → {tf_4h}  (RSI: {rsi_4h:.0f})",
        f"   {tf_icon(tf_1h)} 1H → {tf_1h}",
        "",
    ]

    if reasons_1d:
        lines.append("   <b>Señales 1D:</b>")
        for r in reasons_1d:
            lines.append(f"   • {r}")
        lines.append("")

    if reasons_4h:
        lines.append("   <b>Señales 4H:</b>")
        for r in reasons_4h:
            lines.append(f"   • {r}")
        lines.append("")

    lines += [
        "━━━━━━━━━━━━━━━━━━━━━━━━━",
        "",
        f"📊 Confluencia: <b>{conf}%</b>  |  ⚖️ R/R: <b>{rr}</b>  |  ⏱ TF: <b>{tf}</b>",
        "",
        f"{emojis} <b>ANÁLISIS:</b>",
        f"<i>{long_txt}</i>",
        "",
    ]

    if entry_r:
        lines += [f"✅ <b>Entrada:</b> <i>{entry_r}</i>", ""]

    if risk_note:
        lines += [f"⚠️ <b>Riesgo:</b> <i>{risk_note}</i>", ""]

    if mkt_ctx:
        lines += [f"🌍 <b>Contexto:</b> <i>{mkt_ctx}</i>{fng_str}", ""]
    elif fng_str:
        lines += [f"🌍 <b>Contexto:</b>{fng_str}", ""]

    if warnings:
        lines.append("⚠️ <b>Advertencias:</b>")
        for w in warnings:
            lines.append(f"   {w}")
        lines.append("")

    lines += [
        "━━━━━━━━━━━━━━━━━━━━━━━━━",
        f"<i>{DISCLAIMER_LONG}</i>",
    ]

    return "\n".join(lines)


# ─────────────────────────────────────────────────────────────────
# RESUMEN DIARIO VIP
# ─────────────────────────────────────────────────────────────────

def build_daily_summary_vip(signals: list) -> str:
    """Mensaje de resumen al inicio del día para el canal VIP."""
    now_str = datetime.now().strftime("%d/%m/%Y")
    tf_icon = lambda d: "🟢" if d == "BUY" else ("🔴" if d == "SELL" else "⚪")

    lines = [
        f"🔐 <b>VIP — SEÑALES DEL DÍA ({now_str})</b>",
        f"Total: <b>{len(signals)} señales</b> validadas hoy",
        "",
        "━━━━━━━━━━━━━━━━━━━━━━━━━",
        "",
    ]

    for i, sig in enumerate(signals, 1):
        cat  = CAT_MAP.get(sig.get("category", ""), "📌")
        conf = sig.get("confidence", 75)
        rr   = sig.get("risk_reward", "1:2")
        icon = tf_icon(sig["direction"])
        lines.append(
            f"{icon} <b>{i}. {sig['emoji']} {sig['display']}</b> — {cat}\n"
            f"   Entrada: <code>{sig['format_entry']}</code>  "
            f"TP2: <code>{sig['format_tp2']}</code>  "
            f"SL: <code>{sig['format_sl']}</code>\n"
            f"   💪 {conf}%  |  R/R {rr}"
        )
        lines.append("")

    lines += [
        "━━━━━━━━━━━━━━━━━━━━━━━━━",
        "Ver cada señal con análisis completo en los mensajes a continuación 👇",
        "",
        f"<i>{DISCLAIMER_SHORT}</i>",
    ]
    return "\n".join(lines)


# ─────────────────────────────────────────────────────────────────
# ENVÍO A TELEGRAM
# ─────────────────────────────────────────────────────────────────

def send_photo(chat_id: str, image_path: str, caption: str) -> dict:
    """Envía foto con caption a un canal de Telegram."""
    if not TELEGRAM_BOT_TOKEN:
        logger.error("Telegram: BOT_TOKEN no configurado")
        return {"ok": False}
    url = f"{BASE_URL}/sendPhoto"
    try:
        with open(image_path, "rb") as img:
            r = requests.post(
                url,
                data={"chat_id": chat_id, "caption": caption[:1024], "parse_mode": "HTML"},
                files={"photo": img},
                timeout=60,
            )
        data = r.json()
        if data.get("ok"):
            logger.info(f"  ✅ Telegram → {chat_id}")
        else:
            logger.error(f"  ❌ Telegram: {data.get('description','')}")
        return data
    except Exception as e:
        logger.error(f"  ❌ Telegram exception: {e}")
        return {"ok": False}


def send_message(chat_id: str, text: str) -> dict:
    """Envía solo texto a un canal de Telegram."""
    url = f"{BASE_URL}/sendMessage"
    try:
        r = requests.post(url, data={
            "chat_id": chat_id, "text": text[:4096], "parse_mode": "HTML",
        }, timeout=30)
        return r.json()
    except Exception as e:
        return {"ok": False, "error": str(e)}


def publish_to_free_channel(signals: list, images: list) -> int:
    """Publica señales indicativas en canal gratuito."""
    if not TELEGRAM_FREE_CHANNEL:
        logger.warning("Canal gratuito no configurado")
        return 0
    published = 0
    for signal, img_path in zip(signals, images):
        caption = build_caption_free(signal)
        if send_photo(TELEGRAM_FREE_CHANNEL, img_path, caption).get("ok"):
            published += 1
    logger.info(f"✅ Telegram GRATIS: {published}/{len(signals)}")
    return published


def publish_to_vip_channel(signals: list, images: list) -> int:
    """Publica señales directas y ejecutables en canal VIP."""
    if not TELEGRAM_VIP_CHANNEL:
        logger.warning("Canal VIP no configurado")
        return 0

    # Primero el resumen del día
    summary_text = build_daily_summary_vip(signals)
    send_message(TELEGRAM_VIP_CHANNEL, summary_text)

    # Luego cada señal individual con análisis completo
    published = 0
    for signal, img_path in zip(signals, images):
        caption = build_caption_vip(signal)
        if send_photo(TELEGRAM_VIP_CHANNEL, img_path, caption).get("ok"):
            published += 1
    logger.info(f"✅ Telegram VIP: {published}/{len(signals)}")
    return published
