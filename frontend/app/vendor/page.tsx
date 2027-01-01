'use client';

import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { ArrowLeftRight, Building2, Check, PlusCircle, Shield, Users } from 'lucide-react';
import { FeatureGuard, ModuleShell, PageHeader } from '@/components/edu-shell';
import { apiClient } from '@/lib/api-client';
import { useAuth } from '@/lib/auth-context';

interface FeatureInfo {
  label: string;
  category: string;
  parent: string | null;
  description: string;
}

interface TenantSummary {
  id: number;
  tenant_uid: string;
  name: string;
  is_active: boolean;
  institution_type: 'school' | 'college';
  board_type: string;
  plan_code: 'basic' | 'standard' | 'premium' | 'custom';
  subscription_status: string;
  subscription_expires_at: string | null;
  max_students: number;
  max_staff: number;
  max_users: number;
  max_api_keys: number;
  enabled_features: string[];
  disabled_features: string[];
  effective_features: string[];
  usage: Record<string, number>;
}

interface StaffUser {
  uid: string;
  email: string;
  name: string;
  role: string;
  status: string;
  is_active: boolean;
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

function VendorConsoleContent() {
  const { user } = useAuth();
  const [tenants, setTenants] = useState<TenantSummary[]>([]);
  const [features, setFeatures] = useState<Record<string, FeatureInfo>>({});
  const [services, setServices] = useState<Record<string, { configured: boolean; preview: string | null }>>({});
  const [selectedTenant, setSelectedTenant] = useState<TenantSummary | null>(null);
  const [tenantUsers, setTenantUsers] = useState<StaffUser[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  // Onboard new institution form
  const [newSlug, setNewSlug] = useState('');
  const [newName, setNewName] = useState('');
  const [newType, setNewType] = useState<'school' | 'college'>('school');
  const [newBoard, setNewBoard] = useState('CBSE');
  const [newPlan, setNewPlan] = useState<'basic' | 'standard' | 'premium' | 'custom'>('standard');
  const [adminName, setAdminName] = useState('');
  const [adminEmail, setAdminEmail] = useState('');
  const [adminPassword, setAdminPassword] = useState('');

  // Swap feature form
  const [swapOff, setSwapOff] = useState('');
  const [swapOn, setSwapOn] = useState('');

  // Staff provision form
  const [staffName, setStaffName] = useState('');
  const [staffEmail, setStaffEmail] = useState('');
  const [staffPassword, setStaffPassword] = useState('');
  const [staffRole, setStaffRole] = useState('teacher');

  const loadAll = useCallback(async () => {
    try {
      setError(null);
      const [catRes, tenantsRes, svcRes] = await Promise.all([
        apiClient.get<{ features: Record<string, FeatureInfo> }>('/api/v1/vendor/catalog'),
        apiClient.get<TenantSummary[]>('/api/v1/vendor/tenants'),
        apiClient.get<{ services: Record<string, { configured: boolean; preview: string | null }> }>(
          '/api/v1/vendor/services'
        ),
      ]);
      setFeatures(catRes.features || {});
      setTenants(tenantsRes);
      setServices(svcRes.services || {});
      if (tenantsRes.length > 0) {
        setSelectedTenant((prev) =>
          prev ? tenantsRes.find((t) => t.tenant_uid === prev.tenant_uid) || tenantsRes[0] : tenantsRes[0]
        );
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load vendor console.');
    }
  }, []);

  useEffect(() => {
    if (user?.is_platform_owner) {
      loadAll();
    }
  }, [loadAll, user]);

  useEffect(() => {
    if (!selectedTenant) return;
    apiClient
      .get<StaffUser[]>(`/api/v1/vendor/tenants/${encodeURIComponent(selectedTenant.tenant_uid)}/users`)
      .then(setTenantUsers)
      .catch(() => setTenantUsers([]));
  }, [selectedTenant]);

  async function handleOnboard(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setNotice(null);
    try {
      const created = await apiClient.post<TenantSummary>('/api/v1/vendor/tenants', {
        tenant_uid: newSlug,
        name: newName,
        institution_type: newType,
        board_type: newBoard,
        plan_code: newPlan,
        admin_name: adminName,
        admin_email: adminEmail,
        admin_password: adminPassword,
      });
      setNewSlug('');
      setNewName('');
      setAdminName('');
      setAdminEmail('');
      setAdminPassword('');
      setNotice(`Onboarded ${created.name} (${created.tenant_uid}) on ${created.plan_code} plan.`);
      await loadAll();
      setSelectedTenant(created);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to onboard institution.');
    }
  }

  async function handleToggleFeature(featKey: string) {
    if (!selectedTenant) return;
    setError(null);
    const isCurrentlyOn = selectedTenant.effective_features.includes(featKey);
    try {
      const updated = await apiClient.patch<TenantSummary>(
        `/api/v1/vendor/tenants/${encodeURIComponent(selectedTenant.tenant_uid)}`,
        isCurrentlyOn ? { swap_off: featKey } : { swap_on: featKey }
      );
      setSelectedTenant(updated);
      setTenants((prev) => prev.map((t) => (t.tenant_uid === updated.tenant_uid ? updated : t)));
      setNotice(`Updated '${featKey}' -> ${isCurrentlyOn ? 'TURNED OFF' : 'ENABLED'} for ${updated.name}.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to update module toggle.');
    }
  }

  async function handleSwapFeatures(e: FormEvent) {
    e.preventDefault();
    if (!selectedTenant || (!swapOff && !swapOn)) return;
    setError(null);
    try {
      const updated = await apiClient.patch<TenantSummary>(
        `/api/v1/vendor/tenants/${encodeURIComponent(selectedTenant.tenant_uid)}`,
        { swap_off: swapOff || undefined, swap_on: swapOn || undefined }
      );
      setSelectedTenant(updated);
      setTenants((prev) => prev.map((t) => (t.tenant_uid === updated.tenant_uid ? updated : t)));
      setSwapOff('');
      setSwapOn('');
      setNotice(`Swapped modules for ${updated.name}.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to swap modules.');
    }
  }

  async function handlePlanOrStatusChange(patch: Record<string, unknown>) {
    if (!selectedTenant) return;
    setError(null);
    try {
      const updated = await apiClient.patch<TenantSummary>(
        `/api/v1/vendor/tenants/${encodeURIComponent(selectedTenant.tenant_uid)}`,
        patch
      );
      setSelectedTenant(updated);
      setTenants((prev) => prev.map((t) => (t.tenant_uid === updated.tenant_uid ? updated : t)));
      setNotice(`Saved subscription settings for ${updated.name}.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to update subscription.');
    }
  }

  async function handleProvisionStaff(e: FormEvent) {
    e.preventDefault();
    if (!selectedTenant) return;
    setError(null);
    try {
      await apiClient.post(
        `/api/v1/vendor/tenants/${encodeURIComponent(selectedTenant.tenant_uid)}/users`,
        { name: staffName, email: staffEmail, password: staffPassword, role: staffRole }
      );
      setStaffName('');
      setStaffEmail('');
      setStaffPassword('');
      const refreshed = await apiClient.get<StaffUser[]>(
        `/api/v1/vendor/tenants/${encodeURIComponent(selectedTenant.tenant_uid)}/users`
      );
      setTenantUsers(refreshed);
      setNotice(`Provisioned staff user in ${selectedTenant.name}.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to provision staff user.');
    }
  }

  async function toggleUserActive(u: StaffUser) {
    if (!selectedTenant) return;
    await apiClient.patch(
      `/api/v1/vendor/tenants/${encodeURIComponent(selectedTenant.tenant_uid)}/users/${encodeURIComponent(u.uid)}`,
      { is_active: !u.is_active, status: !u.is_active ? 'approved' : 'suspended' }
    );
    const refreshed = await apiClient.get<StaffUser[]>(
      `/api/v1/vendor/tenants/${encodeURIComponent(selectedTenant.tenant_uid)}/users`
    );
    setTenantUsers(refreshed);
  }

  return (
    <>
      <PageHeader
        eyebrow="Vendor Control Plane"
        title="Schools, Colleges & Pay-Per-Function Licensing"
        description="Onboard institutions, control plans and quotas, toggle or swap functions per customer, and manage staff accounts."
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

      {/* Onboard School/College */}
      <form
        onSubmit={handleOnboard}
        className="mb-8 rounded-2xl border border-slate-800 bg-slate-900/70 p-5"
      >
        <h3 className="mb-4 flex items-center gap-2 text-base font-semibold text-white">
          <PlusCircle className="h-4 w-4 text-cyan-300" />
          Onboard New School or College
        </h3>
        <div className="grid gap-3 md:grid-cols-4">
          <input
            type="text"
            required
            placeholder="Tenant Slug (e.g. apex-college)"
            value={newSlug}
            onChange={(e) => setNewSlug(e.target.value.toLowerCase())}
            className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white outline-none focus:border-cyan-500"
          />
          <input
            type="text"
            required
            placeholder="Institution Name"
            value={newName}
            onChange={(e) => setNewName(e.target.value)}
            className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white outline-none focus:border-cyan-500"
          />
          <select
            value={newType}
            onChange={(e) => setNewType(e.target.value as 'school' | 'college')}
            className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white outline-none focus:border-cyan-500"
          >
            <option value="school">School (K-12)</option>
            <option value="college">College / University</option>
          </select>
          <input
            type="text"
            required
            placeholder="Board / University (CBSE, UGC)"
            value={newBoard}
            onChange={(e) => setNewBoard(e.target.value)}
            className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white outline-none focus:border-cyan-500"
          />
          <select
            value={newPlan}
            onChange={(e) => setNewPlan(e.target.value as 'basic' | 'standard' | 'premium' | 'custom')}
            className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white outline-none focus:border-cyan-500"
          >
            <option value="basic">Basic Plan</option>
            <option value="standard">Standard Plan</option>
            <option value="premium">Premium Plan</option>
            <option value="custom">Custom (A-La-Carte)</option>
          </select>
          <input
            type="text"
            required
            placeholder="Initial Admin Name"
            value={adminName}
            onChange={(e) => setAdminName(e.target.value)}
            className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white outline-none focus:border-cyan-500"
          />
          <input
            type="email"
            required
            placeholder="Admin Email"
            value={adminEmail}
            onChange={(e) => setAdminEmail(e.target.value)}
            className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white outline-none focus:border-cyan-500"
          />
          <div className="flex gap-2">
            <input
              type="password"
              required
              minLength={8}
              placeholder="Admin Password (8+ chars)"
              value={adminPassword}
              onChange={(e) => setAdminPassword(e.target.value)}
              className="flex-1 rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white outline-none focus:border-cyan-500"
            />
            <button
              type="submit"
              className="rounded-xl bg-cyan-500 px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-cyan-400"
            >
              Create
            </button>
          </div>
        </div>
      </form>

      <div className="grid gap-6 lg:grid-cols-[0.9fr_1.5fr]">
        {/* Tenant Roster */}
        <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
          <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold uppercase tracking-wider text-slate-300">
            <Building2 className="h-4 w-4 text-cyan-300" />
            Institutions ({tenants.length})
          </h3>
          <div className="space-y-2">
            {tenants.length === 0 ? (
              <p className="text-sm text-slate-400">No schools or colleges onboarded yet.</p>
            ) : (
              tenants.map((t) => (
                <button
                  key={t.tenant_uid}
                  type="button"
                  onClick={() => setSelectedTenant(t)}
                  className={`w-full rounded-xl border p-3 text-left transition ${
                    selectedTenant?.tenant_uid === t.tenant_uid
                      ? 'border-cyan-500/50 bg-cyan-500/10'
                      : 'border-slate-800 bg-slate-950/60 hover:border-slate-700'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-medium text-white">{t.name}</span>
                    <span
                      className={`rounded-full px-2 py-0.5 text-[10px] uppercase ${
                        t.is_active && t.subscription_status === 'active'
                          ? 'bg-emerald-500/15 text-emerald-300'
                          : 'bg-rose-500/15 text-rose-300'
                      }`}
                    >
                      {t.is_active ? t.subscription_status : 'disabled'}
                    </span>
                  </div>
                  <p className="mt-1 font-mono text-xs text-slate-400">
                    {t.tenant_uid} · {t.institution_type} · {t.plan_code}
                  </p>
                  <p className="mt-1 text-[11px] text-cyan-300">
                    {t.effective_features.length} functions enabled · {t.usage.students ?? 0}/{t.max_students} learners
                  </p>
                </button>
              ))
            )}
          </div>
        </div>

        {/* Selected Institution Controls */}
        {selectedTenant && (
          <div className="space-y-6">
            <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
              <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h3 className="text-lg font-semibold text-white">{selectedTenant.name}</h3>
                  <p className="text-xs text-slate-400">
                    Slug: <span className="font-mono text-cyan-300">{selectedTenant.tenant_uid}</span> ·{' '}
                    {selectedTenant.institution_type.toUpperCase()} ({selectedTenant.board_type})
                  </p>
                </div>
                <div className="flex flex-wrap gap-2">
                  <select
                    value={selectedTenant.plan_code}
                    onChange={(e) => handlePlanOrStatusChange({ plan_code: e.target.value })}
                    className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-white"
                  >
                    <option value="basic">Plan: Basic</option>
                    <option value="standard">Plan: Standard</option>
                    <option value="premium">Plan: Premium</option>
                    <option value="custom">Plan: Custom</option>
                  </select>
                  <select
                    value={selectedTenant.subscription_status}
                    onChange={(e) => handlePlanOrStatusChange({ subscription_status: e.target.value })}
                    className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-white"
                  >
                    <option value="active">Status: Active</option>
                    <option value="trial">Status: Trial</option>
                    <option value="past_due">Status: Past Due</option>
                    <option value="suspended">Status: Suspended</option>
                  </select>
                  <button
                    type="button"
                    onClick={() => handlePlanOrStatusChange({ is_active: !selectedTenant.is_active })}
                    className={`rounded-lg px-3 py-1.5 text-xs font-medium ${
                      selectedTenant.is_active
                        ? 'border border-rose-500/40 text-rose-300 hover:bg-rose-500/10'
                        : 'bg-emerald-500 text-slate-950'
                    }`}
                  >
                    {selectedTenant.is_active ? 'Deactivate Workspace' : 'Activate Workspace'}
                  </button>
                </div>
              </div>

              <p className="mb-3 text-xs uppercase tracking-wider text-slate-400">
                Toggle Functions ON / OFF (Hidden in UI &amp; Blocked in Backend when OFF)
              </p>
              <div className="grid gap-2.5 sm:grid-cols-2">
                {Object.entries(features).map(([key, info]) => {
                  const enabled = selectedTenant.effective_features.includes(key);
                  return (
                    <button
                      key={key}
                      type="button"
                      onClick={() => handleToggleFeature(key)}
                      className={`flex items-start justify-between gap-2 rounded-xl border p-3 text-left transition ${
                        enabled
                          ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-100'
                          : 'border-slate-800 bg-slate-950/70 text-slate-400 hover:border-slate-700'
                      }`}
                    >
                      <div>
                        <p className="text-xs font-semibold text-white">{info.label}</p>
                        <p className="font-mono text-[10px] text-slate-400">{key}</p>
                      </div>
                      <span
                        className={`mt-0.5 inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                          enabled ? 'bg-emerald-500 text-slate-950' : 'bg-slate-800 text-slate-400'
                        }`}
                      >
                        {enabled && <Check className="h-3 w-3" />}
                        {enabled ? 'ON' : 'OFF'}
                      </span>
                    </button>
                  );
                })}
              </div>

              {/* Custom Function Swap */}
              <form onSubmit={handleSwapFeatures} className="mt-5 flex flex-wrap items-center gap-2 border-t border-slate-800 pt-4">
                <ArrowLeftRight className="h-4 w-4 text-cyan-300" />
                <span className="text-xs text-slate-300">Swap Function:</span>
                <select
                  value={swapOff}
                  onChange={(e) => setSwapOff(e.target.value)}
                  className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-white"
                >
                  <option value="">Turn OFF...</option>
                  {selectedTenant.effective_features.map((f) => (
                    <option key={f} value={f}>
                      {f}
                    </option>
                  ))}
                </select>
                <select
                  value={swapOn}
                  onChange={(e) => setSwapOn(e.target.value)}
                  className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-white"
                >
                  <option value="">Enable in its place...</option>
                  {Object.keys(features)
                    .filter((f) => !selectedTenant.effective_features.includes(f))
                    .map((f) => (
                      <option key={f} value={f}>
                        {f}
                      </option>
                    ))}
                </select>
                <button
                  type="submit"
                  className="rounded-lg bg-cyan-500 px-3 py-1.5 text-xs font-semibold text-slate-950 hover:bg-cyan-400"
                >
                  Apply Swap
                </button>
              </form>
            </div>

            {/* Institution Staff Accounts */}
            <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
              <h3 className="mb-3 flex items-center gap-2 text-base font-semibold text-white">
                <Users className="h-4 w-4 text-cyan-300" />
                Institution Staff Logins (Staff Only — No Students/Parents)
              </h3>
              <form onSubmit={handleProvisionStaff} className="mb-4 grid gap-2 sm:grid-cols-5">
                <input
                  type="text"
                  required
                  placeholder="Staff Name"
                  value={staffName}
                  onChange={(e) => setStaffName(e.target.value)}
                  className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white"
                />
                <input
                  type="email"
                  required
                  placeholder="Email"
                  value={staffEmail}
                  onChange={(e) => setStaffEmail(e.target.value)}
                  className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white"
                />
                <input
                  type="password"
                  required
                  minLength={8}
                  placeholder="Password (8+)"
                  value={staffPassword}
                  onChange={(e) => setStaffPassword(e.target.value)}
                  className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white"
                />
                <select
                  value={staffRole}
                  onChange={(e) => setStaffRole(e.target.value)}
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
                  Add Staff
                </button>
              </form>
              <div className="divide-y divide-slate-800 text-xs">
                {tenantUsers.map((u) => (
                  <div key={u.uid} className="flex items-center justify-between py-2.5">
                    <div>
                      <p className="font-medium text-white">
                        {u.name} <span className="text-cyan-300">({u.role})</span>
                      </p>
                      <p className="text-slate-400">{u.email}</p>
                    </div>
                    <button
                      type="button"
                      onClick={() => toggleUserActive(u)}
                      className={`rounded-lg border px-2.5 py-1 ${
                        u.is_active
                          ? 'border-rose-500/30 text-rose-300 hover:bg-rose-500/10'
                          : 'border-emerald-500/30 text-emerald-300 hover:bg-emerald-500/10'
                      }`}
                    >
                      {u.is_active ? 'Suspend' : 'Reactivate'}
                    </button>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Vendor-only Infrastructure Provider Status */}
      <div className="mt-8 rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
        <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold text-white">
          <Shield className="h-4 w-4 text-cyan-300" />
          Global Platform Provider Status (Vendor Only)
        </h3>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          {Object.entries(services).map(([name, info]) => (
            <div key={name} className="rounded-xl border border-slate-800 bg-slate-950/60 p-3 text-xs">
              <div className="flex items-center justify-between">
                <span className="font-mono uppercase text-slate-200">{name}</span>
                <span className={info.configured ? 'text-emerald-300' : 'text-slate-500'}>
                  {info.configured ? 'Ready' : 'Unset'}
                </span>
              </div>
              <p className="mt-1 font-mono text-[11px] text-slate-400">{info.preview || '—'}</p>
            </div>
          ))}
        </div>
      </div>
    </>
  );
}

export default function VendorPage() {
  return (
    <ModuleShell title="Vendor Console" activeKey="vendor">
      <FeatureGuard vendorOnly>
        <VendorConsoleContent />
      </FeatureGuard>
    </ModuleShell>
  );
}
