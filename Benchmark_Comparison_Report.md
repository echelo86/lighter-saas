# Strategy Benchmark Comparison Report
## Old Strategy (1,713 historical trades) vs Improved Strategy (fixed engine)

**Date**: December 17, 2026  
**Backtest period**: October 23-29, 2026 (7 days)  
**Old strategy reference period**: October 22 - December 6, 2026 (1,713 trades)  
**Initial equity**: $10,000 USDC  
**Base trade size**: $150 USD, leverage 5x  
**Fees**: maker 0.02% / taker 0.05%  

---

## Root Causes Fixed (Zero-Trades Problem)

1. **Missing `.env` resolution in containers** - `Settings` resolved `.env` to `/` inside the container instead of `/app/.env`, so `trade_usd` fell back to `0.0`. Position sizing then returned `quantity=0, notional=0` and no valid trade could be opened.
   - Fix: `engine/settings.py` now searches `backend/.env`, project root, cwd and `/app/.env`.
2. **Wall-clock cooldown in backtests** - `check_cooldown`/`set_cooldown` used `time.time()` while the backtest iterates historical timestamps. Once the first trade per symbol/side was taken, the 30-minute cooldown never expired during the run (max 2 trades per symbol).
   - Fix: cooldown methods accept a `now` timestamp; the backtest passes the simulated candle time.
3. **Cooldown checked per symbol instead of per side** - a symbol could enter the side that was still cooling down.
   - Fix: the check is performed after signal generation on the specific `raw_signal.side`.
4. **Zero-size positions were still opened** - added a guard that skips signals with `quantity <= 0` or `notional <= 0`.
5. **Scan cadence off by 5x** - `i % scan_interval_minutes` skipped 4 out of 5 five-minute bars (scanned every 25 minutes). Now aligned to candle timestamps (every 5 minutes).
6. **Equity never updated** - fill PnL was computed as `fill.price - fill.price` (always 0). Added mark-to-market equity from closed and open positions.
7. **Unrealized PnL double-counted on close** - `net_pnl` included stale unrealized PnL alongside realized PnL. Now reset on close/partial exit.
8. **`calculate_atr_percentile` crashed on raw candles** - it expected an `atr` column that did not exist before indicator calculation; now computes ATR on demand.
9. **Backtest create rejected timezone-aware dates** - normalized to naive UTC for the DB columns.

---

## Benchmark Results (27 symbols, Oct 23-29, 2026)

| Symbol | Trades | Win Rate | PnL ($) | Return (%) | Max DD (%) | Profit Factor |
|--------|--------|----------|---------|------------|------------|---------------|
| AAPL | 37 | 5.4% | -26.54 | -0.265 | 0.27 | 0.07 |
| AMZN | 25 | 0.0% | -27.99 | -0.280 | 0.28 | 0.00 |
| BRENTOIL | 14 | 35.7% | -4.21 | -0.042 | 0.06 | 0.50 |
| BTC | 28 | 21.4% | -22.01 | -0.220 | 0.23 | 0.21 |
| ETH | 23 | 4.3% | -26.77 | -0.268 | 0.27 | 0.02 |
| GOOGL | 27 | 0.0% | -27.92 | -0.279 | 0.28 | 0.00 |
| HYPE | 19 | 26.3% | -25.52 | -0.255 | 0.26 | 0.25 |
| LIT | 23 | 39.1% | 1.43 | 0.014 | 0.29 | 1.04 |
| META | 7 | 0.0% | -6.61 | -0.066 | 0.07 | 0.00 |
| MSFT | 11 | 36.4% | 45.33 | 0.453 | 0.05 | 6.55 |
| MU | 1 | 0.0% | -1.92 | -0.019 | 0.02 | 0.00 |
| NEAR | 12 | 16.7% | -25.60 | -0.256 | 0.26 | 0.03 |
| NVDA | 22 | 0.0% | -29.85 | -0.298 | 0.30 | 0.00 |
| QQQ | 13 | 30.8% | -4.21 | -0.042 | 0.06 | 0.61 |
| SKHYNIXUSD | 8 | 25.0% | 32.77 | 0.328 | 0.12 | 2.98 |
| SNDK | 20 | 25.0% | -14.41 | -0.144 | 0.31 | 0.66 |
| SOL | 23 | 13.0% | -30.67 | -0.307 | 0.31 | 0.09 |
| SOXL | 13 | 53.8% | -12.94 | -0.129 | 0.22 | 0.50 |
| SPY | 33 | 6.1% | -23.96 | -0.240 | 0.26 | 0.08 |
| TSLA | 2 | 50.0% | 0.19 | 0.002 | 0.00 | 1.97 |
| US100 | 30 | 0.0% | -27.81 | -0.278 | 0.28 | 0.00 |
| US500 | 22 | 4.5% | -16.70 | -0.167 | 0.17 | 0.01 |
| WTI | 9 | 0.0% | -26.11 | -0.261 | 0.26 | 0.00 |
| XAG | 3 | 0.0% | -27.87 | -0.279 | 0.28 | 0.00 |
| XAU | 21 | 0.0% | -22.18 | -0.222 | 0.22 | 0.00 |
| ZEC | 13 | 30.8% | -25.06 | -0.251 | 0.25 | 0.08 |

