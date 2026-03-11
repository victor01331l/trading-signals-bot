"""
signal_engine.py — Motor robusto de señales (reemplaza signal_generator.py)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Combina:
  1. Análisis multi-timeframe (1D + 4H + 1H)
  2. Contexto externo (Fear&Greed, horario, calendario)
  3. Groq/Llama para redactar el análisis en texto
  4. Score final de calidad → solo publica si pasa el umbral

Resultado: señales más selectivas pero mucho más confiables.
"""

import json
import logging
import requests
from datetime import datetime
from config import (
    GROQ_API_KEY, ASSETS,
    SIGNALS_FACEBOOK_COUNT, SIGNALS_TELEGRAM_VIP_COUNT,
)
from src.multi_timeframe import analyze_multi_timeframe, MIN_CONFLUENCE_SCORE, ConfluentSignal
from src.market_context  import get_full_context
from src.data_fetcher    import format_price

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────────
# GROQ — redactor de análisis (el LLM solo escribe texto)
# ─────────────────────────────────────────────────────────────────

def ask_groq_analysis(signal_data: dict) -> dict:
    """
    Pasa los datos técnicos ya calculados a Groq para que redacte
    el análisis en español con emojis.
    El LLM no decide el BUY/SELL — eso ya está calculado.
    """
    if not GROQ_API_KEY:
        return _fallback_analysis(signal_data)

    system = (
        "Eres un redactor de análisis de trading. "
        "Recibes datos técnicos ya calculados y escribes explicaciones claras en español. "
        "Responde ÚNICAMENTE con JSON válido, sin texto extra ni bloques de código."
    )

    dir_es = "COMPRA" if signal_data["direction"] == "BUY" else "VENTA"
    tf_reasons_1d = "\n".join(f"  - {r}" for r in (signal_data.get("reasons_1d") or [])[:4])
    tf_reasons_4h = "\n".join(f"  - {r}" for r in (signal_data.get("reasons_4h") or [])[:3])
    setup = signal_data.get("setup_type", "TREND_FOLLOW")

    prompt = f"""
Redacta el análisis para esta señal de trading real.

ACTIVO: {signal_data['display']} ({signal_data['category'].upper()})
DIRECCIÓN: {dir_es}
ENTRADA: {signal_data['format_entry']}
STOP LOSS: {signal_data['format_sl']} (-{signal_data['sl_pct']}%)
TP1: {signal_data['format_tp1']} (+{signal_data['tp1_pct']}%)
TP2: {signal_data['format_tp2']} (+{signal_data['tp2_pct']}%)
TIPO DE SETUP: {setup}
CONFLUENCIA: {signal_data['confluence_score']}/100
FUERZA: {signal_data['strength_label']}

RAZONES DEL 1D (tendencia mayor):
{tf_reasons_1d or "  - Tendencia confirmada"}

RAZONES DEL 4H (confirmación):
{tf_reasons_4h or "  - Indicadores alineados"}

Devuelve este JSON exacto:
{{
  "analysis_short": "análisis breve 1-2 líneas máx 110 chars (para Instagram/Facebook)",
  "analysis_long": "análisis detallado 3-4 líneas para suscriptores VIP explicando el setup",
  "entry_reason": "por qué entrar aquí en 1 línea",
  "risk_note": "nota sobre el riesgo en 1 línea",
  "emojis": "2-3 emojis representativos del activo y dirección"
}}
"""
    try:
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {GROQ_API_KEY}",
        }
        body = {
            "model": "llama-3.3-70b-versatile",
            "messages": [
                {"role": "system", "content": system},
                {"role": "user",   "content": prompt},
            ],
            "max_tokens": 400,
            "temperature": 0.25,
            "response_format": {"type": "json_object"},
        }
        r = requests.post(
            "https://api.groq.com/openai/v1/chat/completions",
            json=body, headers=headers, timeout=25
        )
        r.raise_for_status()
        text = r.json()["choices"][0]["message"]["content"]
        return json.loads(text.strip())
    except Exception as e:
        logger.warning(f"Groq falló para {signal_data['display']}: {e}")
        return _fallback_analysis(signal_data)


