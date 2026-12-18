/** Settings page */

import { useState, useEffect } from 'react';
import { User, Bell, Shield, Key, Server, Trash2, LogOut, Save, Loader2, Eye, EyeOff, CheckCircle, AlertCircle } from 'lucide-react';
import { api, handleApiError } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import { Button } from '../../components/ui/Button';
import { Input } from '../../components/ui/Input';
import { Label } from '../../components/ui/Label';
import { Card, CardHeader, CardTitle, CardContent, CardDescription } from '../../components/ui/Card';
import { Tabs, TabsList, TabsTrigger, TabsContent } from '../../components/ui/Tabs';
import { Switch } from '../../components/ui/Switch';
import { Badge } from '../../components/ui/Badge';
import { Modal, ConfirmDialog } from '../../components/ui/Modal';
import { formatRelativeTime } from '../../utils';
import { NotificationPreferences, ApiKey } from '../../types';
import toast from 'react-hot-toast';

interface ProfileForm {
  username: string;
  email: string;
  full_name: string;
}

interface PasswordForm {
  current_password: string;
  new_password: string;
  confirm_password: string;
}

export function SettingsPage() {
  const { user, updateProfile } = useAuth();
  const [activeTab, setActiveTab] = useState<string>('profile');
  const [saving, setSaving] = useState<string | null>(null);

  // Profile
  const [profileForm, setProfileForm] = useState<ProfileForm>({
    username: '',
    email: '',
    full_name: '',
  });

  // Password
  const [passwordForm, setPasswordForm] = useState<PasswordForm>({
    current_password: '',
    new_password: '',
    confirm_password: '',
  });
  const [showCurrentPassword, setShowCurrentPassword] = useState(false);
  const [showNewPassword, setShowNewPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);
  const [passwordStrength, setPasswordStrength] = useState(0);

  // Notifications
  const [notifications, setNotifications] = useState<NotificationPreferences>({
    email_on_trade_open: false,
    email_on_trade_close: false,
    email_on_bot_error: true,
    email_on_backtest_complete: true,
    email_daily_summary: false,
    push_on_trade_open: false,
    push_on_trade_close: false,
    push_on_bot_error: true,
  });

  // API Keys
  const [apiKeys, setApiKeys] = useState<ApiKey[]>([]);
  const [showCreateApiKey, setShowCreateApiKey] = useState(false);
  const [newApiKeyName, setNewApiKeyName] = useState('');
  const [createdApiKey, setCreatedApiKey] = useState<string | null>(null);
  const [deleteApiKeyId, setDeleteApiKeyId] = useState<number | null>(null);

  // Danger zone
  const [deleteAccountConfirm, setDeleteAccountConfirm] = useState(false);
  const [deleteAccountPassword, setDeleteAccountPassword] = useState('');

  useEffect(() => {
    if (user) {
      setProfileForm({
        username: user.username,
        email: user.email,
        full_name: user.full_name || '',
      });
    }
    loadNotifications();
    loadApiKeys();
  }, [user]);

  const loadNotifications = async () => {
    try {
      const res = await api.getNotificationPreferences();
      const data = res.data || res;
      if (data) setNotifications(data);
    } catch (error) {
      // Ignore if not implemented yet
    }
  };

  const loadApiKeys = async () => {
    try {
      const res = await api.getApiKeys();
      const data = res.data || res;
      setApiKeys(data || []);
    } catch (error) {
      // Ignore if not implemented yet
    }
  };

  const handleProfileSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving('profile');
    try {
      await updateProfile(profileForm);
    } catch (error) {
      toast.error(handleApiError(error));
    } finally {
      setSaving(null);
    }
  };

  const handlePasswordChange = async (e: React.FormEvent) => {
    e.preventDefault();
    if (passwordForm.new_password !== passwordForm.confirm_password) {
      toast.error('Passwords do not match');
      return;
    }
    if (passwordForm.new_password.length < 8) {
      toast.error('Password must be at least 8 characters');
      return;
    }
    setSaving('password');
    try {
      await api.changePassword(passwordForm.current_password, passwordForm.new_password);
      toast.success('Password changed successfully');
      setPasswordForm({ current_password: '', new_password: '', confirm_password: '' });
      setPasswordStrength(0);
    } catch (error) {
      toast.error(handleApiError(error));
    } finally {
      setSaving(null);
    }
  };

  const handleNotificationChange = async (key: keyof NotificationPreferences, value: boolean) => {
    const updated = { ...notifications, [key]: value };
    setNotifications(updated);
    try {
      await api.updateNotificationPreferences(updated);
    } catch (error) {
      toast.error(handleApiError(error));
      setNotifications(notifications); // Revert on error
    }
  };

  const handleCreateApiKey = async () => {
    if (!newApiKeyName.trim()) {
      toast.error('Enter a name for the API key');
      return;
    }
    setSaving('apikey');
    try {
      const res = await api.createApiKey({ name: newApiKeyName });
      const data = res.data || res;
      setCreatedApiKey(data.key);
      setApiKeys(prev => [...prev, { id: data.id, name: data.name, key_prefix: data.key_prefix, created_at: data.created_at, last_used_at: data.last_used_at ?? null, is_active: true }]);
      setNewApiKeyName('');
      setShowCreateApiKey(false);
      toast.success('API key created');
    } catch (error) {
      toast.error(handleApiError(error));
    } finally {
      setSaving(null);
    }
  };

  const handleDeleteApiKey = async () => {
    if (!deleteApiKeyId) return;
    setSaving('apikey');
    try {
      await api.deleteApiKey(deleteApiKeyId);
      setApiKeys(prev => prev.filter(k => k.id !== deleteApiKeyId));
      setDeleteApiKeyId(null);
      toast.success('API key deleted');
    } catch (error) {
      toast.error(handleApiError(error));
    } finally {
      setSaving(null);
    }
  };

  const handleDeleteAccount = async () => {
    if (deleteAccountPassword !== user?.username) {
      toast.error('Enter your username to confirm');
      return;
    }
    setSaving('delete');
    try {
      await api.deleteAccount();
      toast.success('Account deleted');
      // AuthContext will handle logout
    } catch (error) {
      toast.error(handleApiError(error));
    } finally {
      setSaving(null);
    }
  };

  const checkPasswordStrength = (password: string) => {
    let strength = 0;
    if (password.length >= 8) strength++;
    if (/[A-Z]/.test(password)) strength++;
    if (/[a-z]/.test(password)) strength++;
    if (/[0-9]/.test(password)) strength++;
    if (/[^A-Za-z0-9]/.test(password)) strength++;
    setPasswordStrength(strength);
  };

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold text-dark-900 dark:text-white">Settings</h1>
        <p className="text-dark-500 dark:text-dark-400 mt-1">Manage your account, security, and preferences</p>
      </div>

      {/* Tabs */}
      <Tabs value={activeTab} onValueChange={setActiveTab} className="space-y-6">
        <TabsList className="grid w-full grid-cols-5">
          <TabsTrigger value="profile"><User className="h-4 w-4 mr-2" /> Profile</TabsTrigger>
          <TabsTrigger value="security"><Shield className="h-4 w-4 mr-2" /> Security</TabsTrigger>
          <TabsTrigger value="notifications"><Bell className="h-4 w-4 mr-2" /> Notifications</TabsTrigger>
          <TabsTrigger value="api"><Key className="h-4 w-4 mr-2" /> API Keys</TabsTrigger>
          <TabsTrigger value="danger"><Trash2 className="h-4 w-4 mr-2" /> Danger Zone</TabsTrigger>
        </TabsList>

        {/* Profile Tab */}
        <TabsContent value="profile" className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle>Profile Information</CardTitle>
              <CardDescription>Update your personal information</CardDescription>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleProfileSave} className="space-y-4">
                <div className="grid gap-4 sm:grid-cols-2">
                  <div>
                    <Label htmlFor="username">Username *</Label>
                    <Input
                      id="username"
                      value={profileForm.username}
                      onChange={(e) => setProfileForm(prev => ({ ...prev, username: e.target.value }))}
                      disabled // Username typically not changeable
                    />
                    <p className="text-sm text-dark-500 dark:text-dark-400 mt-1">Username cannot be changed</p>
                  </div>
                  <div>
                    <Label htmlFor="email">Email *</Label>
                    <Input
                      id="email"
                      type="email"
                      value={profileForm.email}
                      onChange={(e) => setProfileForm(prev => ({ ...prev, email: e.target.value }))}
                    />
                  </div>
                </div>
                <div>
                  <Label htmlFor="full_name">Full Name</Label>
                  <Input
                    id="full_name"
                    value={profileForm.full_name}
                    onChange={(e) => setProfileForm(prev => ({ ...prev, full_name: e.target.value }))}
                    placeholder="John Doe"
                  />
                </div>
                <div className="flex justify-end pt-4 border-t border-dark-200 dark:border-dark-800">
                  <Button type="submit" disabled={saving === 'profile'}>
                    {saving === 'profile' ? (
                      <>
                        <Loader2 className="h-4 w-4 animate-spin mr-2" />
                        Saving...
                      </>
                    ) : (
                      <>
                        <Save className="h-4 w-4 mr-2" />
                        Save Changes
                      </>
                    )}
                  </Button>
                </div>
              </form>
            </CardContent>
          </Card>

          {/* Account Info */}
          <Card>
            <CardHeader>
              <CardTitle>Account Information</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="grid gap-4 sm:grid-cols-2">
                <AccountInfoItem label="User ID" value={user?.id.toString() || '-'} />
                <AccountInfoItem label="Role" value={<Badge variant="default">{user?.role || 'user'}</Badge>} />
                <AccountInfoItem label="Email Verified" value={user?.is_verified ? (
                  <span className="flex items-center gap-1 text-green-600 dark:text-green-400">
                    <CheckCircle className="h-4 w-4" /> Yes
                  </span>
                ) : (
                  <span className="flex items-center gap-1 text-amber-600 dark:text-amber-400">
                    <AlertCircle className="h-4 w-4" /> No
                  </span>
                )} />
                <AccountInfoItem label="Member Since" value={user?.created_at ? formatRelativeTime(user.created_at) : '-'} />
                <AccountInfoItem label="Last Login" value={user?.last_login_at ? formatRelativeTime(user.last_login_at) : '-'} />
                <AccountInfoItem label="Active Bots" value={user?.active_bots_count?.toString() || '0'} />
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        {/* Security Tab */}
        <TabsContent value="security" className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle>Change Password</CardTitle>
              <CardDescription>Update your account password</CardDescription>
            </CardHeader>
            <CardContent>
              <form onSubmit={handlePasswordChange} className="space-y-4">
                <div>
                  <Label htmlFor="current_password">Current Password *</Label>
                  <div className="relative">
                    <Input
                      id="current_password"
                      type={showCurrentPassword ? 'text' : 'password'}
                      value={passwordForm.current_password}
                      onChange={(e) => setPasswordForm(prev => ({ ...prev, current_password: e.target.value }))}
                      className="pr-12"
                    />
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      className="absolute right-2 top-1/2 -translate-y-1/2"
                      onClick={() => setShowCurrentPassword(!showCurrentPassword)}
                    >
                      {showCurrentPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                    </Button>
                  </div>
                </div>
                <div>
                  <Label htmlFor="new_password">New Password *</Label>
                  <div className="relative">
                    <Input
                      id="new_password"
                      type={showNewPassword ? 'text' : 'password'}
                      value={passwordForm.new_password}
                      onChange={(e) => {
                        setPasswordForm(prev => ({ ...prev, new_password: e.target.value }));
                        checkPasswordStrength(e.target.value);
                      }}
                      className="pr-12"
                    />
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      className="absolute right-2 top-1/2 -translate-y-1/2"
                      onClick={() => setShowNewPassword(!showNewPassword)}
                    >
                      {showNewPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                    </Button>
                  </div>
                  {passwordForm.new_password && (
                    <PasswordStrengthMeter strength={passwordStrength} />
                  )}
                </div>
                <div>
                  <Label htmlFor="confirm_password">Confirm New Password *</Label>
                  <div className="relative">
                    <Input
                      id="confirm_password"
                      type={showConfirmPassword ? 'text' : 'password'}
                      value={passwordForm.confirm_password}
                      onChange={(e) => setPasswordForm(prev => ({ ...prev, confirm_password: e.target.value }))}
                      className="pr-12"
                    />
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      className="absolute right-2 top-1/2 -translate-y-1/2"
                      onClick={() => setShowConfirmPassword(!showConfirmPassword)}
                    >
                      {showConfirmPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                    </Button>
                  </div>
                  {passwordForm.confirm_password && passwordForm.new_password !== passwordForm.confirm_password && (
                    <p className="text-sm text-red-500 mt-1">Passwords do not match</p>
                  )}
                </div>
                <div className="flex justify-end pt-4 border-t border-dark-200 dark:border-dark-800">
                  <Button type="submit" disabled={saving === 'password'}>
                    {saving === 'password' ? (
                      <>
                        <Loader2 className="h-4 w-4 animate-spin mr-2" />
                        Changing...
                      </>
                    ) : (
                      <>
                        <Key className="h-4 w-4 mr-2" />
                        Change Password
                      </>
                    )}
                  </Button>
                </div>
              </form>
            </CardContent>
          </Card>

          {/* Sessions */}
          <Card>
            <CardHeader>
              <CardTitle>Active Sessions</CardTitle>
              <CardDescription>Manage your active login sessions</CardDescription>
            </CardHeader>
            <CardContent>
              <div className="text-center py-8">
                <Server className="h-12 w-12 text-dark-300 dark:text-dark-600 mx-auto mb-4" />
                <p className="text-dark-500 dark:text-dark-400">Session management coming soon</p>
                <Button variant="outline" className="mt-4" onClick={() => api.logoutAllDevices()}>
                  <LogOut className="h-4 w-4 mr-2" />
                  Logout All Devices
                </Button>
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        {/* Notifications Tab */}
        <TabsContent value="notifications" className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle>Email Notifications</CardTitle>
              <CardDescription>Configure when you receive email notifications</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <NotificationToggle
                label="Trade Opened"
                description="Receive email when a new position is opened"
                checked={notifications.email_on_trade_open}
                onChange={(v) => handleNotificationChange('email_on_trade_open', v)}
              />
              <NotificationToggle
                label="Trade Closed"
                description="Receive email when a position is closed"
                checked={notifications.email_on_trade_close}
                onChange={(v) => handleNotificationChange('email_on_trade_close', v)}
              />
              <NotificationToggle
                label="Bot Errors"
                description="Receive email when a bot encounters an error"
                checked={notifications.email_on_bot_error}
                onChange={(v) => handleNotificationChange('email_on_bot_error', v)}
              />
              <NotificationToggle
                label="Backtest Complete"
                description="Receive email when a backtest finishes"
                checked={notifications.email_on_backtest_complete}
                onChange={(v) => handleNotificationChange('email_on_backtest_complete', v)}
              />
              <NotificationToggle
                label="Daily Summary"
                description="Receive daily summary of trading activity"
                checked={notifications.email_daily_summary}
                onChange={(v) => handleNotificationChange('email_daily_summary', v)}
              />
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Push Notifications</CardTitle>
              <CardDescription>Configure browser push notifications (requires permission)</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <NotificationToggle
                label="Trade Opened"
                description="Push notification when a new position is opened"
                checked={notifications.push_on_trade_open}
                onChange={(v) => handleNotificationChange('push_on_trade_open', v)}
              />
              <NotificationToggle
                label="Trade Closed"
                description="Push notification when a position is closed"
                checked={notifications.push_on_trade_close}
                onChange={(v) => handleNotificationChange('push_on_trade_close', v)}
              />
              <NotificationToggle
                label="Bot Errors"
                description="Push notification when a bot encounters an error"
                checked={notifications.push_on_bot_error}
                onChange={(v) => handleNotificationChange('push_on_bot_error', v)}
              />
            </CardContent>
          </Card>
        </TabsContent>

        {/* API Keys Tab */}
        <TabsContent value="api" className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center justify-between">
                API Keys
                <Button onClick={() => setShowCreateApiKey(true)} leftIcon={<Key className="h-4 w-4" />} size="sm">
                  Create API Key
                </Button>
              </CardTitle>
              <CardDescription>Manage API keys for programmatic access</CardDescription>
            </CardHeader>
            <CardContent>
              {apiKeys.length === 0 ? (
                <div className="text-center py-12">
                  <Key className="h-12 w-12 text-dark-300 dark:text-dark-600 mx-auto mb-4" />
                  <p className="text-dark-500 dark:text-dark-400 mb-4">No API keys created yet</p>
                  <Button onClick={() => setShowCreateApiKey(true)} leftIcon={<Key className="h-4 w-4" />}>
                    Create Your First API Key
                  </Button>
                </div>
              ) : (
                <div className="space-y-4">
                  {apiKeys.map((key) => (
                    <div key={key.id} className="flex items-center justify-between p-4 bg-dark-50 dark:bg-dark-800/50 rounded-lg">
                      <div className="flex items-center gap-4">
                        <div className="p-3 bg-primary-100 dark:bg-primary-900/30 rounded-xl text-primary-600 dark:text-primary-400">
                          <Key className="h-5 w-5" />
                        </div>
                        <div>
                          <p className="font-medium text-dark-900 dark:text-white">{key.name}</p>
                          <p className="text-sm text-dark-500 dark:text-dark-400">
                            Created {formatRelativeTime(key.created_at)}
                            {key.last_used_at && ` • Last used ${formatRelativeTime(key.last_used_at)}`}
                          </p>
                        </div>
                      </div>
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => setDeleteApiKeyId(key.id)}
                        leftIcon={<Trash2 className="h-4 w-4 text-red-500" />}
                      />
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>

          {/* API Key Info */}
          <Card>
            <CardHeader>
              <CardTitle>API Key Usage</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3 text-sm text-dark-600 dark:text-dark-300">
              <p>• API keys provide programmatic access to your account</p>
              <p>• Keys can be used with the REST API and WebSocket</p>
              <p>• Store keys securely - they won't be shown again after creation</p>
              <p>• Rotate keys regularly for security</p>
              <p>• Each key inherits your account permissions</p>
            </CardContent>
          </Card>
        </TabsContent>

        {/* Danger Zone Tab */}
        <TabsContent value="danger" className="space-y-6">
          <Card className="border-red-200 dark:border-red-900/30">
            <CardHeader>
              <CardTitle className="text-red-600 dark:text-red-400 flex items-center gap-2">
                <Trash2 className="h-5 w-5" /> Danger Zone
              </CardTitle>
              <CardDescription>Irreversible actions - proceed with caution</CardDescription>
            </CardHeader>
            <CardContent className="space-y-6">
              <div className="p-4 bg-red-50 dark:bg-red-900/20 rounded-lg border border-red-200 dark:border-red-900/30">
                <h4 className="font-medium text-red-800 dark:text-red-200 mb-2">Delete Account</h4>
                <p className="text-sm text-red-700 dark:text-red-300 mb-4">
                  Permanently delete your account and all associated data including bots, positions, trades, and backtests. This action cannot be undone.
                </p>
                <div className="space-y-3">
                  <div>
                    <Label htmlFor="delete_confirm_username">Type your username to confirm</Label>
                    <Input
                      id="delete_confirm_username"
                      value={deleteAccountPassword}
                      onChange={(e) => setDeleteAccountPassword(e.target.value)}
                      placeholder="Your username"
                    />
                  </div>
                  <Button
                    variant="danger"
                    onClick={() => setDeleteAccountConfirm(true)}
                    disabled={saving === 'delete' || deleteAccountPassword !== user?.username}
                    leftIcon={<Trash2 className="h-4 w-4" />}
                  >
                    {saving === 'delete' ? (
                      <>
                        <Loader2 className="h-4 w-4 animate-spin mr-2" />
                        Deleting...
                      </>
                    ) : (
                      'Delete Account Permanently'
                    )}
                  </Button>
                </div>
              </div>
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>

      {/* Modals */}
      <Modal
        isOpen={showCreateApiKey}
        onClose={() => setShowCreateApiKey(false)}
        title="Create API Key"
        size="sm"
      >
        <div className="space-y-4">
          <p className="text-dark-600 dark:text-dark-300">
            Enter a name for your new API key. The key will only be shown once after creation.
          </p>
          <Input
            value={newApiKeyName}
            onChange={(e) => setNewApiKeyName(e.target.value)}
            placeholder="e.g., Trading Bot, Mobile App, CI/CD"
            autoFocus
          />
          <div className="flex justify-end gap-2 pt-4">
            <Button variant="outline" onClick={() => setShowCreateApiKey(false)}>Cancel</Button>
            <Button onClick={handleCreateApiKey} disabled={saving === 'apikey' || !newApiKeyName.trim()}>
              {saving === 'apikey' ? 'Creating...' : 'Create Key'}
            </Button>
          </div>
        </div>
      </Modal>

      {createdApiKey && (
        <Modal
          isOpen={true}
          onClose={() => setCreatedApiKey(null)}
          title="API Key Created"
          size="sm"
        >
          <div className="space-y-4">
            <p className="text-dark-600 dark:text-dark-300">
              Copy your new API key now. It won't be shown again.
            </p>
            <div className="relative">
              <Input
                value={createdApiKey}
                readOnly
                className="font-mono bg-dark-100 dark:bg-dark-800"
              />
              <Button
                variant="ghost"
                size="sm"
                className="absolute right-2 top-1/2 -translate-y-1/2"
                onClick={() => {
                  navigator.clipboard.writeText(createdApiKey);
                  toast.success('Copied to clipboard');
                }}
              >
                Copy
              </Button>
            </div>
            <Button onClick={() => setCreatedApiKey(null)} className="w-full">
              I've Copied the Key
            </Button>
          </div>
        </Modal>
      )}

      <ConfirmDialog
        isOpen={!!deleteApiKeyId}
        onClose={() => setDeleteApiKeyId(null)}
        onConfirm={handleDeleteApiKey}
        title="Delete API Key"
        message="Are you sure you want to delete this API key? This action cannot be undone."
        confirmText="Delete"
        variant="danger"
      />

      <ConfirmDialog
        isOpen={deleteAccountConfirm}
        onClose={() => setDeleteAccountConfirm(false)}
        onConfirm={handleDeleteAccount}
        title="Delete Account"
        message="This will permanently delete your account and ALL data. This cannot be undone. Are you absolutely sure?"
        confirmText="Delete My Account"
        variant="danger"
      />
    </div>
  );
}

function AccountInfoItem({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="p-4 bg-dark-50 dark:bg-dark-800/50 rounded-lg">
      <p className="text-xs text-dark-500 dark:text-dark-400 uppercase tracking-wider">{label}</p>
      <p className="text-sm font-medium text-dark-900 dark:text-white mt-1">{value}</p>
    </div>
  );
}

function NotificationToggle({ label, description, checked, onChange }: {
  label: string;
  description: string;
  checked: boolean;
  onChange: (checked: boolean) => void;
}) {
  return (
    <div className="flex items-center justify-between py-3 border-b border-dark-100 dark:border-dark-800 last:border-0">
      <div className="flex-1">
        <p className="font-medium text-dark-900 dark:text-white">{label}</p>
        <p className="text-sm text-dark-500 dark:text-dark-400">{description}</p>
      </div>
      <Switch
        checked={checked}
        onChange={onChange}
      />
    </div>
  );
}

function PasswordStrengthMeter({ strength }: { strength: number }) {
  const colors = ['red', 'red', 'amber', 'yellow', 'green'];
  const labels = ['Very Weak', 'Weak', 'Fair', 'Good', 'Strong'];
  
  return (
    <div className="mt-2 space-y-1">
      <div className="h-2 bg-dark-200 dark:bg-dark-700 rounded-full overflow-hidden">
        <div
          className="h-full transition-all duration-300 rounded-full"
          style={{
            width: `${(strength / 5) * 100}%`,
            backgroundColor: strength > 0 ? colors[strength - 1] : 'transparent',
          }}
        />
      </div>
      <p className="text-xs text-dark-500 dark:text-dark-400">
        Password strength: <span className="font-medium capitalize">{labels[strength - 1] || 'Very Weak'}</span>
      </p>
    </div>
  );
}

