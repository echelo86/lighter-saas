"""Trade service."""
from datetime import datetime
from typing import Optional, List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, desc
from sqlalchemy.orm import selectinload

from models.position import Position
from models.trade import Trade, TradeStatus, TradeSide, TradeType
from schemas.trade import TradeResponse, TradeSummary


class TradeService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(
        self,
        owner_id: int,
        position_id: int,
        symbol: str,
        side: TradeSide,
        trade_type: TradeType,
        price: float,
        quantity: float,
        fee: float = 0.0,
        fee_asset: str = "USDC",
        exchange_order_id: Optional[str] = None
    ) -> Trade:
        """Create a new trade record."""
        trade = Trade(
            owner_id=owner_id,
            position_id=position_id,
            symbol=symbol,
            side=side,
            trade_type=trade_type,
            status=TradeStatus.PENDING,
            price=price,
            quantity=quantity,
            filled_quantity=0.0,
            remaining_quantity=quantity,
            fee=fee,
            fee_asset=fee_asset,
            exchange_order_id=exchange_order_id,
        )
        self.db.add(trade)
        await self.db.commit()
        await self.db.refresh(trade)
        return trade

    async def get_by_id(self, trade_id: int, owner_id: Optional[int] = None) -> Optional[Trade]:
        """Get trade by ID."""
        query = select(Trade).where(Trade.id == trade_id)
        if owner_id:
            query = query.where(Trade.owner_id == owner_id)
        result = await self.db.execute(query)
        return result.scalar_one_or_none()

    async def get_by_uuid(self, uuid: str, owner_id: Optional[int] = None) -> Optional[Trade]:
        """Get trade by UUID."""
        query = select(Trade).where(Trade.uuid == uuid)
        if owner_id:
            query = query.where(Trade.owner_id == owner_id)
        result = await self.db.execute(query)
        return result.scalar_one_or_none()

    async def list_by_owner(
        self,
        owner_id: int,
        status: Optional[List[TradeStatus]] = None,
        symbol: Optional[str] = None,
        trade_type: Optional[TradeType] = None,
        position_id: Optional[int] = None,
        bot_config_id: Optional[int] = None,
        page: int = 1,
        page_size: int = 50,
        order_by: str = "created_at",
        order_desc: bool = True
    ) -> tuple[List[Trade], int]:
        """List trades for an owner with filters."""
        query = select(Trade).where(Trade.owner_id == owner_id)
        count_query = select(func.count(Trade.id)).where(Trade.owner_id == owner_id)

        if bot_config_id:
            query = query.join(Position, Trade.position_id == Position.id).where(Position.bot_config_id == bot_config_id)
            count_query = count_query.join(Position, Trade.position_id == Position.id).where(Position.bot_config_id == bot_config_id)

        if status:
            query = query.where(Trade.status.in_(status))
            count_query = count_query.where(Trade.status.in_(status))

        if symbol:
            query = query.where(Trade.symbol == symbol)
            count_query = count_query.where(Trade.symbol == symbol)

        if trade_type:
            query = query.where(Trade.trade_type == trade_type)
            count_query = count_query.where(Trade.trade_type == trade_type)

        if position_id:
            query = query.where(Trade.position_id == position_id)
            count_query = count_query.where(Trade.position_id == position_id)

        order_column = getattr(Trade, order_by, Trade.created_at)
        if order_desc:
            query = query.order_by(desc(order_column))
        else:
            query = query.order_by(order_column)

        query = query.offset((page - 1) * page_size).limit(page_size)

        result = await self.db.execute(query)
        trades = result.scalars().all()

        count_result = await self.db.execute(count_query)
        total = count_result.scalar_one()

        return list(trades), total

    async def update_status(
        self,
        trade_id: int,
        owner_id: int,
        status: TradeStatus,
        filled_quantity: Optional[float] = None,
        exchange_fill_id: Optional[str] = None,
        pnl: Optional[float] = None,
        pnl_r: Optional[float] = None
    ) -> Optional[Trade]:
        """Update trade status and fill info."""
        trade = await self.get_by_id(trade_id, owner_id)
        if not trade:
            return None

        trade.status = status
        if filled_quantity is not None:
            trade.filled_quantity = filled_quantity
            trade.remaining_quantity = trade.quantity - filled_quantity
        if exchange_fill_id:
            trade.exchange_fill_id = exchange_fill_id
        if pnl is not None:
            trade.pnl = pnl
        if pnl_r is not None:
            trade.pnl_r = pnl_r

        if status == TradeStatus.FILLED and not trade.filled_at:
            trade.filled_at = datetime.utcnow()

        trade.updated_at = datetime.utcnow()
        await self.db.commit()
        await self.db.refresh(trade)
        return trade

    async def fill_trade(
        self,
        trade_id: int,
        owner_id: int,
        fill_price: float,
        fill_quantity: float,
        exchange_fill_id: str,
        fee: float,
        pnl: float,
        pnl_r: float
    ) -> Optional[Trade]:
        """Mark trade as filled with fill details."""
        trade = await self.get_by_id(trade_id, owner_id)
        if not trade:
            return None

        trade.status = TradeStatus.FILLED
        trade.price = fill_price  # Update to actual fill price
        trade.filled_quantity = fill_quantity
        trade.remaining_quantity = trade.quantity - fill_quantity
        trade.exchange_fill_id = exchange_fill_id
        trade.fee = fee
        trade.pnl = pnl
        trade.pnl_r = pnl_r
        trade.filled_at = datetime.utcnow()
        trade.updated_at = datetime.utcnow()

        await self.db.commit()
        await self.db.refresh(trade)
        return trade

    async def cancel_trade(self, trade_id: int, owner_id: int) -> Optional[Trade]:
        """Cancel a pending trade."""
        trade = await self.get_by_id(trade_id, owner_id)
        if not trade or trade.status not in [TradeStatus.PENDING, TradeStatus.PARTIAL]:
            return None

        trade.status = TradeStatus.CANCELLED
        trade.updated_at = datetime.utcnow()
        await self.db.commit()
        await self.db.refresh(trade)
        return trade

    async def get_trade_stats(self, owner_id: int, position_id: Optional[int] = None) -> dict:
        """Get trade statistics."""
        query = select(Trade).where(Trade.owner_id == owner_id)
        if position_id:
            query = query.where(Trade.position_id == position_id)

        result = await self.db.execute(query)
        trades = result.scalars().all()

        total_trades = len(trades)
        filled_trades = sum(1 for t in trades if t.status == TradeStatus.FILLED)
        pending_trades = sum(1 for t in trades if t.status == TradeStatus.PENDING)
        cancelled_trades = sum(1 for t in trades if t.status == TradeStatus.CANCELLED)
        failed_trades = sum(1 for t in trades if t.status in [TradeStatus.REJECTED, TradeStatus.FAILED])

        total_volume = sum(t.price * t.filled_quantity for t in trades if t.filled_quantity > 0)
        total_fees = sum(t.fee for t in trades)
        total_pnl = sum(t.pnl for t in trades)

        return {
            "total_trades": total_trades,
            "filled_trades": filled_trades,
            "pending_trades": pending_trades,
            "cancelled_trades": cancelled_trades,
            "failed_trades": failed_trades,
            "total_volume": total_volume,
            "total_fees": total_fees,
            "total_pnl": total_pnl,
        }