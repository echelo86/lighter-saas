"""Configuration management for Lighter SaaS backend."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Optional, List

from pydantic_settings import BaseSettings
from pydantic import field_validator


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    # Application
    APP_NAME: str = "Lighter Trading SaaS"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    API_PREFIX: str = "/api/v1"
    
    # Server
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    
    # Security
    SECRET_KEY: str = "your-secret-key-change-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    
    # Database
    DATABASE_URL: str = "sqlite+aiosqlite:///./lighter_saas.db"
    
    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"
    
    # Lighter API
    LIGHTER_NETWORK: str = "mainnet"
    LIGHTER_API_BASE: str = "https://mainnet.zklighter.elliot.ai/api/v1"
    LIGHTER_WS_BASE: str = "wss://mainnet.zklighter.elliot.ai/stream"
    
    # Default Trading Parameters
    DEFAULT_TRADE_USD: float = 150.0
    DEFAULT_LEVERAGE: int = 5
    DEFAULT_MAX_OPEN_TRADES: int = 5
    DEFAULT_MAX_DAILY_LOSS: float = 25.0
    DEFAULT_COOLDOWN_MINUTES: int = 30
    DEFAULT_TP_PCT: float = 0.03
    DEFAULT_ATR_SL_MULTIPLIER: float = 2.0
    DEFAULT_TRAILING_ENABLED: bool = True
    DEFAULT_TRAILING_ACTIVATION_PCT: float = 0.008
    DEFAULT_TRAILING_DISTANCE_PCT: float = 0.004
    DEFAULT_RECOVERY_SL_PCT: float = 0.006
    DEFAULT_SLIPPAGE: float = 0.01
    
    # Strategy Parameters (Pine Script replica)
    EMA_FAST: int = 9
    EMA_SLOW: int = 21
    RSI_LENGTH: int = 14
    ATR_LENGTH: int = 14
    MACD_FAST: int = 12
    MACD_SLOW: int = 26
    MACD_SIGNAL: int = 9
    
    # Scanner
    SCAN_INTERVAL_MINUTES: int = 5
    WARMUP_BARS: int = 150
    MAX_CONCURRENT_WORKERS: int = 8
    SYMBOL_QTA: int = 30
    MIN_24H_VOLUME: Optional[str] = None
    
    # Fees
    MAKER_FEE: float = 0.0002
    TAKER_FEE: float = 0.0005
    
    # CORS
    CORS_ORIGINS: str = "http://localhost:3000,http://localhost:5173,https://yourdomain.com"
    
    # Telegram (optional)
    TELEGRAM_BOT_TOKEN: Optional[str] = None
    TELEGRAM_CHAT_ID: Optional[str] = None
    
    # Data directory
    DATA_DIR: str = "./data"
    
    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]
    
    @property
    def lighter_host(self) -> str:
        hosts = {
            "mainnet": "mainnet.zklighter.elliot.ai",
            "testnet": "testnet.zklighter.elliot.ai"
        }
        return hosts.get(self.LIGHTER_NETWORK, hosts["mainnet"])
    
    @property
    def rest_url(self) -> str:
        return f"https://{self.lighter_host}/api/v1"
    
    @property
    def ws_url(self) -> str:
        return f"wss://{self.lighter_host}/stream"
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True
        # The same .env also holds engine-level settings (LIGHTER_TRADE_USD,
        # TP_PCT, ...) that are not part of the SaaS Settings model.
        extra = "ignore"


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


# Export settings instance
settings = get_settings()