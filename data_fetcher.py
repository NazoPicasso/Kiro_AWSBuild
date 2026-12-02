"""
Data fetcher module - retrieves market data from Yahoo Finance using
yahooquery. Includes caching and rate limiting.
"""

import pandas as pd
import json
import os
import time
from datetime import datetime, timedelta
from yahooquery import Ticker

# Simple file-based cache
CACHE_DIR = os.path.join(os.path.dirname(__file__), ".cache")
CACHE_TTL_MINUTES = 15  # Cache price data for 15 minutes

# Rate limiting
REQUEST_DELAY = 2.0  # seconds between requests (Yahoo is aggressive with 429s)
_last_request_time = 0


def _rate_limit():
    """Enforce delay between API calls."""
    global _last_request_time
    now = time.time()
    elapsed = now - _last_request_time
    if elapsed < REQUEST_DELAY:
        time.sleep(REQUEST_DELAY - elapsed)
    _last_request_time = time.time()


def _get_cache_path(key: str) -> str:
    """Get file path for a cache entry."""
    os.makedirs(CACHE_DIR, exist_ok=True)
    safe_key = key.replace("/", "_").replace("\\", "_").replace(":", "_")
    return os.path.join(CACHE_DIR, f"{safe_key}.json")


def _read_cache(key: str, ttl_minutes: int = CACHE_TTL_MINUTES):
    """Read from cache if not expired. Returns None if miss."""
    path = _get_cache_path(key)
    if not os.path.exists(path):
        return None

    try:
        mtime = os.path.getmtime(path)
        age_minutes = (time.time() - mtime) / 60
        if age_minutes > ttl_minutes:
            return None

        with open(path, "r") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return None


def _write_cache(key: str, data):
    """Write data to cache."""
    path = _get_cache_path(key)
    try:
        with open(path, "w") as f:
            json.dump(data, f)
    except OSError:
        pass


def fetch_stock_data(ticker: str, period: str = "6mo", interval: str = "1d") -> pd.DataFrame:
    """
    Fetch historical OHLCV data for a given ticker using yahooquery.
    Uses caching to reduce API calls.
    """
    cache_key = f"hist_{ticker}_{period}_{interval}"
    cached = _read_cache(cache_key)

    if cached is not None:
        try:
            df = pd.DataFrame(cached["data"])
            df.index = pd.to_datetime(df["_index"])
            df = df.drop(columns=["_index"])
            # Ensure numeric types
            for col in ["Open", "High", "Low", "Close", "Volume"]:
                if col in df.columns:
                    df[col] = pd.to_numeric(df[col], errors="coerce")
            return df
        except Exception:
            pass

    _rate_limit()

    try:
        t = Ticker(ticker)
        df = t.history(period=period, interval=interval)

        # yahooquery returns a MultiIndex DataFrame with (symbol, date)
        if isinstance(df, pd.DataFrame) and not df.empty:
            # Reset the multi-index
            if isinstance(df.index, pd.MultiIndex):
                df = df.reset_index(level=0, drop=True)

            # Standardize column names to match expected format
            col_map = {}
            for col in df.columns:
                col_lower = col.lower()
                if col_lower == "open":
                    col_map[col] = "Open"
                elif col_lower == "high":
                    col_map[col] = "High"
                elif col_lower == "low":
                    col_map[col] = "Low"
                elif col_lower == "close":
                    col_map[col] = "Close"
                elif col_lower == "volume":
                    col_map[col] = "Volume"
                elif col_lower == "adjclose":
                    col_map[col] = "Adj Close"
            df = df.rename(columns=col_map)

            # Ensure index is DatetimeIndex
            if not isinstance(df.index, pd.DatetimeIndex):
                df.index = pd.to_datetime(df.index)

            # Cache the result
            cache_data = df.copy()
            cache_data["_index"] = cache_data.index.strftime("%Y-%m-%d")
            _write_cache(cache_key, {"data": cache_data.to_dict(orient="records")})

            return df
        else:
            print(f"  {ticker}: No data returned from yahooquery")
            return pd.DataFrame()

    except Exception as e:
        print(f"  Error fetching {ticker}: {e}")
        return pd.DataFrame()


