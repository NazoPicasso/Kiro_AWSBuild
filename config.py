"""
Configuration for the Trading Insights Dashboard
"""

# Watchlist - NASDAQ stocks across different sectors
# NOTE: Start with fewer tickers to avoid Yahoo Finance rate limiting.
# You can add more once caching is warm.
WATCHLIST = {
    "Technology": ["NVDA", "AMD", "AAPL", "MSFT", "GOOGL", "META"],
    "Finance": ["JPM", "GS", "V", "MA"],
    "Energy": ["XOM", "CVX", "NEE"],
    "Defence": ["LMT", "RTX", "NOC", "GD"],
}

# Smaller subset for faster initial load (uncomment ALL_TICKERS override below)
QUICK_TICKERS = ["NVDA", "AMD", "AAPL", "MSFT", "JPM", "XOM", "LMT"]

# Flatten watchlist for easy iteration
ALL_TICKERS_FULL = [ticker for tickers in WATCHLIST.values() for ticker in tickers]

# Use the quick list for faster load; switch to ALL_TICKERS_FULL once cache is warm
ALL_TICKERS = QUICK_TICKERS

# Technical Analysis Parameters
TA_CONFIG = {
    "sma_short": 20,
    "sma_long": 50,
    "ema_short": 12,
    "ema_long": 26,
    "rsi_period": 14,
    "rsi_overbought": 70,
    "rsi_oversold": 30,
    "macd_fast": 12,
    "macd_slow": 26,
    "macd_signal": 9,
    "bollinger_period": 20,
    "bollinger_std": 2,
}

# Signal Weights (how much each indicator contributes to final score)
SIGNAL_WEIGHTS = {
    "sma_crossover": 0.15,
    "ema_crossover": 0.15,
    "rsi": 0.20,
    "macd": 0.20,
    "bollinger": 0.10,
    "pe_ratio": 0.10,
    "earnings_growth": 0.10,
}

# Signal Thresholds (tighter bands = more actionable signals)
SIGNAL_THRESHOLDS = {
    "strong_buy": 0.35,
    "buy": 0.15,
    "hold_upper": 0.15,
    "hold_lower": -0.15,
    "sell": -0.15,
    "strong_sell": -0.35,
}

# Backtesting
BACKTEST_PERIOD_DAYS = 365
BACKTEST_INITIAL_CAPITAL = 10000

# Server
HOST = "0.0.0.0"
PORT = 5000
DEBUG = True
