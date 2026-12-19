"""Positions API routes."""
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession

from db.base import get_db
from services.position import PositionService
from services.paper_trader import paper_trader_manager, fetch_live_mark_price
from api.deps import get_current_active_user, get_pagination, PaginationParams
from schemas.position import PositionResponse, PositionSummary, PositionUpdate, ClosePositionRequest
from models.position import PositionStatus, PositionSide
from models.trade import Trade, TradeStatus, TradeSide, TradeType
from models.bot_config import BotConfig
from models.user import User

router = APIRouter(prefix="/positions", tags=["positions"])


@router.get("", response_model=List[PositionSummary])
async def list_positions(
    status: Optional[List[PositionStatus]] = Query(None),
    symbol: Optional[str] = None,
    bot_config_id: Optional[int] = None,
    pagination: PaginationParams = Depends(get_pagination),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """List positions for current user."""
    position_service = PositionService(db)
    positions, total = await position_service.list_by_owner(
        current_user.id,
        status=status,
        symbol=symbol,
        bot_config_id=bot_config_id,
        page=pagination.page,
        page_size=pagination.page_size
    )

    # Convert to summaries enriched with the latest live mark price
    open_statuses = {
        PositionStatus.OPEN, PositionStatus.PARTIAL_EXIT,
        PositionStatus.TRAILING, PositionStatus.RECOVERY,
    }
    summaries = []
    for pos in positions:
        current_price = paper_trader_manager.get_mark_price(pos.symbol) if pos.status in open_statuses else None
        summary = await position_service.get_position_summary(pos.id, current_user.id, current_price=current_price)
        if summary:
            summaries.append(summary)

    return summaries


@router.get("/open", response_model=List[PositionSummary])
async def get_open_positions(
    bot_config_id: Optional[int] = None,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Get all open positions."""
    position_service = PositionService(db)
    positions = await position_service.get_open_positions(current_user.id, bot_config_id)

    summaries = []
    for pos in positions:
        current_price = paper_trader_manager.get_mark_price(pos.symbol)
        summary = await position_service.get_position_summary(pos.id, current_user.id, current_price=current_price)
        if summary:
            summaries.append(summary)

    return summaries


@router.get("/stats")
async def get_position_stats(
    bot_config_id: Optional[int] = None,
    symbol: Optional[str] = None,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Get position statistics (closed win rate is position-based, net of fees)."""
    position_service = PositionService(db)
    stats = await position_service.get_stats(current_user.id, bot_config_id, symbol)
    return stats


@router.get("/equity-curve")
async def get_equity_curve(
    bot_config_id: Optional[int] = None,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Get real net equity curve (entry fees included, final mark-to-market)."""
    position_service = PositionService(db)
    return await position_service.get_equity_curve(current_user.id, bot_config_id)


@router.get("/{position_id}", response_model=PositionResponse)
async def get_position(
    position_id: int,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Get position by ID."""
    position_service = PositionService(db)
    position = await position_service.get_by_id(position_id, current_user.id)
    if not position:
        raise HTTPException(status_code=404, detail="Position not found")
    return position


@router.get("/uuid/{uuid}", response_model=PositionResponse)
async def get_position_by_uuid(
    uuid: str,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Get position by UUID."""
    position_service = PositionService(db)
    position = await position_service.get_by_uuid(uuid, current_user.id)
    if not position:
        raise HTTPException(status_code=404, detail="Position not found")
    return position


@router.put("/{position_id}", response_model=PositionResponse)
async def update_position(
    position_id: int,
    update_data: PositionUpdate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Update position (for manual adjustments)."""
    position_service = PositionService(db)
    position = await position_service.update_position(position_id, current_user.id, update_data)
    if not position:
        raise HTTPException(status_code=404, detail="Position not found")
    return position


@router.post("/{position_id}/close", response_model=PositionResponse)
async def close_position(
    position_id: int,
    request: ClosePositionRequest,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Close a position (fully or partially) at the live mark price."""
    position_service = PositionService(db)
    position = await position_service.get_by_id(position_id, current_user.id)
    if not position:
        raise HTTPException(status_code=404, detail="Position not found")

    # Resolve the live mark price (fallback to the last known runner price)
    current_price = paper_trader_manager.get_mark_price(position.symbol)
    if not current_price:
        bot_config = await db.get(BotConfig, position.bot_config_id)
        network = bot_config.network if bot_config else "mainnet"
        current_price = await fetch_live_mark_price(position.symbol, network)
    if not current_price:
        raise HTTPException(status_code=503, detail="Unable to resolve live mark price")

    close_qty = request.quantity if request.quantity is not None else position.remaining_quantity
    close_qty = min(close_qty, position.remaining_quantity)
    if close_qty <= 0:
        raise HTTPException(status_code=400, detail="Position already closed")

    if position.side == PositionSide.LONG:
        gross = (current_price - position.entry_price) * close_qty
        exit_side = TradeSide.SELL
    else:
        gross = (position.entry_price - current_price) * close_qty
        exit_side = TradeSide.BUY
    fee = current_price * close_qty * 0.0005
    net = gross - fee

    closed = await position_service.close_position(
        position_id,
        current_user.id,
        exit_price=current_price,
        reason=request.reason,
        quantity=request.quantity
    )
    if not closed:
        raise HTTPException(status_code=404, detail="Position not found or already closed")

    reason = (request.reason or "").lower()
    if reason in ("stop_loss", "trailing_stop", "recovery_stop"):
        trade_type = TradeType.STOP_LOSS if reason == "stop_loss" else (
            TradeType.TRAILING_STOP if reason == "trailing_stop" else TradeType.RECOVERY_STOP
        )
    elif reason in ("take_profit", "tp"):
        trade_type = TradeType.EXIT
    elif "partial" in reason:
        trade_type = TradeType.PARTIAL_TP
    else:
        trade_type = TradeType.FORCE_CLOSE

    from datetime import datetime
    now = datetime.utcnow()
    db.add(
        Trade(
            owner_id=current_user.id,
            position_id=closed.id,
            symbol=closed.symbol,
            side=exit_side,
            trade_type=trade_type,
            status=TradeStatus.FILLED,
            price=current_price,
            quantity=close_qty,
            filled_quantity=close_qty,
            remaining_quantity=0.0,
            fee=fee,
            fee_asset="USDC",
            pnl=net,
            pnl_r=(net / closed.risk_usd) if closed.risk_usd else 0.0,
            created_at=now,
            filled_at=now,
            updated_at=now,
        )
    )
    await db.commit()
    await db.refresh(closed)
    return closed