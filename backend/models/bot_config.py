"""Bot configuration model."""
from datetime import datetime
from typing import Optional, List

from sqlalchemy import String, DateTime, Boolean, Integer, Float, Text, ForeignKey, Index, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.sqlite import JSON as SQLiteJSON

from db.base import Base


class BotConfig(Base):
    __tablename__ = "bot_configs"
    
    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Name and description
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    
    # Trading mode
    is_live: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_paper: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    
    # Network
    network: Mapped[str] = mapped_column(String(20), default="mainnet", nullable=False)
    
    # Risk Management
    max_open_trades: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    max_daily_loss_usd: Mapped[float] = mapped_column(Float, default=25.0, nullable=False)
    cooldown_minutes: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    
    # Capital & Leverage
    trade_usd: Mapped[float] = mapped_column(Float, default=150.0, nullable=False)
    leverage: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    margin_mode: Mapped[str] = mapped_column(String(20), default="cross", nullable=False)
    slippage: Mapped[float] = mapped_column(Float, default=0.01, nullable=False)
    
    # Position Management
    tp_pct: Mapped[float] = mapped_column(Float, default=0.03, nullable=False)
    atr_sl_multiplier: Mapped[float] = mapped_column(Float, default=2.0, nullable=False)
    
    # Trailing Stop
    trailing_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    trailing_activation_pct: Mapped[float] = mapped_column(Float, default=0.008, nullable=False)
    trailing_distance_pct: Mapped[float] = mapped_column(Float, default=0.004, nullable=False)
    trailing_poll_seconds: Mapped[float] = mapped_column(Float, default=10.0, nullable=False)
    
    # Recovery Stop
    recovery_sl_pct: Mapped[float] = mapped_column(Float, default=0.006, nullable=False)
    
    # Partial TP (P3)
    partial_tp_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    partial_tp_levels: Mapped[list] = mapped_column(SQLiteJSON, default=[], nullable=False)  # [0.015, 0.03, 0.05]
    partial_tp_sizes: Mapped[list] = mapped_column(SQLiteJSON, default=[], nullable=False)   # [0.3, 0.3, 0.4]
    
    # Vol-normalized trailing (P4)
    vol_normalized_trailing: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    
    # Portfolio limits (P5)
    max_correlation_exposure: Mapped[float] = mapped_column(Float, default=0.5, nullable=False)
    max_sector_exposure: Mapped[float] = mapped_column(Float, default=0.3, nullable=False)
    
    # Scanner
    scan_interval_minutes: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    warmup_bars: Mapped[int] = mapped_column(Integer, default=150, nullable=False)
    workers: Mapped[int] = mapped_column(Integer, default=8, nullable=False)
    symbol_qta: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    min_volume: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    
    # Watchlist (optional override)
    watchlist: Mapped[list] = mapped_column(SQLiteJSON, default=[], nullable=False)
    
    # Advanced
    use_risk_based_sizing: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)  # P1
    risk_per_trade_pct: Mapped[float] = mapped_column(Float, default=0.01, nullable=False)  # 1% per trade
    
    # Status
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    
    # Timestamps
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    last_started_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    last_stopped_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    
    # Relationships
    owner: Mapped["User"] = relationship("User", back_populates="bot_configs")
    positions: Mapped[List["Position"]] = relationship("Position", back_populates="bot_config", cascade="all, delete-orphan")
    
    # Indexes
    __table_args__ = (
        Index("ix_bot_configs_owner_active", "owner_id", "is_active"),
    )
    
    def __repr__(self) -> str:
        return f"<BotConfig(id={self.id}, name='{self.name}', active={self.is_active})>"