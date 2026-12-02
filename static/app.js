/**
 * Trading Insights Dashboard - Frontend Application
 */

let allSignals = [];
let currentTicker = null;

// ===== Initialize =====
document.addEventListener('DOMContentLoaded', () => {
    loadSignals();
    setupFilters();
});

// ===== Load All Signals =====
async function loadSignals() {
    const grid = document.getElementById('cards-grid');
    grid.innerHTML = '<div class="loading">Loading signals...</div>';

    try {
        const response = await fetch('/api/signals');
        if (!response.ok) throw new Error('Failed to fetch signals');

        allSignals = await response.json();
        renderCards(allSignals);
        updateTimestamp();
    } catch (error) {
        grid.innerHTML = `<div class="loading" style="color: var(--accent-red);">
            Error loading signals: ${error.message}. Is the server running?
        </div>`;
    }
}

// ===== Render Signal Cards =====
function renderCards(signals) {
    const grid = document.getElementById('cards-grid');

    if (signals.length === 0) {
        grid.innerHTML = '<div class="loading">No signals match the current filter.</div>';
        return;
    }

    grid.innerHTML = signals.map(stock => {
        const signalClass = getSignalClass(stock.signal);
        const changeClass = stock.change_pct >= 0 ? 'positive' : 'negative';
        const changeSign = stock.change_pct >= 0 ? '+' : '';
        const scoreWidth = ((stock.score + 1) / 2) * 100; // Normalize -1..1 to 0..100
        const scoreColor = stock.score > 0 ? 'var(--accent-green)' :
                          stock.score < 0 ? 'var(--accent-red)' : 'var(--accent-yellow)';

        return `
            <div class="signal-card ${signalClass}" onclick="showDetail('${stock.ticker}')">
                <div class="card-header">
                    <div>
                        <div class="card-ticker">${stock.ticker}</div>
                        <div class="card-name">${stock.name}</div>
                    </div>
                    <span class="card-sector">${stock.sector}</span>
                </div>
                <div class="card-price-row">
                    <span class="card-price">$${stock.price.toFixed(2)}</span>
                    <span class="card-change ${changeClass}">${changeSign}${stock.change_pct.toFixed(2)}%</span>
                </div>
                <div class="card-signal-row">
                    <span class="signal-badge ${signalClass}">${stock.signal}</span>
                    <span class="card-confidence">${stock.confidence}% confidence</span>
                </div>
                <div class="card-score-bar">
                    <div class="card-score-fill" style="width: ${scoreWidth}%; background: ${scoreColor};"></div>
                </div>
            </div>
        `;
    }).join('');
}

// ===== Show Detail Panel =====
async function showDetail(ticker) {
    currentTicker = ticker;

    document.getElementById('signal-summary').style.display = 'none';
    document.getElementById('detail-panel').style.display = 'block';
    document.getElementById('detail-title').textContent = `${ticker} Analysis`;
    document.getElementById('backtest-results').style.display = 'none';

    // Show loading state
    document.getElementById('signal-detail').innerHTML = '<div class="loading">Loading analysis...</div>';
    document.getElementById('price-chart').innerHTML = '';
    document.getElementById('indicators-grid').innerHTML = '';
    document.getElementById('stock-info-panel').innerHTML = '';

    try {
        const response = await fetch(`/api/analysis/${ticker}`);
        if (!response.ok) throw new Error('Failed to fetch analysis');

        const data = await response.json();
        renderSignalDetail(data);
        renderChart(data);
        renderIndicators(data.signal.indicators);
        renderStockInfo(data.info);
    } catch (error) {
        document.getElementById('signal-detail').innerHTML = `
            <div style="color: var(--accent-red);">Error: ${error.message}</div>
        `;
    }
}

