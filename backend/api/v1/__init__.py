"""API v1 package."""
from .auth import router as auth_router
from .users import router as users_router
from .bot_configs import router as bot_configs_router
from .positions import router as positions_router
from .trades import router as trades_router
from .market_data import router as market_data_router
from .backtest import router as backtest_router
from .websocket import router as websocket_router

__all__ = [
    "auth_router",
    "users_router",
    "bot_configs_router",
    "positions_router",
    "trades_router",
    "market_data_router",
    "backtest_router",
    "websocket_router",
]