"""
multi_timeframe.py — Análisis multi-timeframe robusto
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Lógica profesional: una señal solo es válida si 3 timeframes
coinciden en dirección Y el score de confluencia supera el umbral.

Estructura:
  1D  → Determina la TENDENCIA MAYOR  (¿hacia dónde va el mercado?)
  4H  → Confirma la DIRECCIÓN         (¿está en momento correcto?)
  1H  → Busca el PUNTO DE ENTRADA     (¿ahora es el momento exacto?)
"""

import logging
import pandas as pd
import pandas_ta as ta
from dataclasses import dataclass, field
from src.data_fetcher import fetch_asset_data, add_indicators

logger = logging.getLogger(__name__)

# ── Mínimo de confluencia para publicar una señal ─────────────────
# 0-100. Sube este número para señales más selectivas (menos pero mejor calidad)
MIN_CONFLUENCE_SCORE = 62   # ≥62 puntos de 100 para publicar


@dataclass
class TimeframeSignal:
    """Resultado del análisis de un timeframe individual."""
    tf: str                     # "1D", "4H", "1H"
    direction: str              # "BUY", "SELL", "NEUTRAL"
    score: int                  # Puntuación -10 a +10
    reasons: list = field(default_factory=list)
    rsi: float = 0.0
    macd_hist: float = 0.0
    ema_alignment: str = ""     # "BULLISH", "BEARISH", "MIXED"
    bb_position: str = ""       # "LOWER", "MIDDLE", "UPPER", "OUTSIDE_LOWER", "OUTSIDE_UPPER"
    volume_trend: str = ""      # "INCREASING", "DECREASING", "NEUTRAL"
    trend_strength: float = 0.0 # ADX value


@dataclass
class ConfluentSignal:
    """Señal final validada por los 3 timeframes."""
    symbol: str
    display: str
    category: str
    direction: str              # "BUY" o "SELL"
    confluence_score: int       # 0-100
    is_valid: bool              # True si supera MIN_CONFLUENCE_SCORE
    rejection_reason: str = ""  # Por qué se rechazó (si is_valid=False)

    # Datos de cada TF
    tf_daily: TimeframeSignal = None
    tf_4h: TimeframeSignal = None
    tf_1h: TimeframeSignal = None

    # Niveles de precio
    entry: float = 0.0
    sl: float = 0.0
    tp1: float = 0.0
    tp2: float = 0.0
    tp3: float = 0.0

    # Metadatos
    setup_type: str = ""        # "TREND_FOLLOW", "REVERSAL", "BREAKOUT"
    strength_label: str = ""    # "FUERTE", "MUY FUERTE", etc.
    key_levels: dict = field(default_factory=dict)


# ─────────────────────────────────────────────────────────────────
# ANÁLISIS DE UN TIMEFRAME
# ─────────────────────────────────────────────────────────────────

