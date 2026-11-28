import { describe, expect, it } from 'vitest';

import { parseApiError } from '../error';

/**
 * The backend gained two new rejection paths: a 413 from the ASGI body-size
 * middleware and a 400 with file_too_large from the CSV import handler. Neither
 * had a branch here, so both fell through to the generic fallback and the user was
 * shown the raw English payload ("request body too large") with no guidance.
 */

function responseError(status: number, data: unknown) {
  return { response: { status, data, statusText: '' } };
}

describe('parseApiError - upload size rejections', () => {
  it('explains a 413 from the body-size middleware', () => {
    const parsed = parseApiError(
      responseError(413, { detail: { error: 'payload_too_large', message: 'request body too large' } }),
    );
    expect(parsed.title).toContain('超过大小限制');
    expect(parsed.message).toContain('MB');
  });

  it('explains a file_too_large from the CSV handler', () => {
    const parsed = parseApiError(
      responseError(400, { detail: { error: 'file_too_large', message: 'CSV 超过 5MB 限制' } }),
    );
    expect(parsed.title).toContain('超过大小限制');
  });

  it('recognises the raw English message without a code', () => {
    const parsed = parseApiError(responseError(400, 'request body too large'));
    expect(parsed.title).toContain('超过大小限制');
  });

  it('explains 401 as a login problem', () => {
    const parsed = parseApiError(responseError(401, { detail: { error: 'unauthorized' } }));
    expect(parsed.title).toContain('登录');
  });

  it('explains 403 as a permission problem', () => {
    const parsed = parseApiError(responseError(403, { detail: { error: 'env_backup_access_denied' } }));
    expect(parsed.title).toContain('权限');
  });

  it('explains 404 as a missing resource', () => {
    const parsed = parseApiError(responseError(404, { detail: { error: 'not_found' } }));
    expect(parsed.title).toContain('不存在');
  });

  it('explains 429 as rate limiting', () => {
    const parsed = parseApiError(responseError(429, { detail: { error: 'rate_limited' } }));
    expect(parsed.title).toContain('频繁');
  });

  it('no longer shows a bare HTTP status for these codes', () => {
    for (const status of [401, 403, 404, 429]) {
      const parsed = parseApiError(responseError(status, {}));
      expect(parsed.message).not.toContain(`HTTP ${status}`);
    }
  });

  it('does not swallow unrelated 400s', () => {
    const parsed = parseApiError(
      responseError(400, { detail: { error: 'portfolio_oversell', message: 'oversell detected' } }),
    );
    expect(parsed.title).toContain('卖出数量');
  });
});
