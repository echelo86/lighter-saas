"""Configuration management for Lighter Paper Trader - reads from .env file."""
import os
import re
import threading
from pathlib import Path
from typing import Optional, Dict, Union

from .constants import DEFAULT_CONFIG, LIGHTER_HOSTS, TRUE_VALUES


def parse_env_file(path: Path) -> Dict[str, str]:
    """Parse .env file into dictionary."""
    values: dict[str, str] = {}
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return values
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        values[key.strip()] = value
    return values


def parse_volume_threshold(value: Optional[str]) -> Optional[float]:
    """Convert volume threshold like 100K, 1.5M, 1B to float."""
    text = (value or "").strip().upper()
    if not text:
        return None
    match = re.fullmatch(r"(\d+(?:\.\d+)?)([KMB])", text)
    if not match:
        raise ValueError("MIN_24H_VOLUME must use format 10K, 100K, 1M, 10M, 100M or 1B")
    return float(match.group(1)) * {"K": 1e3, "M": 1e6, "B": 1e9}[match.group(2)]


class Settings:
    """Bot parameters loaded from .env file with hot-reload support."""
    
    def __init__(self, path: Optional[Path] = None, values: Optional[Dict[str, str]] = None) -> None:
        self.path = path or self._default_env_path()
        self.values = values
        self.lock = threading.RLock()
        self.reload()
    
    @staticmethod
    def _default_env_path() -> Path:
        """Resolve the .env path in both host and container layouts.
        
        In the container the engine lives at /app/engine, so the project root
        computed from three parents would be "/" and the .env mounted at
        /app/.env would never be found. Check the common locations instead.
        """
        here = Path(__file__).resolve()
        candidates = [
            here.parent.parent / ".env",         # backend/.env (host) or /app/.env (container)
            here.parent.parent.parent / ".env",  # project root .env (host)
            Path.cwd() / ".env",
            Path("/app/.env"),
        ]
        for candidate in candidates:
            if candidate.exists():
                return candidate
        return candidates[0]
    
    def reload(self) -> None:
        """Reload settings from .env file or provided values dict."""
        env = dict(self.values) if self.values is not None else parse_env_file(self.path)
        
        def get(name: str, default: str = "") -> str:
            value = env.get(name)
            if value is None and self.values is None:
                value = os.getenv(name)
            return default if value is None or value == "" else value.strip()
        
        def number(name: str, default: float, *, positive: bool = True) -> float:
            try:
                value = float(get(name, str(default)))
            except ValueError as exc:
                raise ValueError(f"{name} must be a number") from exc
            if positive and value <= 0:
                raise ValueError(f"{name} must be greater than zero")
            return value
        
        def optional_positive(name: str) -> Optional[float]:
            raw = get(name)
            if not raw:
                return None
            value = float(raw)
            if value <= 0:
                raise ValueError(f"{name} must be greater than zero")
            return value
        
        max_open = get("LIGHTER_MAX_OPEN_TRADE") or get("MAX_OPEN_TRADE")
        watchlist = [item.strip().upper() for item in get("WATCHLIST").split(",") if item.strip()]
        
        with self.lock:
            # Start with defaults
            self.__dict__.update(DEFAULT_CONFIG)
            
            # Override with .env values
            self.__dict__.update({
                "live_trading": get("LIGHTER_LIVE_TRADING", "false").lower() in TRUE_VALUES,
                "network": get("LIGHTER_NETWORK", "mainnet").lower(),
                "account_index": int(get("LIGHTER_ACCOUNT_INDEX", "0")),
                "api_key_index": int(get("LIGHTER_API_KEY_INDEX", "4")),
                "api_private_key": get("LIGHTER_API_PRIVATE_KEY"),
                "trade_usd": number("LIGHTER_TRADE_USD", 0.0, positive=False),
                "min_free_margin": number("LIGHTER_MIN_FREE_MARGIN", 10.0, positive=False),
                "leverage": max(1, int(float(get("LIGHTER_LEVERAGE", "1")))),
                "margin_mode": get("LIGHTER_MARGIN_MODE", "cross").lower(),
                "slippage": number("LIGHTER_SLIPPAGE", 0.01),
                "tp_pct": number("TP_PCT", 0.03),
                "atr_sl_multiplier": number("ATR_SL_MULTIPLIER", 1.0),
                "max_open_trade": int(max_open) if max_open else None,
                "max_daily_loss": optional_positive("MAX_DAILY_LOSS_USDC"),
                "trailing_enabled": get("TRAILING_STOP_ENABLED", "true").lower() in TRUE_VALUES,
                "trailing_activation_pct": number("TRAILING_ACTIVATION_PCT", 0.01),
                "trailing_distance_pct": number("TRAILING_DISTANCE_PCT", 0.005),
                "trailing_poll_seconds": max(1.0, number("TRAILING_POLL_SECONDS", 10.0)),
                "recovery_sl_pct": number("PROTECTION_RECOVERY_SL_PCT", 0.006),
                "scan_interval_minutes": max(1, int(get("SCAN_INTERVAL_MINUTES", "5"))),
                "warmup_bars": int(get("SCAN_WARMUP_BARS", "150")),
                "cooldown_minutes": int(get("COOLDOWN_MINUTES", "30")),
                "workers": max(1, min(8, int(get("MAX_CONCURRENT_WORKERS", "8")))),
                "watchlist": watchlist,
                "symbol_qta": int(get("SYMBOL_QTA", "30")),
                "min_volume": parse_volume_threshold(get("MIN_24H_VOLUME")),
                "telegram_token": get("TELEGRAM_BOT_TOKEN"),
                "telegram_chat_id": get("TELEGRAM_CHAT_ID"),
            })
            
            # Validation
            if self.max_open_trade is not None and self.max_open_trade <= 0:
                raise ValueError("MAX_OPEN_TRADE must be greater than zero")
            if self.symbol_qta <= 0:
                raise ValueError("SYMBOL_QTA must be greater than zero")
            if self.network not in LIGHTER_HOSTS:
                raise ValueError(f"Unsupported Lighter network: {self.network}")
    
    @property
    def host(self) -> str:
        return LIGHTER_HOSTS[self.network]
    
    @property
    def rest_url(self) -> str:
        return f"https://{self.host}/api/v1"
    
    @property
    def base_url(self) -> str:
        return f"https://{self.host}"
    
    @property
    def ws_url(self) -> str:
        return f"wss://{self.host}/stream"
    
    @property
    def history_bars(self) -> tuple[int, int]:
        bars_5m = 50 + self.warmup_bars
        return bars_5m, max(bars_5m // 3 + self.warmup_bars, self.warmup_bars)


def load_settings(path: Optional[Path] = None, values: Optional[Dict[str, str]] = None) -> Settings:
    """Factory function to create Settings instance."""
    return Settings(path, values)