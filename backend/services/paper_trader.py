"""Live paper trading runner.

Executes the fixed paper-trading strategy (EMA9/21, MACD, RSI, VWAP, HTF trend)
against live Lighter market data for the whole bot universe (watchlist or top
volume pairs) and persists positions / trades into the SaaS database.

The in-memory engine PositionManager is re-hydrated from the database on every
cycle, so the runner is restart-safe and the DB remains the source of truth.
"""
from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

import httpx
import pandas as pd
from sqlalchemy import and_, func, select

from db.base import async_session_maker
from models.bot_config import BotConfig
from models.position import Position as DBPosition
from models.position import PositionSide, PositionStatus
from models.trade import Trade, TradeSide, TradeStatus, TradeType
from schemas.position import PositionSummary
from schemas.trade import TradeResponse
from services.websocket import ws_manager

from engine.constants import LIGHTER_HOSTS
from engine.manager import create_position_manager
from engine.position import Position as EnginePosition
from engine.position import PositionState
from engine.settings import Settings as EngineSettings
from engine.settings import parse_volume_threshold
from engine.signals import SignalGenerator

logger = logging.getLogger(__name__)

OPEN_STATUSES = (
    PositionStatus.OPEN,
    PositionStatus.PARTIAL_EXIT,
    PositionStatus.TRAILING,
    PositionStatus.RECOVERY,
)
CLOSED_STATUSES = (
    PositionStatus.CLOSED,
    PositionStatus.STOPPED_OUT,
    PositionStatus.TP_HIT,
    PositionStatus.FORCE_CLOSED,
)

STATE_FROM_STATUS = {
    PositionStatus.OPEN: PositionState.OPEN,
    PositionStatus.PARTIAL_EXIT: PositionState.PARTIAL_EXIT,
    PositionStatus.TRAILING: PositionState.TRAILING,
    PositionStatus.RECOVERY: PositionState.RECOVERY,
    PositionStatus.CLOSED: PositionState.CLOSED,
    PositionStatus.STOPPED_OUT: PositionState.STOPPED_OUT,
    PositionStatus.TP_HIT: PositionState.TP_HIT,
    PositionStatus.FORCE_CLOSED: PositionState.CLOSED,
}

INITIAL_EQUITY = 10000.0


# ---------------------------------------------------------------------------
# Time helpers
# ---------------------------------------------------------------------------

def _aware(dt: Optional[datetime]) -> datetime:
    if dt is None:
        return datetime.now(timezone.utc)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _naive_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is not None:
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def _to_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


# ---------------------------------------------------------------------------
# Lighter public market data client
# ---------------------------------------------------------------------------

