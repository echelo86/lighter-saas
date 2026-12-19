/** Common types for the frontend */

export type PositionStatus = 'open' | 'partial_exit' | 'trailing' | 'recovery' | 'closed' | 'stopped_out' | 'tp_hit' | 'force_closed';
export type PositionSide = 'long' | 'short';
export type TradeStatus = 'pending' | 'filled' | 'partial' | 'cancelled' | 'rejected' | 'failed';
export type TradeSide = 'buy' | 'sell';
export type TradeType = 'entry' | 'exit' | 'partial_tp' | 'stop_loss' | 'trailing_stop' | 'recovery_stop' | 'force_close';

export interface User {
  id: number;
  email: string;
  username: string;
  full_name: string | null;
  role: 'admin' | 'user' | 'viewer';
  is_active: boolean;
  is_verified: boolean;
  lighter_api_key_index: number | null;
  lighter_account_index: number | null;
  preferences: Record<string, any>;
  created_at: string;
  updated_at: string;
  last_login_at: string | null;
  active_bots_count: number;
  bot_configs?: BotConfigSummary[];
}

export interface BotConfig {
  id: number;
  owner_id: number;
  name: string;
  description: string | null;
  is_live: boolean;
  is_paper: boolean;
  network: 'mainnet' | 'testnet';
  max_open_trades: number;
  max_daily_loss_usd: number;
  cooldown_minutes: number;
  trade_usd: number;
  leverage: number;
  margin_mode: 'cross' | 'isolated';
  slippage: number;
  tp_pct: number;
  atr_sl_multiplier: number;
  trailing_enabled: boolean;
  trailing_activation_pct: number;
  trailing_distance_pct: number;
  trailing_poll_seconds: number;
  recovery_sl_pct: number;
  partial_tp_enabled: boolean;
  partial_tp_levels: number[];
  partial_tp_sizes: number[];
  vol_normalized_trailing: boolean;
  max_correlation_exposure: number;
  max_sector_exposure: number;
  scan_interval_minutes: number;
  warmup_bars: number;
  workers: number;
  symbol_qta: number;
  min_volume: string | null;
  watchlist: string[];
  use_risk_based_sizing: boolean;
  risk_per_trade_pct: number;
  is_active: boolean;
  is_default: boolean;
  created_at: string;
  updated_at: string;
  last_started_at: string | null;
  last_stopped_at: string | null;
}

export interface BotConfigSummary {
  id: number;
  name: string;
  symbol: string;
  is_active: boolean;
  is_live: boolean;
  is_paper: boolean;
  trade_usd: number;
  leverage: number;
  max_open_trades: number;
  total_pnl: number | null;
  open_positions: number;
  is_default?: boolean;
  network?: 'mainnet' | 'testnet';
}

export interface BotConfigCreate {
  name: string;
  description?: string;
  is_live?: boolean;
  is_paper?: boolean;
  network?: 'mainnet' | 'testnet';
  max_open_trades?: number;
  max_daily_loss_usd?: number;
  cooldown_minutes?: number;
  trade_usd?: number;
  leverage?: number;
  margin_mode?: 'cross' | 'isolated';
  slippage?: number;
  tp_pct?: number;
  atr_sl_multiplier?: number;
  trailing_enabled?: boolean;
  trailing_activation_pct?: number;
  trailing_distance_pct?: number;
  trailing_poll_seconds?: number;
  recovery_sl_pct?: number;
  partial_tp_enabled?: boolean;
  partial_tp_levels?: number[];
  partial_tp_sizes?: number[];
  vol_normalized_trailing?: boolean;
  max_correlation_exposure?: number;
  max_sector_exposure?: number;
  scan_interval_minutes?: number;
  warmup_bars?: number;
  workers?: number;
  symbol_qta?: number;
  min_volume?: string;
  watchlist?: string[];
  use_risk_based_sizing?: boolean;
  risk_per_trade_pct?: number;
  is_default?: boolean;
}

export interface BotConfigUpdate extends Partial<BotConfigCreate> {
  is_active?: boolean;
}

export interface Position {
  id: number;
  uuid: string;
  owner_id: number;
  bot_config_id: number;
  symbol: string;
  side: 'long' | 'short';
  status: 'open' | 'partial_exit' | 'trailing' | 'recovery' | 'closed' | 'stopped_out' | 'tp_hit' | 'force_closed';
  entry_price: number;
  quantity: number;
  notional: number;
  leverage: number;
  initial_stop: number;
  initial_tp: number;
  risk_usd: number;
  risk_r: number;
  current_quantity: number;
  remaining_quantity: number;
  current_stop: number;
  trailing_activated: boolean;
  current_price?: number | null;
  total_pnl?: number;
  pnl_pct?: number;
  trailing_high: number;
  recovery_mode: boolean;
  realized_pnl: number;
  unrealized_pnl: number;
  total_fees: number;
  entry_fee?: number;
  funding_paid: number;
  max_favorable_pct: number;
  max_adverse_pct: number;
  exit_price: number | null;
  exit_reason: string | null;
  partial_exits: PartialExit[];
  partial_tp_levels_hit: PartialTPLevel[];
  entry_time: string;
  exit_time: string | null;
  updated_at: string;
}

