"""
Technical and Fundamental Analysis Module

Computes indicators and generates BUY/HOLD/SELL signals.
"""

import pandas as pd
import numpy as np
from ta.trend import SMAIndicator, EMAIndicator, MACD
from ta.momentum import RSIIndicator
from ta.volatility import BollingerBands

from config import TA_CONFIG, SIGNAL_WEIGHTS, SIGNAL_THRESHOLDS


def compute_technical_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """
    Add all technical indicators to the price DataFrame.
    """
    if df.empty or len(df) < TA_CONFIG["sma_long"]:
        return df

    close = df["Close"]

    # Simple Moving Averages
    df["SMA_short"] = SMAIndicator(close, window=TA_CONFIG["sma_short"]).sma_indicator()
    df["SMA_long"] = SMAIndicator(close, window=TA_CONFIG["sma_long"]).sma_indicator()

    # Exponential Moving Averages
    df["EMA_short"] = EMAIndicator(close, window=TA_CONFIG["ema_short"]).ema_indicator()
    df["EMA_long"] = EMAIndicator(close, window=TA_CONFIG["ema_long"]).ema_indicator()

    # RSI
    df["RSI"] = RSIIndicator(close, window=TA_CONFIG["rsi_period"]).rsi()

    # MACD
    macd = MACD(
        close,
        window_fast=TA_CONFIG["macd_fast"],
        window_slow=TA_CONFIG["macd_slow"],
        window_sign=TA_CONFIG["macd_signal"],
    )
    df["MACD"] = macd.macd()
    df["MACD_signal"] = macd.macd_signal()
    df["MACD_histogram"] = macd.macd_diff()

    # Bollinger Bands
    bb = BollingerBands(
        close,
        window=TA_CONFIG["bollinger_period"],
        window_dev=TA_CONFIG["bollinger_std"],
    )
    df["BB_upper"] = bb.bollinger_hband()
    df["BB_middle"] = bb.bollinger_mavg()
    df["BB_lower"] = bb.bollinger_lband()

    return df


def get_sma_signal(df: pd.DataFrame) -> float:
    """
    SMA crossover signal.
    Returns value between -1 (bearish) and 1 (bullish).
    """
    if df.empty or "SMA_short" not in df.columns:
        return 0.0

    latest = df.iloc[-1]
    if pd.isna(latest["SMA_short"]) or pd.isna(latest["SMA_long"]):
        return 0.0

    # Percentage difference between short and long SMA
    diff_pct = (latest["SMA_short"] - latest["SMA_long"]) / latest["SMA_long"] * 100

    # Scale: ±3% difference maps to ±1.0
    return max(min(diff_pct / 3.0, 1.0), -1.0)


def get_ema_signal(df: pd.DataFrame) -> float:
    """
    EMA crossover signal.
    """
    if df.empty or "EMA_short" not in df.columns:
        return 0.0

    latest = df.iloc[-1]
    if pd.isna(latest["EMA_short"]) or pd.isna(latest["EMA_long"]):
        return 0.0

    # Percentage difference between short and long EMA
    diff_pct = (latest["EMA_short"] - latest["EMA_long"]) / latest["EMA_long"] * 100

    # Scale: ±3% difference maps to ±1.0
    return max(min(diff_pct / 3.0, 1.0), -1.0)


def get_rsi_signal(df: pd.DataFrame) -> float:
    """
    RSI signal.
    Overbought (>70) = bearish, Oversold (<30) = bullish.
    """
    if df.empty or "RSI" not in df.columns:
        return 0.0

    rsi = df.iloc[-1]["RSI"]
    if pd.isna(rsi):
        return 0.0

    if rsi >= TA_CONFIG["rsi_overbought"]:
        # Overbought - bearish signal scaled by how far over 70
        return -((rsi - 70) / 30)
    elif rsi <= TA_CONFIG["rsi_oversold"]:
        # Oversold - bullish signal scaled by how far under 30
        return (30 - rsi) / 30
    else:
        # Neutral zone - slight bias based on position
        return (50 - rsi) / 50 * 0.3