def _fallback_analysis(d: dict) -> dict:
    """Análisis de respaldo si Groq no está disponible."""
    dir_es = "compra" if d["direction"] == "BUY" else "venta"
    return {
        "analysis_short": f"Señal de {dir_es} con confluencia técnica en múltiples timeframes.",
        "analysis_long":  (
            f"Análisis en 1D, 4H y 1H confirman la dirección {dir_es}. "
            f"Setup tipo {d.get('setup_type','TREND_FOLLOW')}. "
            f"Gestión de riesgo con ATR dinámico. "
            f"Score de confluencia: {d.get('confluence_score', 0)}/100."
        ),
        "entry_reason": "Confluencia de indicadores en zona clave.",
        "risk_note":    f"SL a {d.get('sl_pct', 0)}% con ratio R/R de {d.get('risk_reward', '1:2')}.",
        "emojis":       "📊📈" if d["direction"] == "BUY" else "📊📉",
    }


# ─────────────────────────────────────────────────────────────────
# CONSTRUCTOR DE SEÑAL COMPLETA
# ─────────────────────────────────────────────────────────────────

def build_full_signal(mtf: ConfluentSignal, asset: dict, context: dict) -> dict:
    """
    Convierte un ConfluentSignal + contexto en el dict estándar
    que usan image_creator y los publishers.
    """
    fp = lambda x: format_price(x, mtf.symbol)

    # Niveles formateados
    levels = {
        "format_entry": fp(mtf.entry),
        "format_sl":    fp(mtf.sl),
        "format_tp1":   fp(mtf.tp1),
        "format_tp2":   fp(mtf.tp2),
        "format_tp3":   fp(mtf.tp3),
    }

    # Porcentajes
    def pct(t): return round(abs((t - mtf.entry) / mtf.entry * 100), 2)
    sl_pct  = pct(mtf.sl)
    tp1_pct = pct(mtf.tp1)
    tp2_pct = pct(mtf.tp2)
    tp3_pct = pct(mtf.tp3)
    rr      = f"1:{round(tp2_pct / sl_pct, 1)}" if sl_pct > 0 else "1:2"

    # Datos para Groq
    signal_data = {
        "display":       mtf.display,
        "category":      mtf.category,
        "direction":     mtf.direction,
        "confluence_score": mtf.confluence_score,
        "strength_label": mtf.strength_label,
        "setup_type":    mtf.setup_type,
        "sl_pct":        sl_pct,
        "tp1_pct":       tp1_pct,
        "tp2_pct":       tp2_pct,
        "risk_reward":   rr,
        "reasons_1d":    mtf.tf_daily.reasons if mtf.tf_daily else [],
        "reasons_4h":    mtf.tf_4h.reasons    if mtf.tf_4h    else [],
        "reasons_1h":    mtf.tf_1h.reasons    if mtf.tf_1h    else [],
        **levels,
    }

    ai = ask_groq_analysis(signal_data)

    return {
        # Identificación
        "symbol":       mtf.symbol,
        "display":      mtf.display,
        "category":     mtf.category,
        "emoji":        asset.get("emoji", "📊"),
        "color":        asset.get("color", "#00FF88"),

        # Señal
        "direction":    mtf.direction,
        "setup_type":   mtf.setup_type,

        # Precios
        "entry":  mtf.entry,
        "sl":     mtf.sl,
        "tp1":    mtf.tp1,
        "tp2":    mtf.tp2,
        "tp3":    mtf.tp3,
        "sl_pct":  sl_pct,
        "tp1_pct": tp1_pct,
        "tp2_pct": tp2_pct,
        "tp3_pct": tp3_pct,
        **levels,

        # Métricas
        "timeframe":      "MTF",   # Multi-timeframe
        "strength":       mtf.strength_label,
        "strength_pct":   mtf.confluence_score,
        "confidence":     min(mtf.confluence_score + context.get("score_modifier", 0), 99),
        "risk_reward":    rr,
        "confluence":     mtf.confluence_score,

        # Análisis IA
        "analysis_short":  ai.get("analysis_short", ""),
        "analysis_long":   ai.get("analysis_long", ""),
        "entry_reason":    ai.get("entry_reason", ""),
        "risk_note":       ai.get("risk_note", ""),
        "reason_emoji":    ai.get("emojis", "📊"),

        # Contexto
        "market_context":  context.get("context_summary", ""),
        "warnings":        context.get("warnings", []),
        "fear_greed":      context.get("fear_greed", {}),

        # MTF detalle (para caption VIP)
        "tf_1d_direction": mtf.tf_daily.direction if mtf.tf_daily else "N/A",
        "tf_4h_direction": mtf.tf_4h.direction    if mtf.tf_4h    else "N/A",
        "tf_1h_direction": mtf.tf_1h.direction    if mtf.tf_1h    else "N/A",
        "tf_1d_rsi":       mtf.tf_daily.rsi       if mtf.tf_daily else 0,
        "tf_4h_rsi":       mtf.tf_4h.rsi          if mtf.tf_4h    else 0,
        "tf_1d_reasons":   mtf.tf_daily.reasons   if mtf.tf_daily else [],
        "tf_4h_reasons":   mtf.tf_4h.reasons      if mtf.tf_4h    else [],
        "key_levels":      mtf.key_levels,

        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M UTC"),
    }


