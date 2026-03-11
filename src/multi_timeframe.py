"""
multi_timeframe.py — Análisis multi-timeframe robusto
Reescrito completamente para usar librería `ta` (Python 3.11+)
"""
import logging
import pandas as pd
from dataclasses import dataclass, field
from src.data_fetcher import fetch_asset_data, add_indicators

logger = logging.getLogger(__name__)

MIN_CONFLUENCE_SCORE = 55


@dataclass
class TimeframeSignal:
    tf: str
    direction: str = "NEUTRAL"
    score: int = 0
    reasons: list = field(default_factory=list)
    rsi: float = 0.0
    macd_hist: float = 0.0
    ema_alignment: str = ""
    bb_position: str = ""
    trend_strength: float = 0.0


@dataclass
class ConfluentSignal:
    symbol: str
    display: str
    category: str
    direction: str = "NEUTRAL"
    confluence_score: int = 0
    is_valid: bool = False
    rejection_reason: str = ""
    tf_daily: TimeframeSignal = None
    tf_4h: TimeframeSignal = None
    tf_1h: TimeframeSignal = None
    entry: float = 0.0
    sl: float = 0.0
    tp1: float = 0.0
    tp2: float = 0.0
    tp3: float = 0.0
    setup_type: str = ""
    strength_label: str = ""
    key_levels: dict = field(default_factory=dict)


def _analyze_single_tf(df: pd.DataFrame, tf_label: str) -> TimeframeSignal:
    result = TimeframeSignal(tf=tf_label)
    if df is None or len(df) < 5:
        result.reasons.append("Sin datos suficientes")
        return result

    cols = list(df.columns)
    logger.info(f"      [{tf_label}] filas={len(df)} cols_muestra={cols[:8]}")

    row   = df.iloc[-1]
    prev  = df.iloc[-2] if len(df) > 2 else row
    close = float(row["close"])
    score = 0

    # RSI
    if "RSI_14" in df.columns:
        rsi = float(row["RSI_14"])
        result.rsi = round(rsi, 1)
        if rsi <= 30:
            score += 3; result.reasons.append(f"RSI sobreventa ({rsi:.0f})")
        elif rsi <= 45:
            score += 1; result.reasons.append(f"RSI bajo ({rsi:.0f})")
        elif rsi >= 70:
            score -= 3; result.reasons.append(f"RSI sobrecompra ({rsi:.0f})")
        elif rsi >= 55:
            score -= 1; result.reasons.append(f"RSI alto ({rsi:.0f})")
        else:
            result.reasons.append(f"RSI neutro ({rsi:.0f})")
    else:
        result.reasons.append("RSI_14 no encontrado")

    # MACD
    if "MACDh_12_26_9" in df.columns:
        macdh      = float(row["MACDh_12_26_9"])
        prev_macdh = float(prev["MACDh_12_26_9"])
        result.macd_hist = round(macdh, 6)
        if macdh > 0 and prev_macdh <= 0:
            score += 3; result.reasons.append("Cruce MACD alcista")
        elif macdh < 0 and prev_macdh >= 0:
            score -= 3; result.reasons.append("Cruce MACD bajista")
        elif macdh > 0:
            score += 1; result.reasons.append("MACD positivo")
        else:
            score -= 1; result.reasons.append("MACD negativo")
    else:
        result.reasons.append("MACDh no encontrado")

    # EMAs
    ema9  = float(row["EMA_9"])  if "EMA_9"  in df.columns else None
    ema21 = float(row["EMA_21"]) if "EMA_21" in df.columns else None
    ema50 = float(row["EMA_50"]) if "EMA_50" in df.columns else None

    if ema9 and ema21:
        if close > ema9 > ema21:
            score += 2; result.ema_alignment = "BULLISH"
            result.reasons.append("Precio>EMA9>EMA21")
        elif close < ema9 < ema21:
            score -= 2; result.ema_alignment = "BEARISH"
            result.reasons.append("Precio<EMA9<EMA21")

    if ema50:
        if close > ema50:
            score += 1; result.reasons.append("Precio sobre EMA50")
        else:
            score -= 1; result.reasons.append("Precio bajo EMA50")

    if ema9 and ema21 and ema50:
        if ema9 > ema21 > ema50:
            score += 1; result.reasons.append("EMAs alineadas alcistas")
        elif ema9 < ema21 < ema50:
            score -= 1; result.reasons.append("EMAs alineadas bajistas")

    # Bollinger
    if "BBL_20" in df.columns and "BBU_20" in df.columns:
        bbl = float(row["BBL_20"])
        bbu = float(row["BBU_20"])
        if close < bbl:
            score += 2; result.bb_position = "LOWER"
            result.reasons.append("Precio bajo BB inferior")
        elif close > bbu:
            score -= 2; result.bb_position = "UPPER"
            result.reasons.append("Precio sobre BB superior")

    # ADX
    if "ADX_14" in df.columns:
        adx = float(row["ADX_14"])
        result.trend_strength = round(adx, 1)
        if adx < 18:
            score = int(score * 0.5)
            result.reasons.append(f"ADX bajo ({adx:.0f}) mercado lateral")
        elif adx > 30:
            result.reasons.append(f"Tendencia fuerte ADX={adx:.0f}")

    result.score = score
    logger.info(f"      [{tf_label}] score={score}")

    result.direction = "BUY" if score >= 3 else ("SELL" if score <= -3 else "NEUTRAL")
    return result


