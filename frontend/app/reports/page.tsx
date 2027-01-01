'use client';

import { useEffect, useState } from 'react';
import { Download } from 'lucide-react';
import { FeatureGuard, MetricCard, ModuleShell, PageHeader } from '@/components/edu-shell';
import { apiClient } from '@/lib/api-client';
import { useAuth } from '@/lib/auth-context';

interface OverviewMetrics {
  tenant_uid: string;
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

function ReportsContent() {
  const { hasFeature, hasRole } = useAuth();
  const [overview, setOverview] = useState<OverviewMetrics | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiClient
      .get<OverviewMetrics>('/api/v1/reports/overview')
      .then((data) => {
        setOverview(data);
        setError(null);
      })
      .catch((err) => {
        setError(err instanceof Error ? err.message : 'Failed to load reports.');
      });
  }, []);

  async function downloadCsv(endpoint: string, fallbackName: string) {
    setError(null);
    try {
      await apiClient.downloadFile(endpoint, fallbackName);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Export failed.');
    }
  }

  const exportsList = [
    {
      show: hasFeature('students.import_export'),
      label: 'Students Directory CSV',
      endpoint: '/api/v1/reports/export/students.csv',
      filename: 'students.csv',
    },
    {
      show: hasFeature('attendance'),
      label: 'Attendance Register CSV',
      endpoint: '/api/v1/reports/export/attendance.csv',
      filename: 'attendance.csv',
    },
    {
      show: hasFeature('academics'),
      label: 'Academic Grades CSV',
      endpoint: '/api/v1/reports/export/grades.csv',
      filename: 'grades.csv',
    },
    {
      show: hasFeature('fees') && hasRole('institution_admin', 'admin', 'principal', 'accountant', 'registrar'),
      label: 'Fee Invoices CSV',
      endpoint: '/api/v1/reports/export/fees.csv',
      filename: 'fees.csv',
    },
    {
      show: hasFeature('payroll') && hasRole('institution_admin', 'admin', 'principal', 'hr_manager', 'accountant'),
      label: 'Payroll Disbursement CSV',
      endpoint: '/api/v1/reports/export/payroll.csv',
      filename: 'payroll.csv',
    },
  ].filter((x) => x.show);

  return (
    <>
      <PageHeader
        eyebrow="Governance"
        title="Operational & Compliance Reporting"
        description="Live institutional indicators and CSV exports strictly scoped to your enabled modules and role."
      />

      {error && (
        <div className="mb-6 rounded-xl border border-rose-500/40 bg-rose-500/10 p-3 text-sm text-rose-200">
          {error}
        </div>
      )}

      <div className="mb-6 grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        {overview?.students_total !== undefined && (
          <MetricCard label="Learners" value={String(overview.students_total)} delta="Active" tone="cyan" />
        )}
        {overview?.grades_recorded !== undefined && (
          <MetricCard label="Grades Recorded" value={String(overview.grades_recorded)} delta="Assessments" tone="emerald" />
        )}
        {overview?.fees_billed_total !== undefined && (
          <MetricCard
            label="Fees Billed"
            value={`₹${overview.fees_billed_total.toLocaleString()}`}
            delta={`Collected ₹${(overview.fees_collected_total ?? 0).toLocaleString()}`}
            tone="amber"
          />
        )}
        {overview?.monthly_payroll_total !== undefined && (
          <MetricCard
            label="Monthly Payroll"
            value={`₹${overview.monthly_payroll_total.toLocaleString()}`}
            delta={`${overview.staff_total ?? 0} active staff`}
            tone="violet"
          />
        )}
      </div>

      <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-6">
        <h3 className="text-lg font-semibold text-white">Module CSV Exports</h3>
        <p className="mt-1 text-sm text-slate-400">
          Exports are sanitized against spreadsheet formula injection and gated by your licensed modules.
        </p>
        {exportsList.length === 0 ? (
          <p className="mt-4 text-sm text-slate-400">No exportable modules are enabled for your role/plan.</p>
        ) : (
          <div className="mt-4 flex flex-wrap gap-3">
            {exportsList.map((ex) => (
              <button
                key={ex.endpoint}
                type="button"
                onClick={() => downloadCsv(ex.endpoint, ex.filename)}
                className="inline-flex items-center gap-2 rounded-xl bg-cyan-500 px-4 py-2.5 text-sm font-semibold text-slate-950 hover:bg-cyan-400"
              >
                <Download className="h-4 w-4" />
                {ex.label}
              </button>
            ))}
          </div>
        )}
      </div>
    </>
  );
}

export default function ReportsPage() {
  return (
    <ModuleShell title="Reports" activeKey="reports">
      <FeatureGuard feature="reports">
        <ReportsContent />
      </FeatureGuard>
    </ModuleShell>
  );
}
