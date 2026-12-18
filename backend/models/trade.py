"""Trade model for individual fills."""
import enum
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import String, DateTime, Enum, Float, Integer, Boolean, ForeignKey, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship

from db.base import Base


class TradeStatus(str, enum.Enum):
    PENDING = "pending"
    FILLED = "filled"
    PARTIAL = "partial"
    CANCELLED = "cancelled"
    REJECTED = "rejected"
    FAILED = "failed"


class TradeSide(str, enum.Enum):
    BUY = "buy"
    SELL = "sell"


class TradeType(str, enum.Enum):
    ENTRY = "entry"
    EXIT = "exit"
    PARTIAL_TP = "partial_tp"
    STOP_LOSS = "stop_loss"
    TRAILING_STOP = "trailing_stop"
    RECOVERY_STOP = "recovery_stop"
    FORCE_CLOSE = "force_close"


class Trade(Base):
    __tablename__ = "trades"
    
    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    uuid: Mapped[str] = mapped_column(String(36), unique=True, index=True, nullable=False, default=lambda: str(uuid.uuid4()))
    
    # Ownership
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    position_id: Mapped[int] = mapped_column(ForeignKey("positions.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Trade details
    symbol: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    side: Mapped[TradeSide] = mapped_column(Enum(TradeSide), nullable=False)
    trade_type: Mapped[TradeType] = mapped_column(Enum(TradeType), nullable=False)
    status: Mapped[TradeStatus] = mapped_column(Enum(TradeStatus), default=TradeStatus.PENDING, nullable=False)
    
    # Price and quantity
    price: Mapped[float] = mapped_column(Float, nullable=False)
    quantity: Mapped[float] = mapped_column(Float, nullable=False)
    filled_quantity: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    remaining_quantity: Mapped[float] = mapped_column(Float, nullable=False)
    
    # Financials
    fee: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    fee_asset: Mapped[str] = mapped_column(String(20), default="USDC", nullable=False)
    pnl: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    pnl_r: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    
    # Order IDs (from exchange)
    exchange_order_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    exchange_fill_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    
    # Timestamps
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    filled_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    
    # Relationships
    owner: Mapped["User"] = relationship("User", back_populates="trades")
    position: Mapped["Position"] = relationship("Position", back_populates="trades")
    
    # Indexes
    __table_args__ = (
        Index("ix_trades_owner_status", "owner_id", "status"),
        Index("ix_trades_symbol_type", "symbol", "trade_type"),
        Index("ix_trades_created_at", "created_at"),
    )
    
    def __repr__(self) -> str:
        return f"<Trade(id={self.id}, symbol='{self.symbol}', type='{self.trade_type}', status='{self.status}')>"