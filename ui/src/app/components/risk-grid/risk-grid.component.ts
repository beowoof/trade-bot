import { Component, computed, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { MatTableModule } from '@angular/material/table';
import { MatSortModule, Sort } from '@angular/material/sort';

import { PortfolioService } from '../../services/portfolio.service';
import { AccountingPipe } from '../../pipes/accounting.pipe';
import { PnlColorPipe } from '../../pipes/pnl-color.pipe';
import { GroupedRiskData, GroupSummary } from '../../models/portfolio.model';

interface TableRow {
  type: 'group' | 'subtotal';
  group?: GroupSummary;
  category?: string;
  subtotal?: GroupedRiskData['subtotal'];
}

@Component({
  selector: 'app-risk-grid',
  standalone: true,
  imports: [
    CommonModule,
    MatTableModule,
    MatSortModule,
    AccountingPipe,
    PnlColorPipe
  ],
  templateUrl: './risk-grid.component.html',
  styleUrls: ['./risk-grid.component.scss']
})
export class RiskGridComponent {
  private portfolioService = inject(PortfolioService);
  currentPortfolio = this.portfolioService.currentPortfolio;

  displayedColumns = ['group_id', 'npv', 'dv01', 'cr01', 'day_pnl'];

  // Compute grouped data with subtotals as flat table rows
  tableData = computed(() => {
    const portfolio = this.currentPortfolio();
    if (!portfolio) return [];

    const groupedData = this.portfolioService.getGroupedData(portfolio);
    const rows: TableRow[] = [];

    for (const categoryData of groupedData) {
      // Add individual group rows
      for (const group of categoryData.groups) {
        rows.push({
          type: 'group',
          group,
          category: categoryData.category
        });
      }

      // Add subtotal row
      rows.push({
        type: 'subtotal',
        category: categoryData.category,
        subtotal: categoryData.subtotal
      });
    }

    return rows;
  });

  /**
   * Check if row is a subtotal
   */
  isSubtotal(row: TableRow): boolean {
    return row.type === 'subtotal';
  }

  /**
   * Get category for row
   */
  getCategory(row: TableRow): string {
    return row.category || '';
  }

  /**
   * Get group ID or subtotal label
   */
  getGroupId(row: TableRow): string {
    if (row.type === 'subtotal') {
      return `${row.category} Subtotal`;
    }
    return row.group?.group_id || '';
  }

  /**
   * Get metric value for column
   */
  getMetricValue(row: TableRow, column: string): number {
    if (row.type === 'subtotal') {
      return (row.subtotal as any)[column] || 0;
    }

    if (!row.group) return 0;

    switch (column) {
      case 'npv':
      case 'day_pnl':
      case 'dv01':
      case 'cr01':
        return row.group.metrics[column as keyof typeof row.group.metrics];
      default:
        return 0;
    }
  }

  /**
   * TrackBy function to prevent unnecessary re-renders
   */
  trackByRow(index: number, row: TableRow): string {
    if (row.type === 'subtotal') {
      return `subtotal-${row.category}`;
    }
    return row.group?.group_id || `row-${index}`;
  }
}