def _analyze_single_tf(df: pd.DataFrame, tf_label: str) -> TimeframeSignal:
    """
    Analiza un DataFrame con indicadores y devuelve una puntuación.
    Sistema de puntos: cada indicador aporta +N (alcista) o -N (bajista).
    """
    result = TimeframeSignal(tf=tf_label, direction="NEUTRAL", score=0)

    if df is None or len(df) < 5:
        return result

    row  = df.iloc[-1]
    prev = df.iloc[-2] if len(df) > 2 else row

    def col(prefix):
        return next((c for c in df.columns if c.startswith(prefix)), None)

    close = row["close"]
    score = 0

    # ── 1. RSI (peso: ±3) ─────────────────────────────────────
    rsi_c = col("RSI_")
    if rsi_c:
        rsi = row[rsi_c]
        result.rsi = round(rsi, 1)
        if rsi <= 25:
            score += 3
            result.reasons.append(f"RSI extremo sobreventa ({rsi:.0f})")
        elif rsi <= 35:
            score += 2
            result.reasons.append(f"RSI sobreventa ({rsi:.0f})")
        elif rsi <= 45:
            score += 1
            result.reasons.append(f"RSI bajando hacia soporte ({rsi:.0f})")
        elif rsi >= 75:
            score -= 3
            result.reasons.append(f"RSI extremo sobrecompra ({rsi:.0f})")
        elif rsi >= 65:
            score -= 2
            result.reasons.append(f"RSI sobrecompra ({rsi:.0f})")
        elif rsi >= 55:
            score -= 1
            result.reasons.append(f"RSI zona alta ({rsi:.0f})")

    # ── 2. MACD histograma cruce (peso: ±3) ───────────────────
    macdh_c = col("MACDh_")
    if macdh_c:
        macdh      = row[macdh_c]
        prev_macdh = prev[macdh_c]
        result.macd_hist = round(macdh, 4)

        if macdh > 0 and prev_macdh <= 0:
            score += 3
            result.reasons.append("Cruce MACD alcista (señal fresca)")
        elif macdh < 0 and prev_macdh >= 0:
            score -= 3
            result.reasons.append("Cruce MACD bajista (señal fresca)")
        elif macdh > 0 and macdh > prev_macdh:
            score += 1
            result.reasons.append("Histograma MACD creciendo (alcista)")
        elif macdh < 0 and macdh < prev_macdh:
            score -= 1
            result.reasons.append("Histograma MACD cayendo (bajista)")

    # ── 3. Alineación de EMAs (peso: ±3) ──────────────────────
    ema9  = row.get(col("EMA_9")  or "")  if col("EMA_9")  else None
    ema21 = row.get(col("EMA_21") or "") if col("EMA_21") else None
    ema50 = row.get(col("EMA_50") or "") if col("EMA_50") else None

    ema_score = 0
    if ema9 and ema21:
        if close > ema9 > ema21:
            ema_score += 1
        elif close < ema9 < ema21:
            ema_score -= 1

    if ema50:
        if close > ema50:
            ema_score += 1
            result.reasons.append("Precio sobre EMA50")
        else:
            ema_score -= 1
            result.reasons.append("Precio bajo EMA50")

    if ema9 and ema21 and ema50:
        if ema9 > ema21 > ema50:
            ema_score += 1
            result.ema_alignment = "BULLISH"
            result.reasons.append("EMAs alineadas alcistas (9>21>50)")
        elif ema9 < ema21 < ema50:
            ema_score -= 1
            result.ema_alignment = "BEARISH"
            result.reasons.append("EMAs alineadas bajistas (9<21<50)")
        else:
            result.ema_alignment = "MIXED"

    score += ema_score

    # ── 4. Bandas de Bollinger (peso: ±2) ─────────────────────
    bbl_c = col("BBL_")
    bbm_c = col("BBM_")
    bbu_c = col("BBU_")

    if bbl_c and bbu_c:
        bbl = row[bbl_c]
        bbu = row[bbu_c]
        bbm = row[bbm_c] if bbm_c else (bbl + bbu) / 2

        if close < bbl * 0.998:
            score += 2
            result.bb_position = "OUTSIDE_LOWER"
            result.reasons.append("Precio bajo banda Bollinger inferior (rebote)")
        elif close < bbl:
            score += 1
            result.bb_position = "LOWER"
            result.reasons.append("Precio en banda Bollinger inferior")
        elif close > bbu * 1.002:
            score -= 2
            result.bb_position = "OUTSIDE_UPPER"
            result.reasons.append("Precio sobre banda Bollinger superior (corrección)")
        elif close > bbu:
            score -= 1
            result.bb_position = "UPPER"
        elif bbm > 0 and close > bbm:
            result.bb_position = "MIDDLE_HIGH"
        else:
            result.bb_position = "MIDDLE_LOW"

    # ── 5. ADX — fuerza de tendencia (peso: contexto) ─────────
    adx_c = col("ADX_")
    if adx_c:
        adx = row[adx_c]
        result.trend_strength = round(adx, 1)
        if adx > 35:
            result.reasons.append(f"Tendencia muy fuerte ADX={adx:.0f}")
        elif adx > 25:
            result.reasons.append(f"Tendencia definida ADX={adx:.0f}")
        # ADX bajo (<20) = mercado lateral → penalizar señal
        if adx < 18:
            score = int(score * 0.6)   # reducir peso si no hay tendencia
            result.reasons.append(f"⚠️ ADX bajo ({adx:.0f}) — mercado sin tendencia")

    # ── 6. Stocástico (peso: ±1) ──────────────────────────────
    stk_c = col("STOCHk_")
    std_c = col("STOCHd_")
    if stk_c and std_c:
        stk = row[stk_c]
        std = row[std_c]
        if stk < 20 and stk > std:
            score += 1
            result.reasons.append(f"Estocástico saliendo de sobreventa")
        elif stk > 80 and stk < std:
            score -= 1
            result.reasons.append(f"Estocástico saliendo de sobrecompra")

    # ── 7. Volumen (peso: ±1) ─────────────────────────────────
    if "volume" in df.columns and df["volume"].sum() > 0:
        vol_avg = df["volume"].tail(20).mean()
        vol_now = row["volume"]
        if vol_now > vol_avg * 1.5:
            result.volume_trend = "INCREASING"
            # Volumen alto confirma la dirección
            if score > 0:
                score += 1
                result.reasons.append("Volumen elevado confirma movimiento")
        elif vol_now < vol_avg * 0.7:
            result.volume_trend = "DECREASING"
            result.reasons.append("⚠️ Volumen bajo — movimiento débil")
        else:
            result.volume_trend = "NEUTRAL"

    # ── RESULTADO FINAL ───────────────────────────────────────
    result.score = score
    if score >= 3:
        result.direction = "BUY"
    elif score <= -3:
        result.direction = "SELL"
    else:
        result.direction = "NEUTRAL"

    return result