def fetch_stock_info(ticker: str) -> dict:
    """
    Fetch fundamental data and company info for a ticker using yahooquery.
    """
    cache_key = f"info_{ticker}"
    cached = _read_cache(cache_key, ttl_minutes=60)

    if cached is not None:
        return cached

    _rate_limit()

    fallback = {
        "shortName": ticker,
        "sector": "Unknown",
        "industry": "Unknown",
        "currentPrice": 0,
        "previousClose": 0,
        "marketCap": 0,
        "trailingPE": None,
        "forwardPE": None,
        "earningsGrowth": None,
        "revenueGrowth": None,
        "fiftyTwoWeekHigh": 0,
        "fiftyTwoWeekLow": 0,
        "dividendYield": None,
        "beta": None,
        "volume": 0,
        "averageVolume": 0,
    }

    try:
        t = Ticker(ticker)

        # Get price data
        price_data = t.price.get(ticker, {})
        if isinstance(price_data, str):
            # Error string returned
            print(f"  {ticker} price error: {price_data}")
            price_data = {}

        # Get key stats
        stats = t.key_stats.get(ticker, {})
        if isinstance(stats, str):
            stats = {}

        # Get summary detail
        summary = t.summary_detail.get(ticker, {})
        if isinstance(summary, str):
            summary = {}

        # Get profile
        profile = t.asset_profile.get(ticker, {})
        if isinstance(profile, str):
            profile = {}

        # Get financial data
        fin_data = t.financial_data.get(ticker, {})
        if isinstance(fin_data, str):
            fin_data = {}

        result = {
            "shortName": price_data.get("shortName", price_data.get("longName", ticker)),
            "sector": profile.get("sector", "Unknown"),
            "industry": profile.get("industry", "Unknown"),
            "currentPrice": fin_data.get("currentPrice", price_data.get("regularMarketPrice", 0)),
            "previousClose": summary.get("previousClose", price_data.get("regularMarketPreviousClose", 0)),
            "marketCap": price_data.get("marketCap", 0),
            "trailingPE": summary.get("trailingPE", None),
            "forwardPE": stats.get("forwardPE", None),
            "earningsGrowth": fin_data.get("earningsGrowth", None),
            "revenueGrowth": fin_data.get("revenueGrowth", None),
            "fiftyTwoWeekHigh": summary.get("fiftyTwoWeekHigh", 0),
            "fiftyTwoWeekLow": summary.get("fiftyTwoWeekLow", 0),
            "dividendYield": summary.get("dividendYield", None),
            "beta": summary.get("beta", None),
            "volume": summary.get("volume", price_data.get("regularMarketVolume", 0)),
            "averageVolume": summary.get("averageVolume", 0),
        }

        # Only cache if we got meaningful data
        if result["currentPrice"] and result["currentPrice"] > 0:
            _write_cache(cache_key, result)
            return result
        else:
            # Try to at least get price from history
            hist = fetch_stock_data(ticker, period="5d")
            if not hist.empty:
                result["currentPrice"] = float(hist.iloc[-1]["Close"])
                if len(hist) > 1:
                    result["previousClose"] = float(hist.iloc[-2]["Close"])
                _write_cache(cache_key, result)
            return result

    except Exception as e:
        print(f"  Error fetching info for {ticker}: {e}")
        return fallback


def fetch_multiple_stocks(tickers: list, period: str = "6mo") -> dict:
    """Fetch data for multiple tickers using batch request."""
    # Check cache first
    results = {}
    uncached = []
    for ticker in tickers:
        cache_key = f"hist_{ticker}_{period}_1d"
        cached = _read_cache(cache_key)
        if cached is not None:
            try:
                df = pd.DataFrame(cached["data"])
                df.index = pd.to_datetime(df["_index"])
                df = df.drop(columns=["_index"])
                for col in ["Open", "High", "Low", "Close", "Volume"]:
                    if col in df.columns:
                        df[col] = pd.to_numeric(df[col], errors="coerce")
                results[ticker] = df
            except Exception:
                uncached.append(ticker)
        else:
            uncached.append(ticker)

    # Batch fetch uncached tickers
    if uncached:
        _rate_limit()
        try:
            t = Ticker(uncached)
            all_hist = t.history(period=period, interval="1d")

            if isinstance(all_hist, pd.DataFrame) and not all_hist.empty:
                # Data comes with MultiIndex (symbol, date)
                for ticker in uncached:
                    try:
                        if ticker in all_hist.index.get_level_values(0):
                            df = all_hist.loc[ticker].copy()

                            # Standardize column names
                            col_map = {}
                            for col in df.columns:
                                col_lower = col.lower()
                                if col_lower == "open":
                                    col_map[col] = "Open"
                                elif col_lower == "high":
                                    col_map[col] = "High"
                                elif col_lower == "low":
                                    col_map[col] = "Low"
                                elif col_lower == "close":
                                    col_map[col] = "Close"
                                elif col_lower == "volume":
                                    col_map[col] = "Volume"
                                elif col_lower == "adjclose":
                                    col_map[col] = "Adj Close"
                            df = df.rename(columns=col_map)

                            if not isinstance(df.index, pd.DatetimeIndex):
                                df.index = pd.to_datetime(df.index)

                            # Cache it
                            cache_key = f"hist_{ticker}_{period}_1d"
                            cache_data = df.copy()
                            cache_data["_index"] = cache_data.index.strftime("%Y-%m-%d")
                            _write_cache(cache_key, {"data": cache_data.to_dict(orient="records")})

                            results[ticker] = df
                    except Exception as e:
                        print(f"  Error extracting {ticker} from batch: {e}")
                        results[ticker] = pd.DataFrame()
            else:
                for ticker in uncached:
                    results[ticker] = pd.DataFrame()
        except Exception as e:
            print(f"  Batch fetch error: {e}")
            # Fall back to individual fetches
            for ticker in uncached:
                results[ticker] = fetch_stock_data(ticker, period=period)

    return results


