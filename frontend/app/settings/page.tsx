'use client';

import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { KeyRound, Lock, ShieldCheck, Trash2, Users } from 'lucide-react';
import { FeatureGuard, ModuleShell, PageHeader } from '@/components/edu-shell';
import { apiClient } from '@/lib/api-client';
import { changePassword } from '@/lib/auth';
import { useAuth } from '@/lib/auth-context';

interface ApiKeyItem {
  id: number;
  key_name: string;
  key_prefix: string;
  role: string;
  scopes: string[];
  created_at: string;
  expires_at: string | null;
}

interface StaffUser {
  uid: string;
  email: string;
  name: string;
  role: string;
  status: string;
  is_active: boolean;
}

interface EntitlementSummary {
  tenant_uid: string;
  tenant_name: string;
  institution_type: string;
  plan_code: string;
  subscription_status: string;
  enabled_features: string[];
  quotas: Record<string, number>;
  usage: Record<string, number>;
}

const STAFF_ROLES = [
  'institution_admin',
  'principal',
  'registrar',
  'accountant',
  'hr_manager',
  'hod',
  'teacher',
  'staff',
];

function SettingsContent() {
  const { hasFeature, hasRole } = useAuth();
  const isAdmin = hasRole('institution_admin', 'admin', 'principal');
  const apiKeysEnabled = hasFeature('integrations.api_keys') && hasRole('institution_admin', 'admin');

  const [entitlements, setEntitlements] = useState<EntitlementSummary | null>(null);
  const [staffUsers, setStaffUsers] = useState<StaffUser[]>([]);
  const [keys, setKeys] = useState<ApiKeyItem[]>([]);

  // Staff provisioning
  const [uName, setUName] = useState('');
  const [uEmail, setUEmail] = useState('');
  const [uPass, setUPass] = useState('');
  const [uRole, setURole] = useState('teacher');

  // API keys
  const [keyName, setKeyName] = useState('');
  const [keyRole, setKeyRole] = useState('teacher');
  const [keyExpiryDays, setKeyExpiryDays] = useState('90');
  const [newRawKey, setNewRawKey] = useState<string | null>(null);

  // Change password
  const [currPw, setCurrPw] = useState('');
  const [newPw, setNewPw] = useState('');

  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadSettings = useCallback(async () => {
    try {
      setError(null);
      const ent = await apiClient.get<EntitlementSummary>('/api/v1/institution/entitlements');
      setEntitlements(ent);

      if (isAdmin) {
        const users = await apiClient.get<StaffUser[]>('/api/v1/institution/users');
        setStaffUsers(users);
      }
      if (apiKeysEnabled) {
        const keyList = await apiClient.get<ApiKeyItem[]>('/api/v1/api-keys');
        setKeys(keyList);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load settings.');
    }
  }, [isAdmin, apiKeysEnabled]);

  useEffect(() => {
    loadSettings();
  }, [loadSettings]);

  async function handleCreateStaffUser(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setNotice(null);
    try {
      await apiClient.post('/api/v1/institution/users', {
        name: uName,
        email: uEmail,
        password: uPass,
        role: uRole,
      });
      setUName('');
      setUEmail('');
      setUPass('');
      setNotice('Staff account created.');
      await loadSettings();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create staff user.');
    }
  }

  async function handleToggleUser(u: StaffUser) {
    setError(null);
    await apiClient.patch(`/api/v1/institution/users/${encodeURIComponent(u.uid)}`, {
      is_active: !u.is_active,
      status: !u.is_active ? 'approved' : 'suspended',
    });
    await loadSettings();
  }

  async function handleCreateKey(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setNewRawKey(null);
    try {
      const res = await apiClient.post<{ raw_key: string }>('/api/v1/api-keys', {
        key_name: keyName,
        role: keyRole,
        scopes: ['students:read', 'reports:read'],
        expires_in_days: keyExpiryDays ? Number(keyExpiryDays) : null,
      });
      setNewRawKey(res.raw_key);
      setKeyName('');
      await loadSettings();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create API key.');
    }
  }

  async function handleRevoke(id: number) {
    setError(null);
    try {
      await apiClient.delete(`/api/v1/api-keys/${id}`);
      await loadSettings();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to revoke API key.');
    }
  }

  async function handleChangePassword(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setNotice(null);
    try {
      const res = await changePassword({ current_password: currPw, new_password: newPw });
      setCurrPw('');
      setNewPw('');
      setNotice(res.detail);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to update password.');
    }
  }

  return (
    <>
      <PageHeader
        eyebrow="Administration"
        title="Institution Plan, Staff Accounts & Security"
        description="Inspect licensed modules and usage limits, manage staff logins, and update account credentials."
      />

      {error && (
        <div className="mb-6 rounded-xl border border-rose-500/40 bg-rose-500/10 p-3 text-sm text-rose-200">
          {error}
        </div>
      )}
      {notice && (
        <div className="mb-6 rounded-xl border border-emerald-500/40 bg-emerald-500/10 p-3 text-sm text-emerald-200">
          {notice}
        </div>
      )}

      {/* Plan & Quota Overview */}
      {entitlements && (
        <div className="mb-8 rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <h3 className="flex items-center gap-2 text-base font-semibold text-white">
              <ShieldCheck className="h-4 w-4 text-cyan-300" />
              Subscription &amp; Licensed Modules
            </h3>
            <span className="rounded-full border border-cyan-500/30 bg-cyan-500/10 px-3 py-1 text-xs uppercase text-cyan-200">
              {entitlements.plan_code} · {entitlements.subscription_status}
            </span>
          </div>
          <div className="grid gap-3 sm:grid-cols-4 text-xs">
            {(['students', 'staff', 'users', 'api_keys'] as const).map((k) => (
              <div key={k} className="rounded-xl border border-slate-800 bg-slate-950/60 p-3">
                <p className="uppercase text-slate-400">{k.replace('_', ' ')}</p>
                <p className="mt-1 text-base font-semibold text-white">
                  {entitlements.usage[k] ?? 0} / {entitlements.quotas[`max_${k}`] ?? 0}
                </p>
              </div>
            ))}
          </div>
          <div className="mt-4 flex flex-wrap gap-2">
            {entitlements.enabled_features.map((f) => (
              <span
                key={f}
                className="rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-0.5 font-mono text-[11px] text-emerald-300"
              >
                {f}
              </span>
            ))}
          </div>
        </div>
      )}

      {/* Staff Login Management (Admin / Principal Only) */}
      {isAdmin && (
        <div className="mb-8 rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
          <h3 className="mb-4 flex items-center gap-2 text-base font-semibold text-white">
            <Users className="h-4 w-4 text-cyan-300" />
            Institution Staff User Accounts
          </h3>
          <form onSubmit={handleCreateStaffUser} className="mb-4 grid gap-2 sm:grid-cols-5">
            <input
              type="text"
              required
              placeholder="Staff Name"
              value={uName}
              onChange={(e) => setUName(e.target.value)}
              className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white"
            />
            <input
              type="email"
              required
              placeholder="Staff Email"
              value={uEmail}
              onChange={(e) => setUEmail(e.target.value)}
              className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white"
            />
            <input
              type="password"
              required
              minLength={8}
              placeholder="Password (8+ chars)"
              value={uPass}
              onChange={(e) => setUPass(e.target.value)}
              className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white"
            />
            <select
              value={uRole}
              onChange={(e) => setURole(e.target.value)}
              className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white"
            >
              {STAFF_ROLES.map((r) => (
                <option key={r} value={r}>
                  {r}
                </option>
              ))}
            </select>
            <button
              type="submit"
              className="rounded-xl bg-cyan-500 px-3 py-2 text-xs font-semibold text-slate-950 hover:bg-cyan-400"
            >
              Provision Staff
            </button>
          </form>
          <div className="divide-y divide-slate-800/70 text-xs">
            {staffUsers.map((u) => (
              <div key={u.uid} className="flex items-center justify-between py-2.5">
                <div>
                  <p className="font-medium text-white">
                    {u.name} <span className="text-cyan-300">({u.role})</span>
                  </p>
                  <p className="text-slate-400">{u.email}</p>
                </div>
                <button
                  type="button"
                  onClick={() => handleToggleUser(u)}
                  className={`rounded-lg border px-2.5 py-1 ${
                    u.is_active
                      ? 'border-rose-500/30 text-rose-300 hover:bg-rose-500/10'
                      : 'border-emerald-500/30 text-emerald-300 hover:bg-emerald-500/10'
                  }`}
                >
                  {u.is_active ? 'Suspend' : 'Activate'}
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Integration API Keys (Visible ONLY if licensed AND Admin) */}
      {apiKeysEnabled && (
        <div className="mb-8 rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
          <h3 className="mb-4 text-base font-semibold text-white">Institution Integration API Keys</h3>
          {newRawKey && (
            <div className="mb-4 rounded-xl border border-emerald-500/40 bg-emerald-500/10 p-3 text-xs text-emerald-200">
              <p className="font-semibold">New integration key (shown once — pass via X-API-Key header):</p>
              <p className="mt-1 font-mono text-white break-all">{newRawKey}</p>
            </div>
          )}
          <form onSubmit={handleCreateKey} className="mb-4 flex flex-wrap gap-2">
            <input
              type="text"
              required
              placeholder="Integration name (e.g. Biometric Sync)"
              value={keyName}
              onChange={(e) => setKeyName(e.target.value)}
              className="flex-1 min-w-[200px] rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
            />
            <select
              value={keyRole}
              onChange={(e) => setKeyRole(e.target.value)}
              className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
            >
              {STAFF_ROLES.map((r) => (
                <option key={r} value={r}>
                  {r}
                </option>
              ))}
            </select>
            <input
              type="number"
              min={1}
              max={3650}
              placeholder="Expiry days"
              value={keyExpiryDays}
              onChange={(e) => setKeyExpiryDays(e.target.value)}
              className="w-28 rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
            />
            <button
              type="submit"
              className="inline-flex items-center gap-2 rounded-xl bg-cyan-500 px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-cyan-400"
            >
              <KeyRound className="h-4 w-4" />
              Generate Key
            </button>
          </form>
          <div className="divide-y divide-slate-800/70">
            {keys.length === 0 ? (
              <p className="py-2 text-sm text-slate-400">No active integration keys.</p>
            ) : (
              keys.map((k) => (
                <div key={k.id} className="flex items-center justify-between py-2.5 text-sm">
                  <div>
                    <p className="font-medium text-white">{k.key_name}</p>
                    <p className="font-mono text-xs text-cyan-300">
                      {k.key_prefix}•••••••• · {k.role}
                      {k.expires_at ? ` · exp ${k.expires_at.slice(0, 10)}` : ''}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => handleRevoke(k.id)}
                    className="inline-flex items-center gap-1 rounded-lg border border-rose-500/30 px-2.5 py-1 text-xs text-rose-300 hover:bg-rose-500/10"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                    Revoke
                  </button>
                </div>
              ))
            )}
          </div>
        </div>
      )}

      {/* Password Update */}
      <form
        onSubmit={handleChangePassword}
        className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5"
      >
        <h3 className="mb-4 flex items-center gap-2 text-base font-semibold text-white">
          <Lock className="h-4 w-4 text-cyan-300" />
          Change My Password
        </h3>
        <div className="grid gap-3 sm:grid-cols-3">
          <input
            type="password"
            required
            placeholder="Current password"
            value={currPw}
            onChange={(e) => setCurrPw(e.target.value)}
            className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
          />
          <input
            type="password"
            required
            minLength={8}
            placeholder="New password (8+ chars, upper/lower/digit)"
            value={newPw}
            onChange={(e) => setNewPw(e.target.value)}
            className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
          />
          <button
            type="submit"
            className="rounded-xl bg-cyan-500 px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-cyan-400"
          >
            Update Password
          </button>
        </div>
      </form>
    </>
  );
}

export default function SettingsPage() {
  return (
    <ModuleShell title="Settings" activeKey="settings">
      <FeatureGuard>
        <SettingsContent />
      </FeatureGuard>
    </ModuleShell>
  );
}
