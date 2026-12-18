/** Bot Config Create/Edit page */

import { useState, useEffect } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { ArrowLeft, Save, X, Plus, Minus } from 'lucide-react';
import { api, handleApiError } from '../../services/api';
import { Button } from '../../components/ui/Button';
import { Input } from '../../components/ui/Input';
import { Select } from '../../components/ui/Select';
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from '../../components/ui/Card';
import { Badge } from '../../components/ui/Badge';
import { Modal } from '../../components/ui/Modal';
import toast from 'react-hot-toast';

const botConfigSchema = z.object({
  name: z.string().min(1, 'Name is required').max(100),
  description: z.string().optional(),
  is_live: z.boolean().default(false),
  is_paper: z.boolean().default(true),
  network: z.enum(['mainnet', 'testnet']).default('mainnet'),
  max_open_trades: z.number().min(1).max(50).default(5),
  max_daily_loss_usd: z.number().min(0).default(25),
  cooldown_minutes: z.number().min(0).default(30),
  trade_usd: z.number().min(10).default(150),
  leverage: z.number().min(1).max(20).default(5),
  margin_mode: z.enum(['cross', 'isolated']).default('cross'),
  slippage: z.number().min(0).max(0.5).default(0.01),
  tp_pct: z.number().min(0.001).max(1).default(0.03),
  atr_sl_multiplier: z.number().min(0.5).max(10).default(2.0),
  trailing_enabled: z.boolean().default(true),
  trailing_activation_pct: z.number().min(0.001).max(0.5).default(0.008),
  trailing_distance_pct: z.number().min(0.001).max(0.5).default(0.004),
  trailing_poll_seconds: z.number().min(1).max(300).default(10),
  recovery_sl_pct: z.number().min(0.001).max(0.5).default(0.006),
  partial_tp_enabled: z.boolean().default(false),
  partial_tp_levels: z.array(z.number()).default([]),
  partial_tp_sizes: z.array(z.number()).default([]),
  vol_normalized_trailing: z.boolean().default(false),
  max_correlation_exposure: z.number().min(0).max(1).default(0.5),
  max_sector_exposure: z.number().min(0).max(1).default(0.3),
  scan_interval_minutes: z.number().min(1).max(60).default(5),
  warmup_bars: z.number().min(50).max(500).default(150),
  workers: z.number().min(1).max(32).default(8),
  symbol_qta: z.number().min(1).max(100).default(30),
  min_volume: z.string().optional(),
  watchlist: z.array(z.string()).default([]),
  use_risk_based_sizing: z.boolean().default(true),
  risk_per_trade_pct: z.number().min(0.001).max(0.1).default(0.01),
  is_default: z.boolean().default(false),
});

type BotConfigForm = z.infer<typeof botConfigSchema>;

const DEFAULT_VALUES: BotConfigForm = {
  name: '',
  description: '',
  is_live: false,
  is_paper: true,
  network: 'mainnet',
  max_open_trades: 5,
  max_daily_loss_usd: 25,
  cooldown_minutes: 30,
  trade_usd: 150,
  leverage: 5,
  margin_mode: 'cross',
  slippage: 0.01,
  tp_pct: 0.03,
  atr_sl_multiplier: 2.0,
  trailing_enabled: true,
  trailing_activation_pct: 0.008,
  trailing_distance_pct: 0.004,
  trailing_poll_seconds: 10,
  recovery_sl_pct: 0.006,
  partial_tp_enabled: false,
  partial_tp_levels: [],
  partial_tp_sizes: [],
  vol_normalized_trailing: false,
  max_correlation_exposure: 0.5,
  max_sector_exposure: 0.3,
  scan_interval_minutes: 5,
  warmup_bars: 150,
  workers: 8,
  symbol_qta: 30,
  min_volume: '',
  watchlist: [],
  use_risk_based_sizing: true,
  risk_per_trade_pct: 0.01,
  is_default: false,
};

