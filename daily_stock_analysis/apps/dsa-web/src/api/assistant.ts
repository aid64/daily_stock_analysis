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
  risk_tier?: string;
  since_date?: string;
  nav: number;
  return_pct: number;
  excess_vs_div_pct: number;
  drawdown_pct: number;
  trades: number;
  total_fees: number;
  positions: Record<string, { shares: number; avg_cost?: number; last_price?: number }>;
}

export interface V6CleanWindow {
  base_date: string;
  latest_date: string;
  trading_days: number;
  legacy_postclose_fill_dates?: string[];
  returns_pct: Record<string, number>;
}

export interface V6RiskSpectrumRow {
  key: string;
  tier: string;
  label: string;
  cagr_pct: number;
  mdd_pct: number;
  sharpe: number;
  calmar: number;
  dsr: number;
  cagr_2019_2022_pct: number;
  cagr_2023_2026_pct: number;
  leave_top3_cagr_pct?: number;
  corr_b1?: number | null;
  corr_c3?: number | null;
  total_trades: number;
  total_fee: number;
  verdict?: string;
  verdict_reason?: string;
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

export interface V6SatelliteAEvent {
  fingerprint: string;
  code: string;
  name: string;
  title: string;
  notice_type?: string;
  notice_date: string;
  url: string;
  keyword: string;
  offer_price?: number | null;
  current_price?: number | null;
  signal_class?: 'arbitrage' | 'speculative' | 'unknown' | string;
  spread_pct?: number | null;
  main_board_eligible?: boolean;
}

export interface V6SatelliteAEvents {
  state_available: boolean;
  last_scan_at?: string | null;
  seen_count: number;
  total_recent: number;
  main_board_count: number;
  arbitrage_count: number;
  events: V6SatelliteAEvent[];
}

export interface V6R1DriftStatus {
  nav: number;
  cash_pct: number;
  weights: Record<string, { current_pct: number; target_pct: number; drift_pct: number }>;
  max_drift_pct: number;
  max_drift_symbol: string;
  drift_threshold_pct: number;
  rebalance_due: boolean;
}

export interface V6TierRiskMonitor {
  name: string;
  risk_tier: string;
  role: string;
  drawdown_pct: number;
  envelope_pct: number;
  utilization_pct: number;
  status: 'OK' | 'WARN' | 'BREACH' | string;
}

export interface V6TierFrontierRow {
  key: string;
  tier: string;
  label: string;
  cagr_pct: number;
  mdd_pct: number;
  sharpe: number;
  calmar: number;
  cagr_2019_2022_pct: number;
  cagr_2023_2026_pct: number;
}

export interface V6ForwardGate {
  status: 'OBSERVING' | 'KILL_ALERT' | 'READY_FOR_REVIEW' | string;
  status_label: string;
  trading_days: number;
  min_days: number;
  target_days: number;
  progress_pct: number;
  drawdown_kill_threshold_pct: number;
  underperform_kill_pct: number;
  primary_sleeve: string;
  primary_return_pct: number;
  primary_excess_vs_div_pct: number;
  primary_drawdown_pct: number;
  worst_tracked_drawdown_pct: number;
  breached_sleeves: Array<{ name: string; reason: string }>;
  summary: string;
}

export interface V6ExperimentalSleeve {
  name: string;
  role: string;
  nav: number;
  return_pct: number;
  drawdown_pct: number;
  trades: number;
  total_fees: number;
  positions: Record<string, { shares: number; avg_cost?: number; last_price?: number }>;
  attribution_counts: Record<string, number>;
}

export interface V6ExperimentalValueCandidate {
  symbol: string;
  name?: string;
  industry?: string;
  close?: number;
  pe_ttm?: number;
  pb?: number;
  net_cash_ratio_pct?: number;
  fcf_yield_pct?: number;
}

export interface V6ExperimentalSignal {
  schema_version?: string;
  generated_at?: string;
  source?: string;
  data_as_of?: string;
  v1_e?: {
    rebalance_quarter?: string;
    selected?: string[];
    selected_details?: V6ExperimentalValueCandidate[];
    top_candidates?: V6ExperimentalValueCandidate[];
  } | null;
  v1_d?: {
    rebalance_quarter?: string;
    selected?: string[];
    selected_details?: V6ExperimentalValueCandidate[];
    top_candidates?: V6ExperimentalValueCandidate[];
  } | null;
  sw_b1?: {
    role?: string;
    breadth_ma20_pct?: number | null;
    panic_threshold_pct?: number;
    recovery_threshold_pct?: number;
    panic_open?: boolean;
    breadth_recovered?: boolean;
    safe_pool_size?: number;
    panic_candidates?: Array<{
      symbol: string;
      name?: string;
      industry?: string;
      close?: number;
      ret_10d_pct?: number;
      ma20_raw?: number;
    }>;
  } | null;
  t1_a?: {
    role?: string;
    regime_open?: boolean;
    csi300_close?: number | null;
    csi300_ma60?: number | null;
    breakout_candidates?: Array<{
      symbol: string;
      name?: string;
      close?: number;
      vol_ratio?: number;
      atr14?: number;
    }>;
  } | null;
}

export interface V6ExperimentalLab {
  isolated_from_core_gate: boolean;
  start_date: string | null;
  latest_date: string | null;
  trading_days: number;
  initial_capital: number;
  sleeves: V6ExperimentalSleeve[];
  signal: V6ExperimentalSignal | null;
  audit_available: boolean;
}

export interface V6LabSnapshot {
  paper_tracking: {
    start_date: string | null;
    latest_date: string | null;
    trading_days: number;
    initial_capital: number;
    legacy_postclose_fill_dates?: string[];
    clean_window?: V6CleanWindow | null;
    sleeves: V6PaperSleeve[];
    marks_series?: Array<{
      date: string;
      returns_pct: Record<string, number>;
    }>;
    recent_trades?: Array<{
      sleeve: string;
      date: string;
      side: string;
      symbol: string;
      shares: number;
      price: number;
      fee: number;
    }>;
  } | null;
  forward_gate?: V6ForwardGate | null;
  r1_drift_status?: V6R1DriftStatus | null;
  tier_risk_monitors?: V6TierRiskMonitor[];
  b1_signal: {
    data_as_of?: string;
    selected?: string[];
    action_type?: string;
    blocked_high_premium?: Array<{ symbol: string; name?: string; premium_pct: number }>;
    blocked_intraday_crash?: Array<{
      symbol: string;
      name?: string;
      intraday_pct: number;
      threshold_pct?: number;
    }>;
    qdii_substitutions?: Array<{
      blocked_symbol: string;
      blocked_name?: string;
      substitute_symbol: string;
      substitute_name?: string;
      substitute_premium_pct?: number | null;
    }>;
    r4_aggressive_signal?: {
      data_as_of?: string;
      mode?: string;
      action_type?: string;
      selected?: string[];
      selected_ref_prices?: Record<string, number>;
      blocked_high_premium?: Array<{ symbol: string; name?: string; premium_pct: number }>;
      blocked_intraday_crash?: Array<{ symbol: string; name?: string; intraday_pct: number }>;
    } | null;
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
  satellite_a_events?: V6SatelliteAEvents | null;
  experimental_lab?: V6ExperimentalLab | null;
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
    regime_breakdown_vs_hs300?: Record<
      string,
      Record<string, { months: number; avg_monthly_pct: number; win_rate_pct: number }>
    >;
  } | null;
  stress_audit?: {
    generated_at?: string;
    b1_stress_tests?: Record<string, { cagr_pct: number; mdd_pct: number; sharpe: number; calmar: number }>;
    c3_stress_tests?: Record<string, { cagr_pct: number; mdd_pct: number; sharpe: number; calmar: number; excluded?: string[] }>;
    subperiod_stability?: Record<string, Record<string, { cagr_pct: number; mdd_pct: number; sharpe: number; calmar?: number }>>;
    capital_scaling?: Record<
      string,
      Record<string, { cagr_pct: number; mdd_pct: number; sharpe: number; calmar: number; fee_drag_pct_of_cap?: number }>
    >;
    true_13k_single_account_split?: Record<string, { cagr_pct: number; mdd_pct: number; sharpe: number; calmar: number }>;
  } | null;
  risk_spectrum_audit?: {
    generated_at?: string;
    window?: string;
    n_trials_dsr?: number;
    results?: V6RiskSpectrumRow[];
    tier_deep_audit?: {
      bootstrap_95ci?: Record<
        string,
        {
          cagr_ci95_pct: [number, number];
          sharpe_ci95: [number, number];
          prob_positive_cagr: number;
          prob_beat_512890: number;
          prob_beat_hs300?: number;
        }
      >;
      regime_breakdown_vs_hs300?: Record<
        string,
        Record<string, { months: number; avg_monthly_pct: number; win_rate_pct: number }>
      >;
      stress_and_scaling?: Record<
        string,
        Record<string, { cagr_pct: number; mdd_pct: number; sharpe: number; calmar: number; fee_drag_pct_of_cap?: number }>
      >;
      multi_tier_frontier?: V6TierFrontierRow[];
    };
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