class LighterMarketClient:
    """Async client for Lighter public REST endpoints (markets + candles)."""

    def __init__(self, network: str = "mainnet", concurrency: int = 4):
        self.network = (network or "mainnet").lower()
        host = LIGHTER_HOSTS.get(self.network, LIGHTER_HOSTS["mainnet"])
        self.base_url = f"https://{host}/api/v1"
        self._sem = asyncio.Semaphore(max(1, concurrency))
        self._details: List[dict] = []
        self._details_at: float = 0.0
        self._by_symbol: Dict[str, dict] = {}

    async def _get(self, client: httpx.AsyncClient, path: str, params: Optional[dict] = None, attempts: int = 3) -> dict:
        last_exc: Optional[Exception] = None
        for attempt in range(attempts):
            try:
                async with self._sem:
                    resp = await client.get(self.base_url + path, params=params)
                resp.raise_for_status()
                data = resp.json()
                code = data.get("code")
                if code not in (200, None):
                    raise ValueError(f"Lighter API error code={code} message={data.get('message')}")
                return data
            except Exception as exc:  # noqa: BLE001
                last_exc = exc
                if attempt < attempts - 1:
                    await asyncio.sleep(1.0 * (attempt + 1))
        assert last_exc is not None
        raise last_exc

    async def get_details(self, client: httpx.AsyncClient, max_age: float = 5.0) -> List[dict]:
        """Return orderBookDetails (cached briefly; also used for mark prices)."""
        now = time.time()
        if self._details and now - self._details_at < max_age:
            return self._details
        data = await self._get(client, "/orderBookDetails")
        details = data.get("order_book_details", []) or []
        self._details = details
        self._details_at = now
        self._by_symbol = {
            str(m.get("symbol", "")).upper(): m
            for m in details
            if m.get("symbol")
        }
        return details

    def market_id_for(self, symbol: str) -> Optional[int]:
        market = self._by_symbol.get(symbol.upper())
        if not market:
            return None
        try:
            return int(market.get("market_id"))
        except (TypeError, ValueError):
            return None

    def mark_prices(self) -> Dict[str, float]:
        prices: Dict[str, float] = {}
        for symbol, market in self._by_symbol.items():
            price = _to_float(market.get("last_trade_price"))
            if price > 0:
                prices[symbol] = price
        return prices

    def ranked_symbols(self, min_volume: Optional[float] = None) -> List[str]:
        """Active perpetual markets sorted by 24h quote volume descending."""
        rows: List[Tuple[float, str]] = []
        for symbol, market in self._by_symbol.items():
            if market.get("status") not in (None, "active"):
                continue
            if market.get("market_type") not in (None, "perp"):
                continue
            volume = _to_float(market.get("daily_quote_token_volume"))
            if min_volume is not None and volume < min_volume:
                continue
            rows.append((volume, symbol))
        rows.sort(key=lambda item: item[0], reverse=True)
        return [symbol for _, symbol in rows]

    async def fetch_candles(
        self,
        client: httpx.AsyncClient,
        symbol: str,
        resolution: str,
        count_back: int,
        now_ts: float,
    ) -> pd.DataFrame:
        """Fetch closed candles for a symbol as an engine-compatible DataFrame."""
        market_id = self.market_id_for(symbol)
        if market_id is None:
            return pd.DataFrame()

        tf_minutes = 15 if resolution == "15m" else 5
        tf_seconds = tf_minutes * 60
        params = {
            "market_id": market_id,
            "resolution": resolution,
            "start_timestamp": int(now_ts - (count_back + 2) * tf_seconds),
            "end_timestamp": int(now_ts + 60),
            "count_back": int(count_back),
        }
        data = await self._get(client, "/candles", params=params)
        return self._candles_to_df(data.get("c") or [], tf_minutes, now_ts)

    @staticmethod
    def _candles_to_df(candles: List[dict], tf_minutes: int, now_ts: float) -> pd.DataFrame:
        tf_ms = tf_minutes * 60_000
        cutoff_ms = now_ts * 1000
        rows = []
        for candle in candles:
            ts = candle.get("t")
            if ts is None:
                continue
            ts = float(ts)
            # Keep only closed candles (the in-progress candle has close_time > now)
            if ts + tf_ms > cutoff_ms:
                continue
            close = candle.get("c")
            if close is None:
                continue
            rows.append(
                {
                    "timestamp": ts,
                    "open": candle.get("o"),
                    "high": candle.get("h"),
                    "low": candle.get("l"),
                    "close": close,
                    "volume": candle.get("v") or 0.0,
                }
            )
        if not rows:
            return pd.DataFrame()

        df = pd.DataFrame(rows).drop_duplicates(subset=["timestamp"]).sort_values("timestamp")
        df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms", utc=True)
        df = df.set_index("timestamp")
        df.index.name = "time"
        df = df[["open", "high", "low", "close", "volume"]].astype(float)
        df["close_time"] = df.index + pd.Timedelta(minutes=tf_minutes)
        return df


# ---------------------------------------------------------------------------
# Config / mapping helpers
# ---------------------------------------------------------------------------

def build_engine_settings(config: BotConfig) -> EngineSettings:
    """Build an engine Settings instance from a BotConfig."""
    values = {
        "LIGHTER_LIVE_TRADING": "false",
        "LIGHTER_NETWORK": str(config.network or "mainnet"),
        "LIGHTER_TRADE_USD": str(config.trade_usd),
        "LIGHTER_LEVERAGE": str(config.leverage),
        "LIGHTER_MARGIN_MODE": str(config.margin_mode or "cross"),
        "LIGHTER_SLIPPAGE": str(config.slippage),
        "TP_PCT": str(config.tp_pct),
        "ATR_SL_MULTIPLIER": str(config.atr_sl_multiplier),
        "MAX_OPEN_TRADE": str(config.max_open_trades),
        "MAX_DAILY_LOSS_USDC": str(config.max_daily_loss_usd),
        "COOLDOWN_MINUTES": str(config.cooldown_minutes),
        "TRAILING_STOP_ENABLED": str(bool(config.trailing_enabled)).lower(),
        "TRAILING_ACTIVATION_PCT": str(config.trailing_activation_pct),
        "TRAILING_DISTANCE_PCT": str(config.trailing_distance_pct),
        "TRAILING_POLL_SECONDS": str(config.trailing_poll_seconds or 10.0),
        "PROTECTION_RECOVERY_SL_PCT": str(config.recovery_sl_pct),
        "SCAN_INTERVAL_MINUTES": str(max(1, int(config.scan_interval_minutes or 5))),
        "SCAN_WARMUP_BARS": str(max(50, int(config.warmup_bars or 150))),
        "MAX_CONCURRENT_WORKERS": str(max(1, int(config.workers or 8))),
        "SYMBOL_QTA": str(max(1, int(config.symbol_qta or 30))),
        "MIN_24H_VOLUME": str(config.min_volume or ""),
        "WATCHLIST": ",".join(config.watchlist or []),
    }
    return EngineSettings(values=values)


