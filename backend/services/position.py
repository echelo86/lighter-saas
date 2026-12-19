"""Position service."""
from datetime import datetime, timedelta, timezone
from typing import Optional, List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_, desc
from sqlalchemy.orm import selectinload

from models.position import Position, PositionStatus, PositionSide
from models.trade import Trade, TradeStatus, TradeType
from schemas.position import PositionResponse, PositionSummary, PositionUpdate, ClosePositionRequest


def _iso_utc(dt: datetime) -> str:
    """Serialize a DB (naive UTC) or aware datetime as ISO-8601 UTC."""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat()


class PositionService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, position_id: int, owner_id: Optional[int] = None) -> Optional[Position]:
        """Get position by ID."""
        query = select(Position).where(Position.id == position_id)
        if owner_id:
            query = query.where(Position.owner_id == owner_id)
        result = await self.db.execute(query)
        return result.scalar_one_or_none()

    async def get_by_uuid(self, uuid: str, owner_id: Optional[int] = None) -> Optional[Position]:
        """Get position by UUID."""
        query = select(Position).where(Position.uuid == uuid)
        if owner_id:
            query = query.where(Position.owner_id == owner_id)
        result = await self.db.execute(query)
        return result.scalar_one_or_none()

    async def list_by_owner(
        self,
        owner_id: int,
        status: Optional[List[PositionStatus]] = None,
        symbol: Optional[str] = None,
        bot_config_id: Optional[int] = None,
        page: int = 1,
        page_size: int = 50,
        order_by: str = "entry_time",
        order_desc: bool = True
    ) -> tuple[List[Position], int]:
        """List positions for an owner with filters."""
        query = select(Position).where(Position.owner_id == owner_id)
        count_query = select(func.count(Position.id)).where(Position.owner_id == owner_id)

        if status:
            query = query.where(Position.status.in_(status))
            count_query = count_query.where(Position.status.in_(status))

        if symbol:
            query = query.where(Position.symbol == symbol)
            count_query = count_query.where(Position.symbol == symbol)

        if bot_config_id:
            query = query.where(Position.bot_config_id == bot_config_id)
            count_query = count_query.where(Position.bot_config_id == bot_config_id)

        # Ordering
        order_column = getattr(Position, order_by, Position.entry_time)
        if order_desc:
            query = query.order_by(desc(order_column))
        else:
            query = query.order_by(order_column)

        query = query.offset((page - 1) * page_size).limit(page_size)

        result = await self.db.execute(query)
        positions = result.scalars().all()

        count_result = await self.db.execute(count_query)
        total = count_result.scalar_one()

        return list(positions), total

    async def get_open_positions(self, owner_id: int, bot_config_id: Optional[int] = None) -> List[Position]:
        """Get all open positions."""
        open_statuses = [PositionStatus.OPEN, PositionStatus.PARTIAL_EXIT, PositionStatus.TRAILING, PositionStatus.RECOVERY]
        query = select(Position).where(
            and_(
                Position.owner_id == owner_id,
                Position.status.in_(open_statuses)
            )
        )
        if bot_config_id:
            query = query.where(Position.bot_config_id == bot_config_id)

        result = await self.db.execute(query)
        return list(result.scalars().all())

    async def get_position_summary(self, position_id: int, owner_id: int, current_price: Optional[float] = None) -> Optional[PositionSummary]:
        """Get position summary with calculated fields."""
        position = await self.get_by_id(position_id, owner_id)
        if not position:
            return None

        # Calculate PnL percentage
        if position.side == PositionSide.LONG:
            if current_price:
                unrealized_pnl = (current_price - position.entry_price) * position.remaining_quantity
            else:
                unrealized_pnl = position.unrealized_pnl
        else:
            if current_price:
                unrealized_pnl = (position.entry_price - current_price) * position.remaining_quantity
            else:
                unrealized_pnl = position.unrealized_pnl

        total_pnl = position.net_realized_pnl + unrealized_pnl
        pnl_pct = (total_pnl / position.notional) * 100 if position.notional > 0 else 0

        return PositionSummary(
            id=position.id,
            uuid=position.uuid,
            bot_config_id=position.bot_config_id,
            symbol=position.symbol,
            side=position.side,
            status=position.status,
            entry_price=position.entry_price,
            current_price=current_price,
            quantity=position.quantity,
            remaining_quantity=position.remaining_quantity,
            notional=position.notional,
            leverage=position.leverage,
            unrealized_pnl=unrealized_pnl,
            realized_pnl=position.realized_pnl,
            entry_fee=position.entry_fee,
            total_pnl=total_pnl,
            pnl_pct=pnl_pct,
            current_stop=position.current_stop,
            trailing_activated=position.trailing_activated,
            entry_time=position.entry_time,
            exit_time=position.exit_time,
        )

    async def update_position(self, position_id: int, owner_id: int, update_data: PositionUpdate) -> Optional[Position]:
        """Update position fields."""
        position = await self.get_by_id(position_id, owner_id)
        if not position:
            return None

        data = update_data.model_dump(exclude_unset=True)
        for field, value in data.items():
            setattr(position, field, value)

        position.updated_at = datetime.utcnow()
        await self.db.commit()
        await self.db.refresh(position)
        return position

    async def close_position(
        self,
        position_id: int,
        owner_id: int,
        exit_price: float,
        reason: str,
        quantity: Optional[float] = None
    ) -> Optional[Position]:
        """Close a position (fully or partially)."""
        position = await self.get_by_id(position_id, owner_id)
        if not position:
            return None

        if position.status in [PositionStatus.CLOSED, PositionStatus.STOPPED_OUT, PositionStatus.TP_HIT, PositionStatus.FORCE_CLOSED]:
            return None  # Already closed

        close_qty = quantity if quantity is not None else position.remaining_quantity
        close_qty = min(close_qty, position.remaining_quantity)

        # Calculate realized PnL
        if position.side == PositionSide.LONG:
            pnl = (exit_price - position.entry_price) * close_qty
        else:
            pnl = (position.entry_price - exit_price) * close_qty

        # Calculate fees
        fee = exit_price * close_qty * 0.0005  # taker fee

        position.realized_pnl += pnl - fee
        position.total_fees += fee
        position.remaining_quantity -= close_qty
        position.current_quantity = position.remaining_quantity

        # Add to partial exits
        exit_record = {
            "price": exit_price,
            "quantity": close_qty,
            "pnl": pnl,
            "fee": fee,
            "reason": reason,
            "timestamp": datetime.utcnow().isoformat(),
        }
        position.partial_exits = [*(position.partial_exits or []), exit_record]

        if position.remaining_quantity <= 0:
            position.status = PositionStatus.CLOSED if reason != "stop_loss" else PositionStatus.STOPPED_OUT
            position.exit_price = exit_price
            position.exit_reason = reason
            position.exit_time = datetime.utcnow()
        else:
            position.status = PositionStatus.PARTIAL_EXIT

        position.updated_at = datetime.utcnow()
        await self.db.commit()
        await self.db.refresh(position)
        return position

    async def update_trailing(
        self,
        position_id: int,
        owner_id: int,
        trailing_high: float,
        trailing_activated: bool,
        current_stop: float
    ) -> Optional[Position]:
        """Update trailing stop values."""
        position = await self.get_by_id(position_id, owner_id)
        if not position:
            return None

        position.trailing_high = trailing_high
        position.trailing_activated = trailing_activated
        position.current_stop = current_stop
        position.updated_at = datetime.utcnow()

        if trailing_activated and position.status == PositionStatus.OPEN:
            position.status = PositionStatus.TRAILING

        await self.db.commit()
        await self.db.refresh(position)
        return position

    async def set_recovery_mode(
        self,
        position_id: int,
        owner_id: int,
        recovery_stop: float
    ) -> Optional[Position]:
        """Set position to recovery mode."""
        position = await self.get_by_id(position_id, owner_id)
        if not position:
            return None

        position.recovery_mode = True
        position.current_stop = recovery_stop
        position.status = PositionStatus.RECOVERY
        position.updated_at = datetime.utcnow()

        await self.db.commit()
        await self.db.refresh(position)
        return position

    async def add_partial_tp_hit(
        self,
        position_id: int,
        owner_id: int,
        level_pct: float,
        exit_price: float,
        quantity: float
    ) -> Optional[Position]:
        """Record a partial TP level hit."""
        position = await self.get_by_id(position_id, owner_id)
        if not position:
            return None

        tp_record = {
            "level_pct": level_pct,
            "exit_price": exit_price,
            "quantity": quantity,
            "timestamp": datetime.utcnow().isoformat(),
        }
        position.partial_tp_levels_hit.append(tp_record)
        position.updated_at = datetime.utcnow()

        await self.db.commit()
        await self.db.refresh(position)
        return position

    async def get_stats(
        self,
        owner_id: int,
        bot_config_id: Optional[int] = None,
        symbol: Optional[str] = None
    ) -> dict:
        """Get position statistics.

        Win rate is position-based: each fully closed position is one outcome,
        and it wins when its net realized PnL (entry + exit fees included) is > 0.
        """
        query = select(Position).where(Position.owner_id == owner_id)
        if bot_config_id:
            query = query.where(Position.bot_config_id == bot_config_id)
        if symbol:
            query = query.where(Position.symbol == symbol)

        result = await self.db.execute(query)
        positions = result.scalars().all()

        total_positions = len(positions)
        open_statuses = [PositionStatus.OPEN, PositionStatus.PARTIAL_EXIT, PositionStatus.TRAILING, PositionStatus.RECOVERY]
        open_positions = sum(1 for p in positions if p.status in open_statuses)
        closed = [p for p in positions if p.status in [PositionStatus.CLOSED, PositionStatus.STOPPED_OUT, PositionStatus.TP_HIT, PositionStatus.FORCE_CLOSED]]
        closed_positions = len(closed)

        total_realized_pnl = sum(p.net_realized_pnl for p in positions)
        total_unrealized_pnl = sum(float(p.unrealized_pnl or 0.0) for p in positions if p.status in open_statuses)
        total_fees = sum(float(p.total_fees or 0.0) for p in positions)
        total_funding = sum(float(p.funding_paid or 0.0) for p in positions)

        winning_trades = sum(1 for p in closed if p.net_realized_pnl > 0)
        losing_trades = sum(1 for p in closed if p.net_realized_pnl < 0)

        win_rate = (winning_trades / closed_positions * 100) if closed_positions > 0 else 0

        return {
            "total_positions": total_positions,
            "open_positions": open_positions,
            "closed_positions": closed_positions,
            "total_realized_pnl": total_realized_pnl,
            "total_unrealized_pnl": total_unrealized_pnl,
            "total_pnl": total_realized_pnl + total_unrealized_pnl,
            "total_fees": total_fees,
            "total_funding": total_funding,
            "winning_trades": winning_trades,
            "losing_trades": losing_trades,
            "win_rate": win_rate,
        }

    async def get_equity_curve(
        self,
        owner_id: int,
        bot_config_id: Optional[int] = None,
        initial_equity: float = 10000.0,
    ) -> dict:
        """Build the real net equity curve from filled trades plus open PnL.

        Accounting:
        - ENTRY trades deduct the paid entry fee.
        - Exit/partial trades add their net PnL (exit fee already netted).
        - The final point is mark-to-market: realized equity + open unrealized PnL.
        """
        trades_query = (
            select(Trade)
            .join(Position, Trade.position_id == Position.id)
            .where(Trade.owner_id == owner_id, Trade.status == TradeStatus.FILLED)
        )
        positions_query = select(Position).where(Position.owner_id == owner_id)
        if bot_config_id:
            trades_query = trades_query.where(Position.bot_config_id == bot_config_id)
            positions_query = positions_query.where(Position.bot_config_id == bot_config_id)
        trades_query = trades_query.order_by(Trade.created_at.asc(), Trade.id.asc())

        trades_result = await self.db.execute(trades_query)
        trades = list(trades_result.scalars().all())
        positions_result = await self.db.execute(positions_query)
        positions = list(positions_result.scalars().all())

        open_statuses = {PositionStatus.OPEN, PositionStatus.PARTIAL_EXIT, PositionStatus.TRAILING, PositionStatus.RECOVERY}
        open_positions = [p for p in positions if p.status in open_statuses]

        initial = float(initial_equity)
        equity = initial
        total_fees = 0.0
        points: List[dict] = []

        now = datetime.utcnow()
        if trades and trades[0].created_at:
            start_ts = trades[0].created_at - timedelta(seconds=1)
        else:
            start_ts = now
        last_ts = start_ts
        points.append({
            "timestamp": _iso_utc(start_ts),
            "equity": round(initial, 6),
            "realized_equity": round(initial, 6),
            "pnl": 0.0,
            "pnl_pct": 0.0,
            "delta": 0.0,
            "symbol": None,
            "event": "start",
            "kind": "start",
        })

        for trade in trades:
            fee = float(trade.fee or 0.0)
            total_fees += fee
            if trade.trade_type == TradeType.ENTRY:
                delta = -fee
            else:
                delta = float(trade.pnl or 0.0)
            equity += delta
            ts = trade.created_at or now
            if ts > last_ts:
                last_ts = ts
            pnl = equity - initial
            points.append({
                "timestamp": _iso_utc(ts),
                "equity": round(equity, 6),
                "realized_equity": round(equity, 6),
                "pnl": round(pnl, 6),
                "pnl_pct": round((pnl / initial) * 100, 4) if initial else 0.0,
                "delta": round(delta, 6),
                "symbol": trade.symbol,
                "event": trade.trade_type.value,
                "kind": "trade",
            })

        unrealized = sum(float(p.unrealized_pnl or 0.0) for p in open_positions)
        realized_equity = equity
        current_equity = realized_equity + unrealized
        total_pnl = current_equity - initial
        if now <= last_ts:
            now = last_ts + timedelta(seconds=1)

        points.append({
            "timestamp": _iso_utc(now),
            "equity": round(current_equity, 6),
            "realized_equity": round(realized_equity, 6),
            "pnl": round(total_pnl, 6),
            "pnl_pct": round((total_pnl / initial) * 100, 4) if initial else 0.0,
            "delta": round(unrealized, 6),
            "symbol": None,
            "event": "mark_to_market",
            "kind": "current",
        })

        return {
            "initial_equity": round(initial, 6),
            "realized_equity": round(realized_equity, 6),
            "current_equity": round(current_equity, 6),
            "realized_pnl": round(realized_equity - initial, 6),
            "unrealized_pnl": round(unrealized, 6),
            "total_pnl": round(total_pnl, 6),
            "total_pnl_pct": round((total_pnl / initial) * 100, 4) if initial else 0.0,
            "realized_pnl_pct": round(((realized_equity - initial) / initial) * 100, 4) if initial else 0.0,
            "total_fees": round(total_fees, 6),
            "total_trades": len(trades),
            "open_positions": len(open_positions),
            "points": points,
        }