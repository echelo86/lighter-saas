"""Market data schemas."""
from typing import Optional, List
from datetime import datetime
from pydantic import BaseModel


class MarketDataResponse(BaseModel):
    id: int
    symbol: str
    market_id: int
    base_currency: str
    quote_currency: str
    min_order_size: float
    tick_size: float
    maker_fee: float
    taker_fee: float
    volume_24h: float
    price_change_24h: float
    price_change_pct_24h: float
    is_active: bool
    updated_at: datetime

    class Config:
        from_attributes = True


class CandleResponse(BaseModel):
    id: int
    market_data_id: int
    timeframe: str
    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float
    ema_fast: Optional[float] = None
    ema_slow: Optional[float] = None
    macd_line: Optional[float] = None
    macd_signal: Optional[float] = None
    macd_hist: Optional[float] = None
    rsi: Optional[float] = None
    vwap: Optional[float] = None
    atr: Optional[float] = None
    ema_fast_htf: Optional[float] = None
    ema_slow_htf: Optional[float] = None
    long_cond: bool = False
    short_cond: bool = False
    htf_bull: bool = False
    htf_bear: bool = False

    class Config:
        from_attributes = True


class CandleListResponse(BaseModel):
    candles: List[CandleResponse]
    total: int
    symbol: str
    timeframe: str


class SymbolInfo(BaseModel):
    symbol: str
    market_id: int
    base_currency: str
    quote_currency: str
    min_order_size: float
    tick_size: float
    maker_fee: float
    taker_fee: float
    volume_24h: float
    price_change_24h: float
    price_change_pct_24h: float
    has_candles_5m: bool = False
    has_candles_15m: bool = False
    candle_count_5m: int = 0
    candle_count_15m: int = 0
    earliest_candle: Optional[datetime] = None
    latest_candle: Optional[datetime] = None


class MarketDataListResponse(BaseModel):
    markets: List[MarketDataResponse]
    total: int