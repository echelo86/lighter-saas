/** Main App component with routing */

import React, { Suspense, lazy } from 'react';
import { Routes, Route, Navigate } from 'react-router-dom';
import { useAuth } from './context/AuthContext';
import { Layout } from './components/layout/Layout';
import { Toaster } from 'react-hot-toast';

// Lazy load pages for code splitting
const LoginPage = lazy(() => import('./pages/auth/LoginPage').then(m => ({ default: m.LoginPage })));
const RegisterPage = lazy(() => import('./pages/auth/RegisterPage').then(m => ({ default: m.RegisterPage })));

const DashboardPage = lazy(() => import('./pages/dashboard/DashboardPage').then(m => ({ default: m.DashboardPage })));
const BotConfigsPage = lazy(() => import('./pages/bot-configs/BotConfigsPage').then(m => ({ default: m.BotConfigsPage })));
const BotConfigDetailPage = lazy(() => import('./pages/bot-configs/BotConfigDetailPage').then(m => ({ default: m.BotConfigDetailPage })));
const BotConfigCreatePage = lazy(() => import('./pages/bot-configs/BotConfigCreatePage').then(m => ({ default: m.BotConfigCreatePage })));

const PositionsPage = lazy(() => import('./pages/positions/PositionsPage').then(m => ({ default: m.PositionsPage })));
const PositionDetailPage = lazy(() => import('./pages/positions/PositionDetailPage').then(m => ({ default: m.PositionDetailPage })));

const TradesPage = lazy(() => import('./pages/trades/TradesPage').then(m => ({ default: m.TradesPage })));

const BacktestPage = lazy(() => import('./pages/backtest/BacktestPage').then(m => ({ default: m.BacktestPage })));
const BacktestCreatePage = lazy(() => import('./pages/backtest/BacktestCreatePage').then(m => ({ default: m.BacktestCreatePage })));
const BacktestDetailPage = lazy(() => import('./pages/backtest/BacktestDetailPage').then(m => ({ default: m.BacktestDetailPage })));

const SettingsPage = lazy(() => import('./pages/settings/SettingsPage').then(m => ({ default: m.SettingsPage })));

function LoadingFallback() {
  return (
    <div className="flex items-center justify-center h-64">
      <div className="animate-spin rounded-full h-10 w-10 border-3 border-primary-600 border-t-transparent" />
    </div>
  );
}

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { isAuthenticated, isLoading } = useAuth();

  if (isLoading) {
    return <LoadingFallback />;
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }

  return <>{children}</>;
}

function PublicRoute({ children }: { children: React.ReactNode }) {
  const { isAuthenticated, isLoading } = useAuth();

  if (isLoading) {
    return <LoadingFallback />;
  }

  if (isAuthenticated) {
    return <Navigate to="/dashboard" replace />;
  }

  return <>{children}</>;
}

export default function App() {
  return (
    <Suspense fallback={<LoadingFallback />}>
      <Toaster position="top-right" toastOptions={{ duration: 4000 }} />
      <Routes>
        {/* Public routes */}
        <Route
          path="/login"
          element={
            <PublicRoute>
              <LoginPage />
            </PublicRoute>
          }
        />
        <Route
          path="/register"
          element={
            <PublicRoute>
              <RegisterPage />
            </PublicRoute>
          }
        />

        {/* Protected routes */}
        <Route
          element={
            <ProtectedRoute>
              <Layout />
            </ProtectedRoute>
          }
        >
          <Route path="/dashboard" element={<DashboardPage />} />
          <Route path="/bot-configs" element={<BotConfigsPage />} />
          <Route path="/bot-configs/create" element={<BotConfigCreatePage />} />
          <Route path="/bot-configs/:id" element={<BotConfigDetailPage />} />
          <Route path="/positions" element={<PositionsPage />} />
          <Route path="/positions/:id" element={<PositionDetailPage />} />
          <Route path="/trades" element={<TradesPage />} />
          <Route path="/backtest" element={<BacktestPage />} />
          <Route path="/backtest/create" element={<BacktestCreatePage />} />
          <Route path="/backtest/:id" element={<BacktestDetailPage />} />
          <Route path="/settings" element={<SettingsPage />} />
          <Route path="/" element={<Navigate to="/dashboard" replace />} />
        </Route>

        {/* Catch all */}
        <Route path="*" element={<Navigate to="/dashboard" replace />} />
      </Routes>
    </Suspense>
  );
}