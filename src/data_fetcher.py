"""
data_fetcher.py - Obtiene datos de mercado en tiempo real
Usa yfinance (GRATIS) para obtener precios y datos históricos
"""
import yfinance as yf
import pandas as pd
import pandas_ta as ta
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


def fetch_asset_data(symbol: str, period: str = "5d", interval: str = "1h") -> pd.DataFrame | None:
    """
    Descarga datos OHLCV de un activo usando yfinance (100% gratuito).
    
    Args:
        symbol: Ticker de Yahoo Finance (ej: 'BTC-USD', 'EURUSD=X', 'GC=F')
        period:   '1d','5d','1mo','3mo','6mo','1y','2y','5y','10y','ytd','max'
        interval: '1m','2m','5m','15m','30m','60m','90m','1h','1d','5d','1wk','1mo'
    
    Returns:
        DataFrame con columnas OHLCV + indicadores técnicos
    """
    try:
        ticker = yf.Ticker(symbol)
        df = ticker.history(period=period, interval=interval)
        
        if df.empty or len(df) < 20:
            logger.warning(f"Datos insuficientes para {symbol}")
            return None
        
        # Renombrar columnas a minúsculas
        df.columns = [c.lower() for c in df.columns]
        df = df[["open", "high", "low", "close", "volume"]].copy()
        df.dropna(inplace=True)
        
        return df
    except Exception as e:
        logger.error(f"Error fetching {symbol}: {e}")
        return None


def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """
    Agrega indicadores técnicos al DataFrame.
    Usa pandas-ta (GRATIS y muy completo).
    """
    if df is None or len(df) < 20:
        return df
    
    try:
        # Tendencia
        df.ta.ema(length=9,  append=True)   # EMA rápida
        df.ta.ema(length=21, append=True)   # EMA media
        df.ta.ema(length=50, append=True)   # EMA lenta
        df.ta.sma(length=200, append=True)  # SMA 200 (tendencia mayor)
        
        # Momentum
        df.ta.rsi(length=14, append=True)   # RSI
        df.ta.macd(fast=12, slow=26, signal=9, append=True)  # MACD
        df.ta.stoch(k=14, d=3, append=True) # Estocástico
        
        # Volatilidad
        df.ta.bbands(length=20, std=2, append=True)  # Bandas de Bollinger
        df.ta.atr(length=14, append=True)            # ATR (para SL/TP)
        
        # Volumen
        if "volume" in df.columns and df["volume"].sum() > 0:
            df.ta.obv(append=True)  # On-Balance Volume
        
        df.dropna(inplace=True)
        return df
    
    except Exception as e:
        logger.error(f"Error adding indicators: {e}")
        return df


def get_current_price(symbol: str) -> float | None:
    """Obtiene el precio actual de un activo."""
    try:
        ticker = yf.Ticker(symbol)
        info = ticker.fast_info
        return float(info.last_price)
    except Exception:
        try:
            df = fetch_asset_data(symbol, period="1d", interval="1m")
            return float(df["close"].iloc[-1]) if df is not None else None
        except Exception:
            return None


