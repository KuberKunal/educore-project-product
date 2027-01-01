'use client';

import Link from 'next/link';
import { useEffect, useState } from 'react';
import {
  Activity,
  ArrowUpRight,
  BookOpen,
  BriefcaseBusiness,
  CreditCard,
  FileText,
  GraduationCap,
  ShieldCheck,
  Users,
} from 'lucide-react';
import {
  FeatureGuard,
  MetricCard,
  ModulePanel,
  ModuleShell,
  PageHeader,
  SectionCard,
} from '@/components/edu-shell';
import { apiClient } from '@/lib/api-client';
import { useAuth } from '@/lib/auth-context';

interface OverviewMetrics {
  tenant_uid: string;
  institution_type: string;
  plan_code: string;
  enabled_features: string[];
  students_total?: number;
  staff_total?: number;
  avg_attendance_pct?: number;
  monthly_payroll_total?: number;
  fees_billed_total?: number;
  fees_collected_total?: number;
  fees_pending_total?: number;
  open_invoices?: number;
  grades_recorded?: number;
}

function DashboardContent() {
  const { user, hasFeature, hasRole } = useAuth();
  const [metrics, setMetrics] = useState<OverviewMetrics | null>(null);
  const [error, setError] = useState<string | null>(null);

  const reportsEnabled = hasFeature('reports');

  useEffect(() => {
    if (!reportsEnabled) {
      setMetrics(null);
      return;
    }
    apiClient
      .get<OverviewMetrics>('/api/v1/reports/overview')
      .then((data) => {
        setMetrics(data);
        setError(null);
      })
      .catch((err) => {
        setError(err instanceof Error ? err.message : 'Unable to load dashboard metrics.');
      });
  }, [reportsEnabled]);

  const showStudents = hasFeature('students');
  const showTeachers = hasFeature('teachers');
  const showAttendance = hasFeature('attendance');
  const showAcademics = hasFeature('academics');
  const showFees =
    hasFeature('fees') && hasRole('institution_admin', 'admin', 'principal', 'accountant', 'registrar');
  const showPayroll =
    hasFeature('payroll') && hasRole('institution_admin', 'admin', 'principal', 'hr_manager', 'accountant');

  const billed = metrics?.fees_billed_total ?? 0;
  const collected = metrics?.fees_collected_total ?? 0;
  const collectionPct = billed > 0 ? Math.round((collected / billed) * 100) : 0;

  return (
    <>
      <PageHeader
        eyebrow={user?.entitlements?.institution_type === 'college' ? 'College Overview' : 'Institution Overview'}
        title={`${user?.tenant_name || 'Institution'} operations`}
        description="Showing only the modules and capabilities licensed and enabled for your institution."
      />

      {error && (
        <div className="mb-6 rounded-2xl border border-rose-500/30 bg-rose-500/10 p-4 text-sm text-rose-200">
          {error}
        </div>
      )}

      {reportsEnabled && (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
          {showStudents && (
            <MetricCard
              label="Active Learners"
              value={metrics?.students_total !== undefined ? String(metrics.students_total) : '—'}
              delta={user?.tenant_uid || 'active'}
              tone="cyan"
            />
          )}
          {showStudents && showAttendance && (
            <MetricCard
              label="Attendance"
              value={metrics?.avg_attendance_pct !== undefined ? `${metrics.avg_attendance_pct.toFixed(1)}%` : '—'}
              delta="Average"
              tone="emerald"
            />
          )}
          {showFees && (
            <MetricCard
              label="Fee Collection"
              value={metrics?.fees_collected_total !== undefined ? `₹${metrics.fees_collected_total.toLocaleString()}` : '—'}
              delta={`${collectionPct}% billed`}
              tone="amber"
            />
          )}
          {showFees && (
            <MetricCard
              label="Open Invoices"
              value={metrics?.open_invoices !== undefined ? String(metrics.open_invoices) : '—'}
              delta={metrics?.fees_pending_total !== undefined ? `₹${metrics.fees_pending_total.toLocaleString()} due` : 'pending'}
              tone="violet"
            />
          )}
        </div>
      )}

      <div className="mt-8 grid gap-6 xl:grid-cols-[1.4fr_0.9fr]">
        <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
          <div className="mb-5 flex items-center justify-between">
            <div>
              <p className="text-xs uppercase tracking-[0.2em] text-cyan-400">Live Signals</p>
              <h3 className="mt-2 text-xl font-semibold text-white">Operations Pulse</h3>
            </div>
            <div className="inline-flex items-center gap-2 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-1 text-xs text-emerald-300">
              <Activity className="h-3.5 w-3.5" />
              {user?.entitlements?.plan_code?.toUpperCase() || 'ACTIVE'}
            </div>
          </div>

          <div className="space-y-4">
            {showStudents && showAttendance && (
              <div>
                <div className="mb-2 flex items-center justify-between text-sm text-slate-300">
                  <span>Average attendance</span>
                  <span className="text-cyan-300">{(metrics?.avg_attendance_pct ?? 0).toFixed(0)}%</span>
                </div>
                <div className="h-2.5 rounded-full bg-slate-800">
                  <div
                    className="h-2.5 rounded-full bg-gradient-to-r from-cyan-500 to-blue-500 transition-all"
                    style={{ width: `${Math.min(100, Math.max(0, metrics?.avg_attendance_pct ?? 0))}%` }}
                  />
                </div>
              </div>
            )}
            {showFees && (
              <div>
                <div className="mb-2 flex items-center justify-between text-sm text-slate-300">
                  <span>Fee collection ratio</span>
                  <span className="text-cyan-300">{collectionPct}%</span>
                </div>
                <div className="h-2.5 rounded-full bg-slate-800">
                  <div
                    className="h-2.5 rounded-full bg-gradient-to-r from-emerald-500 to-cyan-500 transition-all"
                    style={{ width: `${Math.min(100, Math.max(0, collectionPct))}%` }}
                  />
                </div>
              </div>
            )}
            {!showAttendance && !showFees && (
              <p className="text-sm text-slate-400">
                Active licensed modules: {user?.entitlements?.enabled_features.join(', ') || 'None'}.
              </p>
            )}
          </div>
        </div>

        <div className="space-y-4">
          {showAcademics && (
            <ModulePanel
              title="Academic Gradebook"
              description={`${metrics?.grades_recorded ?? 0} grade entries recorded.`}
              action="Academics"
            />
          )}
          {showPayroll && (
            <ModulePanel
              title="Monthly Payroll"
              description={`₹${(metrics?.monthly_payroll_total ?? 0).toLocaleString()} across ${metrics?.staff_total ?? 0} active staff.`}
              action="Payroll"
            />
          )}
          <ModulePanel
            title="Active Entitlements"
            description={`${user?.entitlements?.enabled_features.length ?? 0} modules enabled on ${user?.entitlements?.plan_code || 'custom'} plan.`}
            action="Licensed"
          />
        </div>
      </div>

      <div className="mt-10 grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        {showStudents && (
          <Link href="/students">
            <SectionCard icon={Users} title="Students" note="Enroll, search, update, and manage learner cohorts." />
          </Link>
        )}
        {showTeachers && (
          <Link href="/teachers">
            <SectionCard icon={GraduationCap} title="Faculty & Staff" note="Manage faculty roster, departments, and designations." />
          </Link>
        )}
        {showFees && (
          <Link href="/fees">
            <SectionCard icon={CreditCard} title="Fees & Billing" note="Issue invoices, collect payments, and download receipts." />
          </Link>
        )}
        {showAcademics && (
          <Link href="/academics">
            <SectionCard icon={BookOpen} title="Academics" note="Programs, courses, assessments, and PDF transcripts." />
          </Link>
        )}
        {showPayroll && (
          <Link href="/payroll">
            <SectionCard icon={BriefcaseBusiness} title="Payroll" note="Generate monthly salary runs and payslip disbursements." />
          </Link>
        )}
        {reportsEnabled && (
          <Link href="/reports">
            <SectionCard icon={FileText} title="Reports" note="View permitted metrics and export sanitized CSV reports." />
          </Link>
        )}
        {showAttendance && (
          <Link
            href="/attendance"
            className="rounded-2xl border border-slate-800 bg-gradient-to-br from-cyan-500/10 to-slate-900/90 p-4 hover:border-cyan-500/40"
          >
            <div className="flex items-center justify-between">
              <div>
                <p className="text-xs uppercase tracking-[0.2em] text-cyan-400">Daily / Lecture</p>
                <h3 className="mt-2 text-lg font-semibold text-white">Mark Attendance</h3>
              </div>
              <ArrowUpRight className="h-5 w-5 text-cyan-300" />
            </div>
            <p className="mt-3 text-sm text-slate-300">Single or bulk daily and subject-wise attendance tracking.</p>
          </Link>
        )}
        <Link href="/settings">
          <SectionCard icon={ShieldCheck} title="Settings" note="View plan quotas, manage staff logins, and change password." />
        </Link>
      </div>
    </>
  );
}

export default function DashboardPage() {
  return (
    <ModuleShell title="Dashboard" activeKey="dashboard">
      <FeatureGuard>
        <DashboardContent />
      </FeatureGuard>
    </ModuleShell>
  );
}
