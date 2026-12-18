"""Backtest models."""
import enum
import uuid
from datetime import datetime
from typing import Optional, List

from sqlalchemy import String, DateTime, Enum, Float, Integer, Text, ForeignKey, Index, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.sqlite import JSON as SQLiteJSON

from db.base import Base


class BacktestStatus(str, enum.Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class BacktestRun(Base):
    __tablename__ = "backtest_runs"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    uuid: Mapped[str] = mapped_column(String(36), unique=True, index=True, nullable=False, default=lambda: str(uuid.uuid4()))

    # Ownership
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    bot_config_id: Mapped[Optional[int]] = mapped_column(ForeignKey("bot_configs.id", ondelete="SET NULL"), nullable=True, index=True)

    # Parameters (snapshot at run time)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    symbol: Mapped[str] = mapped_column(String(50), nullable=False)
    timeframe: Mapped[str] = mapped_column(String(10), default="5m", nullable=False)
    start_date: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    end_date: Mapped[datetime] = mapped_column(DateTime, nullable=False)

    # Config snapshot
    config_snapshot: Mapped[dict] = mapped_column(SQLiteJSON, default=dict, nullable=False)

    # Status
    status: Mapped[BacktestStatus] = mapped_column(Enum(BacktestStatus), default=BacktestStatus.PENDING, nullable=False)
    progress: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    current_bar: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_bars: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Results
    total_trades: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    winning_trades: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    losing_trades: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    win_rate: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    total_pnl: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    total_pnl_pct: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    total_pnl_r: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    max_drawdown: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    max_drawdown_pct: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    sharpe_ratio: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    sortino_ratio: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    profit_factor: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    expectancy: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    avg_win: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    avg_loss: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    avg_win_r: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    avg_loss_r: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    largest_win: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    largest_loss: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    largest_win_r: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    largest_loss_r: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    avg_trade_duration_minutes: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    avg_bars_in_trade: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    total_fees: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    total_funding: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    # Equity curve data (for charting)
    equity_curve: Mapped[list] = mapped_column(SQLiteJSON, default=[], nullable=False)
    drawdown_curve: Mapped[list] = mapped_column(SQLiteJSON, default=[], nullable=False)
    monthly_returns: Mapped[list] = mapped_column(SQLiteJSON, default=[], nullable=False)

    # Trade list (summary)
    trades_summary: Mapped[list] = mapped_column(SQLiteJSON, default=[], nullable=False)

    # Error info
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    # Relationships
    owner: Mapped["User"] = relationship("User", back_populates="backtest_runs")
    bot_config: Mapped[Optional["BotConfig"]] = relationship("BotConfig")

    # Indexes
    __table_args__ = (
        Index("ix_backtest_runs_owner_status", "owner_id", "status"),
        Index("ix_backtest_runs_symbol_dates", "symbol", "start_date", "end_date"),
    )

    def __repr__(self) -> str:
        return f"<BacktestRun(id={self.id}, name='{self.name}', symbol='{self.symbol}', status='{self.status}')>"