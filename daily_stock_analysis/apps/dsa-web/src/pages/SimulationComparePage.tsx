import { useEffect, useState } from 'react';
import { RefreshCw } from 'lucide-react';
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  assistantApi,
  type SimulationComparison,
  type V6LabSnapshot,
} from '../api/assistant';
import { parseApiError, type ParsedApiError } from '../api/error';
import { ApiErrorAlert, AppPage, Card, PageHeader, StatCard } from '../components/common';
import { useUiLanguage } from '../contexts/UiLanguageContext';

function buildParsedError(error: unknown): ParsedApiError {
  return parseApiError(error);
}

function fmtSignedPct(v: number | undefined | null): string {
  if (typeof v !== 'number' || !Number.isFinite(v)) return '-';
  return `${v >= 0 ? '+' : ''}${v.toFixed(2)}%`;
}

const STRESS_LABELS: Record<string, string> = {
  baseline_open_0_2pct: '基线 (开盘 0.2% 滑点)',
  'baseline_open_0.2pct': '基线 (开盘 0.2% 滑点)',
  exec_t1_close_delay: '延迟 T+1 收盘成交',
  'slippage_3x_0.6pct': '3× 滑点 (往返 0.6%)',
  no_nasdaq_513100: '剔除纳指 513100',
  sub_513520_no_513100: '纳指受阻 → 日经 513520 替补',
  no_gold_518880: '剔除黄金 518880',
  no_nasdaq_and_gold: '同时剔除纳指+黄金',
  baseline_9m_indcap1: '基线 (9M 单行业≤1)',
  leave_top3_out: '永久封禁前 3 大盈利股',
  leave_top5_out: '永久封禁前 5 大盈利股',
  ablation_dv_only_no_mom: '关闭动量 (仅高股息)',
  single_13k_b1: '单引擎 100% B1 (¥13k)',
  single_13k_c3_top2: '单引擎 100% C3 Top2 (¥13k)',
  split_13k_6500b1_6500c_top1: '真 ¥13k 双仓 (6.5k B1 + 6.5k C Top1)',
  split_13k_6500b1_6500c_top2_px28: '真 ¥13k 双仓 (6.5k B1 + 6.5k C Top2 ≤28元)',
  scaled_26k_13kb1_13kc_top2: '扩容 ¥26k 双仓 (13k B1 + 13k C Top2)',
};

const REGIME_STRATEGY_LABELS: Record<string, string> = {
  BENCH_512890: '红利低波基准 (512890)',
  B1_ScoreVol: '主引擎 B1 (跨资产 ETF)',
  C3_HighDiv9M: '副引擎 C3 (主板真高股息)',
  D_50_50_WF_OOS: '双引擎 50/50 (WF OOS)',
  D_50_50_Blend: '双引擎 50/50 组合',
};

const CAPITAL_TIER_LABELS: Record<string, string> = {
  cap_13000: '¥1.3 万 (当前)',
  cap_50000: '¥5 万',
  cap_200000: '¥20 万',
};

const EXP_ROLE_LABELS: Record<string, string> = {
  value_candidate: '价值主选',
  value_ab_control: '左侧对照',
  panic_swing_candidate: '恐慌波段',
  aggressive_control: '激进对照',
};

const EXP_ATTR_LABELS: Record<string, string> = {
  quarterly_rebalance: '季频换仓',
  hard_stop: '硬止损',
  atr_trailing_stop: 'ATR追踪止损',
  breadth_recovery: '宽度修复',
  ma20_rebound: '反抽MA20',
  time_stop: '时间止损',
  limit_up_or_gap_skipped: '高开/涨停跳过',
  limit_down_blocked: '跌停锁死',
};

const SLEEVE_CHART_SERIES: Array<{ key: string; label: string; color: string; dashed?: boolean }> = [
  { key: 'R1_保守固收+_债红金', label: 'R1保守固收+', color: '#14b8a6' },
  { key: 'E_真13k双仓_B1+C低价', label: 'R2真13k双仓', color: '#0ea5e9' },
  { key: 'D_50_50_双引擎(合成)', label: 'R2 50/50合成', color: '#8b5cf6' },
  { key: 'B1_跨资产ETF_VolAdj', label: 'R3 B1跨资产', color: '#10b981' },
  { key: 'C_主板真高股息9M_Top2', label: 'R3 C高股息', color: '#f59e0b' },
  { key: 'R4_激进进攻ETF(对照)', label: 'R4激进ETF', color: '#f97316' },
  { key: 'R5_激进高息单吊_Top1', label: 'R5激进单吊', color: '#ef4444' },
  { key: 'BENCH_红利低波512890', label: '红利低波', color: '#64748b', dashed: true },
  { key: 'BENCH_沪深300_510300', label: '沪深300', color: '#94a3b8', dashed: true },
];

