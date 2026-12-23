// -*- coding: utf-8 -*-
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { UiLanguageProvider } from '../../contexts/UiLanguageContext';

const { get } = vi.hoisted(() => ({
  get: vi.fn(),
}));

vi.mock('../../api/index', () => ({
  default: { get },
}));

function renderPage(node: React.ReactElement) {
  return render(<UiLanguageProvider>{node}</UiLanguageProvider>);
}

const healthResponse = {
  date: '2026-09-07',
  signal: {
    available: true, pit_end: '2026-09-04', age_days: 3, stale: false,
    n_targets: 5, latest_rebalance: '2026-07-01',
  },
  push: { bus_count: 4, holding_related_count: 1, digest_sent: false },
  order_sheet: {
    exists: true, sheet_id: '2026-09-07_x', status: 'pending',
    n_orders: 2, n_holds: 3, n_fills: 0,
    total_buy_value: 1165, total_sell_value: 1280,
  },
  active_signals: { count: 1 },
  anomalies: [],
  healthy: true,
};

const comparisonResponse = {
  rows: [
    {
      trade_date: '2026-09-07', symbol: 'SH113062', direction: 'sell',
      sim_quantity: 10, sim_price: 128, sim_cost: 5.03,
      real_price: 127.8, real_quantity: 10, matched: true,
    },
    {
      trade_date: '2026-09-07', symbol: 'SZ123089', direction: 'buy',
      sim_quantity: 10, sim_price: 116.5, sim_cost: 5.03,
      real_price: null, real_cost: null, matched: false,
    },
  ],
  n_sim: 2, n_matched: 1, n_unmatched: 1,
  avg_price_diff_pct: -0.16,
  comparison_date: '2026-09-07',
};

beforeEach(() => {
  localStorage.setItem('dsa.uiLanguage', 'zh');
  get.mockReset();
});

describe('AssistantHealthPage', () => {
  it('renders five health elements and no anomalies', async () => {
    get.mockResolvedValue({ data: healthResponse });
    const AssistantHealthPage = (await import('../AssistantHealthPage')).default;
    renderPage(<AssistantHealthPage />);
    await waitFor(() => expect(screen.getByText('一切正常')).toBeInTheDocument());
    expect(screen.getByText(/PIT 末端: 2026-09-04/)).toBeInTheDocument();
    expect(screen.getByText('今日推送总线')).toBeInTheDocument();
    expect(screen.getByText('4')).toBeInTheDocument();
    expect(screen.getByText(/pending/)).toBeInTheDocument();
  });

  it('shows anomaly banner when unhealthy', async () => {
    get.mockResolvedValue({
      data: { ...healthResponse, healthy: false,
              anomalies: ['CB 信号数据超 7 天未更新'] },
    });
    const AssistantHealthPage = (await import('../AssistantHealthPage')).default;
    renderPage(<AssistantHealthPage />);
    expect(await screen.findByText('存在需要关注的异常')).toBeInTheDocument();
    expect(screen.getByText('CB 信号数据超 7 天未更新')).toBeInTheDocument();
  });
});

