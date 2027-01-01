'use client';

import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useState, type ReactNode } from 'react';
import {
  AlertTriangle,
  ArrowRight,
  BookOpen,
  BriefcaseBusiness,
  Building2,
  ClipboardCheck,
  CreditCard,
  FileText,
  GraduationCap,
  LayoutDashboard,
  Lock,
  LogOut,
  Menu,
  Settings,
  ShieldCheck,
  SlidersHorizontal,
  Users,
  X,
} from 'lucide-react';
import { useAuth } from '@/lib/auth-context';

export type ModuleKey =
  | 'vendor'
  | 'dashboard'
  | 'students'
  | 'teachers'
  | 'attendance'
  | 'academics'
  | 'fees'
  | 'payroll'
  | 'reports'
  | 'settings';

interface NavConfig {
  key: ModuleKey;
  label: string;
  href: string;
  icon: typeof LayoutDashboard;
  featureKey?: string;
  roles?: string[];
  vendorOnly?: boolean;
  institutionOnly?: boolean;
}

const navItems: NavConfig[] = [
  { key: 'vendor', label: 'Vendor Console', href: '/vendor', icon: SlidersHorizontal, vendorOnly: true },
  { key: 'dashboard', label: 'Dashboard', href: '/dashboard', icon: LayoutDashboard, institutionOnly: true },
  { key: 'students', label: 'Students', href: '/students', icon: Users, featureKey: 'students', institutionOnly: true },
  { key: 'teachers', label: 'Faculty & Staff', href: '/teachers', icon: GraduationCap, featureKey: 'teachers', institutionOnly: true },
  { key: 'attendance', label: 'Attendance', href: '/attendance', icon: ClipboardCheck, featureKey: 'attendance', institutionOnly: true },
  { key: 'academics', label: 'Academics', href: '/academics', icon: BookOpen, featureKey: 'academics', institutionOnly: true },
  {
    key: 'fees',
    label: 'Fees & Billing',
    href: '/fees',
    icon: CreditCard,
    featureKey: 'fees',
    roles: ['institution_admin', 'admin', 'principal', 'accountant', 'registrar'],
    institutionOnly: true,
  },
  {
    key: 'payroll',
    label: 'Payroll',
    href: '/payroll',
    icon: BriefcaseBusiness,
    featureKey: 'payroll',
    roles: ['institution_admin', 'admin', 'principal', 'hr_manager', 'accountant'],
    institutionOnly: true,
  },
  { key: 'reports', label: 'Reports', href: '/reports', icon: FileText, featureKey: 'reports', institutionOnly: true },
  { key: 'settings', label: 'Settings', href: '/settings', icon: Settings, institutionOnly: true },
];

