import { Component, OnInit, OnDestroy, signal, computed, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { MatSelectModule } from '@angular/material/select';
import { MatCardModule } from '@angular/material/card';
import { MatFormFieldModule } from '@angular/material/form-field';
import { FormsModule } from '@angular/forms';
import { Subscription } from 'rxjs';

import { PortfolioService } from '../../services/portfolio.service';
import { AccountingPipe } from '../../pipes/accounting.pipe';
import { PnlColorPipe } from '../../pipes/pnl-color.pipe';

@Component({
  selector: 'app-top-strip',
  standalone: true,
  imports: [
    CommonModule,
    MatSelectModule,
    MatCardModule,
    MatFormFieldModule,
    FormsModule,
    AccountingPipe,
    PnlColorPipe
  ],
  templateUrl: './top-strip.component.html',
  styleUrls: ['./top-strip.component.scss']
})
export class TopStripComponent implements OnInit, OnDestroy {
  private portfolioService = inject(PortfolioService);
  private subscription?: Subscription;

  // Available portfolios
  portfolios = ['DESK-001', 'DESK-002', 'DESK-003'];
  selectedPortfolio = signal<string>('DESK-001');

  // Access service signals
  currentPortfolio = this.portfolioService.currentPortfolio;
  connectionStatus = this.portfolioService.connectionStatus;

  // Computed values for display
  totalPnl = computed(() => this.currentPortfolio()?.total_pnl ?? 0);
  totalDv01 = computed(() => this.currentPortfolio()?.total_dv01 ?? 0);
  marketBpsChange = computed(() => this.currentPortfolio()?.market_bps_change ?? 0);

  ngOnInit(): void {
    this.connectToPortfolio(this.selectedPortfolio());
  }

  ngOnDestroy(): void {
    this.subscription?.unsubscribe();
    this.portfolioService.disconnect();
  }

  /**
   * Handle portfolio selection change
   */
  onPortfolioChange(portfolioId: string): void {
    this.selectedPortfolio.set(portfolioId);
    this.connectToPortfolio(portfolioId);
  }

  /**
   * Connect to WebSocket for selected portfolio
   */
  private connectToPortfolio(portfolioId: string): void {
    this.subscription?.unsubscribe();

    this.subscription = this.portfolioService
      .connect(portfolioId)
      .subscribe({
        next: (update) => {
          // Updates are handled by the service
        },
        error: (error) => {
          console.error('WebSocket error:', error);
        }
      });
  }
}
