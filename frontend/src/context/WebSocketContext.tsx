/** WebSocket context for real-time updates */

import { createContext, useContext, useEffect, useRef, useState, useCallback, type ReactNode } from 'react';
import { useAuth } from './AuthContext';
import { WSMessage, WSMessageType, PositionSummary, Trade, BacktestRun, Notification } from '../types';
import toast from 'react-hot-toast';

interface WebSocketContextType {
  isConnected: boolean;
  lastMessage: WSMessage | null;
  subscribe: (channels: string[]) => void;
  unsubscribe: (channels: string[]) => void;
  sendMessage: (type: WSMessageType, payload: any) => void;
  // Event handlers
  onPositionUpdate: (callback: (position: PositionSummary) => void) => () => void;
  onPositionOpened: (callback: (position: PositionSummary) => void) => () => void;
  onPositionClosed: (callback: (position: PositionSummary) => void) => () => void;
  onTradeUpdate: (callback: (trade: Trade) => void) => () => void;
  onBotStatusChange: (callback: (data: { bot_config_id: number; status: string }) => void) => () => void;
  onBacktestProgress: (callback: (data: { backtest_id: number; progress: number }) => void) => () => void;
  onBacktestCompleted: (callback: (backtest: BacktestRun) => void) => () => void;
  onNotification: (callback: (notification: Notification) => void) => () => void;
}

const WebSocketContext = createContext<WebSocketContextType | undefined>(undefined);

const WS_URL = (import.meta as any).env?.VITE_WS_URL || 'ws://localhost:8000/api/v1/ws';

