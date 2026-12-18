"""Position model."""
import enum
import uuid
from datetime import datetime
from typing import Optional, List

from sqlalchemy import String, DateTime, Enum, Float, Integer, Boolean, Text, ForeignKey, Index, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.sqlite import JSON as SQLiteJSON

from db.base import Base


class PositionStatus(str, enum.Enum):
    OPEN = "open"
    PARTIAL_EXIT = "partial_exit"
    TRAILING = "trailing"
    RECOVERY = "recovery"
    CLOSED = "closed"
    STOPPED_OUT = "stopped_out"
    TP_HIT = "tp_hit"
    FORCE_CLOSED = "force_closed"


class PositionSide(str, enum.Enum):
    LONG = "long"
    SHORT = "short"


class Position(Base):
    __tablename__ = "positions"
    
    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    uuid: Mapped[str] = mapped_column(String(36), unique=True, index=True, nullable=False, default=lambda: str(uuid.uuid4()))
    
    # Ownership
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    bot_config_id: Mapped[int] = mapped_column(ForeignKey("bot_configs.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Symbol and direction
    symbol: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    side: Mapped[PositionSide] = mapped_column(Enum(PositionSide), nullable=False)
    
    # Entry
    entry_price: Mapped[float] = mapped_column(Float, nullable=False)
    quantity: Mapped[float] = mapped_column(Float, nullable=False)
    notional: Mapped[float] = mapped_column(Float, nullable=False)
    leverage: Mapped[int] = mapped_column(Integer, nullable=False)
    
    # Risk metrics
    initial_stop: Mapped[float] = mapped_column(Float, nullable=False)
    initial_tp: Mapped[float] = mapped_column(Float, nullable=False)
    risk_usd: Mapped[float] = mapped_column(Float, nullable=False)
    risk_r: Mapped[float] = mapped_column(Float, nullable=False)
    
    # Current state
    status: Mapped[PositionStatus] = mapped_column(Enum(PositionStatus), default=PositionStatus.OPEN, nullable=False)
    current_quantity: Mapped[float] = mapped_column(Float, nullable=False)
    remaining_quantity: Mapped[float] = mapped_column(Float, nullable=False)
    current_stop: Mapped[float] = mapped_column(Float, nullable=False)
    
    # Trailing
    trailing_activated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    trailing_high: Mapped[float] = mapped_column(Float, nullable=False)
    recovery_mode: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    
    # PnL
    realized_pnl: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    unrealized_pnl: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    total_fees: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    funding_paid: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    max_favorable_pct: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    max_adverse_pct: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    
    # Exit
    exit_price: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    exit_reason: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    
    # Partial exits tracking
    partial_exits: Mapped[list] = mapped_column(SQLiteJSON, default=[], nullable=False)
    partial_tp_levels_hit: Mapped[list] = mapped_column(SQLiteJSON, default=[], nullable=False)
    
    # Timestamps
    entry_time: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    exit_time: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    
    # Relationships
    owner: Mapped["User"] = relationship("User", back_populates="positions")
    bot_config: Mapped["BotConfig"] = relationship("BotConfig", back_populates="positions")
    trades: Mapped[List["Trade"]] = relationship("Trade", back_populates="position", cascade="all, delete-orphan")
    
    # Indexes
    __table_args__ = (
        Index("ix_positions_owner_status", "owner_id", "status"),
        Index("ix_positions_symbol_status", "symbol", "status"),
    )
    
    @property
    def entry_fee(self) -> float:
        """Fee paid on entry (total fees minus recorded exit fees)."""
        exit_fees = 0.0
        for item in (self.partial_exits or []):
            if isinstance(item, dict):
                try:
                    exit_fees += float(item.get("fee") or 0.0)
                except (TypeError, ValueError):
                    continue
        return max(float(self.total_fees or 0.0) - exit_fees, 0.0)

    @property
    def net_realized_pnl(self) -> float:
        """Realized PnL net of entry fees (exit fees already netted in realized_pnl)."""
        return float(self.realized_pnl or 0.0) - self.entry_fee

    @property
    def net_total_pnl(self) -> float:
        """Net PnL including open unrealized PnL (entry fees included)."""
        return self.net_realized_pnl + float(self.unrealized_pnl or 0.0)

    def __repr__(self) -> str:
        return f"<Position(id={self.id}, symbol='{self.symbol}', side='{self.side}', status='{self.status}')>"