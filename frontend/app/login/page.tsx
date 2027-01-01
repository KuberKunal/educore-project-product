'use client';

import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useState, type FormEvent } from 'react';
import { bootstrapOwner, login } from '@/lib/auth';
import { useAuth } from '@/lib/auth-context';

export default function LoginPage() {
  const router = useRouter();
  const { refreshAuth } = useAuth();
  const [mode, setMode] = useState<'login' | 'bootstrap'>('login');
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [tenantUid, setTenantUid] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const res =
        mode === 'login'
          ? await login({ email, password, tenant_uid: tenantUid || undefined })
          : await bootstrapOwner({ name, email, password });

      await refreshAuth();
      if (res.user.is_platform_owner && !res.user.tenant_uid) {
        router.push('/vendor');
      } else {
        router.push('/dashboard');
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Authentication failed.');
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-950 p-6 text-slate-100">
      <div className="w-full max-w-md rounded-3xl border border-slate-800 bg-slate-900/80 p-8 shadow-2xl shadow-cyan-950/20 backdrop-blur-sm">
        <div className="mb-6 text-center">
          <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-cyan-500/15 text-xl font-bold text-cyan-300 ring-1 ring-cyan-500/20">
            EC
          </div>
          <p className="text-xs uppercase tracking-[0.25em] text-cyan-400">Staff &amp; Vendor Portal</p>
          <h1 className="mt-3 text-2xl font-semibold text-white">
            {mode === 'login' ? 'Sign in to EduCore' : 'Initialize Platform Vendor'}
          </h1>
          <p className="mt-1 text-xs text-slate-400">
            Restricted to authorized institution staff and platform vendor only.
          </p>
        </div>

        <div className="mb-6 grid grid-cols-2 gap-2 rounded-xl border border-slate-800 bg-slate-950 p-1 text-xs">
          <button
            type="button"
            onClick={() => {
              setMode('login');
              setError(null);
            }}
            className={`rounded-lg py-2 font-medium transition ${
              mode === 'login' ? 'bg-cyan-500 text-slate-950' : 'text-slate-300 hover:text-white'
            }`}
          >
            Sign in
          </button>
          <button
            type="button"
            onClick={() => {
              setMode('bootstrap');
              setError(null);
            }}
            className={`rounded-lg py-2 font-medium transition ${
              mode === 'bootstrap' ? 'bg-cyan-500 text-slate-950' : 'text-slate-300 hover:text-white'
            }`}
          >
            First-Time Setup
          </button>
        </div>

        {error && (
          <div className="mb-4 rounded-xl border border-rose-500/40 bg-rose-500/10 px-3 py-2.5 text-sm text-rose-200">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          {mode === 'bootstrap' && (
            <div>
              <label htmlFor="name" className="mb-1.5 block text-sm text-slate-300">
                Vendor Full Name
              </label>
              <input
                id="name"
                type="text"
                required
                placeholder="Platform Owner"
                value={name}
                onChange={(e) => setName(e.target.value)}
                className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2.5 text-sm text-white outline-none transition focus:border-cyan-500"
              />
            </div>
          )}

          {mode === 'login' && (
            <div>
              <label htmlFor="tenant" className="mb-1.5 block text-sm text-slate-300">
                Institution Tenant ID <span className="text-xs text-slate-500">(optional for vendor)</span>
              </label>
              <input
                id="tenant"
                type="text"
                placeholder="e.g. greenwood-high"
                value={tenantUid}
                onChange={(e) => setTenantUid(e.target.value)}
                className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2.5 text-sm text-white outline-none transition focus:border-cyan-500"
              />
            </div>
          )}

          <div>
            <label htmlFor="email" className="mb-1.5 block text-sm text-slate-300">
              Email address
            </label>
            <input
              id="email"
              type="email"
              required
              autoComplete="email"
              placeholder="name@institution.edu"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2.5 text-sm text-white outline-none transition focus:border-cyan-500"
            />
          </div>

          <div>
            <label htmlFor="password" className="mb-1.5 block text-sm text-slate-300">
              Password
            </label>
            <input
              id="password"
              type="password"
              required
              autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
              minLength={mode === 'bootstrap' ? 8 : 1}
              placeholder="••••••••"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2.5 text-sm text-white outline-none transition focus:border-cyan-500"
            />
            {mode === 'bootstrap' && (
              <p className="mt-1 text-[11px] text-slate-400">
                Minimum 8 chars with uppercase, lowercase, and a number. Locked permanently once set.
              </p>
            )}
          </div>

          <button
            type="submit"
            disabled={loading}
            className="flex w-full items-center justify-center rounded-xl bg-cyan-500 px-4 py-3 text-sm font-semibold text-slate-950 transition hover:bg-cyan-400 disabled:opacity-60"
          >
            {loading ? 'Authenticating...' : mode === 'login' ? 'Sign in' : 'Initialize Vendor Account'}
          </button>
        </form>

        <div className="mt-6 flex items-center justify-between border-t border-slate-800 pt-4 text-xs text-slate-400">
          <span>Accounts provisioned by institution admin.</span>
          <Link href="/" className="text-cyan-300 hover:text-cyan-200">
            Back home
          </Link>
        </div>
      </div>
    </div>
  );
}
