import type React from 'react';
import { useEffect, useMemo, useState } from 'react';
import { portfolioApi } from '../../api/portfolio';
import type {
  AlertRuleCreateRequest,
  AlertRuleItem,
  AlertRuleUpdateRequest,
  AlertSeverity,
  AlertTargetScope,
  AlertType,
  MarketLightStatus,
  MarketRegion,
  PortfolioStopLossMode,
} from '../../types/alerts';
import type { PortfolioAccountItem } from '../../types/portfolio';
import { useUiLanguage } from '../../contexts/UiLanguageContext';
import { formatUiText, type UiLanguage } from '../../i18n/uiText';
import {
  ALERT_CHANGE_DIRECTION_OPTIONS,
  ALERT_CROSS_DIRECTION_OPTIONS,
  ALERT_FORM_TEXT,
  ALERT_MARKET_LIGHT_STATUS_OPTIONS,
  ALERT_MARKET_REGION_OPTIONS,
  ALERT_MARKET_TYPE_OPTIONS,
  ALERT_PORTFOLIO_TYPE_OPTIONS,
  ALERT_PRICE_DIRECTION_OPTIONS,
  ALERT_SEVERITY_OPTIONS,
  ALERT_STOP_LOSS_MODE_OPTIONS,
  ALERT_SYMBOL_TYPE_OPTIONS,
  ALERT_TARGET_SCOPE_OPTIONS,
  ALERT_THRESHOLD_DIRECTION_OPTIONS,
} from '../../locales/featureText';
import { validateStockCode } from '../../utils/validation';
import { Button, Card, Checkbox, Input, Select } from '../common';

const SYMBOL_ALERT_TYPE_OPTIONS = [
  { value: 'price_cross', label: '价格突破' },
  { value: 'price_change_percent', label: '涨跌幅' },
  { value: 'volume_spike', label: '成交量放大' },
  { value: 'ma_price_cross', label: '价格均线穿越' },
  { value: 'rsi_threshold', label: 'RSI 阈值' },
  { value: 'macd_cross', label: 'MACD 金叉/死叉' },
  { value: 'kdj_cross', label: 'KDJ 金叉/死叉' },
  { value: 'cci_threshold', label: 'CCI 阈值' },
];

const PORTFOLIO_ALERT_TYPE_OPTIONS = [
  { value: 'portfolio_stop_loss', label: '组合止损' },
  { value: 'portfolio_concentration', label: '组合集中度' },
  { value: 'portfolio_drawdown', label: '组合回撤' },
  { value: 'portfolio_price_stale', label: '组合价格状态' },
];

const MARKET_ALERT_TYPE_OPTIONS = [
  { value: 'market_light_status', label: '大盘红绿灯状态' },
  { value: 'market_light_score_drop', label: '大盘红绿灯分数下降' },
];

const TARGET_SCOPE_OPTIONS = [
  { value: 'single_symbol', label: '单标的' },
  { value: 'watchlist', label: '自选股' },
  { value: 'portfolio_holdings', label: '持仓标的' },
  { value: 'portfolio_account', label: '持仓账户' },
  { value: 'market', label: '大盘市场' },
];

const SEVERITY_OPTIONS = [
  { value: 'info', label: '提示' },
  { value: 'warning', label: '警告' },
  { value: 'critical', label: '严重' },
];

const PRICE_DIRECTION_OPTIONS = [
  { value: 'above', label: '上破' },
  { value: 'below', label: '下破' },
];

const CHANGE_DIRECTION_OPTIONS = [
  { value: 'up', label: '上涨达到' },
  { value: 'down', label: '下跌达到' },
];

const THRESHOLD_DIRECTION_OPTIONS = [
  { value: 'above', label: '上穿' },
  { value: 'below', label: '下穿' },
];

const CROSS_DIRECTION_OPTIONS = [
  { value: 'bullish_cross', label: '金叉' },
  { value: 'bearish_cross', label: '死叉' },
];

const STOP_LOSS_MODE_OPTIONS = [
  { value: 'near', label: '接近止损' },
  { value: 'breach', label: '已触发止损' },
];


