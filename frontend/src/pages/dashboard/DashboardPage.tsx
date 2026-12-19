/** Dashboard page */

import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  BarChart3,
  Bot,
  LineChart as LineChartIcon,
  Plus,
  RefreshCw,
  Settings,
  TrendingDown,
  TrendingUp,
  Wallet,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  CartesianGrid,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api, handleApiError } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import { useWebSocket } from '../../context/WebSocketContext';
import { Button } from '../../components/ui/Button';
import { Card, CardHeader, CardTitle, CardContent } from '../../components/ui/Card';
import { StatusBadge, SideBadge } from '../../components/ui/Badge';
import { WinRateLegend } from '../../components/ui/WinRateLegend';
import { formatCurrency, formatPercent, formatDateTime, formatRelativeTime, cn } from '../../utils';
import {
  BotConfigSummary,
  PositionSummary,
  BacktestSummary,
  PortfolioEquityCurve,
  PortfolioEquityPoint,
} from '../../types';
import toast from 'react-hot-toast';

interface StatCardProps {
  title: string;
  value: string;
  change?: string;
  changePositive?: boolean;
  icon: React.ReactNode;
  bgColor: string;
  valueClassName?: string;
}

function StatCard({ title, value, change, changePositive, icon, bgColor, valueClassName }: StatCardProps) {
  return (
    <Card className="stat-card">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="stat-label">{title}</p>
          <p className={cn('stat-value', valueClassName)}>{value}</p>
          {change && (
            <p
              className={cn(
                'stat-change',
                changePositive === undefined
                  ? 'text-dark-500 dark:text-dark-400'
                  : changePositive
                    ? 'stat-change-positive'
                    : 'stat-change-negative'
              )}
            >
              {changePositive !== undefined &&
                (changePositive ? (
                  <TrendingUp className="h-4 w-4 shrink-0" />
                ) : (
                  <TrendingDown className="h-4 w-4 shrink-0" />
                ))}
              <span className="truncate">{change}</span>
            </p>
          )}
        </div>
        <div className={cn('p-3 rounded-xl shrink-0', bgColor)}>{icon}</div>
      </div>
    </Card>
  );
}

const signedCurrency = (value: number) => `${value > 0 ? '+' : ''}${formatCurrency(value)}`;

const EVENT_LABELS: Record<string, string> = {
  start: 'Starting equity',
  entry: 'Entry',
  exit: 'Exit',
  partial_tp: 'Partial TP',
  stop_loss: 'Stop Loss',
  trailing_stop: 'Trailing Stop',
  recovery_stop: 'Recovery Stop',
  force_close: 'Force Close',
  mark_to_market: 'Mark-to-market (open positions)',
};

