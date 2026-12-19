/** Positions list page */

import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Search, RefreshCw, X, Activity, CheckCircle, Wallet, TrendingUp, TrendingDown } from 'lucide-react';
import { api, handleApiError } from '../../services/api';
import { useWebSocket } from '../../context/WebSocketContext';
import { Button } from '../../components/ui/Button';
import { Input } from '../../components/ui/Input';
import { Select } from '../../components/ui/Select';
import { Card, CardHeader, CardTitle, CardContent } from '../../components/ui/Card';
import { Badge, StatusBadge, SideBadge } from '../../components/ui/Badge';
import { WinRateLegend } from '../../components/ui/WinRateLegend';
import { formatCurrency, formatPercent, formatRelativeTime, cn } from '../../utils';
import { PositionSummary, PositionStatus } from '../../types';
import toast from 'react-hot-toast';

export function PositionsPage() {
  const { onPositionUpdate, onPositionClosed } = useWebSocket();
  const [positions, setPositions] = useState<PositionSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState<'all' | 'open' | 'closed'>('all');
  const [sideFilter, setSideFilter] = useState<'all' | 'long' | 'short'>('all');
  const [symbolFilter, setSymbolFilter] = useState('');

  const fetchPositions = async () => {
    try {
      const statusMap: Record<string, PositionStatus[]> = {
        all: [],
        open: ['open', 'partial_exit', 'trailing', 'recovery'],
        closed: ['closed', 'stopped_out', 'tp_hit', 'force_closed'],
      };
      
      const res = await api.getPositions({ 
        status: statusMap[statusFilter],
        symbol: symbolFilter || undefined,
      });
      let data = res.data || res;
      
      // Filter by side
      if (sideFilter !== 'all') {
        data = data.filter((p: PositionSummary) => p.side === sideFilter);
      }
      
      setPositions(data);
    } catch (error) {
      toast.error(handleApiError(error));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchPositions();
  }, [statusFilter, symbolFilter]);

  // WebSocket handlers
  useEffect(() => {
    const unsubUpdate = onPositionUpdate((position) => {
      setPositions(prev => {
        const idx = prev.findIndex(p => p.id === position.id);
        if (idx >= 0) {
          const updated = [...prev];
          updated[idx] = position;
          return updated;
        }
        return [...prev, position];
      });
    });

    const unsubClosed = onPositionClosed((position) => {
      setPositions(prev => {
        const idx = prev.findIndex(p => p.id === position.id);
        if (idx >= 0) {
          const updated = [...prev];
          updated[idx] = position;
          return updated;
        }
        return prev;
      });
    });

    return () => {
      unsubUpdate();
      unsubClosed();
    };
  }, [onPositionUpdate, onPositionClosed]);

  const filteredPositions = positions.filter(p => 
    !search || 
    p.symbol.toLowerCase().includes(search.toLowerCase()) ||
    p.id.toString().includes(search)
  );

  const openPositions = filteredPositions.filter(p => 
    ['open', 'partial_exit', 'trailing', 'recovery'].includes(p.status)
  );
  const closedPositions = filteredPositions.filter(p => 
    ['closed', 'stopped_out', 'tp_hit', 'force_closed'].includes(p.status)
  );

  // Stats
  const totalPnl = filteredPositions.reduce((sum: number, p: PositionSummary) => sum + p.total_pnl, 0);
  const closedWins = closedPositions.filter((p: PositionSummary) => p.total_pnl > 0).length;
  const closedLosses = closedPositions.filter((p: PositionSummary) => p.total_pnl < 0).length;
  const winRate = closedPositions.length > 0 
    ? (closedWins / closedPositions.length) * 100
    : 0;
  const hasPositionFilters = Boolean(search || symbolFilter) || statusFilter !== 'all' || sideFilter !== 'all';

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-dark-900 dark:text-white">Positions</h1>
          <p className="text-dark-500 dark:text-dark-400 mt-1">View and manage your trading positions</p>
        </div>
        <Button variant="outline" onClick={fetchPositions} leftIcon={<RefreshCw className="h-4 w-4" />}>
          Refresh
        </Button>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <StatCard title="Open Positions" value={openPositions.length} icon={<Activity className="h-5 w-5" />} color="blue" />
        <StatCard title="Closed Positions" value={closedPositions.length} icon={<CheckCircle className="h-5 w-5" />} color="green" />
        <StatCard 
          title="Total PnL" 
          value={formatCurrency(totalPnl)} 
          change={`${totalPnl >= 0 ? '+' : ''}${((totalPnl / filteredPositions.reduce((s, p) => s + p.notional, 1)) * 100).toFixed(2)}%`}
          changePositive={totalPnl >= 0}
          icon={<Wallet className="h-5 w-5" />} 
          color="purple" 
        />
        <StatCard
          title="Closed Win Rate"
          value={`${winRate.toFixed(1)}%`}
          change={`${closedWins}W · ${closedLosses}L on ${closedPositions.length} closed`}
          changePositive={winRate >= 50}
          icon={<TrendingUp className="h-5 w-5" />}
          color="orange"
        />
      </div>

      <WinRateLegend
        winRate={winRate}
        winning={closedWins}
        losing={closedLosses}
        closedPositions={closedPositions.length}
        scope={hasPositionFilters ? 'Current positions filter' : 'All positions'}
      />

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
                { value: 'open', label: 'Open Only' },
                { value: 'closed', label: 'Closed Only' },
              ]}
              className="w-full sm:w-40"
            />
            <Select
              value={sideFilter}
              onChange={(e) => setSideFilter(e.target.value as any)}
              options={[
                { value: 'all', label: 'All Sides' },
                { value: 'long', label: 'Long Only' },
                { value: 'short', label: 'Short Only' },
              ]}
              className="w-full sm:w-40"
            />
            <Input
              placeholder="Filter by symbol (e.g., BTC)"
              value={symbolFilter}
              onChange={(e) => setSymbolFilter(e.target.value.toUpperCase())}
              className="w-full sm:w-48"
            />
            {(search || statusFilter !== 'all' || sideFilter !== 'all' || symbolFilter) && (
              <Button variant="ghost" size="sm" onClick={() => { setSearch(''); setStatusFilter('all'); setSideFilter('all'); setSymbolFilter(''); }}>
                <X className="h-4 w-4" />
                Clear
              </Button>
            )}
          </div>
        </CardContent>
      </Card>

      {/* Tabs */}
      <div className="border-b border-dark-200 dark:border-dark-800">
        <nav className="flex gap-4" aria-label="Position tabs">
          <button
            onClick={() => {}}
            className={cn(
              'px-1 py-3 text-sm font-medium border-b-2 transition-colors',
              'border-primary-600 text-primary-600 dark:text-primary-400'
            )}
          >
            Open Positions <span className="ml-2 px-2 py-0.5 text-xs bg-primary-100 dark:bg-primary-900/30 text-primary-700 dark:text-primary-400 rounded-full">{openPositions.length}</span>
          </button>
          <button
            onClick={() => {}}
            className={cn(
              'px-1 py-3 text-sm font-medium border-b-2 transition-colors',
              'border-transparent text-dark-500 dark:text-dark-400 hover:text-dark-700 dark:hover:text-dark-300'
            )}
          >
            Closed Positions <span className="ml-2 px-2 py-0.5 text-xs bg-dark-100 dark:bg-dark-800 text-dark-600 dark:text-dark-400 rounded-full">{closedPositions.length}</span>
          </button>
        </nav>
      </div>

      {/* Open Positions Table */}
      <Card>
        <CardHeader>
          <CardTitle>Open Positions ({openPositions.length})</CardTitle>
        </CardHeader>
        <CardContent>
          {loading ? (
            <div className="py-8 text-center">
              <div className="animate-spin rounded-full h-8 w-8 border-2 border-primary-600 border-t-transparent mx-auto" />
            </div>
          ) : openPositions.length === 0 ? (
            <div className="text-center py-12">
              <Activity className="h-12 w-12 text-dark-300 dark:text-dark-600 mx-auto mb-4" />
              <p className="text-dark-500 dark:text-dark-400">No open positions</p>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="table">
                <thead>
                  <tr>
                    <th>Symbol</th>
                    <th>Side</th>
                    <th>Status</th>
                    <th>Entry</th>
                    <th>Current</th>
                    <th>Qty</th>
                    <th>Notional</th>
                    <th>PnL</th>
                    <th>PnL %</th>
                    <th>Stop</th>
                    <th>Trailing</th>
                    <th>Time</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {openPositions.map((pos) => (
                    <tr key={pos.id}>
                      <td>
                        <Link to={`/positions/${pos.id}`} className="font-mono font-medium hover:text-primary-600 dark:hover:text-primary-400">
                          {pos.symbol}
                        </Link>
                      </td>
                      <td><SideBadge side={pos.side} /></td>
                      <td><StatusBadge status={pos.status} /></td>
                      <td className="font-mono">{pos.entry_price.toFixed(4)}</td>
                      <td className="font-mono">{pos.current_price?.toFixed(4) || '-'}</td>
                      <td className="font-mono">{pos.remaining_quantity} / {pos.quantity}</td>
                      <td className="font-mono">{formatCurrency(pos.notional)}</td>
                      <td className={cn('font-mono font-medium', pos.unrealized_pnl >= 0 ? 'text-green-600 dark:text-green-400' : 'text-red-600 dark:text-red-400')}>
                        {pos.unrealized_pnl >= 0 ? '+' : ''}{formatCurrency(pos.unrealized_pnl)}
                      </td>
                      <td className={cn('font-mono font-medium', pos.pnl_pct >= 0 ? 'text-green-600 dark:text-green-400' : 'text-red-600 dark:text-red-400')}>
                        {pos.pnl_pct >= 0 ? '+' : ''}{formatPercent(pos.pnl_pct)}
                      </td>
                      <td className="font-mono">{pos.current_stop.toFixed(4)}</td>
                      <td>
                        {pos.trailing_activated ? (
                          <Badge variant="info" dot>Active</Badge>
                        ) : (
                          <Badge variant="gray" size="sm">Inactive</Badge>
                        )}
                      </td>
                      <td className="text-sm text-dark-500 dark:text-dark-400">{formatRelativeTime(pos.entry_time)}</td>
                      <td>
                        <Link to={`/positions/${pos.id}`}>
                          <Button variant="ghost" size="sm">View</Button>
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Closed Positions Table */}
      <Card>
        <CardHeader>
          <CardTitle>Closed Positions ({closedPositions.length})</CardTitle>
        </CardHeader>
        <CardContent>
          {closedPositions.length === 0 ? (
            <div className="text-center py-12">
              <CheckCircle className="h-12 w-12 text-dark-300 dark:text-dark-600 mx-auto mb-4" />
              <p className="text-dark-500 dark:text-dark-400">No closed positions</p>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="table">
                <thead>
                  <tr>
                    <th>Symbol</th>
                    <th>Side</th>
                    <th>Status</th>
                    <th>Entry</th>
                    <th>Exit</th>
                    <th>Qty</th>
                    <th>PnL</th>
                    <th>PnL %</th>
                    <th>Duration</th>
                    <th>Time</th>
                  </tr>
                </thead>
                <tbody>
                  {closedPositions.slice(0, 50).map((pos) => {
                    const exitPrice = pos.side === 'long' 
                      ? pos.entry_price + (pos.realized_pnl / pos.quantity)
                      : pos.entry_price - (pos.realized_pnl / pos.quantity);
                    return (
                      <tr key={pos.id}>
                        <td>
                          <Link to={`/positions/${pos.id}`} className="font-mono font-medium hover:text-primary-600 dark:hover:text-primary-400">
                            {pos.symbol}
                          </Link>
                        </td>
                        <td><SideBadge side={pos.side} /></td>
                        <td><StatusBadge status={pos.status} /></td>
                        <td className="font-mono">{pos.entry_price.toFixed(4)}</td>
                        <td className="font-mono">{exitPrice.toFixed(4)}</td>
                        <td className="font-mono">{pos.quantity}</td>
                        <td className={cn('font-mono font-medium', pos.total_pnl >= 0 ? 'text-green-600 dark:text-green-400' : 'text-red-600 dark:text-red-400')}>
                          {pos.total_pnl >= 0 ? '+' : ''}{formatCurrency(pos.total_pnl)}
                        </td>
                        <td className={cn('font-mono font-medium', pos.pnl_pct >= 0 ? 'text-green-600 dark:text-green-400' : 'text-red-600 dark:text-red-400')}>
                          {pos.pnl_pct >= 0 ? '+' : ''}{formatPercent(pos.pnl_pct)}
                        </td>
                        <td className="text-sm text-dark-500 dark:text-dark-400">
                          {pos.exit_time && pos.entry_time 
                            ? Math.round((new Date(pos.exit_time).getTime() - new Date(pos.entry_time).getTime()) / 60000) + 'm'
                            : '-'}
                        </td>
                        <td className="text-sm text-dark-500 dark:text-dark-400">{formatRelativeTime(pos.entry_time)}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
              {closedPositions.length > 50 && (
                <p className="mt-4 text-sm text-dark-500 dark:text-dark-400 text-center">
                  Showing 50 of {closedPositions.length} closed positions
                </p>
              )}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}

function StatCard({ title, value, change, changePositive, icon, color }: { 
  title: string; 
  value: string | number; 
  change?: string; 
  changePositive?: boolean; 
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
          {change && (
            <p className={cn('stat-change', changePositive ? 'stat-change-positive' : 'stat-change-negative')}>
              {changePositive ? <TrendingUp className="h-4 w-4" /> : <TrendingDown className="h-4 w-4" />}
              {change}
            </p>
          )}
        </div>
        <div className={cn('p-3 rounded-xl', colors[color as keyof typeof colors])}>{icon}</div>
      </div>
    </Card>
  );
}