const MARKET_LIGHT_STATUS_OPTIONS: Array<{ value: MarketLightStatus; label: string }> = [
  { value: 'red', label: '红灯' },
  { value: 'yellow', label: '黄灯' },
];

const MAX_REQUESTED_DAYS = 365;

/**
 * 把既有规则折算成表单初值。
 *
 * 2026-11-28 修：这些值原先由一个 useEffect 在 initialRule 变化时逐个 setState 写入，
 * React 19 的 react-hooks/set-state-in-effect 规则把这种做法判为 error（effect 内同步
 * setState 会触发级联渲染），而 web-gate 的 `npm run lint` 是阻断项——实测整个前端
 * lint 因此退出码 1。改为纯函数 + useState 惰性初值：初值在挂载时算一次，父组件用
 * key 让编辑对象变化时重新挂载，语义与原来一致且没有 effect 内 setState。
 */
function deriveInitialFormState(rule: AlertRuleItem | null) {
  const params = ((rule?.parameters ?? {}) as Record<string, unknown>);
  const str = (v: unknown): string => (v == null ? '' : String(v));
  const scope: AlertTargetScope = rule?.targetScope ?? 'single_symbol';
  const direction = params.direction == null ? null : String(params.direction);
  return {
    name: rule?.name ?? '',
    targetScope: scope,
    target: scope === 'single_symbol' ? (rule?.target ?? '') : '',
    portfolioTarget:
      scope === 'portfolio_account' || scope === 'portfolio_holdings'
        ? (rule?.target ?? 'all')
        : 'all',
    marketRegion: scope === 'market' ? ((rule?.target as MarketRegion) ?? 'cn') : 'cn',
    alertType: rule?.alertType ?? 'price_cross',
    severity: rule?.severity ?? 'warning',
    enabled: rule?.enabled ?? true,
    priceDirection:
      direction === 'above' || direction === 'below'
        ? direction
        : ('above' as 'above' | 'below'),
    changeDirection:
      direction === 'up' || direction === 'down' ? direction : ('up' as 'up' | 'down'),
    crossDirection:
      direction === 'bullish_cross' || direction === 'bearish_cross'
        ? direction
        : ('bullish_cross' as 'bullish_cross' | 'bearish_cross'),
    stopLossMode: (params.mode as PortfolioStopLossMode) ?? 'near',
    marketLightStatuses:
      Array.isArray(params.statuses) && params.statuses.length > 0
        ? (params.statuses as MarketLightStatus[])
        : (['red', 'yellow'] as MarketLightStatus[]),
    price: str(params.price),
    changePct: str(params.changePct),
    multiplier: str(params.multiplier),
    window: params.window != null ? str(params.window) : '20',
    period: params.period != null ? str(params.period) : '12',
    threshold: str(params.threshold),
    fastPeriod: params.fastPeriod != null ? str(params.fastPeriod) : '12',
    slowPeriod: params.slowPeriod != null ? str(params.slowPeriod) : '26',
    signalPeriod: params.signalPeriod != null ? str(params.signalPeriod) : '9',
    kPeriod: params.kPeriod != null ? str(params.kPeriod) : '3',
    dPeriod: params.dPeriod != null ? str(params.dPeriod) : '3',
    minDrop: params.minDrop != null ? str(params.minDrop) : '10',
  };
}

interface AlertRuleFormProps {
  onSubmit: (payload: AlertRuleCreateRequest) => Promise<boolean | void> | boolean | void;
  /**
   * 编辑模式：传入既有规则时表单预填该规则，提交走 onSubmitUpdate 而不是 onSubmit。
   * 后端 PATCH /alerts/rules/{id} 一直支持部分更新，但 UI 此前只有创建表单，
   * 改一个阈值只能删掉整条规则重建。
   */
  initialRule?: AlertRuleItem | null;
  onSubmitUpdate?: (payload: AlertRuleUpdateRequest) => Promise<boolean | void> | boolean | void;
  isSubmitting?: boolean;
}

function isPortfolioScope(scope: AlertTargetScope): boolean {
  return scope === 'portfolio_holdings' || scope === 'portfolio_account';
}