// ===== Render Signal Detail =====
function renderSignalDetail(data) {
    const signal = data.signal;
    const signalClass = getSignalClass(signal.signal);
    const signalColor = signal.score > 0 ? 'var(--accent-green)' :
                       signal.score < 0 ? 'var(--accent-red)' : 'var(--accent-yellow)';

    document.getElementById('signal-detail').innerHTML = `
        <div class="big-signal" style="color: ${signalColor};">${signal.signal}</div>
        <div class="score-info">
            <div class="score-label">Aggregate Score</div>
            <div class="score-value" style="color: ${signalColor};">${signal.score > 0 ? '+' : ''}${signal.score.toFixed(4)}</div>
        </div>
        <div class="score-info">
            <div class="score-label">Confidence</div>
            <div class="score-value">${signal.confidence}%</div>
        </div>
        <div class="score-info">
            <div class="score-label">Current Price</div>
            <div class="score-value">$${data.info.currentPrice?.toFixed(2) || 'N/A'}</div>
        </div>
    `;
}

// ===== Render Price Chart =====
function renderChart(data) {
    const priceData = data.price_data;
    if (!priceData || priceData.length === 0) return;

    const dates = priceData.map(d => d.date);
    const closes = priceData.map(d => d.close);
    const smaShort = priceData.map(d => d.SMA_short || null);
    const smaLong = priceData.map(d => d.SMA_long || null);
    const bbUpper = priceData.map(d => d.BB_upper || null);
    const bbLower = priceData.map(d => d.BB_lower || null);

    const traces = [
        {
            x: dates, y: closes,
            type: 'scatter', mode: 'lines',
            name: 'Price',
            line: { color: '#4a9eff', width: 2 }
        },
        {
            x: dates, y: smaShort,
            type: 'scatter', mode: 'lines',
            name: 'SMA 20',
            line: { color: '#00d97e', width: 1, dash: 'dot' }
        },
        {
            x: dates, y: smaLong,
            type: 'scatter', mode: 'lines',
            name: 'SMA 50',
            line: { color: '#ff4d6a', width: 1, dash: 'dot' }
        },
        {
            x: dates, y: bbUpper,
            type: 'scatter', mode: 'lines',
            name: 'BB Upper',
            line: { color: 'rgba(168, 85, 247, 0.4)', width: 1 }
        },
        {
            x: dates, y: bbLower,
            type: 'scatter', mode: 'lines',
            name: 'BB Lower',
            line: { color: 'rgba(168, 85, 247, 0.4)', width: 1 },
            fill: 'tonexty',
            fillcolor: 'rgba(168, 85, 247, 0.05)'
        }
    ];

    const layout = {
        title: { text: `${data.ticker} Price & Indicators`, font: { color: '#e8eaed', size: 14 } },
        paper_bgcolor: 'transparent',
        plot_bgcolor: 'transparent',
        font: { color: '#9aa0b4' },
        xaxis: {
            gridcolor: '#2d3250',
            tickcolor: '#2d3250'
        },
        yaxis: {
            gridcolor: '#2d3250',
            tickcolor: '#2d3250',
            title: 'Price ($)'
        },
        legend: { orientation: 'h', y: -0.2 },
        margin: { t: 40, b: 60, l: 60, r: 20 },
        height: 400
    };

    Plotly.newPlot('price-chart', traces, layout, { responsive: true });
}

// ===== Render Indicators =====
function renderIndicators(indicators) {
    const names = {
        sma_crossover: 'SMA Crossover',
        ema_crossover: 'EMA Crossover',
        rsi: 'RSI',
        macd: 'MACD',
        bollinger: 'Bollinger Bands',
        pe_ratio: 'P/E Ratio',
        earnings_growth: 'Earnings Growth'
    };

    const grid = document.getElementById('indicators-grid');
    grid.innerHTML = Object.entries(indicators).map(([key, value]) => {
        const valueClass = value > 0.1 ? 'positive' : value < -0.1 ? 'negative' : 'neutral';
        const barWidth = Math.abs(value) * 100;
        const barColor = value > 0 ? 'var(--accent-green)' : value < 0 ? 'var(--accent-red)' : 'var(--accent-yellow)';
        const barLeft = value >= 0 ? '50%' : `${50 - barWidth / 2}%`;

        return `
            <div class="indicator-card">
                <div class="indicator-name">${names[key] || key}</div>
                <div class="indicator-value ${valueClass}">${value > 0 ? '+' : ''}${value.toFixed(4)}</div>
                <div class="indicator-bar">
                    <div class="indicator-bar-fill" style="left: ${value >= 0 ? '50%' : (50 - Math.abs(value) * 50) + '%'}; width: ${Math.abs(value) * 50}%; background: ${barColor};"></div>
                </div>
            </div>
        `;
    }).join('');
}