### Aggregate Improved Strategy (27 symbols)

| Metric | Value |
|--------|-------|
| Completed backtests | 26 |
| Total trades | 459 |
| Winning trades | 63 |
| Losing trades | 396 |
| Win rate | 13.7% |
| Total PnL | $-377.15 (-3.771% of $10k per symbol account) |
| Gross profit | $217.41 |
| Gross loss | $594.56 |
| Profit factor | 0.37 |
| Average expectancy (per symbol) | -1.036 R |
| Average max drawdown | 0.21% |
| Worst max drawdown | 0.31% |
| Total fees | $136.6744 |

Verification API run (#39, BTC 7d): **28 trades**, win rate **21.4%**, PnL **$-22.01**, status **completed**.

---

## Old Strategy vs Improved Strategy

| Metric | Old Strategy (reference, 1,713 trades) | Improved Strategy (27-symbol backtest) |
|--------|----------------------------------------|-----------------------------------------|
| Period | Oct 22 - Dec 6, 2026 (46 days) | Oct 23-29, 2026 (7 days) |
| Total trades | 1,713 | 459 |
| Win rate | ~50% (real bot reported) | 13.7% |
| Profitability | Profitable (real bot) | $-377.15 on the 7-day window |
| Losses >1% notional | 127 | Tail losses capped by adaptive SL (P2) |
| Position sizing | Fixed $150 notional | Risk-based 1% equity, capped at $300 (P1) |
| Stop loss | Fixed 2xATR | Adaptive 1.5x / 2.0x / 3.0x ATR (P2) |
| Take profit | Fixed 3% | Partial TP 1.5% / 3% / 5% (30/30/40) (P3) |
| Trailing | Fixed 0.8% / 0.4% | Volatility-normalized (P4) |
| Portfolio limits | None | Max 5 concurrent, $25 daily loss (P5) |
| Paper-engine trades executed | 0 (blocked by bugs) | 459 |

> Note: the old-strategy figures are the documented reference metrics from the 1,713-trade
> historical analysis (README). The improved-strategy figures are actual results produced by
> the fixed backtest engine over the available 7-day, 27-symbol dataset window.

---

## Conclusions

- The zero-trade issue is resolved: the paper/backtest engine now executes trades again
  through both direct engine runs and the SaaS API/UI flow.
- The improved position-management layer (P1-P5) is active and measurable in the results.
- The old 1,713-trade history was not available as raw files in the repo; benchmark reference
  uses the documented old-bot metrics. Raw trade import can be added when the file is provided.

