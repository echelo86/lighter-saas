"""Backtest service - integrates with the vendored paper trading engine."""
import asyncio
import math
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, desc

from db.base import async_session_maker
from models.backtest import BacktestRun, BacktestStatus
from models.bot_config import BotConfig
from schemas.backtest import BacktestCreate, BacktestSummary
from core.config import settings as app_settings

# Vendored paper trading engine (originally from lighter_paper_trader)
from engine.backtest import PaperTradingEngine
from engine.settings import Settings as EngineSettings
from engine.constants import DEFAULT_CONFIG

import pandas as pd
import numpy as np


class BacktestService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(self, owner_id: int, backtest_data: BacktestCreate) -> BacktestRun:
        """Create a new backtest run."""
        # Get config snapshot
        config_snapshot = {}
        if backtest_data.bot_config_id:
            config = await self.db.get(BotConfig, backtest_data.bot_config_id)
            if config:
                config_snapshot = {
                    "trade_usd": config.trade_usd,
                    "leverage": config.leverage,
                    "max_open_trades": config.max_open_trades,
                    "tp_pct": config.tp_pct,
                    "atr_sl_multiplier": config.atr_sl_multiplier,
                    "trailing_enabled": config.trailing_enabled,
                    "trailing_activation_pct": config.trailing_activation_pct,
                    "trailing_distance_pct": config.trailing_distance_pct,
                    "partial_tp_enabled": config.partial_tp_enabled,
                    "partial_tp_levels": config.partial_tp_levels,
                    "partial_tp_sizes": config.partial_tp_sizes,
                    "use_risk_based_sizing": config.use_risk_based_sizing,
                    "risk_per_trade_pct": config.risk_per_trade_pct,
                }

        # Override with request data
        for field in ["trade_usd", "leverage", "max_open_trades", "tp_pct", "atr_sl_multiplier",
                      "trailing_enabled", "trailing_activation_pct", "trailing_distance_pct",
                      "partial_tp_enabled", "partial_tp_levels", "partial_tp_sizes"]:
            value = getattr(backtest_data, field, None)
            if value is not None:
                config_snapshot[field] = value

        backtest = BacktestRun(
            owner_id=owner_id,
            bot_config_id=backtest_data.bot_config_id,
            name=backtest_data.name,
            description=backtest_data.description,
            symbol=backtest_data.symbol,
            timeframe=backtest_data.timeframe,
            start_date=_as_naive_utc(backtest_data.start_date),
            end_date=_as_naive_utc(backtest_data.end_date),
            config_snapshot=config_snapshot,
            status=BacktestStatus.PENDING,
        )
        self.db.add(backtest)
        await self.db.commit()
        await self.db.refresh(backtest)
        return backtest

    async def get_by_id(self, backtest_id: int, owner_id: Optional[int] = None) -> Optional[BacktestRun]:
        """Get backtest run by ID."""
        query = select(BacktestRun).where(BacktestRun.id == backtest_id)
        if owner_id:
            query = query.where(BacktestRun.owner_id == owner_id)
        result = await self.db.execute(query)
        return result.scalar_one_or_none()

    async def get_by_uuid(self, uuid: str, owner_id: Optional[int] = None) -> Optional[BacktestRun]:
        """Get backtest run by UUID."""
        query = select(BacktestRun).where(BacktestRun.uuid == uuid)
        if owner_id:
            query = query.where(BacktestRun.owner_id == owner_id)
        result = await self.db.execute(query)
        return result.scalar_one_or_none()

    async def list_by_owner(
        self,
        owner_id: int,
        status: Optional[List[BacktestStatus]] = None,
        symbol: Optional[str] = None,
        page: int = 1,
        page_size: int = 20
    ) -> tuple[List[BacktestRun], int]:
        """List backtest runs for an owner."""
        query = select(BacktestRun).where(BacktestRun.owner_id == owner_id)
        count_query = select(func.count(BacktestRun.id)).where(BacktestRun.owner_id == owner_id)

        if status:
            query = query.where(BacktestRun.status.in_(status))
            count_query = count_query.where(BacktestRun.status.in_(status))

        if symbol:
            query = query.where(BacktestRun.symbol == symbol)
            count_query = count_query.where(BacktestRun.symbol == symbol)

        query = query.order_by(desc(BacktestRun.created_at))
        query = query.offset((page - 1) * page_size).limit(page_size)

        result = await self.db.execute(query)
        backtests = result.scalars().all()

        count_result = await self.db.execute(count_query)
        total = count_result.scalar_one()

        return list(backtests), total

    async def run_backtest(self, backtest_id: int, owner_id: int) -> Optional[BacktestRun]:
        """Execute a backtest run."""
        backtest = await self.get_by_id(backtest_id, owner_id)
        if not backtest:
            return None

        if backtest.status == BacktestStatus.RUNNING:
            return backtest

        backtest.status = BacktestStatus.RUNNING
        backtest.started_at = datetime.utcnow()
        backtest.progress = 0.0
        await self.db.commit()

        try:
            # Run backtest using the vendored paper trading engine
            results = await self._execute_backtest(backtest)

            backtest.total_bars = results["total_bars"]

            # Save results
            backtest.status = BacktestStatus.COMPLETED
            backtest.completed_at = datetime.utcnow()
            backtest.progress = 100.0
            backtest.current_bar = backtest.total_bars

            # Update metrics
            backtest.total_trades = results["total_trades"]
            backtest.winning_trades = results["winning_trades"]
            backtest.losing_trades = results["losing_trades"]
            backtest.win_rate = results["win_rate"]
            backtest.total_pnl = results["total_pnl"]
            backtest.total_pnl_pct = results["total_pnl_pct"]
            backtest.total_pnl_r = results["total_pnl_r"]
            backtest.max_drawdown = results["max_drawdown"]
            backtest.max_drawdown_pct = results["max_drawdown_pct"]
            backtest.sharpe_ratio = results.get("sharpe_ratio")
            backtest.sortino_ratio = results.get("sortino_ratio")
            backtest.profit_factor = results.get("profit_factor")
            backtest.expectancy = results.get("expectancy")
            backtest.avg_win = results["avg_win"]
            backtest.avg_loss = results["avg_loss"]
            backtest.avg_win_r = results["avg_win_r"]
            backtest.avg_loss_r = results["avg_loss_r"]
            backtest.largest_win = results["largest_win"]
            backtest.largest_loss = results["largest_loss"]
            backtest.largest_win_r = results["largest_win_r"]
            backtest.largest_loss_r = results["largest_loss_r"]
            backtest.avg_trade_duration_minutes = results["avg_trade_duration_minutes"]
            backtest.avg_bars_in_trade = results["avg_bars_in_trade"]
            backtest.total_fees = results["total_fees"]
            backtest.total_funding = results["total_funding"]

            # Save curves
            backtest.equity_curve = results["equity_curve"]
            backtest.drawdown_curve = results["drawdown_curve"]
            backtest.monthly_returns = results["monthly_returns"]
            backtest.trades_summary = results["trades_summary"]

            await self.db.commit()
            return backtest

        except Exception as e:
            backtest.status = BacktestStatus.FAILED
            backtest.error_message = str(e)
            backtest.completed_at = datetime.utcnow()
            await self.db.commit()
            return backtest

    def _data_dir(self) -> Path:
        """Resolve the candle data directory."""
        configured = Path(app_settings.DATA_DIR)
        if not configured.is_absolute():
            # services/backtest.py -> services -> backend -> project root
            project_root = Path(__file__).resolve().parents[2]
            configured = (project_root / configured).resolve()
        # Support both ./data and ./data/data layouts, and both file patterns
        if not any(configured.glob("*_5m.json")) and not any(configured.glob("*_candles.json")):
            nested = configured / "data"
            if any(nested.glob("*_5m.json")) or any(nested.glob("*_candles.json")):
                return nested
        return configured

    def _available_symbols(self) -> List[str]:
        data_dir = self._data_dir()
        symbols = set()
        for p in data_dir.glob("*_5m.json"):
            symbols.add(p.stem.replace("_5m", ""))
        for p in data_dir.glob("*_candles.json"):
            # Remove everything after last _ for candles.json (e.g., BTC_candles.json -> BTC)
            stem = p.stem
            # Handle patterns like BTC_candles.json, AAPL_candles.json, etc.
            # The symbol is everything before the last _candles part
            parts = stem.rsplit("_candles", 1)
            if len(parts) == 2:
                symbols.add(parts[0])
            else:
                # Fallback: try removing _5m or _15m etc
                symbols.add(stem.replace("_candles", ""))
        return sorted(symbols)

    def get_data_availability(self) -> Dict[str, Any]:
        """Report symbols and date ranges available in the candle data directory."""
        import json

        data_dir = self._data_dir()
        symbols: List[Dict[str, Any]] = []
        overall_start: Optional[str] = None
        overall_end: Optional[str] = None

        for symbol in self._available_symbols():
            path = data_dir / f"{symbol}_5m.json"
            try:
                with open(path) as fh:
                    raw = json.load(fh)
            except (OSError, ValueError):
                continue

            bars = raw.get("c") or []
            if not bars:
                continue
            start_ts = datetime.utcfromtimestamp(bars[0]["t"] / 1000).isoformat()
            end_ts = datetime.utcfromtimestamp(bars[-1]["t"] / 1000).isoformat()
            symbols.append({
                "symbol": symbol,
                "start": start_ts,
                "end": end_ts,
                "bars": len(bars),
            })
            if overall_start is None or start_ts < overall_start:
                overall_start = start_ts
            if overall_end is None or end_ts > overall_end:
                overall_end = end_ts

        return {
            "symbols": symbols,
            "start": overall_start,
            "end": overall_end,
            "data_dir": str(data_dir),
        }

    def _symbol_range(self, symbol: str) -> Optional[tuple[datetime, datetime]]:
        """Get first/last candle timestamps for a symbol."""
        import json
        from datetime import timezone

        # Try both file patterns
        path_5m = self._data_dir() / f"{symbol.upper()}_5m.json"
        path_candles = self._data_dir() / f"{symbol.upper()}_candles.json"

        for path in [path_5m, path_candles]:
            if not path.exists():
                continue
            try:
                with open(path) as fh:
                    raw = json.load(fh)
            except (OSError, ValueError):
                continue

            bars = raw.get("c") or raw.get("data") or []
            if not bars:
                # Try alternative structure
                bars = raw.get("bars") or raw.get("ticks") or []
            if not bars:
                continue

            # Handle different data structures
            if bars and isinstance(bars, list) and len(bars) > 0:
                first_bar = bars[0]
                # Try different timestamp keys
                ts_key = None
                for key in ["t", "timestamp", "time"]:
                    if key in first_bar:
                        ts_key = key
                        break
                if ts_key is None:
                    continue

                start_ts = datetime.utcfromtimestamp(bars[0][ts_key] / 1000).replace(tzinfo=timezone.utc)
                end_ts = datetime.utcfromtimestamp(bars[-1][ts_key] / 1000).replace(tzinfo=timezone.utc)
                return (start_ts, end_ts)
        return None

    def _engine_settings(self, config: Dict[str, Any]) -> EngineSettings:
        """Build paper engine settings from a backtest config snapshot."""
        def num(key: str, default: float) -> str:
            value = config.get(key, default)
            return str(default if value is None else value)

        values = {
            "LIGHTER_TRADE_USD": num("trade_usd", DEFAULT_CONFIG["trade_usd"]),
            "LIGHTER_LEVERAGE": num("leverage", DEFAULT_CONFIG["leverage"]),
            "LIGHTER_MARGIN_MODE": str(config.get("margin_mode", "cross")),
            "LIGHTER_SLIPPAGE": num("slippage", DEFAULT_CONFIG["slippage"]),
            "TP_PCT": num("tp_pct", DEFAULT_CONFIG["tp_pct"]),
            "ATR_SL_MULTIPLIER": num("atr_sl_multiplier", DEFAULT_CONFIG["atr_sl_multiplier"]),
            "MAX_OPEN_TRADE": num("max_open_trades", DEFAULT_CONFIG["max_open_trades"]),
            "MAX_DAILY_LOSS_USDC": num("max_daily_loss_usd", DEFAULT_CONFIG["max_daily_loss_usd"]),
            "COOLDOWN_MINUTES": num("cooldown_minutes", DEFAULT_CONFIG["cooldown_minutes"]),
            "TRAILING_STOP_ENABLED": str(bool(config.get("trailing_enabled", True))).lower(),
            "TRAILING_ACTIVATION_PCT": num("trailing_activation_pct", DEFAULT_CONFIG["trailing_activation_pct"]),
            "TRAILING_DISTANCE_PCT": num("trailing_distance_pct", DEFAULT_CONFIG["trailing_distance_pct"]),
            "PROTECTION_RECOVERY_SL_PCT": num("recovery_sl_pct", DEFAULT_CONFIG["recovery_sl_pct"]),
            "SCAN_INTERVAL_MINUTES": num("scan_interval_minutes", DEFAULT_CONFIG["scan_interval_minutes"]),
            "SCAN_WARMUP_BARS": num("warmup_bars", DEFAULT_CONFIG["warmup_bars"]),
            "SYMBOL_QTA": num("symbol_qta", DEFAULT_CONFIG["symbol_qta"]),
        }
        return EngineSettings(values=values)

    async def _execute_backtest(self, backtest: BacktestRun) -> Dict[str, Any]:
        """Execute a backtest using the vendored paper trading engine."""
        config = dict(backtest.config_snapshot or {})

        data_dir = self._data_dir()
        symbol = (backtest.symbol or "").upper()
        available = self._available_symbols()
        if symbol not in available:
            raise ValueError(
                f"No historical candle data for {symbol}. Available symbols: {', '.join(available[:20])}"
            )

        start = _as_aware(backtest.start_date)
        end = _as_aware(backtest.end_date)
        data_range = self._symbol_range(symbol)
        if data_range and (end < data_range[0] or start > data_range[1]):
            raise ValueError(
                f"No {symbol} candle data between {start.date()} and {end.date()}. "
                f"Available range: {data_range[0].date()} to {data_range[1].date()}."
            )
        if data_range:
            start = max(start, data_range[0])
            end = min(end, data_range[1])

        engine_settings = self._engine_settings(config)

        manager_overrides: Dict[str, Any] = {
            "atr_sl_multiplier": float(config.get("atr_sl_multiplier", DEFAULT_CONFIG["atr_sl_multiplier"])),
            "tp_pct": float(config.get("tp_pct", DEFAULT_CONFIG["tp_pct"])),
            "trailing_enabled": bool(config.get("trailing_enabled", True)),
            "trailing_activation_pct": float(config.get("trailing_activation_pct", DEFAULT_CONFIG["trailing_activation_pct"])),
            "trailing_distance_pct": float(config.get("trailing_distance_pct", DEFAULT_CONFIG["trailing_distance_pct"])),
            "recovery_sl_pct": float(config.get("recovery_sl_pct", DEFAULT_CONFIG["recovery_sl_pct"])),
            "max_concurrent_positions": int(config.get("max_open_trades", DEFAULT_CONFIG["max_open_trades"])),
            "max_daily_loss_usd": float(config.get("max_daily_loss_usd", DEFAULT_CONFIG["max_daily_loss_usd"])),
        }
        if config.get("partial_tp_enabled") and config.get("partial_tp_levels"):
            manager_overrides["partial_tp_levels"] = [float(x) for x in config["partial_tp_levels"]]
            manager_overrides["partial_tp_sizes"] = [float(x) for x in config.get("partial_tp_sizes", [])]

        initial_capital = float(config.get("initial_capital", 10000.0))
        engine = PaperTradingEngine(
            engine_settings,
            data_path=data_dir,
            initial_equity=initial_capital,
            manager_overrides=manager_overrides,
        )

        progress_state = {"current": 0, "total": 0}

        def progress_cb(current: int, total: int) -> None:
            progress_state["current"] = current
            progress_state["total"] = total

        engine.progress_callback = progress_cb

        async def poll_progress() -> None:
            while True:
                await asyncio.sleep(1.0)
                if progress_state["total"]:
                    await self._update_progress(
                        backtest.id, progress_state["current"], progress_state["total"]
                    )

        poll_task = asyncio.create_task(poll_progress())
        try:
            raw_results = await asyncio.to_thread(
                engine.run_backtest, [symbol], start, end, False
            )
        finally:
            poll_task.cancel()
            try:
                await poll_task
            except asyncio.CancelledError:
                pass

        if raw_results.get("error"):
            raise ValueError(raw_results["error"])

        return _summarize_results(raw_results, initial_capital)

    async def _update_progress(self, backtest_id: int, current: int, total: int) -> None:
        """Update backtest progress in a dedicated session."""
        if total <= 0:
            return
        async with async_session_maker() as session:
            backtest = await session.get(BacktestRun, backtest_id)
            if backtest and backtest.status == BacktestStatus.RUNNING:
                backtest.current_bar = current
                backtest.total_bars = total
                backtest.progress = min(100.0, current / total * 100)
                await session.commit()

    async def cancel_backtest(self, backtest_id: int, owner_id: int) -> bool:
        """Cancel a running backtest."""
        backtest = await self.get_by_id(backtest_id, owner_id)
        if not backtest:
            return False

        if backtest.status == BacktestStatus.RUNNING:
            backtest.status = BacktestStatus.CANCELLED
            backtest.completed_at = datetime.utcnow()
            await self.db.commit()
            return True
        return False

    async def delete_backtest(self, backtest_id: int, owner_id: int) -> bool:
        """Delete a backtest run."""
        backtest = await self.get_by_id(backtest_id, owner_id)
        if not backtest:
            return False

        await self.db.delete(backtest)
        await self.db.commit()
        return True

    async def get_results(self, backtest_id: int, owner_id: int) -> Optional[Dict]:
        """Get detailed backtest results."""
        backtest = await self.get_by_id(backtest_id, owner_id)
        if not backtest:
            return None

        return {
            "run": backtest,
            "equity_curve": backtest.equity_curve,
            "drawdown_curve": backtest.drawdown_curve,
            "monthly_returns": backtest.monthly_returns,
            "trades": backtest.trades_summary,
        }

    async def compare_backtests(self, backtest_ids: List[int], owner_id: int) -> Dict:
        """Compare multiple backtest runs."""
        backtests = []
        for bid in backtest_ids:
            bt = await self.get_by_id(bid, owner_id)
            if bt and bt.status == BacktestStatus.COMPLETED:
                backtests.append(bt)

        if len(backtests) < 2:
            return {"error": "Need at least 2 completed backtests"}

        # Metrics comparison
        metrics_comparison = []
        for bt in backtests:
            metrics_comparison.append({
                "id": bt.id,
                "name": bt.name,
                "symbol": bt.symbol,
                "timeframe": bt.timeframe,
                "total_trades": bt.total_trades,
                "win_rate": bt.win_rate,
                "total_pnl": bt.total_pnl,
                "total_pnl_pct": bt.total_pnl_pct,
                "max_drawdown_pct": bt.max_drawdown_pct,
                "sharpe_ratio": bt.sharpe_ratio,
                "profit_factor": bt.profit_factor,
                "expectancy": bt.expectancy,
            })

        # Equity curves for charting
        equity_curves = []
        for bt in backtests:
            equity_curves.append({
                "id": bt.id,
                "name": bt.name,
                "data": bt.equity_curve,
            })

        return {
            "runs": [BacktestSummary.model_validate(bt) for bt in backtests],
            "metrics_comparison": metrics_comparison,
            "equity_curves": equity_curves,
        }


