"""Trade schemas."""
from typing import Optional
from datetime import datetime
from pydantic import BaseModel
from models.trade import TradeStatus, TradeSide, TradeType


class TradeBase(BaseModel):
    symbol: str
    side: TradeSide
    trade_type: TradeType
    price: float
    quantity: float
    fee: float = 0.0
    fee_asset: str = "USDC"


class TradeResponse(TradeBase):
    id: int
    uuid: str
    owner_id: int
    position_id: int
    status: TradeStatus
    filled_quantity: float
    remaining_quantity: float
    pnl: float
    pnl_r: float
    exchange_order_id: Optional[str] = None
    exchange_fill_id: Optional[str] = None
    created_at: datetime
    filled_at: Optional[datetime] = None
    updated_at: datetime

    class Config:
        from_attributes = True


class TradeSummary(BaseModel):
    id: int
    uuid: str
    symbol: str
    side: TradeSide
    trade_type: TradeType
    status: TradeStatus
    price: float
    quantity: float
    filled_quantity: float
    pnl: float
    pnl_r: float
    created_at: datetime
    filled_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class TradeListResponse(BaseModel):
    trades: list[TradeResponse]
    total: int
    page: int
    page_size: int