# ─────────────────────────────────────────────────────────────────
# SELECCIÓN PRINCIPAL DE SEÑALES
# ─────────────────────────────────────────────────────────────────

def select_best_signals(n_facebook: int = 4, n_vip: int = 10) -> tuple[list, list]:
    """
    Analiza todos los activos con el motor MTF + contexto.
    Solo publica señales que pasan TODOS los filtros.
    
    Returns:
        (signals_facebook, signals_vip)
    """
    all_valid   = []
    all_rejected = []

    for category, assets_list in ASSETS.items():
        for asset in assets_list:
            symbol  = asset["symbol"]
            display = asset["display"]

            try:
                logger.info(f"🔍 Analizando {display}...")

                # ── 1. Análisis multi-timeframe ──────────────
                mtf = analyze_multi_timeframe(symbol, display, category)

                if not mtf.is_valid:
                    logger.info(f"   ❌ Rechazado: {mtf.rejection_reason}")
                    all_rejected.append(f"{display}: {mtf.rejection_reason}")
                    continue

                # ── 2. Contexto de mercado ────────────────────
                ctx = get_full_context(category, symbol, mtf.direction)

                if not ctx["should_publish"]:
                    reason = " | ".join(ctx["warnings"])
                    logger.info(f"   ⏸️  Bloqueado por contexto: {reason}")
                    all_rejected.append(f"{display}: contexto desfavorable — {reason}")
                    continue

                # ── 3. Score final ajustado ───────────────────
                final_score = mtf.confluence_score + ctx["score_modifier"]
                if final_score < MIN_CONFLUENCE_SCORE:
                    logger.info(f"   ❌ Score final insuficiente: {final_score}/100")
                    all_rejected.append(f"{display}: score final {final_score}/100")
                    continue

                # ── 4. Construir señal completa ───────────────
                signal = build_full_signal(mtf, asset, ctx)
                signal["confluence_score"] = final_score
                all_valid.append(signal)
                logger.info(
                    f"   ✅ VÁLIDA: {mtf.direction} | "
                    f"Score={final_score} | "
                    f"RR={signal['risk_reward']} | "
                    f"Setup={mtf.setup_type}"
                )

            except Exception as e:
                logger.error(f"   💥 Error con {display}: {e}", exc_info=True)

    logger.info(f"\n📊 RESUMEN: {len(all_valid)} válidas | {len(all_rejected)} rechazadas")
    if all_rejected:
        logger.info("Rechazadas:\n" + "\n".join(f"  - {r}" for r in all_rejected))

    if not all_valid:
        logger.warning("⚠️  No hay señales válidas hoy.")
        return [], []

    # ── Ordenar por score y diversificar categorías ───────────
    all_valid.sort(key=lambda s: s["confidence"], reverse=True)

    # Facebook: máximo 1 señal por categoría (máxima diversidad)
    fb_signals = []
    used_cats  = set()
    for s in all_valid:
        if s["category"] not in used_cats and len(fb_signals) < n_facebook:
            fb_signals.append(s)
            used_cats.add(s["category"])
    # Completar si hay pocas categorías
    if len(fb_signals) < n_facebook:
        extra = [s for s in all_valid if s not in fb_signals]
        fb_signals.extend(extra[:n_facebook - len(fb_signals)])

    vip_signals = all_valid[:n_vip]

    return fb_signals, vip_signals


# Variable global para guardar rechazos del último análisis
_last_rejections = []

def get_rejection_summary() -> list:
    """Retorna los rechazos del último análisis para el post sin señales."""
    return _last_rejections
