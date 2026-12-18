/** Position Detail page */

import { useEffect, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { ArrowLeft, RefreshCw, X } from 'lucide-react';
import { api, handleApiError } from '../../services/api';
import { useWebSocket } from '../../context/WebSocketContext';
import { Button } from '../../components/ui/Button';
import { Input } from '../../components/ui/Input';
import { Select } from '../../components/ui/Select';
import { Card, CardHeader, CardTitle, CardContent } from '../../components/ui/Card';
import { Badge, StatusBadge, SideBadge } from '../../components/ui/Badge';
import { Modal } from '../../components/ui/Modal';
import { formatCurrency, formatPercent, formatRelativeTime, formatDateTime, cn } from '../../utils';
import { Position, Trade } from '../../types';
import toast from 'react-hot-toast';

export function PositionDetailPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { onPositionUpdate, onPositionClosed, onTradeUpdate } = useWebSocket();
  const [position, setPosition] = useState<Position | null>(null);
  const [trades, setTrades] = useState<Trade[]>([]);
  const [loading, setLoading] = useState(true);
  const [closeModal, setCloseModal] = useState(false);
  const [closeQuantity, setCloseQuantity] = useState('');
  const [closeReason, setCloseReason] = useState<'manual_close' | 'stop_loss' | 'take_profit'>('manual_close');

  const positionId = parseInt(id || '0');

  const fetchData = async () => {
    try {
      const [posRes, tradesRes] = await Promise.all([
        api.getPosition(positionId),
        api.getTrades({ position_id: positionId, page_size: 100 }),
      ]);
      setPosition(posRes.data || posRes);
      setTrades(tradesRes.data || tradesRes);
    } catch (error) {
      toast.error(handleApiError(error));
      navigate('/positions');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, [positionId]);

  // WebSocket handlers
  useEffect(() => {
    const unsubUpdate = onPositionUpdate((pos) => {
      if (pos.id === positionId) {
        setPosition((prev: Position | null) => prev ? { ...prev, ...pos } as Position : null);
      }
    });

    const unsubClosed = onPositionClosed((pos) => {
      if (pos.id === positionId) {
        setPosition((prev: Position | null) => prev ? { ...prev, ...pos } as Position : null);
      }
    });

    const unsubTrade = onTradeUpdate((trade) => {
      if (trade.position_id === positionId) {
        setTrades((prev: Trade[]) => {
          const idx = prev.findIndex(t => t.id === trade.id);
          if (idx >= 0) {
            const updated = [...prev];
            updated[idx] = trade;
            return updated;
          }
          return [trade, ...prev];
        });
      }
    });

    return () => {
      unsubUpdate();
      unsubClosed();
      unsubTrade();
    };
  }, [onPositionUpdate, onPositionClosed, onTradeUpdate, positionId]);

  const handleClose = async () => {
    if (!position) return;
    try {
      const qty = closeQuantity ? parseFloat(closeQuantity) : undefined;
      await api.closePosition(positionId, { reason: closeReason, quantity: qty });
      toast.success('Position closed');
      setCloseModal(false);
      fetchData();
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

  if (!position) return null;

  const isOpen = ['open', 'partial_exit', 'trailing', 'recovery'].includes(position.status);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div className="flex items-center gap-4">
          <Button variant="ghost" size="sm" onClick={() => navigate('/positions')}>
            <ArrowLeft className="h-4 w-4" />
          </Button>
          <div>
            <div className="flex items-center gap-3">
              <h1 className="text-2xl font-bold text-dark-900 dark:text-white">{position.symbol}</h1>
              <SideBadge side={position.side} />
              <StatusBadge status={position.status} />
            </div>
            <p className="text-dark-500 dark:text-dark-400">
              Bot: {position.bot_config_id} • {formatRelativeTime(position.entry_time)}
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="ghost" size="sm" onClick={fetchData} leftIcon={<RefreshCw className="h-4 w-4" />}>
            Refresh
          </Button>
          {isOpen && (
            <Button variant="danger" onClick={() => setCloseModal(true)} leftIcon={<X className="h-4 w-4" />}>
              Close Position
            </Button>
          )}
        </div>
      </div>

      {/* Key Metrics */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <MetricCard 
          title="Entry Price" 
          value={position.entry_price.toFixed(4)} 
          icon={<TrendingUp className="h-5 w-5" />} 
          color="blue" 
        />
        <MetricCard 
          title="Quantity" 
          value={`${position.remaining_quantity} / ${position.quantity}`} 
          icon={<Activity className="h-5 w-5" />} 
          color="green" 
        />
        <MetricCard 
          title="Notional" 
          value={formatCurrency(position.notional)} 
          icon={<Wallet className="h-5 w-5" />} 
          color="purple" 
        />
        <MetricCard 
          title="Leverage" 
          value={`${position.leverage}x`} 
          icon={<BarChart3 className="h-5 w-5" />} 
          color="orange" 
        />
      </div>

      {/* PnL Section */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <PnLCard title="Realized PnL" value={position.realized_pnl} />
        <PnLCard title="Unrealized PnL" value={position.unrealized_pnl} />
        <PnLCard title="Total PnL" value={position.realized_pnl + position.unrealized_pnl - (position.entry_fee ?? 0)} />
      </div>

      {/* Details Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Position Details */}
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Position Details</CardTitle>
          </CardHeader>
          <CardContent>
            <dl className="grid grid-cols-2 gap-4">
              <DetailItem label="Status" value={<StatusBadge status={position.status} />} />
              <DetailItem label="Side" value={<SideBadge side={position.side} />} />
              <DetailItem label="Entry Price" value={position.entry_price.toFixed(4)} />
              <DetailItem label="Current Price" value={position.current_price?.toFixed(4) || '-'} />
              <DetailItem label="Quantity" value={`${position.remaining_quantity} / ${position.quantity}`} />
              <DetailItem label="Notional" value={formatCurrency(position.notional)} />
              <DetailItem label="Leverage" value={`${position.leverage}x`} />
              <DetailItem label="Initial Stop" value={position.initial_stop.toFixed(4)} />
              <DetailItem label="Current Stop" value={position.current_stop.toFixed(4)} />
              <DetailItem label="Initial TP" value={position.initial_tp.toFixed(4)} />
              <DetailItem label="Risk (USDT)" value={formatCurrency(position.risk_usd)} />
              <DetailItem label="Risk (R)" value={position.risk_r.toFixed(2)} />
              <DetailItem label="Trailing Activated" value={position.trailing_activated ? 'Yes' : 'No'} />
              <DetailItem label="Trailing High" value={position.trailing_high.toFixed(4)} />
              <DetailItem label="Recovery Mode" value={position.recovery_mode ? 'Yes' : 'No'} />
              <DetailItem label="Max Favorable" value={formatPercent(position.max_favorable_pct)} />
              <DetailItem label="Max Adverse" value={formatPercent(position.max_adverse_pct)} />
              <DetailItem label="Total Fees" value={formatCurrency(position.total_fees)} />
              <DetailItem label="Funding Paid" value={formatCurrency(position.funding_paid)} />
              <DetailItem label="Entry Time" value={formatDateTime(position.entry_time)} />
              <DetailItem label="Exit Time" value={position.exit_time ? formatDateTime(position.exit_time) : '-'} />
              <DetailItem label="Exit Reason" value={position.exit_reason || '-'} />
            </dl>
          </CardContent>
        </Card>

        {/* Partial Exits */}
        <Card>
          <CardHeader>
            <CardTitle>Partial Exits</CardTitle>
          </CardHeader>
          <CardContent>
            {position.partial_exits.length === 0 ? (
              <p className="text-dark-500 dark:text-dark-400 text-center py-4">No partial exits</p>
            ) : (
              <div className="space-y-3">
                {position.partial_exits.map((exit: { timestamp: string; price: number; quantity: number; pnl: number; fee: number; reason: string }, i: number) => (
                  <div key={i} className="p-3 rounded-lg bg-dark-50 dark:bg-dark-800/50">
                    <div className="flex justify-between text-sm">
                      <span className="text-dark-500 dark:text-dark-400">Exit #{i + 1}</span>
                      <span className="font-medium">{formatRelativeTime(exit.timestamp)}</span>
                    </div>
                    <div className="grid grid-cols-2 gap-2 mt-2 text-sm">
                      <div>
                        <span className="text-dark-500 dark:text-dark-400">Price:</span>
                        <span className="font-mono ml-2">{exit.price.toFixed(4)}</span>
                      </div>
                      <div>
                        <span className="text-dark-500 dark:text-dark-400">Qty:</span>
                        <span className="font-mono ml-2">{exit.quantity}</span>
                      </div>
                      <div>
                        <span className="text-dark-500 dark:text-dark-400">PnL:</span>
                        <span className={cn('font-mono ml-2', exit.pnl >= 0 ? 'text-green-600 dark:text-green-400' : 'text-red-600 dark:text-red-400')}>
                          {exit.pnl >= 0 ? '+' : ''}{formatCurrency(exit.pnl)}
                        </span>
                      </div>
                      <div>
                        <span className="text-dark-500 dark:text-dark-400">Fee:</span>
                        <span className="font-mono ml-2">{formatCurrency(exit.fee)}</span>
                      </div>
                      <div className="col-span-2">
                        <span className="text-dark-500 dark:text-dark-400">Reason:</span>
                        <span className="ml-2">{exit.reason}</span>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Trades */}
      <Card>
        <CardHeader>
          <CardTitle>Trades ({trades.length})</CardTitle>
        </CardHeader>
        <CardContent>
          {trades.length === 0 ? (
            <p className="text-dark-500 dark:text-dark-400 text-center py-4">No trades yet</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="table">
                <thead>
                  <tr>
                    <th>Type</th>
                    <th>Side</th>
                    <th>Status</th>
                    <th>Price</th>
                    <th>Qty</th>
                    <th>Filled</th>
                    <th>Fee</th>
                    <th>PnL</th>
                    <th>Time</th>
                  </tr>
                </thead>
                <tbody>
                  {trades.map((trade) => (
                    <tr key={trade.id}>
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
                      <td className="text-sm text-dark-500 dark:text-dark-400">{formatRelativeTime(trade.created_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Close Modal */}
      <Modal
        isOpen={closeModal}
        onClose={() => { setCloseModal(false); setCloseQuantity(''); }}
        title="Close Position"
        size="sm"
      >
        <div className="space-y-4">
          <p className="text-dark-600 dark:text-dark-400">
            Close position for <strong>{position.symbol}</strong> {position.side.toUpperCase()}?
          </p>
          <div>
            <label className="label">Quantity (leave empty for full close)</label>
            <Input
              type="number"
              step="0.001"
              min="0"
              max={position.remaining_quantity}
              value={closeQuantity}
              onChange={(e: React.ChangeEvent<HTMLInputElement>) => setCloseQuantity(e.target.value)}
              placeholder={position.remaining_quantity.toString()}
            />
          </div>
          <div>
            <label className="label">Reason</label>
            <Select
              value={closeReason}
              onChange={(e: React.ChangeEvent<HTMLSelectElement>) => setCloseReason(e.target.value as 'manual_close' | 'stop_loss' | 'take_profit')}
              options={[
                { value: 'manual_close', label: 'Manual Close' },
                { value: 'stop_loss', label: 'Stop Loss' },
                { value: 'take_profit', label: 'Take Profit' },
              ]}
            />
          </div>
          <div className="flex justify-end gap-2 pt-4">
            <Button variant="outline" onClick={() => { setCloseModal(false); setCloseQuantity(''); }}>Cancel</Button>
            <Button variant="danger" onClick={handleClose}>Close Position</Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}

function MetricCard({ title, value, icon, color }: { title: string; value: string; icon: React.ReactNode; color: string }) {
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
          <p className="stat-value text-2xl font-mono">{value}</p>
        </div>
        <div className={cn('p-3 rounded-xl', colors[color as keyof typeof colors])}>{icon}</div>
      </div>
    </Card>
  );
}

function PnLCard({ title, value }: { title: string; value: number }) {
  return (
    <Card className="stat-card">
      <p className="stat-label">{title}</p>
      <p className={cn('stat-value text-2xl font-mono', value >= 0 ? 'text-green-600 dark:text-green-400' : 'text-red-600 dark:text-red-400')}>
        {value >= 0 ? '+' : ''}{formatCurrency(value)}
      </p>
    </Card>
  );
}

function DetailItem({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div>
      <dt className="text-sm text-dark-500 dark:text-dark-400">{label}</dt>
      <dd className="text-sm font-medium text-dark-900 dark:text-white mt-1">{value}</dd>
    </div>
  );
}

// Import missing icons
import { TrendingUp, Activity, Wallet, BarChart3 } from 'lucide-react';