// ===== Render Stock Info =====
function renderStockInfo(info) {
    const formatMarketCap = (cap) => {
        if (!cap) return 'N/A';
        if (cap >= 1e12) return `$${(cap / 1e12).toFixed(2)}T`;
        if (cap >= 1e9) return `$${(cap / 1e9).toFixed(2)}B`;
        if (cap >= 1e6) return `$${(cap / 1e6).toFixed(2)}M`;
        return `$${cap.toLocaleString()}`;
    };

    const panel = document.getElementById('stock-info-panel');
    panel.innerHTML = `
        <h3>Fundamentals — ${info.shortName}</h3>
        <div class="info-grid">
            <div class="info-item">
                <span class="info-label">Sector</span>
                <span class="info-value">${info.sector || 'N/A'}</span>
            </div>
            <div class="info-item">
                <span class="info-label">Industry</span>
                <span class="info-value">${info.industry || 'N/A'}</span>
            </div>
            <div class="info-item">
                <span class="info-label">Market Cap</span>
                <span class="info-value">${formatMarketCap(info.marketCap)}</span>
            </div>
            <div class="info-item">
                <span class="info-label">P/E (Trailing)</span>
                <span class="info-value">${info.trailingPE?.toFixed(2) || 'N/A'}</span>
            </div>
            <div class="info-item">
                <span class="info-label">P/E (Forward)</span>
                <span class="info-value">${info.forwardPE?.toFixed(2) || 'N/A'}</span>
            </div>
            <div class="info-item">
                <span class="info-label">Earnings Growth</span>
                <span class="info-value">${info.earningsGrowth ? (info.earningsGrowth * 100).toFixed(1) + '%' : 'N/A'}</span>
            </div>
            <div class="info-item">
                <span class="info-label">Revenue Growth</span>
                <span class="info-value">${info.revenueGrowth ? (info.revenueGrowth * 100).toFixed(1) + '%' : 'N/A'}</span>
            </div>
            <div class="info-item">
                <span class="info-label">52W High</span>
                <span class="info-value">$${info.fiftyTwoWeekHigh?.toFixed(2) || 'N/A'}</span>
            </div>
            <div class="info-item">
                <span class="info-label">52W Low</span>
                <span class="info-value">$${info.fiftyTwoWeekLow?.toFixed(2) || 'N/A'}</span>
            </div>
            <div class="info-item">
                <span class="info-label">Beta</span>
                <span class="info-value">${info.beta?.toFixed(2) || 'N/A'}</span>
            </div>
            <div class="info-item">
                <span class="info-label">Dividend Yield</span>
                <span class="info-value">${info.dividendYield ? (info.dividendYield * 100).toFixed(2) + '%' : 'N/A'}</span>
            </div>
            <div class="info-item">
                <span class="info-label">Avg Volume</span>
                <span class="info-value">${info.averageVolume?.toLocaleString() || 'N/A'}</span>
            </div>
        </div>
    `;
}

// ===== Run Backtest =====
async function runBacktest() {
    if (!currentTicker) return;

    const resultsDiv = document.getElementById('backtest-results');
    resultsDiv.style.display = 'block';
    resultsDiv.innerHTML = '<div class="loading">Running backtest...</div>';

    try {
        const response = await fetch(`/api/backtest/${currentTicker}?period=1y`);
        if (!response.ok) throw new Error('Backtest failed');

        const data = await response.json();
        if (data.error) throw new Error(data.error);

        renderBacktestResults(data);
    } catch (error) {
        resultsDiv.innerHTML = `<div style="color: var(--accent-red); padding: 20px;">Error: ${error.message}</div>`;
    }
}