export interface PositionSummary {
  id: number;
  uuid: string;
  bot_config_id: number;
  symbol: string;
  side: 'long' | 'short';
  status: 'open' | 'partial_exit' | 'trailing' | 'recovery' | 'closed' | 'stopped_out' | 'tp_hit' | 'force_closed';
  entry_price: number;
  current_price: number | null;
  quantity: number;
  remaining_quantity: number;
  notional: number;
  leverage: number;
  unrealized_pnl: number;
  realized_pnl: number;
  entry_fee?: number;
  total_pnl: number;
  pnl_pct: number;
  current_stop: number;
  trailing_activated: boolean;
  entry_time: string;
  exit_time: string | null;
}

export interface PartialExit {
  price: number;
  quantity: number;
  pnl: number;
  fee: number;
  reason: string;
  timestamp: string;
}

export interface PartialTPLevel {
  level_pct: number;
  exit_price: number;
  quantity: number;
  timestamp: string;
}

export interface Trade {
  id: number;
  uuid: string;
  owner_id: number;
  position_id: number;
  symbol: string;
  side: 'buy' | 'sell';
  trade_type: 'entry' | 'exit' | 'partial_tp' | 'stop_loss' | 'trailing_stop' | 'recovery_stop' | 'force_close';
  status: 'pending' | 'filled' | 'partial' | 'cancelled' | 'rejected' | 'failed';
  price: number;
  quantity: number;
  filled_quantity: number;
  remaining_quantity: number;
  fee: number;
  fee_asset: string;
  pnl: number;
  pnl_r: number;
  exchange_order_id: string | null;
  exchange_fill_id: string | null;
  created_at: string;
  filled_at: string | null;
  updated_at: string;
}

export interface MarketData {
  id: number;
  symbol: string;
  market_id: number;
  base_currency: string;
  quote_currency: string;
  min_order_size: number;
  tick_size: number;
  maker_fee: number;
  taker_fee: number;
  volume_24h: number;
  price_change_24h: number;
  price_change_pct_24h: number;
  is_active: boolean;
  updated_at: string;
}

export interface Candle {
  id: number;
  market_data_id: number;
  timeframe: string;
  timestamp: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
  ema_fast: number | null;
  ema_slow: number | null;
  macd_line: number | null;
  macd_signal: number | null;
  macd_hist: number | null;
  rsi: number | null;
  vwap: number | null;
  atr: number | null;
  ema_fast_htf: number | null;
  ema_slow_htf: number | null;
  long_cond: boolean;
  short_cond: boolean;
  htf_bull: boolean;
  htf_bear: boolean;
}

export interface SymbolInfo {
  symbol: string;
  market_id: number;
  base_currency: string;
  quote_currency: string;
  min_order_size: number;
  tick_size: number;
  maker_fee: number;
  taker_fee: number;
  volume_24h: number;
  price_change_24h: number;
  price_change_pct_24h: number;
  has_candles_5m: boolean;
  has_candles_15m: boolean;
  candle_count_5m: number;
  candle_count_15m: number;
  earliest_candle: string | null;
  latest_candle: string | null;
}

export interface BacktestRun {
  id: number;
  uuid: string;
  owner_id: number;
  bot_config_id: number | null;
  name: string;
  description: string | null;
  symbol: string;
  timeframe: string;
  start_date: string;
  end_date: string;
  config_snapshot: Record<string, any>;
  status: 'pending' | 'running' | 'completed' | 'failed' | 'cancelled';
  progress: number;
  current_bar: number;
  total_bars: number;
  total_trades: number;
  winning_trades: number;
  losing_trades: number;
  win_rate: number;
  total_pnl: number;
  total_pnl_pct: number;
  total_pnl_r: number;
  max_drawdown: number;
  max_drawdown_pct: number;
  max_drawdown_duration: number | null;
  sharpe_ratio: number | null;
  sortino_ratio: number | null;
  calmar_ratio: number | null;
  profit_factor: number | null;
  expectancy: number | null;
  avg_win: number;
  avg_loss: number;
  avg_win_r: number;
  avg_loss_r: number;
  largest_win: number;
  largest_loss: number;
  largest_win_r: number;
  largest_loss_r: number;
  avg_trade_duration_minutes: number;
  avg_bars_in_trade: number;
  total_fees: number;
  total_funding: number;
  volatility_annualized: number | null;
  var_95: number | null;
  cvar_95: number | null;
  recovery_factor: number | null;
  ulcer_index: number | null;
  max_consecutive_wins: number | null;
  max_consecutive_losses: number | null;
  gross_profit: number | null;
  gross_loss: number | null;
  equity_curve: EquityPoint[];
  drawdown_curve: DrawdownPoint[];
  monthly_returns: MonthlyReturn[];
  trades_summary: TradeSummary[];
  error_message: string | null;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
}

