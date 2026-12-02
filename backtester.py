"""
Backtesting Engine

Validates trading signals against historical data to show
how the strategy would have performed.
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta

from data_fetcher import fetch_stock_data
from analysis import compute_technical_indicators, compute_aggregate_signal
from config import BACKTEST_INITIAL_CAPITAL, TA_CONFIG


def backtest_strategy(ticker: str, period: str = "1y", initial_capital: float = None) -> dict:
    """
    Backtest the signal strategy against historical data.
    
    Simulates trades based on signals generated at each point in time,
    using only data available up to that point (no lookahead bias).
    
    Args:
        ticker: Stock symbol
        period: Historical period to test against
        initial_capital: Starting capital (defaults to config value)
    
    Returns:
        dict with performance metrics and trade history
    """
    if initial_capital is None:
        initial_capital = BACKTEST_INITIAL_CAPITAL

    # Fetch extended data for indicator warmup
    df = fetch_stock_data(ticker, period="2y", interval="1d")
    if df.empty or len(df) < TA_CONFIG["sma_long"] + 50:
        return {"error": "Insufficient data for backtesting"}

    # Determine backtest window
    if period == "6mo":
        start_idx = max(len(df) - 126, TA_CONFIG["sma_long"])
    elif period == "1y":
        start_idx = max(len(df) - 252, TA_CONFIG["sma_long"])
    else:
        start_idx = TA_CONFIG["sma_long"]

    # State
    capital = initial_capital
    shares = 0
    position = None  # 'long' or None
    trades = []
    portfolio_values = []
    signals_history = []

    # Empty info for backtesting (fundamental data doesn't change day-to-day)
    info_stub = {"trailingPE": None, "earningsGrowth": None}

    for i in range(start_idx, len(df)):
        # Use only data available up to this point
        window = df.iloc[:i + 1].copy()
        window = compute_technical_indicators(window)

        current_price = window.iloc[-1]["Close"]
        current_date = window.index[-1]

        # Get signal
        signal_result = compute_aggregate_signal(window, info_stub)
        signal = signal_result["signal"]
        score = signal_result["score"]

        signals_history.append({
            "date": current_date.strftime("%Y-%m-%d"),
            "price": round(current_price, 2),
            "signal": signal,
            "score": round(score, 4),
        })

        # Execute trades based on signals
        if signal in ("BUY", "STRONG BUY") and position is None:
            # Buy
            shares = int(capital / current_price)
            if shares > 0:
                cost = shares * current_price
                capital -= cost
                position = "long"
                trades.append({
                    "date": current_date.strftime("%Y-%m-%d"),
                    "action": "BUY",
                    "price": round(current_price, 2),
                    "shares": shares,
                    "value": round(cost, 2),
                })

        elif signal in ("SELL", "STRONG SELL") and position == "long":
            # Sell
            revenue = shares * current_price
            capital += revenue
            trades.append({
                "date": current_date.strftime("%Y-%m-%d"),
                "action": "SELL",
                "price": round(current_price, 2),
                "shares": shares,
                "value": round(revenue, 2),
            })
            shares = 0
            position = None

        # Track portfolio value
        portfolio_value = capital + (shares * current_price)
        portfolio_values.append({
            "date": current_date.strftime("%Y-%m-%d"),
            "value": round(portfolio_value, 2),
        })

    # Final metrics
    final_value = capital + (shares * df.iloc[-1]["Close"] if shares > 0 else 0)
    total_return = ((final_value - initial_capital) / initial_capital) * 100

    # Buy & hold comparison
    buy_hold_shares = int(initial_capital / df.iloc[start_idx]["Close"])
    buy_hold_value = buy_hold_shares * df.iloc[-1]["Close"]
    buy_hold_return = ((buy_hold_value - initial_capital) / initial_capital) * 100

    # Win rate
    completed_trades = []
    for i in range(0, len(trades) - 1, 2):
        if i + 1 < len(trades):
            buy_trade = trades[i]
            sell_trade = trades[i + 1]
            profit = sell_trade["value"] - buy_trade["value"]
            completed_trades.append(profit)

    wins = sum(1 for p in completed_trades if p > 0)
    win_rate = (wins / len(completed_trades) * 100) if completed_trades else 0

    # Max drawdown
    peak = initial_capital
    max_drawdown = 0
    for pv in portfolio_values:
        if pv["value"] > peak:
            peak = pv["value"]
        drawdown = (peak - pv["value"]) / peak * 100
        if drawdown > max_drawdown:
            max_drawdown = drawdown

    return {
        "ticker": ticker,
        "period": period,
        "initial_capital": initial_capital,
        "final_value": round(final_value, 2),
        "total_return_pct": round(total_return, 2),
        "buy_hold_return_pct": round(buy_hold_return, 2),
        "outperformance_pct": round(total_return - buy_hold_return, 2),
        "total_trades": len(trades),
        "win_rate_pct": round(win_rate, 1),
        "max_drawdown_pct": round(max_drawdown, 2),
        "trades": trades,
        "portfolio_values": portfolio_values,
        "signals_history": signals_history[-30:],  # Last 30 signals for display
    }
