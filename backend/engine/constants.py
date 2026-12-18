"""Constants and default configuration for the Lighter trading bot."""

# Pine Script Strategy Parameters (must remain unchanged per user constraint)
STRATEGY_PARAMS = {
    "ema_fast": 9,
    "ema_slow": 21,
    "rsi": 14,
    "atr": 14,
    "macd_fast": 12,
    "macd_slow": 26,
    "macd_signal": 9,
}

# Default configuration (from PDF analysis)
DEFAULT_CONFIG = {
    # Risk Management
    "max_open_trades": 5,
    "max_daily_loss_usd": 25.0,
    "cooldown_minutes": 30,
    
    # Capital & Leverage
    "trade_usd": 150.0,           # Fixed notional per position (P1: will become risk-based)
    "leverage": 5,
    "margin_mode": "cross",
    "slippage": 0.01,             # 1% slippage assumption
    
    # Entry/Exit Parameters
    "tp_pct": 0.03,               # 3% fixed take profit (P3: will become partial TP)
    "atr_sl_multiplier": 2.0,     # 2×ATR(14) stop loss (P2: will become adaptive)
    
    # Trailing Stop (P4: will become vol-normalized)
    "trailing_enabled": True,
    "trailing_activation_pct": 0.008,   # 0.8% activation
    "trailing_distance_pct": 0.004,     # 0.4% distance
    "trailing_poll_seconds": 10.0,
    
    # Recovery Stop
    "recovery_sl_pct": 0.006,     # 0.6% recovery stop
    
    # Scanner Settings
    "scan_interval_minutes": 5,
    "warmup_bars": 150,
    "workers": 8,
    "symbol_qta": 30,
    "min_24h_volume": None,
    
    # Network
    "network": "mainnet",
    "live_trading": False,
    "account_index": 0,
    "api_key_index": 4,
    "api_private_key": None,
    
    # Telegram
    "telegram_token": None,
    "telegram_chat_id": None,
}

TRUE_VALUES = {"1", "true", "yes", "on"}

# Lighter API endpoints
LIGHTER_HOSTS = {
    "mainnet": "mainnet.zklighter.elliot.ai",
    "testnet": "testnet.zklighter.elliot.ai",
}

BAR_MS = 300_000          # 5m in milliseconds
HTF_BAR_MS = 900_000      # 15m in milliseconds
BOUNDARY_DELAY = 4        # seconds after candle close
MARKETS_REFRESH_SECONDS = 6 * 3600

# Fee assumptions (from historical data)
MAKER_FEE = 0.0002        # 0.02%
TAKER_FEE = 0.0005        # 0.05%
INTEGRATOR_FEE = 0.0      # Always 0 in historical data

# Funding (unavailable in historical data - placeholder)
DEFAULT_FUNDING_RATE = 0.0001  # 0.01% per 8h (placeholder)