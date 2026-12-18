"""WebSocket schemas."""
import enum
from typing import Any, Optional, Dict, List
from pydantic import BaseModel, Field


class WSMessageType(str, enum.Enum):
    # Connection
    CONNECTED = "connected"
    DISCONNECTED = "disconnected"
    PING = "ping"
    PONG = "pong"
    ERROR = "error"
    
    # Auth
    AUTH_REQUIRED = "auth_required"
    AUTH_SUCCESS = "auth_success"
    AUTH_FAILED = "auth_failed"
    
    # Bot config
    BOT_CONFIG_CREATED = "bot_config_created"
    BOT_CONFIG_UPDATED = "bot_config_updated"
    BOT_CONFIG_DELETED = "bot_config_deleted"
    BOT_CONFIG_STARTED = "bot_config_started"
    BOT_CONFIG_STOPPED = "bot_config_stopped"
    
    # Positions
    POSITION_OPENED = "position_opened"
    POSITION_UPDATED = "position_updated"
    POSITION_CLOSED = "position_closed"
    POSITION_PARTIAL_EXIT = "position_partial_exit"
    POSITION_TRAILING_ACTIVATED = "position_trailing_activated"
    POSITION_RECOVERY_MODE = "position_recovery_mode"
    
    # Trades
    TRADE_PLACED = "trade_placed"
    TRADE_FILLED = "trade_filled"
    TRADE_CANCELLED = "trade_cancelled"
    TRADE_FAILED = "trade_failed"
    
    # Scanner
    SCANNER_SIGNAL = "scanner_signal"
    SCANNER_SCAN_COMPLETE = "scanner_scan_complete"
    SCANNER_ERROR = "scanner_error"
    
    # Backtest
    BACKTEST_STARTED = "backtest_started"
    BACKTEST_PROGRESS = "backtest_progress"
    BACKTEST_COMPLETED = "backtest_completed"
    BACKTEST_FAILED = "backtest_failed"
    
    # Market data
    CANDLE_UPDATE = "candle_update"
    TICKER_UPDATE = "ticker_update"
    ORDERBOOK_UPDATE = "orderbook_update"
    
    # Account
    BALANCE_UPDATE = "balance_update"
    MARGIN_UPDATE = "margin_update"
    
    # Notifications
    NOTIFICATION = "notification"
    ALERT = "alert"


class WSMessage(BaseModel):
    type: WSMessageType
    payload: Dict[str, Any] = Field(default_factory=dict)
    timestamp: float  # Unix timestamp
    request_id: Optional[str] = None


class WSAuthMessage(BaseModel):
    type: WSMessageType = WSMessageType.AUTH_REQUIRED
    payload: dict = Field(default_factory=dict)


class WSSubscribeMessage(BaseModel):
    type: WSMessageType
    payload: dict = Field(default_factory=dict)
    channels: List[str] = Field(default_factory=list)


class WSUnsubscribeMessage(BaseModel):
    type: WSMessageType
    payload: dict = Field(default_factory=dict)
    channels: List[str] = Field(default_factory=list)


# Channel names
class WSChannels:
    POSITIONS = "positions"
    TRADES = "trades"
    BOT_CONFIGS = "bot_configs"
    SCANNER = "scanner"
    BACKTEST = "backtest"
    MARKET_DATA = "market_data"
    ACCOUNT = "account"
    NOTIFICATIONS = "notifications"
    ALL = "all"


def create_ws_message(
    msg_type: WSMessageType,
    payload: Dict[str, Any],
    request_id: Optional[str] = None
) -> WSMessage:
    """Create a WebSocket message."""
    import time
    return WSMessage(
        type=msg_type,
        payload=payload,
        timestamp=time.time(),
        request_id=request_id
    )