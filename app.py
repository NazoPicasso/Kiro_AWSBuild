"""
Flask Application - Trading Insights Dashboard API
"""

from flask import Flask, jsonify, render_template, request
from flask_cors import CORS
import traceback

from config import WATCHLIST, ALL_TICKERS
from data_fetcher import (
    fetch_stock_data, fetch_stock_info,
    fetch_multiple_stocks, fetch_multiple_stock_info
)
from analysis import compute_technical_indicators, compute_aggregate_signal
from backtester import backtest_strategy

app = Flask(__name__, static_folder="static", template_folder="templates")
CORS(app)


@app.route("/")
def index():
    """Serve the main dashboard."""
    return render_template("index.html")


@app.route("/api/watchlist")
def get_watchlist():
    """Get the configured watchlist grouped by sector."""
    return jsonify(WATCHLIST)


@app.route("/api/analysis/<ticker>")
def get_analysis(ticker):
    """
    Get full analysis for a single ticker.
    Returns signal, indicators, price data, and stock info.
    """
    try:
        ticker = ticker.upper()

        # Fetch data
        df = fetch_stock_data(ticker, period="6mo")
        if df.empty:
            return jsonify({"error": f"No data found for {ticker}"}), 404

        info = fetch_stock_info(ticker)

        # Compute indicators
        df = compute_technical_indicators(df)

        # Get signal
        signal_result = compute_aggregate_signal(df, info)

        # Prepare price data for charting (last 90 days)
        price_data = []
        chart_df = df.tail(90)
        for idx, row in chart_df.iterrows():
            entry = {
                "date": idx.strftime("%Y-%m-%d"),
                "open": round(row["Open"], 2),
                "high": round(row["High"], 2),
                "low": round(row["Low"], 2),
                "close": round(row["Close"], 2),
                "volume": int(row["Volume"]),
            }
            # Add indicators if available
            for col in ["SMA_short", "SMA_long", "EMA_short", "EMA_long",
                        "RSI", "MACD", "MACD_signal", "BB_upper", "BB_middle", "BB_lower"]:
                if col in row and not pd.isna(row[col]):
                    entry[col] = round(row[col], 2)
            price_data.append(entry)

        return jsonify({
            "ticker": ticker,
            "info": info,
            "signal": signal_result,
            "price_data": price_data,
        })

    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route("/api/signals")
def get_all_signals():
    """
    Get signals for all watchlist stocks using batch fetching.
    Returns a summary view for the dashboard.
    """
    try:
        print(f"Fetching signals for {len(ALL_TICKERS)} tickers...")

        # Batch fetch all data at once (much fewer API calls)
        print("  Batch fetching price history...")
        all_history = fetch_multiple_stocks(ALL_TICKERS, period="6mo")

        print("  Batch fetching stock info...")
        all_info = fetch_multiple_stock_info(ALL_TICKERS)

        results = []
        for ticker in ALL_TICKERS:
            try:
                df = all_history.get(ticker, pd.DataFrame())
                if df.empty:
                    print(f"  {ticker}: No price data, skipping")
                    continue

                info = all_info.get(ticker, {})
                df = compute_technical_indicators(df)
                signal_result = compute_aggregate_signal(df, info)

                current_price = df.iloc[-1]["Close"]
                prev_close = df.iloc[-2]["Close"] if len(df) > 1 else current_price
                change_pct = ((current_price - prev_close) / prev_close) * 100

                results.append({
                    "ticker": ticker,
                    "name": info.get("shortName", ticker),
                    "sector": info.get("sector", "Unknown"),
                    "price": round(float(current_price), 2),
                    "change_pct": round(float(change_pct), 2),
                    "signal": signal_result["signal"],
                    "score": signal_result["score"],
                    "confidence": signal_result["confidence"],
                })
                print(f"  {ticker}: {signal_result['signal']} (score: {signal_result['score']})")
            except Exception as e:
                print(f"  Error processing {ticker}: {e}")
                continue

        # Sort by absolute score (strongest signals first)
        results.sort(key=lambda x: abs(x["score"]), reverse=True)
        print(f"\nReturning {len(results)} signals")
        return jsonify(results)

    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route("/api/backtest/<ticker>")
def get_backtest(ticker):
    """Run backtest for a ticker."""
    try:
        ticker = ticker.upper()
        period = request.args.get("period", "1y")
        result = backtest_strategy(ticker, period=period)
        return jsonify(result)
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


# Need to import pandas for the analysis endpoint
import pandas as pd


if __name__ == "__main__":
    from config import HOST, PORT, DEBUG
    print(f"\n{'='*50}")
    print(f"  Trading Insights Dashboard")
    print(f"  Running at http://localhost:{PORT}")
    print(f"{'='*50}\n")
    app.run(host=HOST, port=PORT, debug=DEBUG)
