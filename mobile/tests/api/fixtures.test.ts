import { authRequests, authResponses } from '../fixtures/auth';
import { categoriesResponse } from '../fixtures/categories';
import { profileRequests, profileResponses } from '../fixtures/profile';

describe('provisional backend fixtures', () => {
  it('uses the same account for register, login and own profile', () => {
    expect(authResponses.register.success.status).toBe(201);
    expect(authResponses.login.success.status).toBe(200);
    expect(authResponses.register.success.body.user.email).toBe(authRequests.register.email);
    expect(authResponses.login.success.body.user.email).toBe(authRequests.login.email);
    expect(authResponses.login.success.body.user).toEqual(profileResponses.getMe.success.body);
    expect(authResponses.login.success.body.tokenType).toBe('bearer');
  });

  it('reuses a backend category ID across request and response fixtures', () => {
    const [category] = categoriesResponse.body.items;
    const [interest] = profileRequests.update.interests;
    expect(category.id).toBe('acf3dc9b-9dc2-5ba2-8515-266a6f2cdad1');
    expect(interest).toEqual({ categoryId: category.id, experienceLevel: 'beginner' });
    expect(profileResponses.updateMe.success.body.interests).toEqual([
      { ...interest, categoryName: category.name },
    ]);
    expect(profileResponses.updateMe.clearInterests.body.interests).toEqual([]);
  });

  it('omits private fields and hides a bio under review on the public profile', () => {
    const profile = profileResponses.getPublic.success.body;
    const ownProfile = profileResponses.updateMe.success.body;
    expect(profile.id).toBe(ownProfile.id);
    expect(ownProfile.bioStatus).toBe('under_review');
    expect(ownProfile.bio).toEqual(expect.any(String));
    expect(profile.bio).toBeNull();
    expect(Object.keys(profile).sort()).toEqual([
      'bio', 'displayName', 'id', 'interests', 'isBlockedByMe', 'memberSince',
      'photoUrl', 'trust', 'verifiedStudent',
    ]);
  });

  it.each([
    ['register duplicate address', authResponses.register.duplicateEmail, 409, 'EMAIL_ALREADY_REGISTERED'],
    ['register banned address', authResponses.register.bannedEmail, 409, 'EMAIL_BANNED'],
    ['register validation', authResponses.register.invalidInput, 422, 'VALIDATION_FAILED'],
    ['invalid login', authResponses.login.invalidCredentials, 401, 'INVALID_CREDENTIALS'],
    ['suspended login', authResponses.login.suspended, 403, 'ACCOUNT_SUSPENDED'],
    ['empty login password', authResponses.login.invalidInput, 422, 'VALIDATION_FAILED'],
    ['login throttling', authResponses.login.rateLimited, 429, 'TOO_MANY_LOGIN_ATTEMPTS'],
    ['reset request validation', authResponses.requestReset.invalidInput, 422, 'VALIDATION_FAILED'],
    ['expired reset link', authResponses.confirmReset.invalidToken, 400, 'RESET_TOKEN_INVALID'],
    ['reset password validation', authResponses.confirmReset.invalidInput, 422, 'VALIDATION_FAILED'],
    ['missing profile session', profileResponses.getMe.unauthenticated, 401, 'UNAUTHENTICATED'],
    ['suspended profile session', profileResponses.updateMe.suspended, 403, 'ACCOUNT_SUSPENDED'],
    ['unknown interest category', profileResponses.updateMe.invalidInput, 422, 'VALIDATION_FAILED'],
    ['missing public profile', profileResponses.getPublic.notFound, 404, 'NOT_FOUND'],
  ] as const)('matches the backend problem for %s', (_name, response, status, code) => {
    expect(response.status).toBe(status);
    expect(response.body).toEqual(expect.objectContaining({ status, code }));
    expect(response.headers['Content-Type']).toBe('application/problem+json');
  });

  it('models bodyless reset and logout successes', () => {
    expect(authResponses.requestReset.success).toEqual({ status: 202, body: null });
    expect(authResponses.confirmReset.success).toEqual({ status: 204, body: null });
    expect(authResponses.logout.success).toEqual({ status: 204, body: null });
  });
});
