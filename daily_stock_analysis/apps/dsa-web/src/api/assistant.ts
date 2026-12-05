/**
 * 半自动交易助手视图 API（蓝图 ③-C）：健康视图 / 模拟vs真实对比 / 操作单列表
 */

import apiClient from './index';

export interface AssistantSignalHealth {
  available: boolean;
  reason?: string;
  pit_end?: string;
  age_days?: number | null;
  stale?: boolean;
  n_targets?: number;
  latest_rebalance?: string | null;
}

export interface AssistantHealthView {
  date: string;
  signal: AssistantSignalHealth;
  push: {
    bus_count: number;
    holding_related_count: number;
    digest_sent: boolean;
  };
  order_sheet: {
    exists: boolean;
    sheet_id?: string;
    status?: string;
    n_orders?: number;
    n_holds?: number;
    n_fills?: number;
    total_buy_value?: number;
    total_sell_value?: number;
  };
  active_signals: { count: number | null; error?: string };
  anomalies: string[];
  healthy: boolean;
}

export interface SimulationComparisonRow {
  trade_date: string;
  symbol: string;
  direction: string;
  sim_quantity: number;
  sim_price: number;
  sim_cost: number;
  real_price: number | null;
  real_cost: number | null;
  real_quantity?: number;
  matched: boolean;
}

export interface SimulationComparison {
  rows: SimulationComparisonRow[];
  n_sim: number;
  n_matched: number;
  n_unmatched: number;
  avg_price_diff_pct: number | null;
  comparison_date: string;
}

export interface OrderSheetSummary {
  sheet_id: string;
  trade_date: string;
  status: string;
  n_orders: number;
  total_buy_value?: number;
  total_sell_value?: number;
}

export interface V6PaperSleeve {
  name: string;
  nav: number;
  return_pct: number;
  excess_vs_div_pct: number;
  drawdown_pct: number;
  trades: number;
  total_fees: number;
  positions: Record<string, { shares: number; avg_cost?: number; last_price?: number }>;
}

export interface V6DirectionRow {
  cagr_pct: number;
  mdd_pct: number;
  sharpe: number;
  calmar: number;
  dsr_prob?: number;
  worst_year_pct: number;
  pos_years: string;
  verdict?: string;
}

export interface V6LabSnapshot {
  paper_tracking: {
    start_date: string | null;
    latest_date: string | null;
    trading_days: number;
    initial_capital: number;
    sleeves: V6PaperSleeve[];
  } | null;
  b1_signal: {
    data_as_of?: string;
    selected?: string[];
    action_type?: string;
    blocked_high_premium?: Array<{ symbol: string; name?: string; premium_pct: number }>;
    qdii_substitutions?: Array<{
      blocked_symbol: string;
      blocked_name?: string;
      substitute_symbol: string;
      substitute_name?: string;
      substitute_premium_pct?: number | null;
    }>;
  } | null;
  c_signal: {
    rebalance_ym?: string;
    signal_date?: string;
    selected_details?: Array<{
      symbol: string;
      name: string;
      industry?: string;
      dv_ttm_pct: number;
      pe_ttm: number;
      mom_pct: number;
    }>;
  } | null;
  direction_comparison: {
    dsr_n_trials?: number;
    strategies?: Record<string, V6DirectionRow>;
  } | null;
  walk_forward_audit: {
    walk_forward_oos_2020_2026?: Record<string, { cagr_pct: number; mdd_pct: number; sharpe: number }>;
    block_bootstrap_95ci_2019_2026?: Record<
      string,
      { cagr_ci95_pct: [number, number]; sharpe_ci95: [number, number]; prob_beat_512890: number }
    >;
  } | null;
  stress_audit?: {
    generated_at?: string;
    b1_stress_tests?: Record<string, { cagr_pct: number; mdd_pct: number; sharpe: number; calmar: number }>;
    c3_stress_tests?: Record<string, { cagr_pct: number; mdd_pct: number; sharpe: number; calmar: number; excluded?: string[] }>;
    subperiod_stability?: Record<string, Record<string, { cagr_pct: number; mdd_pct: number; sharpe: number }>>;
    true_13k_single_account_split?: Record<string, { cagr_pct: number; mdd_pct: number; sharpe: number; calmar: number }>;
  } | null;
}

export const assistantApi = {
  getHealthView: () =>
    apiClient.get<Record<string, unknown>>('/api/v1/assistant/health-view', { skipCamelCase: true }),
  getComparison: () =>
    apiClient.get<Record<string, unknown>>('/api/v1/assistant/comparison', { skipCamelCase: true }),
  getOrderSheets: (limit = 10) =>
    apiClient.get<Record<string, unknown>>('/api/v1/assistant/order-sheets', {
      params: { limit },
      skipCamelCase: true,
    }),
  getV6Lab: () =>
    apiClient.get<V6LabSnapshot>('/api/v1/assistant/v6-lab', { skipCamelCase: true }),
};
