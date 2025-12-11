/**
 * AI Advisor models for market recommendations
 */

export type SentimentType = 'BULLISH' | 'BEARISH' | 'NEUTRAL' | 'WARNING';

export type ActionType =
  | 'REDUCE_RISK'
  | 'INCREASE_RISK'
  | 'REBALANCE'
  | 'HOLD'
  | 'HEDGE'
  | 'TAKE_PROFIT';

export interface MarketAdvice {
  portfolio_id: string;
  timestamp: string;
  analysis_period: string;
  headline: string;
  sentiment: SentimentType;
  confidence_score: number; // 0.0 to 1.0
  key_observations: string[];
  recommended_action: ActionType;
  action_detail: string;
}