def _manager_overrides(config: BotConfig) -> Dict[str, Any]:
    overrides: Dict[str, Any] = {
        "atr_sl_multiplier": float(config.atr_sl_multiplier),
        "tp_pct": float(config.tp_pct),
        "trailing_enabled": bool(config.trailing_enabled),
        "trailing_activation_pct": float(config.trailing_activation_pct),
        "trailing_distance_pct": float(config.trailing_distance_pct),
        "recovery_sl_pct": float(config.recovery_sl_pct),
        "max_concurrent_positions": int(config.max_open_trades),
        "max_daily_loss_usd": float(config.max_daily_loss_usd),
        "max_correlation_exposure": float(config.max_correlation_exposure or 0.5),
    }
    levels = [float(x) for x in (config.partial_tp_levels or []) if x is not None]
    sizes = [float(x) for x in (config.partial_tp_sizes or []) if x is not None]
    if config.partial_tp_enabled and levels:
        if len(sizes) != len(levels) or sum(sizes) <= 0:
            sizes = [1.0 / len(levels)] * len(levels)
        overrides["partial_tp_levels"] = levels
        overrides["partial_tp_sizes"] = sizes
    return overrides


def _status_from_engine(ep: EnginePosition) -> PositionStatus:
    if ep.state == PositionState.STOPPED_OUT:
        return PositionStatus.STOPPED_OUT
    if ep.state == PositionState.TP_HIT:
        return PositionStatus.TP_HIT
    if ep.state == PositionState.CLOSED:
        if ep.exit_reason == "force_close":
            return PositionStatus.FORCE_CLOSED
        return PositionStatus.CLOSED
    if ep.state == PositionState.PARTIAL_EXIT:
        return PositionStatus.PARTIAL_EXIT
    if ep.state == PositionState.TRAILING:
        return PositionStatus.TRAILING
    if ep.state == PositionState.RECOVERY:
        return PositionStatus.RECOVERY
    if ep.recovery_mode:
        return PositionStatus.RECOVERY
    if ep.trailing_activated:
        return PositionStatus.TRAILING
    if ep.current_quantity < ep.quantity - 1e-12:
        return PositionStatus.PARTIAL_EXIT
    return PositionStatus.OPEN


def _trade_type_for_fill(fill_reason: str, ep: EnginePosition) -> TradeType:
    reason = fill_reason or ""
    if reason.startswith("partial_tp"):
        return TradeType.PARTIAL_TP
    if reason == "stop_loss":
        if ep.trailing_activated:
            return TradeType.TRAILING_STOP
        if ep.recovery_mode:
            return TradeType.RECOVERY_STOP
        return TradeType.STOP_LOSS
    if reason == "force_close":
        return TradeType.FORCE_CLOSE
    return TradeType.EXIT


def _hydrate_engine_position(db_pos: DBPosition) -> EnginePosition:
    ep = EnginePosition(
        id=db_pos.uuid,
        symbol=db_pos.symbol,
        side="LONG" if db_pos.side == PositionSide.LONG else "SHORT",
        entry_time=_aware(db_pos.entry_time),
        entry_price=db_pos.entry_price,
        quantity=db_pos.quantity,
        notional=db_pos.notional,
        leverage=float(db_pos.leverage),
        initial_stop=db_pos.initial_stop,
        initial_tp=db_pos.initial_tp,
        risk_usd=db_pos.risk_usd,
        risk_r=db_pos.risk_r,
    )
    # Position.__post_init__ resets mutable fields, so restore persisted state afterwards.
    ep.state = STATE_FROM_STATUS.get(db_pos.status, PositionState.OPEN)
    ep.current_quantity = db_pos.current_quantity
    ep.remaining_quantity = db_pos.remaining_quantity
    ep.current_stop = db_pos.current_stop
    ep.trailing_activated = bool(db_pos.trailing_activated)
    ep.trailing_high = db_pos.trailing_high or db_pos.entry_price
    ep.recovery_mode = bool(db_pos.recovery_mode)
    ep.realized_pnl = db_pos.realized_pnl
    ep.unrealized_pnl = db_pos.unrealized_pnl
    ep.total_fees = db_pos.total_fees
    ep.funding_paid = db_pos.funding_paid
    ep.max_favorable_pct = db_pos.max_favorable_pct
    ep.max_adverse_pct = db_pos.max_adverse_pct
    ep.exit_price = db_pos.exit_price
    ep.exit_reason = db_pos.exit_reason or ""
    ep.exit_time = _aware(db_pos.exit_time) if db_pos.exit_time else None

    levels: List[float] = []
    for item in (db_pos.partial_tp_levels_hit or []):
        value = item.get("level_pct", item.get("level")) if isinstance(item, dict) else item
        try:
            if value is not None:
                levels.append(float(value))
        except (TypeError, ValueError):
            continue
    ep.partial_tp_levels = levels
    return ep


def _build_manager(config: BotConfig, settings: EngineSettings, db_positions: List[DBPosition], daily_pnl: float):
    manager = create_position_manager(settings, _manager_overrides(config))
    manager.daily_pnl = daily_pnl
    manager.daily_reset_date = datetime.utcnow().date()
    for db_pos in db_positions:
        ep = _hydrate_engine_position(db_pos)
        manager.positions[ep.id] = ep
    return manager