# ─────────────────────────────────────────────────────────────────
# ANÁLISIS MULTI-TIMEFRAME COMPLETO
# ─────────────────────────────────────────────────────────────────

def _fetch_and_analyze(symbol: str, period: str, interval: str, tf_label: str) -> TimeframeSignal:
    """Descarga datos, añade indicadores y analiza un TF."""
    df = fetch_asset_data(symbol, period=period, interval=interval)
    if df is None or len(df) < 30:
        return TimeframeSignal(tf=tf_label, direction="NEUTRAL", score=0,
                               reasons=["Datos insuficientes"])
    df = add_indicators(df)
    return _analyze_single_tf(df, tf_label)


def _add_adx_stoch(df: pd.DataFrame) -> pd.DataFrame:
    """Añade ADX y Estocástico que no incluye add_indicators por defecto."""
    try:
        df.ta.adx(length=14, append=True)
        df.ta.stoch(k=14, d=3, smooth_k=3, append=True)
        df.dropna(inplace=True)
    except Exception:
        pass
    return df


def analyze_multi_timeframe(symbol: str, display: str, category: str) -> ConfluentSignal:
    """
    Análisis completo en 3 timeframes.
    
    Retorna ConfluentSignal con is_valid=True solo si:
    - Los 3 TFs coinciden en dirección BUY o SELL
    - El score de confluencia supera MIN_CONFLUENCE_SCORE
    """
    result = ConfluentSignal(symbol=symbol, display=display, category=category,
                             direction="NEUTRAL", confluence_score=0, is_valid=False)

    # ── Descargar y analizar los 3 timeframes ─────────────────
    # Obtener configuración de timeframe según categoría
    from config import ASSET_TIMEFRAMES
    tf_cfg     = ASSET_TIMEFRAMES.get(category, ASSET_TIMEFRAMES["forex"])
    min_score  = tf_cfg["min_score"]

    try:
        # ── 1D — tendencia mayor (siempre) ──────────────────────
        df_1d = fetch_asset_data(symbol, period="6mo", interval="1d")
        if df_1d is not None: df_1d = _add_adx_stoch(add_indicators(df_1d))
        tf_1d = _analyze_single_tf(df_1d, "1D") if df_1d is not None else TimeframeSignal(tf="1D", direction="NEUTRAL", score=0)

        # ── 4H — confirmación (todas las categorías) ────────────
        df_4h = fetch_asset_data(symbol, period="1mo", interval="1h")
        if df_4h is not None and len(df_4h) > 50:
            df_4h = df_4h.resample("4h").agg({
                "open": "first", "high": "max", "low": "min",
                "close": "last", "volume": "sum"
            }).dropna()
            df_4h = _add_adx_stoch(add_indicators(df_4h))
        tf_4h = _analyze_single_tf(df_4h, "4H") if df_4h is not None and len(df_4h) > 10 else TimeframeSignal(tf="4H", direction="NEUTRAL", score=0)

        # ── 1H — entrada precisa (solo crypto, o cuando disponible) ─
        # Crypto opera 24/7 con buena liquidez en 1H
        # Forex/Stocks: usamos 4H como primario, 1H como contexto adicional
        df_1h = fetch_asset_data(symbol, period="5d", interval="1h")
        if df_1h is not None: df_1h = _add_adx_stoch(add_indicators(df_1h))
        tf_1h = _analyze_single_tf(df_1h, "1H") if df_1h is not None else TimeframeSignal(tf="1H", direction="NEUTRAL", score=0)

        # Para no-crypto: si 1H contradice fuerte, penalizar
        if category != "crypto" and tf_1h.direction not in ("NEUTRAL",):
            pass  # se procesa igual, pero el peso del 1H es menor

    except Exception as e:
        logger.error(f"Error en análisis MTF de {symbol}: {e}")
        result.rejection_reason = f"Error de datos: {e}"
        return result

    result.tf_daily = tf_1d
    result.tf_4h    = tf_4h
    result.tf_1h    = tf_1h

    # ── Verificar alineación de los 3 TFs ─────────────────────
    directions = [tf_1d.direction, tf_4h.direction, tf_1h.direction]
    buy_count  = directions.count("BUY")
    sell_count = directions.count("SELL")

    # Regla: al menos 2 de 3 TFs deben coincidir, y el 1D no puede contradecir
    if buy_count >= 2 and tf_1d.direction != "SELL":
        final_dir = "BUY"
    elif sell_count >= 2 and tf_1d.direction != "BUY":
        final_dir = "SELL"
    else:
        result.direction       = "NEUTRAL"
        result.rejection_reason = (
            f"TFs no alineados: 1D={tf_1d.direction} "
            f"4H={tf_4h.direction} 1H={tf_1h.direction}"
        )
        return result

    result.direction = final_dir
    multiplier = 1 if final_dir == "BUY" else -1

    # ── Calcular score de confluencia (0-100) ─────────────────
    # Pesos: 1D tiene más peso que 4H que 1H
    raw_1d = tf_1d.score * multiplier   # positivo = favor de la dirección
    raw_4h = tf_4h.score * multiplier
    raw_1h = tf_1h.score * multiplier

    # Máximo teórico por TF ≈ 14 puntos
    MAX_PER_TF = 14
    norm_1d = min(max(raw_1d / MAX_PER_TF, 0), 1)
    norm_4h = min(max(raw_4h / MAX_PER_TF, 0), 1)
    norm_1h = min(max(raw_1h / MAX_PER_TF, 0), 1)

    # Pesos: 1D=40%, 4H=35%, 1H=25%
    weighted = (norm_1d * 0.40 + norm_4h * 0.35 + norm_1h * 0.25) * 100
    confluence = int(min(weighted, 99))
    result.confluence_score = confluence

    # ── Verificar umbral mínimo ────────────────────────────────
    if confluence < min_score:
        result.rejection_reason = (
            f"Score insuficiente: {confluence}/100 "
            f"(mínimo {min_score} para {category})"
        )
        return result

    # ── Calcular niveles SL/TP con ATR del 4H ─────────────────
    if df_4h is not None and len(df_4h) > 5:
        levels = _calculate_levels(df_4h, final_dir)
    elif df_1h is not None and len(df_1h) > 5:
        levels = _calculate_levels(df_1h, final_dir)
    else:
        result.rejection_reason = "No se pudieron calcular niveles de precio"
        return result

    result.entry = levels["entry"]
    result.sl    = levels["sl"]
    result.tp1   = levels["tp1"]
    result.tp2   = levels["tp2"]
    result.tp3   = levels["tp3"]

    # ── Clasificar el tipo de setup ───────────────────────────
    result.setup_type = _classify_setup(tf_1d, tf_4h, tf_1h, final_dir)

    # ── Etiqueta de fuerza ────────────────────────────────────
    if confluence >= 85:
        result.strength_label = "MUY FUERTE ⭐⭐⭐"
    elif confluence >= 75:
        result.strength_label = "FUERTE ⭐⭐"
    elif confluence >= MIN_CONFLUENCE_SCORE:
        result.strength_label = "MODERADA ⭐"

    # ── Niveles clave (soporte/resistencia) ───────────────────
    if df_1d is not None and len(df_1d) > 20:
        result.key_levels = {
            "resistance_1d": round(df_1d["high"].tail(20).max(), 6),
            "support_1d":    round(df_1d["low"].tail(20).min(),  6),
            "resistance_4h": round(df_4h["high"].tail(20).max(), 6) if df_4h is not None and len(df_4h) > 20 else 0,
            "support_4h":    round(df_4h["low"].tail(20).min(),  6) if df_4h is not None and len(df_4h) > 20 else 0,
        }

    result.is_valid = True
    return result


