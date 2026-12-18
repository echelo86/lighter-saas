"""Pine Script indicator replicas for the Lighter trading strategy."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .constants import STRATEGY_PARAMS as C


def pine_ema(series: pd.Series, length: int) -> pd.Series:
    """Exponential Moving Average matching Pine Script's ema()."""
    return series.ewm(span=length, adjust=False, min_periods=length).mean()


def pine_rma(series: pd.Series, length: int) -> pd.Series:
    """Rolling Moving Average (RMA) matching Pine Script's rma().
    
    RMA is also known as Wilder's Smoothing or SMMA.
    First value is SMA, subsequent values: (prev * (length-1) + current) / length
    """
    values = series.to_numpy(dtype=float)
    out = np.full(len(values), np.nan)
    if len(values) < length:
        return pd.Series(out, index=series.index)
    
    # First RMA value is simple average
    out[length - 1] = np.nanmean(values[:length])
    
    # Subsequent values use Wilder's smoothing
    for i in range(length, len(values)):
        if np.isnan(values[i]):
            out[i] = out[i - 1]
        else:
            out[i] = values[i] / length + out[i - 1] * (length - 1) / length
    
    return pd.Series(out, index=series.index)


def pine_rsi(close: pd.Series, length: int) -> pd.Series:
    """RSI using RMA for averaging (Wilder's RSI)."""
    delta = close.diff()
    avg_gain = pine_rma(delta.clip(lower=0), length)
    avg_loss = pine_rma(-delta.clip(upper=0), length)
    
    rsi = 100 - 100 / (1 + avg_gain / avg_loss)
    rsi = rsi.where(avg_loss != 0, 100.0)
    return rsi.where(~((avg_gain == 0) & (avg_loss == 0)), 50.0)


def pine_atr(df: pd.DataFrame, length: int) -> pd.Series:
    """Average True Range using RMA."""
    previous_close = df["close"].shift(1)
    true_range = pd.concat([
        df["high"] - df["low"],
        (df["high"] - previous_close).abs(),
        (df["low"] - previous_close).abs(),
    ], axis=1).max(axis=1)
    return pine_rma(true_range, length)


def pine_session_vwap(df: pd.DataFrame) -> pd.Series:
    """Session VWAP (resets daily at UTC midnight)."""
    session = df.index.floor("D")
    return (df["close"] * df["volume"]).groupby(session).cumsum() / df["volume"].groupby(session).cumsum()


def add_indicators(df5: pd.DataFrame, df15: pd.DataFrame) -> pd.DataFrame:
    """Add all strategy indicators to 5m dataframe with 15m HTF merge."""
    df = df5.copy()
    
    # 5m indicators
    df["ema_fast"] = pine_ema(df.close, C["ema_fast"])
    df["ema_slow"] = pine_ema(df.close, C["ema_slow"])
    
    macd_line = pine_ema(df.close, C["macd_fast"]) - pine_ema(df.close, C["macd_slow"])
    df["macd_line"] = macd_line
    df["macd_signal"] = pine_ema(macd_line, C["macd_signal"])
    df["macd_hist"] = df.macd_line - df.macd_signal
    
    df["rsi"] = pine_rsi(df.close, C["rsi"])
    df["vwap"] = pine_session_vwap(df)
    df["atr"] = pine_atr(df, C["atr"])
    
    # 15m HTF indicators
    htf = df15.copy()
    htf["ema_fast_htf"] = pine_ema(htf.close, C["ema_fast"])
    htf["ema_slow_htf"] = pine_ema(htf.close, C["ema_slow"])
    
    # Merge HTF data using merge_asof (backward fill)
    base = df.copy()
    base.index.name = "time"
    base = base.reset_index().sort_values("close_time")
    htf_values = htf[["close_time", "ema_fast_htf", "ema_slow_htf"]].sort_values("close_time")
    
    merged = pd.merge_asof(
        base, htf_values, on="close_time", direction="backward", allow_exact_matches=True
    )
    
    return merged.set_index("time").sort_index()


def add_signals(df: pd.DataFrame) -> pd.DataFrame:
    """Add entry signals (long_cond / short_cond) matching Pine Script logic."""
    out = df.copy()
    
    # HTF trend
    out["htf_bull"] = out.ema_fast_htf > out.ema_slow_htf
    out["htf_bear"] = out.ema_fast_htf < out.ema_slow_htf
    
    # Long condition: EMA9>EMA21 ∧ MACD_hist>0 ∧ MACD_hist↑ ∧ RSI>50 ∧ Close>VWAP ∧ HTF_bull
    out["long_cond"] = (
        (out.ema_fast > out.ema_slow)
        & (out.macd_hist > 0)
        & (out.macd_hist > out.macd_hist.shift())
        & (out.rsi > 50)
        & (out.close > out.vwap)
        & out.htf_bull
    )
    
    # Short condition: EMA9<EMA21 ∧ MACD_hist<0 ∧ MACD_hist↓ ∧ RSI<50 ∧ Close<VWAP ∧ HTF_bear
    out["short_cond"] = (
        (out.ema_fast < out.ema_slow)
        & (out.macd_hist < 0)
        & (out.macd_hist < out.macd_hist.shift())
        & (out.rsi < 50)
        & (out.close < out.vwap)
        & out.htf_bear
    )
    
    return out