function defaultAlertTypeForScope(scope: AlertTargetScope): AlertType {
  if (scope === 'market') return 'market_light_status';
  return scope === 'portfolio_account' ? 'portfolio_stop_loss' : 'price_cross';
}

function optionsForScope(scope: AlertTargetScope, language: UiLanguage) {
  if (language === 'zh') {
    if (scope === 'market') return MARKET_ALERT_TYPE_OPTIONS;
    return scope === 'portfolio_account' ? PORTFOLIO_ALERT_TYPE_OPTIONS : SYMBOL_ALERT_TYPE_OPTIONS;
  }
  if (scope === 'market') return ALERT_MARKET_TYPE_OPTIONS[language];
  return scope === 'portfolio_account' ? ALERT_PORTFOLIO_TYPE_OPTIONS[language] : ALERT_SYMBOL_TYPE_OPTIONS[language];
}

export const AlertRuleForm: React.FC<AlertRuleFormProps> = ({
  onSubmit,
  initialRule = null,
  onSubmitUpdate,
  isSubmitting = false,
}) => {
  const { language } = useUiLanguage();
  const text = ALERT_FORM_TEXT[language];
  const initial = useMemo(() => deriveInitialFormState(initialRule), [initialRule]);
  const [name, setName] = useState(initial.name);
  const [targetScope, setTargetScope] = useState<AlertTargetScope>(initial.targetScope);
  const [target, setTarget] = useState(initial.target);
  const [portfolioTarget, setPortfolioTarget] = useState(initial.portfolioTarget);
  const [marketRegion, setMarketRegion] = useState<MarketRegion>(initial.marketRegion);
  const [accounts, setAccounts] = useState<PortfolioAccountItem[]>([]);
  const [accountsError, setAccountsError] = useState<string | null>(null);
  const [alertType, setAlertType] = useState<AlertType>(initial.alertType);
  const [severity, setSeverity] = useState<AlertSeverity>(initial.severity);
  const [enabled, setEnabled] = useState(initial.enabled);
  const [priceDirection, setPriceDirection] = useState<'above' | 'below'>(initial.priceDirection);
  const [changeDirection, setChangeDirection] = useState<'up' | 'down'>(initial.changeDirection);
  const [thresholdDirection, setThresholdDirection] = useState<'above' | 'below'>('above');
  const [crossDirection, setCrossDirection] = useState<'bullish_cross' | 'bearish_cross'>(initial.crossDirection);
  const [stopLossMode, setStopLossMode] = useState<PortfolioStopLossMode>(initial.stopLossMode);
  const [price, setPrice] = useState(initial.price);
  const [changePct, setChangePct] = useState(initial.changePct);
  const [multiplier, setMultiplier] = useState(initial.multiplier);
  const [window, setWindow] = useState(initial.window);
  const [period, setPeriod] = useState(initial.period);
  const [threshold, setThreshold] = useState(initial.threshold);
  const [fastPeriod, setFastPeriod] = useState(initial.fastPeriod);
  const [slowPeriod, setSlowPeriod] = useState(initial.slowPeriod);
  const [signalPeriod, setSignalPeriod] = useState(initial.signalPeriod);
  const [kPeriod, setKPeriod] = useState(initial.kPeriod);
  const [dPeriod, setDPeriod] = useState(initial.dPeriod);
  const [marketLightStatuses, setMarketLightStatuses] = useState<MarketLightStatus[]>(initial.marketLightStatuses);
  const [minDrop, setMinDrop] = useState(initial.minDrop);
  const [formError, setFormError] = useState<string | null>(null);
  const isEdit = initialRule != null;

  useEffect(() => {
    if (!isPortfolioScope(targetScope)) return undefined;
    let cancelled = false;
    void portfolioApi.getAccounts(false)
      .then((response) => {
        if (cancelled) return;
        setAccounts(response.accounts ?? []);
        setAccountsError(null);
      })
      .catch((error: unknown) => {
        if (cancelled) return;
        setAccounts([]);
        setAccountsError(error instanceof Error ? error.message : text.accountLoadFailed);
      });
    return () => {
      cancelled = true;
    };
  }, [targetScope, text.accountLoadFailed]);

  const alertTypeOptions = useMemo(() => optionsForScope(targetScope, language), [language, targetScope]);
  const portfolioTargetOptions = useMemo(() => [
    { value: 'all', label: text.allAccounts },
    ...accounts.map((account) => ({
      value: String(account.id),
      label: `${account.name} #${account.id}`,
    })),
  ], [accounts, text.allAccounts]);

  const resetParameters = (nextType: AlertType) => {
    if (nextType === 'price_cross') {
      setPriceDirection('above');
      setPrice('');
    } else if (nextType === 'price_change_percent') {
      setChangeDirection('up');
      setChangePct('');
    } else if (nextType === 'volume_spike') {
      setMultiplier('');
    } else if (nextType === 'ma_price_cross') {
      setThresholdDirection('above');
      setWindow('20');
    } else if (nextType === 'rsi_threshold') {
      setThresholdDirection('above');
      setPeriod('12');
      setThreshold('');
    } else if (nextType === 'macd_cross') {
      setCrossDirection('bullish_cross');
      setFastPeriod('12');
      setSlowPeriod('26');
      setSignalPeriod('9');
    } else if (nextType === 'kdj_cross') {
      setCrossDirection('bullish_cross');
      setPeriod('9');
      setKPeriod('3');
      setDPeriod('3');
    } else if (nextType === 'cci_threshold') {
      setThresholdDirection('above');
      setPeriod('14');
      setThreshold('');
    } else if (nextType === 'portfolio_stop_loss') {
      setStopLossMode('near');
    } else if (nextType === 'market_light_status') {
      setMarketLightStatuses(['red', 'yellow']);
    } else if (nextType === 'market_light_score_drop') {
      setMinDrop('10');
    }
  };

  const toggleMarketLightStatus = (status: MarketLightStatus) => {
    setMarketLightStatuses((current) => (
      current.includes(status)
        ? current.filter((item) => item !== status)
        : [...current, status]
    ));
  };

  const parsePositiveNumber = (value: string, label: string): number | null => {
    const parsed = Number(value);
    if (!Number.isFinite(parsed) || parsed <= 0) {
      setFormError(formatUiText(text.positiveNumber, { label }));
      return null;
    }
    return parsed;
  };

  const parseIntegerInRange = (value: string, label: string, min = 2, max = 250): number | null => {
    const parsed = Number(value);
    if (!Number.isInteger(parsed) || parsed < min || parsed > max) {
      setFormError(formatUiText(text.integerRange, { label, min, max }));
      return null;
    }
    return parsed;
  };

  const parseFiniteNumber = (value: string, label: string): number | null => {
    if (value.trim() === '') {
      setFormError(formatUiText(text.required, { label }));
      return null;
    }
    const parsed = Number(value);
    if (!Number.isFinite(parsed)) {
      setFormError(formatUiText(text.finiteNumber, { label }));
      return null;
    }
    return parsed;
  };

  const parseRsiThreshold = (value: string): number | null => {
    const parsed = parseFiniteNumber(value, text.rsiThreshold);
    if (parsed == null) return null;
    if (parsed < 0 || parsed > 100) {
      setFormError(text.rsiRange);
      return null;
    }
    return parsed;
  };

  const ensureRequiredBarsWithinLimit = (label: string, requiredBars: number): boolean => {
    if (requiredBars > MAX_REQUESTED_DAYS) {
      setFormError(formatUiText(text.requiredBarsLimit, { label, requiredBars, max: MAX_REQUESTED_DAYS }));
      return false;
    }
    return true;
  };

  const buildParameters = (): AlertRuleCreateRequest['parameters'] | null => {
    if (alertType === 'price_cross') {
      const parsedPrice = parsePositiveNumber(price, text.priceThreshold);
      if (parsedPrice == null) return null;
      return { direction: priceDirection, price: parsedPrice };
    }
    if (alertType === 'price_change_percent') {
      const parsedChangePct = parsePositiveNumber(changePct, text.changePctThreshold);
      if (parsedChangePct == null) return null;
      return { direction: changeDirection, changePct: parsedChangePct };
    }
    if (alertType === 'volume_spike') {
      const parsedMultiplier = parsePositiveNumber(multiplier, text.volumeMultiplier);
      if (parsedMultiplier == null) return null;
      return { multiplier: parsedMultiplier };
    }
    if (alertType === 'ma_price_cross') {
      const parsedWindow = parseIntegerInRange(window, text.maWindow);
      if (parsedWindow == null) return null;
      return { direction: thresholdDirection, window: parsedWindow };
    }
    if (alertType === 'rsi_threshold') {
      const parsedPeriod = parseIntegerInRange(period, text.rsiPeriod);
      const parsedThreshold = parseRsiThreshold(threshold);
      if (parsedPeriod == null || parsedThreshold == null) return null;
      return { direction: thresholdDirection, period: parsedPeriod, threshold: parsedThreshold };
    }
    if (alertType === 'macd_cross') {
      const parsedFast = parseIntegerInRange(fastPeriod, text.fastPeriod);
      const parsedSlow = parseIntegerInRange(slowPeriod, text.slowPeriod);
      const parsedSignal = parseIntegerInRange(signalPeriod, text.signalPeriod);
      if (parsedFast == null || parsedSlow == null || parsedSignal == null) return null;
      if (parsedFast >= parsedSlow) {
        setFormError(text.fastLessThanSlow);
        return null;
      }
      if (!ensureRequiredBarsWithinLimit('MACD', parsedSlow + parsedSignal + 1)) return null;
      return {
        direction: crossDirection,
        fastPeriod: parsedFast,
        slowPeriod: parsedSlow,
        signalPeriod: parsedSignal,
      };
    }
    if (alertType === 'kdj_cross') {
      const parsedPeriod = parseIntegerInRange(period, text.kdjPeriod);
      const parsedK = parseIntegerInRange(kPeriod, text.kPeriod);
      const parsedD = parseIntegerInRange(dPeriod, text.dPeriod);
      if (parsedPeriod == null || parsedK == null || parsedD == null) return null;
      if (!ensureRequiredBarsWithinLimit('KDJ', parsedPeriod + parsedK + parsedD + 1)) return null;
      return { direction: crossDirection, period: parsedPeriod, kPeriod: parsedK, dPeriod: parsedD };
    }
    if (alertType === 'cci_threshold') {
      const parsedPeriod = parseIntegerInRange(period, text.cciPeriod);
      const parsedThreshold = parseFiniteNumber(threshold, text.cciThreshold);
      if (parsedPeriod == null || parsedThreshold == null) return null;
      return { direction: thresholdDirection, period: parsedPeriod, threshold: parsedThreshold };
    }
    if (alertType === 'portfolio_stop_loss') {
      return { mode: stopLossMode };
    }
    if (alertType === 'market_light_status') {
      if (marketLightStatuses.length === 0) {
        setFormError(text.noMarketStatus);
        return null;
      }
      return { statuses: marketLightStatuses };
    }
    if (alertType === 'market_light_score_drop') {
      const parsedMinDrop = parsePositiveNumber(minDrop, text.scoreDropThreshold);
      if (parsedMinDrop == null) return null;
      return { minDrop: parsedMinDrop };
    }
    return {};
  };

  const handleScopeChange = (value: string) => {
    const nextScope = value as AlertTargetScope;
    const nextType = defaultAlertTypeForScope(nextScope);
    setTargetScope(nextScope);
    setAlertType(nextType);
    setPortfolioTarget('all');
    setMarketRegion('cn');
    resetParameters(nextType);
    setFormError(null);
  };

  const handleSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    let resolvedTarget = target.trim();
    if (targetScope === 'single_symbol') {
      const targetValidation = validateStockCode(target);
      if (!targetValidation.valid) {
        setFormError(language === 'en' ? text.invalidStockCode : (targetValidation.message ?? text.invalidStockCode));
        return;
      }
      resolvedTarget = targetValidation.normalized;
    } else if (targetScope === 'watchlist') {
      resolvedTarget = 'default';
    } else if (targetScope === 'market') {
      resolvedTarget = marketRegion;
    } else {
      resolvedTarget = portfolioTarget;
    }

    const parameters = buildParameters();
    if (parameters == null) return;

    setFormError(null);
    const basePayload = {
      name: name.trim() || undefined,
      targetScope,
      target: resolvedTarget,
      alertType,
      parameters,
      severity,
      enabled,
    };
    // 编辑模式走 PATCH 的部分更新：只发改动过的字段由后端 exclude_unset 处理，
    // 这里仍然给全量是为了让「清空某个参数」也能生效。
    const submitted = isEdit && onSubmitUpdate
      ? await onSubmitUpdate(basePayload as AlertRuleUpdateRequest)
      : await onSubmit(basePayload);
    if (submitted === false) return;
    setName('');
    setTarget('');
    setPortfolioTarget('all');
    setMarketRegion('cn');
    setPrice('');
    setChangePct('');
    setMultiplier('');
    setWindow('20');
    setPeriod('12');
    setThreshold('');
    setFastPeriod('12');
    setSlowPeriod('26');
    setSignalPeriod('9');
    setKPeriod('3');
    setDPeriod('3');
    setMarketLightStatuses(['red', 'yellow']);
    setMinDrop('10');
    resetParameters(alertType);
    setEnabled(true);
  };

  const renderTargetControl = () => {
    if (targetScope === 'single_symbol') {
      return (
        <Input
          label={text.targetCode}
          value={target}
          onChange={(event) => setTarget(event.target.value)}
          placeholder="600519 / AAPL / hk00700"
          disabled={isSubmitting}
        />
      );
    }
    if (targetScope === 'watchlist') {
      return (
        <Input
          label={text.target}
          value="default"
          onChange={() => undefined}
          disabled
        />
      );
    }
    if (targetScope === 'market') {
      return (
        <Select
          label={text.marketRegion}
          value={marketRegion}
          options={ALERT_MARKET_REGION_OPTIONS[language]}
          disabled={isSubmitting}
          onChange={(value) => setMarketRegion(value as MarketRegion)}
        />
      );
    }
    return (
      <div className="space-y-2">
        <Select
          label={text.account}
          value={portfolioTarget}
          options={portfolioTargetOptions}
          disabled={isSubmitting}
          onChange={setPortfolioTarget}
        />
        {accountsError ? <p role="alert" className="text-xs text-warning">{accountsError}</p> : null}
      </div>
    );
  };

  return (
    <Card title={text.cardTitle} subtitle={text.cardSubtitle} variant="bordered" padding="md">
      <form className="space-y-4" noValidate onSubmit={(event) => void handleSubmit(event)}>
        <div className="grid gap-4 md:grid-cols-2">
          <Input
            label={text.ruleName}
            value={name}
            onChange={(event) => setName(event.target.value)}
            placeholder={text.ruleNamePlaceholder}
            disabled={isSubmitting}
          />
          <Select
            label={text.targetScope}
            value={targetScope}
            options={language === 'zh' ? TARGET_SCOPE_OPTIONS : ALERT_TARGET_SCOPE_OPTIONS[language]}
            disabled={isSubmitting}
            onChange={handleScopeChange}
          />
          {renderTargetControl()}
          <Select
            label={text.ruleType}
            value={alertType}
            options={alertTypeOptions}
            disabled={isSubmitting}
            onChange={(value) => {
              const nextType = value as AlertType;
              setAlertType(nextType);
              resetParameters(nextType);
            }}
          />
          <Select
            label={text.severity}
            value={severity}
            options={language === 'zh' ? SEVERITY_OPTIONS : ALERT_SEVERITY_OPTIONS[language]}
            disabled={isSubmitting}
            onChange={(value) => setSeverity(value as AlertSeverity)}
          />
        </div>

        {alertType === 'price_cross' ? (
          <div className="grid gap-4 md:grid-cols-2">
            <Select
              label={text.direction}
              value={priceDirection}
              options={language === 'zh' ? PRICE_DIRECTION_OPTIONS : ALERT_PRICE_DIRECTION_OPTIONS[language]}
              disabled={isSubmitting}
              onChange={(value) => setPriceDirection(value as 'above' | 'below')}
            />
            <Input
              label={text.priceThreshold}
              type="number"
              min="0"
              step="0.0001"
              value={price}
              onChange={(event) => setPrice(event.target.value)}
              disabled={isSubmitting}
            />
          </div>
        ) : null}

        {alertType === 'price_change_percent' ? (
          <div className="grid gap-4 md:grid-cols-2">
            <Select
              label={text.direction}
              value={changeDirection}
              options={language === 'zh' ? CHANGE_DIRECTION_OPTIONS : ALERT_CHANGE_DIRECTION_OPTIONS[language]}
              disabled={isSubmitting}
              onChange={(value) => setChangeDirection(value as 'up' | 'down')}
            />
            <Input
              label={text.changePctThreshold}
              type="number"
              min="0"
              step="0.01"
              value={changePct}
              onChange={(event) => setChangePct(event.target.value)}
              disabled={isSubmitting}
            />
          </div>
        ) : null}

        {alertType === 'volume_spike' ? (
          <Input
            label={text.volumeMultiplier}
            type="number"
            min="0"
            step="0.01"
            value={multiplier}
            onChange={(event) => setMultiplier(event.target.value)}
            disabled={isSubmitting}
          />
        ) : null}

        {alertType === 'ma_price_cross' ? (
          <div className="grid gap-4 md:grid-cols-2">
            <Select
              label={text.maDirection}
              value={thresholdDirection}
              options={language === 'zh' ? THRESHOLD_DIRECTION_OPTIONS : ALERT_THRESHOLD_DIRECTION_OPTIONS[language]}
              disabled={isSubmitting}
              onChange={(value) => setThresholdDirection(value as 'above' | 'below')}
            />
            <Input
              label={text.maWindow}
              type="number"
              min="2"
              max="250"
              step="1"
              value={window}
              onChange={(event) => setWindow(event.target.value)}
              disabled={isSubmitting}
            />
          </div>
        ) : null}

        {alertType === 'rsi_threshold' ? (
          <div className="grid gap-4 md:grid-cols-3">
            <Select
              label={text.thresholdDirection}
              value={thresholdDirection}
              options={language === 'zh' ? THRESHOLD_DIRECTION_OPTIONS : ALERT_THRESHOLD_DIRECTION_OPTIONS[language]}
              disabled={isSubmitting}
              onChange={(value) => setThresholdDirection(value as 'above' | 'below')}
            />
            <Input
              label={text.rsiPeriod}
              type="number"
              min="2"
              max="250"
              step="1"
              value={period}
              onChange={(event) => setPeriod(event.target.value)}
              disabled={isSubmitting}
            />
            <Input
              label={text.rsiThreshold}
              type="number"
              min="0"
              max="100"
              step="0.01"
              value={threshold}
              onChange={(event) => setThreshold(event.target.value)}
              disabled={isSubmitting}
            />
          </div>
        ) : null}

        {alertType === 'macd_cross' ? (
          <div className="grid gap-4 md:grid-cols-4">
            <Select
              label={text.crossDirection}
              value={crossDirection}
              options={language === 'zh' ? CROSS_DIRECTION_OPTIONS : ALERT_CROSS_DIRECTION_OPTIONS[language]}
              disabled={isSubmitting}
              onChange={(value) => setCrossDirection(value as 'bullish_cross' | 'bearish_cross')}
            />
            <Input
              label={text.fastPeriod}
              type="number"
              min="2"
              max="250"
              step="1"
              value={fastPeriod}
              onChange={(event) => setFastPeriod(event.target.value)}
              disabled={isSubmitting}
            />
            <Input
              label={text.slowPeriod}
              type="number"
              min="2"
              max="250"
              step="1"
              value={slowPeriod}
              onChange={(event) => setSlowPeriod(event.target.value)}
              disabled={isSubmitting}
            />
            <Input
              label={text.signalPeriod}
              type="number"
              min="2"
              max="250"
              step="1"
              value={signalPeriod}
              onChange={(event) => setSignalPeriod(event.target.value)}
              disabled={isSubmitting}
            />
          </div>
        ) : null}

        {alertType === 'kdj_cross' ? (
          <div className="grid gap-4 md:grid-cols-4">
            <Select
              label={text.crossDirection}
              value={crossDirection}
              options={language === 'zh' ? CROSS_DIRECTION_OPTIONS : ALERT_CROSS_DIRECTION_OPTIONS[language]}
              disabled={isSubmitting}
              onChange={(value) => setCrossDirection(value as 'bullish_cross' | 'bearish_cross')}
            />
            <Input
              label={text.kdjPeriod}
              type="number"
              min="2"
              max="250"
              step="1"
              value={period}
              onChange={(event) => setPeriod(event.target.value)}
              disabled={isSubmitting}
            />
            <Input
              label={text.kPeriod}
              type="number"
              min="2"
              max="250"
              step="1"
              value={kPeriod}
              onChange={(event) => setKPeriod(event.target.value)}
              disabled={isSubmitting}
            />
            <Input
              label={text.dPeriod}
              type="number"
              min="2"
              max="250"
              step="1"
              value={dPeriod}
              onChange={(event) => setDPeriod(event.target.value)}
              disabled={isSubmitting}
            />
          </div>
        ) : null}

        {alertType === 'cci_threshold' ? (
          <div className="grid gap-4 md:grid-cols-3">
            <Select
              label={text.thresholdDirection}
              value={thresholdDirection}
              options={language === 'zh' ? THRESHOLD_DIRECTION_OPTIONS : ALERT_THRESHOLD_DIRECTION_OPTIONS[language]}
              disabled={isSubmitting}
              onChange={(value) => setThresholdDirection(value as 'above' | 'below')}
            />
            <Input
              label={text.cciPeriod}
              type="number"
              min="2"
              max="250"
              step="1"
              value={period}
              onChange={(event) => setPeriod(event.target.value)}
              disabled={isSubmitting}
            />
            <Input
              label={text.cciThreshold}
              type="number"
              step="0.01"
              value={threshold}
              onChange={(event) => setThreshold(event.target.value)}
              disabled={isSubmitting}
            />
          </div>
        ) : null}

        {alertType === 'portfolio_stop_loss' ? (
          <Select
            label={text.stopLossMode}
            value={stopLossMode}
            options={language === 'zh' ? STOP_LOSS_MODE_OPTIONS : ALERT_STOP_LOSS_MODE_OPTIONS[language]}
            disabled={isSubmitting}
            onChange={(value) => setStopLossMode(value as PortfolioStopLossMode)}
          />
        ) : null}

        {alertType === 'market_light_status' ? (
          <div className="space-y-2">
            <div className="text-sm font-medium text-foreground">{text.triggerStatus}</div>
            <div className="grid gap-3 sm:grid-cols-2">
              {(language === 'zh' ? MARKET_LIGHT_STATUS_OPTIONS : ALERT_MARKET_LIGHT_STATUS_OPTIONS[language]).map((option) => (
                <Checkbox
                  key={option.value}
                  label={option.label}
                  checked={marketLightStatuses.includes(option.value)}
                  disabled={isSubmitting}
                  onChange={() => toggleMarketLightStatus(option.value)}
                />
              ))}
            </div>
          </div>
        ) : null}

        {alertType === 'market_light_score_drop' ? (
          <Input
            label={text.scoreDropThreshold}
            type="number"
            min="0"
            max="100"
            step="1"
            value={minDrop}
            onChange={(event) => setMinDrop(event.target.value)}
            disabled={isSubmitting}
          />
        ) : null}

        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <Checkbox
            label={text.enableAfterCreate}
            checked={enabled}
            onChange={(event) => setEnabled(event.target.checked)}
            disabled={isSubmitting}
          />
          <Button type="submit" isLoading={isSubmitting} loadingText={isEdit ? text.saving : text.creating}>
            {isEdit ? text.save : text.create}
          </Button>
        </div>
        {formError ? <p role="alert" className="text-sm text-danger">{formError}</p> : null}
      </form>
    </Card>
  );
};