export interface BacktestSummary {
  id: number;
  uuid: string;
  name: string;
  symbol: string;
  timeframe: string;
  start_date: string;
  end_date: string;
  status: 'pending' | 'running' | 'completed' | 'failed' | 'cancelled';
  progress: number;
  total_trades: number;
  win_rate: number;
  total_pnl: number;
  total_pnl_pct: number;
  max_drawdown_pct: number;
  created_at: string;
  completed_at: string | null;
}

export interface PositionStats {
  total_positions: number;
  open_positions: number;
  closed_positions: number;
  total_realized_pnl: number;
  total_unrealized_pnl: number;
  total_pnl: number;
  total_fees: number;
  total_funding: number;
  winning_trades: number;
  losing_trades: number;
  win_rate: number;
}

export interface PortfolioEquityPoint {
  timestamp: string;
  equity: number;
  realized_equity: number;
  pnl: number;
  pnl_pct: number;
  delta: number;
  symbol: string | null;
  event: string;
  kind: 'start' | 'trade' | 'current';
}

export interface PortfolioEquityCurve {
  initial_equity: number;
  realized_equity: number;
  current_equity: number;
  realized_pnl: number;
  unrealized_pnl: number;
  total_pnl: number;
  total_pnl_pct: number;
  realized_pnl_pct: number;
  total_fees: number;
  total_trades: number;
  open_positions: number;
  points: PortfolioEquityPoint[];
}

export interface EquityPoint {
  timestamp: string;
  equity: number;
  drawdown: number;
}

export interface DrawdownPoint {
  timestamp: string;
  drawdown: number;
  drawdown_pct: number;
}

export interface MonthlyReturn {
  month: string;
  return_pct: number;
  trades: number;
  win_rate: number;
}

export interface TradeSummary {
  id: number;
  uuid: string;
  symbol: string;
  side: 'buy' | 'sell';
  trade_type: string;
  entry_price: number;
  exit_price: number;
  quantity: number;
  pnl: number;
  pnl_r: number;
  entry_time: string;
  exit_time: string;
  duration_minutes: number;
}

export interface BacktestCreate {
  name: string;
  description?: string;
  bot_config_id?: number;
  symbol: string;
  timeframe: '5m' | '15m' | '1h';
  start_date: string;
  end_date: string;
  trade_usd?: number;
  leverage?: number;
  max_open_trades?: number;
  tp_pct?: number;
  atr_sl_multiplier?: number;
  trailing_enabled?: boolean;
  trailing_activation_pct?: number;
  trailing_distance_pct?: number;
  partial_tp_enabled?: boolean;
  partial_tp_levels?: number[];
  partial_tp_sizes?: number[];
}

export interface PaginatedResponse<T> {
  data: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface ApiError {
  detail: string;
  status_code: number;
}

export interface WSMessage {
  type: string;
  payload: Record<string, any>;
  timestamp: number;
  request_id: string | null;
}

export type WSMessageType =
  | 'connected'
  | 'disconnected'
  | 'ping'
  | 'pong'
  | 'error'
  | 'auth_required'
  | 'auth_success'
  | 'auth_failed'
  | 'bot_config_created'
  | 'bot_config_updated'
  | 'bot_config_deleted'
  | 'bot_config_started'
  | 'bot_config_stopped'
  | 'position_opened'
  | 'position_updated'
  | 'position_closed'
  | 'position_partial_exit'
  | 'position_trailing_activated'
  | 'position_recovery_mode'
  | 'trade_placed'
  | 'trade_filled'
  | 'trade_cancelled'
  | 'trade_failed'
  | 'scanner_signal'
  | 'scanner_scan_complete'
  | 'scanner_error'
  | 'backtest_started'
  | 'backtest_progress'
  | 'backtest_completed'
  | 'backtest_failed'
  | 'candle_update'
  | 'ticker_update'
  | 'orderbook_update'
  | 'balance_update'
  | 'margin_update'
  | 'notification'
  | 'alert';

export interface Notification {
  id: string;
  title: string;
  message: string;
  level: 'info' | 'success' | 'warning' | 'error';
  timestamp: string;
  read: boolean;
}

export interface NotificationPreferences {
  email_on_trade_open: boolean;
  email_on_trade_close: boolean;
  email_on_bot_error: boolean;
  email_on_backtest_complete: boolean;
  email_daily_summary: boolean;
  push_on_trade_open: boolean;
  push_on_trade_close: boolean;
  push_on_bot_error: boolean;
}

export interface ApiKey {
  id: number;
  name: string;
  key_prefix: string;
  created_at: string;
  last_used_at: string | null;
  is_active: boolean;
}

export interface ApiKeyCreate {
  name: string;
}

export interface ApiKeyResponse {
  id: number;
  name: string;
  key: string;
  key_prefix: string;
  created_at: string;
}

export interface BacktestTrade {
  id: number;
  uuid: string;
  backtest_id: number;
  symbol: string;
  side: 'long' | 'short';
  entry_price: number;
  exit_price: number | null;
  quantity: number;
  size: number;
  pnl: number;
  pnl_pct: number;
  fees: number;
  entry_time: string;
  exit_time: string | null;
  exit_reason: string | null;
}