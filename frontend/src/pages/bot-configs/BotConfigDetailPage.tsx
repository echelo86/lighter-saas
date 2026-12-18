/** Bot Config Detail page */

import { useEffect, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { ArrowLeft, Play, Pause, Edit, Trash2, Settings, Activity, BarChart3, Wallet, AlertTriangle } from 'lucide-react';
import { api, handleApiError } from '../../services/api';
import { useWebSocket } from '../../context/WebSocketContext';
import { Button } from '../../components/ui/Button';
import { Card, CardHeader, CardTitle, CardContent } from '../../components/ui/Card';
import { Badge, StatusBadge, SideBadge } from '../../components/ui/Badge';
import { ConfirmDialog } from '../../components/ui/Modal';
import { formatCurrency, formatPercent, formatRelativeTime, cn } from '../../utils';
import { BotConfig, PositionSummary } from '../../types';
import toast from 'react-hot-toast';

export function BotConfigDetailPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { onPositionUpdate, onPositionClosed, onBotStatusChange } = useWebSocket();
  const [config, setConfig] = useState<BotConfig | null>(null);
  const [positions, setPositions] = useState<PositionSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<'overview' | 'positions' | 'trades' | 'settings'>('overview');
  const [deleteConfirm, setDeleteConfirm] = useState(false);

  const configId = parseInt(id || '0');

  const fetchData = async () => {
    try {
      const [configRes, positionsRes] = await Promise.all([
        api.getBotConfig(configId),
        api.getPositions({ bot_config_id: configId, page_size: 100 }),
      ]);
      setConfig(configRes.data || configRes);
      setPositions(positionsRes.data || positionsRes);
    } catch (error) {
      toast.error(handleApiError(error));
      navigate('/bot-configs');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, [configId]);

  // WebSocket handlers
  useEffect(() => {
    const upsertPosition = (position: PositionSummary) => {
      if (position.bot_config_id === configId) {
        setPositions(prev => {
          const idx = prev.findIndex(p => p.id === position.id);
          if (idx >= 0) {
            const updated = [...prev];
            updated[idx] = position;
            return updated;
          }
          return [...prev, position];
        });
      }
    };
    const unsubPosition = onPositionUpdate(upsertPosition);
    const unsubClosed = onPositionClosed(upsertPosition);

    const unsubBot = onBotStatusChange((data) => {
      if (data.bot_config_id === configId) {
        fetchData();
      }
    });

    return () => {
      unsubPosition();
      unsubClosed();
      unsubBot();
    };
  }, [onPositionUpdate, onPositionClosed, onBotStatusChange, configId]);

  const handleToggleActive = async () => {
    if (!config) return;
    try {
      if (config.is_active) {
        await api.deactivateBotConfig(configId);
      } else {
        await api.activateBotConfig(configId);
      }
      toast.success(config.is_active ? 'Bot deactivated' : 'Bot activated');
      fetchData();
    } catch (error) {
      toast.error(handleApiError(error));
    }
  };

  const handleDelete = async () => {
    try {
      await api.deleteBotConfig(configId);
      toast.success('Bot configuration deleted');
      navigate('/bot-configs');
    } catch (error) {
      toast.error(handleApiError(error));
    }
  };

  if (loading) {
    return (
      <div className="space-y-6 animate-pulse">
        <div className="h-8 bg-dark-200 dark:bg-dark-700 rounded w-1/4" />
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
          {[...Array(4)].map((_, i) => (
            <Card key={i} className="stat-card"><div className="h-20 bg-dark-200 dark:bg-dark-700 rounded" /></Card>
          ))}
        </div>
      </div>
    );
  }

  if (!config) return null;

  const openPositions = positions.filter(p => 
    ['open', 'partial_exit', 'trailing', 'recovery'].includes(p.status)
  );

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div className="flex items-center gap-4">
          <Button variant="ghost" size="sm" onClick={() => navigate('/bot-configs')}>
            <ArrowLeft className="h-4 w-4" />
          </Button>
          <div>
            <h1 className="text-2xl font-bold text-dark-900 dark:text-white">{config.name}</h1>
            <p className="text-dark-500 dark:text-dark-400">{config.description || 'No description'}</p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <StatusBadge status={config.is_active ? 'running' : 'cancelled'} />
          <Badge variant={config.is_live ? 'danger' : 'info'} className="ml-2">
            {config.is_live ? 'Live' : 'Paper'}
          </Badge>
          <Button variant="outline" onClick={handleToggleActive} leftIcon={config.is_active ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4" />}>
            {config.is_active ? 'Stop' : 'Start'}
          </Button>
          <Button variant="ghost" onClick={() => navigate(`/bot-configs/${config.id}/edit`)} leftIcon={<Edit className="h-4 w-4" />}>
            Edit
          </Button>
          <Button variant="ghost" onClick={() => setDeleteConfirm(true)}>
            <Trash2 className="h-4 w-4 text-red-500" />
          </Button>
        </div>
      </div>

      {/* Tabs */}
      <div className="border-b border-dark-200 dark:border-dark-800">
        <nav className="flex gap-4" aria-label="Tabs">
          {[
            { id: 'overview', label: 'Overview', icon: Activity },
            { id: 'positions', label: 'Positions', icon: Activity, count: openPositions.length },
            { id: 'trades', label: 'Trades', icon: BarChart3 },
            { id: 'settings', label: 'Settings', icon: Settings },
          ].map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id as any)}
              className={cn(
                'flex items-center gap-2 px-1 py-3 text-sm font-medium border-b-2 transition-colors',
                activeTab === tab.id
                  ? 'border-primary-600 text-primary-600 dark:text-primary-400'
                  : 'border-transparent text-dark-500 dark:text-dark-400 hover:text-dark-700 dark:hover:text-dark-300'
              )}
            >
              <tab.icon className="h-4 w-4" />
              {tab.label}
              {tab.count !== undefined && tab.count > 0 && (
                <span className="px-2 py-0.5 text-xs bg-primary-100 dark:bg-primary-900/30 text-primary-700 dark:text-primary-400 rounded-full">
                  {tab.count}
                </span>
              )}
            </button>
          ))}
        </nav>
      </div>

      {/* Tab Content */}
      {activeTab === 'overview' && <OverviewTab config={config} />}
      {activeTab === 'positions' && <PositionsTab positions={positions} />}
      {activeTab === 'trades' && <TradesTab configId={configId} />}
      {activeTab === 'settings' && <SettingsTab onDelete={() => setDeleteConfirm(true)} />}

      {/* Delete Confirmation */}
      <ConfirmDialog
        isOpen={deleteConfirm}
        onClose={() => setDeleteConfirm(false)}
        onConfirm={handleDelete}
        title="Delete Configuration"
        message={`Are you sure you want to delete "${config.name}"? This action cannot be undone.`}
        confirmText="Delete"
        variant="danger"
      />
    </div>
  );
}

