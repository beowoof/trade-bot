import { Pipe, PipeTransform } from '@angular/core';

/**
 * Formats numbers in accounting notation:
 * - Negatives use parentheses: (123,456)
 * - Zero displays as dash: -
 * - No decimal places for large numbers
 */
@Pipe({
  name: 'accounting',
  standalone: true
})
export class AccountingPipe implements PipeTransform {
  transform(value: number | null | undefined, decimals: number = 0): string {
    if (value === null || value === undefined) {
      return '-';
    }

    if (value === 0) {
      return '-';
    }

    const isNegative = value < 0;
    const absValue = Math.abs(value);

    // Format with thousands separators
    const formatted = absValue.toLocaleString('en-US', {
      minimumFractionDigits: decimals,
      maximumFractionDigits: decimals
    });

    return isNegative ? `(${formatted})` : formatted;
  }
}
