import { describe, expect, it } from 'vitest';

import { toCamelCase } from '../utils';

/**
 * toCamelCase is the single conversion point between the backend's snake_case
 * payloads and the camelCase interfaces under src/types. Two things are worth
 * pinning here:
 *
 *  1. it converts deeply, which is what makes nested rule parameters land as the
 *     changePct / fastPeriod fields the UI declares;
 *  2. it converts EVERY key, including ones that are data rather than field names.
 *     That second property is a hazard, not a feature - see the last test.
 */

describe('toCamelCase - field conversion', () => {
  it('converts the list envelope', () => {
    const out = toCamelCase<{ pageSize: number }>({ items: [], total: 0, page: 1, page_size: 20 });
    expect(out.pageSize).toBe(20);
    expect((out as Record<string, unknown>).page_size).toBeUndefined();
  });

  it('converts deeply nested fields', () => {
    const raw = {
      items: [{
        rule_id: 7,
        observed_value: 1.5,
        data_timestamp: '2026-11-27',
        decision_signal_summary: { stock_code: '600519', final_action: 'buy' },
      }],
    };
    const out = toCamelCase<{ items: Array<Record<string, unknown>> }>(raw);
    const item = out.items[0] as {
      ruleId: number;
      observedValue: number;
      decisionSignalSummary: { stockCode: string; finalAction: string };
    };
    expect(item.ruleId).toBe(7);
    expect(item.observedValue).toBe(1.5);
    expect(item.decisionSignalSummary.stockCode).toBe('600519');
    expect(item.decisionSignalSummary.finalAction).toBe('buy');
  });

  it('maps rule parameters onto the declared camelCase fields', () => {
    // Backend keeps parameters as a free-form dict with snake_case keys;
    // AlertRuleParameters declares changePct / fastPeriod / slowPeriod / kPeriod.
    const raw = {
      id: 1, name: 'r', target_scope: 'stock', target: '600519',
      alert_type: 'price_cross', severity: 'warning', enabled: true, source: 'user',
      parameters: { change_pct: 3.5, fast_period: 12, slow_period: 26, k_period: 9 },
    };
    const out = toCamelCase<{
      parameters: {
        changePct: number; fastPeriod: number; slowPeriod: number; kPeriod: number;
        change_pct?: number;
      };
    }>(raw);
    expect(out.parameters.changePct).toBe(3.5);
    expect(out.parameters.fastPeriod).toBe(12);
    expect(out.parameters.slowPeriod).toBe(26);
    expect(out.parameters.kPeriod).toBe(9);
    expect(out.parameters.change_pct).toBeUndefined();
  });

  it('passes null and undefined through', () => {
    expect(toCamelCase(null)).toBeNull();
    expect(toCamelCase(undefined)).toBeUndefined();
  });

  it('leaves already-camel keys alone', () => {
    expect(toCamelCase<{ pageSize: number }>({ pageSize: 5 }).pageSize).toBe(5);
  });
});

describe('toCamelCase - data keys are rewritten too', () => {
  it('mangles symbol and date keys used as dictionary keys', () => {
    // This is not a bug being asserted as correct - it is a hazard recorded so
    // nobody adds a backend response keyed by symbol or date without noticing.
    // A field named by_symbol converts to bySymbol (fine); the keys INSIDE it
    // are also rewritten: '600519.SH' -> '600519Sh', '2026-11-27' -> '20261127'.
    // Any consumer that looks up out.bySymbol['600519.SH'] gets undefined.
    const raw = { by_symbol: { '600519.SH': 10, '2026-11-27': 20 } };
    const out = toCamelCase<{ bySymbol: Record<string, number> }>(raw);
    const keys = Object.keys(out.bySymbol);
    expect(keys).toContain('600519Sh');
    expect(keys).toContain('20261127');
    expect(keys).not.toContain('600519.SH');
    expect(keys).not.toContain('2026-11-27');
  });
});
