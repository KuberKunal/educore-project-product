import { apiClient } from './api-client';

export interface Entitlements {
  institution_type: 'school' | 'college' | 'platform' | null;
  plan_code: string | null;
  subscription_status: string | null;
  subscription_active: boolean;
  subscription_message: string | null;
  enabled_features: string[];
  quotas: {
    max_students?: number;
    max_staff?: number;
    max_users?: number;
    max_api_keys?: number;
  };
}

export interface AuthUser {
  uid: string;
  email: string;
  name: string;
  role: string;
  is_platform_owner: boolean;
  tenant_uid: string | null;
  tenant_name: string | null;
  entitlements: Entitlements;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: AuthUser;
}

export async function login(payload: {
  email: string;
  password: string;
  tenant_uid?: string;
}): Promise<TokenResponse> {
  return apiClient.post<TokenResponse>('/api/v1/auth/login', {
    email: payload.email,
    password: payload.password,
    tenant_uid: payload.tenant_uid?.trim() || null,
  });
}

export async function bootstrapOwner(payload: {
  name: string;
  email: string;
  password: string;
}): Promise<TokenResponse> {
  return apiClient.post<TokenResponse>('/api/v1/auth/bootstrap-owner', payload);
}

export async function logout(): Promise<void> {
  await apiClient.post('/api/v1/auth/logout');
}

export async function getMe(): Promise<{
  user: AuthUser;
  feature_catalog?: Record<string, { label: string; category: string; parent: string | null; description: string }> | null;
}> {
  return apiClient.get('/api/v1/auth/me');
}

export async function changePassword(payload: {
  current_password: string;
  new_password: string;
}): Promise<{ success: boolean; detail: string }> {
  return apiClient.post('/api/v1/auth/change-password', payload);
}
