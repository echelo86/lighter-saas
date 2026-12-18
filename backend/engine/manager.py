"""Position Manager - handles all position lifecycle logic including stops, trailing, partial exits."""
from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from .position import Position, PositionState, Fill
from .settings import Settings
from .constants import TAKER_FEE, MAKER_FEE


@dataclass
class PositionManagerConfig:
    """Configuration for position management (can be tuned independently)."""
    # Stop loss
    atr_sl_multiplier: float = 2.0
    
    # Take profit
    tp_pct: float = 0.03
    
    # Partial TP levels (P3: partial take profit)
    partial_tp_levels: list[float] = None  # e.g., [0.015, 0.03, 0.05] for 1.5%, 3%, 5%
    partial_tp_sizes: list[float] = None   # e.g., [0.3, 0.3, 0.4] - fraction of position at each level
    
    # Trailing stop (P4: vol-normalized)
    trailing_enabled: bool = True
    trailing_activation_pct: float = 0.008   # 0.8%
    trailing_distance_pct: float = 0.004     # 0.4%
    
    # Recovery stop
    recovery_sl_pct: float = 0.006  # 0.6%
    
    # Risk limits
    max_concurrent_positions: int = 5
    max_daily_loss_usd: float = 25.0
    max_correlation_exposure: float = 0.5  # Max fraction of portfolio in correlated assets
    
    # Fees
    maker_fee: float = MAKER_FEE
    taker_fee: float = TAKER_FEE
    
    def __post_init__(self):
        if self.partial_tp_levels is None:
            # Default: 3 partial TPs at 1.5%, 3%, 5% with 30%, 30%, 40% allocation
            self.partial_tp_levels = [0.015, 0.03, 0.05]
            self.partial_tp_sizes = [0.3, 0.3, 0.4]
        
        # Ensure sizes sum to 1
        total = sum(self.partial_tp_sizes)
        if total > 0:
            self.partial_tp_sizes = [s / total for s in self.partial_tp_sizes]


