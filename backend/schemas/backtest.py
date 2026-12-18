"""Backtest schemas."""
from typing import Optional, List
from datetime import datetime
from pydantic import BaseModel, Field
from models.backtest import BacktestStatus


class BacktestCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = None
    bot_config_id: Optional[int] = None
    symbol: str = Field(..., min_length=1, max_length=50)
    timeframe: str = Field(default="5m", pattern="^(5m|15m|1h)$")
    start_date: datetime
    end_date: datetime

    # Optional config overrides (if not using bot_config_id)
    trade_usd: Optional[float] = Field(None, ge=10)
    leverage: Optional[int] = Field(None, ge=1, le=20)
    max_open_trades: Optional[int] = Field(None, ge=1, le=50)
    tp_pct: Optional[float] = Field(None, ge=0.001, le=1.0)
    atr_sl_multiplier: Optional[float] = Field(None, ge=0.5, le=10.0)
    trailing_enabled: Optional[bool] = None
    trailing_activation_pct: Optional[float] = Field(None, ge=0.001, le=0.5)
    trailing_distance_pct: Optional[float] = Field(None, ge=0.001, le=0.5)
    partial_tp_enabled: Optional[bool] = None
    partial_tp_levels: Optional[List[float]] = None
    partial_tp_sizes: Optional[List[float]] = None


class BacktestResponse(BaseModel):
    id: int
    uuid: str
    owner_id: int
    bot_config_id: Optional[int] = None
    name: str
    description: Optional[str] = None
    symbol: str
    timeframe: str
    start_date: datetime
    end_date: datetime
    config_snapshot: dict
    status: BacktestStatus
    progress: float
    current_bar: int
    total_bars: int
    total_trades: int = 0
    winning_trades: int = 0
    losing_trades: int = 0
    win_rate: float = 0.0
    total_pnl: float = 0.0
    total_pnl_pct: float = 0.0
    total_pnl_r: float = 0.0
    max_drawdown: float = 0.0
    max_drawdown_pct: float = 0.0
    sharpe_ratio: Optional[float] = None
    sortino_ratio: Optional[float] = None
    profit_factor: Optional[float] = None
    expectancy: Optional[float] = None
    avg_win: float = 0.0
    avg_loss: float = 0.0
    avg_win_r: float = 0.0
    avg_loss_r: float = 0.0
    largest_win: float = 0.0
    largest_loss: float = 0.0
    largest_win_r: float = 0.0
    largest_loss_r: float = 0.0
    avg_trade_duration_minutes: float = 0.0
    avg_bars_in_trade: float = 0.0
    total_fees: float = 0.0
    total_funding: float = 0.0
    error_message: Optional[str] = None
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class BacktestSummary(BaseModel):
    id: int
    uuid: str
    name: str
    symbol: str
    timeframe: str
    start_date: datetime
    end_date: datetime
    status: BacktestStatus
    progress: float
    total_trades: int
    win_rate: float
    total_pnl: float
    total_pnl_pct: float
    max_drawdown_pct: float
    created_at: datetime
    completed_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class BacktestResults(BaseModel):
    run: BacktestResponse
    equity_curve: List[dict]
    drawdown_curve: List[dict]
    monthly_returns: List[dict]
    trades: List[dict]


class BacktestComparisonRequest(BaseModel):
    backtest_ids: List[int] = Field(..., min_length=2, max_length=10)


class BacktestComparisonResponse(BaseModel):
    runs: List[BacktestSummary]
    metrics_comparison: List[dict]
    equity_curves: List[List[dict]]