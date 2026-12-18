/** Backtest detail page */

import { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { ArrowLeft, Play, Pause, Trash2, Download, BarChart3, TrendingUp, FileText, Clock, CheckCircle, XCircle, AlertTriangle } from 'lucide-react';
import { api, handleApiError } from '../../services/api';
import { Button } from '../../components/ui/Button';
import { Card, CardHeader, CardTitle, CardContent } from '../../components/ui/Card';
import { Badge, StatusBadge } from '../../components/ui/Badge';
import { Tabs, TabsList, TabsTrigger, TabsContent } from '../../components/ui/Tabs';
import { ConfirmDialog } from '../../components/ui/Modal';
import { formatCurrency, formatPercent, formatNumber, formatRelativeTime, cn } from '../../utils';
import { BacktestRun, BacktestTrade } from '../../types';
import toast from 'react-hot-toast';

export function BacktestDetailPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const backtestId = parseInt(id || '0');

  const [backtest, setBacktest] = useState<BacktestRun | null>(null);
  const [trades, setTrades] = useState<BacktestTrade[]>([]);
  const [loading, setLoading] = useState(true);
  const [tradesLoading, setTradesLoading] = useState(false);
  const [activeTab, setActiveTab] = useState<string>('overview');
  const [deleteConfirm, setDeleteConfirm] = useState(false);
  const [runConfirm, setRunConfirm] = useState(false);

  const fetchBacktest = async () => {
    if (!backtestId) return;
    try {
      const res = await api.getBacktest(backtestId);
      const data = res.data || res;
      setBacktest(data);
    } catch (error) {
      toast.error(handleApiError(error));
      navigate('/backtest');
    } finally {
      setLoading(false);
    }
  };

  const fetchTrades = async () => {
    if (!backtestId) return;
    setTradesLoading(true);
    try {
      const res = await api.getBacktestTrades(backtestId, { page_size: 500 });
      const data = res.data?.items || res.items || res;
      setTrades(data);
    } catch (error) {
      toast.error(handleApiError(error));
    } finally {
      setTradesLoading(false);
    }
  };

  useEffect(() => {
    fetchBacktest();
    fetchTrades();
  }, [backtestId]);

  const handleRun = async () => {
    try {
      await api.runBacktest(backtestId);
      toast.success('Backtest started');
      fetchBacktest();
      setRunConfirm(false);
    } catch (error) {
      toast.error(handleApiError(error));
    }
  };

  const handleCancel = async () => {
    try {
      await api.cancelBacktest(backtestId);
      toast.success('Backtest cancelled');
      fetchBacktest();
    } catch (error) {
      toast.error(handleApiError(error));
    }
  };

  const handleDelete = async () => {
    try {
      await api.deleteBacktest(backtestId);
      toast.success('Backtest deleted');
      navigate('/backtest');
    } catch (error) {
      toast.error(handleApiError(error));
    }
  };

  const exportTrades = () => {
    if (!trades.length) return;
    const headers = ['Entry Time', 'Exit Time', 'Symbol', 'Side', 'Entry Price', 'Exit Price', 'Size', 'PnL', 'PnL %', 'Fees', 'Exit Reason'];
    const rows = trades.map(t => [
      t.entry_time,
      t.exit_time || '',
      t.symbol,
      t.side,
      t.entry_price.toString(),
      t.exit_price?.toString() || '',
      t.size.toString(),
      t.pnl.toString(),
      t.pnl_pct.toString(),
      t.fees.toString(),
      t.exit_reason || '',
    ]);
    const csv = [headers.join(','), ...rows.map(r => r.join(','))].join('\n');
    const blob = new Blob([csv], { type: 'text/csv' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `backtest-${backtestId}-trades-${new Date().toISOString().split('T')[0]}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  if (loading) {
    return (
      <div className="max-w-7xl mx-auto py-12 text-center">
        <div className="animate-spin rounded-full h-12 w-12 border-2 border-primary-600 border-t-transparent mx-auto" />
        <p className="mt-4 text-dark-500 dark:text-dark-400">Loading backtest...</p>
      </div>
    );
  }

  if (!backtest) {
    return (
      <div className="max-w-7xl mx-auto py-12 text-center">
        <XCircle className="h-12 w-12 text-red-500 mx-auto mb-4" />
        <h2 className="text-xl font-semibold text-dark-900 dark:text-white">Backtest not found</h2>
        <p className="text-dark-500 dark:text-dark-400 mt-2">The requested backtest does not exist.</p>
        <Button onClick={() => navigate('/backtest')} leftIcon={<ArrowLeft className="h-4 w-4" />} className="mt-4">
          Back to Backtests
        </Button>
      </div>
    );
  }

  const isRunning = backtest.status === 'running';
  const isCompleted = backtest.status === 'completed';
  const isPending = backtest.status === 'pending';
  const canRun = isPending || backtest.status === 'failed' || backtest.status === 'cancelled';

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div className="flex items-center gap-4">
          <Button variant="ghost" size="sm" onClick={() => navigate('/backtest')} leftIcon={<ArrowLeft className="h-4 w-4" />}>
            Back
          </Button>
          <div>
            <div className="flex items-center gap-3">
              <h1 className="text-2xl font-bold text-dark-900 dark:text-white">{backtest.name}</h1>
              <StatusBadge status={backtest.status} />
            </div>
            <p className="text-dark-500 dark:text-dark-400 mt-1">{backtest.description || 'No description'}</p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <Button variant="outline" onClick={exportTrades} leftIcon={<Download className="h-4 w-4" />} disabled={!isCompleted}>
            Export Trades
          </Button>
          {isRunning ? (
            <Button variant="outline" onClick={handleCancel} leftIcon={<Pause className="h-4 w-4" />}>
              Cancel
            </Button>
          ) : canRun ? (
            <Button onClick={() => setRunConfirm(true)} leftIcon={<Play className="h-4 w-4" />}>
              {isPending ? 'Run Backtest' : 'Re-run'}
            </Button>
          ) : null}
          <Button variant="ghost" onClick={() => setDeleteConfirm(true)} leftIcon={<Trash2 className="h-4 w-4 text-red-500" />} />
        </div>
      </div>

      {/* Key Metrics */}
      {isCompleted && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <MetricCard
            title="Total PnL"
            value={formatCurrency(backtest.total_pnl)}
            change={formatPercent(backtest.total_pnl_pct)}
            changePositive={backtest.total_pnl >= 0}
            icon={<TrendingUp className="h-5 w-5" />}
          />
          <MetricCard
            title="Win Rate"
            value={`${backtest.win_rate.toFixed(1)}%`}
            icon={<CheckCircle className="h-5 w-5 text-green-500" />}
          />
          <MetricCard
            title="Total Trades"
            value={formatNumber(backtest.total_trades)}
            icon={<FileText className="h-5 w-5" />}
          />
          <MetricCard
            title="Max Drawdown"
            value={formatPercent(backtest.max_drawdown_pct)}
            changePositive={false}
            icon={<AlertTriangle className="h-5 w-5 text-red-500" />}
          />
        </div>
      )}

      {/* Config Summary */}
      <Card>
        <CardHeader>
          <CardTitle>Configuration</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <ConfigItem label="Symbol" value={backtest.symbol} />
            <ConfigItem label="Timeframe" value={backtest.timeframe} />
            <ConfigItem label="Trade Size" value={`${formatCurrency(backtest.config_snapshot.trade_usd)} @ ${backtest.config_snapshot.leverage}x`} />
            <ConfigItem label="Max Open Trades" value={backtest.config_snapshot.max_open_trades.toString()} />
            <ConfigItem label="Take Profit" value={`${backtest.config_snapshot.tp_pct}%`} />
            <ConfigItem label="ATR SL Mult" value={backtest.config_snapshot.atr_sl_multiplier.toString()} />
            <ConfigItem label="Trailing Stop" value={backtest.config_snapshot.trailing_enabled ? 'Enabled' : 'Disabled'} />
            <ConfigItem label="Partial TP" value={backtest.config_snapshot.partial_tp_enabled ? 'Enabled' : 'Disabled'} />
            <ConfigItem label="Start Date" value={new Date(backtest.start_date).toLocaleDateString()} />
            <ConfigItem label="End Date" value={new Date(backtest.end_date).toLocaleDateString()} />
            <ConfigItem label="Bot Config ID" value={backtest.bot_config_id?.toString() || 'N/A'} />
            <ConfigItem label="Created" value={formatRelativeTime(backtest.created_at)} />
          </div>
        </CardContent>
      </Card>

      {/* Progress Bar for Running */}
      {isRunning && (
        <Card>
          <CardContent className="pt-6">
            <div className="flex items-center gap-4">
              <div className="flex-1 h-3 bg-dark-200 dark:bg-dark-700 rounded-full overflow-hidden">
                <div
                  className="h-full bg-primary-600 transition-all duration-500"
                  style={{ width: `${backtest.progress}%` }}
                />
              </div>
              <span className="text-lg font-mono font-medium text-dark-900 dark:text-white w-20 text-right">
                {backtest.progress.toFixed(1)}%
              </span>
              <span className="text-dark-500 dark:text-dark-400">
                Processing bar {backtest.current_bar} of {backtest.total_bars}...
              </span>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Tabs */}
      <Tabs value={activeTab} onValueChange={setActiveTab}>
        <TabsList>
          <TabsTrigger value="overview">Overview</TabsTrigger>
          <TabsTrigger value="trades">Trades ({trades.length})</TabsTrigger>
          <TabsTrigger value="analysis">Analysis</TabsTrigger>
        </TabsList>

        {/* Overview Tab */}
        <TabsContent value="overview" className="space-y-6 pt-4">
          {isCompleted && (
            <>
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                <Card>
                  <CardHeader className="pb-2">
                    <CardTitle className="text-lg">Performance Metrics</CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-3">
                    <MetricRow label="Gross Profit" value={formatCurrency(backtest.gross_profit ?? 0)} positive />
                    <MetricRow label="Gross Loss" value={formatCurrency(backtest.gross_loss ?? 0)} negative />
                    <MetricRow label="Profit Factor" value={backtest.profit_factor ? backtest.profit_factor.toFixed(2) : 'N/A'} />
                    <MetricRow label="Sharpe Ratio" value={backtest.sharpe_ratio ? backtest.sharpe_ratio.toFixed(2) : 'N/A'} />
                    <MetricRow label="Sortino Ratio" value={backtest.sortino_ratio ? backtest.sortino_ratio.toFixed(2) : 'N/A'} />
                    <MetricRow label="Calmar Ratio" value={backtest.calmar_ratio ? backtest.calmar_ratio.toFixed(2) : 'N/A'} />
                    <MetricRow label="Expectancy" value={backtest.expectancy ? formatCurrency(backtest.expectancy) : 'N/A'} />
                    <MetricRow label="Avg Win" value={formatCurrency(backtest.avg_win)} positive />
                    <MetricRow label="Avg Loss" value={formatCurrency(backtest.avg_loss)} negative />
                    <MetricRow label="Avg Trade Duration" value={backtest.avg_trade_duration_minutes ? `${backtest.avg_trade_duration_minutes}m` : 'N/A'} />
                  </CardContent>
                </Card>

                <Card>
                  <CardHeader className="pb-2">
                    <CardTitle className="text-lg">Risk Metrics</CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-3">
                    <MetricRow label="Max Drawdown" value={formatPercent(backtest.max_drawdown_pct)} negative />
                    <MetricRow label="Max Drawdown Duration" value={backtest.max_drawdown_duration ? `${backtest.max_drawdown_duration}d` : 'N/A'} />
                    <MetricRow label="Volatility (Ann.)" value={backtest.volatility_annualized ? formatPercent(backtest.volatility_annualized) : 'N/A'} />
                    <MetricRow label="VaR (95%)" value={backtest.var_95 ? formatCurrency(backtest.var_95) : 'N/A'} negative />
                    <MetricRow label="CVaR (95%)" value={backtest.cvar_95 ? formatCurrency(backtest.cvar_95) : 'N/A'} negative />
                    <MetricRow label="Recovery Factor" value={backtest.recovery_factor ? backtest.recovery_factor.toFixed(2) : 'N/A'} />
                    <MetricRow label="Ulcer Index" value={backtest.ulcer_index ? backtest.ulcer_index.toFixed(2) : 'N/A'} />
                  </CardContent>
                </Card>

                <Card>
                  <CardHeader className="pb-2">
                    <CardTitle className="text-lg">Trade Statistics</CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-3">
                    <MetricRow label="Winning Trades" value={backtest.winning_trades.toString()} positive />
                    <MetricRow label="Losing Trades" value={backtest.losing_trades.toString()} negative />
                    <MetricRow label="Largest Win" value={formatCurrency(backtest.largest_win)} positive />
                    <MetricRow label="Largest Loss" value={formatCurrency(backtest.largest_loss)} negative />
                    <MetricRow label="Consecutive Wins" value={backtest.max_consecutive_wins?.toString() || 'N/A'} positive />
                    <MetricRow label="Consecutive Losses" value={backtest.max_consecutive_losses?.toString() || 'N/A'} negative />
                    <MetricRow label="Avg Bars in Trade" value={backtest.avg_bars_in_trade ? backtest.avg_bars_in_trade.toFixed(1) : 'N/A'} />
                    <MetricRow label="Total Fees" value={formatCurrency(backtest.total_fees)} negative />
                    <MetricRow label="Total Funding" value={formatCurrency(backtest.total_funding)} />
                  </CardContent>
                </Card>
              </div>

              {/* Equity Curve Placeholder */}
              <Card>
                <CardHeader>
                  <CardTitle>Equity Curve</CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="h-80 bg-dark-50 dark:bg-dark-800/50 rounded-lg flex items-center justify-center">
                    <div className="text-center">
                      <BarChart3 className="h-12 w-12 text-dark-300 dark:text-dark-600 mx-auto mb-4" />
                      <p className="text-dark-500 dark:text-dark-400">Equity curve visualization coming soon</p>
                      <p className="text-sm text-dark-400 dark:text-dark-500 mt-1">Chart.js / Recharts integration needed</p>
                    </div>
                  </div>
                </CardContent>
              </Card>
            </>
          )}

          {!isCompleted && (
            <Card>
              <CardContent className="pt-6 text-center py-8">
                {isRunning ? (
                  <>
                    <div className="animate-spin rounded-full h-12 w-12 border-2 border-primary-600 border-t-transparent mx-auto mb-4" />
                    <h3 className="text-lg font-medium text-dark-900 dark:text-white mb-2">Backtest Running...</h3>
                    <p className="text-dark-500 dark:text-dark-400">Results will appear here when complete</p>
                  </>
                ) : (
                  <>
                    <Clock className="h-12 w-12 text-dark-300 dark:text-dark-600 mx-auto mb-4" />
                    <h3 className="text-lg font-medium text-dark-900 dark:text-white mb-2">Backtest Not Started</h3>
                    <p className="text-dark-500 dark:text-dark-400 mb-4">Click "Run Backtest" to start the simulation</p>
                    <Button onClick={() => setRunConfirm(true)} leftIcon={<Play className="h-4 w-4" />}>
                      Run Backtest
                    </Button>
                  </>
                )}
              </CardContent>
            </Card>
          )}
        </TabsContent>

        {/* Trades Tab */}
        <TabsContent value="trades" className="pt-4">
          <Card>
            <CardContent className="pt-0">
              {tradesLoading ? (
                <div className="py-12 text-center">
                  <div className="animate-spin rounded-full h-8 w-8 border-2 border-primary-600 border-t-transparent mx-auto" />
                </div>
              ) : trades.length === 0 ? (
                <div className="text-center py-12">
                  <FileText className="h-12 w-12 text-dark-300 dark:text-dark-600 mx-auto mb-4" />
                  <p className="text-dark-500 dark:text-dark-400">No trades found</p>
                </div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="table">
                    <thead>
                      <tr>
                        <th>#</th>
                        <th>Entry Time</th>
                        <th>Exit Time</th>
                        <th>Symbol</th>
                        <th>Side</th>
                        <th>Entry</th>
                        <th>Exit</th>
                        <th>Size</th>
                        <th>PnL</th>
                        <th>PnL %</th>
                        <th>Fees</th>
                        <th>Exit Reason</th>
                      </tr>
                    </thead>
                    <tbody>
                      {trades.map((trade, index) => (
                        <tr key={trade.id}>
                          <td className="font-mono text-sm">{index + 1}</td>
                          <td className="text-sm">{new Date(trade.entry_time).toLocaleString()}</td>
                          <td className="text-sm">{trade.exit_time ? new Date(trade.exit_time).toLocaleString() : '-'}</td>
                          <td className="font-mono font-medium">{trade.symbol}</td>
                          <td>
                            <Badge variant={trade.side === 'long' ? 'success' : 'danger'}>{trade.side.toUpperCase()}</Badge>
                          </td>
                          <td className="font-mono text-sm">{trade.entry_price.toFixed(4)}</td>
                          <td className="font-mono text-sm">{trade.exit_price?.toFixed(4) || '-'}</td>
                          <td className="font-mono text-sm">{trade.size.toFixed(4)}</td>
                          <td className={cn('font-mono font-medium', trade.pnl >= 0 ? 'text-green-600 dark:text-green-400' : 'text-red-600 dark:text-red-400')}>
                            {trade.pnl >= 0 ? '+' : ''}{formatCurrency(trade.pnl)}
                          </td>
                          <td className={cn('font-mono', trade.pnl_pct >= 0 ? 'text-green-600 dark:text-green-400' : 'text-red-600 dark:text-red-400')}>
                            {trade.pnl_pct >= 0 ? '+' : ''}{formatPercent(trade.pnl_pct)}
                          </td>
                          <td className="font-mono text-sm text-red-500 dark:text-red-400">{formatCurrency(trade.fees)}</td>
                          <td className="text-sm">{trade.exit_reason || '-'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        {/* Analysis Tab */}
        <TabsContent value="analysis" className="pt-4">
          <Card>
            <CardHeader>
              <CardTitle>Monthly Returns</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="h-64 bg-dark-50 dark:bg-dark-800/50 rounded-lg flex items-center justify-center">
                <p className="text-dark-500 dark:text-dark-400">Monthly returns heatmap coming soon</p>
              </div>
            </CardContent>
          </Card>

          <Card className="mt-6">
            <CardHeader>
              <CardTitle>Drawdown Periods</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="h-64 bg-dark-50 dark:bg-dark-800/50 rounded-lg flex items-center justify-center">
                <p className="text-dark-500 dark:text-dark-400">Drawdown chart coming soon</p>
              </div>
            </CardContent>
          </Card>

          <Card className="mt-6">
            <CardHeader>
              <CardTitle>Trade Distribution</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="h-64 bg-dark-50 dark:bg-dark-800/50 rounded-lg flex items-center justify-center">
                <p className="text-dark-500 dark:text-dark-400">PnL distribution histogram coming soon</p>
              </div>
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>

      {/* Delete Confirmation */}
      <ConfirmDialog
        isOpen={deleteConfirm}
        onClose={() => setDeleteConfirm(false)}
        onConfirm={handleDelete}
        title="Delete Backtest"
        message={`Are you sure you want to delete "${backtest.name}"? This action cannot be undone.`}
        confirmText="Delete"
        variant="danger"
      />

      {/* Run Confirmation */}
      <ConfirmDialog
        isOpen={runConfirm}
        onClose={() => setRunConfirm(false)}
        onConfirm={handleRun}
        title={isPending ? "Run Backtest" : "Re-run Backtest"}
        message={isPending 
          ? "This will start the backtest simulation. It may take several minutes depending on the date range."
          : "This will re-run the backtest with the same configuration. Previous results will be overwritten."
        }
        confirmText={isPending ? "Run" : "Re-run"}
      />
    </div>
  );
}

function MetricCard({ title, value, change, changePositive, icon }: {
  title: string;
  value: string;
  change?: string;
  changePositive?: boolean;
  icon: React.ReactNode;
}) {
  return (
    <Card>
      <CardContent className="pt-6">
        <div className="flex items-center justify-between">
          <div>
            <p className="text-sm text-dark-500 dark:text-dark-400">{title}</p>
            <p className="text-2xl font-bold text-dark-900 dark:text-white mt-1">{value}</p>
            {change && (
              <p className={cn('text-sm font-medium mt-1', changePositive ? 'text-green-600 dark:text-green-400' : 'text-red-600 dark:text-red-400')}>
                {changePositive ? '+' : ''}{change}
              </p>
            )}
          </div>
          <div className="p-3 bg-primary-100 dark:bg-primary-900/30 rounded-xl text-primary-600 dark:text-primary-400">
            {icon}
          </div>
        </div>
      </CardContent>
    </Card>
  );
}

function ConfigItem({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <p className="text-xs text-dark-500 dark:text-dark-400 uppercase tracking-wider">{label}</p>
      <p className="text-sm font-medium text-dark-900 dark:text-white mt-1">{value}</p>
    </div>
  );
}

function MetricRow({ label, value, positive, negative }: { 
  label: string; 
  value: string; 
  positive?: boolean; 
  negative?: boolean;
}) {
  return (
    <div className="flex justify-between items-center py-2 border-b border-dark-100 dark:border-dark-800 last:border-0">
      <span className="text-sm text-dark-600 dark:text-dark-300">{label}</span>
      <span className={cn('font-mono font-medium text-sm', positive && 'text-green-600 dark:text-green-400', negative && 'text-red-600 dark:text-red-400')}>
        {value}
      </span>
    </div>
  );
}