def _apply_engine_position(db_pos: DBPosition, ep: EnginePosition) -> None:
    db_pos.status = _status_from_engine(ep)
    db_pos.current_quantity = ep.current_quantity
    db_pos.remaining_quantity = ep.remaining_quantity
    db_pos.current_stop = ep.current_stop
    db_pos.trailing_activated = ep.trailing_activated
    db_pos.trailing_high = ep.trailing_high
    db_pos.recovery_mode = ep.recovery_mode
    db_pos.realized_pnl = ep.realized_pnl
    db_pos.unrealized_pnl = ep.unrealized_pnl
    db_pos.total_fees = ep.total_fees
    db_pos.funding_paid = ep.funding_paid
    db_pos.max_favorable_pct = ep.max_favorable_pct
    db_pos.max_adverse_pct = ep.max_adverse_pct
    if ep.is_closed:
        db_pos.exit_price = ep.exit_price
        db_pos.exit_reason = ep.exit_reason or None
        db_pos.exit_time = _naive_utc(ep.exit_time)
    db_pos.updated_at = datetime.utcnow()


def _build_exit_trade(
    db_pos: DBPosition,
    ep: EnginePosition,
    fill: Any,
    trade_type: TradeType,
) -> Trade:
    if db_pos.side == PositionSide.LONG:
        gross = (fill.price - db_pos.entry_price) * fill.quantity
    else:
        gross = (db_pos.entry_price - fill.price) * fill.quantity
    net = gross - fill.fee
    ts = _naive_utc(fill.timestamp)
    return Trade(
        owner_id=db_pos.owner_id,
        position_id=db_pos.id,
        symbol=db_pos.symbol,
        side=TradeSide.SELL if fill.side == "sell" else TradeSide.BUY,
        trade_type=trade_type,
        status=TradeStatus.FILLED,
        price=fill.price,
        quantity=fill.quantity,
        filled_quantity=fill.quantity,
        remaining_quantity=0.0,
        fee=fill.fee,
        fee_asset="USDC",
        pnl=net,
        pnl_r=(net / ep.risk_usd) if ep.risk_usd > 0 else 0.0,
        created_at=ts or datetime.utcnow(),
        filled_at=ts,
        updated_at=datetime.utcnow(),
    )


def _build_entry_trade(db_pos: DBPosition, ep: EnginePosition) -> Trade:
    ts = _naive_utc(ep.entry_time) or datetime.utcnow()
    return Trade(
        owner_id=db_pos.owner_id,
        position_id=db_pos.id,
        symbol=db_pos.symbol,
        side=TradeSide.BUY if ep.side == "LONG" else TradeSide.SELL,
        trade_type=TradeType.ENTRY,
        status=TradeStatus.FILLED,
        price=ep.entry_price,
        quantity=ep.quantity,
        filled_quantity=ep.quantity,
        remaining_quantity=0.0,
        fee=ep.total_fees,
        fee_asset="USDC",
        pnl=0.0,
        pnl_r=0.0,
        created_at=ts,
        filled_at=ts,
        updated_at=ts,
    )


def _position_payload(db_pos: DBPosition, current_price: Optional[float] = None) -> dict:
    open_pnl = 0.0
    if current_price and db_pos.remaining_quantity:
        if db_pos.side == PositionSide.LONG:
            open_pnl = (current_price - db_pos.entry_price) * db_pos.remaining_quantity
        else:
            open_pnl = (db_pos.entry_price - current_price) * db_pos.remaining_quantity
    unrealized_pnl = open_pnl if current_price else float(db_pos.unrealized_pnl or 0.0)
    total_pnl = db_pos.net_realized_pnl + unrealized_pnl
    pnl_pct = (total_pnl / db_pos.notional * 100) if db_pos.notional else 0.0
    payload = PositionSummary(
        id=db_pos.id,
        uuid=db_pos.uuid,
        bot_config_id=db_pos.bot_config_id,
        symbol=db_pos.symbol,
        side=db_pos.side,
        status=db_pos.status,
        entry_price=db_pos.entry_price,
        current_price=current_price,
        quantity=db_pos.quantity,
        remaining_quantity=db_pos.remaining_quantity,
        notional=db_pos.notional,
        leverage=db_pos.leverage,
        unrealized_pnl=unrealized_pnl,
        realized_pnl=db_pos.realized_pnl,
        entry_fee=db_pos.entry_fee,
        total_pnl=total_pnl,
        pnl_pct=pnl_pct,
        current_stop=db_pos.current_stop,
        trailing_activated=db_pos.trailing_activated,
        entry_time=db_pos.entry_time,
        exit_time=db_pos.exit_time,
    )
    return payload.model_dump(mode="json")


async def _broadcast_position(db_pos: DBPosition, current_price: Optional[float], event: str = "update") -> None:
    try:
        payload = _position_payload(db_pos, current_price)
        if event == "opened":
            await ws_manager.send_position_opened(db_pos.owner_id, payload)
        elif event == "closed":
            await ws_manager.send_position_closed(db_pos.owner_id, payload)
        else:
            await ws_manager.send_position_update(db_pos.owner_id, payload)
    except Exception:  # noqa: BLE001
        logger.debug("Position WS broadcast failed", exc_info=True)


