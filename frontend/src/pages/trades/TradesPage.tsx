/** Trades list page */

import { useEffect, useState } from 'react';
import { Search, RefreshCw, Activity, CheckCircle, TrendingUp, Wallet, DollarSign } from 'lucide-react';
import { api, handleApiError } from '../../services/api';
import { Button } from '../../components/ui/Button';
import { Input } from '../../components/ui/Input';
import { Select } from '../../components/ui/Select';
import { Card, CardContent } from '../../components/ui/Card';
import { Badge, StatusBadge, SideBadge } from '../../components/ui/Badge';
import { WinRateLegend } from '../../components/ui/WinRateLegend';
import { formatCurrency, formatRelativeTime, cn } from '../../utils';
import { PositionStats, Trade, TradeStatus, TradeType } from '../../types';
import toast from 'react-hot-toast';

export function TradesPage() {
  const [trades, setTrades] = useState<Trade[]>([]);
  const [positionStats, setPositionStats] = useState<PositionStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState<'all' | TradeStatus>('all');
  const [typeFilter, setTypeFilter] = useState<'all' | TradeType>('all');
  const [symbolFilter, setSymbolFilter] = useState('');

  const fetchTrades = async () => {
    try {
      const res = await api.getTrades({ 
        status: statusFilter !== 'all' ? [statusFilter] : undefined,
        trade_type: typeFilter !== 'all' ? typeFilter : undefined,
        symbol: symbolFilter || undefined,
        page_size: 100,
      });
      setTrades(res.data || res);
    } catch (error) {
      toast.error(handleApiError(error));
    } finally {
      setLoading(false);
    }
  };

  const fetchWinRateStats = async () => {
    try {
      const res = await api.getPositionStats({ symbol: symbolFilter || undefined });
      setPositionStats(res.data || res);
    } catch (error) {
      toast.error(handleApiError(error));
    }
  };

  const refreshAll = () => {
    fetchTrades();
    fetchWinRateStats();
  };

  useEffect(() => {
    fetchTrades();
    fetchWinRateStats();
  }, [statusFilter, typeFilter, symbolFilter]);

  const filteredTrades = trades.filter(t => 
    !search || 
    t.symbol.toLowerCase().includes(search.toLowerCase()) ||
    t.id.toString().includes(search)
  );

  // Stats
  const filledTrades = filteredTrades.filter(t => t.status === 'filled');
  const entryTrades = filledTrades.filter(t => t.trade_type === 'entry');
  const exitTrades = filledTrades.filter(t => t.trade_type !== 'entry');
  const totalPnl = exitTrades.reduce((sum: number, t: Trade) => sum + t.pnl, 0)
    - entryTrades.reduce((sum: number, t: Trade) => sum + t.fee, 0);
  const totalFees = filledTrades.reduce((sum: number, t: Trade) => sum + t.fee, 0);
  const closedWinRate = positionStats ? `${positionStats.win_rate.toFixed(1)}%` : '—';
  const closedWinRateDetail = positionStats
    ? `${positionStats.winning_trades}W · ${positionStats.losing_trades}L on ${positionStats.closed_positions} closed`
    : 'Loading closed positions...';
  const hasTradeTableFilters = statusFilter !== 'all' || typeFilter !== 'all' || Boolean(search);
  const winRateScope = `${symbolFilter ? `Symbol: ${symbolFilter}` : 'All symbols'}${hasTradeTableFilters ? ' · status/type/search filters ignored' : ''}`;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-dark-900 dark:text-white">Trades</h1>
          <p className="text-dark-500 dark:text-dark-400 mt-1">View your trade history and fills</p>
        </div>
        <Button variant="outline" onClick={refreshAll} leftIcon={<RefreshCw className="h-4 w-4" />}>
          Refresh
        </Button>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-1 md:grid-cols-5 gap-4">
        <StatCard title="Total Trades" value={filteredTrades.length} icon={<Activity className="h-5 w-5" />} color="blue" />
        <StatCard title="Filled" value={filledTrades.length} icon={<CheckCircle className="h-5 w-5" />} color="green" />
        <StatCard
          title="Closed Win Rate"
          value={closedWinRate}
          subtitle={closedWinRateDetail}
          icon={<TrendingUp className="h-5 w-5" />}
          color="purple"
        />
        <StatCard title="Net Realized PnL" value={formatCurrency(totalPnl)} icon={<Wallet className="h-5 w-5" />} color="green" />
        <StatCard title="Total Fees" value={formatCurrency(totalFees)} icon={<DollarSign className="h-5 w-5" />} color="orange" />
      </div>

      {positionStats && (
        <WinRateLegend
          winRate={positionStats.win_rate}
          winning={positionStats.winning_trades}
          losing={positionStats.losing_trades}
          closedPositions={positionStats.closed_positions}
          scope={winRateScope}
        />
      )}

      {/* Filters */}
      <Card>
        <CardContent className="pt-6">
          <div className="flex flex-col sm:flex-row gap-4">
            <div className="relative flex-1 max-w-md">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-dark-400" />
              <Input
                placeholder="Search symbol or ID..."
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
                { value: 'filled', label: 'Filled' },
                { value: 'partial', label: 'Partial' },
                { value: 'cancelled', label: 'Cancelled' },
                { value: 'rejected', label: 'Rejected' },
                { value: 'failed', label: 'Failed' },
              ]}
              className="w-full sm:w-36"
            />
            <Select
              value={typeFilter}
              onChange={(e) => setTypeFilter(e.target.value as any)}
              options={[
                { value: 'all', label: 'All Types' },
                { value: 'entry', label: 'Entry' },
                { value: 'exit', label: 'Exit' },
                { value: 'partial_tp', label: 'Partial TP' },
                { value: 'stop_loss', label: 'Stop Loss' },
                { value: 'trailing_stop', label: 'Trailing Stop' },
                { value: 'recovery_stop', label: 'Recovery Stop' },
                { value: 'force_close', label: 'Force Close' },
              ]}
              className="w-full sm:w-40"
            />
            <Input
              placeholder="Symbol (e.g., BTC)"
              value={symbolFilter}
              onChange={(e) => setSymbolFilter(e.target.value.toUpperCase())}
              className="w-full sm:w-40"
            />
          </div>
        </CardContent>
      </Card>

      {/* Trades Table */}
      <Card>
        <CardContent className="pt-0">
          {loading ? (
            <div className="py-12 text-center">
              <div className="animate-spin rounded-full h-8 w-8 border-2 border-primary-600 border-t-transparent mx-auto" />
              <p className="mt-4 text-dark-500 dark:text-dark-400">Loading trades...</p>
            </div>
          ) : filteredTrades.length === 0 ? (
            <div className="text-center py-12">
              <Activity className="h-12 w-12 text-dark-300 dark:text-dark-600 mx-auto mb-4" />
              <p className="text-dark-500 dark:text-dark-400">No trades found</p>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="table">
                <thead>
                  <tr>
                    <th>Symbol</th>
                    <th>Type</th>
                    <th>Side</th>
                    <th>Status</th>
                    <th>Price</th>
                    <th>Qty</th>
                    <th>Filled</th>
                    <th>Fee</th>
                    <th>PnL</th>
                    <th>PnL (R)</th>
                    <th>Time</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredTrades.slice(0, 100).map((trade) => (
                    <tr key={trade.id}>
                      <td>
                        <span className="font-mono font-medium hover:text-primary-600 dark:hover:text-primary-400 cursor-pointer">
                          {trade.symbol}
                        </span>
                      </td>
                      <td>
                        <Badge variant="gray" size="sm">{trade.trade_type.replace('_', ' ')}</Badge>
                      </td>
                      <td><SideBadge side={trade.side} /></td>
                      <td><StatusBadge status={trade.status} /></td>
                      <td className="font-mono">{trade.price.toFixed(4)}</td>
                      <td className="font-mono">{trade.quantity}</td>
                      <td className="font-mono">{trade.filled_quantity}</td>
                      <td className="font-mono">{formatCurrency(trade.fee)}</td>
                      <td className={cn('font-mono font-medium', trade.pnl >= 0 ? 'text-green-600 dark:text-green-400' : 'text-red-600 dark:text-red-400')}>
                        {trade.pnl >= 0 ? '+' : ''}{formatCurrency(trade.pnl)}
                      </td>
                      <td className={cn('font-mono font-medium', trade.pnl_r >= 0 ? 'text-green-600 dark:text-green-400' : 'text-red-600 dark:text-red-400')}>
                        {trade.pnl_r >= 0 ? '+' : ''}{trade.pnl_r.toFixed(2)}R
                      </td>
                      <td className="text-sm text-dark-500 dark:text-dark-400">{formatRelativeTime(trade.created_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {filteredTrades.length > 100 && (
                <p className="px-6 py-4 text-sm text-dark-500 dark:text-dark-400 text-center">
                  Showing 100 of {filteredTrades.length} trades
                </p>
              )}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}

function StatCard({ title, value, subtitle, icon, color }: {
  title: string; 
  value: string | number; 
  subtitle?: string;
  icon: React.ReactNode; 
  color: string;
}) {
  const colors = {
    blue: 'bg-blue-100 dark:bg-blue-900/30 text-blue-600 dark:text-blue-400',
    green: 'bg-green-100 dark:bg-green-900/30 text-green-600 dark:text-green-400',
    purple: 'bg-purple-100 dark:bg-purple-900/30 text-purple-600 dark:text-purple-400',
    orange: 'bg-orange-100 dark:bg-orange-900/30 text-orange-600 dark:text-orange-400',
  };
  return (
    <Card className="stat-card">
      <div className="flex items-start justify-between">
        <div>
          <p className="stat-label">{title}</p>
          <p className="stat-value">{value}</p>
          {subtitle && <p className="mt-1 text-xs text-dark-500 dark:text-dark-400">{subtitle}</p>}
        </div>
        <div className={cn('p-3 rounded-xl', colors[color as keyof typeof colors])}>{icon}</div>
      </div>
    </Card>
  );
}

