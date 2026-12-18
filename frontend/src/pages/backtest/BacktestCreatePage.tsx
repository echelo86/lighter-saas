/** Backtest create page */

import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowLeft } from 'lucide-react';
import { api, handleApiError } from '../../services/api';
import { Button } from '../../components/ui/Button';
import { Input } from '../../components/ui/Input';
import { Select } from '../../components/ui/Select';
import { Card, CardHeader, CardTitle, CardContent, CardDescription } from '../../components/ui/Card';
import { Label } from '../../components/ui/Label';
import { Tabs, TabsList, TabsTrigger, TabsContent } from '../../components/ui/Tabs';
import { BotConfigSummary } from '../../types';
import toast from 'react-hot-toast';
import { format } from 'date-fns';

interface FormData {
  name: string;
  description: string;
  bot_config_id: number | null;
  symbol: string;
  timeframe: '1m' | '5m' | '15m' | '1h' | '4h' | '1d';
  start_date: string;
  end_date: string;
  trade_usd: number;
  leverage: number;
  max_open_trades: number;
  tp_pct: number;
  atr_sl_multiplier: number;
  trailing_enabled: boolean;
  trailing_activation_pct: number;
  trailing_distance_pct: number;
  partial_tp_enabled: boolean;
  partial_tp_levels: number[];
  partial_tp_sizes: number[];
}

const DEFAULT_FORM: FormData = {
  name: '',
  description: '',
  bot_config_id: null,
  symbol: 'BTC',
  timeframe: '5m',
  start_date: format(new Date(Date.now() - 30 * 24 * 60 * 60 * 1000), 'yyyy-MM-dd'),
  end_date: format(new Date(), 'yyyy-MM-dd'),
  trade_usd: 100,
  leverage: 10,
  max_open_trades: 3,
  tp_pct: 2.0,
  atr_sl_multiplier: 1.5,
  trailing_enabled: true,
  trailing_activation_pct: 1.0,
  trailing_distance_pct: 0.5,
  partial_tp_enabled: true,
  partial_tp_levels: [1.0, 2.0],
  partial_tp_sizes: [50, 50],
};

const SYMBOLS = [
  'BTC', 'ETH', 'SOL', 'ARB', 'OP', 'MATIC', 'AVAX', 'LINK',
  'UNI', 'AAVE', 'MKR', 'SNX', 'COMP', 'YFI', 'CRV', 'BAL',
  'SUSHI', '1INCH', 'DYDX', 'GMX', 'GNS', 'PERP', 'APE',
  'DOGE', 'SHIB', 'PEPE', 'WIF', 'BONK'
];

const TIMEFRAMES = [
  { value: '1m', label: '1 Minute' },
  { value: '5m', label: '5 Minutes' },
  { value: '15m', label: '15 Minutes' },
  { value: '1h', label: '1 Hour' },
  { value: '4h', label: '4 Hours' },
  { value: '1d', label: '1 Day' },
];

