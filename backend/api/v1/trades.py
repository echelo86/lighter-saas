"""Trades API routes."""
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession

from db.base import get_db
from services.trade import TradeService
from api.deps import get_current_active_user, get_pagination, PaginationParams
from schemas.trade import TradeResponse, TradeSummary
from models.trade import TradeStatus, TradeSide, TradeType
from models.user import User

router = APIRouter(prefix="/trades", tags=["trades"])


@router.get("", response_model=List[TradeResponse])
async def list_trades(
    status: Optional[List[TradeStatus]] = Query(None),
    symbol: Optional[str] = None,
    trade_type: Optional[TradeType] = None,
    position_id: Optional[int] = None,
    bot_config_id: Optional[int] = None,
    pagination: PaginationParams = Depends(get_pagination),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """List trades for current user."""
    trade_service = TradeService(db)
    trades, total = await trade_service.list_by_owner(
        current_user.id,
        status=status,
        symbol=symbol,
        trade_type=trade_type,
        position_id=position_id,
        bot_config_id=bot_config_id,
        page=pagination.page,
        page_size=pagination.page_size
    )
    return trades


@router.get("/stats")
async def get_trade_stats(
    position_id: Optional[int] = None,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Get trade statistics."""
    trade_service = TradeService(db)
    stats = await trade_service.get_trade_stats(current_user.id, position_id)
    return stats


@router.get("/{trade_id}", response_model=TradeResponse)
async def get_trade(
    trade_id: int,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Get trade by ID."""
    trade_service = TradeService(db)
    trade = await trade_service.get_by_id(trade_id, current_user.id)
    if not trade:
        raise HTTPException(status_code=404, detail="Trade not found")
    return trade