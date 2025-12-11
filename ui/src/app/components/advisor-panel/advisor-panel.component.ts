import { Component, inject, signal, computed } from '@angular/core';
import { CommonModule } from '@angular/common';
import { MatCardModule } from '@angular/material/card';
import { MatIconModule } from '@angular/material/icon';
import { MatButtonModule } from '@angular/material/button';
import { trigger, state, style, transition, animate } from '@angular/animations';
import { PortfolioService } from '../../services/portfolio.service';
import { MarketAdvice, SentimentType, ActionType } from '../../models/advisor.model';

@Component({
  selector: 'app-advisor-panel',
  standalone: true,
  imports: [
    CommonModule,
    MatCardModule,
    MatIconModule,
    MatButtonModule
  ],
  templateUrl: './advisor-panel.component.html',
  styleUrls: ['./advisor-panel.component.scss'],
  animations: [
    trigger('slidePanel', [
      state('closed', style({
        transform: 'translateX(100%)'
      })),
      state('open', style({
        transform: 'translateX(0)'
      })),
      transition('closed <=> open', animate('300ms ease-in-out'))
    ]),
    trigger('fadeContent', [
      transition(':enter', [
        style({ opacity: 0 }),
        animate('400ms 200ms ease-in', style({ opacity: 1 }))
      ])
    ])
  ]
})
export class AdvisorPanelComponent {
  private portfolioService = inject(PortfolioService);

  // Panel state
  isOpen = signal(true);

  // Current advice from service
  currentAdvice = this.portfolioService.currentAdvice;

  // Computed properties
  hasAdvice = computed(() => this.currentAdvice() !== null);

  sentimentIcon = computed(() => {
    const advice = this.currentAdvice();
    if (!advice) return 'info';

    switch (advice.sentiment) {
      case 'BULLISH': return 'trending_up';
      case 'BEARISH': return 'trending_down';
      case 'WARNING': return 'warning';
      case 'NEUTRAL': return 'remove';
      default: return 'info';
    }
  });

  sentimentClass = computed(() => {
    const advice = this.currentAdvice();
    if (!advice) return 'neutral';
    return advice.sentiment.toLowerCase();
  });

  actionIcon = computed(() => {
    const advice = this.currentAdvice();
    if (!advice) return 'info';

    switch (advice.recommended_action) {
      case 'REDUCE_RISK': return 'arrow_downward';
      case 'INCREASE_RISK': return 'arrow_upward';
      case 'REBALANCE': return 'balance';
      case 'HOLD': return 'pause';
      case 'HEDGE': return 'shield';
      case 'TAKE_PROFIT': return 'attach_money';
      default: return 'info';
    }
  });

  actionLabel = computed(() => {
    const advice = this.currentAdvice();
    if (!advice) return '';

    return advice.recommended_action
      .split('_')
      .map(word => word.charAt(0) + word.slice(1).toLowerCase())
      .join(' ');
  });

  confidencePercent = computed(() => {
    const advice = this.currentAdvice();
    return advice ? Math.round(advice.confidence_score * 100) : 0;
  });

  formattedTimestamp = computed(() => {
    const advice = this.currentAdvice();
    if (!advice) return '';

    const date = new Date(advice.timestamp);
    return date.toLocaleTimeString('en-US', {
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit'
    });
  });

  togglePanel(): void {
    this.isOpen.update(open => !open);
  }
}