export function BacktestCreatePage() {
  const navigate = useNavigate();
  const [form, setForm] = useState<FormData>(DEFAULT_FORM);
  const [botConfigs, setBotConfigs] = useState<BotConfigSummary[]>([]);
  const [errors, setErrors] = useState<Partial<Record<keyof FormData, string>>>({});
  const [activeTab, setActiveTab] = useState<string>('basic');
  const [submitting, setSubmitting] = useState(false);
  const [symbols, setSymbols] = useState<string[]>(SYMBOLS);
  const [availability, setAvailability] = useState<{ start: string | null; end: string | null } | null>(null);

  useEffect(() => {
    loadBotConfigs();
    loadAvailability();
  }, []);

  const loadAvailability = async () => {
    try {
      const data = await api.getBacktestAvailability();
      const available = (data?.symbols || []).map((s: { symbol: string }) => s.symbol);
      if (available.length) {
        setSymbols(available);
        if (!available.includes(form.symbol)) {
          setForm(prev => ({ ...prev, symbol: available[0] }));
        }
      }
      if (data?.start && data?.end) {
        setAvailability({ start: data.start, end: data.end });
        setForm(prev => ({
          ...prev,
          start_date: data.start.slice(0, 10),
          end_date: data.end.slice(0, 10),
        }));
      }
    } catch (error) {
      console.error('Failed to load data availability:', error);
    }
  };

  const loadBotConfigs = async () => {
    try {
      const res = await api.getBotConfigs({ active_only: true, page_size: 50 });
      const data = res.data || res;
      setBotConfigs(data);
      
      // If there's a default active config, pre-select it
      const defaultConfig = data.find((c: BotConfigSummary) => c.id === 1);
      if (defaultConfig && !form.bot_config_id) {
        setForm(prev => ({ ...prev, bot_config_id: defaultConfig.id }));
      }
    } catch (error) {
      console.error('Failed to load bot configs:', error);
    }
  };

  const validateForm = (): boolean => {
    const newErrors: Partial<Record<keyof FormData, string>> = {};
    
    if (!form.name.trim()) newErrors.name = 'Name is required';
    if (!form.bot_config_id) newErrors.bot_config_id = 'Select a bot configuration';
    if (!form.symbol.trim()) newErrors.symbol = 'Symbol is required';
    if (!form.start_date) newErrors.start_date = 'Start date is required';
    if (!form.end_date) newErrors.end_date = 'End date is required';
    if (new Date(form.start_date) >= new Date(form.end_date)) {
      newErrors.end_date = 'End date must be after start date';
    }
    if (form.trade_usd <= 0) newErrors.trade_usd = 'Trade size must be positive';
    if (form.leverage <= 0) newErrors.leverage = 'Leverage must be positive';
    if (form.max_open_trades <= 0) newErrors.max_open_trades = 'Max open trades must be positive';
    if (form.tp_pct <= 0) newErrors.tp_pct = 'Take profit must be positive';
    if (form.atr_sl_multiplier <= 0) newErrors.atr_sl_multiplier = 'ATR SL multiplier must be positive';
    
    if (form.partial_tp_enabled) {
      if (form.partial_tp_levels.length !== form.partial_tp_sizes.length) {
        newErrors.partial_tp_levels = 'Levels and sizes must match';
      }
      const totalSize = form.partial_tp_sizes.reduce((a, b) => a + b, 0);
      if (totalSize !== 100) {
        newErrors.partial_tp_sizes = 'Partial TP sizes must sum to 100%';
      }
    }

    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  const handleChange = (field: keyof FormData, value: any) => {
    setForm(prev => ({ ...prev, [field]: value }));
    if (errors[field]) {
      setErrors(prev => ({ ...prev, [field]: undefined }));
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!validateForm()) return;

    setSubmitting(true);
    try {
      const res = await api.createBacktest(form);
      const backtest = res.data || res;
      toast.success('Backtest created successfully');
      navigate(`/backtest/${backtest.id}`);
    } catch (error) {
      toast.error(handleApiError(error));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      {/* Header */}
      <div className="flex items-center gap-4">
        <Button variant="ghost" size="sm" onClick={() => navigate('/backtest')} leftIcon={<ArrowLeft className="h-4 w-4" />}>
          Back to Backtests
        </Button>
        <div>
          <h1 className="text-2xl font-bold text-dark-900 dark:text-white">Create New Backtest</h1>
          <p className="text-dark-500 dark:text-dark-400 mt-1">Configure and run a historical strategy simulation</p>
        </div>
      </div>

      {/* Tabs */}
      <Tabs value={activeTab} onValueChange={setActiveTab}>
        <TabsList className="grid w-full grid-cols-3">
          <TabsTrigger value="basic">Basic</TabsTrigger>
          <TabsTrigger value="strategy">Strategy</TabsTrigger>
          <TabsTrigger value="advanced">Advanced</TabsTrigger>
        </TabsList>

        <form id="backtest-form" onSubmit={handleSubmit}>
          {/* Basic Tab */}
          <TabsContent value="basic" className="space-y-6 pt-4">
            <Card>
              <CardHeader>
                <CardTitle>Basic Configuration</CardTitle>
                <CardDescription>Set up the fundamental parameters for your backtest</CardDescription>
              </CardHeader>
              <CardContent className="space-y-6">
                <div className="grid gap-4 sm:grid-cols-2">
                  <div>
                    <Label htmlFor="name">Backtest Name *</Label>
                    <Input
                      id="name"
                      value={form.name}
                      onChange={(e) => handleChange('name', e.target.value)}
                      placeholder="e.g., BTC 5m Strategy Test Nov 2024"
                      error={errors.name}
                    />
                  </div>
                  <div>
                    <Label htmlFor="description">Description</Label>
                    <Input
                      id="description"
                      value={form.description}
                      onChange={(e) => handleChange('description', e.target.value)}
                      placeholder="Optional description of this backtest run"
                    />
                  </div>
                </div>

                <div>
                  <Label htmlFor="bot_config_id">Bot Configuration *</Label>
                  <Select
                    id="bot_config_id"
                    value={form.bot_config_id?.toString() || ''}
                    onChange={(e) => handleChange('bot_config_id', e.target.value ? parseInt(e.target.value) : null)}
                    options={[
                      { value: '', label: 'Select a bot configuration...' },
                      ...botConfigs.map(c => ({ value: c.id.toString(), label: `${c.name} (${c.symbol})` })),
                    ]}
                    error={errors.bot_config_id}
                  />
                  <p className="text-sm text-dark-500 dark:text-dark-400 mt-1">
                    Choose a saved bot configuration to inherit strategy parameters
                  </p>
                </div>

                <div className="grid gap-4 sm:grid-cols-3">
                  <div>
                    <Label htmlFor="symbol">Symbol *</Label>
                    <Select
                      id="symbol"
                      value={form.symbol}
                      onChange={(e) => handleChange('symbol', e.target.value.toUpperCase())}
                      options={symbols.map(s => ({ value: s, label: s }))}
                      error={errors.symbol}
                    />
                  </div>
                  <div>
                    <Label htmlFor="timeframe">Timeframe *</Label>
                    <Select
                      id="timeframe"
                      value={form.timeframe}
                      onChange={(e) => handleChange('timeframe', e.target.value as any)}
                      options={TIMEFRAMES}
                      error={errors.timeframe}
                    />
                  </div>
                </div>

                <div className="grid gap-4 sm:grid-cols-2">
                  <div>
                    <Label htmlFor="start_date">Start Date *</Label>
                    <Input
                      id="start_date"
                      type="date"
                      value={form.start_date}
                      onChange={(e) => handleChange('start_date', e.target.value)}
                      error={errors.start_date}
                    />
                  </div>
                  <div>
                    <Label htmlFor="end_date">End Date *</Label>
                    <Input
                      id="end_date"
                      type="date"
                      value={form.end_date}
                      onChange={(e) => handleChange('end_date', e.target.value)}
                      error={errors.end_date}
                    />
                  </div>
                </div>
                {availability?.start && availability?.end && (
                  <p className="text-xs text-dark-500 dark:text-dark-400">
                    Available historical data: {availability.start.slice(0, 10)} → {availability.end.slice(0, 10)}
                  </p>
                )}

                <div className="grid gap-4 sm:grid-cols-3">
                  <div>
                    <Label htmlFor="trade_usd">Trade Size (USD) *</Label>
                    <Input
                      id="trade_usd"
                      type="number"
                      step="1"
                      min="10"
                      value={form.trade_usd}
                      onChange={(e) => handleChange('trade_usd', parseFloat(e.target.value) || 0)}
                      error={errors.trade_usd}
                    />
                  </div>
                  <div>
                    <Label htmlFor="leverage">Leverage *</Label>
                    <Input
                      id="leverage"
                      type="number"
                      step="1"
                      min="1"
                      max="50"
                      value={form.leverage}
                      onChange={(e) => handleChange('leverage', parseInt(e.target.value) || 0)}
                      error={errors.leverage}
                    />
                  </div>
                  <div>
                    <Label htmlFor="max_open_trades">Max Open Trades *</Label>
                    <Input
                      id="max_open_trades"
                      type="number"
                      step="1"
                      min="1"
                      max="10"
                      value={form.max_open_trades}
                      onChange={(e) => handleChange('max_open_trades', parseInt(e.target.value) || 0)}
                      error={errors.max_open_trades}
                    />
                  </div>
                </div>
              </CardContent>
            </Card>
          </TabsContent>
        </form>
        <div className="flex justify-end gap-4 pt-4">
          <Button variant="ghost" onClick={() => navigate('/backtest')}>
            Cancel
          </Button>
          <Button type="submit" form="backtest-form" loading={submitting}>
            Create Backtest
          </Button>
        </div>
      </Tabs>
    </div>
  );
}