def get_macd_signal(df: pd.DataFrame) -> float:
    """
    MACD signal based on histogram direction, crossover, and trend.
    Uses multiple timeframes of the histogram to avoid clipping to extremes.
    """
    if df.empty or "MACD_histogram" not in df.columns or len(df) < 5:
        return 0.0

    latest = df.iloc[-1]
    if pd.isna(latest["MACD_histogram"]) or pd.isna(latest["MACD"]) or pd.isna(latest["MACD_signal"]):
        return 0.0

    # 1. Crossover signal: MACD above/below signal line
    macd_val = latest["MACD"]
    signal_val = latest["MACD_signal"]
    crossover = 0.0
    if macd_val > signal_val:
        crossover = 0.5  # Bullish crossover
    else:
        crossover = -0.5  # Bearish crossover

    # 2. Histogram momentum: is the histogram growing or shrinking?
    hist_values = df["MACD_histogram"].dropna().tail(5)
    if len(hist_values) >= 3:
        recent_trend = hist_values.iloc[-1] - hist_values.iloc[-3]
        price = latest["Close"]
        if price > 0:
            # Normalize trend relative to price (avoids extreme values)
            momentum = (recent_trend / price) * 100
            momentum = max(min(momentum * 2, 0.5), -0.5)
        else:
            momentum = 0.0
    else:
        momentum = 0.0

    # Combine crossover and momentum
    signal = crossover * 0.7 + momentum * 0.3
    return max(min(signal, 1.0), -1.0)


def get_bollinger_signal(df: pd.DataFrame) -> float:
    """
    Bollinger Band signal.
    Price near upper band = overbought, near lower band = oversold.
    """
    if df.empty or "BB_upper" not in df.columns:
        return 0.0

    latest = df.iloc[-1]
    if pd.isna(latest["BB_upper"]) or pd.isna(latest["BB_lower"]):
        return 0.0

    price = latest["Close"]
    upper = latest["BB_upper"]
    lower = latest["BB_lower"]
    middle = latest["BB_middle"]

    if upper == lower:
        return 0.0

    # Position within bands: -1 at upper, +1 at lower (mean-reversion logic)
    position = (middle - price) / (upper - middle) if price >= middle else (middle - price) / (middle - lower)
    return max(min(position, 1.0), -1.0)


def get_pe_signal(info: dict) -> float:
    """
    P/E ratio signal.
    Low P/E relative to sector = bullish, very high P/E = bearish.
    """
    pe = info.get("trailingPE")
    if pe is None or pe <= 0:
        return 0.0

    # General heuristic for NASDAQ growth stocks
    if pe < 15:
        return 0.8  # Undervalued
    elif pe < 25:
        return 0.3  # Fair value
    elif pe < 40:
        return 0.0  # Growth premium
    elif pe < 60:
        return -0.3  # Expensive
    else:
        return -0.6  # Very expensive


def get_earnings_signal(info: dict) -> float:
    """
    Earnings growth signal.
    Positive growth = bullish, negative = bearish.
    """
    growth = info.get("earningsGrowth")
    if growth is None:
        return 0.0

    # Cap at reasonable bounds
    return max(min(growth * 2, 1.0), -1.0)


def compute_aggregate_signal(df: pd.DataFrame, info: dict) -> dict:
    """
    Compute the final aggregated signal from all indicators.
    
    Returns:
        dict with 'signal' (BUY/HOLD/SELL), 'score' (-1 to 1), 
        'confidence' (0-100%), and individual indicator scores
    """
    indicators = {
        "sma_crossover": get_sma_signal(df),
        "ema_crossover": get_ema_signal(df),
        "rsi": get_rsi_signal(df),
        "macd": get_macd_signal(df),
        "bollinger": get_bollinger_signal(df),
        "pe_ratio": get_pe_signal(info),
        "earnings_growth": get_earnings_signal(info),
    }

    # Weighted aggregate score
    score = sum(
        indicators[key] * SIGNAL_WEIGHTS[key]
        for key in indicators
    )

    # Determine signal
    if score >= SIGNAL_THRESHOLDS["strong_buy"]:
        signal = "STRONG BUY"
    elif score >= SIGNAL_THRESHOLDS["buy"]:
        signal = "BUY"
    elif score >= SIGNAL_THRESHOLDS["hold_lower"]:
        signal = "HOLD"
    elif score >= SIGNAL_THRESHOLDS["strong_sell"]:
        signal = "SELL"
    else:
        signal = "STRONG SELL"

    # Confidence is based on agreement between indicators
    signs = [1 if v > 0 else (-1 if v < 0 else 0) for v in indicators.values()]
    agreement = abs(sum(signs)) / len(signs)
    confidence = round(agreement * 100)

    return {
        "signal": signal,
        "score": round(score, 4),
        "confidence": confidence,
        "indicators": {k: round(v, 4) for k, v in indicators.items()},
    }
