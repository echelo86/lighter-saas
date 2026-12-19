/** API service with axios instance */

import axios, { AxiosError, AxiosInstance, InternalAxiosRequestConfig } from 'axios';
import { parseError } from '../utils';

const API_BASE_URL = (import.meta as any).env?.VITE_API_URL || '/api/v1';

class ApiService {
  private client: AxiosInstance;
  private refreshTokenPromise: Promise<string> | null = null;

  constructor() {
    this.client = axios.create({
      baseURL: API_BASE_URL,
      headers: {
        'Content-Type': 'application/json',
      },
      withCredentials: true, // For refresh token cookie
    });

    // Request interceptor - add auth token
    this.client.interceptors.request.use(
      (config: InternalAxiosRequestConfig) => {
        const token = localStorage.getItem('access_token');
        if (token && config.headers) {
          config.headers.Authorization = `Bearer ${token}`;
        }
        return config;
      },
      (error) => Promise.reject(error)
    );

    // Response interceptor - handle token refresh
    this.client.interceptors.response.use(
      (response) => response,
      async (error: AxiosError) => {
        const originalRequest = error.config as InternalAxiosRequestConfig & { _retry?: boolean };

        if (error.response?.status === 401 && !originalRequest._retry) {
          originalRequest._retry = true;

          try {
            const newToken = await this.refreshAccessToken();
            if (newToken && originalRequest.headers) {
              originalRequest.headers.Authorization = `Bearer ${newToken}`;
              return this.client(originalRequest);
            }
          } catch (refreshError) {
            // Refresh failed, redirect to login
            this.logout();
            window.location.href = '/login';
            return Promise.reject(refreshError);
          }
        }

        return Promise.reject(error);
      }
    );
  }

  private async refreshAccessToken(): Promise<string | null> {
    if (this.refreshTokenPromise) {
      return this.refreshTokenPromise;
    }

    this.refreshTokenPromise = (async () => {
      try {
        const response = await axios.post(
          `${API_BASE_URL}/auth/refresh`,
          {},
          { withCredentials: true }
        );
        const { access_token } = response.data;
        localStorage.setItem('access_token', access_token);
        return access_token;
      } catch {
        return null;
      } finally {
        this.refreshTokenPromise = null;
      }
    })();

    return this.refreshTokenPromise;
  }

  setToken(token: string | null) {
    if (token) {
      localStorage.setItem('access_token', token);
    } else {
      localStorage.removeItem('access_token');
    }
  }

  logout() {
    localStorage.removeItem('access_token');
    // Cookie will be cleared by backend
  }

