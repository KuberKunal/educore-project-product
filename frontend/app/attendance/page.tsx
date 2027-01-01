'use client';

import { useCallback, useEffect, useState } from 'react';
import { CheckCheck } from 'lucide-react';
import { FeatureGuard, ModuleShell, PageHeader } from '@/components/edu-shell';
import { apiClient } from '@/lib/api-client';
import { useAuth } from '@/lib/auth-context';

interface Student {
  uid: string;
  name: string;
  roll_no: string;
  grade: string;
  section: string;
  attendance_pct: number;
}

interface AttendanceRecord {
  id: number;
  student_uid: string;
  student_name: string;
  attendance_date: string;
  subject_code: string;
  session_slot: string;
  status: string;
  remarks: string | null;
}

const MARK_ROLES = ['institution_admin', 'admin', 'principal', 'registrar', 'hod', 'teacher'];

function AttendanceContent() {
  const { user, hasRole } = useAuth();
  const isCollege = user?.entitlements?.institution_type === 'college';
  const canMark = hasRole(...MARK_ROLES);

  const [dateStr, setDateStr] = useState(() => new Date().toISOString().slice(0, 10));
  const [subjectCode, setSubjectCode] = useState('');
  const [sessionSlot, setSessionSlot] = useState('daily');
  const [gradeFilter, setGradeFilter] = useState('');
  const [remarks, setRemarks] = useState('');

  const [students, setStudents] = useState<Student[]>([]);
  const [records, setRecords] = useState<AttendanceRecord[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const loadData = useCallback(async () => {
    try {
      setError(null);
      const stuParams = new URLSearchParams({ limit: '200' });
      if (gradeFilter.trim()) stuParams.set('grade', gradeFilter.trim());

      const attParams = new URLSearchParams({
        attendance_date: dateStr,
        subject_code: subjectCode.trim().toUpperCase(),
        session_slot: sessionSlot.trim().toLowerCase() || 'daily',
      });

      const [sList, aList] = await Promise.all([
        apiClient.get<Student[]>(`/api/v1/students?${stuParams.toString()}`),
        apiClient.get<AttendanceRecord[]>(`/api/v1/attendance?${attParams.toString()}`),
      ]);
      setStudents(sList);
      setRecords(aList);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load attendance.');
    }
  }, [dateStr, subjectCode, sessionSlot, gradeFilter]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  async function markSingle(studentUid: string, status: 'present' | 'absent' | 'late' | 'excused') {
    setError(null);
    try {
      await apiClient.post('/api/v1/attendance', {
        student_uid: studentUid,
        attendance_date: dateStr,
        subject_code: subjectCode.trim().toUpperCase(),
        session_slot: sessionSlot.trim().toLowerCase() || 'daily',
        status,
        remarks: remarks || null,
      });
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to mark attendance.');
    }
  }

  async function bulkMarkAll(status: 'present' | 'absent') {
    if (students.length === 0) return;
    setBusy(true);
    setError(null);
    try {
      await apiClient.post('/api/v1/attendance/bulk', {
        attendance_date: dateStr,
        subject_code: subjectCode.trim().toUpperCase(),
        session_slot: sessionSlot.trim().toLowerCase() || 'daily',
        items: students.map((s) => ({
          student_uid: s.uid,
          status,
          remarks: remarks || null,
        })),
      });
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Bulk attendance failed.');
    } finally {
      setBusy(false);
    }
  }

  const statusByUid = new Map(records.map((r) => [r.student_uid, r.status]));

  return (
    <>
      <PageHeader
        eyebrow="Attendance"
        title={isCollege ? 'Daily & subject-wise lecture attendance' : 'Daily classroom presence'}
        description="Mark single or bulk daily/lecture attendance and recalculate learner attendance rates."
      />

      {error && (
        <div className="mb-6 rounded-xl border border-rose-500/40 bg-rose-500/10 p-3 text-sm text-rose-200">
          {error}
        </div>
      )}

      <div className="mb-6 grid gap-3 rounded-2xl border border-slate-800 bg-slate-900/70 p-4 md:grid-cols-5">
        <div>
          <label htmlFor="att-date" className="mb-1 block text-xs text-slate-400">
            Date
          </label>
          <input
            id="att-date"
            type="date"
            value={dateStr}
            onChange={(e) => setDateStr(e.target.value)}
            className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
          />
        </div>
        <div>
          <label htmlFor="att-subj" className="mb-1 block text-xs text-slate-400">
            Subject Code {isCollege ? '(for lectures)' : '(optional)'}
          </label>
          <input
            id="att-subj"
            type="text"
            placeholder="e.g. CS101 or blank"
            value={subjectCode}
            onChange={(e) => setSubjectCode(e.target.value)}
            className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
          />
        </div>
        <div>
          <label htmlFor="att-slot" className="mb-1 block text-xs text-slate-400">
            Session / Slot
          </label>
          <input
            id="att-slot"
            type="text"
            placeholder="daily / lecture-1 / lab"
            value={sessionSlot}
            onChange={(e) => setSessionSlot(e.target.value)}
            className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
          />
        </div>
        <div>
          <label htmlFor="att-grade" className="mb-1 block text-xs text-slate-400">
            Filter {isCollege ? 'Semester' : 'Grade'}
          </label>
          <input
            id="att-grade"
            type="text"
            placeholder="All cohorts"
            value={gradeFilter}
            onChange={(e) => setGradeFilter(e.target.value)}
            className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
          />
        </div>
        <div>
          <label htmlFor="att-remarks" className="mb-1 block text-xs text-slate-400">
            Optional Remarks
          </label>
          <input
            id="att-remarks"
            type="text"
            placeholder="Session note"
            value={remarks}
            onChange={(e) => setRemarks(e.target.value)}
            className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
          />
        </div>
      </div>

      {canMark && students.length > 0 && (
        <div className="mb-4 flex flex-wrap gap-2">
          <button
            type="button"
            disabled={busy}
            onClick={() => bulkMarkAll('present')}
            className="inline-flex items-center gap-2 rounded-xl bg-emerald-500/20 px-3 py-2 text-xs font-medium text-emerald-300 hover:bg-emerald-500/30 disabled:opacity-50"
          >
            <CheckCheck className="h-4 w-4" />
            Mark Filtered Present ({students.length})
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={() => bulkMarkAll('absent')}
            className="inline-flex items-center gap-2 rounded-xl border border-rose-500/30 px-3 py-2 text-xs font-medium text-rose-300 hover:bg-rose-500/10 disabled:opacity-50"
          >
            Mark Filtered Absent ({students.length})
          </button>
        </div>
      )}

      <div className="overflow-x-auto rounded-2xl border border-slate-800 bg-slate-900/70">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-slate-800 text-xs uppercase text-slate-400">
            <tr>
              <th className="px-4 py-3">Roll No</th>
              <th className="px-4 py-3">Learner</th>
              <th className="px-4 py-3">Cohort</th>
              <th className="px-4 py-3">Overall %</th>
              <th className="px-4 py-3">Slot Status</th>
              {canMark && <th className="px-4 py-3 text-right">Mark</th>}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/70">
            {students.length === 0 ? (
              <tr>
                <td colSpan={6} className="px-4 py-6 text-center text-slate-400">
                  No active learners found.
                </td>
              </tr>
            ) : (
              students.map((s) => {
                const current = statusByUid.get(s.uid) || 'unmarked';
                return (
                  <tr key={s.uid} className="hover:bg-slate-800/40">
                    <td className="px-4 py-3 font-mono text-cyan-300">{s.roll_no}</td>
                    <td className="px-4 py-3 font-medium text-white">{s.name}</td>
                    <td className="px-4 py-3 text-slate-300">
                      {s.grade} - {s.section}
                    </td>
                    <td className="px-4 py-3 text-emerald-300">{s.attendance_pct.toFixed(1)}%</td>
                    <td className="px-4 py-3 uppercase text-xs text-slate-300">{current}</td>
                    {canMark && (
                      <td className="px-4 py-3 text-right space-x-1.5">
                        {(['present', 'late', 'excused', 'absent'] as const).map((st) => (
                          <button
                            key={st}
                            type="button"
                            onClick={() => markSingle(s.uid, st)}
                            className={`rounded-lg border px-2 py-1 text-xs capitalize transition ${
                              current === st
                                ? 'border-cyan-400 bg-cyan-500/20 text-cyan-200'
                                : 'border-slate-700 text-slate-300 hover:bg-slate-800'
                            }`}
                          >
                            {st}
                          </button>
                        ))}
                      </td>
                    )}
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>
    </>
  );
}

export default function AttendancePage() {
  return (
    <ModuleShell title="Attendance" activeKey="attendance">
      <FeatureGuard feature="attendance">
        <AttendanceContent />
      </FeatureGuard>
    </ModuleShell>
  );
}
