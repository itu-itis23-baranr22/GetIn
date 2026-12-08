import { ApiResponseError, readApiResponse } from '../../src/api/response';
import type { TokenResponse } from '../../src/api/types';
import { authResponses } from '../fixtures/auth';
import { profileResponses } from '../fixtures/profile';

function mockResponse(fixture: {
  status: number;
  body: unknown;
  headers?: Record<string, string>;
}) {
  return {
    status: fixture.status,
    ok: fixture.status >= 200 && fixture.status < 300,
    json: jest.fn().mockResolvedValue(fixture.body),
    headers: new Headers(fixture.headers),
  };
}

describe('readApiResponse', () => {
  it('reads a successful JSON body', async () => {
    const response = mockResponse(authResponses.register.success);
    await expect(readApiResponse<TokenResponse>(response)).resolves.toEqual(
      authResponses.register.success.body,
    );
    expect(response.json).toHaveBeenCalledTimes(1);
  });

  it.each([
    authResponses.requestReset.success,
    authResponses.confirmReset.success,
    authResponses.logout.success,
  ])('skips JSON parsing for an empty $status response', async (fixture) => {
    const response = mockResponse(fixture);
    await expect(readApiResponse(response)).resolves.toBeUndefined();
    expect(response.json).not.toHaveBeenCalled();
  });

  it('reads JSON when another endpoint returns a nonempty 202', async () => {
    const body = { accepted: true };
    const response = mockResponse({
      status: 202, body, headers: { 'Content-Type': 'application/json' },
    });
    await expect(readApiResponse(response)).resolves.toEqual(body);
  });

  it('keeps structured field errors attached to the HTTP error', async () => {
    const fixture = profileResponses.updateMe.invalidInput;
    const result = readApiResponse(mockResponse(fixture));
    await expect(result).rejects.toBeInstanceOf(ApiResponseError);
    await expect(result).rejects.toMatchObject({
      status: 422, problem: fixture.body, message: fixture.body.detail,
    });
  });

  it('preserves Retry-After on rate-limited login', async () => {
    const fixture = authResponses.login.rateLimited;
    await expect(readApiResponse(mockResponse(fixture))).rejects.toMatchObject({
      status: 429, retryAfter: '900', problem: fixture.body,
    });
  });

  it('preserves status when the error body is not JSON', async () => {
    const response = mockResponse({ status: 502, body: null });
    response.json.mockRejectedValueOnce(new SyntaxError('Invalid JSON'));
    await expect(readApiResponse(response)).rejects.toMatchObject({
      status: 502, problem: undefined, message: 'API request failed (502)',
    });
  });

  it('ignores a problem body whose status contradicts the HTTP status', async () => {
    const response = mockResponse({
      status: 503, body: authResponses.login.rateLimited.body,
    });
    await expect(readApiResponse(response)).rejects.toMatchObject({
      status: 503, problem: undefined,
    });
  });

  it('ignores a malformed problem field error', async () => {
    const response = mockResponse({
      status: 422, body: { ...profileResponses.updateMe.invalidInput.body, errors: [null] },
    });
    await expect(readApiResponse(response)).rejects.toMatchObject({
      status: 422, problem: undefined,
    });
  });
});