def _resample_4h(df_1h: pd.DataFrame) -> pd.DataFrame:
    try:
        df4 = df_1h.resample("4h").agg({
            "open": "first", "high": "max",
            "low": "min", "close": "last", "volume": "sum"
        }).dropna()
        return df4 if len(df4) >= 20 else None
    except Exception:
        return None


def _calculate_levels(df: pd.DataFrame, direction: str) -> dict:
    row   = df.iloc[-1]
    entry = float(row["close"])
    atr   = float(row["ATR_14"]) if "ATR_14" in df.columns \
            else float((df["high"] - df["low"]).tail(14).mean())

    if direction == "BUY":
        sl, tp1, tp2, tp3 = (entry-atr*1.8, entry+atr*2.0,
                              entry+atr*3.5, entry+atr*5.5)
    else:
        sl, tp1, tp2, tp3 = (entry+atr*1.8, entry-atr*2.0,
                              entry-atr*3.5, entry-atr*5.5)

    def pct(t): return round(abs((t-entry)/entry*100), 2)
    return {"entry": round(entry,6), "sl": round(sl,6),
            "tp1": round(tp1,6), "tp2": round(tp2,6), "tp3": round(tp3,6),
            "sl_pct": pct(sl), "tp1_pct": pct(tp1),
            "tp2_pct": pct(tp2), "tp3_pct": pct(tp3)}


def analyze_multi_timeframe(symbol: str, display: str, category: str) -> ConfluentSignal:
    result = ConfluentSignal(symbol=symbol, display=display, category=category)

    from config import ASSET_TIMEFRAMES
    min_score = ASSET_TIMEFRAMES.get(category, {}).get("min_score", 55)

    try:
        # 1D
        df_1d = fetch_asset_data(symbol, period="6mo", interval="1d")
        if df_1d is not None and len(df_1d) >= 30:
            df_1d = add_indicators(df_1d)
        tf_1d = _analyze_single_tf(df_1d, "1D") if df_1d is not None \
                else TimeframeSignal(tf="1D", reasons=["Sin datos"])

        # 4H (resamplear de 1H)
        df_1h_raw = fetch_asset_data(symbol, period="1mo", interval="1h")
        df_4h = None
        if df_1h_raw is not None and len(df_1h_raw) >= 50:
            df_4h = _resample_4h(df_1h_raw)
            if df_4h is not None:
                df_4h = add_indicators(df_4h)
        tf_4h = _analyze_single_tf(df_4h, "4H") if df_4h is not None \
                else TimeframeSignal(tf="4H", reasons=["Sin datos"])

        # 1H
        df_1h = fetch_asset_data(symbol, period="5d", interval="1h")
        if df_1h is not None and len(df_1h) >= 20:
            df_1h = add_indicators(df_1h)
        tf_1h = _analyze_single_tf(df_1h, "1H") if df_1h is not None \
                else TimeframeSignal(tf="1H", reasons=["Sin datos"])

    except Exception as e:
        logger.error(f"Error MTF {symbol}: {e}", exc_info=True)
        result.rejection_reason = f"Error: {e}"
        return result

    result.tf_daily = tf_1d
    result.tf_4h    = tf_4h
    result.tf_1h    = tf_1h

    dirs  = [tf_1d.direction, tf_4h.direction, tf_1h.direction]
    buys  = dirs.count("BUY")
    sells = dirs.count("SELL")

    logger.info(f"   MTF {symbol}: 1D={tf_1d.direction}({tf_1d.score}) "
                f"4H={tf_4h.direction}({tf_4h.score}) "
                f"1H={tf_1h.direction}({tf_1h.score})")

    if buys >= 2 and tf_1d.direction != "SELL":
        final_dir = "BUY"
    elif sells >= 2 and tf_1d.direction != "BUY":
        final_dir = "SELL"
    else:
        result.rejection_reason = (f"TFs no alineados: 1D={tf_1d.direction} "
                                    f"4H={tf_4h.direction} 1H={tf_1h.direction}")
        return result

    result.direction = final_dir
    m = 1 if final_dir == "BUY" else -1

    MAX = 14
    n1d = min(max(tf_1d.score * m / MAX, 0), 1)
    n4h = min(max(tf_4h.score * m / MAX, 0), 1)
    n1h = min(max(tf_1h.score * m / MAX, 0), 1)
    confluence = int((n1d*0.40 + n4h*0.35 + n1h*0.25) * 100)
    result.confluence_score = confluence

    if confluence < min_score:
        result.rejection_reason = f"Score {confluence}/100 < mínimo {min_score}"
        return result

    df_ref = df_4h if (df_4h is not None and len(df_4h) >= 5) else df_1h
    if df_ref is None:
        result.rejection_reason = "Sin datos para niveles"
        return result

    levels = _calculate_levels(df_ref, final_dir)
    result.entry = levels["entry"]
    result.sl    = levels["sl"]
    result.tp1   = levels["tp1"]
    result.tp2   = levels["tp2"]
    result.tp3   = levels["tp3"]

    result.setup_type = ("BREAKOUT" if tf_1h.bb_position in ("LOWER","UPPER")
                         else "TREND_FOLLOW" if all(d==final_dir for d in dirs)
                         else "REVERSAL")

    result.strength_label = ("MUY FUERTE ⭐⭐⭐" if confluence >= 80
                              else "FUERTE ⭐⭐" if confluence >= 65
                              else "MODERADA ⭐")

    if df_1d is not None and len(df_1d) >= 20:
        result.key_levels = {
            "resistance_1d": round(float(df_1d["high"].tail(20).max()), 6),
            "support_1d":    round(float(df_1d["low"].tail(20).min()),  6),
        }

    result.is_valid = True
    return result
