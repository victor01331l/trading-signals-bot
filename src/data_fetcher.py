"""
data_fetcher.py - Obtiene datos de mercado y calcula indicadores técnicos
Usa yfinance (gratis) + ta library (compatible con Python 3.11+)
"""
import ta
import yfinance as yf
import pandas as pd
import logging

logger = logging.getLogger(__name__)


def fetch_asset_data(symbol: str, period: str = "5d", interval: str = "1h") -> pd.DataFrame | None:
    """
    Descarga datos OHLCV de un activo usando yfinance (100% gratuito).
    """
    try:
        ticker = yf.Ticker(symbol)
        df = ticker.history(period=period, interval=interval)

        if df.empty or len(df) < 20:
            logger.warning(f"Datos insuficientes para {symbol}")
            return None

        df.columns = [c.lower() for c in df.columns]
        df = df[["open", "high", "low", "close", "volume"]].copy()
        df.dropna(inplace=True)
        return df
    except Exception as e:
        logger.error(f"Error fetching {symbol}: {e}")
        return None


def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """
    Agrega indicadores técnicos usando la librería `ta`.
    Compatible con Python 3.11+, sin problemas de instalación.
    """
    if df is None or len(df) < 20:
        return df

    try:
        # ── Tendencia ──────────────────────────────────────────
        df["EMA_9"]  = ta.trend.EMAIndicator(df["close"], window=9).ema_indicator()
        df["EMA_21"] = ta.trend.EMAIndicator(df["close"], window=21).ema_indicator()
        df["EMA_50"] = ta.trend.EMAIndicator(df["close"], window=50).ema_indicator()
        df["SMA_200"]= ta.trend.SMAIndicator(df["close"], window=200).sma_indicator()

        # ADX — fuerza de tendencia
        adx = ta.trend.ADXIndicator(df["high"], df["low"], df["close"], window=14)
        df["ADX_14"] = adx.adx()

        # ── Momentum ───────────────────────────────────────────
        df["RSI_14"] = ta.momentum.RSIIndicator(df["close"], window=14).rsi()

        macd = ta.trend.MACD(df["close"], window_slow=26, window_fast=12, window_sign=9)
        df["MACD"]      = macd.macd()
        df["MACDs"]     = macd.macd_signal()
        df["MACDh_12_26_9"] = macd.macd_diff()

        stoch = ta.momentum.StochasticOscillator(
            df["high"], df["low"], df["close"], window=14, smooth_window=3
        )
        df["STOCHk_14"] = stoch.stoch()
        df["STOCHd_14"] = stoch.stoch_signal()

        # ── Volatilidad ────────────────────────────────────────
        bb = ta.volatility.BollingerBands(df["close"], window=20, window_dev=2)
        df["BBL_20"] = bb.bollinger_lband()
        df["BBM_20"] = bb.bollinger_mavg()
        df["BBU_20"] = bb.bollinger_hband()

        atr = ta.volatility.AverageTrueRange(df["high"], df["low"], df["close"], window=14)
        df["ATR_14"] = atr.average_true_range()

        # ── Volumen ────────────────────────────────────────────
        if df["volume"].sum() > 0:
            df["OBV"] = ta.volume.OnBalanceVolumeIndicator(
                df["close"], df["volume"]
            ).on_balance_volume()

        df.dropna(inplace=True)
        return df

    except Exception as e:
        logger.error(f"Error adding indicators: {e}")
        return df


def get_current_price(symbol: str) -> float | None:
    """Obtiene el precio actual de un activo."""
    try:
        ticker = yf.Ticker(symbol)
        return float(ticker.fast_info.last_price)
    except Exception:
        try:
            df = fetch_asset_data(symbol, period="1d", interval="1m")
            return float(df["close"].iloc[-1]) if df is not None else None
        except Exception:
            return None