export function ModuleShell({
  title,
  activeKey,
  children,
}: {
  title: string;
  activeKey: ModuleKey;
  children: ReactNode;
}) {
  const router = useRouter();
  const { user, loading, signOut, hasFeature, hasRole } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);

  const visibleNav = navItems.filter((item) => {
    if (!user) return false;
    if (item.vendorOnly) return user.is_platform_owner;
    if (item.institutionOnly && user.is_platform_owner && !user.tenant_uid) {
      return false;
    }
    if (item.featureKey && !hasFeature(item.featureKey)) return false;
    if (item.roles && !hasRole(...item.roles)) return false;
    return true;
  });

  async function handleSignOut() {
    await signOut();
    router.push('/login');
  }

  const sidebarContent = (
    <>
      <div className="mb-8 flex items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-cyan-500/15 text-sm font-bold text-cyan-300 ring-1 ring-cyan-500/20">
            EC
          </div>
          <div>
            <p className="text-lg font-semibold text-white">EduCore</p>
            <p className="text-xs text-slate-400">
              {user?.is_platform_owner && !user.tenant_uid
                ? 'Vendor Control Plane'
                : user?.entitlements?.institution_type === 'college'
                ? 'College ERP'
                : 'School & College ERP'}
            </p>
          </div>
        </div>
        <button
          type="button"
          aria-label="Close navigation menu"
          onClick={() => setMobileOpen(false)}
          className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-white lg:hidden"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      <nav className="space-y-1">
        {visibleNav.map(({ key, label, href, icon: Icon }) => {
          const isActive = key === activeKey;
          return (
            <Link
              key={key}
              href={href}
              onClick={() => setMobileOpen(false)}
              className={[
                'flex items-center justify-between rounded-xl border px-3 py-2.5 text-sm transition-colors',
                isActive
                  ? 'border-cyan-500/40 bg-cyan-500/10 text-cyan-200'
                  : 'border-transparent text-slate-300 hover:border-slate-700 hover:bg-slate-800/60 hover:text-white',
              ].join(' ')}
            >
              <span className="flex items-center gap-3">
                <Icon className="h-4 w-4" />
                {label}
              </span>
              <ArrowRight className="h-3.5 w-3.5 opacity-60" />
            </Link>
          );
        })}
      </nav>

      <div className="mt-10 rounded-2xl border border-emerald-500/20 bg-emerald-500/5 p-4">
        <div className="mb-2 flex items-center gap-2 text-emerald-300">
          <ShieldCheck className="h-4 w-4" />
          <span className="text-sm font-medium">Workspace Status</span>
        </div>
        {loading ? (
          <p className="text-xs text-slate-400">Verifying session...</p>
        ) : user ? (
          <>
            <p className="text-xs font-medium text-white">
              {user.tenant_name || 'Platform Vendor'}
            </p>
            <p className="mt-0.5 text-xs text-slate-300">
              {user.tenant_uid ? `ID: ${user.tenant_uid}` : 'Global Vendor Account'}
            </p>
            <p className="mt-1 text-xs text-emerald-400">
              {user.name} · {user.role.replace('_', ' ')}
            </p>
            {user.entitlements?.plan_code && (
              <p className="mt-1 text-[11px] uppercase tracking-wider text-cyan-300">
                Plan: {user.entitlements.plan_code}
              </p>
            )}
          </>
        ) : (
          <p className="text-xs text-amber-300">Sign in required</p>
        )}
      </div>
    </>
  );

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <div className="mx-auto flex min-h-screen max-w-7xl">
        {/* Desktop Sidebar */}
        <aside className="hidden w-72 shrink-0 border-r border-slate-800 bg-slate-900/80 p-6 lg:block">
          {sidebarContent}
        </aside>

        {/* Mobile Drawer */}
        {mobileOpen && (
          <div className="fixed inset-0 z-50 flex lg:hidden">
            <div
              className="fixed inset-0 bg-black/70"
              onClick={() => setMobileOpen(false)}
            />
            <aside className="relative z-10 w-72 max-w-[85vw] overflow-y-auto border-r border-slate-800 bg-slate-900 p-6">
              {sidebarContent}
            </aside>
          </div>
        )}

        <main className="flex-1 min-w-0">
          <header className="border-b border-slate-800 bg-slate-900/60 px-4 py-4 backdrop-blur-md sm:px-6">
            <div className="flex items-center justify-between gap-4">
              <div className="flex items-center gap-3">
                <button
                  type="button"
                  aria-label="Open navigation menu"
                  onClick={() => setMobileOpen(true)}
                  className="rounded-lg border border-slate-700 bg-slate-800 p-2 text-slate-200 hover:bg-slate-700 lg:hidden"
                >
                  <Menu className="h-5 w-5" />
                </button>
                <div>
                  <p className="text-xs uppercase tracking-[0.2em] text-cyan-400">Operations</p>
                  <h1 className="mt-1 text-2xl font-semibold text-white">{title}</h1>
                </div>
              </div>

              <div className="flex items-center gap-3">
                {user ? (
                  <button
                    type="button"
                    onClick={handleSignOut}
                    className="inline-flex items-center gap-2 rounded-lg border border-slate-700 bg-slate-800 px-3 py-2 text-sm text-slate-100 hover:border-slate-500 hover:bg-slate-700"
                  >
                    <LogOut className="h-4 w-4" />
                    <span className="hidden sm:inline">Sign out</span>
                  </button>
                ) : (
                  <Link
                    href="/login"
                    className="inline-flex items-center gap-2 rounded-lg bg-cyan-500 px-3 py-2 text-sm font-semibold text-slate-950 hover:bg-cyan-400"
                  >
                    Sign in
                  </Link>
                )}
              </div>
            </div>
          </header>

          {user && !user.entitlements?.subscription_active && (
            <div className="mx-4 mt-4 flex items-center gap-3 rounded-2xl border border-rose-500/40 bg-rose-500/10 p-4 text-sm text-rose-200 sm:mx-6">
              <AlertTriangle className="h-5 w-5 shrink-0" />
              <span>
                {user.entitlements.subscription_message ||
                  'Your institution subscription is suspended or expired. Contact your platform vendor.'}
              </span>
            </div>
          )}

          <div className="p-4 sm:p-6">{children}</div>
        </main>
      </div>
    </div>
  );
}

