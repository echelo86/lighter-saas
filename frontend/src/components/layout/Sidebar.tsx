/** Sidebar navigation component */

import { Link, useLocation, NavLink } from 'react-router-dom';
import {
  LayoutDashboard,
  Bot,
  Briefcase,
  Activity,
  BarChart3,
  Settings,
  HelpCircle,
  ChevronLeft,
  ChevronRight,
} from 'lucide-react';
import { cn } from '../../utils';
import { useAuth } from '../../context/AuthContext';

const navigation = [
  { name: 'Dashboard', href: '/dashboard', icon: LayoutDashboard },
  { name: 'Bot Configs', href: '/bot-configs', icon: Bot },
  { name: 'Positions', href: '/positions', icon: Briefcase },
  { name: 'Trades', href: '/trades', icon: Activity },
  { name: 'Backtest', href: '/backtest', icon: BarChart3 },
  { name: 'Settings', href: '/settings', icon: Settings },
];

export function Sidebar({ collapsed = false, onToggle, className }: { collapsed?: boolean; onToggle: () => void; className?: string }) {
  const location = useLocation();
  const { user, logout } = useAuth();

  return (
    <aside
      className={cn(
        'fixed left-0 top-0 z-40 h-screen bg-white dark:bg-dark-950 border-r border-dark-200 dark:border-dark-800 transition-all duration-300 flex flex-col',
        collapsed ? 'w-16' : 'w-64',
        className
      )}
      aria-label="Main navigation"
    >
      {/* Logo */}
      <div className="flex items-center justify-between h-16 px-4 border-b border-dark-200 dark:border-dark-800">
        <Link to="/dashboard" className="flex items-center gap-2" aria-label="Go to dashboard">
          <div className="w-8 h-8 rounded-lg bg-primary-600 flex items-center justify-center">
            <Bot className="w-5 h-5 text-white" />
          </div>
          {!collapsed && (
            <span className="font-bold text-xl text-dark-900 dark:text-white">Lighter</span>
          )}
        </Link>
        <button
          onClick={onToggle}
          className={cn(
            'p-1.5 rounded-lg text-dark-400 hover:text-dark-600 dark:hover:text-dark-300 hover:bg-dark-100 dark:hover:bg-dark-800 transition-colors',
            collapsed && 'ml-auto'
          )}
          aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          aria-expanded={!collapsed}
        >
          {collapsed ? <ChevronRight className="h-5 w-5" /> : <ChevronLeft className="h-5 w-5" />}
        </button>
      </div>

      {/* Navigation */}
      <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto" aria-label="Main">
        <ul className="space-y-1" role="list">
          {navigation.map((item) => {
            const isActive = location.pathname === item.href || location.pathname.startsWith(item.href + '/');
            return (
              <li key={item.name}>
                <NavLink
                  to={item.href}
                  className={({ isActive: active }) => cn(
                    'sidebar-link',
                    active && 'sidebar-link-active',
                    collapsed && 'justify-center px-2'
                  )}
                  title={collapsed ? item.name : undefined}
                  aria-current={isActive ? 'page' : undefined}
                >
                  <item.icon className="h-5 w-5 flex-shrink-0" aria-hidden="true" />
                  {!collapsed && <span>{item.name}</span>}
                </NavLink>
              </li>
            );
          })}
        </ul>
      </nav>

      {/* User section */}
      <div className="p-3 border-t border-dark-200 dark:border-dark-800">
        {!collapsed && user && (
          <div className="flex items-center gap-3 px-2">
            <div className="w-8 h-8 rounded-full bg-primary-100 dark:bg-primary-900/30 flex items-center justify-center">
              <span className="text-sm font-medium text-primary-700 dark:text-primary-400">
                {user.full_name ? user.full_name.charAt(0).toUpperCase() : user.email.charAt(0).toUpperCase()}
              </span>
            </div>
            <div className="flex-1 min-w-0">
              <p className="text-sm font-medium text-dark-900 dark:text-white truncate">
                {user.full_name || user.email}
              </p>
              <p className="text-xs text-dark-500 dark:text-dark-400 truncate">{user.email}</p>
            </div>
          </div>
        )}
        {!collapsed && (
          <div className="mt-3 space-y-1">
            <Link to="/settings" className="sidebar-link">
              <Settings className="h-5 w-5" />
              <span>Settings</span>
            </Link>
            <button
              onClick={logout}
              className="sidebar-link text-red-600 dark:text-red-400 hover:bg-red-50 dark:hover:bg-red-900/20 w-full text-left"
            >
              <HelpCircle className="h-5 w-5" />
              <span>Logout</span>
            </button>
          </div>
        )}
        {collapsed && (
          <div className="mt-3 flex flex-col items-center space-y-1">
            <Link to="/settings" className="sidebar-link p-2" title="Settings">
              <Settings className="h-5 w-5" />
            </Link>
            <button
              onClick={logout}
              className="sidebar-link p-2 text-red-600 dark:text-red-400 hover:bg-red-50 dark:hover:bg-red-900/20"
              title="Logout"
            >
              <HelpCircle className="h-5 w-5" />
            </button>
          </div>
        )}
      </div>
    </aside>
  );
}