// ===== Render Backtest Results =====
function renderBacktestResults(data) {
    const resultsDiv = document.getElementById('backtest-results');
    const returnClass = data.total_return_pct >= 0 ? 'positive' : 'negative';
    const outperfClass = data.outperformance_pct >= 0 ? 'positive' : 'negative';

    resultsDiv.innerHTML = `
        <h3>🧪 Backtest Results — ${data.ticker} (${data.period})</h3>
        <div class="backtest-metrics">
            <div class="metric-card">
                <div class="metric-label">Strategy Return</div>
                <div class="metric-value ${returnClass}">${data.total_return_pct >= 0 ? '+' : ''}${data.total_return_pct}%</div>
            </div>
            <div class="metric-card">
                <div class="metric-label">Buy & Hold Return</div>
                <div class="metric-value">${data.buy_hold_return_pct >= 0 ? '+' : ''}${data.buy_hold_return_pct}%</div>
            </div>
            <div class="metric-card">
                <div class="metric-label">Outperformance</div>
                <div class="metric-value ${outperfClass}">${data.outperformance_pct >= 0 ? '+' : ''}${data.outperformance_pct}%</div>
            </div>
            <div class="metric-card">
                <div class="metric-label">Total Trades</div>
                <div class="metric-value">${data.total_trades}</div>
            </div>
            <div class="metric-card">
                <div class="metric-label">Win Rate</div>
                <div class="metric-value">${data.win_rate_pct}%</div>
            </div>
            <div class="metric-card">
                <div class="metric-label">Max Drawdown</div>
                <div class="metric-value negative">-${data.max_drawdown_pct}%</div>
            </div>
            <div class="metric-card">
                <div class="metric-label">Initial Capital</div>
                <div class="metric-value">$${data.initial_capital.toLocaleString()}</div>
            </div>
            <div class="metric-card">
                <div class="metric-label">Final Value</div>
                <div class="metric-value ${returnClass}">$${data.final_value.toLocaleString()}</div>
            </div>
        </div>
        <div class="backtest-chart" id="backtest-chart"></div>
    `;

    // Render portfolio value chart
    if (data.portfolio_values && data.portfolio_values.length > 0) {
        const dates = data.portfolio_values.map(p => p.date);
        const values = data.portfolio_values.map(p => p.value);

        const trace = {
            x: dates, y: values,
            type: 'scatter', mode: 'lines',
            name: 'Portfolio Value',
            line: { color: '#4a9eff', width: 2 },
            fill: 'tozeroy',
            fillcolor: 'rgba(74, 158, 255, 0.1)'
        };

        const layout = {
            title: { text: 'Portfolio Value Over Time', font: { color: '#e8eaed', size: 13 } },
            paper_bgcolor: 'transparent',
            plot_bgcolor: 'transparent',
            font: { color: '#9aa0b4' },
            xaxis: { gridcolor: '#2d3250' },
            yaxis: { gridcolor: '#2d3250', title: 'Value ($)' },
            margin: { t: 40, b: 40, l: 60, r: 20 },
            height: 300,
            shapes: [{
                type: 'line',
                x0: dates[0], x1: dates[dates.length - 1],
                y0: data.initial_capital, y1: data.initial_capital,
                line: { color: 'rgba(255, 186, 51, 0.5)', width: 1, dash: 'dash' }
            }]
        };

        Plotly.newPlot('backtest-chart', [trace], layout, { responsive: true });
    }
}

// ===== Close Detail =====
function closeDetail() {
    document.getElementById('detail-panel').style.display = 'none';
    document.getElementById('signal-summary').style.display = 'block';
    currentTicker = null;
}

// ===== Filter Setup =====
function setupFilters() {
    document.querySelectorAll('.filter-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            document.querySelectorAll('.filter-btn').forEach(b => b.classList.remove('active'));
            btn.classList.add('active');

            const filter = btn.dataset.filter;
            if (filter === 'all') {
                renderCards(allSignals);
            } else {
                const filtered = allSignals.filter(s => s.signal.includes(filter));
                renderCards(filtered);
            }
        });
    });
}

// ===== Helpers =====
function getSignalClass(signal) {
    if (signal.includes('BUY')) return 'buy';
    if (signal.includes('SELL')) return 'sell';
    return 'hold';
}

function updateTimestamp() {
    const now = new Date();
    document.getElementById('last-updated').textContent =
        `Updated: ${now.toLocaleTimeString()}`;
}
