/** Badge component */

import React from 'react';
import { cn } from '../../utils';

interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement> {
  variant?: 'default' | 'success' | 'warning' | 'danger' | 'info' | 'gray';
  size?: 'sm' | 'md';
  dot?: boolean;
}

const variantClasses = {
  default: 'bg-dark-100 text-dark-800 dark:bg-dark-800 dark:text-dark-300',
  success: 'bg-green-100 text-green-800 dark:bg-green-900/30 dark:text-green-400',
  warning: 'bg-yellow-100 text-yellow-800 dark:bg-yellow-900/30 dark:text-yellow-400',
  danger: 'bg-red-100 text-red-800 dark:bg-red-900/30 dark:text-red-400',
  info: 'bg-blue-100 text-blue-800 dark:bg-blue-900/30 dark:text-blue-400',
  gray: 'bg-dark-100 text-dark-600 dark:bg-dark-700 dark:text-dark-400',
};

const sizeClasses = {
  sm: 'px-2 py-0.5 text-xs',
  md: 'px-2.5 py-0.5 text-xs',
};

export const Badge = React.forwardRef<HTMLSpanElement, BadgeProps>(
  ({ className, variant = 'default', size = 'md', dot = false, children, ...props }, ref) => {
    return (
      <span
        ref={ref}
        className={cn(
          'inline-flex items-center gap-1.5 rounded-full font-medium',
          variantClasses[variant],
          sizeClasses[size],
          className
        )}
        {...props}
      >
        {dot && (
          <span
            className={cn(
              'w-1.5 h-1.5 rounded-full',
              variant === 'success' && 'bg-green-500',
              variant === 'warning' && 'bg-yellow-500',
              variant === 'danger' && 'bg-red-500',
              variant === 'info' && 'bg-blue-500',
              variant === 'gray' && 'bg-dark-400',
              variant === 'default' && 'bg-dark-400'
            )}
          />
        )}
        {children}
      </span>
    );
  }
);

Badge.displayName = 'Badge';

// Status-specific badges
export const StatusBadge = ({ status }: { status: string }) => {
  const getVariant = (status: string): BadgeProps['variant'] => {
    switch (status) {
      case 'open':
      case 'running':
      case 'pending':
        return 'info';
      case 'partial_exit':
      case 'trailing':
      case 'recovery':
        return 'warning';
      case 'closed':
      case 'cancelled':
        return 'gray';
      case 'stopped_out':
      case 'force_closed':
      case 'rejected':
      case 'failed':
        return 'danger';
      case 'tp_hit':
      case 'filled':
      case 'completed':
        return 'success';
      default:
        return 'default';
    }
  };

  const formatStatus = (status: string) => {
    return status
      .split('_')
      .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
      .join(' ');
  };

  return (
    <Badge variant={getVariant(status)} dot>
      {formatStatus(status)}
    </Badge>
  );
};

export const SideBadge = ({ side }: { side: 'long' | 'short' | 'buy' | 'sell' }) => {
  const isLong = side === 'long' || side === 'buy';
  return (
    <Badge variant={isLong ? 'success' : 'danger'} dot>
      {side.toUpperCase()}
    </Badge>
  );
};