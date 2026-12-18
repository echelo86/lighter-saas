"""Paper Trading Engine - main orchestrator for backtesting and paper trading."""
from __future__ import annotations

import json
import logging
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

import pandas as pd

from .settings import Settings
from .constants import DEFAULT_CONFIG, BAR_MS, HTF_BAR_MS, BOUNDARY_DELAY
from .indicators import add_indicators, add_signals
from .signals import SignalGenerator, RawSignal
from .manager import PositionManager, create_position_manager
from .position import Position

logger = logging.getLogger(__name__)


@dataclass
class EngineState:
    """Current state of the paper trading engine."""
    running: bool = False
    current_time: Optional[datetime] = None
    equity: float = 10000.0  # Starting equity
    starting_equity: float = 10000.0
    total_pnl: float = 0.0
    max_drawdown: float = 0.0
    peak_equity: float = 10000.0
    trades_today: int = 0
    last_scan_time: Optional[datetime] = None
    total_bars: int = 0


class PaperTradingEngine:
    """Main paper trading engine for backtesting and live paper trading."""
    
    def __init__(
        self, 
        settings: Settings, 
        data_path: Path | str = "data",
        initial_equity: float = 10000.0,
        manager_overrides: dict | None = None
    ):
        self.settings = settings
        self.data_path = Path(data_path)
        self.state = EngineState(equity=initial_equity, starting_equity=initial_equity, peak_equity=initial_equity)
        
        # Components
        self.signal_generator = SignalGenerator(settings)
        self.position_manager = create_position_manager(settings, manager_overrides)
        
        # Data caches
        self.candle_cache: dict[str, dict[str, pd.DataFrame]] = {}  # symbol -> {5m, 15m}
        self.mark_price_cache: dict[str, pd.DataFrame] = {}
        
        # Threading
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.RLock()
        
        # Callbacks
        self.on_signal = None
        self.on_position_open = None
        self.on_position_close = None
        self.on_update = None
        self.progress_callback = None
    
    def load_historical_data(self, symbols: list[str], start: datetime, end: datetime) -> None:
        """Load historical candle data for backtesting."""
        # Ensure timezone-aware for comparison with candle data
        if start.tzinfo is None:
            start = start.replace(tzinfo=timezone.utc)
        if end.tzinfo is None:
            end = end.replace(tzinfo=timezone.utc)
        
        logger.info(f"Loading historical data for {len(symbols)} symbols from {start} to {end}")
        
        for symbol in symbols:
            self.candle_cache[symbol] = {"5m": pd.DataFrame(), "15m": pd.DataFrame()}
            
            for timeframe in ["5m", "15m"]:
                file_path = self.data_path / f"{symbol}_{timeframe}.json"
                if file_path.exists():
                    df = self._load_candle_file(file_path)
                    # Filter by date range
                    df = df[(df.index >= start) & (df.index <= end)]
                    self.candle_cache[symbol][timeframe] = df
                    logger.debug(f"Loaded {len(df)} {timeframe} candles for {symbol}")
                else:
                    logger.warning(f"Missing data file: {file_path}")
    
    def _load_candle_file(self, path: Path) -> pd.DataFrame:
        """Load candle data from JSON file."""
        with open(path) as f:
            data = json.load(f)
        
        bars = data.get("c", [])
        if not bars:
            return pd.DataFrame()
        
        df = pd.DataFrame(bars)
        df["timestamp"] = pd.to_datetime(df["t"], unit="ms", utc=True)
        df = df.set_index("timestamp")
        df = df.rename(columns={"o": "open", "h": "high", "l": "low", "c": "close", "v": "volume"})
        df = df[["open", "high", "low", "close", "volume"]].astype(float)
        df.index.name = "time"
        df["close_time"] = df.index + pd.Timedelta(minutes=5)  # Approximate
        return df.sort_index()
    
    def run_backtest(
        self, 
        symbols: list[str], 
        start: datetime, 
        end: datetime,
        verbose: bool = True
    ) -> dict:
        """Run a full backtest over historical data."""
        logger.info(f"Starting backtest from {start} to {end}")
        
        # Load data if not already loaded
        for symbol in symbols:
            if symbol not in self.candle_cache:
                self.load_historical_data([symbol], start, end)
        
        # Build unified timeline of all 5m candle closes
        all_timestamps = set()
        for symbol in symbols:
            df5 = self.candle_cache.get(symbol, {}).get("5m", pd.DataFrame())
            if not df5.empty:
                all_timestamps.update(df5.index)
        
        timeline = sorted(all_timestamps)
        timeline = [ts for ts in timeline if start <= ts <= end]
        
        if not timeline:
            return {"error": "No historical data available for the selected period"}

        self.state.total_bars = len(timeline)

        if verbose:
            logger.info(f"Backtest timeline: {len(timeline)} 5m bars from {timeline[0]} to {timeline[-1]}")
        
        # Main backtest loop
        for i, current_time in enumerate(timeline):
            self.state.current_time = current_time
            
            # Get current mark prices (use 5m close as proxy)
            mark_prices = {}
            for symbol in symbols:
                df5 = self.candle_cache.get(symbol, {}).get("5m", pd.DataFrame())
                if not df5.empty and current_time in df5.index:
                    mark_prices[symbol] = float(df5.loc[current_time, "close"])
            
            # Update positions with current prices
            self.position_manager.update_positions(current_time, mark_prices)
            
            # Only scan at scan_interval_minutes boundaries (clock-aligned)
            if current_time.minute % self.settings.scan_interval_minutes == 0:
                self._scan_symbols(symbols, current_time)
            
            # Recompute equity from realized + unrealized PnL
            self._mark_to_market()
            
            # Progress logging
            if verbose and i % 1000 == 0:
                pct = i / len(timeline) * 100
                logger.info(f"Progress: {pct:.1f}% | Equity: ${self.state.equity:.2f} | DD: {self.state.max_drawdown:.2f}%")

            # Progress callback for API integration
            if self.progress_callback and (i % 500 == 0 or i == len(timeline) - 1):
                try:
                    self.progress_callback(i + 1, len(timeline))
                except Exception:
                    logger.debug("Progress callback failed", exc_info=True)
        
        # Force close any remaining positions at end
        final_prices = {}
        for symbol in symbols:
            df5 = self.candle_cache.get(symbol, {}).get("5m", pd.DataFrame())
            if not df5.empty:
                final_prices[symbol] = float(df5.iloc[-1]["close"])
        
        self.position_manager.force_close_all(timeline[-1], final_prices)
        self._mark_to_market()
        
        return self.get_backtest_results()
    
    def _mark_to_market(self) -> None:
        """Recompute engine equity from closed trades and open positions."""
        realized = sum(p.net_pnl for p in self.position_manager.closed_positions)
        open_pnl = sum(
            p.unrealized_pnl - p.total_fees - p.funding_paid
            for p in self.position_manager.positions.values()
            if p.is_open
        )
        self.state.equity = self.state.starting_equity + realized + open_pnl
        self.state.total_pnl = self.state.equity - self.state.starting_equity
        self.state.peak_equity = max(self.state.peak_equity, self.state.equity)
        if self.state.peak_equity > 0:
            self.state.max_drawdown = max(
                self.state.max_drawdown,
                (self.state.peak_equity - self.state.equity) / self.state.peak_equity * 100
            )
    
    def _scan_symbols(self, symbols: list[str], current_time: datetime) -> list:
        """Scan all symbols for entry signals."""
        signals = []
        # Simulated clock for cooldowns: backtests iterate over historical
        # timestamps, so wall-clock cooldowns would never expire mid-run.
        now_ts = current_time.timestamp()
        
        for symbol in symbols:
            # Get data
            df5 = self.candle_cache.get(symbol, {}).get("5m", pd.DataFrame())
            df15 = self.candle_cache.get(symbol, {}).get("15m", pd.DataFrame())
            
            if df5.empty or df15.empty:
                continue
            
            # Get data up to current time (no lookahead)
            df5_hist = df5[df5.index <= current_time]
            df15_hist = df15[df15.index <= current_time]
            
            if len(df5_hist) < 30 or len(df15_hist) < 15:
                continue
            
            # Analyze
            raw_signal = self.signal_generator.analyze_token(symbol, df5_hist, df15_hist, now_ts)
            if raw_signal is None:
                continue
            
            # Per-side cooldown check on the simulated clock
            if not self.signal_generator.check_cooldown(symbol, raw_signal.side, now=now_ts):
                continue
            
            # Check if we can open position
            atr_percentile = self.signal_generator.calculate_atr_percentile(df5_hist)
            signal = self.signal_generator.make_signal(raw_signal, self.state.equity, atr_percentile)
            
            # Never open zero-sized positions (e.g. trade_usd unset/too small)
            if signal.quantity <= 0 or signal.notional <= 0:
                logger.debug(
                    f"Skipping {symbol} {signal.side}: zero-size signal "
                    f"(qty={signal.quantity}, notional={signal.notional})"
                )
                continue
            
            can_open, reason = self.position_manager.can_open_position(current_time, signal.notional)
            if not can_open:
                logger.debug(f"Cannot open {symbol} {signal.side}: {reason}")
                continue
            
            # Execute entry
            position = self.position_manager.open_position(
                symbol=signal.coin,
                side=signal.side,
                entry_price=signal.price,
                quantity=signal.quantity,
                notional=signal.notional,
                leverage=self.settings.leverage,
                atr=raw_signal.atr,
                timestamp=current_time,
                risk_usd=signal.risk_usd,
            )
            
            # Fees are tracked on the position and reflected by _mark_to_market
            signals.append(signal)
            
            # Set cooldown for this symbol/side after successful entry
            self.signal_generator.set_cooldown(symbol, signal.side, now=now_ts)
            
            if self.on_position_open:
                self.on_position_open(position)
            
            logger.info(f"ENTRY: {position.symbol} {position.side} @ ${position.entry_price:.4f} "
                       f"qty={position.quantity:.4f} notional=${position.notional:.2f} "
                       f"SL=${position.initial_stop:.4f} TP=${position.initial_tp:.4f} "
                       f"R=${position.risk_usd:.2f}")
        
        self.state.last_scan_time = current_time
        self.state.trades_today += len(signals)
        
        return signals
    
    def get_backtest_results(self) -> dict:
        """Get comprehensive backtest results."""
        trades = self.position_manager.get_trade_history()
        
        if not trades:
            return {"error": "No trades executed"}
        
        df = pd.DataFrame(trades)
        
        # Basic metrics
        total_trades = len(trades)
        winning_trades = len(df[df["net_pnl"] > 0])
        losing_trades = len(df[df["net_pnl"] <= 0])
        win_rate = winning_trades / total_trades * 100 if total_trades > 0 else 0
        
        gross_profit = df[df["net_pnl"] > 0]["net_pnl"].sum()
        gross_loss = abs(df[df["net_pnl"] <= 0]["net_pnl"].sum())
        profit_factor = gross_profit / gross_loss if gross_loss > 0 else float('inf')
        
        avg_win = df[df["net_pnl"] > 0]["net_pnl"].mean() if winning_trades > 0 else 0
        avg_loss = df[df["net_pnl"] <= 0]["net_pnl"].mean() if losing_trades > 0 else 0
        
        avg_win_pct = df[df["net_pnl"] > 0]["pnl_r"].mean() if winning_trades > 0 else 0
        avg_loss_pct = df[df["net_pnl"] <= 0]["pnl_r"].mean() if losing_trades > 0 else 0
        
        # R-metrics
        avg_r = df["pnl_r"].mean()
        expectancy_r = avg_r
        
        # Drawdown
        equity_curve = self.state.starting_equity + df["net_pnl"].cumsum()
        running_max = equity_curve.expanding().max()
        drawdown = (running_max - equity_curve) / running_max * 100
        max_dd = drawdown.max()
        
        # Loss tail analysis
        losses_over_1pct = len(df[(df["net_pnl"] < 0) & (abs(df["net_pnl"] / df["notional"] * 100) > 1)])
        losses_over_2pct = len(df[(df["net_pnl"] < 0) & (abs(df["net_pnl"] / df["notional"] * 100) > 2)])
        
        # Winners cut analysis (MFE vs actual)
        winners = df[df["net_pnl"] > 0]
        if len(winners) > 0:
            avg_giveback = ((winners["max_favorable_pct"] - winners["net_pnl"] / winners["notional"] * 100) / winners["max_favorable_pct"] * 100).mean()
        else:
            avg_giveback = 0
        
        return {
            "summary": {
                "initial_equity": self.state.starting_equity,
                "final_equity": self.state.equity,
                "total_return_pct": (self.state.equity - self.state.starting_equity) / self.state.starting_equity * 100,
                "total_pnl": self.state.total_pnl,
                "max_drawdown_pct": max_dd,
                "total_trades": total_trades,
                "total_bars": self.state.total_bars,
            },
            "trade_stats": {
                "winning_trades": winning_trades,
                "losing_trades": losing_trades,
                "win_rate_pct": win_rate,
                "profit_factor": profit_factor,
                "gross_profit": gross_profit,
                "gross_loss": gross_loss,
                "avg_win": avg_win,
                "avg_loss": avg_loss,
                "avg_win_r": avg_win_pct,
                "avg_loss_r": avg_loss_pct,
                "avg_r": avg_r,
                "expectancy_r": expectancy_r,
            },
            "risk_analysis": {
                "losses_over_1pct_notional": losses_over_1pct,
                "losses_over_2pct_notional": losses_over_2pct,
                "avg_giveback_pct": avg_giveback,
                "max_concurrent_positions": self.position_manager.config.max_concurrent_positions,
            },
            "by_symbol": df.groupby("symbol").agg({
                "net_pnl": ["sum", "mean", "count"],
                "pnl_r": "mean",
            }).to_dict() if len(trades) > 0 else {},
            "by_side": df.groupby("side").agg({
                "net_pnl": ["sum", "mean", "count"],
                "pnl_r": "mean",
            }).to_dict() if len(trades) > 0 else {},
            "equity_curve": equity_curve.tolist() if len(trades) > 0 else [],
            "trades": trades,
        }
    
    def save_results(self, path: Path | str) -> None:
        """Save backtest results to JSON."""
        results = self.get_backtest_results()
        with open(path, "w") as f:
            json.dump(results, f, indent=2, default=str)
        logger.info(f"Results saved to {path}")
    
    # Live paper trading methods (for future use)
    def start_live(self) -> bool:
        """Start live paper trading (connects to Lighter WebSocket)."""
        if self.state.running:
            return False
        
        self.state.running = True
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._live_loop, name="paper-trader", daemon=True)
        self._thread.start()
        return True
    
    def stop_live(self) -> bool:
        """Stop live paper trading."""
        if not self.state.running:
            return False
        
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=15)
        self.state.running = False
        return True
    
    def _live_loop(self) -> None:
        """Main live trading loop."""
        logger.info("Live paper trading started")
        # TODO: Implement WebSocket connection to Lighter
        # For now, this is a placeholder
        while not self._stop_event.is_set():
            time.sleep(60)
        logger.info("Live paper trading stopped")


def run_backtest_from_config(
    config_path: Path | str,
    data_path: Path | str,
    start: datetime,
    end: datetime,
    output_path: Path | str,
    overrides: dict | None = None
) -> dict:
    """Convenience function to run backtest from config file."""
    settings = Settings(Path(config_path))
    engine = PaperTradingEngine(settings, data_path, manager_overrides=overrides)
    
    # Get symbols from data directory
    symbols = set()
    for f in Path(data_path).glob("*_5m.json"):
        symbols.add(f.stem.replace("_5m", ""))
    symbols = sorted(symbols)
    
    results = engine.run_backtest(symbols, start, end)
    engine.save_results(output_path)
    return results