def analyze_trend(df: pd.DataFrame) -> dict:
    """
    Analiza la tendencia usando los indicadores calculados.
    Retorna: direction, strength_label, strength_pct, score, signals
    """
    if df is None or df.empty:
        return {"direction": "NEUTRAL", "strength_label": "DÉBIL",
                "strength_pct": 0, "score": 0, "signals": []}

    score   = 0
    signals = []
    row     = df.iloc[-1]
    prev    = df.iloc[-2] if len(df) > 1 else row
    close   = row["close"]

    # ── EMAs ──────────────────────────────────────────────────
    if "EMA_9" in df.columns and "EMA_21" in df.columns:
        if row["EMA_9"] > row["EMA_21"]:
            score += 1
            signals.append("EMA9 > EMA21 (alcista)")
        else:
            score -= 1
            signals.append("EMA9 < EMA21 (bajista)")

    if "EMA_50" in df.columns:
        if close > row["EMA_50"]:
            score += 1
            signals.append("Precio > EMA50 (alcista)")
        else:
            score -= 1
            signals.append("Precio < EMA50 (bajista)")

    if all(c in df.columns for c in ["EMA_9", "EMA_21", "EMA_50"]):
        if row["EMA_9"] > row["EMA_21"] > row["EMA_50"]:
            score += 1
            signals.append("EMAs alineadas alcistas (9>21>50)")
        elif row["EMA_9"] < row["EMA_21"] < row["EMA_50"]:
            score -= 1
            signals.append("EMAs alineadas bajistas (9<21<50)")

    # ── RSI ───────────────────────────────────────────────────
    if "RSI_14" in df.columns:
        rsi = row["RSI_14"]
        if rsi < 30:
            score += 2
            signals.append(f"RSI={rsi:.1f} (sobreventa - compra)")
        elif rsi > 70:
            score -= 2
            signals.append(f"RSI={rsi:.1f} (sobrecompra - venta)")

    # ── MACD ──────────────────────────────────────────────────
    if "MACDh_12_26_9" in df.columns:
        macdh      = row["MACDh_12_26_9"]
        prev_macdh = prev["MACDh_12_26_9"]
        if macdh > 0 and prev_macdh <= 0:
            score += 2
            signals.append("Cruce MACD alcista (señal fresca)")
        elif macdh < 0 and prev_macdh >= 0:
            score -= 2
            signals.append("Cruce MACD bajista (señal fresca)")
        elif macdh > 0:
            score += 1
        else:
            score -= 1

    # ── Bollinger Bands ────────────────────────────────────────
    if "BBL_20" in df.columns and "BBU_20" in df.columns:
        if close < row["BBL_20"]:
            score += 1
            signals.append("Precio bajo banda Bollinger inferior")
        elif close > row["BBU_20"]:
            score -= 1
            signals.append("Precio sobre banda Bollinger superior")

    # ── ADX ───────────────────────────────────────────────────
    if "ADX_14" in df.columns:
        adx = row["ADX_14"]
        if adx < 18:
            score = int(score * 0.6)
            signals.append(f"⚠️ ADX bajo ({adx:.0f}) — mercado sin tendencia")

    # ── Resultado ─────────────────────────────────────────────
    abs_score = abs(score)
    if abs_score >= 5:
        strength_label = "MUY FUERTE"
        strength_pct   = min(abs_score * 10, 95)
    elif abs_score >= 3:
        strength_label = "FUERTE"
        strength_pct   = abs_score * 12
    elif abs_score >= 1:
        strength_label = "MODERADA"
        strength_pct   = abs_score * 15
    else:
        strength_label = "DÉBIL"
        strength_pct   = 20

    direction = "BUY" if score > 0 else ("SELL" if score < 0 else "NEUTRAL")

    return {
        "direction":      direction,
        "strength_label": strength_label,
        "strength_pct":   strength_pct,
        "score":          score,
        "signals":        signals,
    }


def calculate_sl_tp(df: pd.DataFrame, direction: str) -> dict:
    """Calcula SL y TPs usando ATR."""
    if df is None or df.empty:
        return {}

    row   = df.iloc[-1]
    entry = row["close"]
    atr   = row.get("ATR_14", entry * 0.015)

    SL  = 1.8
    TP1 = 2.0
    TP2 = 3.5
    TP3 = 5.5

    if direction == "BUY":
        sl, tp1, tp2, tp3 = entry-atr*SL, entry+atr*TP1, entry+atr*TP2, entry+atr*TP3
    else:
        sl, tp1, tp2, tp3 = entry+atr*SL, entry-atr*TP1, entry-atr*TP2, entry-atr*TP3

    def pct(t): return round(abs((t - entry) / entry * 100), 2)

    return {
        "entry": round(entry, 6), "sl": round(sl, 6),
        "tp1": round(tp1, 6), "tp2": round(tp2, 6), "tp3": round(tp3, 6),
        "sl_pct": pct(sl), "tp1_pct": pct(tp1),
        "tp2_pct": pct(tp2), "tp3_pct": pct(tp3),
        "recent_high": round(df["high"].tail(20).max(), 6),
        "recent_low":  round(df["low"].tail(20).min(),  6),
        "atr": round(atr, 6),
    }


def format_price(price: float, symbol: str) -> str:
    """Formatea el precio según el tipo de activo."""
    if price is None:
        return "N/A"
    if "=" in symbol and any(x in symbol for x in ["USD", "EUR", "GBP"]):
        return f"{price:.5f}" if "JPY" not in symbol else f"{price:.3f}"
    elif price > 1000:
        return f"${price:,.2f}"
    elif price > 1:
        return f"${price:.4f}"
    else:
        return f"${price:.6f}"