export function WebSocketProvider({ children }: { children: ReactNode }) {
  const { isAuthenticated, user } = useAuth();
  const [isConnected, setIsConnected] = useState(false);
  const [lastMessage, setLastMessage] = useState<WSMessage | null>(null);
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const reconnectAttempts = useRef(0);
  const maxReconnectAttempts = 5;

  // Event callbacks
  const callbacksRef = useRef({
    positionUpdate: new Set<(position: PositionSummary) => void>(),
    positionOpened: new Set<(position: PositionSummary) => void>(),
    positionClosed: new Set<(position: PositionSummary) => void>(),
    tradeUpdate: new Set<(trade: Trade) => void>(),
    botStatusChange: new Set<(data: { bot_config_id: number; status: string }) => void>(),
    backtestProgress: new Set<(data: { backtest_id: number; progress: number }) => void>(),
    backtestCompleted: new Set<(backtest: BacktestRun) => void>(),
    notification: new Set<(notification: Notification) => void>(),
  });

  const connect = useCallback(() => {
    if (!isAuthenticated || !user) return;

    const token = localStorage.getItem('access_token');
    if (!token) return;

    try {
      const ws = new WebSocket(`${WS_URL}?token=${token}`);
      wsRef.current = ws;

      ws.onopen = () => {
        console.log('WebSocket connected');
        setIsConnected(true);
        reconnectAttempts.current = 0;
        
        // Subscribe to default channels
        ws.send(JSON.stringify({
          type: 'subscribe',
          payload: { channels: ['positions', 'trades', 'bot_configs', 'backtest', 'notifications'] },
        }));
      };

      ws.onmessage = (event) => {
        try {
          const message: WSMessage = JSON.parse(event.data);
          setLastMessage(message);
          handleMessage(message);
        } catch (error) {
          console.error('Failed to parse WebSocket message:', error);
        }
      };

      ws.onclose = () => {
        console.log('WebSocket disconnected');
        setIsConnected(false);
        wsRef.current = null;

        // Attempt reconnect
        if (reconnectAttempts.current < maxReconnectAttempts) {
          const delay = Math.min(1000 * 2 ** reconnectAttempts.current, 30000);
          reconnectTimeoutRef.current = setTimeout(() => {
            reconnectAttempts.current++;
            connect();
          }, delay);
        }
      };

      ws.onerror = (error) => {
        console.error('WebSocket error:', error);
      };
    } catch (error) {
      console.error('Failed to create WebSocket connection:', error);
    }
  }, [isAuthenticated, user]);

  const handleMessage = (message: WSMessage) => {
    const callbacks = callbacksRef.current;

    switch (message.type) {
      case 'position_opened':
      case 'position_updated':
        callbacks.positionUpdate.forEach(cb => cb(message.payload as PositionSummary));
        break;
      case 'position_closed':
        callbacks.positionClosed.forEach(cb => cb(message.payload as PositionSummary));
        break;
      case 'trade_filled':
      case 'trade_placed':
        callbacks.tradeUpdate.forEach(cb => cb(message.payload as Trade));
        break;
      case 'bot_config_started':
      case 'bot_config_stopped':
      case 'bot_config_updated':
        callbacks.botStatusChange.forEach(cb => cb(message.payload as { bot_config_id: number; status: string }));
        break;
      case 'backtest_progress':
        callbacks.backtestProgress.forEach(cb => cb(message.payload as { backtest_id: number; progress: number }));
        break;
      case 'backtest_completed':
        callbacks.backtestCompleted.forEach(cb => cb(message.payload as BacktestRun));
        break;
      case 'notification':
        const notification = message.payload as Notification;
        callbacks.notification.forEach(cb => cb(notification));
        // Show toast for notifications
        if (notification.level === 'success') toast.success(notification.message);
        else if (notification.level === 'error') toast.error(notification.message);
        else if (notification.level === 'warning') toast(notification.message, { icon: '⚠️' });
        else toast(notification.message);
        break;
      case 'alert':
        toast.error(message.payload.message);
        break;
      case 'error':
        console.error('WebSocket error message:', message.payload);
        break;
    }
  };

  const disconnect = useCallback(() => {
    if (reconnectTimeoutRef.current) {
      clearTimeout(reconnectTimeoutRef.current);
    }
    if (wsRef.current) {
      wsRef.current.close();
      wsRef.current = null;
    }
    setIsConnected(false);
  }, []);

  const subscribe = useCallback((channels: string[]) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({
        type: 'subscribe',
        payload: { channels },
      }));
    }
  }, []);

  const unsubscribe = useCallback((channels: string[]) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({
        type: 'unsubscribe',
        payload: { channels },
      }));
    }
  }, []);

  const sendMessage = useCallback((type: WSMessageType, payload: any) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({
        type,
        payload,
        timestamp: Date.now() / 1000,
      }));
    }
  }, []);

  // Event subscription helpers
  const createSubscription = <T,>(
    callbackSet: Set<(data: T) => void>,
    callback: (data: T) => void
  ) => {
    callbackSet.add(callback);
    return () => callbackSet.delete(callback);
  };

  const onPositionUpdate = useCallback((callback: (position: PositionSummary) => void) => 
    createSubscription(callbacksRef.current.positionUpdate, callback), []);
  
  const onPositionOpened = useCallback((callback: (position: PositionSummary) => void) => 
    createSubscription(callbacksRef.current.positionOpened, callback), []);
  
  const onPositionClosed = useCallback((callback: (position: PositionSummary) => void) => 
    createSubscription(callbacksRef.current.positionClosed, callback), []);
  
  const onTradeUpdate = useCallback((callback: (trade: Trade) => void) => 
    createSubscription(callbacksRef.current.tradeUpdate, callback), []);
  
  const onBotStatusChange = useCallback((callback: (data: { bot_config_id: number; status: string }) => void) => 
    createSubscription(callbacksRef.current.botStatusChange, callback), []);
  
  const onBacktestProgress = useCallback((callback: (data: { backtest_id: number; progress: number }) => void) => 
    createSubscription(callbacksRef.current.backtestProgress, callback), []);
  
  const onBacktestCompleted = useCallback((callback: (backtest: BacktestRun) => void) => 
    createSubscription(callbacksRef.current.backtestCompleted, callback), []);
  
  const onNotification = useCallback((callback: (notification: Notification) => void) => 
    createSubscription(callbacksRef.current.notification, callback), []);

  // Connect/disconnect based on auth state
  useEffect(() => {
    if (isAuthenticated) {
      connect();
    } else {
      disconnect();
    }

    return () => disconnect();
  }, [isAuthenticated, connect, disconnect]);

  return (
    <WebSocketContext.Provider
      value={{
        isConnected,
        lastMessage,
        subscribe,
        unsubscribe,
        sendMessage,
        onPositionUpdate,
        onPositionOpened,
        onPositionClosed,
        onTradeUpdate,
        onBotStatusChange,
        onBacktestProgress,
        onBacktestCompleted,
        onNotification,
      }}
    >
      {children}
    </WebSocketContext.Provider>
  );
}

export function useWebSocket() {
  const context = useContext(WebSocketContext);
  if (context === undefined) {
    throw new Error('useWebSocket must be used within a WebSocketProvider');
  }
  return context;
}