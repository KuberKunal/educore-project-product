'use client';

import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react';
import { Download, Edit3, Trash2, UserPlus, X } from 'lucide-react';
import { FeatureGuard, ModuleShell, PageHeader } from '@/components/edu-shell';
import { apiClient } from '@/lib/api-client';
import { useAuth } from '@/lib/auth-context';

interface Student {
  id: number;
  uid: string;
  name: string;
  roll_no: string;
  grade: string;
  section: string;
  department: string | null;
  program_name: string | null;
  academic_year: string | null;
  contact_email: string | null;
  contact_phone: string | null;
  attendance_pct: number;
  fee_status: string;
}

const EDIT_ROLES = ['institution_admin', 'admin', 'principal', 'registrar', 'hod', 'teacher'];
const ARCHIVE_ROLES = ['institution_admin', 'admin', 'principal', 'registrar'];

function StudentsContent() {
  const { user, hasFeature, hasRole } = useAuth();
  const isCollege = user?.entitlements?.institution_type === 'college';
  const canEdit = hasRole(...EDIT_ROLES);
  const canArchive = hasRole(...ARCHIVE_ROLES);
  const canExport = hasFeature('students.import_export') && hasFeature('reports');

  const [students, setStudents] = useState<Student[]>([]);
  const [search, setSearch] = useState('');
  const [gradeFilter, setGradeFilter] = useState('');
  const [page, setPage] = useState(0);
  const pageSize = 50;

  // Create form
  const [name, setName] = useState('');
  const [rollNo, setRollNo] = useState('');
  const [grade, setGrade] = useState(isCollege ? 'Sem 1' : '10');
  const [section, setSection] = useState('A');
  const [department, setDepartment] = useState('');
  const [programName, setProgramName] = useState('');
  const [contactEmail, setContactEmail] = useState('');
  const [contactPhone, setContactPhone] = useState('');

  // Edit & Archive modals
  const [editing, setEditing] = useState<Student | null>(null);
  const [archiveTarget, setArchiveTarget] = useState<Student | null>(null);

  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const abortRef = useRef<AbortController | null>(null);

  const loadStudents = useCallback(async (q: string, gr: string, pg: number) => {
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    try {
      setError(null);
      const params = new URLSearchParams();
      params.set('limit', String(pageSize));
      params.set('offset', String(pg * pageSize));
      if (q.trim()) params.set('search', q.trim());
      if (gr.trim()) params.set('grade', gr.trim());
      const data = await apiClient.get<Student[]>(`/api/v1/students?${params.toString()}`, {
        signal: controller.signal,
      });
      setStudents(data);
    } catch (err) {
      if (err instanceof Error && err.name === 'AbortError') return;
      setError(err instanceof Error ? err.message : 'Failed to load learners.');
    }
  }, []);

  useEffect(() => {
    const timer = setTimeout(() => {
      loadStudents(search, gradeFilter, page);
    }, 250);
    return () => clearTimeout(timer);
  }, [search, gradeFilter, page, loadStudents]);

  async function handleCreate(e: FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      await apiClient.post('/api/v1/students', {
        name,
        roll_no: rollNo,
        grade,
        section,
        department: department || null,
        program_name: programName || null,
        contact_email: contactEmail || null,
        contact_phone: contactPhone || null,
      });
      setName('');
      setRollNo('');
      setDepartment('');
      setProgramName('');
      setContactEmail('');
      setContactPhone('');
      await loadStudents(search, gradeFilter, page);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to enroll learner.');
    } finally {
      setSubmitting(false);
    }
  }

  async function handleSaveEdit(e: FormEvent) {
    e.preventDefault();
    if (!editing) return;
    setError(null);
    try {
      await apiClient.put(`/api/v1/students/${encodeURIComponent(editing.uid)}`, {
        name: editing.name,
        grade: editing.grade,
        section: editing.section,
        department: editing.department || null,
        program_name: editing.program_name || null,
        contact_email: editing.contact_email || null,
        contact_phone: editing.contact_phone || null,
      });
      setEditing(null);
      await loadStudents(search, gradeFilter, page);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to update learner.');
    }
  }

  async function confirmArchive() {
    if (!archiveTarget) return;
    setError(null);
    try {
      await apiClient.delete(`/api/v1/students/${encodeURIComponent(archiveTarget.uid)}`);
      setArchiveTarget(null);
      await loadStudents(search, gradeFilter, page);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to archive learner.');
    }
  }

  async function handleCsvExport() {
    setError(null);
    try {
      await apiClient.downloadFile('/api/v1/reports/export/students.csv', 'students.csv');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Export failed.');
    }
  }

  return (
    <>
      <PageHeader
        eyebrow={isCollege ? 'College Learners' : 'Students'}
        title="Learner directory & cohort lifecycle"
        description={
          isCollege
            ? 'Enroll learners by program, department, semester, and batch (staff-managed records only).'
            : 'Enroll students by grade and section, filter records, and manage cohort lifecycle.'
        }
      />

      {error && (
        <div className="mb-6 rounded-xl border border-rose-500/40 bg-rose-500/10 p-3 text-sm text-rose-200">
          {error}
        </div>
      )}

      {canEdit && (
        <form
          onSubmit={handleCreate}
          className="mb-6 grid gap-3 rounded-2xl border border-slate-800 bg-slate-900/70 p-4 md:grid-cols-4"
        >
          <input
            type="text"
            required
            placeholder="Full name"
            value={name}
            onChange={(e) => setName(e.target.value)}
            className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white outline-none focus:border-cyan-500"
          />
          <input
            type="text"
            required
            placeholder={isCollege ? 'Reg / Roll No (e.g. 2026/CS/01)' : 'Roll No (e.g. 10A-01)'}
            value={rollNo}
            onChange={(e) => setRollNo(e.target.value)}
            className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white outline-none focus:border-cyan-500"
          />
          <div className="flex gap-2">
            <input
              type="text"
              required
              placeholder={isCollege ? 'Semester / Year' : 'Grade'}
              value={grade}
              onChange={(e) => setGrade(e.target.value)}
              className="w-1/2 rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white outline-none focus:border-cyan-500"
            />
            <input
              type="text"
              required
              placeholder={isCollege ? 'Batch' : 'Sec'}
              value={section}
              onChange={(e) => setSection(e.target.value)}
              className="w-1/2 rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white outline-none focus:border-cyan-500"
            />
          </div>
          {isCollege ? (
            <input
              type="text"
              placeholder="Program (e.g. B.Tech CS)"
              value={programName}
              onChange={(e) => setProgramName(e.target.value)}
              className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white outline-none focus:border-cyan-500"
            />
          ) : (
            <input
              type="email"
              placeholder="Contact email (staff record only)"
              value={contactEmail}
              onChange={(e) => setContactEmail(e.target.value)}
              className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white outline-none focus:border-cyan-500"
            />
          )}
          {isCollege && (
            <>
              <input
                type="text"
                placeholder="Department (e.g. Computer Science)"
                value={department}
                onChange={(e) => setDepartment(e.target.value)}
                className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white outline-none focus:border-cyan-500"
              />
              <input
                type="email"
                placeholder="Contact email (staff record only)"
                value={contactEmail}
                onChange={(e) => setContactEmail(e.target.value)}
                className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white outline-none focus:border-cyan-500"
              />
            </>
          )}
          <input
            type="text"
            maxLength={32}
            placeholder="Contact phone (optional)"
            value={contactPhone}
            onChange={(e) => setContactPhone(e.target.value)}
            className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white outline-none focus:border-cyan-500"
          />
          <button
            type="submit"
            disabled={submitting}
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-cyan-500 px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-cyan-400 disabled:opacity-50"
          >
            <UserPlus className="h-4 w-4" />
            Enroll Learner
          </button>
        </form>
      )}

      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-2">
          <input
            type="text"
            placeholder="Search by name or roll number..."
            value={search}
            onChange={(e) => {
              setPage(0);
              setSearch(e.target.value);
            }}
            className="w-72 rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-white outline-none focus:border-cyan-500"
          />
          <input
            type="text"
            placeholder={isCollege ? 'Filter semester/year...' : 'Filter grade...'}
            value={gradeFilter}
            onChange={(e) => {
              setPage(0);
              setGradeFilter(e.target.value);
            }}
            className="w-44 rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-white outline-none focus:border-cyan-500"
          />
        </div>
        {canExport && (
          <button
            type="button"
            onClick={handleCsvExport}
            className="inline-flex items-center gap-2 rounded-xl border border-cyan-500/40 bg-cyan-500/10 px-3 py-2 text-xs font-medium text-cyan-200 hover:bg-cyan-500/20"
          >
            <Download className="h-4 w-4" />
            Export CSV
          </button>
        )}
      </div>

      <div className="overflow-x-auto rounded-2xl border border-slate-800 bg-slate-900/70">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-slate-800 text-xs uppercase text-slate-400">
            <tr>
              <th className="px-4 py-3">Roll No</th>
              <th className="px-4 py-3">Name</th>
              <th className="px-4 py-3">{isCollege ? 'Program / Sem' : 'Class'}</th>
              <th className="px-4 py-3">Attendance</th>
              <th className="px-4 py-3">Fees</th>
              {(canEdit || canArchive) && <th className="px-4 py-3 text-right">Actions</th>}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/70">
            {students.length === 0 ? (
              <tr>
                <td colSpan={6} className="px-4 py-6 text-center text-slate-400">
                  No learners match the current filter.
                </td>
              </tr>
            ) : (
              students.map((s) => (
                <tr key={s.uid} className="hover:bg-slate-800/40">
                  <td className="px-4 py-3 font-mono text-cyan-300">{s.roll_no}</td>
                  <td className="px-4 py-3 font-medium text-white">
                    {s.name}
                    {s.department && <span className="block text-xs text-slate-400">{s.department}</span>}
                  </td>
                  <td className="px-4 py-3 text-slate-300">
                    {s.program_name ? `${s.program_name} · ` : ''}
                    {s.grade} - {s.section}
                  </td>
                  <td className="px-4 py-3 text-emerald-300">{s.attendance_pct.toFixed(1)}%</td>
                  <td className="px-4 py-3 uppercase text-xs text-slate-300">{s.fee_status}</td>
                  {(canEdit || canArchive) && (
                    <td className="px-4 py-3 text-right space-x-2">
                      {canEdit && (
                        <button
                          type="button"
                          onClick={() => setEditing({ ...s })}
                          className="inline-flex items-center gap-1 rounded-lg border border-slate-700 px-2.5 py-1 text-xs text-slate-200 hover:bg-slate-800"
                        >
                          <Edit3 className="h-3.5 w-3.5" />
                          Edit
                        </button>
                      )}
                      {canArchive && (
                        <button
                          type="button"
                          onClick={() => setArchiveTarget(s)}
                          className="inline-flex items-center gap-1 rounded-lg border border-rose-500/30 px-2.5 py-1 text-xs text-rose-300 hover:bg-rose-500/10"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                          Archive
                        </button>
                      )}
                    </td>
                  )}
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      <div className="mt-4 flex items-center justify-between text-xs text-slate-400">
        <span>Page {page + 1}</span>
        <div className="flex gap-2">
          <button
            type="button"
            disabled={page === 0}
            onClick={() => setPage((p) => Math.max(0, p - 1))}
            className="rounded-lg border border-slate-700 px-3 py-1.5 text-slate-200 disabled:opacity-40"
          >
            Previous
          </button>
          <button
            type="button"
            disabled={students.length < pageSize}
            onClick={() => setPage((p) => p + 1)}
            className="rounded-lg border border-slate-700 px-3 py-1.5 text-slate-200 disabled:opacity-40"
          >
            Next
          </button>
        </div>
      </div>

      {/* Edit Modal */}
      {editing && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
          <form
            onSubmit={handleSaveEdit}
            className="w-full max-w-md space-y-3 rounded-2xl border border-slate-800 bg-slate-900 p-6"
          >
            <div className="flex items-center justify-between">
              <h3 className="text-base font-semibold text-white">Edit Learner ({editing.roll_no})</h3>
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
                value={editing.grade}
                onChange={(e) => setEditing({ ...editing, grade: e.target.value })}
                className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
              />
              <input
                type="text"
                required
                value={editing.section}
                onChange={(e) => setEditing({ ...editing, section: e.target.value })}
                className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
              />
            </div>
            <input
              type="text"
              placeholder="Program"
              value={editing.program_name || ''}
              onChange={(e) => setEditing({ ...editing, program_name: e.target.value })}
              className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
            />
            <input
              type="email"
              placeholder="Contact email"
              value={editing.contact_email || ''}
              onChange={(e) => setEditing({ ...editing, contact_email: e.target.value })}
              className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
            />
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setEditing(null)}
                className="rounded-xl border border-slate-700 px-4 py-2 text-xs text-slate-300"
              >
                Cancel
              </button>
              <button
                type="submit"
                className="rounded-xl bg-cyan-500 px-4 py-2 text-xs font-semibold text-slate-950"
              >
                Save Changes
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Archive Confirmation Modal */}
      {archiveTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
          <div className="w-full max-w-sm rounded-2xl border border-slate-800 bg-slate-900 p-6">
            <h3 className="text-base font-semibold text-white">Archive Learner?</h3>
            <p className="mt-2 text-sm text-slate-300">
              {archiveTarget.name} ({archiveTarget.roll_no}) will be archived from active rosters while preserving historical fee and academic records.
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

export default function StudentsPage() {
  return (
    <ModuleShell title="Students" activeKey="students">
      <FeatureGuard feature="students">
        <StudentsContent />
      </FeatureGuard>
    </ModuleShell>
  );
}
