'use client';

import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { Edit3, Trash2, UserPlus, X } from 'lucide-react';
import { FeatureGuard, ModuleShell, PageHeader } from '@/components/edu-shell';
import { apiClient } from '@/lib/api-client';
import { useAuth } from '@/lib/auth-context';

interface StaffMember {
  id: number;
  uid: string;
  employee_code: string;
  name: string;
  email: string;
  department: string;
  designation: string;
  monthly_salary: string | null;
  joined_on: string | null;
  status: string;
}

const MANAGE_ROLES = ['institution_admin', 'admin', 'principal', 'hr_manager'];

function TeachersContent() {
  const { hasRole } = useAuth();
  const canManage = hasRole(...MANAGE_ROLES);

  const [staff, setStaff] = useState<StaffMember[]>([]);
  const [employeeCode, setEmployeeCode] = useState('');
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [department, setDepartment] = useState('Academics');
  const [designation, setDesignation] = useState('Teacher');
  const [salary, setSalary] = useState('50000');
  const [joinedOn, setJoinedOn] = useState('');
  const [editing, setEditing] = useState<StaffMember | null>(null);
  const [archiveTarget, setArchiveTarget] = useState<StaffMember | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadStaff = useCallback(async () => {
    try {
      setError(null);
      const data = await apiClient.get<StaffMember[]>('/api/v1/teachers');
      setStaff(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load staff roster.');
    }
  }, []);

  useEffect(() => {
    loadStaff();
  }, [loadStaff]);

  async function handleCreate(e: FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await apiClient.post('/api/v1/teachers', {
        employee_code: employeeCode,
        name,
        email,
        department,
        designation,
        monthly_salary: Number(salary) || 0,
        joined_on: joinedOn || null,
      });
      setEmployeeCode('');
      setName('');
      setEmail('');
      setJoinedOn('');
      await loadStaff();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to add staff member.');
    }
  }

  async function handleUpdate(e: FormEvent) {
    e.preventDefault();
    if (!editing) return;
    setError(null);
    try {
      await apiClient.put(`/api/v1/teachers/${encodeURIComponent(editing.uid)}`, {
        name: editing.name,
        department: editing.department,
        designation: editing.designation,
        monthly_salary: editing.monthly_salary !== null ? Number(editing.monthly_salary) : undefined,
        status: editing.status,
      });
      setEditing(null);
      await loadStaff();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to update staff member.');
    }
  }

  async function confirmArchive() {
    if (!archiveTarget) return;
    setError(null);
    try {
      await apiClient.delete(`/api/v1/teachers/${encodeURIComponent(archiveTarget.uid)}`);
      setArchiveTarget(null);
      await loadStaff();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to archive staff member.');
    }
  }

  const showSalaryColumn = staff.some((s) => s.monthly_salary !== null);

  return (
    <>
      <PageHeader
        eyebrow="Faculty & Staff"
        title="Faculty & staff directory"
        description="Manage teaching faculty, administrative staff, departments, designations, and compensation."
      />

      {error && (
        <div className="mb-6 rounded-xl border border-rose-500/40 bg-rose-500/10 p-3 text-sm text-rose-200">
          {error}
        </div>
      )}

      {canManage && (
        <form
          onSubmit={handleCreate}
          className="mb-6 grid gap-3 rounded-2xl border border-slate-800 bg-slate-900/70 p-4 md:grid-cols-4"
        >
          <input
            type="text"
            required
            placeholder="Emp Code (e.g. FAC/2026/01)"
            value={employeeCode}
            onChange={(e) => setEmployeeCode(e.target.value)}
            className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white outline-none focus:border-cyan-500"
          />
          <input
            type="text"
            required
            placeholder="Full name"
            value={name}
            onChange={(e) => setName(e.target.value)}
            className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white outline-none focus:border-cyan-500"
          />
          <input
            type="email"
            required
            placeholder="Work Email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white outline-none focus:border-cyan-500"
          />
          <input
            type="text"
            required
            placeholder="Department"
            value={department}
            onChange={(e) => setDepartment(e.target.value)}
            className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white outline-none focus:border-cyan-500"
          />
          <input
            type="text"
            required
            placeholder="Designation (e.g. Assistant Professor)"
            value={designation}
            onChange={(e) => setDesignation(e.target.value)}
            className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white outline-none focus:border-cyan-500"
          />
          <input
            type="number"
            min={0}
            step="0.01"
            placeholder="Monthly Salary"
            value={salary}
            onChange={(e) => setSalary(e.target.value)}
            className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white outline-none focus:border-cyan-500"
          />
          <input
            type="date"
            value={joinedOn}
            onChange={(e) => setJoinedOn(e.target.value)}
            className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white outline-none focus:border-cyan-500"
          />
          <button
            type="submit"
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-cyan-500 px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-cyan-400"
          >
            <UserPlus className="h-4 w-4" />
            Add Staff
          </button>
        </form>
      )}

      <div className="overflow-x-auto rounded-2xl border border-slate-800 bg-slate-900/70">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-slate-800 text-xs uppercase text-slate-400">
            <tr>
              <th className="px-4 py-3">Code</th>
              <th className="px-4 py-3">Name</th>
              <th className="px-4 py-3">Department</th>
              <th className="px-4 py-3">Designation</th>
              <th className="px-4 py-3">Status</th>
              {showSalaryColumn && <th className="px-4 py-3">Salary</th>}
              {canManage && <th className="px-4 py-3 text-right">Actions</th>}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/70">
            {staff.length === 0 ? (
              <tr>
                <td colSpan={7} className="px-4 py-6 text-center text-slate-400">
                  No staff records yet.
                </td>
              </tr>
            ) : (
              staff.map((m) => (
                <tr key={m.uid} className="hover:bg-slate-800/40">
                  <td className="px-4 py-3 font-mono text-cyan-300">{m.employee_code}</td>
                  <td className="px-4 py-3 font-medium text-white">
                    {m.name}
                    <span className="block text-xs text-slate-400">{m.email}</span>
                  </td>
                  <td className="px-4 py-3 text-slate-300">{m.department}</td>
                  <td className="px-4 py-3 text-slate-300">{m.designation}</td>
                  <td className="px-4 py-3 uppercase text-xs text-emerald-300">{m.status}</td>
                  {showSalaryColumn && (
                    <td className="px-4 py-3 text-emerald-300">
                      {m.monthly_salary !== null ? `₹${Number(m.monthly_salary).toLocaleString()}` : '—'}
                    </td>
                  )}
                  {canManage && (
                    <td className="px-4 py-3 text-right space-x-2">
                      <button
                        type="button"
                        onClick={() => setEditing({ ...m })}
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-700 px-2.5 py-1 text-xs text-slate-200 hover:bg-slate-800"
                      >
                        <Edit3 className="h-3.5 w-3.5" />
                        Edit
                      </button>
                      <button
                        type="button"
                        onClick={() => setArchiveTarget(m)}
                        className="inline-flex items-center gap-1 rounded-lg border border-rose-500/30 px-2.5 py-1 text-xs text-rose-300 hover:bg-rose-500/10"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                        Archive
                      </button>
                    </td>
                  )}
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {editing && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
          <form
            onSubmit={handleUpdate}
            className="w-full max-w-md space-y-3 rounded-2xl border border-slate-800 bg-slate-900 p-6"
          >
            <div className="flex items-center justify-between">
              <h3 className="text-base font-semibold text-white">Edit Staff ({editing.employee_code})</h3>
              <button type="button" onClick={() => setEditing(null)} className="text-slate-400 hover:text-white">
                <X className="h-4 w-4" />
              </button>
            </div>
            <input
              type="text"
              required
              value={editing.name}
              onChange={(e) => setEditing({ ...editing, name: e.target.value })}
              className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
            />
            <div className="grid grid-cols-2 gap-2">
              <input
                type="text"
                required
                value={editing.department}
                onChange={(e) => setEditing({ ...editing, department: e.target.value })}
                className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
              />
              <input
                type="text"
                required
                value={editing.designation}
                onChange={(e) => setEditing({ ...editing, designation: e.target.value })}
                className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
              />
            </div>
            <div className="grid grid-cols-2 gap-2">
              <input
                type="number"
                min={0}
                step="0.01"
                value={editing.monthly_salary || '0'}
                onChange={(e) => setEditing({ ...editing, monthly_salary: e.target.value })}
                className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
              />
              <select
                value={editing.status}
                onChange={(e) => setEditing({ ...editing, status: e.target.value })}
                className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
              >
                <option value="active">Active</option>
                <option value="on_leave">On Leave</option>
                <option value="inactive">Inactive</option>
              </select>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setEditing(null)}
                className="rounded-xl border border-slate-700 px-4 py-2 text-xs text-slate-300"
              >
                Cancel
              </button>
              <button type="submit" className="rounded-xl bg-cyan-500 px-4 py-2 text-xs font-semibold text-slate-950">
                Save Changes
              </button>
            </div>
          </form>
        </div>
      )}

      {archiveTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
          <div className="w-full max-w-sm rounded-2xl border border-slate-800 bg-slate-900 p-6">
            <h3 className="text-base font-semibold text-white">Archive Staff Member?</h3>
            <p className="mt-2 text-sm text-slate-300">
              {archiveTarget.name} ({archiveTarget.employee_code}) will be marked inactive and archived while keeping historical payroll records intact.
            </p>
            <div className="mt-5 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setArchiveTarget(null)}
                className="rounded-xl border border-slate-700 px-4 py-2 text-xs text-slate-300"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={confirmArchive}
                className="rounded-xl bg-rose-500 px-4 py-2 text-xs font-semibold text-white"
              >
                Archive
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}

export default function TeachersPage() {
  return (
    <ModuleShell title="Faculty & Staff" activeKey="teachers">
      <FeatureGuard feature="teachers">
        <TeachersContent />
      </FeatureGuard>
    </ModuleShell>
  );
}
