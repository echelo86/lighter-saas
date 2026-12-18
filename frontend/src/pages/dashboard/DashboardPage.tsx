/** Dashboard page */

import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  TrendingUp,
  TrendingDown,
  Wallet,
  Activity,
  BarChart3,
  Bot,
  Plus,
  RefreshCw,
} from 'lucide-react';
import { api, handleApiError } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import { useWebSocket } from '../../context/WebSocketContext';
import { Button } from '../../components/ui/Button';
import { Card, CardHeader, CardTitle, CardContent } from '../../components/ui/Card';
import { StatusBadge, SideBadge } from '../../components/ui/Badge';
import { formatCurrency, formatPercent, formatRelativeTime, cn } from '../../utils';
import { BotConfigSummary, PositionSummary, BacktestSummary } from '../../types';
import toast from 'react-hot-toast';

interface StatCardProps {
  title: string;
  value: string;
  change?: string;
  changePositive?: boolean;
  icon: React.ReactNode;
  bgColor: string;
}

function StatCard({ title, value, change, changePositive, icon, bgColor }: StatCardProps) {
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
        <div className={cn('p-3 rounded-xl', bgColor)}>
          {icon}
        </div>
      </div>
    </Card>
  );
}

export function DashboardPage() {
  const { user } = useAuth();
  const { onPositionUpdate, onBotStatusChange, onBacktestProgress } = useWebSocket();
  const [botConfigs, setBotConfigs] = useState<BotConfigSummary[]>([]);
  const [openPositions, setOpenPositions] = useState<PositionSummary[]>([]);
  const [recentBacktests, setRecentBacktests] = useState<BacktestSummary[]>([]);
  const [stats, setStats] = useState({
    totalPnl: 0,
    totalPnlPct: 0,
    winRate: 0,
    totalTrades: 0,
    activeBots: 0,
    openPositionsCount: 0,
  });
  const [loading, setLoading] = useState(true);

  // Fetch data
  const fetchData = async () => {
    try {
      const [configsRes, positionsRes, backtestsRes] = await Promise.all([
        api.getBotConfigs({ active_only: true, page_size: 10 }),
        api.getOpenPositions(),
        api.getBacktests({ page_size: 5 }),
      ]);

      const configs = configsRes.data || configsRes;
      const positions = positionsRes.data || positionsRes;
      const backtests = backtestsRes.data || backtestsRes;

      setBotConfigs(configs);
      setOpenPositions(positions);
      setRecentBacktests(backtests);

      // Calculate stats
      const totalPnl = positions.reduce((sum: number, p: PositionSummary) => sum + p.total_pnl, 0);
      const totalNotional = positions.reduce((sum: number, p: PositionSummary) => sum + p.notional, 0);
      const totalPnlPct = totalNotional > 0 ? (totalPnl / totalNotional) * 100 : 0;

      const closedPositions = positions.filter((p: PositionSummary) => 
        ['closed', 'stopped_out', 'tp_hit', 'force_closed'].includes(p.status)
      );
      const winningTrades = closedPositions.filter((p: PositionSummary) => p.realized_pnl > 0).length;
      const winRate = closedPositions.length > 0 ? (winningTrades / closedPositions.length) * 100 : 0;

      setStats({
        totalPnl,
        totalPnlPct,
        winRate,
        totalTrades: positions.length,
        activeBots: configs.filter((c: BotConfigSummary) => c.is_active).length,
        openPositionsCount: positions.filter((p: PositionSummary) => 
          ['open', 'partial_exit', 'trailing', 'recovery'].includes(p.status)
        ).length,
      });
    } catch (error) {
      toast.error(handleApiError(error));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, []);

  // WebSocket handlers
  useEffect(() => {
    const unsubPosition = onPositionUpdate((position) => {
      setOpenPositions(prev => {
        const idx = prev.findIndex(p => p.id === position.id);
        if (idx >= 0) {
          const updated = [...prev];
          updated[idx] = position;
          return updated;
        }
        return [...prev, position];
      });
      fetchData(); // Refresh stats
    });

    const unsubBot = onBotStatusChange(() => {
      fetchData();
    });

    const unsubBacktest = onBacktestProgress(() => {
      fetchData();
    });

    return () => {
      unsubPosition();
      unsubBot();
      unsubBacktest();
    };
  }, [onPositionUpdate, onBotStatusChange, onBacktestProgress]);

  if (loading) {
    return (
      <div className="space-y-6 animate-pulse">
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
          {[...Array(4)].map((_, i) => (
            <Card key={i} className="stat-card">
              <div className="h-6 bg-dark-200 dark:bg-dark-700 rounded w-3/4 mb-2" />
              <div className="h-8 bg-dark-200 dark:bg-dark-700 rounded w-1/2" />
            </Card>
          ))}
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-dark-900 dark:text-white">Dashboard</h1>
          <p className="text-dark-500 dark:text-dark-400 mt-1">
            Welcome back, {user?.full_name || user?.email?.split('@')[0] || 'Trader'}!
          </p>
        </div>
        <Button onClick={fetchData} variant="ghost" size="sm">
          <RefreshCw className="h-4 w-4" />
          Refresh
        </Button>
      </div>

      {/* Stats Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          title="Total PnL"
          value={formatCurrency(stats.totalPnl)}
          change={`${stats.totalPnlPct >= 0 ? '+' : ''}${stats.totalPnlPct.toFixed(2)}%`}
          changePositive={stats.totalPnl >= 0}
          icon={<Wallet className="h-6 w-6" />}
          bgColor="bg-green-100 dark:bg-green-900/30"
        />
        <StatCard
          title="Win Rate"
          value={`${stats.winRate.toFixed(1)}%`}
          icon={<TrendingUp className="h-6 w-6" />}
          bgColor="bg-blue-100 dark:bg-blue-900/30"
        />
        <StatCard
          title="Active Bots"
          value={stats.activeBots.toString()}
          change={`${botConfigs.length} total`}
          icon={<Bot className="h-6 w-6" />}
          bgColor="bg-purple-100 dark:bg-purple-900/30"
        />
        <StatCard
          title="Open Positions"
          value={stats.openPositionsCount.toString()}
          change={`${stats.totalTrades} total trades`}
          icon={<Activity className="h-6 w-6" />}
          bgColor="bg-orange-100 dark:bg-orange-900/30"
        />
      </div>

      {/* Main Content Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Active Bots */}
        <Card className="lg:col-span-2">
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle>Active Bot Configurations</CardTitle>
            <Link to="/bot-configs/create">
              <Button size="sm" leftIcon={<Plus className="h-4 w-4" />}>
                New Bot
              </Button>
            </Link>
          </CardHeader>
          <CardContent>
            {botConfigs.length === 0 ? (
              <div className="text-center py-12">
                <Bot className="h-12 w-12 text-dark-300 dark:text-dark-600 mx-auto mb-4" />
                <p className="text-dark-500 dark:text-dark-400 mb-4">No bot configurations yet</p>
                <Link to="/bot-configs/create">
                  <Button leftIcon={<Plus className="h-4 w-4" />}>Create Your First Bot</Button>
                </Link>
              </div>
            ) : (
              <div className="space-y-3">
                {botConfigs.map((config) => (
                  <div
                    key={config.id}
                    className="flex items-center justify-between p-4 rounded-lg bg-dark-50 dark:bg-dark-800/50 hover:bg-dark-100 dark:hover:bg-dark-800 transition-colors cursor-pointer"
                    onClick={() => window.location.href = `/bot-configs/${config.id}`}
                  >
                    <div className="flex items-center gap-4">
                      <div className={cn(
                        'w-10 h-10 rounded-lg flex items-center justify-center',
                        config.is_active ? 'bg-green-100 dark:bg-green-900/30' : 'bg-gray-100 dark:bg-gray-800'
                      )}>
                        <Bot className={cn('h-5 w-5', config.is_active ? 'text-green-600 dark:text-green-400' : 'text-gray-500')} />
                      </div>
                      <div>
                        <p className="font-medium text-dark-900 dark:text-white">{config.name}</p>
                        <p className="text-sm text-dark-500 dark:text-dark-400">
                          {config.is_paper ? 'Paper' : 'Live'} • {config.trade_usd}$ • {config.leverage}x • Max {config.max_open_trades}
                        </p>
                      </div>
                    </div>
                    <div className="flex items-center gap-4">
                      <StatusBadge status={config.is_active ? 'running' : 'cancelled'} />
                      {config.total_pnl !== null && (
                        <span className={cn('font-medium', config.total_pnl >= 0 ? 'text-green-600 dark:text-green-400' : 'text-red-600 dark:text-red-400')}>
                          {formatCurrency(config.total_pnl)}
                        </span>
                      )}
                      <Button variant="ghost" size="sm" onClick={(e) => { e.stopPropagation(); window.location.href = `/bot-configs/${config.id}`; }}>
                        View
                      </Button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>

        {/* Quick Actions */}
        <Card>
          <CardHeader>
            <CardTitle>Quick Actions</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            <Link to="/bot-configs/create" className="block">
              <Button variant="outline" className="w-full justify-start" leftIcon={<Plus className="h-4 w-4" />}>
                Create New Bot
              </Button>
            </Link>
            <Link to="/backtest/create" className="block">
              <Button variant="outline" className="w-full justify-start" leftIcon={<BarChart3 className="h-4 w-4" />}>
                Run Backtest
              </Button>
            </Link>
            <Link to="/positions" className="block">
              <Button variant="outline" className="w-full justify-start" leftIcon={<Activity className="h-4 w-4" />}>
                View Positions
              </Button>
            </Link>
            <Link to="/settings" className="block">
              <Button variant="outline" className="w-full justify-start" leftIcon={<Settings className="h-4 w-4" />}>
                Settings
              </Button>
            </Link>
          </CardContent>
        </Card>
      </div>

      {/* Open Positions & Recent Backtests */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Open Positions */}
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle>Open Positions</CardTitle>
            <Link to="/positions">
              <Button variant="ghost" size="sm">View All</Button>
            </Link>
          </CardHeader>
          <CardContent>
            {openPositions.length === 0 ? (
              <div className="text-center py-8">
                <Activity className="h-12 w-12 text-dark-300 dark:text-dark-600 mx-auto mb-4" />
                <p className="text-dark-500 dark:text-dark-400">No open positions</p>
              </div>
            ) : (
              <div className="space-y-3 max-h-96 overflow-y-auto">
                {openPositions.slice(0, 10).map((position) => (
                  <div key={position.id} className="flex items-center justify-between p-3 rounded-lg bg-dark-50 dark:bg-dark-800/50">
                    <div className="flex items-center gap-3 min-w-0">
                      <SideBadge side={position.side} />
                      <div>
                        <p className="font-medium text-dark-900 dark:text-white truncate">{position.symbol}</p>
                        <p className="text-xs text-dark-500 dark:text-dark-400">
                          Entry: {position.entry_price.toFixed(4)} • {position.remaining_quantity} / {position.quantity}
                        </p>
                      </div>
                    </div>
                    <div className="flex items-center gap-4 text-right">
                      <div>
                        <p className={cn('font-medium', position.total_pnl >= 0 ? 'text-green-600 dark:text-green-400' : 'text-red-600 dark:text-red-400')}>
                          {formatCurrency(position.total_pnl)}
                        </p>
                        <p className="text-xs text-dark-500 dark:text-dark-400">
                          {formatPercent(position.pnl_pct)}
                        </p>
                      </div>
                      <StatusBadge status={position.status} />
                    </div>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>

        {/* Recent Backtests */}
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle>Recent Backtests</CardTitle>
            <Link to="/backtest">
              <Button variant="ghost" size="sm">View All</Button>
            </Link>
          </CardHeader>
          <CardContent>
            {recentBacktests.length === 0 ? (
              <div className="text-center py-8">
                <BarChart3 className="h-12 w-12 text-dark-300 dark:text-dark-600 mx-auto mb-4" />
                <p className="text-dark-500 dark:text-dark-400">No backtests yet</p>
                <Link to="/backtest/create">
                  <Button className="mt-4" leftIcon={<Plus className="h-4 w-4" />}>Run First Backtest</Button>
                </Link>
              </div>
            ) : (
              <div className="space-y-3">
                {recentBacktests.map((backtest) => (
                  <div key={backtest.id} className="p-3 rounded-lg bg-dark-50 dark:bg-dark-800/50">
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0 flex-1">
                        <p className="font-medium text-dark-900 dark:text-white truncate">{backtest.name}</p>
                        <p className="text-xs text-dark-500 dark:text-dark-400">
                          {backtest.symbol} • {backtest.timeframe} • {formatRelativeTime(backtest.created_at)}
                        </p>
                      </div>
                      <StatusBadge status={backtest.status} />
                    </div>
                    {backtest.status === 'completed' && (
                      <div className="mt-2 flex items-center justify-between text-sm">
                        <span className={cn('font-medium', backtest.total_pnl >= 0 ? 'text-green-600 dark:text-green-400' : 'text-red-600 dark:text-red-400')}>
                          {formatCurrency(backtest.total_pnl)} ({formatPercent(backtest.total_pnl_pct)})
                        </span>
                        <span className="text-dark-500 dark:text-dark-400">
                          WR: {backtest.win_rate.toFixed(1)}% • DD: {formatPercent(backtest.max_drawdown_pct)}
                        </span>
                      </div>
                    )}
                    {backtest.status === 'running' && (
                      <div className="mt-2">
                        <div className="h-2 bg-dark-200 dark:bg-dark-700 rounded-full overflow-hidden">
                          <div
                            className="h-full bg-primary-600 transition-all duration-300"
                            style={{ width: `${backtest.progress}%` }}
                          />
                        </div>
                        <p className="text-xs text-dark-500 dark:text-dark-400 mt-1 text-right">
                          {backtest.progress.toFixed(1)}% complete
                        </p>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

// Import Settings icon for quick actions
import { Settings } from 'lucide-react';