async def _broadcast_trade(trade: Trade) -> None:
    try:
        payload = TradeResponse.model_validate(trade).model_dump(mode="json")
        await ws_manager.send_trade_update(trade.owner_id, payload)
    except Exception:  # noqa: BLE001
        logger.debug("Trade WS broadcast failed", exc_info=True)


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------

class PaperBotRunner:
    """Background loop for one active paper bot configuration."""

    def __init__(self, bot_config_id: int):
        self.bot_config_id = bot_config_id
        self._task: Optional[asyncio.Task] = None
        self._stopping = False
        self._client = LighterMarketClient()
        self._candles_cache: Dict[str, Tuple[pd.DataFrame, pd.DataFrame]] = {}
        self._mark_prices: Dict[str, float] = {}
        self._last_scan_at: float = 0.0
        self._last_universe: List[str] = []

    # ---- lifecycle ----
    def start(self) -> None:
        if self._task and not self._task.done():
            return
        self._stopping = False
        self._task = asyncio.create_task(self.run(), name=f"paper-bot-{self.bot_config_id}")

    async def stop(self) -> None:
        self._stopping = True
        task = self._task
        self._task = None
        if task and not task.done():
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
            except Exception:  # noqa: BLE001
                logger.debug("Paper bot task ended with error during stop", exc_info=True)

    def is_running(self) -> bool:
        return bool(self._task and not self._task.done())

    # ---- main loop ----
    async def run(self) -> None:
        logger.info("Paper bot %s runner started", self.bot_config_id)
        async with httpx.AsyncClient(timeout=20.0, headers={"User-Agent": "lighter-saas-paper/1.0"}) as client:
            try:
                while not self._stopping:
                    try:
                        config = await self._load_config()
                        if not config or not config.is_active:
                            logger.info("Paper bot %s inactive or missing; stopping runner", self.bot_config_id)
                            break

                        poll_seconds = max(2.0, min(float(config.trailing_poll_seconds or 10.0), 30.0))
                        scan_interval = max(1, int(config.scan_interval_minutes or 5)) * 60

                        # 1) Refresh market details + mark prices
                        try:
                            await self._client.get_details(client, max_age=4.0)
                            self._mark_prices.update(self._client.mark_prices())
                        except Exception as exc:  # noqa: BLE001
                            logger.warning("Paper bot %s market details refresh failed: %s", self.bot_config_id, exc)

                        # 2) Manage existing open positions with live mark prices
                        try:
                            await self._update_open_positions(config)
                        except Exception as exc:  # noqa: BLE001
                            logger.exception("Paper bot %s position update failed: %s", self.bot_config_id, exc)

                        # 3) Scan the whole universe on cadence (immediately on first loop)
                        now = time.time()
                        if self._last_scan_at == 0.0 or now - self._last_scan_at >= scan_interval:
                            self._last_scan_at = now
                            try:
                                await self._scan_once(client, config)
                            except Exception as exc:  # noqa: BLE001
                                logger.exception("Paper bot %s scan failed: %s", self.bot_config_id, exc)

                        # Sleep in small slices so stop() is responsive
                        deadline = time.time() + poll_seconds
                        while not self._stopping and time.time() < deadline:
                            await asyncio.sleep(min(1.0, max(0.0, deadline - time.time())))
                    except asyncio.CancelledError:
                        raise
                    except Exception as exc:  # noqa: BLE001
                        logger.exception("Paper bot %s loop error: %s", self.bot_config_id, exc)
                        await asyncio.sleep(10)
            except asyncio.CancelledError:
                logger.info("Paper bot %s runner cancelled", self.bot_config_id)
                raise
            finally:
                logger.info("Paper bot %s runner stopped", self.bot_config_id)

    async def _load_config(self) -> Optional[BotConfig]:
        async with async_session_maker() as session:
            config = await session.get(BotConfig, self.bot_config_id)
            if config is not None:
                session.expunge(config)
            return config

    # ---- open position management ----
    async def _update_open_positions(self, config: BotConfig) -> None:
        settings = build_engine_settings(config)
        async with async_session_maker() as session:
            result = await session.execute(
                select(DBPosition).where(
                    and_(
                        DBPosition.bot_config_id == config.id,
                        DBPosition.status.in_(OPEN_STATUSES),
                    )
                )
            )
            db_positions = list(result.scalars().all())
            if not db_positions:
                return

            daily_pnl = await self._daily_pnl(session, config.id)
            manager = _build_manager(config, settings, db_positions, daily_pnl)

            prices: Dict[str, float] = {}
            for db_pos in db_positions:
                price = self._mark_prices.get(db_pos.symbol)
                if price is None:
                    cached = self._candles_cache.get(db_pos.symbol)
                    if cached and not cached[0].empty:
                        price = float(cached[0]["close"].iloc[-1])
                if price is not None:
                    prices[db_pos.symbol] = price

            now_aware = datetime.now(timezone.utc)
            eng_by_uuid = {db_pos.uuid: manager.positions.get(db_pos.uuid) for db_pos in db_positions}
            manager.update_positions(now_aware, prices)

            changed: List[Tuple[DBPosition, EnginePosition, List[Any]]] = []
            for db_pos in db_positions:
                ep = eng_by_uuid.get(db_pos.uuid)
                if ep is None:
                    continue
                new_fills = list(ep.partial_exits)  # hydrated engine positions start with []
                _apply_engine_position(db_pos, ep)
                changed.append((db_pos, ep, new_fills))

            new_trades: List[Trade] = []
            for db_pos, ep, new_fills in changed:
                records = []
                for fill in new_fills:
                    trade_type = _trade_type_for_fill(fill.exit_reason, ep)
                    trade = _build_exit_trade(db_pos, ep, fill, trade_type)
                    session.add(trade)
                    new_trades.append(trade)
                    if db_pos.side == PositionSide.LONG:
                        gross = (fill.price - db_pos.entry_price) * fill.quantity
                    else:
                        gross = (db_pos.entry_price - fill.price) * fill.quantity
                    records.append(
                        {
                            "price": fill.price,
                            "quantity": fill.quantity,
                            "pnl": gross - fill.fee,
                            "fee": fill.fee,
                            "reason": fill.exit_reason,
                            "timestamp": (_naive_utc(fill.timestamp) or datetime.utcnow()).isoformat(),
                        }
                    )
                    if trade_type == TradeType.PARTIAL_TP:
                        level = None
                        reason = fill.exit_reason or ""
                        if reason.startswith("partial_tp_"):
                            try:
                                level = float(reason.replace("partial_tp_", "").replace("%", "")) / 100.0
                            except ValueError:
                                level = ep.partial_tp_levels[-1] if ep.partial_tp_levels else None
                        hit = list(db_pos.partial_tp_levels_hit or [])
                        hit.append(
                            {
                                "level_pct": level if level is not None else 0.0,
                                "exit_price": fill.price,
                                "quantity": fill.quantity,
                                "timestamp": (_naive_utc(fill.timestamp) or datetime.utcnow()).isoformat(),
                            }
                        )
                        db_pos.partial_tp_levels_hit = hit
                if records:
                    db_pos.partial_exits = list(db_pos.partial_exits or []) + records

            await session.flush()
            await session.commit()

            for db_pos, ep, new_fills in changed:
                price = prices.get(db_pos.symbol)
                if ep.is_closed and new_fills:
                    logger.info(
                        "PAPER EXIT: bot=%s %s %s @ %.6f reason=%s net_pnl=%.4f",
                        self.bot_config_id, db_pos.symbol, ep.side, ep.exit_price or 0.0,
                        ep.exit_reason, ep.net_pnl,
                    )
                    await _broadcast_position(db_pos, price, "closed")
                else:
                    await _broadcast_position(db_pos, price, "update")
            for trade in new_trades:
                await _broadcast_trade(trade)
                logger.info(
                    "PAPER FILL: bot=%s position=%s %s %s qty=%.6f @ %.6f pnl=%.4f",
                    self.bot_config_id, trade.position_id, trade.symbol, trade.trade_type.value,
                    trade.quantity, trade.price, trade.pnl,
                )

    async def _daily_pnl(self, session, bot_config_id: int) -> float:
        today = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        result = await session.execute(
            select(func.coalesce(func.sum(DBPosition.realized_pnl), 0.0)).where(
                and_(
                    DBPosition.bot_config_id == bot_config_id,
                    DBPosition.exit_time.is_not(None),
                    DBPosition.exit_time >= today,
                )
            )
        )
        return float(result.scalar_one() or 0.0)

    # ---- signal scanning ----
    async def _select_universe(self, config: BotConfig) -> List[str]:
        if config.watchlist:
            raw = [str(s).strip().upper() for s in config.watchlist if str(s).strip()]
            limit = max(1, int(config.symbol_qta or len(raw)))
            return raw[:limit]

        min_volume: Optional[float] = None
        if config.min_volume:
            try:
                min_volume = parse_volume_threshold(config.min_volume)
            except ValueError:
                min_volume = None
        ranked = self._client.ranked_symbols(min_volume)
        limit = max(1, int(config.symbol_qta or 30))
        return ranked[:limit]

    async def _fetch_all_candles(self, client: httpx.AsyncClient, symbols: List[str], config: BotConfig) -> None:
        now_ts = time.time()
        bars_5m = min(500, max(int(config.warmup_bars or 150) + 50, 200))
        bars_15m = min(500, max(int((config.warmup_bars or 150) / 3) + 50, 100))

        async def fetch_one(symbol: str, resolution: str, count_back: int) -> Tuple[str, str, pd.DataFrame]:
            try:
                df = await self._client.fetch_candles(client, symbol, resolution, count_back, now_ts)
                return symbol, resolution, df
            except Exception as exc:  # noqa: BLE001
                logger.warning("Candle fetch failed for %s %s: %s", symbol, resolution, exc)
                return symbol, resolution, pd.DataFrame()

        tasks = []
        for symbol in symbols:
            tasks.append(fetch_one(symbol, "5m", bars_5m))
            tasks.append(fetch_one(symbol, "15m", bars_15m))
        results = await asyncio.gather(*tasks)

        fresh: Dict[str, Dict[str, pd.DataFrame]] = {}
        for symbol, resolution, df in results:
            fresh.setdefault(symbol, {})[resolution] = df
        for symbol, frames in fresh.items():
            df5 = frames.get("5m", pd.DataFrame())
            df15 = frames.get("15m", pd.DataFrame())
            self._candles_cache[symbol] = (df5, df15)
            if not df5.empty:
                last_close = float(df5["close"].iloc[-1])
                if last_close > 0:
                    self._mark_prices[symbol] = last_close

    async def _seed_cooldowns(self, session, config: BotConfig, generator: SignalGenerator, cooldown_minutes: int) -> None:
        cutoff = datetime.utcnow() - timedelta(minutes=max(1, cooldown_minutes))
        result = await session.execute(
            select(Trade.symbol, Trade.side, func.max(Trade.created_at))
            .join(DBPosition, Trade.position_id == DBPosition.id)
            .where(
                and_(
                    DBPosition.bot_config_id == config.id,
                    Trade.trade_type == TradeType.ENTRY,
                    Trade.created_at >= cutoff,
                )
            )
            .group_by(Trade.symbol, Trade.side)
        )
        for symbol, side, ts in result.all():
            if ts is None:
                continue
            engine_side = "LONG" if side == TradeSide.BUY else "SHORT"
            generator.cooldowns[(symbol, engine_side)] = _aware(ts).timestamp()

    async def _compute_equity(self, session, bot_config_id: int) -> float:
        result = await session.execute(
            select(func.coalesce(func.sum(DBPosition.realized_pnl), 0.0)).where(
                DBPosition.bot_config_id == bot_config_id
            )
        )
        return INITIAL_EQUITY + float(result.scalar_one() or 0.0)

    async def _scan_once(self, client: httpx.AsyncClient, config: BotConfig) -> None:
        symbols = await self._select_universe(config)
        if not symbols:
            logger.warning("Paper bot %s has no symbols in universe", self.bot_config_id)
            return
        self._last_universe = symbols
        await self._fetch_all_candles(client, symbols, config)

        settings = build_engine_settings(config)
        generator = SignalGenerator(settings)
        now_ts = time.time()
        now_aware = datetime.now(timezone.utc)
        now_naive = _naive_utc(now_aware)

        async with async_session_maker() as session:
            fresh_config = await session.get(BotConfig, self.bot_config_id)
            if not fresh_config or not fresh_config.is_active:
                return

            await self._seed_cooldowns(session, fresh_config, generator, int(fresh_config.cooldown_minutes or 30))

            result = await session.execute(
                select(DBPosition).where(
                    and_(
                        DBPosition.bot_config_id == fresh_config.id,
                        DBPosition.status.in_(OPEN_STATUSES),
                    )
                )
            )
            db_positions = list(result.scalars().all())
            daily_pnl = await self._daily_pnl(session, fresh_config.id)
            manager = _build_manager(fresh_config, settings, db_positions, daily_pnl)
            equity = await self._compute_equity(session, fresh_config.id)

            opened = 0
            evaluated = 0
            for symbol in symbols:
                cached = self._candles_cache.get(symbol)
                if not cached:
                    continue
                df5, df15 = cached
                if df5.empty or df15.empty or len(df5) < 30 or len(df15) < 15:
                    continue
                evaluated += 1
                try:
                    raw_signal = generator.analyze_token(symbol, df5, df15, now=now_ts)
                except Exception as exc:  # noqa: BLE001
                    logger.warning("Signal analysis failed for %s: %s", symbol, exc)
                    continue
                if raw_signal is None:
                    continue
                if not generator.check_cooldown(symbol, raw_signal.side, now=now_ts):
                    continue
                try:
                    atr_percentile = generator.calculate_atr_percentile(df5)
                except Exception:  # noqa: BLE001
                    atr_percentile = 0.5
                signal = generator.make_signal(raw_signal, equity, atr_percentile)
                if signal.quantity <= 0 or signal.notional <= 0:
                    continue
                can_open, reason = manager.can_open_position(now_aware, signal.notional)
                if not can_open:
                    logger.debug("Paper bot %s skip %s %s: %s", self.bot_config_id, symbol, signal.side, reason)
                    continue

                ep = manager.open_position(
                    symbol=signal.coin,
                    side=signal.side,
                    entry_price=signal.price,
                    quantity=signal.quantity,
                    notional=signal.notional,
                    leverage=settings.leverage,
                    atr=raw_signal.atr,
                    timestamp=now_aware,
                    risk_usd=signal.risk_usd,
                )

                db_pos = DBPosition(
                    owner_id=fresh_config.owner_id,
                    bot_config_id=fresh_config.id,
                    symbol=ep.symbol,
                    side=PositionSide.LONG if ep.side == "LONG" else PositionSide.SHORT,
                    entry_price=ep.entry_price,
                    quantity=ep.quantity,
                    notional=ep.notional,
                    leverage=int(round(ep.leverage)),
                    initial_stop=ep.initial_stop,
                    initial_tp=ep.initial_tp,
                    risk_usd=ep.risk_usd,
                    risk_r=ep.risk_r,
                    status=PositionStatus.OPEN,
                    current_quantity=ep.current_quantity,
                    remaining_quantity=ep.remaining_quantity,
                    current_stop=ep.current_stop,
                    trailing_activated=False,
                    trailing_high=ep.trailing_high,
                    recovery_mode=False,
                    realized_pnl=0.0,
                    unrealized_pnl=0.0,
                    total_fees=ep.total_fees,
                    funding_paid=0.0,
                    max_favorable_pct=0.0,
                    max_adverse_pct=0.0,
                    entry_time=now_naive,
                    partial_exits=[],
                    partial_tp_levels_hit=[],
                )
                session.add(db_pos)
                await session.flush()

                # Re-key the engine position under the DB uuid so later cycles match it.
                manager.positions.pop(ep.id, None)
                ep.id = db_pos.uuid
                manager.positions[ep.id] = ep

                entry_trade = _build_entry_trade(db_pos, ep)
                session.add(entry_trade)
                await session.flush()
                await session.commit()

                generator.set_cooldown(symbol, raw_signal.side, now=now_ts)
                opened += 1
                logger.info(
                    "PAPER ENTRY: bot=%s %s %s @ %.6f qty=%.6f notional=%.2f SL=%.6f TP=%.6f R=%.2f",
                    self.bot_config_id, ep.symbol, ep.side, ep.entry_price, ep.quantity,
                    ep.notional, ep.initial_stop, ep.initial_tp, ep.risk_usd,
                )
                await _broadcast_position(db_pos, signal.price, "opened")
                await _broadcast_trade(entry_trade)

            logger.info(
                "Paper bot %s scan complete: universe=%d evaluated=%d opened=%d open_positions=%d",
                self.bot_config_id, len(symbols), evaluated, opened,
                sum(1 for p in manager.positions.values() if p.is_open),
            )


