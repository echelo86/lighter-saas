"""Market data service."""
from datetime import datetime
from typing import Optional, List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, desc
from sqlalchemy.orm import selectinload

from models.market_data import MarketData, Candle
from schemas.market_data import MarketDataResponse, CandleResponse, SymbolInfo, CandleListResponse, MarketDataListResponse


class MarketDataService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_symbol(self, symbol: str) -> Optional[MarketData]:
        """Get market data by symbol."""
        result = await self.db.execute(select(MarketData).where(MarketData.symbol == symbol))
        return result.scalar_one_or_none()

    async def get_by_market_id(self, market_id: int) -> Optional[MarketData]:
        """Get market data by market ID."""
        result = await self.db.execute(select(MarketData).where(MarketData.market_id == market_id))
        return result.scalar_one_or_none()

    async def list_all(
        self,
        active_only: bool = True,
        page: int = 1,
        page_size: int = 100
    ) -> tuple[List[MarketData], int]:
        """List all market data."""
        query = select(MarketData)
        count_query = select(func.count(MarketData.id))

        if active_only:
            query = query.where(MarketData.is_active == True)
            count_query = count_query.where(MarketData.is_active == True)

        query = query.order_by(MarketData.symbol)
        query = query.offset((page - 1) * page_size).limit(page_size)

        result = await self.db.execute(query)
        markets = result.scalars().all()

        count_result = await self.db.execute(count_query)
        total = count_result.scalar_one()

        return list(markets), total

    async def get_candles(
        self,
        market_data_id: int,
        timeframe: str,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        limit: int = 500,
        offset: int = 0
    ) -> List[Candle]:
        """Get candles for a market and timeframe."""
        query = select(Candle).where(
            and_(
                Candle.market_data_id == market_data_id,
                Candle.timeframe == timeframe
            )
        )

        if start_time:
            query = query.where(Candle.timestamp >= start_time)
        if end_time:
            query = query.where(Candle.timestamp <= end_time)

        query = query.order_by(desc(Candle.timestamp))
        query = query.offset(offset).limit(limit)

        result = await self.db.execute(query)
        return list(result.scalars().all())

    async def get_latest_candle(self, market_data_id: int, timeframe: str) -> Optional[Candle]:
        """Get the latest candle."""
        result = await self.db.execute(
            select(Candle)
            .where(
                and_(
                    Candle.market_data_id == market_data_id,
                    Candle.timeframe == timeframe
                )
            )
            .order_by(desc(Candle.timestamp))
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def get_candle_count(self, market_data_id: int, timeframe: str) -> int:
        """Get count of candles."""
        result = await self.db.execute(
            select(func.count(Candle.id)).where(
                and_(
                    Candle.market_data_id == market_data_id,
                    Candle.timeframe == timeframe
                )
            )
        )
        return result.scalar_one()

    async def get_symbol_info(self, symbol: str) -> Optional[SymbolInfo]:
        """Get comprehensive symbol info including candle stats."""
        market = await self.get_by_symbol(symbol)
        if not market:
            return None

        count_5m = await self.get_candle_count(market.id, "5m")
        count_15m = await self.get_candle_count(market.id, "15m")

        earliest_5m = await self.db.execute(
            select(Candle.timestamp)
            .where(and_(Candle.market_data_id == market.id, Candle.timeframe == "5m"))
            .order_by(Candle.timestamp)
            .limit(1)
        )
        earliest = earliest_5m.scalar_one_or_none()

        latest_5m = await self.db.execute(
            select(Candle.timestamp)
            .where(and_(Candle.market_data_id == market.id, Candle.timeframe == "5m"))
            .order_by(desc(Candle.timestamp))
            .limit(1)
        )
        latest = latest_5m.scalar_one_or_none()

        return SymbolInfo(
            symbol=market.symbol,
            market_id=market.market_id,
            base_currency=market.base_currency,
            quote_currency=market.quote_currency,
            min_order_size=market.min_order_size,
            tick_size=market.tick_size,
            maker_fee=market.maker_fee,
            taker_fee=market.taker_fee,
            volume_24h=market.volume_24h,
            price_change_24h=market.price_change_24h,
            price_change_pct_24h=market.price_change_pct_24h,
            has_candles_5m=count_5m > 0,
            has_candles_15m=count_15m > 0,
            candle_count_5m=count_5m,
            candle_count_15m=count_15m,
            earliest_candle=earliest,
            latest_candle=latest,
        )

    async def upsert_market_data(self, data: dict) -> MarketData:
        """Insert or update market data."""
        market = await self.get_by_symbol(data["symbol"])
        if market:
            for key, value in data.items():
                if hasattr(market, key) and key not in ["id", "created_at"]:
                    setattr(market, key, value)
            market.updated_at = datetime.utcnow()
        else:
            market = MarketData(**data)
            self.db.add(market)

        await self.db.commit()
        await self.db.refresh(market)
        return market

    async def upsert_candles(self, market_data_id: int, timeframe: str, candles: List[dict]) -> int:
        """Bulk upsert candles."""
        inserted = 0
        for candle_data in candles:
            timestamp = candle_data["timestamp"]
            if isinstance(timestamp, str):
                timestamp = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))

            existing = await self.db.execute(
                select(Candle).where(
                    and_(
                        Candle.market_data_id == market_data_id,
                        Candle.timeframe == timeframe,
                        Candle.timestamp == timestamp
                    )
                )
            )
            candle = existing.scalar_one_or_none()

            if candle:
                for key, value in candle_data.items():
                    if hasattr(candle, key) and key not in ["id", "market_data_id", "timeframe", "timestamp"]:
                        setattr(candle, key, value)
            else:
                candle = Candle(
                    market_data_id=market_data_id,
                    timeframe=timeframe,
                    timestamp=timestamp,
                    **{k: v for k, v in candle_data.items() if k != "timestamp"}
                )
                self.db.add(candle)
                inserted += 1

        await self.db.commit()
        return inserted