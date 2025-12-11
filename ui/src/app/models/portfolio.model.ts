/**
 * TypeScript interfaces matching the backend Pydantic models
 */

export type GroupingCategory =
  | 'Allocs'
  | 'Screen'
  | 'Fwd Fly'
  | 'RX-UB Box'
  | '3x6s'
  | 'Junk'
  | 'Cover Open';

export interface RiskMetrics {
  npv: number;
  day_pnl: number;
  dv01: number;
  cr01: number;
}

export interface GroupSummary {
  group_id: string;
  category: GroupingCategory;
  metrics: RiskMetrics;
}

export interface PortfolioUpdate {
  portfolio_id: string;
  timestamp: string;
  market_bps_change: number;
  groups: GroupSummary[];
  total_pnl: number;
  total_dv01: number;
}

/**
 * Extended model for UI-specific data
 */
export interface GroupedRiskData {
  category: GroupingCategory;
  groups: GroupSummary[];
  subtotal: {
    npv: number;
    dv01: number;
    day_pnl: number;
    cr01: number;
  };
}

/**
 * Historical data point for charts
 */
export interface HistoricalDataPoint {
  timestamp: Date;
  total_pnl: number;
  total_dv01: number;
  market_bps_change: number;
}
