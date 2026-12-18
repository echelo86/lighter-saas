"""Signal generation with TP/SL calculation for the Lighter trading strategy."""
from __future__ import annotations

import math
import time
import threading
from dataclasses import dataclass
from typing import Optional

import pandas as pd

from .constants import DEFAULT_CONFIG
from .settings import Settings


@dataclass
class RawSignal:
    """Raw signal from strategy analysis (before TP/SL calculation)."""
    coin: str
    side: str              # "LONG" or "SHORT"
    price: float
    atr: float
    bar_time: str


@dataclass
class TradeSignal:
    """Complete trade signal with TP/SL and risk metrics."""
    coin: str
    side: str
    price: float
    tp: float
    sl: float
    tp_pct: float
    sl_dist: float        # absolute distance from entry to stop
    rr: float             # risk/reward ratio
    bar_time: str
    quantity: float       # calculated position size
    notional: float       # position notional value
    risk_usd: float       # dollar risk at initial stop


class SignalGenerator:
    """Generates trade signals with position sizing and risk management."""
    
    def __init__(self, settings: Settings):
        self.settings = settings
        self.cooldowns: dict[tuple[str, str], float] = {}
        self._lock = threading.RLock()
    
    def make_signal(self, raw: RawSignal, equity: float, atr_percentile: float = 0.5) -> TradeSignal:
        """Create complete trade signal with TP/SL and position sizing."""
        price, atr = raw.price, raw.atr
        sign = 1 if raw.side == "LONG" else -1
        
        # Calculate stops and targets using adaptive logic
        tp_pct = self._calculate_tp_pct(atr_percentile)
        sl_multiplier = self._calculate_sl_multiplier(atr_percentile)
        
        tp = price * (1 + sign * tp_pct)
        sl = price - sign * atr * sl_multiplier
        risk = abs(price - sl)
        
        # Position sizing (P1: risk-based sizing)
        quantity, notional, risk_usd = self._calculate_position_size(
            price, risk, equity, atr_percentile
        )
        
        rr = abs(tp - price) / risk if risk > 0 else 0.0
        
        return TradeSignal(
            coin=raw.coin,
            side=raw.side,
            price=price,
            tp=tp,
            sl=sl,
            tp_pct=tp_pct,
            sl_dist=risk,
            rr=rr,
            bar_time=raw.bar_time,
            quantity=quantity,
            notional=notional,
            risk_usd=risk_usd,
        )
    
    def _calculate_tp_pct(self, atr_percentile: float) -> float:
        """Calculate adaptive take profit percentage based on volatility regime."""
        base_tp = self.settings.tp_pct
        
        # P3: Partial TP - wider target for high volatility
        if atr_percentile > 0.75:      # High vol: wider target
            return base_tp * 1.5
        elif atr_percentile < 0.25:    # Low vol: tighter target
            return base_tp * 0.75
        return base_tp
    
    def _calculate_sl_multiplier(self, atr_percentile: float) -> float:
        """Calculate adaptive SL multiplier based on volatility regime (P2)."""
        base_mult = self.settings.atr_sl_multiplier
        
        # P2: Adaptive SL - wider in high vol, tighter in low vol
        if atr_percentile > 0.75:      # High vol: wider stop
            return base_mult * 1.5
        elif atr_percentile < 0.25:    # Low vol: tighter stop
            return base_mult * 0.75
        return base_mult
    
    def _calculate_position_size(
        self, 
        price: float, 
        risk_per_unit: float, 
        equity: float,
        atr_percentile: float
    ) -> tuple[float, float, float]:
        """Calculate position size using risk-based sizing (P1).
        
        Returns: (quantity, notional, risk_usd)
        """
        # Risk per trade as % of equity (default 1% risk per trade)
        risk_pct = 0.01  # 1% of equity per trade
        
        # Adjust risk based on volatility regime
        if atr_percentile > 0.75:
            risk_pct *= 0.7   # Reduce risk in high vol
        elif atr_percentile < 0.25:
            risk_pct *= 1.2   # Slightly increase in low vol
        
        max_risk_usd = equity * risk_pct
        
        # Also respect max daily loss limit
        max_daily = self.settings.max_daily_loss or float('inf')
        max_risk_usd = min(max_risk_usd, max_daily * 0.2)  # Max 20% of daily limit per trade
        
        # Calculate quantity based on risk
        if risk_per_unit > 0:
            quantity = max_risk_usd / risk_per_unit
        else:
            quantity = 0
        
        notional = quantity * price
        risk_usd = quantity * risk_per_unit
        
        # Cap at max notional per trade (safety)
        max_notional = self.settings.trade_usd * 2  # Allow up to 2x default
        if notional > max_notional:
            scale = max_notional / notional
            quantity *= scale
            notional = max_notional
            risk_usd *= scale
        
        # Minimum notional check
        min_notional = 10.0
        if notional < min_notional:
            quantity = 0
            notional = 0
            risk_usd = 0
        
        return quantity, notional, risk_usd
    
    def check_cooldown(self, coin: str, side: str, now: float | None = None) -> bool:
        """Check if cooldown period has passed for this symbol/side (without updating).
        
        ``now`` allows callers (e.g. the backtester) to use simulated time
        instead of the wall clock.
        """
        with self._lock:
            cooldown_seconds = self.settings.cooldown_minutes * 60
            current = time.time() if now is None else float(now)
            elapsed = current - self.cooldowns.get((coin, side), 0)
            return elapsed >= cooldown_seconds
    
    def set_cooldown(self, coin: str, side: str, now: float | None = None) -> None:
        """Set cooldown timestamp after a trade is executed.
        
        ``now`` allows callers (e.g. the backtester) to use simulated time
        instead of the wall clock.
        """
        with self._lock:
            self.cooldowns[(coin, side)] = time.time() if now is None else float(now)
    
    def analyze_token(
        self, 
        coin: str, 
        df5: pd.DataFrame, 
        df15: pd.DataFrame,
        now: float | None = None
    ) -> Optional[RawSignal]:
        """Analyze a single token for entry signals."""
        from .indicators import add_indicators, add_signals
        
        if len(df5) < 30 or len(df15) < 15:
            return None
        
        df = add_signals(add_indicators(df5, df15))
        last_bar = df.iloc[-1]
        
        long_signal = bool(last_bar.get("long_cond", False))
        short_signal = bool(last_bar.get("short_cond", False))
        
        if not (long_signal or short_signal):
            return None
        
        price = float(last_bar.close)
        atr = float(last_bar.atr) if not math.isnan(last_bar.atr) else price * 0.01
        
        return RawSignal(
            coin=coin,
            side="LONG" if long_signal else "SHORT",
            price=price,
            atr=atr,
            bar_time=last_bar.name.strftime("%Y-%m-%d %H:%M:%S UTC"),
        )
    
    def calculate_atr_percentile(self, df5: pd.DataFrame, lookback: int = 100) -> float:
        """Calculate current ATR percentile vs recent history for volatility regime detection."""
        if len(df5) < lookback:
            return 0.5
        
        # The caller may pass raw OHLCV candles (no indicators yet)
        if "atr" in df5.columns:
            atr_series = df5["atr"]
        else:
            from .constants import STRATEGY_PARAMS
            from .indicators import pine_atr
            atr_series = pine_atr(df5, STRATEGY_PARAMS["atr"])
        
        recent_atr = atr_series.tail(lookback).dropna()
        if len(recent_atr) < 10:
            return 0.5
        
        current_atr = recent_atr.iloc[-1]
        percentile = (recent_atr < current_atr).sum() / len(recent_atr)
        return float(percentile)