def _as_aware(value: Optional[datetime]) -> datetime:
    """Ensure a datetime is timezone aware (UTC)."""
    from datetime import timezone

    if value is None:
        return datetime.now(timezone.utc)
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def _as_naive_utc(value: Optional[datetime]) -> Optional[datetime]:
    """Normalize a datetime for storage in TIMESTAMP WITHOUT TIME ZONE columns."""
    from datetime import timezone

    if value is None:
        return None
    if value.tzinfo is not None:
        return value.astimezone(timezone.utc).replace(tzinfo=None)
    return value


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        result = float(value)
        if math.isnan(result) or math.isinf(result):
            return default
        return result
    except (TypeError, ValueError):
        return default


def _summarize_results(raw: Dict[str, Any], initial_capital: float) -> Dict[str, Any]:
    """Convert the paper engine results into the SaaS backtest metrics contract."""
    trades: List[Dict[str, Any]] = list(raw.get("trades") or [])
    trade_stats = raw.get("trade_stats") or {}
    summary = raw.get("summary") or {}

    total_trades = len(trades)
    winning_trades = int(trade_stats.get("winning_trades", 0) or 0)
    losing_trades = int(trade_stats.get("losing_trades", 0) or 0)
    win_rate = _safe_float(trade_stats.get("win_rate_pct"))

    pnls = [_safe_float(t.get("net_pnl")) for t in trades]
    pnl_rs = [_safe_float(t.get("pnl_r")) for t in trades]
    total_pnl = sum(pnls)
    total_pnl_r = sum(pnl_rs)
    total_pnl_pct = (total_pnl / initial_capital * 100) if initial_capital > 0 else 0.0

    equity_values = [initial_capital]
    for pnl in pnls:
        equity_values.append(equity_values[-1] + pnl)

    equity_curve: List[Dict[str, Any]] = []
    drawdown_curve: List[Dict[str, Any]] = []
    peak = initial_capital
    max_drawdown = 0.0
    max_drawdown_pct = 0.0
    for idx, (value, trade) in enumerate(zip(equity_values[1:], trades), start=1):
        peak = max(peak, value)
        dd = peak - value
        dd_pct = (dd / peak * 100) if peak > 0 else 0.0
        if dd_pct > max_drawdown_pct:
            max_drawdown_pct = dd_pct
            max_drawdown = dd
        ts = trade.get("exit_time") or trade.get("entry_time")
        equity_curve.append({"time": ts, "equity": round(value, 2), "index": idx})
        drawdown_curve.append({"time": ts, "drawdown_pct": round(dd_pct, 4), "index": idx})

    wins = [p for p in pnls if p > 0]
    losses = [p for p in pnls if p <= 0]
    win_rs = [r for p, r in zip(pnls, pnl_rs) if p > 0]
    loss_rs = [r for p, r in zip(pnls, pnl_rs) if p <= 0]

    gross_profit = sum(wins)
    gross_loss = abs(sum(losses))

    # Monthly returns grouped by exit month
    monthly: Dict[str, float] = {}
    for trade, pnl in zip(trades, pnls):
        ts = trade.get("exit_time") or trade.get("entry_time")
        if not ts:
            continue
        month_key = str(ts)[:7]
        monthly[month_key] = monthly.get(month_key, 0.0) + pnl
    monthly_returns = [
        {
            "month": month,
            "pnl": round(pnl, 2),
            "return_pct": round((pnl / initial_capital * 100) if initial_capital > 0 else 0.0, 4),
        }
        for month, pnl in sorted(monthly.items())
    ]

    # Durations in minutes / 5m bars
    durations: List[float] = []
    for trade in trades:
        entry_ts = trade.get("entry_time")
        exit_ts = trade.get("exit_time")
        if not entry_ts or not exit_ts:
            continue
        try:
            entry_dt = datetime.fromisoformat(str(entry_ts))
            exit_dt = datetime.fromisoformat(str(exit_ts))
            durations.append((exit_dt - entry_dt).total_seconds() / 60.0)
        except (TypeError, ValueError):
            continue
    avg_duration = sum(durations) / len(durations) if durations else 0.0

    # Return-based risk ratios (per-trade R multiples as proxy)
    sharpe_ratio: Optional[float] = None
    sortino_ratio: Optional[float] = None
    if len(pnl_rs) > 1:
        arr = np.array(pnl_rs, dtype=float)
        std = float(arr.std(ddof=1))
        mean = float(arr.mean())
        if std > 0:
            sharpe_ratio = round(mean / std * math.sqrt(len(arr)), 4)
        downside = arr[arr < 0]
        if downside.size > 1:
            downside_std = float(downside.std(ddof=1))
            if downside_std > 0:
                sortino_ratio = round(mean / downside_std * math.sqrt(len(arr)), 4)

    total_fees = sum(_safe_float(t.get("total_fees")) for t in trades)
    total_funding = sum(_safe_float(t.get("funding_paid")) for t in trades)

    trades_summary: List[Dict[str, Any]] = []
    for trade in trades:
        trades_summary.append({
            "id": trade.get("id"),
            "symbol": trade.get("symbol"),
            "side": trade.get("side"),
            "entry_time": trade.get("entry_time"),
            "exit_time": trade.get("exit_time"),
            "entry_price": trade.get("entry_price"),
            "exit_price": trade.get("exit_price"),
            "quantity": trade.get("quantity"),
            "notional": trade.get("notional"),
            "net_pnl": round(_safe_float(trade.get("net_pnl")), 4),
            "pnl_r": round(_safe_float(trade.get("pnl_r")), 4),
            "total_fees": round(_safe_float(trade.get("total_fees")), 6),
            "exit_reason": trade.get("exit_reason"),
            "max_favorable_pct": round(_safe_float(trade.get("max_favorable_pct")), 4),
            "max_adverse_pct": round(_safe_float(trade.get("max_adverse_pct")), 4),
        })

    return {
        "total_bars": int(summary.get("total_bars", 0) or 0) or len(equity_curve),
        "total_trades": total_trades,
        "winning_trades": winning_trades,
        "losing_trades": losing_trades,
        "win_rate": round(win_rate, 4),
        "total_pnl": round(total_pnl, 4),
        "total_pnl_pct": round(total_pnl_pct, 4),
        "total_pnl_r": round(total_pnl_r, 4),
        "max_drawdown": round(max_drawdown, 4),
        "max_drawdown_pct": round(max_drawdown_pct, 4),
        "sharpe_ratio": sharpe_ratio,
        "sortino_ratio": sortino_ratio,
        "profit_factor": round(_safe_float(trade_stats.get("profit_factor")), 4),
        "expectancy": round(_safe_float(trade_stats.get("expectancy_r")), 4),
        "avg_win": round(_safe_float(trade_stats.get("avg_win")), 4),
        "avg_loss": round(_safe_float(trade_stats.get("avg_loss")), 4),
        "avg_win_r": round(_safe_float(trade_stats.get("avg_win_r")), 4),
        "avg_loss_r": round(_safe_float(trade_stats.get("avg_loss_r")), 4),
        "largest_win": round(max(wins) if wins else 0.0, 4),
        "largest_loss": round(min(losses) if losses else 0.0, 4),
        "largest_win_r": round(max(win_rs) if win_rs else 0.0, 4),
        "largest_loss_r": round(min(loss_rs) if loss_rs else 0.0, 4),
        "avg_trade_duration_minutes": round(avg_duration, 2),
        "avg_bars_in_trade": round(avg_duration / 5.0, 2),
        "total_fees": round(total_fees, 6),
        "total_funding": round(total_funding, 6),
        "gross_profit": round(gross_profit, 4),
        "gross_loss": round(gross_loss, 4),
        "equity_curve": equity_curve,
        "drawdown_curve": drawdown_curve,
        "monthly_returns": monthly_returns,
        "trades_summary": trades_summary,
    }