  // Auth
  async login(email: string, password: string) {
    const formData = new FormData();
    formData.append('username', email);
    formData.append('password', password);
    const response = await this.client.post('/auth/login', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
    return response.data;
  }

  async register(email: string, password: string, full_name?: string) {
    const response = await this.client.post('/auth/register', { email, password, full_name });
    return response.data;
  }

  async refreshToken(refresh_token: string) {
    const response = await this.client.post('/auth/refresh', { refresh_token });
    return response.data;
  }

  async changePassword(current_password: string, new_password: string) {
    const response = await this.client.post('/auth/change-password', { current_password, new_password });
    return response.data;
  }

  async getMe() {
    const response = await this.client.get('/auth/me');
    return response.data;
  }

  // Users
  async getUsers(params?: { page?: number; page_size?: number; role?: string; is_active?: boolean }) {
    const response = await this.client.get('/users', { params });
    return response.data;
  }

  async getUser(userId: number) {
    const response = await this.client.get(`/users/${userId}`);
    return response.data;
  }

  async updateUser(userId: number, data: any) {
    const response = await this.client.put(`/users/${userId}`, data);
    return response.data;
  }

  async deleteUser(userId: number) {
    const response = await this.client.delete(`/users/${userId}`);
    return response.data;
  }

  async updateMyProfile(data: any) {
    const response = await this.client.put('/users/me', data);
    return response.data;
  }

  async updateLighterCredentials(data: { api_key_index?: number; api_private_key?: string; account_index?: number }) {
    const response = await this.client.put('/users/me/lighter-credentials', data);
    return response.data;
  }

  // Bot Configs
  async getBotConfigs(params?: { active_only?: boolean; page?: number; page_size?: number }) {
    const response = await this.client.get('/bot-configs', { params });
    return response.data;
  }

  async getBotConfig(configId: number) {
    const response = await this.client.get(`/bot-configs/${configId}`);
    return response.data;
  }

  async getBotConfigSummary(configId: number) {
    const response = await this.client.get(`/bot-configs/${configId}/summary`);
    return response.data;
  }

  async getDefaultBotConfig() {
    const response = await this.client.get('/bot-configs/default');
    return response.data;
  }

  async createBotConfig(data: any) {
    const response = await this.client.post('/bot-configs', data);
    return response.data;
  }

  async updateBotConfig(configId: number, data: any) {
    const response = await this.client.put(`/bot-configs/${configId}`, data);
    return response.data;
  }

  async deleteBotConfig(configId: number) {
    const response = await this.client.delete(`/bot-configs/${configId}`);
    return response.data;
  }

  async cloneBotConfig(configId: number, name: string) {
    const response = await this.client.post(`/bot-configs/${configId}/clone`, { name });
    return response.data;
  }

  async activateBotConfig(configId: number) {
    const response = await this.client.post(`/bot-configs/${configId}/activate`);
    return response.data;
  }

  async deactivateBotConfig(configId: number) {
    const response = await this.client.post(`/bot-configs/${configId}/deactivate`);
    return response.data;
  }

  // Positions
  async getPositions(params?: {
    status?: string[];
    symbol?: string;
    bot_config_id?: number;
    page?: number;
    page_size?: number;
  }) {
    const response = await this.client.get('/positions', { params });
    return response.data;
  }

  async getOpenPositions(bot_config_id?: number) {
    const response = await this.client.get('/positions/open', { params: { bot_config_id } });
    return response.data;
  }

  async getPositionStats(params?: { bot_config_id?: number; symbol?: string }) {
    const response = await this.client.get('/positions/stats', { params });
    return response.data;
  }

  async getEquityCurve(bot_config_id?: number) {
    const response = await this.client.get('/positions/equity-curve', { params: { bot_config_id } });
    return response.data;
  }

  async getPosition(positionId: number) {
    const response = await this.client.get(`/positions/${positionId}`);
    return response.data;
  }

  async getPositionByUuid(uuid: string) {
    const response = await this.client.get(`/positions/uuid/${uuid}`);
    return response.data;
  }

  async updatePosition(positionId: number, data: any) {
    const response = await this.client.put(`/positions/${positionId}`, data);
    return response.data;
  }

  async closePosition(positionId: number, data: { reason: string; quantity?: number }) {
    const response = await this.client.post(`/positions/${positionId}/close`, data);
    return response.data;
  }

  // Trades
  async getTrades(params?: {
    status?: string[];
    symbol?: string;
    trade_type?: string;
    position_id?: number;
    bot_config_id?: number;
    page?: number;
    page_size?: number;
  }) {
    const response = await this.client.get('/trades', { params });
    return response.data;
  }

  async getTradeStats(position_id?: number) {
    const response = await this.client.get('/trades/stats', { params: { position_id } });
    return response.data;
  }

  async getTrade(tradeId: number) {
    const response = await this.client.get(`/trades/${tradeId}`);
    return response.data;
  }

  // Market Data
  async getMarkets(params?: { active_only?: boolean; page?: number; page_size?: number }) {
    const response = await this.client.get('/market-data', { params });
    return response.data;
  }

  async getSymbolInfo(symbol: string) {
    const response = await this.client.get(`/market-data/symbol/${symbol}`);
    return response.data;
  }

  async getCandles(symbol: string, params?: {
    timeframe?: string;
    start_time?: string;
    end_time?: string;
    limit?: number;
    offset?: number;
  }) {
    const response = await this.client.get(`/market-data/symbol/${symbol}/candles`, { params });
    return response.data;
  }

  async getLatestCandle(symbol: string, timeframe: string = '5m') {
    const response = await this.client.get(`/market-data/symbol/${symbol}/latest-candle`, { params: { timeframe } });
    return response.data;
  }

  // Backtest
  async getBacktestAvailability() {
    const response = await this.client.get('/backtest/data/availability');
    return response.data;
  }

  async getBacktests(params?: {
    status?: string[];
    symbol?: string;
    page?: number;
    page_size?: number;
  }) {
    const response = await this.client.get('/backtest', { params });
    return response.data;
  }

  async getBacktest(backtestId: number) {
    const response = await this.client.get(`/backtest/${backtestId}`);
    return response.data;
  }

  async getBacktestResults(backtestId: number) {
    const response = await this.client.get(`/backtest/${backtestId}/results`);
    return response.data;
  }

  async getBacktestTrades(backtestId: number, params?: { page?: number; page_size?: number }) {
    const response = await this.client.get(`/backtest/${backtestId}/trades`, { params });
    return response.data;
  }

  async createBacktest(data: any) {
    const response = await this.client.post('/backtest', data);
    return response.data;
  }

  async runBacktest(backtestId: number) {
    const response = await this.client.post(`/backtest/${backtestId}/run`);
    return response.data;
  }

  async cancelBacktest(backtestId: number) {
    const response = await this.client.post(`/backtest/${backtestId}/cancel`);
    return response.data;
  }

  async deleteBacktest(backtestId: number) {
    const response = await this.client.delete(`/backtest/${backtestId}`);
    return response.data;
  }

  async compareBacktests(backtestIds: number[]) {
    const response = await this.client.post('/backtest/compare', { backtest_ids: backtestIds });
    return response.data;
  }

  // WebSocket
  async getWsStats() {
    const response = await this.client.get('/ws/stats');
    return response.data;
  }

  // Notification Preferences
  async getNotificationPreferences() {
    const response = await this.client.get('/users/me/notifications');
    return response.data;
  }

  async updateNotificationPreferences(data: any) {
    const response = await this.client.put('/users/me/notifications', data);
    return response.data;
  }

  // API Keys
  async getApiKeys() {
    const response = await this.client.get('/users/me/api-keys');
    return response.data;
  }

  async createApiKey(data: { name: string }) {
    const response = await this.client.post('/users/me/api-keys', data);
    return response.data;
  }

  async deleteApiKey(keyId: number) {
    const response = await this.client.delete(`/users/me/api-keys/${keyId}`);
    return response.data;
  }

  // Account
  async deleteAccount() {
    const response = await this.client.delete('/users/me');
    return response.data;
  }

  async logoutAllDevices() {
    const response = await this.client.post('/auth/logout-all');
    return response.data;
  }
}

export const api = new ApiService();

// Error handling helper
export function handleApiError(error: unknown): string {
  if (axios.isAxiosError(error)) {
    if (error.response?.data?.detail) {
      return parseError(error.response.data);
    }
    if (error.message === 'Network Error') {
      return 'Network error. Please check your connection.';
    }
    return error.message;
  }
  return parseError(error);
}