describe('SimulationComparePage', () => {
  it('renders per-trade comparison with priority stats', async () => {
    get.mockResolvedValue({ data: comparisonResponse });
    const SimulationComparePage = (await import('../SimulationComparePage')).default;
    renderPage(<SimulationComparePage />);
    expect(await screen.findByText('模拟笔数')).toBeInTheDocument();
    expect(screen.getByText('SH113062')).toBeInTheDocument();
    expect(screen.getByText('127.8')).toBeInTheDocument();
    expect(screen.getByText('-0.16%')).toBeInTheDocument();
    expect(screen.getByText('未回填')).toBeInTheDocument();
  });

  it('requests assistant endpoints with skipCamelCase and renders full v6 lab panels', async () => {
    const v6LabResponse = {
      paper_tracking: {
        start_date: '2026-12-04',
        latest_date: '2026-12-04',
        trading_days: 1,
        initial_capital: 13000,
        legacy_postclose_fill_dates: ['2026-12-04', '2026-12-09'],
        clean_window: {
          base_date: '2026-12-10',
          latest_date: '2026-12-18',
          trading_days: 7,
          legacy_postclose_fill_dates: ['2026-12-04', '2026-12-09'],
          returns_pct: {
            'E_真13k双仓_B1+C低价': -1.81,
            'C_主板真高股息9M_Top2': -0.57,
            'BENCH_红利低波512890': -0.88,
          },
        },
        sleeves: [
          {
            name: 'R1_保守固收+_债红金',
            risk_tier: 'R1 保守',
            since_date: '2026-12-08',
            nav: 12804.62,
            return_pct: -1.5,
            excess_vs_div_pct: -0.46,
            drawdown_pct: -1.5,
            trades: 3,
            total_fees: 15.0,
            positions: { '511220.SH': { shares: 600 } },
          },
          {
            name: 'E_真13k双仓_B1+C低价',
            since_date: '2026-12-04',
            nav: 12972.3,
            return_pct: -0.21,
            excess_vs_div_pct: -0.08,
            drawdown_pct: -0.21,
            trades: 3,
            total_fees: 15.0,
            positions: { '159985.SZ': { shares: 2900 }, '601838.SH': { shares: 100 } },
          },
          {
            name: 'D_50_50_双引擎(合成)',
            risk_tier: 'R2 稳健',
            since_date: '2026-12-04',
            nav: 12999.23,
            return_pct: -0.01,
            excess_vs_div_pct: 1.01,
            drawdown_pct: -1.2,
            trades: 0,
            total_fees: 0.0,
            positions: { '50%B1+50%C': { shares: 0 } },
          },
        ],
        marks_series: [
          { date: '2026-12-04', returns_pct: { 'E_真13k双仓_B1+C低价': -0.21 } },
        ],
        recent_trades: [
          {
            sleeve: 'E_真13k双仓_B1+C低价',
            date: '2026-12-04',
            side: 'BUY',
            symbol: '601838.SH',
            shares: 100,
            price: 21.3013,
            fee: 5.0,
          },
        ],
      },
      forward_gate: {
        status: 'OBSERVING',
        status_label: '影子期静默观察中',
        trading_days: 1,
        min_days: 60,
        target_days: 120,
        progress_pct: 1.7,
        drawdown_kill_threshold_pct: -20.0,
        underperform_kill_pct: -10.0,
        primary_sleeve: 'E_真13k双仓_B1+C低价',
        primary_return_pct: -0.21,
        primary_excess_vs_div_pct: -0.08,
        primary_drawdown_pct: -0.21,
        worst_tracked_drawdown_pct: -0.21,
        breached_sleeves: [],
        summary: '已累计 1/60 交易日（距最低 3 个月观察期还差 59 日）。',
      },
      r1_drift_status: {
        nav: 12972.44,
        cash_pct: 4.92,
        weights: {
          '511220.SH': { current_pct: 48.1, target_pct: 50.0, drift_pct: -1.9 },
          '512890.SH': { current_pct: 25.0, target_pct: 25.0, drift_pct: 0.0 },
          '518880.SH': { current_pct: 22.0, target_pct: 25.0, drift_pct: -3.0 },
        },
        max_drift_pct: 3.0,
        max_drift_symbol: '518880.SH',
        drift_threshold_pct: 8.0,
        rebalance_due: false,
      },
      tier_risk_monitors: [
        {
          name: 'R1_保守固收+_债红金',
          risk_tier: 'R1 保守',
          role: 'shadow',
          drawdown_pct: -0.2,
          envelope_pct: -12.0,
          utilization_pct: 1.7,
          status: 'OK',
        },
      ],
      b1_signal: {
        data_as_of: '2026-12-04',
        selected: ['159985.SZ'],
        blocked_high_premium: [{ symbol: '513100.SH', name: '纳指ETF国泰', premium_pct: 15.9 }],
        blocked_intraday_crash: [{ symbol: '512480.SH', name: '半导体ETF', intraday_pct: -5.2, threshold_pct: -4.0 }],
        qdii_substitutions: [
          {
            blocked_symbol: '513100.SH',
            substitute_symbol: '513520.SH',
            substitute_name: '日经ETF',
            substitute_premium_pct: 2.63,
          },
        ],
        r4_aggressive_signal: {
          data_as_of: '2026-12-04',
          mode: 'INVEST',
          action_type: 'BUY_NEW',
          selected: ['588000.SH'],
          selected_ref_prices: { '588000.SH': 1.448 },
        },
      },
      c_signal: {
        rebalance_ym: '202612',
        selected_details: [
          { symbol: '601838.SH', name: '成都银行', industry: '银行', dv_ttm_pct: 6.75, pe_ttm: 6.46, mom_pct: 39.21 },
        ],
      },
      satellite_a_events: {
        state_available: true,
        last_scan_at: '2026-12-06 10:30:00',
        seen_count: 22,
        total_recent: 2,
        main_board_count: 1,
        arbitrage_count: 1,
        events: [
          {
            fingerprint: '600491:a',
            code: '600491',
            name: 'ST龙元',
            title: '以3.10元/股要约收购公告',
            notice_date: '20261206',
            url: 'https://example.com/1',
            keyword: '要约收购',
            signal_class: 'arbitrage',
            spread_pct: 8.77,
            main_board_eligible: true,
          },
          {
            fingerprint: '688496:b',
            code: '688496',
            name: '科创样例',
            title: '现金选择权公告',
            notice_date: '20261205',
            url: 'https://example.com/2',
            keyword: '现金选择权',
            signal_class: 'unknown',
            spread_pct: null,
            main_board_eligible: false,
          },
        ],
      },
      experimental_lab: {
        isolated_from_core_gate: true,
        start_date: '2026-12-14',
        latest_date: '2026-12-14',
        trading_days: 1,
        initial_capital: 13000,
        sleeves: [
          {
            name: 'V1-E_深度净现金_6M动量',
            role: 'value_candidate',
            nav: 12980.5,
            return_pct: -0.15,
            drawdown_pct: -0.15,
            trades: 2,
            total_fees: 10.0,
            positions: { '600694.SH': { shares: 400 }, '600987.SH': { shares: 900 } },
            attribution_counts: { quarterly_rebalance: 1 },
          },
          {
            name: 'SW-B1_市场宽度极恐慌抄底',
            role: 'panic_swing_candidate',
            nav: 13000.0,
            return_pct: 0.0,
            drawdown_pct: 0.0,
            trades: 0,
            total_fees: 0.0,
            positions: {},
            attribution_counts: { breadth_recovery: 1 },
          },
          {
            name: 'T1-A_20日放量突破_ATR止损',
            role: 'aggressive_control',
            nav: 13000.0,
            return_pct: 0.0,
            drawdown_pct: 0.0,
            trades: 0,
            total_fees: 0.0,
            positions: {},
            attribution_counts: { hard_stop: 1 },
          },
        ],
        signal: {
          data_as_of: '2026-12-11',
          v1_e: {
            rebalance_quarter: '2026Q4',
            selected: ['600694.SH', '600987.SH'],
            selected_details: [
              {
                symbol: '600694.SH',
                name: '大商股份',
                industry: '百货',
                close: 15.36,
                pe_ttm: 12.9,
                pb: 0.65,
                net_cash_ratio_pct: 53.22,
                fcf_yield_pct: 6.38,
              },
            ],
          },
          v1_d: {
            rebalance_quarter: '2026Q4',
            selected: ['600894.SH'],
            selected_details: [
              {
                symbol: '600894.SH',
                name: '广日股份',
                industry: '运输设备',
                close: 7.66,
                pe_ttm: 11.23,
                pb: 0.74,
                net_cash_ratio_pct: 61.24,
                fcf_yield_pct: 2.36,
              },
            ],
          },
          sw_b1: {
            role: 'panic_swing_candidate',
            breadth_ma20_pct: 40.02,
            panic_threshold_pct: 12.0,
            recovery_threshold_pct: 45.0,
            panic_open: false,
            breadth_recovered: false,
            safe_pool_size: 220,
            panic_candidates: [],
          },
          t1_a: {
            role: 'experimental_control',
            regime_open: false,
            csi300_close: 3989.75,
            csi300_ma60: 4152.01,
            breakout_candidates: [],
          },
        },
        audit_available: true,
      },
      direction_comparison: {
        dsr_n_trials: 17,
        strategies: {
          '方向B1: 跨资产ETF(Score/Vol Top1)': {
            cagr_pct: 26.23, mdd_pct: -15.45, sharpe: 1.11, calmar: 1.7,
            dsr_prob: 0.922, worst_year_pct: 2.1, pos_years: '8/8', verdict: '推荐主引擎',
          },
        },
      },
      walk_forward_audit: {
        walk_forward_oos_2020_2026: {
          B1_WF_OOS: { cagr_pct: 25.53, mdd_pct: -16.29, sharpe: 1.08 },
          C_WF_OOS: { cagr_pct: 35.28, mdd_pct: -25.6, sharpe: 1.15 },
          D_50_50_WF_OOS: { cagr_pct: 32.28, mdd_pct: -13.49, sharpe: 1.49 },
        },
        block_bootstrap_95ci_2019_2026: {
          D_50_50_WF_OOS: { cagr_ci95_pct: [16.81, 50.83], sharpe_ci95: [0.93, 2.12], prob_beat_512890: 0.99 },
        },
        regime_breakdown_vs_hs300: {
          C3_HighDiv9M: {
            'bear_months(HS300<-2%)': { months: 29, avg_monthly_pct: 4.08, win_rate_pct: 69.0 },
          },
        },
      },
      stress_audit: {
        b1_stress_tests: {
          sub_513520_no_513100: { cagr_pct: 17.44, mdd_pct: -27.14, sharpe: 0.76, calmar: 0.64 },
        },
        c3_stress_tests: {
          leave_top5_out: { cagr_pct: 24.86, mdd_pct: -29.39, sharpe: 0.94, calmar: 0.85 },
        },
        subperiod_stability: {
          D_50_50_Blend: {
            '2019_2022': { cagr_pct: 23.31, mdd_pct: -9.15, sharpe: 1.18 },
            '2023_2026': { cagr_pct: 35.0, mdd_pct: -6.81, sharpe: 1.67 },
          },
        },
        capital_scaling: {
          cap_13000: {
            B1: { cagr_pct: 26.23, mdd_pct: -15.45, sharpe: 1.11, calmar: 1.7, fee_drag_pct_of_cap: 16.02 },
            C3: { cagr_pct: 28.65, mdd_pct: -15.44, sharpe: 1.08, calmar: 1.86, fee_drag_pct_of_cap: 14.14 },
            D_50_50: { cagr_pct: 29.14, mdd_pct: -9.15, sharpe: 1.43, calmar: 3.19 },
          },
        },
        true_13k_single_account_split: {
          split_13k_6500b1_6500c_top2_px28: { cagr_pct: 28.08, mdd_pct: -11.81, sharpe: 1.4, calmar: 2.38 },
        },
      },
      risk_spectrum_audit: {
        window: '2019-01 ~ 2026-12',
        n_trials_dsr: 28,
        results: [
          {
            key: 'R1_固收+迷你全天候',
            tier: 'R1 保守防御',
            label: '50%城投债511220 + 25%红利低波 + 25%黄金',
            cagr_pct: 8.56,
            mdd_pct: -8.63,
            sharpe: 1.43,
            calmar: 0.99,
            dsr: 0.972,
            cagr_2019_2022_pct: 7.68,
            cagr_2023_2026_pct: 9.43,
            corr_b1: 0.06,
            corr_c3: -0.02,
            total_trades: 11,
            total_fee: 55,
            verdict: 'PASS',
          },
          {
            key: 'R5_A',
            tier: 'R5 激进个股',
            label: 'R5-A 质量成长+52周新高动量 Top-2 (纯多头)',
            cagr_pct: -10.6,
            mdd_pct: -89.3,
            sharpe: -0.06,
            calmar: -0.12,
            dsr: 0.014,
            cagr_2019_2022_pct: 5.5,
            cagr_2023_2026_pct: -23.97,
            leave_top3_cagr_pct: -17.04,
            corr_b1: 0.1,
            corr_c3: 0.13,
            total_trades: 258,
            total_fee: 2287,
            verdict: 'FAIL',
          },
        ],
        tier_deep_audit: {
          bootstrap_95ci: {
            'R1_固收+迷你全天候': {
              cagr_ci95_pct: [4.2, 13.1],
              sharpe_ci95: [0.65, 2.3],
              prob_positive_cagr: 0.998,
              prob_beat_512890: 0.31,
              prob_beat_hs300: 0.72,
            },
          },
          regime_breakdown_vs_hs300: {
            'R1_固收+迷你全天候': {
              'bear_months(HS300<-2%)': { months: 29, avg_monthly_pct: 0.45, win_rate_pct: 62.0 },
              'flat_months(-2%~+2%)': { months: 35, avg_monthly_pct: 0.71, win_rate_pct: 71.0 },
              'bull_months(HS300>+2%)': { months: 30, avg_monthly_pct: 0.92, win_rate_pct: 73.0 },
            },
          },
          stress_and_scaling: {
            'R1_固收+迷你全天候': {
              slippage_3x_0_6pct: { cagr_pct: 8.48, mdd_pct: -8.65, sharpe: 1.41, calmar: 0.98 },
              cap_50k: { cagr_pct: 8.85, mdd_pct: -8.4, sharpe: 1.49, calmar: 1.05 },
            },
          },
          multi_tier_frontier: [
            {
              key: 'R1_50_D_50',
              tier: 'R1.5 低波均衡',
              label: '50% R1 + 50% D双引擎(25%B1+25%C3)',
              cagr_pct: 19.1,
              mdd_pct: -5.4,
              sharpe: 1.88,
              calmar: 3.54,
              cagr_2019_2022_pct: 15.8,
              cagr_2023_2026_pct: 22.5,
            },
          ],
        },
      },
    };
    get.mockImplementation((url: string) => {
      if (url.includes('/v6-lab')) {
        return Promise.resolve({ data: v6LabResponse });
      }
      return Promise.resolve({ data: comparisonResponse });
    });

    const SimulationComparePage = (await import('../SimulationComparePage')).default;
    renderPage(<SimulationComparePage />);

    // 核心回归防线：assistantApi 必须显式传 skipCamelCase: true，防止动态中文/代码键被破坏
    await waitFor(() => {
      expect(get).toHaveBeenCalledWith('/api/v1/assistant/v6-lab', { skipCamelCase: true });
      expect(get).toHaveBeenCalledWith('/api/v1/assistant/comparison', { skipCamelCase: true });
    });

    // 晋级门禁、6 赛道、B1 替补、C3 行业、卫星 A 主板/非主板徽标、牛熊互补与资金扩展均正常渲染
    expect(await screen.findByText(/晋级准入与熔断门禁/)).toBeInTheDocument();
    expect(screen.getByText(/观察进度 1 \/ 60 交易日/)).toBeInTheDocument();
    expect(screen.getByText(/日经ETF\(513520\.SH \+2\.63%\)/)).toBeInTheDocument();
    expect(screen.getByText(/半导体ETF\(512480\.SH -5\.20%\)/)).toBeInTheDocument();
    expect(screen.getByText(/R4 激进进攻 ETF（对照）：/)).toBeInTheDocument();
    expect(screen.getByText('588000.SH')).toBeInTheDocument();
    expect(screen.getByText(/成都银行 \(601838\.SH · 银行\)/)).toBeInTheDocument();
    expect(screen.getByText('主板可参与')).toBeInTheDocument();
    expect(screen.getByText('非主板/无权限')).toBeInTheDocument();
    expect(screen.getByText('锁定价差 +8.77%')).toBeInTheDocument();
    expect(screen.getByText(/\+4\.08% \(69%\)/)).toBeInTheDocument();
    expect(screen.getByText('¥1.3 万 (当前)')).toBeInTheDocument();
    expect(screen.getByText(/多风险档位 8 年预注册横评与证伪结论/)).toBeInTheDocument();
    expect(screen.getByText('50%城投债511220 + 25%红利低波 + 25%黄金')).toBeInTheDocument();
    expect(screen.getByText('PASS')).toBeInTheDocument();
    expect(screen.getByText('FAIL')).toBeInTheDocument();
    expect(screen.getByText(/R1保守固收\+ 回撤 -0\.2% \/ 包络 -12%/)).toBeInTheDocument();
    expect(screen.getByText(/3\.00% \(518880\.SH\)/)).toBeInTheDocument();
    expect(screen.getByText(/R5-E 单票高息 Top-1：/)).toBeInTheDocument();
    expect(screen.getByText(/R1 \/ R4 \/ R5-E 机构级深度体检/)).toBeInTheDocument();
    expect(screen.getByText(/跨档位风险收益前沿/)).toBeInTheDocument();
    expect(screen.getByText('50% R1 + 50% D双引擎(25%B1+25%C3)')).toBeInTheDocument();

    // 物理隔离纯个股实验观察轨（V1-E / V1-D / SW-B1 / T1-A）与归因徽标均正常渲染
    expect(screen.getByText(/纯个股实验观察轨（V1-E \/ V1-D \/ SW-B1 \/ T1-A）/)).toBeInTheDocument();
    expect(screen.getByText('独立台账 · 不入核心门禁')).toBeInTheDocument();
    expect(screen.getByText('V1-E_深度净现金_6M动量')).toBeInTheDocument();
    expect(screen.getByText('SW-B1_市场宽度极恐慌抄底')).toBeInTheDocument();
    expect(screen.getByText('恐慌波段')).toBeInTheDocument();
    expect(screen.getByText('宽度修复×1')).toBeInTheDocument();
    expect(screen.getByText('40.0%')).toBeInTheDocument();
    expect(screen.getByText(/安全池 220 只/)).toBeInTheDocument();
    expect(screen.getByText('常态空仓休眠')).toBeInTheDocument();
    expect(screen.getByText('硬止损×1')).toBeInTheDocument();
    expect(screen.getByText(/大商股份 \(600694\.SH · 百货\)/)).toBeInTheDocument();
    expect(screen.getByText(/广日股份 \(600894\.SH · 运输设备\)/)).toBeInTheDocument();
    expect(screen.getByText('关闸空仓防守')).toBeInTheDocument();

    // 晚建仓赛道起算徽标、合成赛道零份数去 ×0 与同起跑线零前视窗口均正常渲染
    expect(screen.getByText('12-08 起')).toBeInTheDocument();
    expect(screen.getByText('50%B1+50%C')).toBeInTheDocument();
    expect(screen.queryByText('50%B1+50%C×0')).not.toBeInTheDocument();
    expect(screen.getByText(/同起跑线零前视窗口（2026-12-10 → 2026-12-18/)).toBeInTheDocument();
    expect(screen.getByText('C真高股息 -0.57%')).toBeInTheDocument();

    // 可展开虚拟成交流水
    fireEvent.click(screen.getByText(/展开最近 1 笔虚拟成交/));
    expect(screen.getByText('21.3013')).toBeInTheDocument();
  });
});

describe('SignalStatsPage', () => {
  it('renders stats cards', async () => {
    get.mockResolvedValue({
      data: {
        engine_version: 'v1', total: 12, completed: 10, unable: 2,
        hit: 6, miss: 3, neutral: 1, hit_rate_pct: 60.0,
        avg_stock_return_pct: 1.25, unable_reasons: {},
      },
    });
    const SignalStatsPage = (await import('../SignalStatsPage')).default;
    renderPage(<SignalStatsPage />);
    expect(await screen.findByText('信号总数')).toBeInTheDocument();
    expect(screen.getByText('60.0%')).toBeInTheDocument();
    expect(screen.getByText('1.25%')).toBeInTheDocument();
  });
});
