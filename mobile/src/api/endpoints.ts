import { apiFetch } from './client';
import type { CategoryList, CurrentUser, LoginRequest, RegisterRequest, TokenResponse, UpdateProfileRequest } from './types';

const post = (body: unknown): RequestInit => ({ method: 'POST', body: JSON.stringify(body) });

export function login(data: LoginRequest): Promise<TokenResponse> {
  return apiFetch<TokenResponse>('/auth/login', post(data));
}

export function register(data: RegisterRequest): Promise<TokenResponse> {
  return apiFetch<TokenResponse>('/auth/register', post(data));
}

export function logout(): Promise<void> {
  return apiFetch<void>('/auth/logout', { method: 'POST' });
}

export function getMe(): Promise<CurrentUser> {
  return apiFetch<CurrentUser>('/users/me');
}

export function updateMe(data: UpdateProfileRequest): Promise<CurrentUser> {
  return apiFetch<CurrentUser>('/users/me', { method: 'PATCH', body: JSON.stringify(data) });
}

export function getCategories(): Promise<CategoryList> {
  return apiFetch<CategoryList>('/categories');
}
