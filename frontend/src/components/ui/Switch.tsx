/** Switch component */

import React from 'react';
import { cn } from '../../utils';

interface SwitchProps {
  checked?: boolean;
  onChange?: (checked: boolean) => void;
  label?: string;
  disabled?: boolean;
  id?: string;
  className?: string;
}

export const Switch = React.forwardRef<HTMLButtonElement, SwitchProps>(
  ({ className, label, disabled = false, id, checked = false, onChange }, ref) => {
    const inputId = id || label?.toLowerCase().replace(/\s+/g, '-');

    const handleClick = () => {
      if (!disabled && onChange) {
        onChange(!checked);
      }
    };

    return (
      <div className={cn('flex items-center gap-3', className)}>
        <button
          role="switch"
          type="button"
          ref={ref}
          id={inputId}
          disabled={disabled}
          aria-checked={checked}
          onClick={handleClick}
          className={cn(
            'relative inline-flex h-6 w-11 flex-shrink-0 cursor-pointer rounded-full border-2 border-transparent',
            'transition-colors duration-200 ease-in-out focus:outline-none focus:ring-2 focus:ring-primary-500 focus:ring-offset-2',
            'disabled:opacity-50 disabled:cursor-not-allowed',
            checked
              ? 'bg-primary-600 border-primary-600'
              : 'bg-dark-300 border-dark-300 dark:bg-dark-600 dark:border-dark-600'
          )}
        >
          <span
            className={cn(
              'pointer-events-none inline-block h-5 w-5 transform rounded-full bg-white shadow ring-0',
              'transition-transform duration-200 ease-in-out',
              checked ? 'translate-x-5' : 'translate-x-0'
            )}
          />
        </button>
        {label && (
          <label htmlFor={inputId} className="text-sm font-medium text-dark-700 dark:text-dark-300 cursor-pointer select-none">
            {label}
          </label>
        )}
      </div>
    );
  }
);

Switch.displayName = 'Switch';