# Trading Insights Dashboard

A personal, supervised trading signal dashboard that analyzes NASDAQ stocks using technical and fundamental indicators to generate BUY/HOLD/SELL recommendations.

## Features

- **Multi-indicator analysis**: SMA, EMA, RSI, MACD, Bollinger Bands + P/E and earnings growth
- **Aggregated signals**: Weighted score from all indicators → clear BUY/HOLD/SELL recommendation
- **Confidence scoring**: Shows how much indicators agree with each other
- **Interactive charts**: Price charts with overlaid technical indicators (Plotly)
- **Backtesting**: Validate signals against historical data with portfolio simulation
- **Supervised workflow**: Review all signals before making your own trades
- **Sector diversity**: Tech, Finance, Energy, and Defence stocks pre-configured

## Watchlist

| Sector | Tickers |
|--------|---------|
| Technology | NVDA, AMD, AAPL, MSFT, GOOGL, META |
| Finance | JPM, GS, V, MA |
| Energy | XOM, CVX, NEE |
| Defence | LMT, RTX, NOC, GD |

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Run the dashboard
python app.py
```

Then open **http://localhost:5000** in your browser.

## How It Works

### Signal Generation

Each stock is scored on a scale of -1 (strong sell) to +1 (strong buy) using:

| Indicator | Weight | Logic |
|-----------|--------|-------|
| SMA Crossover (20/50) | 15% | Short above long = bullish |
| EMA Crossover (12/26) | 15% | Short above long = bullish |
| RSI (14-period) | 20% | <30 oversold = buy, >70 overbought = sell |
| MACD | 20% | Histogram direction and crossover |
| Bollinger Bands | 10% | Price near lower band = buy signal |
| P/E Ratio | 10% | Low P/E = undervalued |
| Earnings Growth | 10% | Positive growth = bullish |

### Signal Thresholds

- **STRONG BUY**: score >= 0.35
- **BUY**: score >= 0.15
- **HOLD**: -0.15 < score < 0.15
- **SELL**: score <= -0.15
- **STRONG SELL**: score <= -0.35

### Backtesting

The backtester simulates trading over the past year:
- Buys when signal is BUY/STRONG BUY (no existing position)
- Sells when signal is SELL/STRONG SELL (has position)
- Compares performance vs. simple buy-and-hold
- Reports win rate, max drawdown, and total return

## Project Structure

```
├── app.py              # Flask server & API routes
├── config.py           # Watchlist, indicator params, thresholds
├── data_fetcher.py     # Yahoo Finance data retrieval
├── analysis.py         # Technical & fundamental analysis engine
├── backtester.py       # Historical backtesting simulation
├── requirements.txt    # Python dependencies
├── templates/
│   └── index.html      # Dashboard HTML
└── static/
    ├── style.css       # Dark theme styling
    └── app.js          # Frontend logic & charting
```

## Customization

Edit `config.py` to:
- Add/remove tickers from the watchlist
- Adjust indicator parameters (SMA periods, RSI thresholds, etc.)
- Change signal weights to favor certain indicators
- Modify signal thresholds

## Disclaimer

⚠️ This tool is for **educational and personal research purposes only**. It is not financial advice. Always do your own research and consider consulting a financial advisor before making any investment decisions.
