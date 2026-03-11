"""
data_fetcher.py - Datos de mercado + indicadores técnicos
Librería: ta (compatible Python 3.11+)
"""
import ta
import yfinance as yf
import pandas as pd
import numpy as np
import logging

logger = logging.getLogger(__name__)


def fetch_asset_data(symbol: str, period: str = "5d", interval: str = "1h") -> pd.DataFrame | None:
    try:
        df = yf.Ticker(symbol).history(period=period, interval=interval)
        if df.empty or len(df) < 10:
            logger.warning(f"  ⚠️ {symbol}: datos insuficientes ({len(df)} filas)")
            return None
        df.columns = [c.lower() for c in df.columns]
        df = df[["open", "high", "low", "close", "volume"]].copy()
        df = df[df["close"] > 0].dropna()
        logger.info(f"  📥 {symbol} {interval}: {len(df)} filas OK")
        return df
    except Exception as e:
        logger.error(f"  ❌ fetch {symbol}: {e}")
        return None


def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """Agrega indicadores técnicos. NO hace dropna global para no perder datos."""
    if df is None or len(df) < 15:
        return df
    try:
        c = df["close"]
        h = df["high"]
        l = df["low"]
        v = df["volume"]

        # EMAs
        df["EMA_9"]  = ta.trend.EMAIndicator(c, window=9).ema_indicator()
        df["EMA_21"] = ta.trend.EMAIndicator(c, window=21).ema_indicator()
        df["EMA_50"] = ta.trend.EMAIndicator(c, window=50).ema_indicator()

        # RSI
        df["RSI_14"] = ta.momentum.RSIIndicator(c, window=14).rsi()

        # MACD
        macd = ta.trend.MACD(c, window_slow=26, window_fast=12, window_sign=9)
        df["MACDh_12_26_9"] = macd.macd_diff()

        # Bollinger
        bb = ta.volatility.BollingerBands(c, window=20, window_dev=2)
        df["BBL_20"] = bb.bollinger_lband()
        df["BBU_20"] = bb.bollinger_hband()

        # ATR
        df["ATR_14"] = ta.volatility.AverageTrueRange(h, l, c, window=14).average_true_range()

        # ADX
        df["ADX_14"] = ta.trend.ADXIndicator(h, l, c, window=14).adx()

        # Solo eliminar filas donde CLOSE sea NaN (no tocar el resto)
        df = df[df["close"].notna() & df["RSI_14"].notna()].copy()

        logger.info(f"  ✅ Indicadores OK: {len(df)} filas, cols={list(df.columns)}")
        return df

    except Exception as e:
        logger.error(f"  ❌ add_indicators: {e}", exc_info=True)
        return df


def calculate_sl_tp(df: pd.DataFrame, direction: str) -> dict:
    if df is None or df.empty:
        return {}
    row   = df.iloc[-1]
    entry = float(row["close"])
    atr   = float(row["ATR_14"]) if "ATR_14" in df.columns and not pd.isna(row["ATR_14"]) \
            else float((df["high"] - df["low"]).tail(14).mean())

    if direction == "BUY":
        sl, tp1, tp2, tp3 = entry-atr*1.8, entry+atr*2.0, entry+atr*3.5, entry+atr*5.5
    else:
        sl, tp1, tp2, tp3 = entry+atr*1.8, entry-atr*2.0, entry-atr*3.5, entry-atr*5.5

    def pct(t): return round(abs((t-entry)/entry*100), 2)
    return {
        "entry": round(entry,6), "sl": round(sl,6),
        "tp1": round(tp1,6), "tp2": round(tp2,6), "tp3": round(tp3,6),
        "sl_pct": pct(sl), "tp1_pct": pct(tp1), "tp2_pct": pct(tp2), "tp3_pct": pct(tp3),
    }


def format_price(price: float, symbol: str = "") -> str:
    if price is None: return "N/A"
    if price > 1000:  return f"${price:,.2f}"
    if price > 1:     return f"${price:.4f}"
    return f"${price:.6f}"
