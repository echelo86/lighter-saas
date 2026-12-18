"""Scanner compatibility module.

Live scanning/execution is handled by ``services.paper_trader`` which runs
active paper bots as asyncio tasks inside the FastAPI process. This module
keeps the legacy ``ScannerService``/``BotRunnerService`` names importable
(e.g. for Celery task discovery) without the old hardcoded repository path.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from models.bot_config import BotConfig
from services.market_data import MarketDataService
from services.paper_trader import paper_trader_manager

logger = logging.getLogger(__name__)


class ScannerService:
    """Thin wrapper around the live paper trader for a given database session."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.market_service = MarketDataService(db)

    async def scan_symbol(self, bot_config: BotConfig, symbol: str, timeframe: str = "5m") -> Optional[Dict[str, Any]]:
        # Deferred imports to keep module import cheap
        import time
        import httpx
        from services.paper_trader import LighterMarketClient, build_engine_settings
        from engine.signals import SignalGenerator

        market_client = LighterMarketClient(bot_config.network)
        now_ts = time.time()
        async with httpx.AsyncClient(timeout=20.0) as http_client:
            await market_client.get_details(http_client, max_age=60.0)
            df5 = await market_client.fetch_candles(http_client, symbol, "5m", 200, now_ts)
            df15 = await market_client.fetch_candles(http_client, symbol, "15m", 100, now_ts)
        if df5.empty or df15.empty:
            return None
        generator = SignalGenerator(build_engine_settings(bot_config))
        raw = generator.analyze_token(symbol, df5, df15)
        if raw is None:
            return None
        return {
            "symbol": raw.coin,
            "timeframe": timeframe,
            "timestamp": df5.index[-1].isoformat(),
            "close": raw.price,
            "signal": raw.side.lower(),
            "atr": raw.atr,
        }

    async def scan_watchlist(self, bot_config: BotConfig, timeframe: str = "5m") -> List[Dict[str, Any]]:
        symbols = list(bot_config.watchlist or [])[: max(1, bot_config.symbol_qta or 30)]
        results: List[Dict[str, Any]] = []
        for symbol in symbols:
            try:
                signal = await self.scan_symbol(bot_config, str(symbol).upper(), timeframe)
                if signal:
                    results.append(signal)
            except Exception as exc:  # noqa: BLE001
                logger.error("Error scanning %s: %s", symbol, exc)
        return results

    async def run_single_scan(self, bot_config_id: int) -> List[Dict[str, Any]]:
        bot_config = await self.db.get(BotConfig, bot_config_id)
        if not bot_config or not bot_config.is_active:
            return []
        return await self.scan_watchlist(bot_config, "5m")


class BotRunnerService:
    """Compatibility facade delegating to the live paper trading manager."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def start_bot(self, bot_config_id: int) -> bool:
        config = await self.db.get(BotConfig, bot_config_id)
        if not config:
            return False
        config.is_active = True
        config.last_started_at = datetime.utcnow()
        await self.db.commit()
        return await paper_trader_manager.start_bot(bot_config_id)

    async def stop_bot(self, bot_config_id: int) -> bool:
        stopped = await paper_trader_manager.stop_bot(bot_config_id)
        config = await self.db.get(BotConfig, bot_config_id)
        if config:
            config.is_active = False
            config.last_stopped_at = datetime.utcnow()
            await self.db.commit()
        return stopped

    def is_running(self, bot_config_id: int) -> bool:
        return paper_trader_manager.is_running(bot_config_id)

    async def stop_all(self) -> None:
        await paper_trader_manager.stop_all()


try:  # Optional Celery tasks (only registered when Celery is installed)
    from core.celery_app import celery_app

    @celery_app.task(name="services.scanner.scan_all_bots")
    def scan_all_bots() -> str:
        """Bots are scanned in-process by the FastAPI paper trader runner."""
        return "handled-in-process"

    @celery_app.task(name="services.scanner.cleanup_old_data")
    def cleanup_old_data() -> str:
        return "noop"
except Exception:  # pragma: no cover - Celery is optional
    pass
