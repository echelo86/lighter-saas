"""Market data models."""
from datetime import datetime
from typing import Optional

from sqlalchemy import String, DateTime, Float, Integer, ForeignKey, Index, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from db.base import Base


class MarketData(Base):
    __tablename__ = "market_data"
    
    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    symbol: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    market_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    
    # Market info
    base_currency: Mapped[str] = mapped_column(String(20), nullable=False)
    quote_currency: Mapped[str] = mapped_column(String(20), nullable=False)
    min_order_size: Mapped[float] = mapped_column(Float, nullable=False)
    tick_size: Mapped[float] = mapped_column(Float, nullable=False)
    maker_fee: Mapped[float] = mapped_column(Float, nullable=False)
    taker_fee: Mapped[float] = mapped_column(Float, nullable=False)
    
    # 24h stats
    volume_24h: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    price_change_24h: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    price_change_pct_24h: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    
    # Status
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)
    
    # Timestamps
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    
    # Relationships
    candles_5m: Mapped[list["Candle"]] = relationship("Candle", foreign_keys="Candle.market_data_id", 
                                                       primaryjoin="and_(MarketData.id==Candle.market_data_id, Candle.timeframe=='5m')",
                                                       cascade="all, delete-orphan")
    candles_15m: Mapped[list["Candle"]] = relationship("Candle", foreign_keys="Candle.market_data_id",
                                                        primaryjoin="and_(MarketData.id==Candle.market_data_id, Candle.timeframe=='15m')",
                                                        cascade="all, delete-orphan")
    
    __table_args__ = (
        UniqueConstraint("symbol", name="uq_market_data_symbol"),
    )
    
    def __repr__(self) -> str:
        return f"<MarketData(symbol='{self.symbol}', market_id={self.market_id})>"


class Candle(Base):
    __tablename__ = "candles"
    
    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    market_data_id: Mapped[int] = mapped_column(ForeignKey("market_data.id", ondelete="CASCADE"), nullable=False, index=True)
    
    timeframe: Mapped[str] = mapped_column(String(10), nullable=False, index=True)  # "5m", "15m", "1h"
    
    # OHLCV
    timestamp: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    open: Mapped[float] = mapped_column(Float, nullable=False)
    high: Mapped[float] = mapped_column(Float, nullable=False)
    low: Mapped[float] = mapped_column(Float, nullable=False)
    close: Mapped[float] = mapped_column(Float, nullable=False)
    volume: Mapped[float] = mapped_column(Float, nullable=False)
    
    # Indicators (computed)
    ema_fast: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    ema_slow: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    macd_line: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    macd_signal: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    macd_hist: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    rsi: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    vwap: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    atr: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    
    # HTF indicators (for 5m candles)
    ema_fast_htf: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    ema_slow_htf: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    
    # Signals
    long_cond: Mapped[bool] = mapped_column(default=False, nullable=False)
    short_cond: Mapped[bool] = mapped_column(default=False, nullable=False)
    htf_bull: Mapped[bool] = mapped_column(default=False, nullable=False)
    htf_bear: Mapped[bool] = mapped_column(default=False, nullable=False)
    
    __table_args__ = (
        UniqueConstraint("market_data_id", "timeframe", "timestamp", name="uq_candle_unique"),
        Index("ix_candles_market_tf_time", "market_data_id", "timeframe", "timestamp"),
    )
    
    def __repr__(self) -> str:
        return f"<Candle(symbol_id={self.market_data_id}, tf='{self.timeframe}', time={self.timestamp}, close={self.close})>"