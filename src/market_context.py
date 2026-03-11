"""
market_context.py — Contexto externo del mercado
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Capas que los traders profesionales siempre revisan ANTES de entrar:

1. Fear & Greed Index (crypto)  → ¿El mercado está en pánico o euforia?
2. Calendario económico         → ¿Hay noticias de alto impacto hoy?
3. Correlaciones               → ¿El DXY apoya o contradice la señal?
4. Sesión de mercado activa     → ¿Es buen horario para este activo?

Todas las fuentes son GRATUITAS.
"""

import requests
import logging
from datetime import datetime, time
import pytz

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────────
# 1. FEAR & GREED INDEX — Crypto
# ─────────────────────────────────────────────────────────────────

def get_fear_and_greed() -> dict:
    """
    Obtiene el Fear & Greed Index de criptomonedas.
    API 100% gratuita, sin clave necesaria.
    
    Interpretación:
      0-24  → Miedo extremo  → OPORTUNIDAD de compra (contrarian)
      25-44 → Miedo          → Posible compra
      45-55 → Neutro         → Precaución
      56-74 → Codicia        → Posible venta
      75-100→ Codicia extrema→ Señal de salida
    """
    try:
        r = requests.get("https://api.alternative.me/fng/?limit=1", timeout=10)
        r.raise_for_status()
        data  = r.json()["data"][0]
        value = int(data["value"])
        label = data["value_classification"]

        sentiment = "NEUTRAL"
        if value <= 24:
            sentiment = "EXTREME_FEAR"      # muy bueno para BUY contrarian
        elif value <= 44:
            sentiment = "FEAR"              # favorable para BUY
        elif value <= 55:
            sentiment = "NEUTRAL"
        elif value <= 74:
            sentiment = "GREED"             # favorable para SELL / tomar ganancias
        else:
            sentiment = "EXTREME_GREED"     # muy bueno para SELL contrarian

        return {
            "value":     value,
            "label":     label,
            "sentiment": sentiment,
            "supports_buy":  sentiment in ("EXTREME_FEAR", "FEAR"),
            "supports_sell": sentiment in ("EXTREME_GREED", "GREED"),
            "is_neutral":    sentiment == "NEUTRAL",
        }
    except Exception as e:
        logger.warning(f"Fear & Greed API no disponible: {e}")
        return {
            "value": 50, "label": "Neutral",
            "sentiment": "NEUTRAL",
            "supports_buy": False, "supports_sell": False, "is_neutral": True,
        }


# ─────────────────────────────────────────────────────────────────
# 2. SESIONES DE MERCADO ACTIVAS
# ─────────────────────────────────────────────────────────────────

SESSIONS = {
    "TOKYO":  {"open": time(0, 0),  "close": time(9, 0),   "pairs": ["USD/JPY", "AUD/USD"]},
    "LONDON": {"open": time(8, 0),  "close": time(17, 0),  "pairs": ["EUR/USD", "GBP/USD", "EUR/GBP"]},
    "NEW_YORK":{"open": time(13, 0),"close": time(22, 0),  "pairs": ["USD/CAD", "EUR/USD", "GBP/USD"]},
    "OVERLAP":{"open": time(13, 0), "close": time(17, 0),  "pairs": ["todos"]},  # London + NY
}

def get_active_sessions() -> dict:
    """Retorna qué sesiones de mercado están activas ahora (UTC)."""
    now_utc  = datetime.now(pytz.utc).time()
    active   = []
    is_high_vol = False

    for name, sess in SESSIONS.items():
        if sess["open"] <= now_utc < sess["close"]:
            active.append(name)
            if name == "OVERLAP":
                is_high_vol = True

    return {
        "active_sessions":   active,
        "is_high_volatility": is_high_vol or len(active) >= 2,
        "session_count":     len(active),
    }


def is_good_time_for_asset(category: str, symbol: str) -> tuple[bool, str]:
    """
    Verifica si el horario actual es adecuado para operar este activo.
    
    Returns:
        (is_ok: bool, reason: str)
    """
    now_utc  = datetime.now(pytz.utc)
    hour_utc = now_utc.hour
    weekday  = now_utc.weekday()   # 0=Lun, 6=Dom

    # Cripto: opera 24/7
    if category == "crypto":
        return True, "Crypto opera 24/7"

    # Fin de semana: solo cripto
    if weekday >= 5:
        return False, f"Mercados cerrados el fin de semana para {category}"

    # Forex: mejor en sesiones activas (7-22 UTC)
    if category == "forex":
        if 7 <= hour_utc <= 22:
            return True, f"Dentro de sesión Forex activa ({hour_utc}h UTC)"
        return False, f"Fuera de sesión Forex principal ({hour_utc}h UTC)"

    # Bolsa USA: NYSE/NASDAQ 13:30-20:00 UTC
    if category in ("stocks", "indices"):
        if 13 <= hour_utc <= 20:
            return True, "Mercado USA abierto"
        if 12 <= hour_utc <= 21:
            return True, "Pre/post-market USA activo"
        return False, f"Mercado USA cerrado ({hour_utc}h UTC)"

    # Materias primas
    if category == "commodities":
        if 8 <= hour_utc <= 21:
            return True, "Sesión activa para commodities"
        return False, "Baja liquidez para commodities"

    return True, "Horario aceptable"


