'use client';

import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { Ban, CreditCard, Download, Layers, X } from 'lucide-react';
import { FeatureGuard, ModuleShell, PageHeader } from '@/components/edu-shell';
import { apiClient } from '@/lib/api-client';
import { subtractMoneyStrings } from '@/lib/api-keys';
import { useAuth } from '@/lib/auth-context';

interface Student {
  uid: string;
  name: string;
  roll_no: string;
}

interface PaymentRecord {
  id: number;
  receipt_no: string;
  amount: string;
  payment_method: string;
  reference_no: string | null;
  paid_at: string;
}

interface Invoice {
  id: number;
  invoice_no: string;
  student_uid: string;
  student_name: string;
  title: string;
  amount: string;
  paid_amount: string;
  due_date: string;
  status: string;
  is_overdue: boolean;
  notes: string | null;
  payments: PaymentRecord[];
}

const FEE_VIEW_ROLES = ['institution_admin', 'admin', 'principal', 'accountant', 'registrar'];
const FEE_WRITE_ROLES = ['institution_admin', 'admin', 'principal', 'accountant'];

function FeesContent() {
  const { hasRole } = useAuth();
  const canWrite = hasRole(...FEE_WRITE_ROLES);

  const [students, setStudents] = useState<Student[]>([]);
  const [invoices, setInvoices] = useState<Invoice[]>([]);
  const [statusFilter, setStatusFilter] = useState('');

  // Single invoice form
  const [studentUid, setStudentUid] = useState('');
  const [title, setTitle] = useState('Term 1 Tuition Fee');
  const [amount, setAmount] = useState('15000.00');
  const [dueDate, setDueDate] = useState(() => new Date().toISOString().slice(0, 10));

  // Bulk invoice modal
  const [showBulk, setShowBulk] = useState(false);
  const [bulkGrade, setBulkGrade] = useState('');
  const [bulkSection, setBulkSection] = useState('');
  const [bulkTitle, setBulkTitle] = useState('Semester Tuition Fee');
  const [bulkAmount, setBulkAmount] = useState('25000.00');

  // Payment modal
  const [payTarget, setPayTarget] = useState<Invoice | null>(null);
  const [payAmount, setPayAmount] = useState('');
  const [payMethod, setPayMethod] = useState<'cash' | 'bank_transfer' | 'upi' | 'card' | 'cheque'>('upi');
  const [payRef, setPayRef] = useState('');
  const [payNotes, setPayNotes] = useState('');

  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    try {
      setError(null);
      const qs = statusFilter ? `?status=${encodeURIComponent(statusFilter)}` : '';
      const [sList, iList] = await Promise.all([
        apiClient.get<Student[]>('/api/v1/students?limit=200'),
        apiClient.get<Invoice[]>(`/api/v1/fees${qs}`),
      ]);
      setStudents(sList);
      setInvoices(iList);
      if (sList.length > 0) {
        setStudentUid((prev) => prev || sList[0].uid);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load fees.');
    }
  }, [statusFilter]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  async function handleCreate(e: FormEvent) {
    e.preventDefault();
    if (!studentUid) return;
    setError(null);
    try {
      await apiClient.post('/api/v1/fees', {
        student_uid: studentUid,
        title,
        amount: Number(amount),
        due_date: dueDate,
      });
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to create invoice.');
    }
  }

  async function handleBulkCreate(e: FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await apiClient.post('/api/v1/fees/bulk', {
        grade: bulkGrade,
        section: bulkSection || null,
        title: bulkTitle,
        amount: Number(bulkAmount),
        due_date: dueDate,
      });
      setShowBulk(false);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to issue bulk invoices.');
    }
  }

  function openPaymentModal(inv: Invoice) {
    const remaining = subtractMoneyStrings(inv.amount, inv.paid_amount);
    setPayTarget(inv);
    setPayAmount(remaining);
    setPayRef('');
    setPayNotes('');
  }

  async function submitPayment(e: FormEvent) {
    e.preventDefault();
    if (!payTarget) return;
    setError(null);
    try {
      await apiClient.post(`/api/v1/fees/${payTarget.id}/pay`, {
        amount: Number(payAmount),
        payment_method: payMethod,
        reference_no: payRef || null,
        notes: payNotes || null,
      });
      setPayTarget(null);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to record payment.');
    }
  }

  async function handleVoid(inv: Invoice) {
    setError(null);
    try {
      await apiClient.post(`/api/v1/fees/${inv.id}/void`);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to void invoice.');
    }
  }

  async function handleDownloadReceipt(inv: Invoice) {
    setError(null);
    try {
      await apiClient.downloadFile(`/api/v1/fees/${inv.id}/receipt/pdf`, `${inv.invoice_no}_receipt.pdf`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to download receipt.');
    }
  }

  return (
    <>
      <PageHeader
        eyebrow="Finance"
        title="Fee Billing, Ledger & Receipts"
        description="Issue single or bulk invoices, record partial/full payments with exact decimal precision, and export PDF receipts."
      />

      {error && (
        <div className="mb-6 rounded-xl border border-rose-500/40 bg-rose-500/10 p-3 text-sm text-rose-200">
          {error}
        </div>
      )}

      {canWrite && (
        <form
          onSubmit={handleCreate}
          className="mb-6 grid gap-3 rounded-2xl border border-slate-800 bg-slate-900/70 p-4 md:grid-cols-5"
        >
          <select
            value={studentUid}
            onChange={(e) => setStudentUid(e.target.value)}
            className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
          >
            {students.length === 0 ? (
              <option value="">No learners available</option>
            ) : (
              students.map((s) => (
                <option key={s.uid} value={s.uid}>
                  {s.roll_no} — {s.name}
                </option>
              ))
            )}
          </select>
          <input
            type="text"
            required
            placeholder="Invoice title"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
          />
          <input
            type="number"
            min={0.01}
            step="0.01"
            required
            placeholder="Amount"
            value={amount}
            onChange={(e) => setAmount(e.target.value)}
            className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
          />
          <input
            type="date"
            required
            value={dueDate}
            onChange={(e) => setDueDate(e.target.value)}
            className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
          />
          <div className="flex gap-2">
            <button
              type="submit"
              disabled={!studentUid}
              className="flex-1 rounded-xl bg-cyan-500 px-3 py-2 text-sm font-semibold text-slate-950 hover:bg-cyan-400 disabled:opacity-50"
            >
              Issue
            </button>
            <button
              type="button"
              onClick={() => setShowBulk(true)}
              className="inline-flex items-center gap-1 rounded-xl border border-cyan-500/40 bg-cyan-500/10 px-3 py-2 text-xs font-medium text-cyan-200 hover:bg-cyan-500/20"
            >
              <Layers className="h-3.5 w-3.5" />
              Bulk
            </button>
          </div>
        </form>
      )}

      <div className="mb-4 flex items-center gap-2 text-xs">
        <span className="text-slate-400">Filter status:</span>
        {(['', 'pending', 'partial', 'overdue', 'paid', 'void'] as const).map((st) => (
          <button
            key={st || 'all'}
            type="button"
            onClick={() => setStatusFilter(st)}
            className={`rounded-lg border px-2.5 py-1 capitalize ${
              statusFilter === st
                ? 'border-cyan-500 bg-cyan-500/15 text-cyan-200'
                : 'border-slate-800 text-slate-400 hover:text-white'
            }`}
          >
            {st || 'All'}
          </button>
        ))}
      </div>

      <div className="overflow-x-auto rounded-2xl border border-slate-800 bg-slate-900/70">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-slate-800 text-xs uppercase text-slate-400">
            <tr>
              <th className="px-4 py-3">Invoice</th>
              <th className="px-4 py-3">Learner</th>
              <th className="px-4 py-3">Title</th>
              <th className="px-4 py-3">Billed / Paid</th>
              <th className="px-4 py-3">Due Date</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/70">
            {invoices.length === 0 ? (
              <tr>
                <td colSpan={7} className="px-4 py-6 text-center text-slate-400">
                  No fee invoices generated yet.
                </td>
              </tr>
            ) : (
              invoices.map((inv) => (
                <tr key={inv.id} className="hover:bg-slate-800/40">
                  <td className="px-4 py-3 font-mono text-cyan-300">{inv.invoice_no}</td>
                  <td className="px-4 py-3 font-medium text-white">{inv.student_name}</td>
                  <td className="px-4 py-3 text-slate-300">
                    {inv.title}
                    {inv.payments.length > 0 && (
                      <span className="block text-[11px] text-slate-400">
                        {inv.payments.length} payment receipt(s)
                      </span>
                    )}
                  </td>
                  <td className="px-4 py-3 text-slate-200">
                    ₹{Number(inv.amount).toLocaleString()} / ₹{Number(inv.paid_amount).toLocaleString()}
                  </td>
                  <td className="px-4 py-3 text-slate-300">{inv.due_date}</td>
                  <td className="px-4 py-3">
                    <span
                      className={`rounded-full px-2 py-0.5 text-[11px] uppercase ${
                        inv.status === 'paid'
                          ? 'bg-emerald-500/15 text-emerald-300'
                          : inv.is_overdue
                          ? 'bg-rose-500/15 text-rose-300'
                          : inv.status === 'void'
                          ? 'bg-slate-800 text-slate-400'
                          : 'bg-amber-500/15 text-amber-300'
                      }`}
                    >
                      {inv.is_overdue ? 'overdue' : inv.status}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-right space-x-2">
                    <button
                      type="button"
                      onClick={() => handleDownloadReceipt(inv)}
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-700 px-2 py-1 text-xs text-slate-200 hover:bg-slate-800"
                    >
                      <Download className="h-3.5 w-3.5" />
                      PDF
                    </button>
                    {canWrite && inv.status !== 'paid' && inv.status !== 'void' && (
                      <button
                        type="button"
                        onClick={() => openPaymentModal(inv)}
                        className="inline-flex items-center gap-1 rounded-lg bg-emerald-500/20 px-2.5 py-1 text-xs font-medium text-emerald-300 hover:bg-emerald-500/30"
                      >
                        <CreditCard className="h-3.5 w-3.5" />
                        Collect
                      </button>
                    )}
                    {canWrite && inv.status === 'pending' && Number(inv.paid_amount) === 0 && (
                      <button
                        type="button"
                        onClick={() => handleVoid(inv)}
                        className="inline-flex items-center gap-1 rounded-lg border border-rose-500/30 px-2 py-1 text-xs text-rose-300 hover:bg-rose-500/10"
                      >
                        <Ban className="h-3.5 w-3.5" />
                        Void
                      </button>
                    )}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {/* Partial/Full Payment Modal */}
      {payTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
          <form
            onSubmit={submitPayment}
            className="w-full max-w-md space-y-3 rounded-2xl border border-slate-800 bg-slate-900 p-6"
          >
            <div className="flex items-center justify-between">
              <h3 className="text-base font-semibold text-white">Collect Payment ({payTarget.invoice_no})</h3>
              <button type="button" onClick={() => setPayTarget(null)} className="text-slate-400 hover:text-white">
                <X className="h-4 w-4" />
              </button>
            </div>
            <p className="text-xs text-slate-400">
              Remaining balance: ₹{subtractMoneyStrings(payTarget.amount, payTarget.paid_amount)}
            </p>
            <input
              type="number"
              min="0.01"
              step="0.01"
              max={subtractMoneyStrings(payTarget.amount, payTarget.paid_amount)}
              required
              value={payAmount}
              onChange={(e) => setPayAmount(e.target.value)}
              className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
            />
            <select
              value={payMethod}
              onChange={(e) =>
                setPayMethod(e.target.value as 'cash' | 'bank_transfer' | 'upi' | 'card' | 'cheque')
              }
              className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
            >
              <option value="upi">UPI</option>
              <option value="bank_transfer">Bank Transfer / NEFT</option>
              <option value="cash">Cash</option>
              <option value="card">Card</option>
              <option value="cheque">Cheque</option>
            </select>
            <input
              type="text"
              placeholder="Transaction Reference / UTR (optional)"
              value={payRef}
              onChange={(e) => setPayRef(e.target.value)}
              className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
            />
            <input
              type="text"
              placeholder="Notes (optional)"
              value={payNotes}
              onChange={(e) => setPayNotes(e.target.value)}
              className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
            />
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setPayTarget(null)}
                className="rounded-xl border border-slate-700 px-4 py-2 text-xs text-slate-300"
              >
                Cancel
              </button>
              <button type="submit" className="rounded-xl bg-emerald-500 px-4 py-2 text-xs font-semibold text-slate-950">
                Record Payment
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Bulk Cohort Invoice Modal */}
      {showBulk && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
          <form
            onSubmit={handleBulkCreate}
            className="w-full max-w-md space-y-3 rounded-2xl border border-slate-800 bg-slate-900 p-6"
          >
            <div className="flex items-center justify-between">
              <h3 className="text-base font-semibold text-white">Bulk Cohort Fee Generation</h3>
              <button type="button" onClick={() => setShowBulk(false)} className="text-slate-400 hover:text-white">
                <X className="h-4 w-4" />
              </button>
            </div>
            <input
              type="text"
              required
              placeholder="Grade / Semester (e.g. 10 or Sem 1)"
              value={bulkGrade}
              onChange={(e) => setBulkGrade(e.target.value)}
              className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
            />
            <input
              type="text"
              placeholder="Section / Batch (optional — blank for all)"
              value={bulkSection}
              onChange={(e) => setBulkSection(e.target.value)}
              className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
            />
            <input
              type="text"
              required
              placeholder="Fee Title"
              value={bulkTitle}
              onChange={(e) => setBulkTitle(e.target.value)}
              className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
            />
            <input
              type="number"
              min="0.01"
              step="0.01"
              required
              value={bulkAmount}
              onChange={(e) => setBulkAmount(e.target.value)}
              className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
            />
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setShowBulk(false)}
                className="rounded-xl border border-slate-700 px-4 py-2 text-xs text-slate-300"
              >
                Cancel
              </button>
              <button type="submit" className="rounded-xl bg-cyan-500 px-4 py-2 text-xs font-semibold text-slate-950">
                Issue to Cohort
              </button>
            </div>
          </form>
        </div>
      )}
    </>
  );
}

export default function FeesPage() {
  return (
    <ModuleShell title="Fees & Billing" activeKey="fees">
      <FeatureGuard feature="fees" roles={FEE_VIEW_ROLES}>
        <FeesContent />
      </FeatureGuard>
    </ModuleShell>
  );
}
