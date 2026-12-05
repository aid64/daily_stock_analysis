import { useEffect, useState } from 'react';
import { RefreshCw } from 'lucide-react';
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

export default function SimulationComparePage() {
  const { t } = useUiLanguage();
  const [comparison, setComparison] = useState<SimulationComparison | null>(null);
  const [v6Lab, setV6Lab] = useState<V6LabSnapshot | null>(null);
  const [error, setError] = useState<ParsedApiError | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);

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
  const b1Sig = v6Lab?.b1_signal ?? null;
  const cSig = v6Lab?.c_signal ?? null;
  const dirRows = Object.entries(v6Lab?.direction_comparison?.strategies ?? {});
  const wfOos = v6Lab?.walk_forward_audit?.walk_forward_oos_2020_2026 ?? null;
  const bootCi = v6Lab?.walk_forward_audit?.block_bootstrap_95ci_2019_2026 ?? null;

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
                      .map(([sym, p]) => `${sym}×${p.shares}`)
                      .join(', ');
                    return (
                      <tr key={sl.name} className="border-b last:border-0">
                        <td className="py-2 pr-3 font-medium">{sl.name}</td>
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
                {b1Sig.qdii_substitutions && b1Sig.qdii_substitutions.length > 0 ? (
                  <p className="mt-1 text-xs text-sky-600 dark:text-sky-400">
                    已启用低溢价替补：
                    {b1Sig.qdii_substitutions
                      .map((s) => `${s.blocked_symbol} → ${s.substitute_name ?? s.substitute_symbol}(${s.substitute_symbol}${typeof s.substitute_premium_pct === 'number' ? ` ${s.substitute_premium_pct >= 0 ? '+' : ''}${s.substitute_premium_pct.toFixed(2)}%` : ''})`)
                      .join('、')}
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
                  ) : null}
                </div>
              </Card>
            ) : null}
          </div>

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