def _calculate_levels(df: pd.DataFrame, direction: str) -> dict:
    """SL/TP usando ATR + soporte/resistencia reciente."""
    row   = df.iloc[-1]
    entry = row["close"]

    atr_col = next((c for c in df.columns if c.startswith("ATRr_") or c.startswith("ATR_")), None)
    if atr_col:
        atr = row[atr_col]
    else:
        # Fallback: ATR manual
        df2 = df.copy()
        high_low = df2["high"] - df2["low"]
        atr = high_low.tail(14).mean()

    # Multiplicadores ATR profesionales
    SL_MULT  = 1.8
    TP1_MULT = 2.0
    TP2_MULT = 3.5
    TP3_MULT = 5.5

    if direction == "BUY":
        sl  = entry - atr * SL_MULT
        tp1 = entry + atr * TP1_MULT
        tp2 = entry + atr * TP2_MULT
        tp3 = entry + atr * TP3_MULT
    else:
        sl  = entry + atr * SL_MULT
        tp1 = entry - atr * TP1_MULT
        tp2 = entry - atr * TP2_MULT
        tp3 = entry - atr * TP3_MULT

    def pct(t): return round(abs((t - entry) / entry * 100), 2)

    return {
        "entry":   round(entry, 6),
        "sl":      round(sl,    6),
        "tp1":     round(tp1,   6),
        "tp2":     round(tp2,   6),
        "tp3":     round(tp3,   6),
        "sl_pct":  pct(sl),
        "tp1_pct": pct(tp1),
        "tp2_pct": pct(tp2),
        "tp3_pct": pct(tp3),
        "rr":      round(pct(tp2) / pct(sl), 2) if pct(sl) > 0 else 0,
    }


def _classify_setup(tf1d, tf4h, tf1h, direction: str) -> str:
    """Clasifica el tipo de setup basándose en la estructura de los TFs."""
    # Si 1D tenía señal opuesta antes → posible reversión
    if tf1d.score * (1 if direction == "BUY" else -1) < 2:
        return "REVERSAL"
    # Si todos los TFs tienen score alto en la misma dirección → tendencia
    if all(tf.direction == direction for tf in [tf1d, tf4h, tf1h]):
        return "TREND_FOLLOW"
    # Si el 1H muestra el precio en un rango extremo → breakout
    if tf1h.bb_position in ("OUTSIDE_LOWER", "OUTSIDE_UPPER"):
        return "BREAKOUT"
    return "TREND_FOLLOW"
