/** Label component */

import React from 'react';
import { cn } from '../../utils';

interface LabelProps extends React.LabelHTMLAttributes<HTMLLabelElement> {
  className?: string;
}

export const Label = React.forwardRef<HTMLLabelElement, LabelProps>(
  ({ className, ...props }, ref) => {
    return (
      <label
        ref={ref}
        className={cn('block text-sm font-medium text-dark-700 dark:text-dark-300 mb-1.5', className)}
        {...props}
      />
    );
  }
);

Label.displayName = 'Label';