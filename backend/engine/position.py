"""Position representation and state management for paper trading."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional
import math


class PositionState(Enum):
    """Position lifecycle states."""
    OPEN = "open"
    PARTIAL_EXIT = "partial_exit"
    TRAILING = "trailing"
    RECOVERY = "recovery"
    CLOSED = "closed"
    STOPPED_OUT = "stopped_out"
    TP_HIT = "tp_hit"


@dataclass
class Fill:
    """Represents a single fill/execution."""
    timestamp: datetime
    price: float
    quantity: float
    fee: float
    side: str  # "buy" or "sell"
    is_entry: bool = False
    is_exit: bool = False
    exit_reason: str = ""


@dataclass
class Position:
    """Represents an open or closed trading position with full lifecycle tracking."""
    
    # Identity
    id: str
    symbol: str
    side: str  # "LONG" or "SHORT"
    
    # Entry
    entry_time: datetime
    entry_price: float
    quantity: float
    notional: float
    leverage: float
    initial_stop: float
    initial_tp: float
    
    # Risk metrics
    risk_usd: float
    risk_r: float  # Risk in R multiples (1R = initial risk)
    
    # Current state
    state: PositionState = PositionState.OPEN
    current_quantity: float = 0.0
    remaining_quantity: float = 0.0
    
    # Stop management
    current_stop: float = 0.0
    trailing_activated: bool = False
    trailing_high: float = 0.0  # Highest price for longs, lowest for shorts
    recovery_mode: bool = False
    
    # Partial exits tracking
    partial_exits: list[Fill] = field(default_factory=list)
    partial_tp_levels: list[float] = field(default_factory=list)  # TP levels hit
    
    # PnL tracking
    realized_pnl: float = 0.0
    unrealized_pnl: float = 0.0
    total_fees: float = 0.0
    max_favorable_pct: float = 0.0  # Max favorable excursion %
    max_adverse_pct: float = 0.0    # Max adverse excursion %
    
    # Exit
    exit_time: Optional[datetime] = None
    exit_price: Optional[float] = None
    exit_reason: str = ""
    
    # Funding (placeholder)
    funding_paid: float = 0.0
    
    def __post_init__(self):
        self.current_quantity = self.quantity
        self.remaining_quantity = self.quantity
        self.current_stop = self.initial_stop
        self.trailing_high = self.entry_price if self.side == "LONG" else self.entry_price
    
    @property
    def is_long(self) -> bool:
        return self.side == "LONG"
    
    @property
    def is_short(self) -> bool:
        return self.side == "SHORT"
    
    @property
    def is_open(self) -> bool:
        return self.state in (
            PositionState.OPEN, 
            PositionState.PARTIAL_EXIT, 
            PositionState.TRAILING,
            PositionState.RECOVERY
        )
    
    @property
    def is_closed(self) -> bool:
        return self.state in (PositionState.CLOSED, PositionState.STOPPED_OUT, PositionState.TP_HIT)
    
    @property
    def net_pnl(self) -> float:
        return self.realized_pnl + self.unrealized_pnl - self.total_fees - self.funding_paid
    
    @property
    def pnl_r(self) -> float:
        """PnL in R multiples (1R = initial risk)."""
        if self.risk_usd > 0:
            return self.net_pnl / self.risk_usd
        return 0.0
    
    def update_unrealized(self, mark_price: float) -> None:
        """Update unrealized PnL and track MFE/MAE."""
        if not self.is_open:
            return
        
        if self.is_long:
            pnl_per_unit = mark_price - self.entry_price
            favorable = (mark_price - self.entry_price) / self.entry_price
            adverse = (self.entry_price - mark_price) / self.entry_price
        else:
            pnl_per_unit = self.entry_price - mark_price
            favorable = (self.entry_price - mark_price) / self.entry_price
            adverse = (mark_price - self.entry_price) / self.entry_price
        
        self.unrealized_pnl = pnl_per_unit * self.current_quantity
        
        # Track max favorable/adverse excursion
        self.max_favorable_pct = max(self.max_favorable_pct, favorable * 100)
        self.max_adverse_pct = max(self.max_adverse_pct, adverse * 100)
        
        # Update trailing high/low
        if self.is_long:
            self.trailing_high = max(self.trailing_high, mark_price)
        else:
            self.trailing_high = min(self.trailing_high, mark_price)
    
    def check_stop_hit(self, mark_price: float) -> bool:
        """Check if stop loss is hit at current mark price."""
        if not self.is_open:
            return False
        
        if self.is_long:
            return mark_price <= self.current_stop
        else:
            return mark_price >= self.current_stop
    
    def check_tp_hit(self, mark_price: float) -> bool:
        """Check if take profit is hit at current mark price."""
        if not self.is_open:
            return False
        
        if self.is_long:
            return mark_price >= self.initial_tp
        else:
            return mark_price <= self.initial_tp
    
    def check_partial_tp(self, mark_price: float, tp_levels: list[float]) -> Optional[float]:
        """Check if any partial TP level is hit. Returns the level hit or None."""
        if not self.is_open:
            return None
        
        for level in tp_levels:
            if level in self.partial_tp_levels:
                continue
            
            if self.is_long and mark_price >= self.entry_price * (1 + level):
                return level
            elif self.is_short and mark_price <= self.entry_price * (1 - level):
                return level
        
        return None
    
    def execute_partial_exit(
        self, 
        timestamp: datetime, 
        price: float, 
        pct_of_position: float,
        reason: str,
        fee_rate: float
    ) -> Fill:
        """Execute a partial exit and return the fill."""
        exit_qty = self.current_quantity * pct_of_position
        exit_qty = min(exit_qty, self.current_quantity)
        
        fee = exit_qty * price * fee_rate
        
        if self.is_long:
            pnl_per_unit = price - self.entry_price
        else:
            pnl_per_unit = self.entry_price - price
        
        realized = pnl_per_unit * exit_qty - fee
        self.realized_pnl += realized
        self.total_fees += fee
        self.current_quantity -= exit_qty
        self.remaining_quantity -= exit_qty
        
        # Recompute unrealized PnL for the remaining quantity so it is not
        # double-counted with the realized portion in net_pnl.
        self.unrealized_pnl = pnl_per_unit * self.current_quantity if self.current_quantity > 0 else 0.0
        
        fill = Fill(
            timestamp=timestamp,
            price=price,
            quantity=exit_qty,
            fee=fee,
            side="sell" if self.is_long else "buy",
            is_exit=True,
            exit_reason=reason
        )
        self.partial_exits.append(fill)
        
        # Update state
        if self.current_quantity <= 0:
            self.close(timestamp, price, reason)
        elif self.state == PositionState.OPEN:
            self.state = PositionState.PARTIAL_EXIT
        
        return fill
    
    def close(self, timestamp: datetime, price: float, reason: str) -> None:
        """Close the position completely."""
        if not self.is_open:
            return
        
        fee = self.current_quantity * price * 0.0005  # taker fee for market close
        
        if self.is_long:
            pnl_per_unit = price - self.entry_price
        else:
            pnl_per_unit = self.entry_price - price
        
        realized = pnl_per_unit * self.current_quantity - fee
        self.realized_pnl += realized
        self.total_fees += fee
        self.current_quantity = 0
        self.remaining_quantity = 0
        self.unrealized_pnl = 0.0
        
        self.exit_time = timestamp
        self.exit_price = price
        self.exit_reason = reason
        self.state = PositionState.CLOSED
        
        if reason == "stop_loss":
            self.state = PositionState.STOPPED_OUT
        elif reason == "take_profit":
            self.state = PositionState.TP_HIT
    
    def update_trailing_stop(
        self, 
        activation_pct: float, 
        distance_pct: float
    ) -> bool:
        """Update trailing stop if conditions met. Returns True if stop moved."""
        if not self.is_open or self.recovery_mode:
            return False
        
        # Check activation
        if self.is_long:
            gain_pct = (self.trailing_high - self.entry_price) / self.entry_price
            if not self.trailing_activated and gain_pct >= activation_pct:
                self.trailing_activated = True
            
            if self.trailing_activated:
                new_stop = self.trailing_high * (1 - distance_pct)
                if new_stop > self.current_stop:
                    self.current_stop = new_stop
                    return True
        else:
            gain_pct = (self.entry_price - self.trailing_high) / self.entry_price
            if not self.trailing_activated and gain_pct >= activation_pct:
                self.trailing_activated = True
            
            if self.trailing_activated:
                new_stop = self.trailing_high * (1 + distance_pct)
                if new_stop < self.current_stop:
                    self.current_stop = new_stop
                    return True
        
        return False
    
    def check_recovery_stop(self, recovery_pct: float) -> bool:
        """Check if recovery stop (breakeven + buffer) should activate."""
        if not self.is_open or self.recovery_mode:
            return False
        
        if self.is_long:
            gain_pct = (self.trailing_high - self.entry_price) / self.entry_price
            if gain_pct >= recovery_pct:
                self.recovery_mode = True
                self.current_stop = max(self.current_stop, self.entry_price * (1 + 0.001))  # breakeven + 0.1%
                self.state = PositionState.RECOVERY
                return True
        else:
            gain_pct = (self.entry_price - self.trailing_high) / self.entry_price
            if gain_pct >= recovery_pct:
                self.recovery_mode = True
                self.current_stop = min(self.current_stop, self.entry_price * (1 - 0.001))
                self.state = PositionState.RECOVERY
                return True
        
        return False
    
    def add_funding(self, amount: float) -> None:
        """Add funding payment/receipt."""
        self.funding_paid += amount
    
    def to_dict(self) -> dict:
        """Serialize position to dictionary."""
        return {
            "id": self.id,
            "symbol": self.symbol,
            "side": self.side,
            "entry_time": self.entry_time.isoformat(),
            "entry_price": self.entry_price,
            "quantity": self.quantity,
            "notional": self.notional,
            "leverage": self.leverage,
            "initial_stop": self.initial_stop,
            "initial_tp": self.initial_tp,
            "risk_usd": self.risk_usd,
            "risk_r": self.risk_r,
            "state": self.state.value,
            "current_quantity": self.current_quantity,
            "current_stop": self.current_stop,
            "trailing_activated": self.trailing_activated,
            "recovery_mode": self.recovery_mode,
            "realized_pnl": self.realized_pnl,
            "unrealized_pnl": self.unrealized_pnl,
            "total_fees": self.total_fees,
            "funding_paid": self.funding_paid,
            "net_pnl": self.net_pnl,
            "pnl_r": self.pnl_r,
            "max_favorable_pct": self.max_favorable_pct,
            "max_adverse_pct": self.max_adverse_pct,
            "exit_time": self.exit_time.isoformat() if self.exit_time else None,
            "exit_price": self.exit_price,
            "exit_reason": self.exit_reason,
            "partial_exits": [
                {
                    "timestamp": f.timestamp.isoformat(),
                    "price": f.price,
                    "quantity": f.quantity,
                    "fee": f.fee,
                    "reason": f.exit_reason
                }
                for f in self.partial_exits
            ],
        }