export function FeatureGuard({
  feature,
  roles,
  vendorOnly = false,
  children,
}: {
  feature?: string;
  roles?: string[];
  vendorOnly?: boolean;
  children: ReactNode;
}) {
  const { user, loading, hasFeature, hasRole } = useAuth();

  if (loading) {
    return (
      <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-8 text-center text-sm text-slate-400">
        Verifying permissions and licensed modules...
      </div>
    );
  }

  if (!user) {
    return <AuthNotice message="Please sign in with your staff or vendor credentials to access this workspace." />;
  }

  if (vendorOnly && !user.is_platform_owner) {
    return (
      <div className="rounded-2xl border border-rose-500/30 bg-rose-500/10 p-6 text-sm text-rose-200">
        <div className="flex items-center gap-2 font-semibold">
          <Lock className="h-4 w-4" />
          Vendor Control Plane Restricted
        </div>
        <p className="mt-2 text-rose-100/80">
          This area is strictly restricted to the platform owner.
        </p>
      </div>
    );
  }

  if (user.is_platform_owner && !vendorOnly && !user.tenant_uid) {
    return (
      <div className="rounded-2xl border border-cyan-500/30 bg-cyan-500/10 p-6 text-sm text-cyan-100">
        <p className="font-semibold">Vendor Account Active</p>
        <p className="mt-1 text-slate-300">
          Manage your client schools, colleges, pricing plans, and module toggles from the Vendor Console.
        </p>
        <Link
          href="/vendor"
          className="mt-3 inline-flex rounded-lg bg-cyan-500 px-3 py-1.5 text-xs font-semibold text-slate-950 hover:bg-cyan-400"
        >
          Open Vendor Console
        </Link>
      </div>
    );
  }

  if (feature && !hasFeature(feature)) {
    return (
      <div className="rounded-2xl border border-amber-500/30 bg-amber-500/10 p-6 text-sm text-amber-100">
        <div className="flex items-center gap-2 font-semibold text-amber-200">
          <Lock className="h-4 w-4" />
          Module Not Enabled
        </div>
        <p className="mt-2 text-amber-100/80">
          This module is turned off or not included in your institution&apos;s current subscription plan. Contact your vendor to enable or swap this function.
        </p>
      </div>
    );
  }

  if (roles && !hasRole(...roles)) {
    return (
      <div className="rounded-2xl border border-rose-500/30 bg-rose-500/10 p-6 text-sm text-rose-200">
        <div className="flex items-center gap-2 font-semibold">
          <Lock className="h-4 w-4" />
          Insufficient Staff Role
        </div>
        <p className="mt-2 text-rose-100/80">
          Your current staff role ({user.role}) does not have permission to access this module.
        </p>
      </div>
    );
  }

  return <>{children}</>;
}

export function MetricCard({
  label,
  value,
  delta,
  tone = 'cyan',
}: {
  label: string;
  value: string;
  delta: string;
  tone?: 'cyan' | 'emerald' | 'amber' | 'violet';
}) {
  const toneClasses = {
    cyan: 'border-cyan-500/20 bg-cyan-500/5 text-cyan-200',
    emerald: 'border-emerald-500/20 bg-emerald-500/5 text-emerald-200',
    amber: 'border-amber-500/20 bg-amber-500/5 text-amber-200',
    violet: 'border-violet-500/20 bg-violet-500/5 text-violet-200',
  };

  return (
    <div className={`rounded-2xl border p-4 ${toneClasses[tone]}`}>
      <p className="text-xs uppercase tracking-[0.2em] text-slate-400">{label}</p>
      <div className="mt-3 flex items-end justify-between gap-3">
        <p className="text-2xl font-semibold text-white">{value}</p>
        <span className="rounded-full border border-slate-700 bg-slate-900/60 px-2 py-0.5 text-[11px] text-slate-200">
          {delta}
        </span>
      </div>
    </div>
  );
}

export function ModulePanel({
  title,
  description,
  action,
}: {
  title: string;
  description: string;
  action: string;
}) {
  return (
    <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
      <div className="flex items-center justify-between gap-3">
        <div>
          <p className="text-sm font-semibold text-white">{title}</p>
          <p className="mt-1 text-sm text-slate-400">{description}</p>
        </div>
        <span className="rounded-full border border-cyan-500/30 bg-cyan-500/10 px-2.5 py-1 text-[11px] font-medium text-cyan-300">
          {action}
        </span>
      </div>
    </div>
  );
}

export function PageHeader({
  eyebrow,
  title,
  description,
}: {
  eyebrow: string;
  title: string;
  description: string;
}) {
  return (
    <div className="mb-6 flex flex-col gap-3 md:flex-row md:items-end md:justify-between">
      <div>
        <p className="text-xs uppercase tracking-[0.2em] text-cyan-400">{eyebrow}</p>
        <h2 className="mt-2 text-2xl font-semibold text-white">{title}</h2>
      </div>
      <p className="max-w-xl text-sm text-slate-400">{description}</p>
    </div>
  );
}

export function SectionCard({
  icon: Icon,
  title,
  note,
}: {
  icon: typeof Building2;
  title: string;
  note: string;
}) {
  return (
    <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4 hover:border-slate-700 transition-colors">
      <div className="mb-3 flex items-center gap-3">
        <div className="rounded-xl bg-cyan-500/10 p-2 text-cyan-300 ring-1 ring-cyan-500/20">
          <Icon className="h-4 w-4" />
        </div>
        <h3 className="font-medium text-white">{title}</h3>
      </div>
      <p className="text-sm text-slate-400">{note}</p>
    </div>
  );
}

export function AuthNotice({ message }: { message: string }) {
  return (
    <div className="rounded-2xl border border-amber-500/30 bg-amber-500/10 p-4 text-sm text-amber-200">
      <p>{message}</p>
      <Link
        href="/login"
        className="mt-3 inline-flex rounded-lg bg-cyan-500 px-3 py-1.5 text-xs font-semibold text-slate-950 hover:bg-cyan-400"
      >
        Go to sign in
      </Link>
    </div>
  );
}
