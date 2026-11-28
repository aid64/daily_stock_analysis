import { beforeEach, describe, expect, it, vi } from 'vitest';

import { portfolioApi } from '../portfolio';

const { get, post, put, deleteRequest } = vi.hoisted(() => ({
  get: vi.fn(),
  post: vi.fn(),
  put: vi.fn(),
  deleteRequest: vi.fn(),
}));

vi.mock('../index', () => ({
  default: {
    get,
    post,
    put,
    delete: deleteRequest,
  },
}));

describe('portfolioApi.updateAccount', () => {
  beforeEach(() => {
    get.mockReset();
    post.mockReset();
    put.mockReset();
    deleteRequest.mockReset();
  });

  it('sends only the fields that were provided, in snake_case', async () => {
    // The backend PUT /portfolio/accounts/{id} accepts name, broker, market,
    // base_currency, owner_id and is_active. The frontend had no method for it,
    // so an account could be created and deleted but never edited.
    put.mockResolvedValueOnce({
      data: {
        id: 3,
        owner_id: null,
        name: 'renamed',
        broker: 'huatai',
        market: 'cn',
        base_currency: 'CNY',
        is_active: true,
      },
    });

    const updated = await portfolioApi.updateAccount(3, { name: 'renamed' });

    expect(put).toHaveBeenCalledWith('/api/v1/portfolio/accounts/3', { name: 'renamed' });
    expect(updated.name).toBe('renamed');
  });

  it('maps every editable field', async () => {
    put.mockResolvedValueOnce({ data: { id: 3, name: 'n', is_active: false } });

    await portfolioApi.updateAccount(3, {
      name: 'n',
      broker: 'citic',
      market: 'hk',
      baseCurrency: 'HKD',
      ownerId: 'u1',
      isActive: false,
    });

    expect(put).toHaveBeenCalledWith('/api/v1/portfolio/accounts/3', {
      name: 'n',
      broker: 'citic',
      market: 'hk',
      base_currency: 'HKD',
      owner_id: 'u1',
      is_active: false,
    });
  });

  it('sends an empty body when nothing is provided', async () => {
    put.mockResolvedValueOnce({ data: { id: 3 } });
    await portfolioApi.updateAccount(3, {});
    expect(put).toHaveBeenCalledWith('/api/v1/portfolio/accounts/3', {});
  });

  it('keeps is_active false rather than dropping it', async () => {
    // false is a meaningful value here - a naive `if (payload.isActive)` guard
    // would silently keep the account enabled.
    put.mockResolvedValueOnce({ data: { id: 3 } });
    await portfolioApi.updateAccount(3, { isActive: false });
    const body = put.mock.calls[put.mock.calls.length - 1][1] as Record<string, unknown>;
    expect(body).toHaveProperty('is_active', false);
  });
});