export default function SimulationComparePage() {
  const { t } = useUiLanguage();
  const [comparison, setComparison] = useState<SimulationComparison | null>(null);
  const [v6Lab, setV6Lab] = useState<V6LabSnapshot | null>(null);
  const [error, setError] = useState<ParsedApiError | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [showPaperTrades, setShowPaperTrades] = useState(false);

  const load = async () => {
    setRefreshing(true);
    setError(null);
    try {
      const [cmpRes, labRes] = await Promise.allSettled([
        assistantApi.getComparison(),
        assistantApi.getV6Lab(),
      ]);
      if (cmpRes.status === 'fulfilled') {
        setComparison(cmpRes.value.data as unknown as SimulationComparison);
      } else {
        setError(buildParsedError(cmpRes.reason));
      }
      if (labRes.status === 'fulfilled') {
        setV6Lab(labRes.value.data);
      }
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  const paper = v6Lab?.paper_tracking ?? null;
  const forwardGate = v6Lab?.forward_gate ?? null;
  const r1Drift = v6Lab?.r1_drift_status ?? null;
  const tierMonitors = v6Lab?.tier_risk_monitors ?? [];
  const b1Sig = v6Lab?.b1_signal ?? null;
  const cSig = v6Lab?.c_signal ?? null;
  const satA = v6Lab?.satellite_a_events ?? null;
  const expLab = v6Lab?.experimental_lab ?? null;
  const dirRows = Object.entries(v6Lab?.direction_comparison?.strategies ?? {});
  const wfOos = v6Lab?.walk_forward_audit?.walk_forward_oos_2020_2026 ?? null;
  const bootCi = v6Lab?.walk_forward_audit?.block_bootstrap_95ci_2019_2026 ?? null;
  const regimeBreakdown = v6Lab?.walk_forward_audit?.regime_breakdown_vs_hs300 ?? null;
  const subperiodStability = v6Lab?.stress_audit?.subperiod_stability ?? null;
  const capitalScaling = v6Lab?.stress_audit?.capital_scaling ?? null;
  const riskSpectrumRows = v6Lab?.risk_spectrum_audit?.results ?? [];
  const tierDeepAudit = v6Lab?.risk_spectrum_audit?.tier_deep_audit ?? null;
  const tierFrontierRows = tierDeepAudit?.multi_tier_frontier ?? [];
  const marksSeries = paper?.marks_series ?? [];
  const recentTrades = paper?.recent_trades ?? [];
  const chartData = marksSeries.map((pt) => ({
    date: pt.date,
    ...pt.returns_pct,
  }));

  return (
    <AppPage>
      <PageHeader
        title={t('assistant.compare.title')}
        description={t('assistant.compare.description')}
        actions={
          <button
            type="button"
            onClick={() => void load()}
            className="inline-flex items-center gap-1 rounded-md border px-3 py-1.5 text-sm hover:bg-muted"
          >
            <RefreshCw className={`h-4 w-4 ${refreshing ? 'animate-spin' : ''}`} />
            {t('assistant.compare.refresh')}
          </button>
        }
      />
      {error ? <ApiErrorAlert error={error} /> : null}
      {loading ? <Card className="p-6 text-sm text-muted-foreground">加载中…</Card> : null}

      {/* v6.0 零实仓策略验证实验室：四赛道前向纸面 + 双引擎信号 + 六方向 DSR/WF 对比 */}
      {v6Lab ? (
        <div className="mb-6 space-y-4">
          {paper ? (
            <Card className="overflow-x-auto p-4">
              <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
                <h2 className="text-base font-semibold">
                  v6.0 前向纸面验证（{paper.sleeves.length} 赛道 · {paper.start_date ?? '-'} → {paper.latest_date ?? '-'} · {paper.trading_days} 交易日）
                </h2>
                <span className="text-xs text-muted-foreground">
                  每赛道 ¥{paper.initial_capital.toLocaleString()} · 华泰不免五最低 ¥5 + 印花税 + 0.2% 滑点
                </span>
              </div>
              {forwardGate ? (
                <div
                  className={
                    forwardGate.status === 'KILL_ALERT'
                      ? 'mb-3 rounded-md border border-rose-500/40 bg-rose-500/10 p-3 text-xs'
                      : forwardGate.status === 'READY_FOR_REVIEW'
                        ? 'mb-3 rounded-md border border-emerald-500/40 bg-emerald-500/10 p-3 text-xs'
                        : 'mb-3 rounded-md border bg-muted/40 p-3 text-xs'
                  }
                >
                  <div className="mb-1.5 flex flex-wrap items-center justify-between gap-2">
                    <span className="font-semibold">
                      晋级准入与熔断门禁（shadow → active）：{forwardGate.status_label}
                    </span>
                    <span className="text-muted-foreground">
                      观察进度 {forwardGate.trading_days} / {forwardGate.min_days} 交易日（{forwardGate.progress_pct.toFixed(1)}% · 完整目标 {forwardGate.target_days} 日）
                    </span>
                  </div>
                  <div className="mb-1.5 h-1.5 w-full overflow-hidden rounded-full bg-muted">
                    <div
                      className={
                        forwardGate.status === 'KILL_ALERT'
                          ? 'h-full bg-rose-500'
                          : forwardGate.status === 'READY_FOR_REVIEW'
                            ? 'h-full bg-emerald-500'
                            : 'h-full bg-sky-500'
                      }
                      style={{ width: `${Math.max(2, Math.min(100, forwardGate.progress_pct))}%` }}
                    />
                  </div>
                  <p className="text-muted-foreground">{forwardGate.summary}</p>
                  {tierMonitors.length > 0 ? (
                    <div className="mt-2 flex flex-wrap gap-1.5 border-t pt-2">
                      {tierMonitors.map((tm) => {
                        const shortName =
                          SLEEVE_CHART_SERIES.find((s) => s.key === tm.name)?.label ?? tm.risk_tier;
                        return (
                          <span
                            key={tm.name}
                            className={
                              tm.status === 'BREACH'
                                ? 'rounded bg-rose-500/15 px-1.5 py-0.5 text-[11px] text-rose-600 dark:text-rose-400'
                                : tm.status === 'WARN'
                                  ? 'rounded bg-amber-500/15 px-1.5 py-0.5 text-[11px] text-amber-600 dark:text-amber-400'
                                  : 'rounded bg-background/80 px-1.5 py-0.5 text-[11px] text-muted-foreground'
                            }
                          >
                            {shortName} 回撤 {tm.drawdown_pct.toFixed(1)}% / 包络 {tm.envelope_pct.toFixed(0)}%
                          </span>
                        );
                      })}
                    </div>
                  ) : null}
                </div>
              ) : null}
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b text-left text-muted-foreground">
                    <th className="py-2 pr-3">验证赛道</th>
                    <th className="py-2 pr-3 text-right">最新净值</th>
                    <th className="py-2 pr-3 text-right">累计收益</th>
                    <th className="py-2 pr-3 text-right">超额红利低波</th>
                    <th className="py-2 pr-3 text-right">当前回撤</th>
                    <th className="py-2 pr-3 text-right">交易 / 税费</th>
                    <th className="py-2">当前虚拟持仓</th>
                  </tr>
                </thead>
                <tbody>
                  {paper.sleeves.map((sl) => {
                    const holds = Object.entries(sl.positions || {})
                      .map(([sym, p]) => (p.shares > 0 ? `${sym}×${p.shares}` : sym))
                      .join(', ');
                    const lateStartTag =
                      sl.since_date && paper.start_date && sl.since_date !== paper.start_date
                        ? `${sl.since_date.slice(5)} 起`
                        : null;
                    return (
                      <tr key={sl.name} className="border-b last:border-0">
                        <td className="py-2 pr-3 font-medium">
                          {sl.risk_tier ? (
                            <span
                              className={
                                sl.risk_tier.startsWith('R1')
                                  ? 'mr-1.5 inline-block rounded bg-teal-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-teal-600 dark:text-teal-400'
                                  : sl.risk_tier.startsWith('R4') || sl.risk_tier.startsWith('R5')
                                    ? 'mr-1.5 inline-block rounded bg-rose-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-rose-600 dark:text-rose-400'
                                    : sl.risk_tier.startsWith('R0')
                                      ? 'mr-1.5 inline-block rounded bg-muted px-1.5 py-0.5 text-[10px] font-medium text-muted-foreground'
                                      : 'mr-1.5 inline-block rounded bg-sky-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-sky-600 dark:text-sky-400'
                              }
                            >
                              {sl.risk_tier}
                            </span>
                          ) : null}
                          {sl.name}
                          {lateStartTag ? (
                            <span className="ml-1.5 rounded bg-muted px-1 py-0.5 text-[10px] font-normal text-muted-foreground">
                              {lateStartTag}
                            </span>
                          ) : null}
                        </td>
                        <td className="py-2 pr-3 text-right">¥{sl.nav.toLocaleString(undefined, { minimumFractionDigits: 2 })}</td>
                        <td className="py-2 pr-3 text-right">{fmtSignedPct(sl.return_pct)}</td>
                        <td className="py-2 pr-3 text-right">{fmtSignedPct(sl.excess_vs_div_pct)}</td>
                        <td className="py-2 pr-3 text-right">{sl.drawdown_pct.toFixed(2)}%</td>
                        <td className="py-2 pr-3 text-right">{sl.trades}笔 / ¥{sl.total_fees.toFixed(1)}</td>
                        <td className="py-2 text-xs text-muted-foreground">{holds || '空仓现金'}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
              {paper.clean_window && paper.clean_window.returns_pct ? (
                <div className="mt-2.5 flex flex-wrap items-center gap-x-2 gap-y-1 rounded-md bg-muted/40 px-2.5 py-1.5 text-xs">
                  <span className="font-medium text-foreground">
                    同起跑线零前视窗口（{paper.clean_window.base_date} → {paper.clean_window.latest_date}，剔除护栏前{' '}
                    {(paper.clean_window.legacy_postclose_fill_dates || []).length} 次盘后补单）：
                  </span>
                  {(
                    [
                      ['E真13k', 'E_真13k双仓_B1+C低价'],
                      ['D双引擎', 'D_50_50_双引擎(合成)'],
                      ['B1跨资产', 'B1_跨资产ETF_VolAdj'],
                      ['C真高股息', 'C_主板真高股息9M_Top2'],
                      ['R1固收+', 'R1_保守固收+_债红金'],
                      ['红利512890', 'BENCH_红利低波512890'],
                    ] as const
                  )
                    .filter(([, fullKey]) => typeof paper.clean_window?.returns_pct[fullKey] === 'number')
                    .map(([shortLabel, fullKey]) => (
                      <span key={fullKey} className="rounded bg-background/90 px-1.5 py-0.5 text-[11px] text-muted-foreground">
                        {shortLabel} {fmtSignedPct(paper.clean_window!.returns_pct[fullKey])}
                      </span>
                    ))}
                </div>
              ) : null}
              {chartData.length >= 2 ? (
                <div className="mt-4 border-t pt-3">
                  <div className="mb-2 flex items-baseline justify-between">
                    <span className="text-xs font-semibold">前向累计收益走势（%）</span>
                    <span className="text-xs text-muted-foreground">虚线为被动基准 · 实线为主动 / 组合赛道</span>
                  </div>
                  <div className="h-56 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <LineChart data={chartData} margin={{ top: 6, right: 12, left: -12, bottom: 0 }}>
                        <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.25} />
                        <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                        <YAxis tick={{ fontSize: 11 }} tickFormatter={(v: number) => `${v}%`} />
                        <Tooltip formatter={(value) => (typeof value === 'number' ? `${value >= 0 ? '+' : ''}${value.toFixed(2)}%` : '-')} />
                        <Legend wrapperStyle={{ fontSize: 11 }} />
                        {SLEEVE_CHART_SERIES.map((s) => (
                          <Line
                            key={s.key}
                            type="monotone"
                            dataKey={s.key}
                            name={s.label}
                            stroke={s.color}
                            strokeWidth={s.dashed ? 1.5 : 2}
                            strokeDasharray={s.dashed ? '4 4' : undefined}
                            dot={false}
                            connectNulls
                          />
                        ))}
                      </LineChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              ) : (
                <p className="mt-3 border-t pt-2 text-xs text-muted-foreground">
                  前向净值曲线将在累计 ≥ 2 个交易日后自动绘制（当前已建账第 {chartData.length} 个交易日，工作日 14:25 自动静默更新）。
                </p>
              )}
              {recentTrades.length > 0 ? (
                <div className="mt-3 border-t pt-2">
                  <button
                    type="button"
                    onClick={() => setShowPaperTrades((prev) => !prev)}
                    className="text-xs font-medium text-primary hover:underline"
                  >
                    {showPaperTrades ? '收起' : '展开'}最近 {recentTrades.length} 笔虚拟成交 / 分红流水
                  </button>
                  {showPaperTrades ? (
                    <div className="mt-2 overflow-x-auto">
                      <table className="w-full text-xs">
                        <thead>
                          <tr className="border-b text-left text-muted-foreground">
                            <th className="py-1 pr-2">日期</th>
                            <th className="py-1 pr-2">赛道</th>
                            <th className="py-1 pr-2">方向</th>
                            <th className="py-1 pr-2">标的</th>
                            <th className="py-1 pr-2 text-right">股数</th>
                            <th className="py-1 pr-2 text-right">成交价</th>
                            <th className="py-1 text-right">税费</th>
                          </tr>
                        </thead>
                        <tbody>
                          {recentTrades.map((tr, idx) => (
                            <tr key={`${tr.date}-${tr.sleeve}-${tr.symbol}-${idx}`} className="border-b last:border-0">
                              <td className="py-1 pr-2 whitespace-nowrap text-muted-foreground">{tr.date}</td>
                              <td className="py-1 pr-2 whitespace-nowrap">{tr.sleeve}</td>
                              <td className="py-1 pr-2 font-medium">{tr.side}</td>
                              <td className="py-1 pr-2">{tr.symbol}</td>
                              <td className="py-1 pr-2 text-right">{tr.shares}</td>
                              <td className="py-1 pr-2 text-right">{tr.price.toFixed(4)}</td>
                              <td className="py-1 text-right">¥{tr.fee.toFixed(2)}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  ) : null}
                </div>
              ) : null}
            </Card>
          ) : null}

          <div className="grid gap-4 md:grid-cols-2">
            {b1Sig ? (
              <Card className="p-4 text-sm">
                <div className="mb-2 flex items-center justify-between">
                  <span className="font-semibold">主引擎 B1：跨资产 ETF（Score/Vol）</span>
                  <span className="text-xs text-muted-foreground">截至 {b1Sig.data_as_of ?? '-'}</span>
                </div>
                <p className="text-muted-foreground">
                  当前入选：
                  <span className="font-medium text-foreground">
                    {(b1Sig.selected && b1Sig.selected.length > 0) ? b1Sig.selected.join(', ') : '空仓防守'}
                  </span>
                </p>
                {b1Sig.blocked_high_premium && b1Sig.blocked_high_premium.length > 0 ? (
                  <p className="mt-1 text-xs text-amber-600 dark:text-amber-400">
                    已自动拦截高溢价（&gt;5%）：
                    {b1Sig.blocked_high_premium
                      .map((b) => `${b.name ?? b.symbol}(${b.symbol} +${b.premium_pct.toFixed(2)}%)`)
                      .join('、')}
                  </p>
                ) : null}
                {b1Sig.blocked_intraday_crash && b1Sig.blocked_intraday_crash.length > 0 ? (
                  <p className="mt-1 text-xs text-rose-600 dark:text-rose-400">
                    已自动拦截盘中急跌（≤-4%）：
                    {b1Sig.blocked_intraday_crash
                      .map((b) => `${b.name ?? b.symbol}(${b.symbol} ${b.intraday_pct.toFixed(2)}%)`)
                      .join('、')}
                  </p>
                ) : null}
                {b1Sig.qdii_substitutions && b1Sig.qdii_substitutions.length > 0 ? (
                  <p className="mt-1 text-xs text-sky-600 dark:text-sky-400">
                    已启用低溢价替补：
                    {b1Sig.qdii_substitutions
                      .map((s) => `${s.blocked_symbol} → ${s.substitute_name ?? s.substitute_symbol}(${s.substitute_symbol}${typeof s.substitute_premium_pct === 'number' ? ` ${s.substitute_premium_pct >= 0 ? '+' : ''}${s.substitute_premium_pct.toFixed(2)}%` : ''})`)
                      .join('、')}
                  </p>
                ) : null}
                {b1Sig.r4_aggressive_signal ? (
                  <p className="mt-1.5 border-t pt-1.5 text-xs text-muted-foreground">
                    R4 激进进攻 ETF（对照）：
                    <span className="font-medium text-foreground">
                      {(b1Sig.r4_aggressive_signal.selected && b1Sig.r4_aggressive_signal.selected.length > 0)
                        ? b1Sig.r4_aggressive_signal.selected.join(', ')
                        : '空仓防守'}
                    </span>
                  </p>
                ) : null}
              </Card>
            ) : null}

            {cSig ? (
              <Card className="p-4 text-sm">
                <div className="mb-2 flex items-center justify-between">
                  <span className="font-semibold">副引擎 C：主板真高股息 + 9M 动量（单行业≤1）</span>
                  <span className="text-xs text-muted-foreground">月度 {cSig.rebalance_ym ?? '-'}</span>
                </div>
                <div className="space-y-1">
                  {(cSig.selected_details ?? []).map((item) => (
                    <div key={item.symbol} className="flex items-center justify-between text-xs">
                      <span className="font-medium">
                        {item.name} ({item.symbol}{item.industry ? ` · ${item.industry}` : ''})
                      </span>
                      <span className="text-muted-foreground">
                        股息 {item.dv_ttm_pct}% · PE {item.pe_ttm} · 9M {fmtSignedPct(item.mom_pct)}
                      </span>
                    </div>
                  ))}
                  {(!cSig.selected_details || cSig.selected_details.length === 0) ? (
                    <span className="text-xs text-muted-foreground">暂无入选标的</span>
                  ) : (
                    <p className="mt-1.5 border-t pt-1.5 text-xs text-muted-foreground">
                      R5-E 单票高息 Top-1：
                      <span className="font-medium text-foreground">
                        {cSig.selected_details[0].name} ({cSig.selected_details[0].symbol})
                      </span>
                    </p>
                  )}
                  {r1Drift ? (
                    <p className="mt-1 text-xs text-muted-foreground">
                      R1 固收+ 最大偏离：
                      <span
                        className={
                          r1Drift.rebalance_due
                            ? 'font-semibold text-amber-600 dark:text-amber-400'
                            : 'font-medium text-foreground'
                        }
                      >
                        {r1Drift.max_drift_pct.toFixed(2)}% ({r1Drift.max_drift_symbol})
                      </span>{' '}
                      / 阈值 {r1Drift.drift_threshold_pct.toFixed(0)}%（{r1Drift.rebalance_due ? '触发再平衡' : '无需调仓'}）
                    </p>
                  ) : null}
                </div>
              </Card>
            ) : null}
          </div>

          {satA ? (
            <Card className="overflow-x-auto p-4 text-sm">
              <div className="mb-2 flex flex-wrap items-baseline justify-between gap-2">
                <span className="font-semibold">
                  卫星 A：要约收购 / 吸收合并硬事件雷达（主板权限标注）
                </span>
                <span className="text-xs text-muted-foreground">
                  近 14 日 {satA.total_recent} 条（主板可参与 {satA.main_board_count} 条
                  {satA.arbitrage_count > 0 ? ` · 锁定正价差 ${satA.arbitrage_count} 条` : ''}）
                  {satA.last_scan_at ? ` · 最近更新 ${satA.last_scan_at}` : ' · 后台周期扫描中'}
                </span>
              </div>
              {satA.events.length > 0 ? (
                <table className="w-full text-xs">
                  <thead>
                    <tr className="border-b text-left text-muted-foreground">
                      <th className="py-1.5 pr-3">日期</th>
                      <th className="py-1.5 pr-3">标的 / 权限</th>
                      <th className="py-1.5 pr-3">事件 / 价差判定</th>
                      <th className="py-1.5">公告标题</th>
                    </tr>
                  </thead>
                  <tbody>
                    {satA.events.map((ev) => {
                      const safeUrl = /^https?:\/\//i.test(ev.url || '') ? ev.url : null;
                      const spreadLabel =
                        ev.signal_class === 'arbitrage' && typeof ev.spread_pct === 'number'
                          ? `锁定价差 ${fmtSignedPct(ev.spread_pct)}`
                          : ev.signal_class === 'speculative' && typeof ev.spread_pct === 'number'
                            ? `投机倒挂 ${fmtSignedPct(ev.spread_pct)}`
                            : '待核公告价';
                      const spreadCls =
                        ev.signal_class === 'arbitrage'
                          ? 'text-emerald-600 dark:text-emerald-400'
                          : ev.signal_class === 'speculative'
                            ? 'text-rose-600 dark:text-rose-400'
                            : 'text-amber-600 dark:text-amber-400';
                      return (
                        <tr key={ev.fingerprint} className="border-b last:border-0">
                          <td className="py-1.5 pr-3 whitespace-nowrap text-muted-foreground">
                            {ev.notice_date}
                          </td>
                          <td className="py-1.5 pr-3 whitespace-nowrap">
                            <span className="font-medium">
                              {ev.name} ({ev.code})
                            </span>{' '}
                            <span
                              className={
                                ev.main_board_eligible
                                  ? 'rounded bg-emerald-500/10 px-1.5 py-0.5 text-[11px] text-emerald-700 dark:text-emerald-300'
                                  : 'rounded bg-muted px-1.5 py-0.5 text-[11px] text-muted-foreground'
                              }
                            >
                              {ev.main_board_eligible ? '主板可参与' : '非主板/无权限'}
                            </span>
                          </td>
                          <td className="py-1.5 pr-3 whitespace-nowrap">
                            <span className="font-medium">{ev.keyword}</span>
                            <span className={`ml-1.5 ${spreadCls}`}>{spreadLabel}</span>
                          </td>
                          <td className="py-1.5">
                            {safeUrl ? (
                              <a
                                href={safeUrl}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="underline decoration-muted-foreground/50 hover:text-primary"
                              >
                                {ev.title}
                              </a>
                            ) : (
                              <span>{ev.title}</span>
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              ) : (
                <p className="text-xs text-muted-foreground">
                  近 14 日暂无新入库硬事件公告（东财全市场公告流已启用后台扫描，命中要约收购 / 现金选择权 / 吸收合并 / 主动退市后自动入库并标注主板权限；当前去重池 {satA.seen_count} 条）。
                </p>
              )}
            </Card>
          ) : null}

          {expLab ? (
            <Card className="overflow-x-auto p-4 text-sm">
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="text-base font-semibold">
                    纯个股实验观察轨（V1-E / V1-D / SW-B1 / T1-A）
                  </h2>
                  <span className="rounded bg-amber-500/15 px-1.5 py-0.5 text-[11px] font-medium text-amber-700 dark:text-amber-300">
                    独立台账 · 不入核心门禁
                  </span>
                </div>
                <span className="text-xs text-muted-foreground">
                  {expLab.start_date ?? '待建账'} → {expLab.latest_date ?? '待建账'} · {expLab.trading_days} 交易日 · 每赛道 ¥{expLab.initial_capital.toLocaleString()}
                </span>
              </div>

              {expLab.sleeves.length > 0 ? (
                <table className="w-full text-xs">
                  <thead>
                    <tr className="border-b text-left text-muted-foreground">
                      <th className="py-1.5 pr-3">实验赛道</th>
                      <th className="py-1.5 pr-2 text-right whitespace-nowrap">最新净值</th>
                      <th className="py-1.5 pr-2 text-right whitespace-nowrap">累计收益</th>
                      <th className="py-1.5 pr-2 text-right whitespace-nowrap">当前回撤</th>
                      <th className="py-1.5 pr-2 text-right whitespace-nowrap">交易 / 税费</th>
                      <th className="py-1.5">持仓与归因统计</th>
                    </tr>
                  </thead>
                  <tbody>
                    {expLab.sleeves.map((sl) => {
                      const holds = Object.entries(sl.positions || {})
                        .filter(([, p]) => (p?.shares ?? 0) > 0)
                        .map(([sym, p]) => `${sym}×${p.shares}`)
                        .join(', ');
                      const attrEntries = Object.entries(sl.attribution_counts || {}).filter(
                        ([, count]) => typeof count === 'number' && count > 0,
                      );
                      const roleLabel = EXP_ROLE_LABELS[sl.role] ?? sl.role;
                      const roleBadgeCls =
                        sl.role === 'value_candidate'
                          ? 'mr-1.5 inline-block rounded bg-emerald-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-700 dark:text-emerald-300'
                          : sl.role === 'panic_swing_candidate'
                            ? 'mr-1.5 inline-block rounded bg-amber-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-amber-700 dark:text-amber-300'
                            : sl.role === 'aggressive_control'
                              ? 'mr-1.5 inline-block rounded bg-rose-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-rose-600 dark:text-rose-400'
                              : 'mr-1.5 inline-block rounded bg-sky-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-sky-600 dark:text-sky-400';
                      return (
                        <tr key={sl.name} className="border-b last:border-0">
                          <td className="py-1.5 pr-3 font-medium whitespace-nowrap">
                            <span className={roleBadgeCls}>{roleLabel}</span>
                            {sl.name}
                          </td>
                          <td className="py-1.5 pr-2 text-right whitespace-nowrap">
                            ¥{sl.nav.toLocaleString(undefined, { minimumFractionDigits: 2 })}
                          </td>
                          <td className="py-1.5 pr-2 text-right whitespace-nowrap">
                            {fmtSignedPct(sl.return_pct)}
                          </td>
                          <td className="py-1.5 pr-2 text-right whitespace-nowrap">
                            {sl.drawdown_pct.toFixed(2)}%
                          </td>
                          <td className="py-1.5 pr-2 text-right whitespace-nowrap">
                            {sl.trades}笔 / ¥{sl.total_fees.toFixed(1)}
                          </td>
                          <td className="py-1.5 text-muted-foreground">
                            <span>{holds || '空仓现金'}</span>
                            {attrEntries.length > 0 ? (
                              <span className="ml-2 inline-flex flex-wrap gap-1">
                                {attrEntries.map(([k, v]) => (
                                  <span
                                    key={k}
                                    className="rounded bg-muted px-1.5 py-0.5 text-[10px] text-foreground"
                                  >
                                    {EXP_ATTR_LABELS[k] ?? k}×{v}
                                  </span>
                                ))}
                              </span>
                            ) : null}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              ) : (
                <p className="text-xs text-muted-foreground">
                  独立实验台账待建账（工作日 14:25 自动静默更新，记录纯个股净值与止损/涨跌停归因，不干扰核心 60 日晋级与熔断门禁）。
                </p>
              )}

              {expLab.signal ? (
                <div className="mt-3 grid gap-3 border-t pt-3 md:grid-cols-2">
                  <div className="space-y-1 text-xs">
                    <div className="flex items-center justify-between">
                      <span className="font-semibold">
                        深度净现金价值候选（{expLab.signal.v1_e?.rebalance_quarter ?? expLab.signal.v1_d?.rebalance_quarter ?? '-'}）
                      </span>
                      <span className="text-muted-foreground">
                        截至 {expLab.signal.data_as_of ?? '-'}
                      </span>
                    </div>
                    {(expLab.signal.v1_e?.selected_details ?? []).length > 0 ? (
                      <div className="space-y-0.5">
                        <span className="text-[11px] text-muted-foreground">V1-E（净现金 + 6M 正动量）：</span>
                        {(expLab.signal.v1_e?.selected_details ?? []).map((item) => (
                          <div key={`v1e-${item.symbol}`} className="flex items-center justify-between gap-2">
                            <span className="font-medium">
                              {item.name ?? item.symbol} ({item.symbol}{item.industry ? ` · ${item.industry}` : ''})
                            </span>
                            <span className="text-muted-foreground whitespace-nowrap">
                              净现金 {typeof item.net_cash_ratio_pct === 'number' ? `${item.net_cash_ratio_pct.toFixed(1)}%` : '-'}
                              {' · '}PB {typeof item.pb === 'number' ? item.pb.toFixed(2) : '-'}
                              {' · '}FCF {typeof item.fcf_yield_pct === 'number' ? `${item.fcf_yield_pct.toFixed(1)}%` : '-'}
                            </span>
                          </div>
                        ))}
                      </div>
                    ) : null}
                    {(expLab.signal.v1_d?.selected_details ?? []).length > 0 ? (
                      <div className="pt-1 space-y-0.5">
                        <span className="text-[11px] text-muted-foreground">V1-D（纯左侧 A/B 对照）：</span>
                        {(expLab.signal.v1_d?.selected_details ?? []).map((item) => (
                          <div key={`v1d-${item.symbol}`} className="flex items-center justify-between gap-2">
                            <span className="font-medium">
                              {item.name ?? item.symbol} ({item.symbol}{item.industry ? ` · ${item.industry}` : ''})
                            </span>
                            <span className="text-muted-foreground whitespace-nowrap">
                              净现金 {typeof item.net_cash_ratio_pct === 'number' ? `${item.net_cash_ratio_pct.toFixed(1)}%` : '-'}
                              {' · '}PB {typeof item.pb === 'number' ? item.pb.toFixed(2) : '-'}
                              {' · '}FCF {typeof item.fcf_yield_pct === 'number' ? `${item.fcf_yield_pct.toFixed(1)}%` : '-'}
                            </span>
                          </div>
                        ))}
                      </div>
                    ) : null}
                  </div>

                  {expLab.signal.t1_a || expLab.signal.sw_b1 ? (
                    <div className="space-y-2.5 text-xs md:border-l md:pl-3">
                      {expLab.signal.sw_b1 ? (
                        <div className="space-y-1">
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-semibold">SW-B1 市场宽度极恐慌抄底（&lt;12% 触发）</span>
                            <span
                              className={
                                expLab.signal.sw_b1.panic_open
                                  ? 'rounded bg-amber-500/20 px-1.5 py-0.5 text-[11px] font-medium text-amber-700 dark:text-amber-300'
                                  : 'rounded bg-muted px-1.5 py-0.5 text-[11px] font-medium text-muted-foreground'
                              }
                            >
                              {expLab.signal.sw_b1.panic_open
                                ? '极恐慌开闸抄底'
                                : expLab.signal.sw_b1.breadth_recovered
                                  ? '宽度修复离场区'
                                  : '常态空仓休眠'}
                            </span>
                          </div>
                          <p className="text-muted-foreground">
                            主板宽度（站上 MA20）{' '}
                            <span className="font-medium text-foreground">
                              {typeof expLab.signal.sw_b1.breadth_ma20_pct === 'number'
                                ? `${expLab.signal.sw_b1.breadth_ma20_pct.toFixed(1)}%`
                                : '-'}
                            </span>
                            {' · '}安全池 {expLab.signal.sw_b1.safe_pool_size ?? 0} 只
                          </p>
                          {(expLab.signal.sw_b1.panic_candidates ?? []).length > 0 ? (
                            <p className="text-muted-foreground">
                              恐慌深跌候选：
                              <span className="font-medium text-foreground">
                                {(expLab.signal.sw_b1.panic_candidates ?? [])
                                  .slice(0, 4)
                                  .map(
                                    (c) =>
                                      `${c.name ?? c.symbol}(${c.symbol}${typeof c.ret_10d_pct === 'number' ? ` ${c.ret_10d_pct.toFixed(1)}%` : ''})`,
                                  )
                                  .join('、')}
                              </span>
                            </p>
                          ) : null}
                        </div>
                      ) : null}
                      {expLab.signal.t1_a ? (
                        <div className={expLab.signal.sw_b1 ? 'space-y-1 border-t pt-2' : 'space-y-1'}>
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-semibold">T1-A 激进突破对照（沪深300 MA60 闸）</span>
                            <span
                              className={
                                expLab.signal.t1_a.regime_open
                                  ? 'rounded bg-emerald-500/15 px-1.5 py-0.5 text-[11px] font-medium text-emerald-700 dark:text-emerald-300'
                                  : 'rounded bg-muted px-1.5 py-0.5 text-[11px] font-medium text-muted-foreground'
                              }
                            >
                              {expLab.signal.t1_a.regime_open ? '开闸可建仓' : '关闸空仓防守'}
                            </span>
                          </div>
                          <p className="text-muted-foreground">
                            沪深300 收盘 {typeof expLab.signal.t1_a.csi300_close === 'number' ? expLab.signal.t1_a.csi300_close.toFixed(2) : '-'}
                            {' / '}MA60 {typeof expLab.signal.t1_a.csi300_ma60 === 'number' ? expLab.signal.t1_a.csi300_ma60.toFixed(2) : '-'}
                          </p>
                          <p className="text-muted-foreground">
                            今日突破候选：
                            {(expLab.signal.t1_a.breakout_candidates ?? []).length > 0 ? (
                              <span className="font-medium text-foreground">
                                {(expLab.signal.t1_a.breakout_candidates ?? [])
                                  .slice(0, 4)
                                  .map((c) => `${c.name ?? c.symbol}(${c.symbol})`)
                                  .join('、')}
                              </span>
                            ) : (
                              <span>无（当前维持空仓或等待止损触发归因）</span>
                            )}
                          </p>
                        </div>
                      ) : null}
                    </div>
                  ) : null}
                </div>
              ) : null}
            </Card>
          ) : null}

          {wfOos && bootCi ? (
            <div className="grid gap-4 sm:grid-cols-3">
              {wfOos.B1_WF_OOS ? (
                <StatCard
                  label="B1 样本外 WF OOS (2020–26)"
                  value={fmtSignedPct(wfOos.B1_WF_OOS.cagr_pct)}
                  hint={`MDD ${wfOos.B1_WF_OOS.mdd_pct}% · Sharpe ${wfOos.B1_WF_OOS.sharpe}`}
                />
              ) : null}
              {wfOos.C_WF_OOS ? (
                <StatCard
                  label="C 样本外 WF OOS (2020–26)"
                  value={fmtSignedPct(wfOos.C_WF_OOS.cagr_pct)}
                  hint={`MDD ${wfOos.C_WF_OOS.mdd_pct}% · Sharpe ${wfOos.C_WF_OOS.sharpe}`}
                />
              ) : null}
              {wfOos.D_50_50_WF_OOS && bootCi.D_50_50_WF_OOS ? (
                <StatCard
                  label="双引擎 50/50 样本外 OOS"
                  value={fmtSignedPct(wfOos.D_50_50_WF_OOS.cagr_pct)}
                  hint={`MDD ${wfOos.D_50_50_WF_OOS.mdd_pct}% · 跑赢红利概率 ${(bootCi.D_50_50_WF_OOS.prob_beat_512890 * 100).toFixed(1)}%`}
                />
              ) : null}
            </div>
          ) : null}

          {dirRows.length > 0 ? (
            <Card className="overflow-x-auto p-4">
              <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
                <h2 className="text-base font-semibold">2019–2026 六大方向同口径对比（DSR N={v6Lab.direction_comparison?.dsr_n_trials ?? '-'}）</h2>
                <span className="text-xs text-muted-foreground">复权清洗 · 华泰不免五 + 印花税 + 差别化红利税</span>
              </div>
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b text-left text-muted-foreground">
                    <th className="py-2 pr-3">策略方向</th>
                    <th className="py-2 pr-3 text-right">CAGR</th>
                    <th className="py-2 pr-3 text-right">最大回撤</th>
                    <th className="py-2 pr-3 text-right">Sharpe</th>
                    <th className="py-2 pr-3 text-right">Calmar</th>
                    <th className="py-2 pr-3 text-right">DSR</th>
                    <th className="py-2 pr-3 text-center">正年数</th>
                    <th className="py-2">裁决</th>
                  </tr>
                </thead>
                <tbody>
                  {dirRows.map(([name, row]) => (
                    <tr key={name} className="border-b last:border-0">
                      <td className="py-2 pr-3 font-medium">{name}</td>
                      <td className="py-2 pr-3 text-right">{fmtSignedPct(row.cagr_pct)}</td>
                      <td className="py-2 pr-3 text-right">{row.mdd_pct.toFixed(2)}%</td>
                      <td className="py-2 pr-3 text-right">{row.sharpe.toFixed(2)}</td>
                      <td className="py-2 pr-3 text-right">{row.calmar.toFixed(2)}</td>
                      <td className="py-2 pr-3 text-right">{typeof row.dsr_prob === 'number' ? row.dsr_prob.toFixed(3) : '-'}</td>
                      <td className="py-2 pr-3 text-center">{row.pos_years}</td>
                      <td className="py-2 text-xs font-medium">{row.verdict ?? '-'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </Card>
          ) : null}

          {v6Lab.stress_audit ? (
            <Card className="overflow-x-auto p-4">
              <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
                <h2 className="text-base font-semibold">对抗式证伪与压力审计（打穿测试）</h2>
                <span className="text-xs text-muted-foreground">3×滑点 · 延迟收盘 · 剔除纳指/黄金 · 永久封禁前 5 大盈利股</span>
              </div>
              <div className="grid gap-4 lg:grid-cols-2">
                <div className="min-w-0 overflow-x-auto">
                  <table className="w-full text-xs">
                    <thead>
                      <tr className="border-b text-left text-muted-foreground">
                        <th className="py-1.5 pr-2">B1 跨资产压测场景</th>
                        <th className="py-1.5 pr-2 text-right">CAGR</th>
                        <th className="py-1.5 pr-2 text-right">MDD</th>
                        <th className="py-1.5 text-right">Sharpe</th>
                      </tr>
                    </thead>
                    <tbody>
                      {Object.entries(v6Lab.stress_audit.b1_stress_tests ?? {}).map(([k, r]) => (
                        <tr key={k} className="border-b last:border-0">
                          <td className="py-1.5 pr-2 font-medium">{STRESS_LABELS[k] ?? k}</td>
                          <td className="py-1.5 pr-2 text-right">{fmtSignedPct(r.cagr_pct)}</td>
                          <td className="py-1.5 pr-2 text-right">{r.mdd_pct.toFixed(1)}%</td>
                          <td className="py-1.5 text-right">{r.sharpe.toFixed(2)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <div className="min-w-0 overflow-x-auto">
                  <table className="w-full text-xs">
                    <thead>
                      <tr className="border-b text-left text-muted-foreground">
                        <th className="py-1.5 pr-2">C3 真高股息压测场景</th>
                        <th className="py-1.5 pr-2 text-right">CAGR</th>
                        <th className="py-1.5 pr-2 text-right">MDD</th>
                        <th className="py-1.5 text-right">Sharpe</th>
                      </tr>
                    </thead>
                    <tbody>
                      {Object.entries(v6Lab.stress_audit.c3_stress_tests ?? {}).map(([k, r]) => (
                        <tr key={k} className="border-b last:border-0">
                          <td className="py-1.5 pr-2 font-medium">{STRESS_LABELS[k] ?? k}</td>
                          <td className="py-1.5 pr-2 text-right">{fmtSignedPct(r.cagr_pct)}</td>
                          <td className="py-1.5 pr-2 text-right">{r.mdd_pct.toFixed(1)}%</td>
                          <td className="py-1.5 text-right">{r.sharpe.toFixed(2)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
              {v6Lab.stress_audit.true_13k_single_account_split ? (
                <div className="mt-4 border-t pt-3 min-w-0 overflow-x-auto">
                  <div className="mb-2 flex flex-wrap items-baseline justify-between gap-2">
                    <span className="text-xs font-semibold">真实 ¥13,000 单账户整手分仓对比（无假想免佣再平衡）</span>
                    <span className="text-xs text-muted-foreground">两子仓各自独立复利相加 · 华泰不免五最低 ¥5</span>
                  </div>
                  <table className="w-full text-xs">
                    <thead>
                      <tr className="border-b text-left text-muted-foreground">
                        <th className="py-1.5 pr-2">实操分仓方案</th>
                        <th className="py-1.5 pr-2 text-right">CAGR</th>
                        <th className="py-1.5 pr-2 text-right">MDD</th>
                        <th className="py-1.5 pr-2 text-right">Sharpe</th>
                        <th className="py-1.5 text-right">Calmar</th>
                      </tr>
                    </thead>
                    <tbody>
                      {Object.entries(v6Lab.stress_audit.true_13k_single_account_split).map(([k, r]) => (
                        <tr key={k} className="border-b last:border-0">
                          <td className="py-1.5 pr-2 font-medium">{STRESS_LABELS[k] ?? k}</td>
                          <td className="py-1.5 pr-2 text-right">{fmtSignedPct(r.cagr_pct)}</td>
                          <td className="py-1.5 pr-2 text-right">{r.mdd_pct.toFixed(2)}%</td>
                          <td className="py-1.5 pr-2 text-right">{r.sharpe.toFixed(2)}</td>
                          <td className="py-1.5 text-right">{r.calmar.toFixed(2)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : null}
            </Card>
          ) : null}

          {regimeBreakdown || subperiodStability || capitalScaling ? (
            <Card className="overflow-x-auto p-4">
              <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
                <h2 className="text-base font-semibold">市场环境互补（牛 / 震荡 / 熊月）与跨周期 / 资金规模稳定性</h2>
                <span className="text-xs text-muted-foreground">验证 B1 与 C3 低相关互补机制及 ¥1.3万 → ¥20万 费率弹性</span>
              </div>
              <div className="space-y-4">
                {regimeBreakdown ? (
                  <div className="min-w-0 overflow-x-auto">
                    <div className="mb-1.5 text-xs font-semibold text-muted-foreground">
                      按沪深 300 月涨跌拆解（月均收益 / 月胜率）
                    </div>
                    <table className="w-full text-xs">
                      <thead>
                        <tr className="border-b text-left text-muted-foreground">
                          <th className="py-1.5 pr-2">策略</th>
                          <th className="py-1.5 pr-2 text-right">熊月 (&lt;-2%)</th>
                          <th className="py-1.5 pr-2 text-right">震荡 (-2%~+2%)</th>
                          <th className="py-1.5 text-right">牛月 (&gt;+2%)</th>
                        </tr>
                      </thead>
                      <tbody>
                        {Object.entries(regimeBreakdown).map(([strat, buckets]) => {
                          const bear = buckets['bear_months(HS300<-2%)'];
                          const flat = buckets['flat_months(-2%~+2%)'];
                          const bull = buckets['bull_months(HS300>+2%)'];
                          return (
                            <tr key={strat} className="border-b last:border-0">
                              <td className="py-1.5 pr-2 font-medium">{REGIME_STRATEGY_LABELS[strat] ?? strat}</td>
                              <td className="py-1.5 pr-2 text-right whitespace-nowrap">
                                {bear ? `${fmtSignedPct(bear.avg_monthly_pct)} (${bear.win_rate_pct.toFixed(0)}%)` : '-'}
                              </td>
                              <td className="py-1.5 pr-2 text-right whitespace-nowrap">
                                {flat ? `${fmtSignedPct(flat.avg_monthly_pct)} (${flat.win_rate_pct.toFixed(0)}%)` : '-'}
                              </td>
                              <td className="py-1.5 text-right whitespace-nowrap">
                                {bull ? `${fmtSignedPct(bull.avg_monthly_pct)} (${bull.win_rate_pct.toFixed(0)}%)` : '-'}
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                ) : null}

                {subperiodStability ? (
                  <div className="min-w-0 overflow-x-auto">
                    <div className="mb-1.5 text-xs font-semibold text-muted-foreground">
                      上下半场跨周期检验（CAGR / 最大回撤 / Sharpe）
                    </div>
                    <table className="w-full text-xs">
                      <thead>
                        <tr className="border-b text-left text-muted-foreground">
                          <th className="py-1.5 pr-2">策略</th>
                          <th className="py-1.5 pr-2 text-right">2019–2022 上半场</th>
                          <th className="py-1.5 text-right">2023–2026 下半场</th>
                        </tr>
                      </thead>
                      <tbody>
                        {Object.entries(subperiodStability).map(([strat, halves]) => {
                          const h1 = halves['2019_2022'];
                          const h2 = halves['2023_2026'];
                          return (
                            <tr key={strat} className="border-b last:border-0">
                              <td className="py-1.5 pr-2 font-medium">{REGIME_STRATEGY_LABELS[strat] ?? strat}</td>
                              <td className="py-1.5 pr-2 text-right whitespace-nowrap">
                                {h1 ? `${fmtSignedPct(h1.cagr_pct)} / ${h1.mdd_pct.toFixed(1)}% / ${h1.sharpe.toFixed(2)}` : '-'}
                              </td>
                              <td className="py-1.5 text-right whitespace-nowrap">
                                {h2 ? `${fmtSignedPct(h2.cagr_pct)} / ${h2.mdd_pct.toFixed(1)}% / ${h2.sharpe.toFixed(2)}` : '-'}
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                ) : null}
              </div>

              {capitalScaling ? (
                <div className="mt-4 border-t pt-3 min-w-0 overflow-x-auto">
                  <div className="mb-1.5 text-xs font-semibold text-muted-foreground">
                    资金规模扩展性与华泰不免五费率磨损（CAGR / 8年费率占本金比）
                  </div>
                  <table className="w-full text-xs">
                    <thead>
                      <tr className="border-b text-left text-muted-foreground">
                        <th className="py-1.5 pr-2">资金档位</th>
                        <th className="py-1.5 pr-2 text-right">主引擎 B1</th>
                        <th className="py-1.5 pr-2 text-right">副引擎 C3</th>
                        <th className="py-1.5 text-right">双引擎 D 50/50 (CAGR / MDD / Sharpe)</th>
                      </tr>
                    </thead>
                    <tbody>
                      {Object.entries(capitalScaling).map(([capKey, row]) => (
                        <tr key={capKey} className="border-b last:border-0">
                          <td className="py-1.5 pr-2 font-medium">{CAPITAL_TIER_LABELS[capKey] ?? capKey}</td>
                          <td className="py-1.5 pr-2 text-right whitespace-nowrap">
                            {row.B1
                              ? `${fmtSignedPct(row.B1.cagr_pct)}${typeof row.B1.fee_drag_pct_of_cap === 'number' ? ` (费率 ${row.B1.fee_drag_pct_of_cap.toFixed(1)}%)` : ''}`
                              : '-'}
                          </td>
                          <td className="py-1.5 pr-2 text-right whitespace-nowrap">
                            {row.C3
                              ? `${fmtSignedPct(row.C3.cagr_pct)}${typeof row.C3.fee_drag_pct_of_cap === 'number' ? ` (费率 ${row.C3.fee_drag_pct_of_cap.toFixed(1)}%)` : ''}`
                              : '-'}
                          </td>
                          <td className="py-1.5 text-right whitespace-nowrap">
                            {row.D_50_50
                              ? `${fmtSignedPct(row.D_50_50.cagr_pct)} / ${row.D_50_50.mdd_pct.toFixed(2)}% / ${row.D_50_50.sharpe.toFixed(2)}`
                              : '-'}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : null}
            </Card>
          ) : null}

          {riskSpectrumRows.length > 0 ? (
            <Card className="overflow-x-auto p-4">
              <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
                <h2 className="text-base font-semibold">
                  多风险档位 8 年预注册横评与证伪结论（R0 基准 → R5 激进个股）
                </h2>
                <span className="text-xs text-muted-foreground">
                  {v6Lab.risk_spectrum_audit?.window ?? '2019-01 ~ 2026-12'} · DSR N={v6Lab.risk_spectrum_audit?.n_trials_dsr ?? '-'} · 未过门禁策略诚实标注 FAIL
                </span>
              </div>
              <table className="w-full text-xs">
                <thead>
                  <tr className="border-b text-left text-muted-foreground">
                    <th className="py-1.5 pr-2">档位与策略范式</th>
                    <th className="py-1.5 pr-1.5 text-right whitespace-nowrap">CAGR</th>
                    <th className="py-1.5 pr-1.5 text-right whitespace-nowrap">回撤</th>
                    <th className="py-1.5 pr-1.5 text-right whitespace-nowrap">Sh/DSR</th>
                    <th className="py-1.5 pr-1.5 text-right whitespace-nowrap">19–22 / 23–26</th>
                    <th className="py-1.5 pr-1.5 text-right whitespace-nowrap">禁前3</th>
                    <th className="py-1.5 pr-1.5 text-right whitespace-nowrap">B1/C3相关</th>
                    <th className="py-1.5 text-right whitespace-nowrap">裁决</th>
                  </tr>
                </thead>
                <tbody>
                  {riskSpectrumRows.map((row) => (
                    <tr key={row.key} className="border-b last:border-0">
                      <td className="py-1.5 pr-2">
                        <span className="mr-1 inline-block rounded bg-muted px-1 py-0.5 text-[10px] text-muted-foreground">
                          {row.tier}
                        </span>
                        <span className="font-medium">{row.label}</span>
                      </td>
                      <td className="py-1.5 pr-1.5 text-right whitespace-nowrap">{fmtSignedPct(row.cagr_pct)}</td>
                      <td className="py-1.5 pr-1.5 text-right whitespace-nowrap">{row.mdd_pct.toFixed(1)}%</td>
                      <td className="py-1.5 pr-1.5 text-right whitespace-nowrap">
                        {row.sharpe.toFixed(2)} / {row.dsr.toFixed(2)}
                      </td>
                      <td className="py-1.5 pr-1.5 text-right whitespace-nowrap">
                        {fmtSignedPct(row.cagr_2019_2022_pct)} / {fmtSignedPct(row.cagr_2023_2026_pct)}
                      </td>
                      <td className="py-1.5 pr-1.5 text-right whitespace-nowrap">
                        {typeof row.leave_top3_cagr_pct === 'number' ? fmtSignedPct(row.leave_top3_cagr_pct) : '—'}
                      </td>
                      <td className="py-1.5 pr-1.5 text-right whitespace-nowrap">
                        {row.corr_b1 ?? '-'} / {row.corr_c3 ?? '-'}
                      </td>
                      <td className="py-1.5 text-right whitespace-nowrap">
                        <span
                          className={
                            row.verdict === 'PASS'
                              ? 'rounded bg-emerald-500/15 px-1.5 py-0.5 font-semibold text-emerald-600 dark:text-emerald-400'
                              : row.verdict === 'FAIL'
                                ? 'rounded bg-rose-500/15 px-1.5 py-0.5 font-semibold text-rose-600 dark:text-rose-400'
                                : 'rounded bg-muted px-1.5 py-0.5 text-muted-foreground'
                          }
                        >
                          {row.verdict ?? '基准/既有'}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {tierDeepAudit?.bootstrap_95ci ? (
                <div className="mt-4 border-t pt-3 min-w-0 overflow-x-auto">
                  <div className="mb-1.5 flex flex-wrap items-baseline justify-between gap-2">
                    <span className="text-xs font-semibold text-muted-foreground">
                      R1 / R4 / R5-E 机构级深度体检（2,000 次自助法 95% CI · 熊/震荡/牛月 · 3×滑点压测）
                    </span>
                  </div>
                  <table className="w-full text-xs">
                    <thead>
                      <tr className="border-b text-left text-muted-foreground">
                        <th className="py-1.5 pr-2">档位策略</th>
                        <th className="py-1.5 pr-1.5 text-right whitespace-nowrap">CAGR 95% CI</th>
                        <th className="py-1.5 pr-1.5 text-right whitespace-nowrap">P(&gt;0)/P(&gt;300)</th>
                        <th className="py-1.5 pr-1.5 text-right whitespace-nowrap">熊 / 震 / 牛月</th>
                        <th className="py-1.5 pr-1.5 text-right whitespace-nowrap">3×滑点</th>
                        <th className="py-1.5 text-right whitespace-nowrap">¥50k 扩容</th>
                      </tr>
                    </thead>
                    <tbody>
                      {(['R1_固收+迷你全天候', 'R4_纯进攻高波ETF', 'R5_E_C3Top1'] as const).map((tk) => {
                        const bt = tierDeepAudit.bootstrap_95ci?.[tk];
                        const rg = tierDeepAudit.regime_breakdown_vs_hs300?.[tk];
                        const st = tierDeepAudit.stress_and_scaling?.[tk];
                        if (!bt) return null;
                        const bearM = rg?.['bear_months(HS300<-2%)']?.avg_monthly_pct;
                        const flatM = rg?.['flat_months(-2%~+2%)']?.avg_monthly_pct;
                        const bullM = rg?.['bull_months(HS300>+2%)']?.avg_monthly_pct;
                        const s3 = st?.slippage_3x_0_6pct;
                        const s50 = st?.cap_50k;
                        const shortLabel =
                          tk === 'R1_固收+迷你全天候'
                            ? 'R1 固收+全天候'
                            : tk === 'R4_纯进攻高波ETF'
                              ? 'R4 激进ETF(对照)'
                              : 'R5-E 高息单吊Top1';
                        return (
                          <tr key={tk} className="border-b last:border-0">
                            <td className="py-1.5 pr-2 font-medium whitespace-nowrap">{shortLabel}</td>
                            <td className="py-1.5 pr-1.5 text-right whitespace-nowrap">
                              [{fmtSignedPct(bt.cagr_ci95_pct[0])}, {fmtSignedPct(bt.cagr_ci95_pct[1])}]
                            </td>
                            <td className="py-1.5 pr-1.5 text-right whitespace-nowrap">
                              {(bt.prob_positive_cagr * 100).toFixed(0)}% /{' '}
                              {typeof bt.prob_beat_hs300 === 'number'
                                ? `${(bt.prob_beat_hs300 * 100).toFixed(0)}%`
                                : '-'}
                            </td>
                            <td className="py-1.5 pr-1.5 text-right whitespace-nowrap">
                              {fmtSignedPct(bearM)} / {fmtSignedPct(flatM)} / {fmtSignedPct(bullM)}
                            </td>
                            <td className="py-1.5 pr-1.5 text-right whitespace-nowrap">
                              {s3 ? `${fmtSignedPct(s3.cagr_pct)}` : '-'}
                            </td>
                            <td className="py-1.5 text-right whitespace-nowrap">
                              {s50 ? `${fmtSignedPct(s50.cagr_pct)}` : '-'}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              ) : null}
              {tierFrontierRows.length > 0 ? (
                <div className="mt-4 border-t pt-3 min-w-0 overflow-x-auto">
                  <div className="mb-1.5 flex flex-wrap items-baseline justify-between gap-2">
                    <span className="text-xs font-semibold text-muted-foreground">
                      跨档位风险收益前沿（R1 保守 → D双引擎 → R5-E 激进单吊）
                    </span>
                  </div>
                  <table className="w-full text-xs">
                    <thead>
                      <tr className="border-b text-left text-muted-foreground">
                        <th className="py-1.5 pr-2">组合阶梯</th>
                        <th className="py-1.5 pr-1.5 text-right whitespace-nowrap">CAGR</th>
                        <th className="py-1.5 pr-1.5 text-right whitespace-nowrap">回撤</th>
                        <th className="py-1.5 pr-1.5 text-right whitespace-nowrap">Sharpe</th>
                        <th className="py-1.5 pr-1.5 text-right whitespace-nowrap">Calmar</th>
                        <th className="py-1.5 text-right whitespace-nowrap">19–22 / 23–26</th>
                      </tr>
                    </thead>
                    <tbody>
                      {tierFrontierRows.map((fr) => (
                        <tr key={fr.key} className="border-b last:border-0">
                          <td className="py-1.5 pr-2">
                            <span className="mr-1 inline-block rounded bg-muted px-1 py-0.5 text-[10px] text-muted-foreground">
                              {fr.tier}
                            </span>
                            <span className="font-medium">{fr.label}</span>
                          </td>
                          <td className="py-1.5 pr-1.5 text-right whitespace-nowrap">{fmtSignedPct(fr.cagr_pct)}</td>
                          <td className="py-1.5 pr-1.5 text-right whitespace-nowrap">{fr.mdd_pct.toFixed(1)}%</td>
                          <td className="py-1.5 pr-1.5 text-right whitespace-nowrap">{fr.sharpe.toFixed(2)}</td>
                          <td className="py-1.5 pr-1.5 text-right whitespace-nowrap">{fr.calmar.toFixed(2)}</td>
                          <td className="py-1.5 text-right whitespace-nowrap">
                            {fmtSignedPct(fr.cagr_2019_2022_pct)} / {fmtSignedPct(fr.cagr_2023_2026_pct)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : null}
            </Card>
          ) : null}
        </div>
      ) : null}

      {comparison ? (
        <div className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-3">
            <StatCard label={t('assistant.compare.simCount')} value={comparison.n_sim} />
            <StatCard label={t('assistant.compare.matched')} value={comparison.n_matched} />
            <StatCard
              label={t('assistant.compare.avgDiff')}
              value={
                comparison.avg_price_diff_pct !== null
                  ? `${comparison.avg_price_diff_pct > 0 ? '+' : ''}${comparison.avg_price_diff_pct}%`
                  : '-'
              }
              hint={t('assistant.compare.avgDiffHint')}
            />
          </div>
          <Card className="overflow-x-auto p-4">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b text-left text-muted-foreground">
                  <th className="py-2 pr-3">{t('assistant.compare.date')}</th>
                  <th className="py-2 pr-3">{t('assistant.compare.symbol')}</th>
                  <th className="py-2 pr-3">{t('assistant.compare.direction')}</th>
                  <th className="py-2 pr-3">{t('assistant.compare.simPrice')}</th>
                  <th className="py-2 pr-3">{t('assistant.compare.simCost')}</th>
                  <th className="py-2 pr-3">{t('assistant.compare.realPrice')}</th>
                  <th className="py-2">{t('assistant.compare.status')}</th>
                </tr>
              </thead>
              <tbody>
                {comparison.rows.map((row) => (
                  <tr key={`${row.trade_date}-${row.symbol}-${row.direction}`}
                      className="border-b last:border-0">
                    <td className="py-2 pr-3">{row.trade_date}</td>
                    <td className="py-2 pr-3 font-medium">{row.symbol}</td>
                    <td className="py-2 pr-3">
                      {row.direction === 'buy'
                        ? t('assistant.compare.buy')
                        : t('assistant.compare.sell')}
                    </td>
                    <td className="py-2 pr-3">{row.sim_price}</td>
                    <td className="py-2 pr-3">¥{row.sim_cost}</td>
                    <td className="py-2 pr-3">{row.real_price ?? '-'}</td>
                    <td className="py-2">
                      {row.matched
                        ? t('assistant.compare.filled')
                        : t('assistant.compare.unfilled')}
                    </td>
                  </tr>
                ))}
                {comparison.rows.length === 0 ? (
                  <tr>
                    <td colSpan={7} className="py-4 text-center text-muted-foreground">
                      {t('assistant.compare.empty')}
                    </td>
                  </tr>
                ) : null}
              </tbody>
            </table>
          </Card>
        </div>
      ) : null}
    </AppPage>
  );
}
