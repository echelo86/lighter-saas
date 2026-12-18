/** Bot Configs list page */

import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Plus, Search, Play, Pause, Copy, Trash2, Edit } from 'lucide-react';
import { api, handleApiError } from '../../services/api';
import { Button } from '../../components/ui/Button';
import { Input } from '../../components/ui/Input';
import { Select } from '../../components/ui/Select';
import { Card, CardContent } from '../../components/ui/Card';
import { Badge, StatusBadge } from '../../components/ui/Badge';
import { Modal, ConfirmDialog } from '../../components/ui/Modal';
import { formatCurrency, cn } from '../../utils';
import { BotConfigSummary } from '../../types';
import toast from 'react-hot-toast';

export function BotConfigsPage() {
  const navigate = useNavigate();
  const [botConfigs, setBotConfigs] = useState<BotConfigSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState<'all' | 'active' | 'inactive'>('all');
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [deleteConfirm, setDeleteConfirm] = useState<{ id: number; name: string } | null>(null);

  const fetchConfigs = async () => {
    try {
      const res = await api.getBotConfigs({ active_only: statusFilter === 'active', page_size: 100 });
      const configs = res.data || res;
      setBotConfigs(configs.filter((c: BotConfigSummary) => !search || c.name.toLowerCase().includes(search.toLowerCase())));
    } catch (error) {
      toast.error(handleApiError(error));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchConfigs();
  }, [statusFilter]);

  const handleActivate = async (id: number, activate: boolean) => {
    try {
      if (activate) {
        await api.activateBotConfig(id);
      } else {
        await api.deactivateBotConfig(id);
      }
      toast.success(activate ? 'Bot activated' : 'Bot deactivated');
      fetchConfigs();
    } catch (error) {
      toast.error(handleApiError(error));
    }
  };

  const handleDelete = async (id: number) => {
    try {
      await api.deleteBotConfig(id);
      toast.success('Bot configuration deleted');
      fetchConfigs();
      setDeleteConfirm(null);
    } catch (error) {
      toast.error(handleApiError(error));
    }
  };

  const handleClone = async (id: number, name: string) => {
    try {
      await api.cloneBotConfig(id, name);
      toast.success('Bot configuration cloned');
      fetchConfigs();
      setShowCreateModal(false);
    } catch (error) {
      toast.error(handleApiError(error));
    }
  };

  const filteredConfigs = botConfigs.filter(c => 
    !search || c.name.toLowerCase().includes(search.toLowerCase())
  );

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-dark-900 dark:text-white">Bot Configurations</h1>
          <p className="text-dark-500 dark:text-dark-400 mt-1">Manage your trading bot configurations</p>
        </div>
        <Button onClick={() => setShowCreateModal(true)} leftIcon={<Plus className="h-4 w-4" />}>
          New Configuration
        </Button>
      </div>

      {/* Filters */}
      <Card>
        <CardContent className="pt-6">
          <div className="flex flex-col sm:flex-row gap-4">
            <div className="relative flex-1 max-w-md">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-dark-400" />
              <Input
                placeholder="Search configurations..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                className="pl-10"
              />
            </div>
            <Select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value as any)}
              options={[
                { value: 'all', label: 'All' },
                { value: 'active', label: 'Active Only' },
                { value: 'inactive', label: 'Inactive Only' },
              ]}
              className="w-full sm:w-48"
            />
            <Button variant="outline" onClick={fetchConfigs} leftIcon={<RefreshCw className="h-4 w-4" />}>
              Refresh
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* Configurations List */}
      <Card>
        <CardContent className="pt-0">
          {loading ? (
            <div className="py-12 text-center">
              <div className="animate-spin rounded-full h-8 w-8 border-2 border-primary-600 border-t-transparent mx-auto" />
              <p className="mt-4 text-dark-500 dark:text-dark-400">Loading configurations...</p>
            </div>
          ) : filteredConfigs.length === 0 ? (
            <div className="text-center py-12">
              <Bot className="h-12 w-12 text-dark-300 dark:text-dark-600 mx-auto mb-4" />
              <p className="text-dark-500 dark:text-dark-400 mb-4">
                {search ? 'No configurations match your search' : 'No bot configurations yet'}
              </p>
              {!search && (
                <Button onClick={() => setShowCreateModal(true)} leftIcon={<Plus className="h-4 w-4" />}>
                  Create Your First Bot
                </Button>
              )}
            </div>
          ) : (
            <div className="divide-y divide-dark-200 dark:divide-dark-800">
              {filteredConfigs.map((config) => (
                <div key={config.id} className="p-4 hover:bg-dark-50 dark:hover:bg-dark-800/50 transition-colors">
                  <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
                    <div className="flex items-center gap-4 flex-1 min-w-0">
                      <div className={cn(
                        'w-12 h-12 rounded-xl flex items-center justify-center flex-shrink-0',
                        config.is_active ? 'bg-green-100 dark:bg-green-900/30' : 'bg-gray-100 dark:bg-gray-800'
                      )}>
                        <Bot className={cn('h-6 w-6', config.is_active ? 'text-green-600 dark:text-green-400' : 'text-gray-500')} />
                      </div>
                      <div className="min-w-0">
                        <Link to={`/bot-configs/${config.id}`} className="block">
                          <p className="font-semibold text-dark-900 dark:text-white truncate hover:text-primary-600 dark:hover:text-primary-400">
                            {config.name}
                          </p>
                        </Link>
                        <div className="flex flex-wrap items-center gap-3 mt-1 text-sm text-dark-500 dark:text-dark-400">
                          <Badge variant={config.is_live ? 'danger' : 'info'} dot>
                            {config.is_live ? 'Live' : 'Paper'}
                          </Badge>
                          <span>${config.trade_usd} • {config.leverage}x • Max {config.max_open_trades}</span>
                        </div>
                      </div>
                    </div>

                    <div className="flex items-center gap-3 sm:ml-4">
                      <StatusBadge status={config.is_active ? 'running' : 'cancelled'} />
                      
                      {config.total_pnl !== null && (
                        <span className={cn(
                          'font-mono font-medium',
                          config.total_pnl >= 0 ? 'text-green-600 dark:text-green-400' : 'text-red-600 dark:text-red-400'
                        )}>
                          {config.total_pnl >= 0 ? '+' : ''}{formatCurrency(config.total_pnl)}
                        </span>
                      )}

                      <div className="flex items-center gap-1">
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => handleActivate(config.id, !config.is_active)}
                          disabled={loading}
                        >
                          {config.is_active ? (
                            <Pause className="h-4 w-4" />
                          ) : (
                            <Play className="h-4 w-4" />
                          )}
                        </Button>
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => navigate(`/bot-configs/${config.id}`)}
                        >
                          <Edit className="h-4 w-4" />
                        </Button>
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => handleClone(config.id, `${config.name} (Copy)`)}
                        >
                          <Copy className="h-4 w-4" />
                        </Button>
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => setDeleteConfirm({ id: config.id, name: config.name })}
                        >
                          <Trash2 className="h-4 w-4 text-red-500" />
                        </Button>
                      </div>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Create Modal */}
      <Modal
        isOpen={showCreateModal}
        onClose={() => setShowCreateModal(false)}
        title="Create Bot Configuration"
        size="lg"
      >
        <BotConfigCreateForm onSuccess={() => { setShowCreateModal(false); fetchConfigs(); }} />
      </Modal>

      {/* Delete Confirmation */}
      <ConfirmDialog
        isOpen={!!deleteConfirm}
        onClose={() => setDeleteConfirm(null)}
        onConfirm={() => deleteConfirm && handleDelete(deleteConfirm.id)}
        title="Delete Configuration"
        message={`Are you sure you want to delete "${deleteConfirm?.name}"? This action cannot be undone.`}
        confirmText="Delete"
        variant="danger"
      />
    </div>
  );
}

// Import icons
import { RefreshCw, Bot } from 'lucide-react';

// Create form component
function BotConfigCreateForm({ onSuccess }: { onSuccess: () => void }) {
  // This would be a full form - simplified for now
  return (
    <div className="text-center py-8">
      <p className="text-dark-500 dark:text-dark-400">Full form implementation coming soon</p>
      <Button onClick={onSuccess} className="mt-4">Close</Button>
    </div>
  );
}