function formatChartTime(value: string | number): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '';
  return date.toLocaleString('en-US', {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

function EquityTooltip({ active, payload }: any) {
  if (!active || !payload || payload.length === 0) return null;
  const point = payload[0].payload as PortfolioEquityPoint;
  const isCurrent = point.kind === 'current';
  const isStart = point.kind === 'start';
  const eventLabel = EVENT_LABELS[point.event] || point.event;

  return (
    <div className="rounded-lg border border-dark-200 dark:border-dark-700 bg-white dark:bg-dark-800 p-3 shadow-lg">
      <p className="text-xs text-dark-500 dark:text-dark-400">{formatDateTime(point.timestamp)}</p>
      <p className="mt-1 font-semibold text-dark-900 dark:text-white">{formatCurrency(point.equity)}</p>
      <p
        className={cn(
          'text-xs font-medium',
          point.pnl >= 0 ? 'text-green-600 dark:text-green-400' : 'text-red-600 dark:text-red-400'
        )}
      >
        {signedCurrency(point.pnl)} ({formatPercent(point.pnl_pct)}) since start
      </p>
      {!isStart && (
        <p className="mt-1 text-xs text-dark-500 dark:text-dark-400">
          {isCurrent ? eventLabel : `${point.symbol || 'Trade'} · ${eventLabel} · ${signedCurrency(point.delta)}`}
        </p>
      )}
    </div>
  );
}

function EquityCurveChart({ curve }: { curve: PortfolioEquityCurve }) {
  const points = curve.points || [];
  const positive = curve.total_pnl >= 0;
  const color = positive ? '#16a34a' : '#dc2626';
  const chartData = points.map((point) => ({
    ...point,
    ts: new Date(point.timestamp).getTime(),
  }));

  if (chartData.length === 0) {
    return (
      <div className="flex h-72 items-center justify-center text-sm text-dark-500 dark:text-dark-400">
        No equity data yet
      </div>
    );
  }

  return (
    <>
      <div className="h-72 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={chartData} margin={{ top: 8, right: 12, left: 4, bottom: 0 }}>
            <defs>
              <linearGradient id="portfolioEquityFill" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor={color} stopOpacity={0.28} />
                <stop offset="100%" stopColor={color} stopOpacity={0.02} />
              </linearGradient>
            </defs>
            <CartesianGrid stroke="#94a3b8" strokeOpacity={0.18} strokeDasharray="4 4" vertical={false} />
            <XAxis
              dataKey="ts"
              type="number"
              domain={['dataMin', 'dataMax']}
              tickFormatter={(value: number) => formatChartTime(value)}
              minTickGap={48}
              tickLine={false}
              axisLine={false}
              tick={{ fontSize: 11, fill: '#94a3b8' }}
            />
            <YAxis
              domain={['auto', 'auto']}
              width={78}
              tickLine={false}
              axisLine={false}
              tick={{ fontSize: 11, fill: '#94a3b8' }}
              tickFormatter={(value: number) => formatCurrency(Number(value))}
            />
            <Tooltip
              content={<EquityTooltip />}
              cursor={{ stroke: '#94a3b8', strokeDasharray: '3 3', strokeOpacity: 0.4 }}
            />
            <ReferenceLine y={curve.initial_equity} stroke="#94a3b8" strokeDasharray="4 4" strokeOpacity={0.7} />
            <Area
              type="monotone"
              dataKey="equity"
              stroke={color}
              strokeWidth={2.5}
              fill="url(#portfolioEquityFill)"
              dot={false}
              activeDot={{ r: 4, strokeWidth: 0, fill: color }}
              isAnimationActive={false}
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>
      {curve.total_trades === 0 && (
        <p className="mt-2 text-center text-sm text-dark-500 dark:text-dark-400">
          No trades yet — the curve will populate as soon as the bot starts filling orders.
        </p>
      )}
    </>
  );
}

export function DashboardPage() {
  const { user } = useAuth();
  const { onPositionUpdate, onBotStatusChange, onBacktestProgress } = useWebSocket();
  const [botConfigs, setBotConfigs] = useState<BotConfigSummary[]>([]);
  const [openPositions, setOpenPositions] = useState<PositionSummary[]>([]);
  const [recentBacktests, setRecentBacktests] = useState<BacktestSummary[]>([]);
  const [equityCurve, setEquityCurve] = useState<PortfolioEquityCurve | null>(null);
  const [stats, setStats] = useState({
    totalPnl: 0,
    totalRealized: 0,
    totalUnrealized: 0,
    winRate: 0,
    winning: 0,
    losing: 0,
    closedPositions: 0,
    totalPositions: 0,
    openPositionsCount: 0,
    activeBots: 0,
    totalFees: 0,
    currentEquity: 10000,
    initialEquity: 10000,
  });
  const [loading, setLoading] = useState(true);
  const refreshTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  // Fetch data
  const fetchData = async () => {
    try {
      const [configsRes, positionsRes, backtestsRes, positionStatsRes, equityRes] = await Promise.all([
        api.getBotConfigs({ active_only: true, page_size: 10 }),
        api.getOpenPositions(),
        api.getBacktests({ page_size: 5 }),
        api.getPositionStats(),
        api.getEquityCurve(),
      ]);

      const configs = configsRes.data || configsRes;
      const positions = positionsRes.data || positionsRes;
      const backtests = backtestsRes.data || backtestsRes;
      const positionStats = positionStatsRes.data || positionStatsRes;
      const curve: PortfolioEquityCurve = equityRes.data || equityRes;

      setBotConfigs(configs);
      setOpenPositions(positions);
      setRecentBacktests(backtests);
      setEquityCurve(curve);

      setStats({
        totalPnl: positionStats.total_pnl,
        totalRealized: positionStats.total_realized_pnl,
        totalUnrealized: positionStats.total_unrealized_pnl,
        winRate: positionStats.win_rate,
        winning: positionStats.winning_trades,
        losing: positionStats.losing_trades,
        closedPositions: positionStats.closed_positions,
        totalPositions: positionStats.total_positions,
        openPositionsCount: positionStats.open_positions,
        activeBots: configs.filter((c: BotConfigSummary) => c.is_active).length,
        totalFees: positionStats.total_fees,
        currentEquity: curve.current_equity,
        initialEquity: curve.initial_equity,
      });
    } catch (error) {
      toast.error(handleApiError(error));
    } finally {
      setLoading(false);
    }
  };

  const scheduleRefresh = () => {
    if (refreshTimer.current) clearTimeout(refreshTimer.current);
    refreshTimer.current = setTimeout(() => {
      fetchData();
    }, 1200);
  };

  useEffect(() => {
    fetchData();
    const interval = setInterval(fetchData, 30000);
    return () => clearInterval(interval);
  }, []);

  useEffect(() => {
    return () => {
      if (refreshTimer.current) clearTimeout(refreshTimer.current);
    };
  }, []);

  // WebSocket handlers
  useEffect(() => {
    const unsubPosition = onPositionUpdate((position) => {
      setOpenPositions((prev) => {
        const idx = prev.findIndex((p) => p.id === position.id);
        if (idx >= 0) {
          const updated = [...prev];
          updated[idx] = position;
          return updated;
        }
        return [...prev, position];
      });
      scheduleRefresh();
    });

    const unsubBot = onBotStatusChange(() => {
      scheduleRefresh();
    });

    const unsubBacktest = onBacktestProgress(() => {
      scheduleRefresh();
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
        <div className="h-8 w-48 rounded bg-dark-200 dark:bg-dark-700" />
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
          {[...Array(4)].map((_, i) => (
            <Card key={i} className="stat-card">
              <div className="h-6 bg-dark-200 dark:bg-dark-700 rounded w-3/4 mb-2" />
              <div className="h-8 bg-dark-200 dark:bg-dark-700 rounded w-1/2" />
            </Card>
          ))}
        </div>
        <Card>
          <div className="h-80 rounded bg-dark-100 dark:bg-dark-800" />
        </Card>
      </div>
    );
  }

  const pnlPositive = stats.totalPnl >= 0;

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
          title="Net Total PnL"
          value={formatCurrency(stats.totalPnl)}
          change={`${signedCurrency(stats.totalRealized)} realized · ${signedCurrency(stats.totalUnrealized)} open`}
          changePositive={pnlPositive}
          icon={<Wallet className="h-6 w-6" />}
          bgColor={pnlPositive ? 'bg-green-100 dark:bg-green-900/30' : 'bg-red-100 dark:bg-red-900/30'}
          valueClassName={pnlPositive ? 'text-green-600 dark:text-green-400' : 'text-red-600 dark:text-red-400'}
        />
        <StatCard
          title="Portfolio Equity"
          value={formatCurrency(stats.currentEquity)}
          change={`Start ${formatCurrency(stats.initialEquity)} · fees ${formatCurrency(stats.totalFees)}`}
          changePositive={stats.currentEquity >= stats.initialEquity}
          icon={<LineChartIcon className="h-6 w-6" />}
          bgColor="bg-blue-100 dark:bg-blue-900/30"
        />
        <StatCard
          title="Closed Win Rate"
          value={`${stats.winRate.toFixed(1)}%`}
          change={`${stats.winning}W · ${stats.losing}L on ${stats.closedPositions} closed`}
          changePositive={stats.winRate >= 50}
          icon={<TrendingUp className="h-6 w-6" />}
          bgColor="bg-purple-100 dark:bg-purple-900/30"
        />
        <StatCard
          title="Open Positions"
          value={stats.openPositionsCount.toString()}
          change={`${stats.totalPositions} total · ${stats.activeBots} active bot${stats.activeBots === 1 ? '' : 's'}`}
          icon={<Activity className="h-6 w-6" />}
          bgColor="bg-orange-100 dark:bg-orange-900/30"
        />
      </div>

      <WinRateLegend
        winRate={stats.winRate}
        winning={stats.winning}
        losing={stats.losing}
        closedPositions={stats.closedPositions}
        scope="All symbols"
      />

      {/* Equity Curve */}
      <Card>
        <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
          <div>
            <CardTitle className="flex items-center gap-2">
              <LineChartIcon className="h-5 w-5 text-primary-600 dark:text-primary-400" />
              Equity Curve
            </CardTitle>
            <p className="mt-1 text-sm text-dark-500 dark:text-dark-400">
              Net profit at a glance — fees included, last point marks open positions to market
            </p>
          </div>
          {equityCurve && (
            <div className="flex flex-wrap items-center gap-2 text-xs font-medium">
              <span className="rounded-full bg-dark-100 dark:bg-dark-800 px-3 py-1 text-dark-600 dark:text-dark-300">
                Realized{' '}
                <span
                  className={cn(
                    'ml-1',
                    equityCurve.realized_pnl >= 0
                      ? 'text-green-600 dark:text-green-400'
                      : 'text-red-600 dark:text-red-400'
                  )}
                >
                  {signedCurrency(equityCurve.realized_pnl)}
                </span>
              </span>
              <span className="rounded-full bg-dark-100 dark:bg-dark-800 px-3 py-1 text-dark-600 dark:text-dark-300">
                Open{' '}
                <span
                  className={cn(
                    'ml-1',
                    equityCurve.unrealized_pnl >= 0
                      ? 'text-green-600 dark:text-green-400'
                      : 'text-red-600 dark:text-red-400'
                  )}
                >
                  {signedCurrency(equityCurve.unrealized_pnl)}
                </span>
              </span>
              <span className="rounded-full bg-dark-100 dark:bg-dark-800 px-3 py-1 text-dark-600 dark:text-dark-300">
                Fees {formatCurrency(equityCurve.total_fees)}
              </span>
            </div>
          )}
        </CardHeader>
        <CardContent>
          {equityCurve ? (
            <EquityCurveChart curve={equityCurve} />
          ) : (
            <div className="flex h-72 items-center justify-center text-sm text-dark-500 dark:text-dark-400">
              Loading equity curve...
            </div>
          )}
        </CardContent>
      </Card>

      {/* Main Content Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Active Bots */}
        <Card className="lg:col-span-2">
          <CardHeader className="flex flex-row items-center justify-between">
            <div>
              <CardTitle>Active Bots</CardTitle>
              <p className="mt-1 text-sm text-dark-500 dark:text-dark-400">
                {stats.activeBots} running configuration{stats.activeBots === 1 ? '' : 's'}
              </p>
            </div>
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
                <p className="text-dark-500 dark:text-dark-400 mb-4">No active bot configurations</p>
                <Link to="/bot-configs/create">
                  <Button leftIcon={<Plus className="h-4 w-4" />}>Create Your First Bot</Button>
                </Link>
              </div>
            ) : (
              <div className="space-y-3">
                {botConfigs.map((config) => (
                  <Link
                    key={config.id}
                    to={`/bot-configs/${config.id}`}
                    className="flex items-center justify-between gap-3 p-4 rounded-lg bg-dark-50 dark:bg-dark-800/50 hover:bg-dark-100 dark:hover:bg-dark-800 transition-colors"
                  >
                    <div className="flex items-center gap-4 min-w-0">
                      <div
                        className={cn(
                          'w-10 h-10 rounded-lg flex items-center justify-center shrink-0',
                          config.is_active ? 'bg-green-100 dark:bg-green-900/30' : 'bg-gray-100 dark:bg-gray-800'
                        )}
                      >
                        <Bot
                          className={cn(
                            'h-5 w-5',
                            config.is_active ? 'text-green-600 dark:text-green-400' : 'text-gray-500'
                          )}
                        />
                      </div>
                      <div className="min-w-0">
                        <p className="font-medium text-dark-900 dark:text-white truncate">{config.name}</p>
                        <p className="text-sm text-dark-500 dark:text-dark-400 truncate">
                          {config.is_paper ? 'Paper' : 'Live'} • {config.trade_usd}$ • {config.leverage}x • Max {config.max_open_trades}
                        </p>
                      </div>
                    </div>
                    <div className="flex items-center gap-4 shrink-0">
                      <StatusBadge status={config.is_active ? 'running' : 'cancelled'} />
                      {config.total_pnl !== null && (
                        <span
                          className={cn(
                            'font-medium font-mono',
                            config.total_pnl >= 0
                              ? 'text-green-600 dark:text-green-400'
                              : 'text-red-600 dark:text-red-400'
                          )}
                        >
                          {formatCurrency(config.total_pnl)}
                        </span>
                      )}
                      <span className="text-sm font-medium text-primary-600 dark:text-primary-400">View</span>
                    </div>
                  </Link>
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
            <Link to="/trades" className="block">
              <Button variant="outline" className="w-full justify-start" leftIcon={<Wallet className="h-4 w-4" />}>
                View Trades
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
                      <div className="min-w-0">
                        <p className="font-medium text-dark-900 dark:text-white truncate">{position.symbol}</p>
                        <p className="text-xs text-dark-500 dark:text-dark-400">
                          Entry: {position.entry_price.toFixed(4)} • {position.remaining_quantity} / {position.quantity}
                        </p>
                      </div>
                    </div>
                    <div className="flex items-center gap-4 text-right">
                      <div>
                        <p
                          className={cn(
                            'font-medium font-mono',
                            position.total_pnl >= 0
                              ? 'text-green-600 dark:text-green-400'
                              : 'text-red-600 dark:text-red-400'
                          )}
                        >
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
                        <span
                          className={cn(
                            'font-medium',
                            backtest.total_pnl >= 0
                              ? 'text-green-600 dark:text-green-400'
                              : 'text-red-600 dark:text-red-400'
                          )}
                        >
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
