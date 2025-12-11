import { Pipe, PipeTransform } from '@angular/core';

/**
 * Returns CSS class for PnL color coding:
 * - Positive: 'pnl-positive' (green)
 * - Negative: 'pnl-negative' (red)
 * - Zero: 'pnl-zero' (dimmed)
 */
@Pipe({
  name: 'pnlColor',
  standalone: true
})
export class PnlColorPipe implements PipeTransform {
  transform(value: number | null | undefined): string {
    if (value === null || value === undefined || value === 0) {
      return 'pnl-zero';
    }

    return value > 0 ? 'pnl-positive' : 'pnl-negative';
  }
}
