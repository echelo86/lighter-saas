"""Analytics and reporting utilities for backtest results."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd
import numpy as np


def calculate_metrics(trades: list[dict], initial_equity: float = 10000.0) -> dict[str, Any]:
    """Calculate comprehensive trading metrics from trade list."""
    if not trades:
        return {"error": "No trades provided"}
    
    df = pd.DataFrame(trades)
    
    # Ensure required columns
    required = ["net_pnl", "notional", "side", "symbol", "entry_time", "exit_time", "pnl_r", 
                "max_favorable_pct", "max_adverse_pct", "total_fees", "funding_paid"]
    for col in required:
        if col not in df.columns:
            df[col] = 0.0
    
    # Convert timestamps
    df["entry_time"] = pd.to_datetime(df["entry_time"])
    df["exit_time"] = pd.to_datetime(df["exit_time"])
    df["duration_min"] = (df["exit_time"] - df["entry_time"]).dt.total_seconds() / 60
    
    # Basic stats
    total_trades = len(df)
    winners = df[df["net_pnl"] > 0]
    losers = df[df["net_pnl"] <= 0]
    
    winning_trades = len(winners)
    losing_trades = len(losers)
    win_rate = winning_trades / total_trades * 100 if total_trades > 0 else 0
    
    gross_profit = winners["net_pnl"].sum() if winning_trades > 0 else 0
    gross_loss = abs(losers["net_pnl"].sum()) if losing_trades > 0 else 0
    net_profit = gross_profit - gross_loss
    profit_factor = gross_profit / gross_loss if gross_loss > 0 else float('inf')
    
    # Average win/loss
    avg_win = winners["net_pnl"].mean() if winning_trades > 0 else 0
    avg_loss = losers["net_pnl"].mean() if losing_trades > 0 else 0
    avg_win_r = winners["pnl_r"].mean() if winning_trades > 0 else 0
    avg_loss_r = losers["pnl_r"].mean() if losing_trades > 0 else 0
    
    # Expectancy
    expectancy = net_profit / total_trades if total_trades > 0 else 0
    expectancy_r = df["pnl_r"].mean()
    
    # Risk metrics
    max_win = winners["net_pnl"].max() if winning_trades > 0 else 0
    max_loss = losers["net_pnl"].min() if losing_trades > 0 else 0
    max_win_r = winners["pnl_r"].max() if winning_trades > 0 else 0
    max_loss_r = losers["pnl_r"].min() if losing_trades > 0 else 0
    
    # Loss tail analysis
    loss_pct_notional = abs(df[df["net_pnl"] < 0]["net_pnl"] / df[df["net_pnl"] < 0]["notional"] * 100)
    losses_over_1pct = (loss_pct_notional > 1).sum()
    losses_over_2pct = (loss_pct_notional > 2).sum()
    losses_over_3pct = (loss_pct_notional > 3).sum()
    losses_over_5pct = (loss_pct_notional > 5).sum()
    
    # Giveback analysis (winners)
    if winning_trades > 0:
        giveback_pct = ((winners["max_favorable_pct"] - winners["net_pnl"] / winners["notional"] * 100) 
                        / winners["max_favorable_pct"] * 100).replace([np.inf, -np.inf], np.nan).mean()
    else:
        giveback_pct = 0
    
    # MAE analysis (losers)
    if losing_trades > 0:
        mae_pct = losers["max_adverse_pct"].mean()
        # How many losers had MFE > 0 (could have been winners)
        losers_with_mfe = (losers["max_favorable_pct"] > 0).sum()
    else:
        mae_pct = 0
        losers_with_mfe = 0
    
    # Duration stats
    avg_duration = df["duration_min"].mean()
    avg_win_duration = winners["duration_min"].mean() if winning_trades > 0 else 0
    avg_loss_duration = losers["duration_min"].mean() if losing_trades > 0 else 0
    
    # Equity curve
    df = df.sort_values("exit_time")
    equity_curve = initial_equity + df["net_pnl"].cumsum()
    running_max = equity_curve.expanding().max()
    drawdown = (running_max - equity_curve) / running_max * 100
    max_dd = drawdown.max()
    max_dd_duration = _max_drawdown_duration(drawdown)
    
    # Sharpe (approximate, daily)
    daily_returns = df.set_index("exit_time").resample("D")["net_pnl"].sum() / initial_equity
    sharpe = daily_returns.mean() / daily_returns.std() * np.sqrt(252) if daily_returns.std() > 0 else 0
    
    # Calmar
    annual_return = net_profit / initial_equity * (252 / (len(daily_returns) / 252)) if len(daily_returns) > 0 else 0
    calmar = annual_return / (max_dd / 100) if max_dd > 0 else 0
    
    # By symbol
    by_symbol = df.groupby("symbol").agg(
        trades=("net_pnl", "count"),
        net_pnl=("net_pnl", "sum"),
        avg_pnl=("net_pnl", "mean"),
        win_rate=("net_pnl", lambda x: (x > 0).mean() * 100),
        avg_r=("pnl_r", "mean"),
        total_fees=("total_fees", "sum"),
    ).sort_values("net_pnl", ascending=False)
    
    # By side
    by_side = df.groupby("side").agg(
        trades=("net_pnl", "count"),
        net_pnl=("net_pnl", "sum"),
        avg_pnl=("net_pnl", "mean"),
        win_rate=("net_pnl", lambda x: (x > 0).mean() * 100),
        avg_r=("pnl_r", "mean"),
    )
    
    # By month
    df["month"] = df["exit_time"].dt.to_period("M")
    by_month = df.groupby("month").agg(
        trades=("net_pnl", "count"),
        net_pnl=("net_pnl", "sum"),
        win_rate=("net_pnl", lambda x: (x > 0).mean() * 100),
    )
    
    # Rolling metrics (30-trade window)
    df["rolling_pf"] = df["net_pnl"].rolling(30).apply(
        lambda x: x[x > 0].sum() / abs(x[x <= 0].sum()) if abs(x[x <= 0].sum()) > 0 else np.inf
    )
    df["rolling_win_rate"] = df["net_pnl"].rolling(30).apply(lambda x: (x > 0).mean() * 100)
    df["rolling_expectancy"] = df["net_pnl"].rolling(30).mean()
    
    return {
        "summary": {
            "initial_equity": initial_equity,
            "final_equity": initial_equity + net_profit,
            "total_return_pct": net_profit / initial_equity * 100,
            "net_profit": net_profit,
            "max_drawdown_pct": float(max_dd),
            "max_drawdown_duration": max_dd_duration,
            "total_trades": total_trades,
        },
        "trade_stats": {
            "winning_trades": winning_trades,
            "losing_trades": losing_trades,
            "win_rate_pct": float(win_rate),
            "profit_factor": float(profit_factor) if profit_factor != float('inf') else "inf",
            "gross_profit": float(gross_profit),
            "gross_loss": float(gross_loss),
            "avg_win": float(avg_win),
            "avg_loss": float(avg_loss),
            "avg_win_r": float(avg_win_r),
            "avg_loss_r": float(avg_loss_r),
            "expectancy": float(expectancy),
            "expectancy_r": float(expectancy_r),
            "max_win": float(max_win),
            "max_loss": float(max_loss),
            "max_win_r": float(max_win_r),
            "max_loss_r": float(max_loss_r),
        },
        "risk_analysis": {
            "losses_over_1pct_notional": int(losses_over_1pct),
            "losses_over_2pct_notional": int(losses_over_2pct),
            "losses_over_3pct_notional": int(losses_over_3pct),
            "losses_over_5pct_notional": int(losses_over_5pct),
            "avg_giveback_pct": float(giveback_pct),
            "avg_mae_pct_losers": float(mae_pct),
            "losers_with_mfe_count": int(losers_with_mfe),
            "losers_with_mfe_pct": float(losers_with_mfe / losing_trades * 100) if losing_trades > 0 else 0,
        },
        "duration": {
            "avg_duration_min": float(avg_duration),
            "avg_win_duration_min": float(avg_win_duration),
            "avg_loss_duration_min": float(avg_loss_duration),
        },
        "performance_ratios": {
            "sharpe": float(sharpe),
            "calmar": float(calmar),
            "annual_return_pct": float(annual_return * 100),
        },
        "by_symbol": by_symbol.to_dict("index"),
        "by_side": by_side.to_dict("index"),
        "by_month": by_month.to_dict("index"),
        "rolling": {
            "profit_factor": df["rolling_pf"].dropna().tolist()[-10:],
            "win_rate": df["rolling_win_rate"].dropna().tolist()[-10:],
            "expectancy": df["rolling_expectancy"].dropna().tolist()[-10:],
        },
        "equity_curve": equity_curve.tolist(),
        "drawdown_curve": drawdown.tolist(),
    }


def _max_drawdown_duration(drawdown: pd.Series) -> int:
    """Calculate maximum drawdown duration in periods."""
    in_dd = drawdown > 0
    max_dur = 0
    current_dur = 0
    
    for is_dd in in_dd:
        if is_dd:
            current_dur += 1
            max_dur = max(max_dur, current_dur)
        else:
            current_dur = 0
    
    return max_dur


def print_backtest_summary(metrics: dict) -> None:
    """Print formatted backtest summary."""
    print("\n" + "=" * 60)
    print("BACKTEST RESULTS SUMMARY")
    print("=" * 60)
    
    s = metrics["summary"]
    print(f"\n📊 OVERALL PERFORMANCE")
    print(f"   Initial Equity:      ${s['initial_equity']:,.2f}")
    print(f"   Final Equity:        ${s['final_equity']:,.2f}")
    print(f"   Total Return:        {s['total_return_pct']:+.2f}%")
    print(f"   Net Profit:          ${s['net_profit']:+,.2f}")
    print(f"   Max Drawdown:        {s['max_drawdown_pct']:.2f}%")
    print(f"   Max DD Duration:     {s['max_drawdown_duration']} periods")
    print(f"   Total Trades:        {s['total_trades']}")
    
    ts = metrics["trade_stats"]
    print(f"\n📈 TRADE STATISTICS")
    print(f"   Winning Trades:      {ts['winning_trades']}")
    print(f"   Losing Trades:       {ts['losing_trades']}")
    print(f"   Win Rate:            {ts['win_rate_pct']:.1f}%")
    print(f"   Profit Factor:       {ts['profit_factor']}")
    print(f"   Gross Profit:        ${ts['gross_profit']:,.2f}")
    print(f"   Gross Loss:          ${ts['gross_loss']:,.2f}")
    print(f"   Avg Win:             ${ts['avg_win']:,.2f} ({ts['avg_win_r']:.2f}R)")
    print(f"   Avg Loss:            ${ts['avg_loss']:,.2f} ({ts['avg_loss_r']:.2f}R)")
    print(f"   Expectancy:          ${ts['expectancy']:,.2f} ({ts['expectancy_r']:.2f}R)")
    print(f"   Max Win:             ${ts['max_win']:,.2f} ({ts['max_win_r']:.2f}R)")
    print(f"   Max Loss:            ${ts['max_loss']:,.2f} ({ts['max_loss_r']:.2f}R)")
    
    ra = metrics["risk_analysis"]
    print(f"\n⚠️  RISK ANALYSIS")
    print(f"   Losses >1% notional: {ra['losses_over_1pct_notional']}")
    print(f"   Losses >2% notional: {ra['losses_over_2pct_notional']}")
    print(f"   Losses >3% notional: {ra['losses_over_3pct_notional']}")
    print(f"   Losses >5% notional: {ra['losses_over_5pct_notional']}")
    print(f"   Avg Giveback:        {ra['avg_giveback_pct']:.1f}%")
    print(f"   Avg MAE (losers):    {ra['avg_mae_pct_losers']:.2f}%")
    print(f"   Losers w/ MFE>0:     {ra['losers_with_mfe_count']} ({ra['losers_with_mfe_pct']:.1f}%)")
    
    dur = metrics["duration"]
    print(f"\n⏱️  DURATION")
    print(f"   Avg Duration:        {dur['avg_duration_min']:.1f} min")
    print(f"   Avg Win Duration:    {dur['avg_win_duration_min']:.1f} min")
    print(f"   Avg Loss Duration:   {dur['avg_loss_duration_min']:.1f} min")
    
    pr = metrics["performance_ratios"]
    print(f"\n📐 PERFORMANCE RATIOS")
    print(f"   Sharpe Ratio:        {pr['sharpe']:.2f}")
    print(f"   Calmar Ratio:        {pr['calmar']:.2f}")
    print(f"   Annual Return:       {pr['annual_return_pct']:.1f}%")
    
    print(f"\n📊 BY SIDE")
    for side, stats in metrics["by_side"].items():
        print(f"   {side}: {stats['trades']} trades, ${stats['net_pnl']:+,.2f}, "
              f"{stats['win_rate']:.1f}% WR, {stats['avg_r']:.2f}R avg")
    
    print(f"\n📅 BY MONTH (top 5)")
    for month, stats in list(metrics["by_month"].items())[-5:]:
        print(f"   {month}: {stats['trades']} trades, ${stats['net_pnl']:+,.2f}, "
              f"{stats['win_rate']:.1f}% WR")
    
    print("\n" + "=" * 60)


def save_metrics(metrics: dict, path: Path | str) -> None:
    """Save metrics to JSON file."""
    with open(path, "w") as f:
        json.dump(metrics, f, indent=2, default=str)


def load_metrics(path: Path | str) -> dict:
    """Load metrics from JSON file."""
    with open(path) as f:
        return json.load(f)


def compare_strategies(results: dict[str, dict], baseline_key: str = "baseline") -> pd.DataFrame:
    """Compare multiple strategy backtest results."""
    baseline = results.get(baseline_key)
    if not baseline:
        raise ValueError(f"Baseline '{baseline_key}' not found")
    
    rows = []
    for name, metrics in results.items():
        s = metrics["summary"]
        ts = metrics["trade_stats"]
        ra = metrics["risk_analysis"]
        
        rows.append({
            "Strategy": name,
            "Total Return %": s["total_return_pct"],
            "Net Profit": s["net_profit"],
            "Max DD %": s["max_drawdown_pct"],
            "Total Trades": s["total_trades"],
            "Win Rate %": ts["win_rate_pct"],
            "Profit Factor": ts["profit_factor"],
            "Expectancy R": ts["expectancy_r"],
            "Losses >1%": ra["losses_over_1pct_notional"],
            "Losses >2%": ra["losses_over_2pct_notional"],
            "Avg Giveback %": ra["avg_giveback_pct"],
            "Sharpe": metrics["performance_ratios"]["sharpe"],
            "Calmar": metrics["performance_ratios"]["calmar"],
        })
    
    df = pd.DataFrame(rows)
    df = df.set_index("Strategy")
    
    # Add comparison vs baseline
    if baseline_key in df.index:
        base_row = df.loc[baseline_key]
        for col in ["Total Return %", "Net Profit", "Max DD %", "Win Rate %", 
                    "Profit Factor", "Expectancy R", "Sharpe", "Calmar"]:
            df[f"{col} vs {baseline_key}"] = df[col] - base_row[col]
    
    return df