# ─────────────────────────────────────────────────────────────────
# 3. CALENDARIO ECONÓMICO BÁSICO — Días de alto riesgo
# ─────────────────────────────────────────────────────────────────

HIGH_RISK_EVENTS = {
    # Día de la semana (0=Lun) → evento → cuidado
    2: ["FOMC", "Fed Meeting"],              # Miércoles: reuniones Fed frecuentes
    4: ["NFP", "Nonfarm Payrolls"],          # Primer viernes del mes
}

def check_high_impact_risk() -> dict:
    """
    Alerta básica sobre días típicamente de alto impacto.
    Para producción, integrar con https://nfs.faireconomy.media/ff_calendar_thisweek.json
    """
    now  = datetime.now(pytz.utc)
    day  = now.weekday()
    hour = now.hour

    # Primer viernes del mes: posible NFP (8:30 ET = 13:30 UTC)
    is_first_friday = (day == 4 and now.day <= 7)
    near_nfp = is_first_friday and (12 <= hour <= 15)

    # Miércoles 19-20 UTC: posible FOMC
    near_fomc = (day == 2 and 18 <= hour <= 21)

    has_risk = near_nfp or near_fomc
    events   = []
    if near_nfp:  events.append("⚠️ Posible NFP (evitar Forex/Stocks)")
    if near_fomc: events.append("⚠️ Posible FOMC (alta volatilidad)")

    return {
        "has_high_risk": has_risk,
        "events":        events,
        "safe_to_trade": not has_risk,
    }


# ─────────────────────────────────────────────────────────────────
# 4. FUNCIÓN PRINCIPAL — Contexto completo para una señal
# ─────────────────────────────────────────────────────────────────

def get_full_context(category: str, symbol: str, direction: str) -> dict:
    """
    Evalúa todos los factores de contexto y decide si la señal
    debe publicarse o postponerse.
    
    Returns:
        dict con: should_publish, score_modifier, warnings, context_summary
    """
    warnings   = []
    score_mod  = 0     # modificador al score de confluencia

    # ── Fear & Greed (solo crypto) ────────────────────────────
    fng = {"is_neutral": True, "value": 50, "label": "N/A", "sentiment": "NEUTRAL"}
    if category == "crypto":
        fng = get_fear_and_greed()

        if direction == "BUY" and fng["supports_buy"]:
            score_mod += 5
        elif direction == "SELL" and fng["supports_sell"]:
            score_mod += 5
        elif direction == "BUY" and fng["supports_sell"]:
            score_mod -= 8
            warnings.append(f"Fear&Greed en {fng['label']} ({fng['value']}) — contradice BUY")
        elif direction == "SELL" and fng["supports_buy"]:
            score_mod -= 8
            warnings.append(f"Fear&Greed en {fng['label']} ({fng['value']}) — contradice SELL")

    # ── Horario del mercado ───────────────────────────────────
    time_ok, time_reason = is_good_time_for_asset(category, symbol)
    if not time_ok:
        score_mod -= 15
        warnings.append(f"Horario: {time_reason}")

    # ── Eventos de alto impacto ───────────────────────────────
    risk = check_high_impact_risk()
    if risk["has_high_risk"]:
        score_mod -= 20
        warnings.extend(risk["events"])

    # ── Sesiones activas ──────────────────────────────────────
    sessions  = get_active_sessions()
    if sessions["is_high_volatility"] and category in ("forex", "stocks", "indices"):
        score_mod += 3   # Overlap London/NY = mejor liquidez

    # ── Decisión final ────────────────────────────────────────
    # La señal se bloquea si el score_mod es muy negativo (contexto muy malo)
    should_publish = score_mod > -15

    # Resumen en texto para la imagen/caption
    fng_text = f"F&G: {fng['value']} ({fng['label']})" if category == "crypto" else ""
    session_text = ", ".join(sessions["active_sessions"]) if sessions["active_sessions"] else "Sin sesión activa"

    context_summary = " | ".join(filter(None, [
        fng_text,
        f"Sesión: {session_text}",
        ("⚠️ " + risk["events"][0]) if risk["has_high_risk"] else "",
    ]))

    return {
        "should_publish":   should_publish,
        "score_modifier":   score_mod,
        "warnings":         warnings,
        "context_summary":  context_summary,
        "fear_greed":       fng,
        "sessions":         sessions,
        "risk_events":      risk,
        "time_ok":          time_ok,
    }
