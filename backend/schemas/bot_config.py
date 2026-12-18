"""Bot configuration schemas."""
from typing import Optional, List
from datetime import datetime
from pydantic import BaseModel, Field, validator


class BotConfigBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = None
    is_live: bool = False
    is_paper: bool = True
    network: str = Field(default="mainnet", pattern="^(mainnet|testnet)$")

    # Risk Management
    max_open_trades: int = Field(default=5, ge=1, le=50)
    max_daily_loss_usd: float = Field(default=25.0, ge=0)
    cooldown_minutes: int = Field(default=30, ge=0)

    # Capital & Leverage
    trade_usd: float = Field(default=150.0, ge=10)
    leverage: int = Field(default=5, ge=1, le=20)
    margin_mode: str = Field(default="cross", pattern="^(cross|isolated)$")
    slippage: float = Field(default=0.01, ge=0, le=0.5)

    # Position Management
    tp_pct: float = Field(default=0.03, ge=0.001, le=1.0)
    atr_sl_multiplier: float = Field(default=2.0, ge=0.5, le=10.0)

    # Trailing Stop
    trailing_enabled: bool = True
    trailing_activation_pct: float = Field(default=0.008, ge=0.001, le=0.5)
    trailing_distance_pct: float = Field(default=0.004, ge=0.001, le=0.5)
    trailing_poll_seconds: float = Field(default=10.0, ge=1.0, le=300.0)

    # Recovery Stop
    recovery_sl_pct: float = Field(default=0.006, ge=0.001, le=0.5)

    # Partial TP (P3)
    partial_tp_enabled: bool = False
    partial_tp_levels: List[float] = Field(default_factory=list)
    partial_tp_sizes: List[float] = Field(default_factory=list)

    # Vol-normalized trailing (P4)
    vol_normalized_trailing: bool = False

    # Portfolio limits (P5)
    max_correlation_exposure: float = Field(default=0.5, ge=0, le=1.0)
    max_sector_exposure: float = Field(default=0.3, ge=0, le=1.0)

    # Scanner
    scan_interval_minutes: int = Field(default=5, ge=1, le=60)
    warmup_bars: int = Field(default=150, ge=50, le=500)
    workers: int = Field(default=8, ge=1, le=32)
    symbol_qta: int = Field(default=30, ge=1, le=100)
    min_volume: Optional[str] = None

    # Watchlist (optional override)
    watchlist: List[str] = Field(default_factory=list)

    # Advanced
    use_risk_based_sizing: bool = True  # P1
    risk_per_trade_pct: float = Field(default=0.01, ge=0.001, le=0.1)  # 1% per trade


class BotConfigCreate(BotConfigBase):
    is_default: bool = False


class BotConfigUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = None
    is_live: Optional[bool] = None
    is_paper: Optional[bool] = None
    network: Optional[str] = Field(None, pattern="^(mainnet|testnet)$")
    max_open_trades: Optional[int] = Field(None, ge=1, le=50)
    max_daily_loss_usd: Optional[float] = Field(None, ge=0)
    cooldown_minutes: Optional[int] = Field(None, ge=0)
    trade_usd: Optional[float] = Field(None, ge=10)
    leverage: Optional[int] = Field(None, ge=1, le=20)
    margin_mode: Optional[str] = Field(None, pattern="^(cross|isolated)$")
    slippage: Optional[float] = Field(None, ge=0, le=0.5)
    tp_pct: Optional[float] = Field(None, ge=0.001, le=1.0)
    atr_sl_multiplier: Optional[float] = Field(None, ge=0.5, le=10.0)
    trailing_enabled: Optional[bool] = None
    trailing_activation_pct: Optional[float] = Field(None, ge=0.001, le=0.5)
    trailing_distance_pct: Optional[float] = Field(None, ge=0.001, le=0.5)
    trailing_poll_seconds: Optional[float] = Field(None, ge=1.0, le=300.0)
    recovery_sl_pct: Optional[float] = Field(None, ge=0.001, le=0.5)
    partial_tp_enabled: Optional[bool] = None
    partial_tp_levels: Optional[List[float]] = None
    partial_tp_sizes: Optional[List[float]] = None
    vol_normalized_trailing: Optional[bool] = None
    max_correlation_exposure: Optional[float] = Field(None, ge=0, le=1.0)
    max_sector_exposure: Optional[float] = Field(None, ge=0, le=1.0)
    scan_interval_minutes: Optional[int] = Field(None, ge=1, le=60)
    warmup_bars: Optional[int] = Field(None, ge=50, le=500)
    workers: Optional[int] = Field(None, ge=1, le=32)
    symbol_qta: Optional[int] = Field(None, ge=1, le=100)
    min_volume: Optional[str] = None
    watchlist: Optional[List[str]] = None
    use_risk_based_sizing: Optional[bool] = None
    risk_per_trade_pct: Optional[float] = Field(None, ge=0.001, le=0.1)
    is_active: Optional[bool] = None
    is_default: Optional[bool] = None


class BotConfigResponse(BotConfigBase):
    id: int
    owner_id: int
    is_active: bool
    is_default: bool
    created_at: datetime
    updated_at: datetime
    last_started_at: Optional[datetime] = None
    last_stopped_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class BotConfigSummary(BaseModel):
    id: int
    name: str
    is_active: bool
    is_live: bool
    is_paper: bool
    trade_usd: float
    leverage: int
    max_open_trades: int
    total_pnl: Optional[float] = None
    open_positions: int = 0

    class Config:
        from_attributes = True


class BotConfigCloneRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)