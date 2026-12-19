/** Shared definition/legend for the closed-position win rate metric. */

import { Info } from 'lucide-react';
import { cn } from '../../utils';

interface WinRateLegendProps {
  winRate: number;
  winning: number;
  losing: number;
  closedPositions: number;
  scope?: string;
  className?: string;
}

export function WinRateLegend({
  winRate,
  winning,
  losing,
  closedPositions,
  scope,
  className,
}: WinRateLegendProps) {
  const counts = closedPositions > 0
    ? `${winning}W · ${losing}L on ${closedPositions} closed position${closedPositions === 1 ? '' : 's'} (${winRate.toFixed(1)}%)`
    : 'no closed positions yet';

  return (
    <div
      role="note"
      className={cn(
        'flex items-start gap-2.5 rounded-lg border border-dark-200 dark:border-dark-800 bg-dark-50 dark:bg-dark-900/50 px-4 py-2.5 text-xs leading-relaxed text-dark-500 dark:text-dark-400',
        className
      )}
    >
      <Info className="mt-0.5 h-4 w-4 shrink-0 text-primary-600 dark:text-primary-400" aria-hidden="true" />
      <p>
        <span className="font-semibold text-dark-700 dark:text-dark-200">
          Closed Win Rate — {counts}{scope ? ` · ${scope}` : ''}.
        </span>{' '}
        Each fully closed position counts once: a win requires positive net realized PnL after entry and exit fees.
        Partial take-profits are not counted as separate wins (a partial TP later stopped out is one losing position),
        and open positions are excluded. The same definition is used on Dashboard, Trades and Positions.
      </p>
    </div>
  );
}
