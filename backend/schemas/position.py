"""Position schemas."""
from typing import Optional, List
from datetime import datetime
from pydantic import BaseModel
from models.position import PositionStatus, PositionSide


class PositionBase(BaseModel):
    symbol: str
    side: PositionSide
    entry_price: float
    quantity: float
    notional: float
    leverage: int
    initial_stop: float
    initial_tp: float
    risk_usd: float
    risk_r: float


class PositionResponse(PositionBase):
    id: int
    uuid: str
    owner_id: int
    bot_config_id: int
    status: PositionStatus
    current_quantity: float
    remaining_quantity: float
    current_stop: float
    trailing_activated: bool
    trailing_high: float
    recovery_mode: bool
    realized_pnl: float
    unrealized_pnl: float
    total_fees: float
    entry_fee: float = 0.0
    funding_paid: float
    max_favorable_pct: float
    max_adverse_pct: float
    exit_price: Optional[float] = None
    exit_reason: Optional[str] = None
    partial_exits: List[dict] = []
    partial_tp_levels_hit: List[dict] = []
    entry_time: datetime
    exit_time: Optional[datetime] = None
    updated_at: datetime

    class Config:
        from_attributes = True


class PositionSummary(BaseModel):
    id: int
    uuid: str
    bot_config_id: Optional[int] = None
    symbol: str
    side: PositionSide
    status: PositionStatus
    entry_price: float
    current_price: Optional[float] = None
    quantity: float
    remaining_quantity: float
    notional: float
    leverage: int
    unrealized_pnl: float
    realized_pnl: float
    entry_fee: float = 0.0
    total_pnl: float
    pnl_pct: float
    current_stop: float
    trailing_activated: bool
    entry_time: datetime
    exit_time: Optional[datetime] = None

    class Config:
        from_attributes = True


class PositionUpdate(BaseModel):
    current_price: Optional[float] = None
    current_stop: Optional[float] = None
    trailing_activated: Optional[bool] = None
    trailing_high: Optional[float] = None
    recovery_mode: Optional[bool] = None
    unrealized_pnl: Optional[float] = None
    max_favorable_pct: Optional[float] = None
    max_adverse_pct: Optional[float] = None
    status: Optional[PositionStatus] = None
    exit_price: Optional[float] = None
    exit_reason: Optional[str] = None


class ClosePositionRequest(BaseModel):
    reason: str = "manual_close"
    quantity: Optional[float] = None  # None = close all