class PositionManager:
    """Manages position lifecycle: entry, stops, trailing, partial exits, risk limits."""
    
    def __init__(self, config: PositionManagerConfig, settings: Settings):
        self.config = config
        self.settings = settings
        self.positions: dict[str, Position] = {}
        self.closed_positions: list[Position] = []
        self.daily_pnl: float = 0.0
        self.daily_reset_date: datetime = datetime.utcnow().date()
    
    def _reset_daily_if_needed(self, current_time: datetime) -> None:
        """Reset daily PnL tracking if new day."""
        if current_time.date() > self.daily_reset_date:
            self.daily_pnl = 0.0
            self.daily_reset_date = current_time.date()
    
    def can_open_position(self, current_time: datetime, notional: float) -> tuple[bool, str]:
        """Check if a new position can be opened."""
        self._reset_daily_if_needed(current_time)
        
        # Check max concurrent
        open_count = sum(1 for p in self.positions.values() if p.is_open)
        if open_count >= self.config.max_concurrent_positions:
            return False, f"Max concurrent positions ({self.config.max_concurrent_positions}) reached"
        
        # Check daily loss limit
        if self.daily_pnl <= -self.config.max_daily_loss_usd:
            return False, f"Daily loss limit (${self.config.max_daily_loss_usd}) reached"
        
        # Check margin (simplified - would need actual margin calculation)
        # For now just check notional vs some max
        total_notional = sum(p.notional for p in self.positions.values() if p.is_open)
        max_total_notional = self.settings.trade_usd * self.config.max_concurrent_positions * 2
        if total_notional + notional > max_total_notional:
            return False, f"Max total notional exceeded"
        
        return True, "OK"
    
    def open_position(
        self,
        symbol: str,
        side: str,
        entry_price: float,
        quantity: float,
        notional: float,
        leverage: float,
        atr: float,
        timestamp: datetime,
        risk_usd: float,
    ) -> Position:
        """Open a new position with initial stop and take profit."""
        
        sign = 1 if side == "LONG" else -1
        
        # Initial stop: ATR-based
        initial_stop = entry_price - sign * atr * self.config.atr_sl_multiplier
        
        # Initial take profit
        initial_tp = entry_price * (1 + sign * self.config.tp_pct)
        
        # Risk in R
        risk_per_unit = abs(entry_price - initial_stop)
        risk_r = risk_usd / risk_usd if risk_usd > 0 else 1.0  # 1R = initial risk
        
        position = Position(
            id=str(uuid.uuid4())[:8],
            symbol=symbol,
            side=side,
            entry_time=timestamp,
            entry_price=entry_price,
            quantity=quantity,
            notional=notional,
            leverage=leverage,
            initial_stop=initial_stop,
            initial_tp=initial_tp,
            risk_usd=risk_usd,
            risk_r=risk_r,
            current_stop=initial_stop,
        )
        
        # Entry fee
        entry_fee = notional * self.config.taker_fee
        position.total_fees += entry_fee
        
        self.positions[position.id] = position
        return position
    
    def update_positions(self, current_time: datetime, mark_prices: dict[str, float]) -> list[Fill]:
        """Update all open positions with current mark prices. Returns list of fills executed."""
        self._reset_daily_if_needed(current_time)
        fills = []
        
        for position in list(self.positions.values()):
            if not position.is_open:
                continue
            
            mark_price = mark_prices.get(position.symbol)
            if mark_price is None:
                continue
            
            # Update unrealized PnL and MFE/MAE
            position.update_unrealized(mark_price)
            
            # Check for stop loss hit
            if position.check_stop_hit(mark_price):
                fill = position.execute_partial_exit(
                    current_time, mark_price, 1.0, "stop_loss", self.config.taker_fee
                )
                fills.append(fill)
                self._close_position(position)
                continue
            
            # Check for full take profit hit (if no partial TPs)
            if not self.config.partial_tp_levels and position.check_tp_hit(mark_price):
                fill = position.execute_partial_exit(
                    current_time, mark_price, 1.0, "take_profit", self.config.taker_fee
                )
                fills.append(fill)
                self._close_position(position)
                continue
            
            # Check partial take profits (P3)
            if self.config.partial_tp_levels:
                tp_level = position.check_partial_tp(mark_price, self.config.partial_tp_levels)
                if tp_level is not None:
                    # Find the index of this TP level
                    tp_idx = self.config.partial_tp_levels.index(tp_level)
                    exit_pct = self.config.partial_tp_sizes[tp_idx]
                    
                    fill = position.execute_partial_exit(
                        current_time, mark_price, exit_pct, f"partial_tp_{tp_level:.1%}", self.config.taker_fee
                    )
                    fills.append(fill)
                    position.partial_tp_levels.append(tp_level)
                    
                    # If position fully closed, clean up
                    if position.current_quantity <= 0:
                        self._close_position(position)
                    continue
            
            # Update trailing stop (P4: vol-normalized)
            if self.config.trailing_enabled:
                # Get volatility-adjusted trailing params
                activation_pct, distance_pct = self._get_vol_adjusted_trailing(position)
                if position.update_trailing_stop(activation_pct, distance_pct):
                    position.state = PositionState.TRAILING
            
            # Check recovery stop
            if position.check_recovery_stop(self.config.recovery_sl_pct):
                position.state = PositionState.RECOVERY
        
        return fills
    
    def _get_vol_adjusted_trailing(self, position: Position) -> tuple[float, float]:
        """Get volatility-adjusted trailing parameters (P4).
        
        In high vol: wider activation, wider distance
        In low vol: tighter activation, tighter distance
        """
        base_activation = self.config.trailing_activation_pct
        base_distance = self.config.trailing_distance_pct
        
        # Use MFE to estimate volatility regime
        # High MFE relative to initial risk = high vol regime
        if position.risk_usd > 0:
            mfe_ratio = (position.max_favorable_pct / 100) / (position.risk_usd / position.notional)
            
            if mfe_ratio > 2.0:        # High vol regime
                return base_activation * 1.5, base_distance * 1.5
            elif mfe_ratio < 0.5:      # Low vol regime
                return base_activation * 0.7, base_distance * 0.7
        
        return base_activation, base_distance
    
    def _close_position(self, position: Position) -> None:
        """Move position to closed list and update daily PnL."""
        if position.id in self.positions:
            del self.positions[position.id]
        
        self.closed_positions.append(position)
        self.daily_pnl += position.net_pnl
    
    def force_close_all(self, current_time: datetime, mark_prices: dict[str, float]) -> list[Fill]:
        """Force close all open positions (e.g., end of day, risk limit hit)."""
        fills = []
        for position in list(self.positions.values()):
            if not position.is_open:
                continue
            
            mark_price = mark_prices.get(position.symbol, position.entry_price)
            fill = position.execute_partial_exit(
                current_time, mark_price, 1.0, "force_close", self.config.taker_fee
            )
            fills.append(fill)
            self._close_position(position)
        
        return fills
    
    def get_open_positions(self) -> list[Position]:
        """Get all currently open positions."""
        return [p for p in self.positions.values() if p.is_open]
    
    def get_position(self, position_id: str) -> Optional[Position]:
        """Get position by ID (open or closed)."""
        if position_id in self.positions:
            return self.positions[position_id]
        for p in self.closed_positions:
            if p.id == position_id:
                return p
        return None
    
    def get_portfolio_summary(self) -> dict:
        """Get current portfolio summary."""
        open_positions = self.get_open_positions()
        
        total_notional = sum(p.notional for p in open_positions)
        total_unrealized = sum(p.unrealized_pnl for p in open_positions)
        total_realized = sum(p.realized_pnl for p in self.closed_positions)
        total_fees = sum(p.total_fees for p in self.closed_positions) + sum(p.total_fees for p in open_positions)
        total_funding = sum(p.funding_paid for p in self.closed_positions) + sum(p.funding_paid for p in open_positions)
        
        return {
            "open_positions": len(open_positions),
            "total_notional": total_notional,
            "total_unrealized_pnl": total_unrealized,
            "total_realized_pnl": total_realized,
            "total_fees": total_fees,
            "total_funding": total_funding,
            "net_pnl": total_realized + total_unrealized - total_fees - total_funding,
            "daily_pnl": self.daily_pnl,
            "closed_trades": len(self.closed_positions),
        }
    
    def get_trade_history(self) -> list[dict]:
        """Get all closed trades as dictionaries."""
        return [p.to_dict() for p in self.closed_positions]


def create_position_manager(settings: Settings, overrides: dict | None = None) -> PositionManager:
    """Factory to create PositionManager with settings and optional overrides."""
    config = PositionManagerConfig(
        atr_sl_multiplier=settings.atr_sl_multiplier,
        tp_pct=settings.tp_pct,
        trailing_enabled=settings.trailing_enabled,
        trailing_activation_pct=settings.trailing_activation_pct,
        trailing_distance_pct=settings.trailing_distance_pct,
        recovery_sl_pct=settings.recovery_sl_pct,
        max_concurrent_positions=settings.max_open_trade or 5,
        max_daily_loss_usd=settings.max_daily_loss or 25.0,
    )
    
    if overrides:
        for key, value in overrides.items():
            if hasattr(config, key):
                setattr(config, key, value)
    
    return PositionManager(config, settings)