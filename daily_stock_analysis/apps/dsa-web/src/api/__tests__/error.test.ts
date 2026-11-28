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

  it('does not swallow unrelated 400s', () => {
    const parsed = parseApiError(
      responseError(400, { detail: { error: 'portfolio_oversell', message: 'oversell detected' } }),
    );
    expect(parsed.title).toContain('卖出数量');
  });
});
