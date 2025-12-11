import { Injectable, signal } from '@angular/core';
import { webSocket, WebSocketSubject } from 'rxjs/webSocket';
import { Observable, Subject, timer, EMPTY } from 'rxjs';
import { retryWhen, tap, delayWhen, catchError, map, filter } from 'rxjs/operators';
import { PortfolioUpdate, HistoricalDataPoint, GroupedRiskData, GroupingCategory } from '../models/portfolio.model';
import { MarketAdvice } from '../models/advisor.model';

@Injectable({
  providedIn: 'root'
})
export class PortfolioService {
  // Use current host for WebSocket (works both in dev and Docker)
  private readonly WS_URL = typeof window !== 'undefined'
    ? `${window.location.protocol === 'https:' ? 'wss:' : 'ws:'}//${window.location.host}`
    : 'ws://localhost:8000';
  private readonly MAX_HISTORY_LENGTH = 150; // 5 minutes at 2-second intervals

  private websocket$: WebSocketSubject<any> | null = null;
  private reconnectAttempts = 0;
  private readonly MAX_RECONNECT_ATTEMPTS = 10;

  // Signals for reactive state
  currentPortfolio = signal<PortfolioUpdate | null>(null);
  currentAdvice = signal<MarketAdvice | null>(null);
  connectionStatus = signal<'connected' | 'disconnected' | 'connecting'>('disconnected');

  // Historical data for charts
  private historySubject = new Subject<HistoricalDataPoint[]>();
  history$: Observable<HistoricalDataPoint[]> = this.historySubject.asObservable();
  private runningHistory: HistoricalDataPoint[] = [];

  constructor() {}

  /**
   * Connect to WebSocket for a specific portfolio
   */
  connect(portfolioId: string): Observable<PortfolioUpdate> {
    if (this.websocket$) {
      this.disconnect();
    }

    const wsUrl = `${this.WS_URL}/ws/portfolio/${portfolioId}`;
    this.connectionStatus.set('connecting');

    this.websocket$ = webSocket<any>({
      url: wsUrl,
      openObserver: {
        next: () => {
          console.log(`WebSocket connected to ${portfolioId}`);
          this.connectionStatus.set('connected');
          this.reconnectAttempts = 0;
        }
      },
      closeObserver: {
        next: () => {
          console.log('WebSocket closed');
          this.connectionStatus.set('disconnected');
        }
      }
    });

    return this.websocket$.pipe(
      tap((message) => this.handleMessage(message)),
      map((message) => {
        // Filter and return only portfolio updates for backward compatibility
        if (this.isPortfolioUpdate(message)) {
          return message as PortfolioUpdate;
        }
        return null!;
      }),
      filter((update) => update !== null),
      retryWhen(errors =>
        errors.pipe(
          delayWhen(() => {
            this.reconnectAttempts++;
            if (this.reconnectAttempts > this.MAX_RECONNECT_ATTEMPTS) {
              console.error('Max reconnection attempts reached');
              this.connectionStatus.set('disconnected');
              return EMPTY;
            }

            // Exponential backoff: 1s, 2s, 4s, 8s, max 30s
            const delay = Math.min(1000 * Math.pow(2, this.reconnectAttempts - 1), 30000);
            console.log(`Reconnecting in ${delay}ms (attempt ${this.reconnectAttempts})`);
            this.connectionStatus.set('connecting');
            return timer(delay);
          })
        )
      ),
      catchError(error => {
        console.error('WebSocket error:', error);
        this.connectionStatus.set('disconnected');
        return EMPTY;
      })
    );
  }

  /**
   * Disconnect from WebSocket
   */
  disconnect(): void {
    if (this.websocket$) {
      this.websocket$.complete();
      this.websocket$ = null;
    }
    this.currentPortfolio.set(null);
    this.runningHistory = [];
    this.connectionStatus.set('disconnected');
  }

  /**
   * Handle incoming WebSocket message (either portfolio update or advice)
   */
  private handleMessage(message: any): void {
    if (this.isPortfolioUpdate(message)) {
      this.handlePortfolioUpdate(message as PortfolioUpdate);
    } else if (this.isAdviceMessage(message)) {
      this.handleAdviceUpdate(message as MarketAdvice);
    }
  }

  /**
   * Check if message is a portfolio update
   */
  private isPortfolioUpdate(message: any): boolean {
    return message && 'groups' in message && 'total_pnl' in message;
  }

  /**
   * Check if message is an advice message
   */
  private isAdviceMessage(message: any): boolean {
    return message && 'headline' in message && 'sentiment' in message && 'recommended_action' in message;
  }

  /**
   * Handle incoming portfolio update
   */
  private handlePortfolioUpdate(update: PortfolioUpdate): void {
    // Update current portfolio signal
    this.currentPortfolio.set(update);

    // Add to running history
    const dataPoint: HistoricalDataPoint = {
      timestamp: new Date(update.timestamp),
      total_pnl: update.total_pnl,
      total_dv01: update.total_dv01,
      market_bps_change: update.market_bps_change
    };

    this.runningHistory.push(dataPoint);

    // Keep only last N points
    if (this.runningHistory.length > this.MAX_HISTORY_LENGTH) {
      this.runningHistory.shift();
    }

    // Emit updated history
    this.historySubject.next([...this.runningHistory]);
  }

  /**
   * Handle incoming advice update
   */
  private handleAdviceUpdate(advice: MarketAdvice): void {
    console.log('Received AI advice:', advice.headline);
    this.currentAdvice.set(advice);
  }

  /**
   * Group portfolio data by category with subtotals
   */
  getGroupedData(update: PortfolioUpdate): GroupedRiskData[] {
    const categoryMap = new Map<GroupingCategory, GroupedRiskData>();

    // Group by category
    update.groups.forEach(group => {
      if (!categoryMap.has(group.category)) {
        categoryMap.set(group.category, {
          category: group.category,
          groups: [],
          subtotal: {
            npv: 0,
            dv01: 0,
            day_pnl: 0,
            cr01: 0
          }
        });
      }

      const categoryData = categoryMap.get(group.category)!;
      categoryData.groups.push(group);

      // Accumulate subtotals
      categoryData.subtotal.npv += group.metrics.npv;
      categoryData.subtotal.dv01 += group.metrics.dv01;
      categoryData.subtotal.day_pnl += group.metrics.day_pnl;
      categoryData.subtotal.cr01 += group.metrics.cr01;
    });

    // Convert to array and sort by category priority
    const categoryOrder: GroupingCategory[] = [
      'Screen', 'Allocs', 'Fwd Fly', 'RX-UB Box', '3x6s', 'Cover Open', 'Junk'
    ];

    return categoryOrder
      .filter(cat => categoryMap.has(cat))
      .map(cat => categoryMap.get(cat)!);
  }

  /**
   * Get current history
   */
  getCurrentHistory(): HistoricalDataPoint[] {
    return [...this.runningHistory];
  }
}