export function BotConfigCreatePage() {
  const navigate = useNavigate();
  const { id } = useParams<{ id: string }>();
  const isEditing = !!id;
  const configId = id ? parseInt(id) : null;
  const [loading, setLoading] = useState(isEditing);
  const [saving, setSaving] = useState(false);
  const [showWatchlistModal, setShowWatchlistModal] = useState(false);
  const [watchlistInput, setWatchlistInput] = useState('');

  const {
    register,
    handleSubmit,
    watch,
    setValue,
    formState: { errors },
    reset,
  } = useForm<BotConfigForm>({
    resolver: zodResolver(botConfigSchema),
    defaultValues: DEFAULT_VALUES,
  });

  // Load config if editing
  useEffect(() => {
    if (isEditing && configId) {
      loadConfig();
    }
  }, [configId]);

  const loadConfig = async () => {
    try {
      const res = await api.getBotConfig(configId!);
      const config = res.data || res;
      reset({
        ...DEFAULT_VALUES,
        ...config,
        partial_tp_levels: config.partial_tp_levels || [],
        partial_tp_sizes: config.partial_tp_sizes || [],
        watchlist: config.watchlist || [],
      });
    } catch (error) {
      toast.error(handleApiError(error));
      navigate('/bot-configs');
    } finally {
      setLoading(false);
    }
  };

  const onSubmit = async (data: BotConfigForm) => {
    setSaving(true);
    try {
      if (isEditing) {
        await api.updateBotConfig(configId!, data);
        toast.success('Configuration updated');
      } else {
        await api.createBotConfig(data);
        toast.success('Configuration created');
      }
      navigate('/bot-configs');
    } catch (error) {
      toast.error(handleApiError(error));
    } finally {
      setSaving(false);
    }
  };

  const watchedPartialTpEnabled = watch('partial_tp_enabled');
  const watchedPartialTpLevels = watch('partial_tp_levels') || [];
  const watchedPartialTpSizes = watch('partial_tp_sizes') || [];
  const watchedWatchlist = watch('watchlist') || [];

  const addPartialTpLevel = () => {
    setValue('partial_tp_levels', [...watchedPartialTpLevels, 0]);
    setValue('partial_tp_sizes', [...watchedPartialTpSizes, 0]);
  };

  const removePartialTpLevel = (index: number) => {
    setValue('partial_tp_levels', watchedPartialTpLevels.filter((_, i) => i !== index));
    setValue('partial_tp_sizes', watchedPartialTpSizes.filter((_, i) => i !== index));
  };

  const addWatchlistSymbol = () => {
    const symbol = watchlistInput.trim().toUpperCase();
    if (symbol && !watchedWatchlist.includes(symbol)) {
      setValue('watchlist', [...watchedWatchlist, symbol]);
      setWatchlistInput('');
    }
  };

  const removeWatchlistSymbol = (symbol: string) => {
    setValue('watchlist', watchedWatchlist.filter(s => s !== symbol));
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-8 w-8 border-2 border-primary-600 border-t-transparent" />
      </div>
    );
  }

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-4">
          <Button variant="ghost" size="sm" onClick={() => navigate('/bot-configs')}>
            <ArrowLeft className="h-4 w-4" />
          </Button>
          <div>
            <h1 className="text-2xl font-bold text-dark-900 dark:text-white">
              {isEditing ? 'Edit Configuration' : 'Create Configuration'}
            </h1>
            <p className="text-dark-500 dark:text-dark-400">
              {isEditing ? 'Update your bot configuration' : 'Configure a new trading bot'}
            </p>
          </div>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" onClick={() => navigate('/bot-configs')}>
            <X className="h-4 w-4" />
            Cancel
          </Button>
          <Button onClick={handleSubmit(onSubmit)} loading={saving} leftIcon={<Save className="h-4 w-4" />}>
            {isEditing ? 'Save Changes' : 'Create Configuration'}
          </Button>
        </div>
      </div>

      <form onSubmit={handleSubmit(onSubmit)} className="space-y-6" noValidate>
        {/* Basic Info */}
        <Card>
          <CardHeader>
            <CardTitle>Basic Information</CardTitle>
            <CardDescription>General settings for your bot configuration</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <Input label="Name" error={errors.name?.message} {...register('name')} placeholder="My Trading Bot" />
              <Select
                label="Network"
                error={errors.network?.message}
                {...register('network')}
                options={[
                  { value: 'mainnet', label: 'Mainnet' },
                  { value: 'testnet', label: 'Testnet' },
                ]}
              />
            </div>
            <Input
              label="Description"
              {...register('description')}
              placeholder="Optional description"
              className="md:col-span-2"
            />
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div className="flex items-center gap-3">
                <input
                  type="checkbox"
                  id="is_live"
                  {...register('is_live')}
                  className="h-4 w-4 rounded border-dark-300 text-primary-600 focus:ring-primary-500"
                />
                <label htmlFor="is_live" className="text-sm font-medium text-dark-700 dark:text-dark-300 cursor-pointer">
                  Live Trading (real funds)
                </label>
              </div>
              <div className="flex items-center gap-3">
                <input
                  type="checkbox"
                  id="is_paper"
                  {...register('is_paper')}
                  className="h-4 w-4 rounded border-dark-300 text-primary-600 focus:ring-primary-500"
                />
                <label htmlFor="is_paper" className="text-sm font-medium text-dark-700 dark:text-dark-300 cursor-pointer">
                  Paper Trading (simulation)
                </label>
              </div>
              <div className="flex items-center gap-3">
                <input
                  type="checkbox"
                  id="is_default"
                  {...register('is_default')}
                  className="h-4 w-4 rounded border-dark-300 text-primary-600 focus:ring-primary-500"
                />
                <label htmlFor="is_default" className="text-sm font-medium text-dark-700 dark:text-dark-300 cursor-pointer">
                  Set as default
                </label>
              </div>
            </div>
          </CardContent>
        </Card>

        {/* Capital & Risk */}
        <Card>
          <CardHeader>
            <CardTitle>Capital & Risk Management</CardTitle>
            <CardDescription>Configure position sizing and risk limits</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
              <Input
                label="Trade Size (USDT)"
                type="number"
                step="10"
                min="10"
                error={errors.trade_usd?.message}
                {...register('trade_usd', { valueAsNumber: true })}
              />
              <Input
                label="Leverage"
                type="number"
                step="1"
                min="1"
                max="20"
                error={errors.leverage?.message}
                {...register('leverage', { valueAsNumber: true })}
              />
              <Input
                label="Max Open Trades"
                type="number"
                step="1"
                min="1"
                max="50"
                error={errors.max_open_trades?.message}
                {...register('max_open_trades', { valueAsNumber: true })}
              />
              <Input
                label="Max Daily Loss (USDT)"
                type="number"
                step="1"
                min="0"
                error={errors.max_daily_loss_usd?.message}
                {...register('max_daily_loss_usd', { valueAsNumber: true })}
              />
              <Input
                label="Cooldown (minutes)"
                type="number"
                step="1"
                min="0"
                error={errors.cooldown_minutes?.message}
                {...register('cooldown_minutes', { valueAsNumber: true })}
              />
              <Input
                label="Slippage (%)"
                type="number"
                step="0.001"
                min="0"
                max="0.5"
                error={errors.slippage?.message}
                {...register('slippage', { valueAsNumber: true })}
              />
              <Select
                label="Margin Mode"
                error={errors.margin_mode?.message}
                {...register('margin_mode')}
                options={[
                  { value: 'cross', label: 'Cross Margin' },
                  { value: 'isolated', label: 'Isolated Margin' },
                ]}
              />
              <div className="flex items-center gap-3">
                <input
                  type="checkbox"
                  id="use_risk_based_sizing"
                  {...register('use_risk_based_sizing')}
                  className="h-4 w-4 rounded border-dark-300 text-primary-600 focus:ring-primary-500"
                />
                <label htmlFor="use_risk_based_sizing" className="text-sm font-medium text-dark-700 dark:text-dark-300 cursor-pointer">
                  Risk-Based Sizing (P1)
                </label>
              </div>
              <Input
                label="Risk Per Trade (%)"
                type="number"
                step="0.001"
                min="0.001"
                max="0.1"
                error={errors.risk_per_trade_pct?.message}
                {...register('risk_per_trade_pct', { valueAsNumber: true })}
              />
            </div>
          </CardContent>
        </Card>

        {/* Position Management */}
        <Card>
          <CardHeader>
            <CardTitle>Position Management</CardTitle>
            <CardDescription>Take profit, stop loss, and trailing settings</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
              <Input
                label="Take Profit (%)"
                type="number"
                step="0.001"
                min="0.001"
                max="1"
                error={errors.tp_pct?.message}
                {...register('tp_pct', { valueAsNumber: true })}
              />
              <Input
                label="ATR SL Multiplier"
                type="number"
                step="0.1"
                min="0.5"
                max="10"
                error={errors.atr_sl_multiplier?.message}
                {...register('atr_sl_multiplier', { valueAsNumber: true })}
              />
              <Input
                label="Recovery SL (%)"
                type="number"
                step="0.001"
                min="0.001"
                max="0.5"
                error={errors.recovery_sl_pct?.message}
                {...register('recovery_sl_pct', { valueAsNumber: true })}
              />
            </div>

            {/* Trailing Stop */}
            <div className="border-t border-dark-200 dark:border-dark-800 pt-4">
              <h4 className="font-medium text-dark-900 dark:text-white mb-3">Trailing Stop</h4>
              <div className="flex items-center gap-3 mb-4">
                <input
                  type="checkbox"
                  id="trailing_enabled"
                  {...register('trailing_enabled')}
                  className="h-4 w-4 rounded border-dark-300 text-primary-600 focus:ring-primary-500"
                />
                <label htmlFor="trailing_enabled" className="text-sm font-medium text-dark-700 dark:text-dark-300 cursor-pointer">
                  Enable Trailing Stop
                </label>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4" style={{ opacity: watch('trailing_enabled') ? 1 : 0.5 }}>
                <Input
                  label="Activation (%)"
                  type="number"
                  step="0.001"
                  min="0.001"
                  max="0.5"
                  error={errors.trailing_activation_pct?.message}
                  {...register('trailing_activation_pct', { valueAsNumber: true })}
                />
                <Input
                  label="Distance (%)"
                  type="number"
                  step="0.001"
                  min="0.001"
                  max="0.5"
                  error={errors.trailing_distance_pct?.message}
                  {...register('trailing_distance_pct', { valueAsNumber: true })}
                />
                <Input
                  label="Poll Interval (seconds)"
                  type="number"
                  step="1"
                  min="1"
                  max="300"
                  error={errors.trailing_poll_seconds?.message}
                  {...register('trailing_poll_seconds', { valueAsNumber: true })}
                />
              </div>
            </div>

            {/* Partial TP (P3) */}
            <div className="border-t border-dark-200 dark:border-dark-800 pt-4">
              <div className="flex items-center justify-between mb-4">
                <h4 className="font-medium text-dark-900 dark:text-white">Partial Take Profit (P3)</h4>
                <div className="flex items-center gap-3">
                  <input
                    type="checkbox"
                    id="partial_tp_enabled"
                    {...register('partial_tp_enabled')}
                    className="h-4 w-4 rounded border-dark-300 text-primary-600 focus:ring-primary-500"
                  />
                  <label htmlFor="partial_tp_enabled" className="text-sm font-medium text-dark-700 dark:text-dark-300 cursor-pointer">
                    Enable
                  </label>
                </div>
              </div>
              {watchedPartialTpEnabled && (
                <div className="space-y-3">
                  <div className="grid grid-cols-12 gap-3">
                    <div className="col-span-4 md:col-span-2">
                      <label className="label">Level (%)</label>
                    </div>
                    <div className="col-span-4 md:col-span-2">
                      <label className="label">Size (%)</label>
                    </div>
                    <div className="col-span-4 md:col-span-2">
                      <label className="label">Action</label>
                    </div>
                  </div>
                  {watchedPartialTpLevels.map((_, index) => (
                    <div key={index} className="grid grid-cols-12 gap-3 items-end">
                      <div className="col-span-4 md:col-span-2">
                        <Input
                          type="number"
                          step="0.001"
                          min="0.001"
                          max="1"
                          placeholder="0.015"
                          {...register(`partial_tp_levels.${index}`, { valueAsNumber: true })}
                        />
                      </div>
                      <div className="col-span-4 md:col-span-2">
                        <Input
                          type="number"
                          step="0.01"
                          min="0.01"
                          max="1"
                          placeholder="0.3"
                          {...register(`partial_tp_sizes.${index}`, { valueAsNumber: true })}
                        />
                      </div>
                      <div className="col-span-4 md:col-span-2">
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => removePartialTpLevel(index)}
                          className="text-red-500 hover:text-red-700"
                        >
                          <Minus className="h-4 w-4" />
                        </Button>
                      </div>
                    </div>
                  ))}
                  <Button type="button" variant="outline" size="sm" onClick={addPartialTpLevel} leftIcon={<Plus className="h-4 w-4" />}>
                    Add Level
                  </Button>
                </div>
              )}
            </div>
          </CardContent>
        </Card>

        {/* Advanced Features */}
        <Card>
          <CardHeader>
            <CardTitle>Advanced Features</CardTitle>
            <CardDescription>P4-P5 portfolio level features</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="flex items-center gap-3">
                <input
                  type="checkbox"
                  id="vol_normalized_trailing"
                  {...register('vol_normalized_trailing')}
                  className="h-4 w-4 rounded border-dark-300 text-primary-600 focus:ring-primary-500"
                />
                <label htmlFor="vol_normalized_trailing" className="text-sm font-medium text-dark-700 dark:text-dark-300 cursor-pointer">
                  Vol-Normalized Trailing (P4)
                </label>
              </div>
              <div className="flex items-center gap-3">
                <input
                  type="checkbox"
                  id="max_correlation_exposure"
                  {...register('max_correlation_exposure')}
                  className="h-4 w-4 rounded border-dark-300 text-primary-600 focus:ring-primary-500"
                />
                <label htmlFor="max_correlation_exposure" className="text-sm font-medium text-dark-700 dark:text-dark-300 cursor-pointer">
                  Max Correlation Exposure
                </label>
              </div>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <Input
                label="Max Correlation Exposure (%)"
                type="number"
                step="0.01"
                min="0"
                max="1"
                error={errors.max_correlation_exposure?.message}
                {...register('max_correlation_exposure', { valueAsNumber: true })}
              />
              <Input
                label="Max Sector Exposure (%)"
                type="number"
                step="0.01"
                min="0"
                max="1"
                error={errors.max_sector_exposure?.message}
                {...register('max_sector_exposure', { valueAsNumber: true })}
              />
            </div>
          </CardContent>
        </Card>

        {/* Scanner Settings */}
        <Card>
          <CardHeader>
            <CardTitle>Scanner Settings</CardTitle>
            <CardDescription>Configure how the bot scans for opportunities</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
              <Input
                label="Scan Interval (minutes)"
                type="number"
                step="1"
                min="1"
                max="60"
                error={errors.scan_interval_minutes?.message}
                {...register('scan_interval_minutes', { valueAsNumber: true })}
              />
              <Input
                label="Warmup Bars"
                type="number"
                step="1"
                min="50"
                max="500"
                error={errors.warmup_bars?.message}
                {...register('warmup_bars', { valueAsNumber: true })}
              />
              <Input
                label="Workers"
                type="number"
                step="1"
                min="1"
                max="32"
                error={errors.workers?.message}
                {...register('workers', { valueAsNumber: true })}
              />
              <Input
                label="Symbol Count"
                type="number"
                step="1"
                min="1"
                max="100"
                error={errors.symbol_qta?.message}
                {...register('symbol_qta', { valueAsNumber: true })}
              />
            </div>
            <Input
              label="Minimum 24h Volume (optional)"
              type="text"
              placeholder="e.g., 1000000"
              {...register('min_volume')}
            />

            {/* Watchlist */}
            <div className="border-t border-dark-200 dark:border-dark-800 pt-4">
              <div className="flex items-center justify-between mb-4">
                <h4 className="font-medium text-dark-900 dark:text-white">Custom Watchlist (Optional)</h4>
                <Button variant="outline" size="sm" onClick={() => setShowWatchlistModal(true)} leftIcon={<Plus className="h-4 w-4" />}>
                  Add Symbol
                </Button>
              </div>
              {watchedWatchlist.length === 0 ? (
                <p className="text-sm text-dark-500 dark:text-dark-400">No custom watchlist. Bot will scan top symbols by volume.</p>
              ) : (
                <div className="flex flex-wrap gap-2">
                  {watchedWatchlist.map((symbol) => (
                    <Badge key={symbol} variant="gray" className="gap-1" onClick={() => removeWatchlistSymbol(symbol)}>
                      {symbol}
                      <span className="cursor-pointer hover:text-red-500">×</span>
                    </Badge>
                  ))}
                </div>
              )}
            </div>
          </CardContent>
        </Card>
      </form>

      {/* Watchlist Modal */}
      <Modal
        isOpen={showWatchlistModal}
        onClose={() => setShowWatchlistModal(false)}
        title="Add Symbol to Watchlist"
        size="sm"
      >
        <div className="space-y-4">
          <Input
            label="Symbol"
            value={watchlistInput}
            onChange={(e) => setWatchlistInput(e.target.value.toUpperCase())}
            placeholder="e.g., BTC, ETH, SOL"
            autoFocus
          />
          <div className="flex justify-end gap-2 pt-4">
            <Button variant="outline" onClick={() => setShowWatchlistModal(false)}>Cancel</Button>
            <Button onClick={addWatchlistSymbol}>Add</Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}