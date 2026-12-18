/** Backtest list page */

import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Plus, Search, RefreshCw, BarChart3, Trash2, Play, Copy, FileText } from 'lucide-react';
import { api, handleApiError } from '../../services/api';
import { Button } from '../../components/ui/Button';
import { Input } from '../../components/ui/Input';
import { Select } from '../../components/ui/Select';
import { Card, CardContent } from '../../components/ui/Card';
import { StatusBadge } from '../../components/ui/Badge';
import { Modal, ConfirmDialog } from '../../components/ui/Modal';
import { formatCurrency, formatPercent, formatRelativeTime, cn } from '../../utils';
import { BacktestSummary } from '../../types';
import toast from 'react-hot-toast';

export function BacktestPage() {
  const navigate = useNavigate();
  const [backtests, setBacktests] = useState<BacktestSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState<string>('all');
  const [symbolFilter, setSymbolFilter] = useState('');
  const [deleteConfirm, setDeleteConfirm] = useState<{ id: number; name: string } | null>(null);
  const [compareIds, setCompareIds] = useState<number[]>([]);
  const [showCompareModal, setShowCompareModal] = useState(false);

  const fetchBacktests = async () => {
    try {
      const res = await api.getBacktests({ 
        status: statusFilter !== 'all' ? [statusFilter] : undefined,
        symbol: symbolFilter || undefined,
        page_size: 100,
      });
      let data = res.data || res;
      
      if (search) {
        data = data.filter((b: BacktestSummary) => 
          b.name.toLowerCase().includes(search.toLowerCase()) ||
          b.symbol.toLowerCase().includes(search.toLowerCase())
        );
      }
      
      setBacktests(data);
    } catch (error) {
      toast.error(handleApiError(error));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchBacktests();
  }, [statusFilter, symbolFilter]);

  const handleDelete = async (id: number) => {
    try {
      await api.deleteBacktest(id);
      toast.success('Backtest deleted');
      fetchBacktests();
      setDeleteConfirm(null);
    } catch (error) {
      toast.error(handleApiError(error));
    }
  };

  const handleRun = async (id: number) => {
    try {
      await api.runBacktest(id);
      toast.success('Backtest started');
      fetchBacktests();
    } catch (error) {
      toast.error(handleApiError(error));
    }
  };

  const handleClone = async (id: number, name: string) => {
    try {
      const res = await api.getBacktest(id);
      const bt = res.data || res;
      // Create new backtest with same params
      await api.createBacktest({
        name,
        description: bt.description,
        bot_config_id: bt.bot_config_id,
        symbol: bt.symbol,
        timeframe: bt.timeframe as any,
        start_date: bt.start_date,
        end_date: bt.end_date,
        trade_usd: bt.config_snapshot.trade_usd,
        leverage: bt.config_snapshot.leverage,
        max_open_trades: bt.config_snapshot.max_open_trades,
        tp_pct: bt.config_snapshot.tp_pct,
        atr_sl_multiplier: bt.config_snapshot.atr_sl_multiplier,
        trailing_enabled: bt.config_snapshot.trailing_enabled,
        trailing_activation_pct: bt.config_snapshot.trailing_activation_pct,
        trailing_distance_pct: bt.config_snapshot.trailing_distance_pct,
        partial_tp_enabled: bt.config_snapshot.partial_tp_enabled,
        partial_tp_levels: bt.config_snapshot.partial_tp_levels,
        partial_tp_sizes: bt.config_snapshot.partial_tp_sizes,
      });
      toast.success('Backtest cloned');
      fetchBacktests();
    } catch (error) {
      toast.error(handleApiError(error));
    }
  };

  const toggleCompare = (id: number) => {
    setCompareIds(prev => prev.includes(id) ? prev.filter(x => x !== id) : [...prev, id]);
  };

  const filteredBacktests = backtests.filter(b => 
    !search || 
    b.name.toLowerCase().includes(search.toLowerCase()) ||
    b.symbol.toLowerCase().includes(search.toLowerCase())
  );

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-dark-900 dark:text-white">Backtests</h1>
          <p className="text-dark-500 dark:text-dark-400 mt-1">Run and compare historical strategy simulations</p>
        </div>
        <div className="flex gap-2">
          {compareIds.length > 0 && (
            <Button variant="outline" onClick={() => setShowCompareModal(true)} leftIcon={<BarChart3 className="h-4 w-4" />}>
              Compare ({compareIds.length})
            </Button>
          )}
          <Button onClick={() => navigate('/backtest/create')} leftIcon={<Plus className="h-4 w-4" />}>
            New Backtest
          </Button>
        </div>
      </div>

      {/* Filters */}
      <Card>
        <CardContent className="pt-6">
          <div className="flex flex-col sm:flex-row gap-4">
            <div className="relative flex-1 max-w-md">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-dark-400" />
              <Input
                placeholder="Search name or symbol..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                className="pl-10"
              />
            </div>
            <Select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value as any)}
              options={[
                { value: 'all', label: 'All Status' },
                { value: 'pending', label: 'Pending' },
                { value: 'running', label: 'Running' },
                { value: 'completed', label: 'Completed' },
                { value: 'failed', label: 'Failed' },
                { value: 'cancelled', label: 'Cancelled' },
              ]}
              className="w-full sm:w-40"
            />
            <Input
              placeholder="Symbol (e.g., BTC)"
              value={symbolFilter}
              onChange={(e) => setSymbolFilter(e.target.value.toUpperCase())}
              className="w-full sm:w-40"
            />
            <Button variant="outline" onClick={fetchBacktests} leftIcon={<RefreshCw className="h-4 w-4" />}>
              Refresh
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* Backtests List */}
      <Card>
        <CardContent className="pt-0">
          {loading ? (
            <div className="py-12 text-center">
              <div className="animate-spin rounded-full h-8 w-8 border-2 border-primary-600 border-t-transparent mx-auto" />
              <p className="mt-4 text-dark-500 dark:text-dark-400">Loading backtests...</p>
            </div>
          ) : filteredBacktests.length === 0 ? (
            <div className="text-center py-12">
              <BarChart3 className="h-12 w-12 text-dark-300 dark:text-dark-600 mx-auto mb-4" />
              <p className="text-dark-500 dark:text-dark-400 mb-4">
                {search ? 'No backtests match your search' : 'No backtests yet'}
              </p>
              {!search && (
                <Button onClick={() => navigate('/backtest/create')} leftIcon={<Plus className="h-4 w-4" />}>
                  Run Your First Backtest
                </Button>
              )}
            </div>
          ) : (
            <div className="divide-y divide-dark-200 dark:divide-dark-800">
              {filteredBacktests.map((bt) => (
                <div key={bt.id} className="p-4 hover:bg-dark-50 dark:hover:bg-dark-800/50 transition-colors">
                  <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
                    <div className="flex items-center gap-4 flex-1 min-w-0">
                      <div className="w-12 h-12 rounded-xl bg-primary-100 dark:bg-primary-900/30 flex items-center justify-center flex-shrink-0">
                        <BarChart3 className="h-6 w-6 text-primary-600 dark:text-primary-400" />
                      </div>
                      <div className="min-w-0">
                        <div className="flex items-center gap-3">
                          <label className="flex items-center gap-2 cursor-pointer">
                            <input
                              type="checkbox"
                              checked={compareIds.includes(bt.id)}
                              onChange={() => toggleCompare(bt.id)}
                              className="h-4 w-4 rounded border-dark-300 text-primary-600 focus:ring-primary-500"
                            />
                            <Link to={`/backtest/${bt.id}`} className="font-semibold text-dark-900 dark:text-white truncate hover:text-primary-600 dark:hover:text-primary-400 block max-w-xs sm:max-w-md">
                              {bt.name}
                            </Link>
                          </label>
                        </div>
                        <div className="flex flex-wrap items-center gap-3 mt-1 text-sm text-dark-500 dark:text-dark-400">
                          <span className="font-mono">{bt.symbol}</span>
                          <span>•</span>
                          <span>{bt.timeframe}</span>
                          <span>•</span>
                          <span>{formatRelativeTime(bt.created_at)}</span>
                        </div>
                      </div>
                    </div>

                    <div className="flex items-center gap-3 sm:ml-4">
                      <StatusBadge status={bt.status} />
                      
                      {bt.status === 'completed' && (
                        <>
                          <span className={cn('font-mono font-medium', bt.total_pnl >= 0 ? 'text-green-600 dark:text-green-400' : 'text-red-600 dark:text-red-400')}>
                            {bt.total_pnl >= 0 ? '+' : ''}{formatCurrency(bt.total_pnl)} ({formatPercent(bt.total_pnl_pct)})
                          </span>
                          <span className="text-sm text-dark-500 dark:text-dark-400">
                            WR: {bt.win_rate.toFixed(1)}% | DD: {formatPercent(bt.max_drawdown_pct)}
                          </span>
                        </>
                      )}

                      {bt.status === 'running' && (
                        <div className="flex items-center gap-3 w-48">
                          <div className="h-2 bg-dark-200 dark:bg-dark-700 rounded-full overflow-hidden flex-1">
                            <div
                              className="h-full bg-primary-600 transition-all duration-300"
                              style={{ width: `${bt.progress}%` }}
                            />
                          </div>
                          <span className="text-xs text-dark-500 dark:text-dark-400 w-16 text-right">
                            {bt.progress.toFixed(1)}%
                          </span>
                        </div>
                      )}

                      <div className="flex items-center gap-1">
                        <Link to={`/backtest/${bt.id}`}>
                          <Button variant="ghost" size="sm" leftIcon={<FileText className="h-4 w-4" />} />
                        </Link>
                        {bt.status === 'pending' || bt.status === 'failed' || bt.status === 'cancelled' ? (
                          <Button variant="ghost" size="sm" onClick={() => handleRun(bt.id)} leftIcon={<Play className="h-4 w-4" />} />
                        ) : null}
                        <Button variant="ghost" size="sm" onClick={() => handleClone(bt.id, `${bt.name} (Copy)`)} leftIcon={<Copy className="h-4 w-4" />} />
                        <Button variant="ghost" size="sm" onClick={() => setDeleteConfirm({ id: bt.id, name: bt.name })} leftIcon={<Trash2 className="h-4 w-4 text-red-500" />} />
                      </div>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Delete Confirmation */}
      <ConfirmDialog
        isOpen={!!deleteConfirm}
        onClose={() => setDeleteConfirm(null)}
        onConfirm={() => deleteConfirm && handleDelete(deleteConfirm.id)}
        title="Delete Backtest"
        message={`Are you sure you want to delete "${deleteConfirm?.name}"? This action cannot be undone.`}
        confirmText="Delete"
        variant="danger"
      />

      {/* Compare Modal */}
      <Modal
        isOpen={showCompareModal}
        onClose={() => setShowCompareModal(false)}
        title="Compare Backtests"
        size="lg"
      >
        <BacktestCompareModal backtestIds={compareIds} onClose={() => setShowCompareModal(false)} />
      </Modal>
    </div>
  );
}

function BacktestCompareModal({ backtestIds, onClose }: { backtestIds: number[]; onClose: () => void }) {
  const [comparison, setComparison] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (backtestIds.length >= 2) {
      loadComparison();
    }
  }, [backtestIds]);

  const loadComparison = async () => {
    try {
      const res = await api.compareBacktests(backtestIds);
      setComparison(res.data || res);
    } catch (error) {
      toast.error(handleApiError(error));
    } finally {
      setLoading(false);
    }
  };

  if (backtestIds.length < 2) {
    return (
      <div className="text-center py-8">
        <p className="text-dark-500 dark:text-dark-400">Select at least 2 backtests to compare</p>
      </div>
    );
  }

  if (loading) {
    return <div className="py-8 text-center"><div className="animate-spin rounded-full h-8 w-8 border-2 border-primary-600 border-t-transparent mx-auto" /></div>;
  }

  if (!comparison || comparison.error) {
    return (
      <div className="text-center py-8">
        <p className="text-red-500">{comparison?.error || 'Failed to load comparison'}</p>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Metrics Comparison Table */}
      <div className="overflow-x-auto">
        <table className="table">
          <thead>
            <tr>
              <th>Metric</th>
              {comparison.metrics_comparison.map((m: any) => (
                <th key={m.id} className="text-center">{m.name}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            <MetricRow label="Total Trades" key="total_trades" data={comparison.metrics_comparison} formatter={v => v.toString()} />
            <MetricRow label="Win Rate" key="win_rate" data={comparison.metrics_comparison} formatter={v => formatPercent(v)} />
            <MetricRow label="Total PnL" key="total_pnl" data={comparison.metrics_comparison} formatter={v => formatCurrency(v)} pnl={true} />
            <MetricRow label="Total PnL %" key="total_pnl_pct" data={comparison.metrics_comparison} formatter={v => formatPercent(v)} pnl={true} />
            <MetricRow label="Max Drawdown %" key="max_drawdown_pct" data={comparison.metrics_comparison} formatter={v => formatPercent(v)} />
            <MetricRow label="Sharpe Ratio" key="sharpe_ratio" data={comparison.metrics_comparison} formatter={v => v ? v.toFixed(2) : 'N/A'} />
            <MetricRow label="Profit Factor" key="profit_factor" data={comparison.metrics_comparison} formatter={v => v ? v.toFixed(2) : 'N/A'} />
            <MetricRow label="Expectancy" key="expectancy" data={comparison.metrics_comparison} formatter={v => v ? formatCurrency(v) : 'N/A'} pnl={true} />
          </tbody>
        </table>
      </div>

      {/* Equity Curves Comparison - placeholder for chart */}
      <div className="p-4 bg-dark-50 dark:bg-dark-800/50 rounded-lg">
        <h4 className="font-medium text-dark-900 dark:text-white mb-3">Equity Curves Comparison</h4>
        <p className="text-sm text-dark-500 dark:text-dark-400 text-center py-8">
          Chart visualization coming soon
        </p>
      </div>

      <div className="flex justify-end gap-2 pt-4 border-t border-dark-200 dark:border-dark-800">
        <Button variant="outline" onClick={onClose}>Close</Button>
      </div>
    </div>
  );
}

function MetricRow({ label, key: rowKey, data, formatter, pnl = false }: { 
  label: string; 
  key: string; 
  data: any[]; 
  formatter: (v: number) => string; 
  pnl?: boolean;
}) {
  const values = data.map(d => d[rowKey]);
  const bestIdx = values.reduce((best, curr, i) => {
    if (curr === null || curr === undefined) return best;
    if (values[best] === null || values[best] === undefined) return i;
    return (pnl ? curr > values[best] : curr > values[best]) ? i : best;
  }, 0);

  return (
    <tr key={rowKey}>
      <td className="font-medium text-dark-700 dark:text-dark-300">{label}</td>
      {data.map((d, i) => (
        <td key={d.id} className="text-center font-mono">
          <span className={i === bestIdx ? 'font-bold text-primary-600 dark:text-primary-400' : ''}>
            {d[rowKey] !== null && d[rowKey] !== undefined ? formatter(d[rowKey]) : 'N/A'}
          </span>
        </td>
      ))}
    </tr>
  );
}