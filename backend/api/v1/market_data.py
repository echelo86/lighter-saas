"""Market data API routes."""
from typing import List, Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession

from db.base import get_db
from services.market_data import MarketDataService
from api.deps import get_current_active_user, get_pagination, PaginationParams
from schemas.market_data import MarketDataResponse, CandleResponse, SymbolInfo, CandleListResponse, MarketDataListResponse
from models.user import User

router = APIRouter(prefix="/market-data", tags=["market-data"])


@router.get("", response_model=MarketDataListResponse)
async def list_markets(
    active_only: bool = True,
    pagination: PaginationParams = Depends(get_pagination),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """List all available markets."""
    market_service = MarketDataService(db)
    markets, total = await market_service.list_all(active_only=active_only, page=pagination.page, page_size=pagination.page_size)
    return MarketDataListResponse(markets=markets, total=total)


@router.get("/symbol/{symbol}", response_model=SymbolInfo)
async def get_symbol_info(
    symbol: str,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Get detailed symbol information."""
    market_service = MarketDataService(db)
    info = await market_service.get_symbol_info(symbol.upper())
    if not info:
        raise HTTPException(status_code=404, detail="Symbol not found")
    return info


@router.get("/symbol/{symbol}/candles", response_model=CandleListResponse)
async def get_candles(
    symbol: str,
    timeframe: str = Query("5m", pattern="^(5m|15m|1h)$"),
    start_time: Optional[datetime] = None,
    end_time: Optional[datetime] = None,
    limit: int = Query(500, ge=1, le=5000),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Get candles for a symbol."""
    market_service = MarketDataService(db)

    market = await market_service.get_by_symbol(symbol.upper())
    if not market:
        raise HTTPException(status_code=404, detail="Symbol not found")

    candles = await market_service.get_candles(
        market.id, timeframe, start_time, end_time, limit, offset
    )

    total = await market_service.get_candle_count(market.id, timeframe)

    return CandleListResponse(
        candles=candles,
        total=total,
        symbol=symbol.upper(),
        timeframe=timeframe
    )


@router.get("/symbol/{symbol}/latest-candle", response_model=CandleResponse)
async def get_latest_candle(
    symbol: str,
    timeframe: str = Query("5m", pattern="^(5m|15m|1h)$"),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Get the latest candle for a symbol."""
    market_service = MarketDataService(db)

    market = await market_service.get_by_symbol(symbol.upper())
    if not market:
        raise HTTPException(status_code=404, detail="Symbol not found")

    candle = await market_service.get_latest_candle(market.id, timeframe)
    if not candle:
        raise HTTPException(status_code=404, detail="No candles found")
    return candle