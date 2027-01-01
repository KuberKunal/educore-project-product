'use client';

import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { CheckCircle2, PlayCircle } from 'lucide-react';
import { FeatureGuard, MetricCard, ModuleShell, PageHeader } from '@/components/edu-shell';
import { apiClient } from '@/lib/api-client';

interface PayrollItem {
  id: number;
  staff_uid: string;
  employee_code: string;
  staff_name: string;
  department: string;
  base_salary: string;
  allowances: string;
  deductions: string;
  net_salary: string;
  payment_status: string;
}

interface PayrollRun {
  id: number;
  uid: string;
  month: number;
  year: number;
  status: string;
  total_gross: string;
  total_deductions: string;
  total_net: string;
  items: PayrollItem[];
}

const PAYROLL_ROLES = ['institution_admin', 'admin', 'principal', 'hr_manager', 'accountant'];

function PayrollContent() {
  const now = new Date();
  const [runs, setRuns] = useState<PayrollRun[]>([]);
  const [selectedRunId, setSelectedRunId] = useState<number | null>(null);
  const [month, setMonth] = useState(String(now.getMonth() + 1));
  const [year, setYear] = useState(String(now.getFullYear()));
  const [error, setError] = useState<string | null>(null);

  const loadRuns = useCallback(async () => {
    try {
      setError(null);
      const data = await apiClient.get<PayrollRun[]>('/api/v1/payroll/runs');
      setRuns(data);
      if (data.length > 0) {
        setSelectedRunId((prev) => (prev && data.some((r) => r.id === prev) ? prev : data[0].id));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load payroll runs.');
    }
  }, []);

  useEffect(() => {
    loadRuns();
  }, [loadRuns]);

  async function handleGenerateRun(e: FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      const created = await apiClient.post<PayrollRun>('/api/v1/payroll/runs', {
        month: Number(month),
        year: Number(year),
      });
      setSelectedRunId(created.id);
      await loadRuns();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to generate payroll run.');
    }
  }

  async function handleMarkItemPaid(item: PayrollItem) {
    setError(null);
    try {
      await apiClient.patch(`/api/v1/payroll/items/${item.id}`, {
        payment_status: item.payment_status === 'paid' ? 'pending' : 'paid',
      });
      await loadRuns();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to update payslip.');
    }
  }

  async function handleFinalizeRun(runId: number) {
    setError(null);
    try {
      await apiClient.post(`/api/v1/payroll/runs/${runId}/finalize`);
      await loadRuns();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to finalize payroll run.');
    }
  }

  const activeRun = runs.find((r) => r.id === selectedRunId) || runs[0] || null;

  return (
    <>
      <PageHeader
        eyebrow="HR & Payroll"
        title="Monthly payroll runs & disbursement"
        description="Generate monthly payroll runs from active staff rosters, manage deductions/allowances, and mark payslips paid."
      />

      {error && (
        <div className="mb-6 rounded-xl border border-rose-500/40 bg-rose-500/10 p-3 text-sm text-rose-200">
          {error}
        </div>
      )}

      <form
        onSubmit={handleGenerateRun}
        className="mb-6 flex flex-wrap items-center gap-3 rounded-2xl border border-slate-800 bg-slate-900/70 p-4"
      >
        <select
          value={month}
          onChange={(e) => setMonth(e.target.value)}
          className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
        >
          {Array.from({ length: 12 }, (_, i) => i + 1).map((m) => (
            <option key={m} value={m}>
              Month {String(m).padStart(2, '0')}
            </option>
          ))}
        </select>
        <input
          type="number"
          min={2020}
          max={2100}
          value={year}
          onChange={(e) => setYear(e.target.value)}
          className="w-28 rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
        />
        <button
          type="submit"
          className="inline-flex items-center gap-2 rounded-xl bg-cyan-500 px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-cyan-400"
        >
          <PlayCircle className="h-4 w-4" />
          Generate Monthly Payroll
        </button>

        {runs.length > 0 && (
          <select
            value={activeRun?.id || ''}
            onChange={(e) => setSelectedRunId(Number(e.target.value))}
            className="ml-auto rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
          >
            {runs.map((r) => (
              <option key={r.id} value={r.id}>
                {r.year}-{String(r.month).padStart(2, '0')} ({r.status})
              </option>
            ))}
          </select>
        )}
      </form>

      {activeRun ? (
        <>
          <div className="mb-6 grid gap-4 md:grid-cols-3">
            <MetricCard
              label="Gross Commitment"
              value={`₹${Number(activeRun.total_gross).toLocaleString()}`}
              delta={`${activeRun.items.length} active staff`}
              tone="cyan"
            />
            <MetricCard
              label="Deductions"
              value={`₹${Number(activeRun.total_deductions).toLocaleString()}`}
              delta={`${activeRun.year}-${String(activeRun.month).padStart(2, '0')}`}
              tone="amber"
            />
            <MetricCard
              label="Net Payable"
              value={`₹${Number(activeRun.total_net).toLocaleString()}`}
              delta={activeRun.status.toUpperCase()}
              tone="emerald"
            />
          </div>

          {activeRun.status !== 'paid' && (
            <div className="mb-4 flex justify-end">
              <button
                type="button"
                onClick={() => handleFinalizeRun(activeRun.id)}
                className="inline-flex items-center gap-2 rounded-xl bg-emerald-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-emerald-400"
              >
                <CheckCircle2 className="h-4 w-4" />
                Finalize &amp; Mark All Paid
              </button>
            </div>
          )}

          <div className="overflow-x-auto rounded-2xl border border-slate-800 bg-slate-900/70">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-800 text-xs uppercase text-slate-400">
                <tr>
                  <th className="px-4 py-3">Code</th>
                  <th className="px-4 py-3">Staff</th>
                  <th className="px-4 py-3">Department</th>
                  <th className="px-4 py-3">Base</th>
                  <th className="px-4 py-3">Net</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {activeRun.items.map((it) => (
                  <tr key={it.id} className="hover:bg-slate-800/40">
                    <td className="px-4 py-3 font-mono text-cyan-300">{it.employee_code}</td>
                    <td className="px-4 py-3 font-medium text-white">{it.staff_name}</td>
                    <td className="px-4 py-3 text-slate-300">{it.department}</td>
                    <td className="px-4 py-3 text-slate-300">₹{Number(it.base_salary).toLocaleString()}</td>
                    <td className="px-4 py-3 text-white">₹{Number(it.net_salary).toLocaleString()}</td>
                    <td className="px-4 py-3 uppercase text-xs text-emerald-300">{it.payment_status}</td>
                    <td className="px-4 py-3 text-right">
                      {activeRun.status !== 'paid' && (
                        <button
                          type="button"
                          onClick={() => handleMarkItemPaid(it)}
                          className="rounded-lg border border-slate-700 px-2.5 py-1 text-xs text-slate-200 hover:bg-slate-800"
                        >
                          {it.payment_status === 'paid' ? 'Mark Pending' : 'Mark Paid'}
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      ) : (
        <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-6 text-center text-sm text-slate-400">
          Add active staff in Faculty &amp; Staff first, then click &quot;Generate Monthly Payroll&quot;.
        </div>
      )}
    </>
  );
}

export default function PayrollPage() {
  return (
    <ModuleShell title="Payroll" activeKey="payroll">
      <FeatureGuard feature="payroll" roles={PAYROLL_ROLES}>
        <PayrollContent />
      </FeatureGuard>
    </ModuleShell>
  );
}