def analyze_trend(df: pd.DataFrame) -> dict:
    """
    Analiza la tendencia actual del activo basándose en los indicadores.
    
    Returns:
        dict con: direction, strength, score, signals_list
    """
    if df is None or df.empty:
        return {"direction": "NEUTRAL", "strength": 0, "score": 0, "signals": []}
    
    score = 0
    signals = []
    row = df.iloc[-1]
    prev = df.iloc[-2] if len(df) > 1 else row

    close = row["close"]

    # ── EMAs ──────────────────────────────────────────────────
    ema9_col  = [c for c in df.columns if "EMA_9"  in c]
    ema21_col = [c for c in df.columns if "EMA_21" in c]
    ema50_col = [c for c in df.columns if "EMA_50" in c]

    if ema9_col and ema21_col:
        ema9  = row[ema9_col[0]]
        ema21 = row[ema21_col[0]]
        if ema9 > ema21:
            score += 1
            signals.append("EMA9 > EMA21 (alcista)")
        else:
            score -= 1
            signals.append("EMA9 < EMA21 (bajista)")

    if ema50_col:
        ema50 = row[ema50_col[0]]
        if close > ema50:
            score += 1
            signals.append("Precio > EMA50 (alcista)")
        else:
            score -= 1
            signals.append("Precio < EMA50 (bajista)")

    # ── RSI ───────────────────────────────────────────────────
    rsi_col = [c for c in df.columns if "RSI_14" in c]
    if rsi_col:
        rsi = row[rsi_col[0]]
        if rsi < 30:
            score += 2
            signals.append(f"RSI={rsi:.1f} (sobreventa - compra)")
        elif rsi > 70:
            score -= 2
            signals.append(f"RSI={rsi:.1f} (sobrecompra - venta)")
        elif 40 < rsi < 60:
            signals.append(f"RSI={rsi:.1f} (neutro)")

    # ── MACD ──────────────────────────────────────────────────
    macd_col = [c for c in df.columns if c.startswith("MACD_")]
    macdh_col = [c for c in df.columns if "MACDh_" in c]

    if macd_col and macdh_col:
        macdh = row[macdh_col[0]]
        prev_macdh = prev[macdh_col[0]]
        if macdh > 0 and prev_macdh <= 0:
            score += 2
            signals.append("Cruce MACD alcista")
        elif macdh < 0 and prev_macdh >= 0:
            score -= 2
            signals.append("Cruce MACD bajista")
        elif macdh > 0:
            score += 1
            signals.append("MACD positivo (alcista)")
        else:
            score -= 1
            signals.append("MACD negativo (bajista)")

    # ── BOLLINGER BANDS ────────────────────────────────────────
    bbl_col = [c for c in df.columns if "BBL_" in c]
    bbu_col = [c for c in df.columns if "BBU_" in c]

    if bbl_col and bbu_col:
        bbl = row[bbl_col[0]]
        bbu = row[bbu_col[0]]
        if close < bbl:
            score += 1
            signals.append("Precio bajo banda Bollinger (rebote alcista)")
        elif close > bbu:
            score -= 1
            signals.append("Precio sobre banda Bollinger (corrección posible)")

    # ── RESULTADO ─────────────────────────────────────────────
    abs_score = abs(score)
    if abs_score >= 5:
        strength_label = "MUY FUERTE"
        strength_pct = min(abs_score * 10, 95)
    elif abs_score >= 3:
        strength_label = "FUERTE"
        strength_pct = abs_score * 12
    elif abs_score >= 1:
        strength_label = "MODERADA"
        strength_pct = abs_score * 15
    else:
        strength_label = "DÉBIL"
        strength_pct = 20

    direction = "BUY" if score > 0 else ("SELL" if score < 0 else "NEUTRAL")

    return {
        "direction":       direction,
        "strength_label":  strength_label,
        "strength_pct":    strength_pct,
        "score":           score,
        "signals":         signals,
    }


def calculate_sl_tp(df: pd.DataFrame, direction: str, risk_pct: float = 1.5) -> dict:
    """
    Calcula niveles de Stop Loss y Take Profit usando ATR.
    
    Args:
        df:         DataFrame con indicadores
        direction:  'BUY' o 'SELL'
        risk_pct:   Porcentaje de riesgo para SL (default 1.5%)
    
    Returns:
        dict con entry, sl, tp1, tp2, tp3
    """
    if df is None or df.empty:
        return {}

    row   = df.iloc[-1]
    entry = row["close"]

    # ATR para SL dinámico
    atr_col = [c for c in df.columns if c.startswith("ATRr_") or c.startswith("ATR")]
    atr = row[atr_col[0]] if atr_col else entry * (risk_pct / 100)

    atr_multiplier_sl  = 1.5
    atr_multiplier_tp1 = 2.0
    atr_multiplier_tp2 = 3.5
    atr_multiplier_tp3 = 5.0

    if direction == "BUY":
        sl  = entry - (atr * atr_multiplier_sl)
        tp1 = entry + (atr * atr_multiplier_tp1)
        tp2 = entry + (atr * atr_multiplier_tp2)
        tp3 = entry + (atr * atr_multiplier_tp3)
    else:  # SELL
        sl  = entry + (atr * atr_multiplier_sl)
        tp1 = entry - (atr * atr_multiplier_tp1)
        tp2 = entry - (atr * atr_multiplier_tp2)
        tp3 = entry - (atr * atr_multiplier_tp3)

    def pct(target):
        return ((target - entry) / entry) * 100

    # Soporte/resistencia: usar max/min reciente
    recent_high = df["high"].tail(20).max()
    recent_low  = df["low"].tail(20).min()

    return {
        "entry":        round(entry, 6),
        "sl":           round(sl,    6),
        "tp1":          round(tp1,   6),
        "tp2":          round(tp2,   6),
        "tp3":          round(tp3,   6),
        "sl_pct":       round(abs(pct(sl)),  2),
        "tp1_pct":      round(abs(pct(tp1)), 2),
        "tp2_pct":      round(abs(pct(tp2)), 2),
        "tp3_pct":      round(abs(pct(tp3)), 2),
        "recent_high":  round(recent_high,   6),
        "recent_low":   round(recent_low,    6),
        "atr":          round(atr,           6),
    }


def format_price(price: float, symbol: str) -> str:
    """Formatea el precio según el tipo de activo."""
    if price is None:
        return "N/A"
    
    if any(x in symbol for x in ["USD", "EUR", "GBP", "JPY"]) and "=" in symbol:
        # Forex
        return f"{price:.5f}" if "JPY" not in symbol else f"{price:.3f}"
    elif price > 1000:
        return f"${price:,.2f}"
    elif price > 1:
        return f"${price:.4f}"
    else:
        return f"${price:.6f}"