// Tab Components
function OverviewTab({ config }: { config: BotConfig }) {
  return (
    <div className="space-y-6 py-6">
      {/* Key Metrics */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <MetricCard title="Trade Size" value={`${config.trade_usd}$`} icon={<Wallet className="h-5 w-5" />} color="green" />
        <MetricCard title="Leverage" value={`${config.leverage}x`} icon={<Activity className="h-5 w-5" />} color="blue" />
        <MetricCard title="Max Positions" value={config.max_open_trades.toString()} icon={<BarChart3 className="h-5 w-5" />} color="purple" />
        <MetricCard title="Daily Loss Limit" value={`${config.max_daily_loss_usd}$`} icon={<AlertTriangle className="h-5 w-5" />} color="red" />
      </div>

      {/* Configuration Sections */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <ConfigSection title="Risk Management" items={[
          { label: 'Max Open Trades', value: config.max_open_trades.toString() },
          { label: 'Max Daily Loss', value: `${config.max_daily_loss_usd}$` },
          { label: 'Cooldown', value: `${config.cooldown_minutes} min` },
          { label: 'Risk Per Trade', value: `${(config.risk_per_trade_pct * 100).toFixed(1)}%` },
        ]} />
        
        <ConfigSection title="Position Management" items={[
          { label: 'Take Profit', value: `${(config.tp_pct * 100).toFixed(1)}%` },
          { label: 'ATR SL Multiplier', value: config.atr_sl_multiplier.toString() },
          { label: 'Trailing Stop', value: config.trailing_enabled ? 'Enabled' : 'Disabled' },
          { label: 'Recovery Stop', value: `${(config.recovery_sl_pct * 100).toFixed(1)}%` },
        ]} />

        <ConfigSection title="Advanced Features" items={[
          { label: 'Partial TP', value: config.partial_tp_enabled ? 'Enabled' : 'Disabled' },
          { label: 'Vol Normalized Trailing', value: config.vol_normalized_trailing ? 'Enabled' : 'Disabled' },
          { label: 'Risk-Based Sizing', value: config.use_risk_based_sizing ? 'Enabled' : 'Disabled' },
          { label: 'Max Correlation Exposure', value: `${(config.max_correlation_exposure * 100).toFixed(0)}%` },
        ]} />

        <ConfigSection title="Scanner Settings" items={[
          { label: 'Scan Interval', value: `${config.scan_interval_minutes} min` },
          { label: 'Warmup Bars', value: config.warmup_bars.toString() },
          { label: 'Workers', value: config.workers.toString() },
          { label: 'Symbol Count', value: config.symbol_qta.toString() },
          {
            label: 'Trading Universe',
            value: config.watchlist && config.watchlist.length > 0
              ? config.watchlist.join(', ')
              : `All pairs (top ${config.symbol_qta} by volume)`,
          },
        ]} />
      </div>
    </div>
  );
}

function MetricCard({ title, value, icon, color }: { title: string; value: string; icon: React.ReactNode; color: string }) {
  const colors = {
    green: 'bg-green-100 dark:bg-green-900/30 text-green-600 dark:text-green-400',
    blue: 'bg-blue-100 dark:bg-blue-900/30 text-blue-600 dark:text-blue-400',
    purple: 'bg-purple-100 dark:bg-purple-900/30 text-purple-600 dark:text-purple-400',
    red: 'bg-red-100 dark:bg-red-900/30 text-red-600 dark:text-red-400',
  };
  return (
    <Card className="stat-card">
      <div className="flex items-start justify-between">
        <div>
          <p className="stat-label">{title}</p>
          <p className="stat-value text-2xl">{value}</p>
        </div>
        <div className={cn('p-3 rounded-xl', colors[color as keyof typeof colors])}>{icon}</div>
      </div>
    </Card>
  );
}

function ConfigSection({ title, items }: { title: string; items: { label: string; value: string }[] }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">{title}</CardTitle>
      </CardHeader>
      <CardContent>
        <dl className="space-y-3">
          {items.map((item, i) => (
            <div key={i} className="flex justify-between py-2 border-b border-dark-100 dark:border-dark-800 last:border-0">
              <dt className="text-sm text-dark-500 dark:text-dark-400">{item.label}</dt>
              <dd className="text-sm font-medium text-dark-900 dark:text-white">{item.value}</dd>
            </div>
          ))}
        </dl>
      </CardContent>
    </Card>
  );
}

function PositionsTab({ positions }: { positions: PositionSummary[] }) {
  const openPositions = positions.filter(p => 
    ['open', 'partial_exit', 'trailing', 'recovery'].includes(p.status)
  );
  const closedPositions = positions.filter(p => 
    ['closed', 'stopped_out', 'tp_hit', 'force_closed'].includes(p.status)
  );

  return (
    <div className="py-6">
      <div className="space-y-6">
        {openPositions.length > 0 && (
          <section>
            <h3 className="text-lg font-semibold text-dark-900 dark:text-white mb-4">Open Positions ({openPositions.length})</h3>
            <PositionTable positions={openPositions} />
          </section>
        )}
        {closedPositions.length > 0 && (
          <section>
            <h3 className="text-lg font-semibold text-dark-900 dark:text-white mb-4">Closed Positions ({closedPositions.length})</h3>
            <PositionTable positions={closedPositions} />
          </section>
        )}
        {positions.length === 0 && (
          <div className="text-center py-12">
            <Activity className="h-12 w-12 text-dark-300 dark:text-dark-600 mx-auto mb-4" />
            <p className="text-dark-500 dark:text-dark-400">No positions yet</p>
          </div>
        )}
      </div>
    </div>
  );
}

function PositionTable({ positions }: { positions: PositionSummary[] }) {
  return (
    <div className="overflow-x-auto">
      <table className="table">
        <thead>
          <tr>
            <th>Symbol</th>
            <th>Side</th>
            <th>Status</th>
            <th>Entry</th>
            <th>Qty</th>
            <th>PnL</th>
            <th>Stop</th>
            <th>Time</th>
          </tr>
        </thead>
        <tbody>
          {positions.map((pos) => (
            <tr key={pos.id}>
              <td className="font-mono font-medium">{pos.symbol}</td>
              <td><SideBadge side={pos.side} /></td>
              <td><StatusBadge status={pos.status} /></td>
              <td className="font-mono">{pos.entry_price.toFixed(4)}</td>
              <td className="font-mono">{pos.remaining_quantity} / {pos.quantity}</td>
              <td className={cn('font-mono font-medium', pos.total_pnl >= 0 ? 'text-green-600 dark:text-green-400' : 'text-red-600 dark:text-red-400')}>
                {pos.total_pnl >= 0 ? '+' : ''}{formatCurrency(pos.total_pnl)} ({formatPercent(pos.pnl_pct)})
              </td>
              <td className="font-mono">{pos.current_stop.toFixed(4)}</td>
              <td className="text-sm text-dark-500 dark:text-dark-400">{formatRelativeTime(pos.entry_time)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function TradesTab({ configId }: { configId: number }) {
  const [trades, setTrades] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  const fetchTrades = async () => {
    try {
      const res = await api.getTrades({ bot_config_id: configId, page_size: 100 });
      setTrades(res.data || res);
    } catch (error) {
      toast.error(handleApiError(error));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchTrades();
    const timer = setInterval(fetchTrades, 15000);
    return () => clearInterval(timer);
  }, [configId]);

  if (loading) {
    return <div className="py-12 text-center text-dark-500 dark:text-dark-400">Loading trades...</div>;
  }

  if (trades.length === 0) {
    return (
      <div className="py-12 text-center">
        <BarChart3 className="h-12 w-12 text-dark-300 dark:text-dark-600 mx-auto mb-4" />
        <p className="text-dark-500 dark:text-dark-400">No trades yet</p>
      </div>
    );
  }

  return (
    <div className="py-6">
      <Card>
        <CardContent>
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
                  <th>Fee</th>
                  <th>PnL</th>
                  <th>Time</th>
                </tr>
              </thead>
              <tbody>
                {trades.map((trade) => (
                  <tr key={trade.id}>
                    <td className="font-mono font-medium">{trade.symbol}</td>
                    <td><Badge variant="gray" size="sm">{trade.trade_type.replace('_', ' ')}</Badge></td>
                    <td><SideBadge side={trade.side} /></td>
                    <td><StatusBadge status={trade.status} /></td>
                    <td className="font-mono">{trade.price.toFixed(4)}</td>
                    <td className="font-mono">{trade.quantity}</td>
                    <td className="font-mono">{formatCurrency(trade.fee)}</td>
                    <td className={cn('font-mono font-medium', trade.pnl >= 0 ? 'text-green-600 dark:text-green-400' : 'text-red-600 dark:text-red-400')}>
                      {trade.pnl >= 0 ? '+' : ''}{formatCurrency(trade.pnl)}
                    </td>
                    <td className="text-sm text-dark-500 dark:text-dark-400">{formatRelativeTime(trade.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}

function SettingsTab({ onDelete }: { onDelete: () => void }) {
  return (
    <div className="py-6 space-y-6">
      <Card>
        <CardHeader>
          <CardTitle>Danger Zone</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="flex items-center justify-between p-4 bg-red-50 dark:bg-red-900/20 rounded-lg border border-red-200 dark:border-red-800">
            <div>
              <p className="font-medium text-red-700 dark:text-red-400">Delete Configuration</p>
              <p className="text-sm text-red-600 dark:text-red-500 mt-1">Permanently delete this bot configuration and all associated data</p>
            </div>
            <Button variant="danger" onClick={onDelete}>Delete</Button>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}