# ---------------------------------------------------------------------------
# Manager (singleton)
# ---------------------------------------------------------------------------

class PaperTradingManager:
    def __init__(self) -> None:
        self._runners: Dict[int, PaperBotRunner] = {}
        self._lock = asyncio.Lock()
        self.mark_prices: Dict[str, float] = {}

    async def start_bot(self, bot_config_id: int) -> bool:
        async with self._lock:
            existing = self._runners.get(bot_config_id)
            if existing and existing.is_running():
                return True
            async with async_session_maker() as session:
                config = await session.get(BotConfig, bot_config_id)
                if not config or (config.is_live and not config.is_paper):
                    return False
            runner = PaperBotRunner(bot_config_id)
            self._runners[bot_config_id] = runner
            runner.start()
            return True

    async def stop_bot(self, bot_config_id: int) -> bool:
        async with self._lock:
            runner = self._runners.pop(bot_config_id, None)
        if not runner:
            return False
        await runner.stop()
        return True

    def is_running(self, bot_config_id: int) -> bool:
        runner = self._runners.get(bot_config_id)
        return bool(runner and runner.is_running())

    async def resume_active_bots(self) -> int:
        started = 0
        async with async_session_maker() as session:
            result = await session.execute(
                select(BotConfig.id).where(
                    and_(BotConfig.is_active == True, BotConfig.is_paper == True)  # noqa: E712
                )
            )
            ids = [row[0] for row in result.all()]
        for bot_config_id in ids:
            if await self.start_bot(bot_config_id):
                started += 1
        logger.info("Resumed %d active paper bots", started)
        return started

    async def stop_all(self) -> None:
        for bot_config_id in list(self._runners.keys()):
            await self.stop_bot(bot_config_id)

    def get_mark_price(self, symbol: str) -> Optional[float]:
        runner_price = None
        for runner in self._runners.values():
            price = runner._mark_prices.get(symbol.upper())
            if price:
                runner_price = price
                break
        return self.mark_prices.get(symbol.upper()) or runner_price

    def get_last_universe(self, bot_config_id: int) -> List[str]:
        runner = self._runners.get(bot_config_id)
        return list(runner._last_universe) if runner else []


paper_trader_manager = PaperTradingManager()


async def fetch_live_mark_price(symbol: str, network: str = "mainnet") -> Optional[float]:
    """Fetch the latest mark price for one symbol from Lighter."""
    client = LighterMarketClient(network)
    try:
        async with httpx.AsyncClient(timeout=10.0) as http_client:
            await client.get_details(http_client, max_age=0.0)
            return client.mark_prices().get(symbol.upper())
    except Exception:  # noqa: BLE001
        logger.warning("Failed to fetch live mark price for %s", symbol, exc_info=True)
        return None