def fetch_multiple_stock_info(tickers: list) -> dict:
    """Fetch info for multiple tickers using batch request."""
    results = {}
    uncached = []

    for ticker in tickers:
        cache_key = f"info_{ticker}"
        cached = _read_cache(cache_key, ttl_minutes=60)
        if cached is not None:
            results[ticker] = cached
        else:
            uncached.append(ticker)

    if uncached:
        _rate_limit()
        try:
            t = Ticker(uncached)
            price_data = t.price
            stats = t.key_stats
            summary = t.summary_detail
            profiles = t.asset_profile
            fin_data = t.financial_data

            for ticker in uncached:
                try:
                    p = price_data.get(ticker, {}) if isinstance(price_data, dict) else {}
                    s = stats.get(ticker, {}) if isinstance(stats, dict) else {}
                    sm = summary.get(ticker, {}) if isinstance(summary, dict) else {}
                    pr = profiles.get(ticker, {}) if isinstance(profiles, dict) else {}
                    fd = fin_data.get(ticker, {}) if isinstance(fin_data, dict) else {}

                    if isinstance(p, str):
                        p = {}
                    if isinstance(s, str):
                        s = {}
                    if isinstance(sm, str):
                        sm = {}
                    if isinstance(pr, str):
                        pr = {}
                    if isinstance(fd, str):
                        fd = {}

                    result = {
                        "shortName": p.get("shortName", p.get("longName", ticker)),
                        "sector": pr.get("sector", "Unknown"),
                        "industry": pr.get("industry", "Unknown"),
                        "currentPrice": fd.get("currentPrice", p.get("regularMarketPrice", 0)),
                        "previousClose": sm.get("previousClose", p.get("regularMarketPreviousClose", 0)),
                        "marketCap": p.get("marketCap", 0),
                        "trailingPE": sm.get("trailingPE", None),
                        "forwardPE": s.get("forwardPE", None),
                        "earningsGrowth": fd.get("earningsGrowth", None),
                        "revenueGrowth": fd.get("revenueGrowth", None),
                        "fiftyTwoWeekHigh": sm.get("fiftyTwoWeekHigh", 0),
                        "fiftyTwoWeekLow": sm.get("fiftyTwoWeekLow", 0),
                        "dividendYield": sm.get("dividendYield", None),
                        "beta": sm.get("beta", None),
                        "volume": sm.get("volume", p.get("regularMarketVolume", 0)),
                        "averageVolume": sm.get("averageVolume", 0),
                    }

                    cache_key = f"info_{ticker}"
                    _write_cache(cache_key, result)
                    results[ticker] = result
                except Exception as e:
                    print(f"  Error extracting info for {ticker}: {e}")
                    results[ticker] = {"shortName": ticker, "sector": "Unknown",
                                       "industry": "Unknown", "currentPrice": 0,
                                       "previousClose": 0, "marketCap": 0,
                                       "trailingPE": None, "forwardPE": None,
                                       "earningsGrowth": None, "revenueGrowth": None,
                                       "fiftyTwoWeekHigh": 0, "fiftyTwoWeekLow": 0,
                                       "dividendYield": None, "beta": None,
                                       "volume": 0, "averageVolume": 0}
        except Exception as e:
            print(f"  Batch info fetch error: {e}")
            for ticker in uncached:
                results[ticker] = fetch_stock_info(ticker)

    return results
