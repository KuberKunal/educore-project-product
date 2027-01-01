'use client';

import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { Download, Edit3, Trash2, X } from 'lucide-react';
import { FeatureGuard, ModuleShell, PageHeader } from '@/components/edu-shell';
import { apiClient } from '@/lib/api-client';
import { useAuth } from '@/lib/auth-context';

interface Student {
  uid: string;
  name: string;
  roll_no: string;
}

interface Program {
  id: number;
  uid: string;
  code: string;
  name: string;
  department: string;
  level: string;
  total_terms: number;
}

interface SubjectItem {
  id: number;
  uid: string;
  code: string;
  name: string;
  term_label: string;
  credits: string;
}

interface GradeRecord {
  id: number;
  student_uid: string;
  student_name: string;
  subject: string;
  term: string;
  exam_type: string;
  credits: string;
  score: string;
  max_score: string;
  teacher_comment: string | null;
}

const EDIT_ROLES = ['institution_admin', 'admin', 'principal', 'registrar', 'hod', 'teacher'];
const SETUP_ROLES = ['institution_admin', 'admin', 'principal', 'registrar', 'hod'];

function AcademicsContent() {
  const { user, hasFeature, hasRole } = useAuth();
  const isCollege = user?.entitlements?.institution_type === 'college';
  const canEdit = hasRole(...EDIT_ROLES);
  const canSetup = hasRole(...SETUP_ROLES);
  const aiEnabled = hasFeature('academics.ai_comments');
  const pdfEnabled = hasFeature('academics.report_cards_pdf');

  const [tab, setTab] = useState<'grades' | 'programs' | 'subjects'>('grades');
  const [students, setStudents] = useState<Student[]>([]);
  const [grades, setGrades] = useState<GradeRecord[]>([]);
  const [programs, setPrograms] = useState<Program[]>([]);
  const [subjects, setSubjects] = useState<SubjectItem[]>([]);

  // Grade form
  const [studentUid, setStudentUid] = useState('');
  const [subject, setSubject] = useState('Mathematics');
  const [term, setTerm] = useState(isCollege ? 'Semester 1' : 'Term 1');
  const [examType, setExamType] = useState('term');
  const [credits, setCredits] = useState(isCollege ? '4' : '0');
  const [score, setScore] = useState('88');
  const [maxScore, setMaxScore] = useState('100');
  const [teacherComment, setTeacherComment] = useState('');
  const [useAiComment, setUseAiComment] = useState(false);

  // Program form
  const [progCode, setProgCode] = useState('');
  const [progName, setProgName] = useState('');
  const [progDept, setProgDept] = useState('General');
  const [progLevel, setProgLevel] = useState<'school_grade' | 'diploma' | 'undergraduate' | 'postgraduate'>(
    isCollege ? 'undergraduate' : 'school_grade'
  );
  const [progTerms, setProgTerms] = useState(isCollege ? '8' : '2');

  // Subject form
  const [subjCode, setSubjCode] = useState('');
  const [subjName, setSubjName] = useState('');
  const [subjTerm, setSubjTerm] = useState(isCollege ? 'Semester 1' : 'Term 1');
  const [subjCredits, setSubjCredits] = useState(isCollege ? '4' : '0');

  const [editingGrade, setEditingGrade] = useState<GradeRecord | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    try {
      setError(null);
      const [sList, gList, pList, subList] = await Promise.all([
        apiClient.get<Student[]>('/api/v1/students?limit=200'),
        apiClient.get<GradeRecord[]>('/api/v1/academics'),
        apiClient.get<Program[]>('/api/v1/academics/programs'),
        apiClient.get<SubjectItem[]>('/api/v1/academics/subjects'),
      ]);
      setStudents(sList);
      setGrades(gList);
      setPrograms(pList);
      setSubjects(subList);
      if (sList.length > 0) {
        setStudentUid((prev) => prev || sList[0].uid);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load academic records.');
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  async function handleRecordGrade(e: FormEvent) {
    e.preventDefault();
    if (!studentUid) return;
    setError(null);
    try {
      await apiClient.post('/api/v1/academics', {
        student_uid: studentUid,
        subject,
        term,
        exam_type: examType,
        credits: Number(credits) || 0,
        score: Number(score),
        max_score: Number(maxScore),
        generate_ai_comment: aiEnabled && useAiComment,
        teacher_comment: teacherComment || null,
      });
      setTeacherComment('');
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to save grade.');
    }
  }

  async function handleSaveGradeEdit(e: FormEvent) {
    e.preventDefault();
    if (!editingGrade) return;
    setError(null);
    try {
      await apiClient.put(`/api/v1/academics/${editingGrade.id}`, {
        score: Number(editingGrade.score),
        max_score: Number(editingGrade.max_score),
        credits: Number(editingGrade.credits),
        teacher_comment: editingGrade.teacher_comment,
      });
      setEditingGrade(null);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to update grade.');
    }
  }

  async function handleDeleteGrade(id: number) {
    setError(null);
    try {
      await apiClient.delete(`/api/v1/academics/${id}`);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to delete grade.');
    }
  }

  async function handleCreateProgram(e: FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await apiClient.post('/api/v1/academics/programs', {
        code: progCode,
        name: progName,
        department: progDept,
        level: progLevel,
        total_terms: Number(progTerms) || 2,
      });
      setProgCode('');
      setProgName('');
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to create program.');
    }
  }

  async function handleCreateSubject(e: FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await apiClient.post('/api/v1/academics/subjects', {
        code: subjCode,
        name: subjName,
        term_label: subjTerm,
        credits: Number(subjCredits) || 0,
      });
      setSubjCode('');
      setSubjName('');
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to create subject.');
    }
  }

  async function handleDownloadTranscript(stuUid: string) {
    setError(null);
    try {
      await apiClient.downloadFile(
        `/api/v1/academics/report-card/${encodeURIComponent(stuUid)}/pdf`,
        `report_card_${stuUid}.pdf`
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to download report card PDF.');
    }
  }

  return (
    <>
      <PageHeader
        eyebrow="Academics"
        title={isCollege ? 'Programs, Courses, Credits & Gradebook' : 'Curriculum & Gradebook'}
        description="Manage programs/classes, subject catalogs, assessments, and official PDF report cards."
      />

      {error && (
        <div className="mb-6 rounded-xl border border-rose-500/40 bg-rose-500/10 p-3 text-sm text-rose-200">
          {error}
        </div>
      )}

      <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <div className="inline-flex gap-2 rounded-xl border border-slate-800 bg-slate-900 p-1 text-xs">
          {(['grades', 'programs', 'subjects'] as const).map((t) => (
            <button
              key={t}
              type="button"
              onClick={() => setTab(t)}
              className={`rounded-lg px-3 py-1.5 capitalize font-medium ${
                tab === t ? 'bg-cyan-500 text-slate-950' : 'text-slate-300 hover:text-white'
              }`}
            >
              {t}
            </button>
          ))}
        </div>

        {pdfEnabled && studentUid && (
          <button
            type="button"
            onClick={() => handleDownloadTranscript(studentUid)}
            className="inline-flex items-center gap-2 rounded-xl border border-cyan-500/40 bg-cyan-500/10 px-3 py-2 text-xs font-medium text-cyan-200 hover:bg-cyan-500/20"
          >
            <Download className="h-4 w-4" />
            Download Selected Learner PDF Report
          </button>
        )}
      </div>

      {tab === 'grades' && (
        <>
          {canEdit && (
            <form
              onSubmit={handleRecordGrade}
              className="mb-6 grid gap-3 rounded-2xl border border-slate-800 bg-slate-900/70 p-4 md:grid-cols-4"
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
                placeholder="Subject / Course"
                value={subject}
                onChange={(e) => setSubject(e.target.value)}
                className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
              />
              <input
                type="text"
                required
                placeholder={isCollege ? 'Semester' : 'Term'}
                value={term}
                onChange={(e) => setTerm(e.target.value)}
                className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
              />
              <select
                value={examType}
                onChange={(e) => setExamType(e.target.value)}
                className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
              >
                <option value="term">Term Exam</option>
                <option value="internal">Internal</option>
                <option value="midterm">Midterm</option>
                <option value="practical">Practical / Lab</option>
                <option value="final">Final</option>
                <option value="assignment">Assignment</option>
              </select>
              <div className="flex gap-2">
                <input
                  type="number"
                  min={0}
                  step="0.01"
                  required
                  placeholder="Score"
                  value={score}
                  onChange={(e) => setScore(e.target.value)}
                  className="w-1/2 rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
                />
                <input
                  type="number"
                  min={1}
                  step="0.01"
                  required
                  placeholder="Max"
                  value={maxScore}
                  onChange={(e) => setMaxScore(e.target.value)}
                  className="w-1/2 rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
                />
              </div>
              <input
                type="number"
                min={0}
                step="0.5"
                placeholder="Credits"
                value={credits}
                onChange={(e) => setCredits(e.target.value)}
                className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
              />
              <input
                type="text"
                placeholder="Faculty remarks (optional)"
                value={teacherComment}
                onChange={(e) => setTeacherComment(e.target.value)}
                className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
              />
              <div className="flex items-center justify-between gap-2">
                {aiEnabled && (
                  <label className="flex items-center gap-1.5 text-xs text-cyan-300">
                    <input
                      type="checkbox"
                      checked={useAiComment}
                      onChange={(e) => setUseAiComment(e.target.checked)}
                    />
                    AI Remark
                  </label>
                )}
                <button
                  type="submit"
                  disabled={!studentUid}
                  className="flex-1 rounded-xl bg-cyan-500 px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-cyan-400 disabled:opacity-50"
                >
                  Record Grade
                </button>
              </div>
            </form>
          )}

          <div className="overflow-x-auto rounded-2xl border border-slate-800 bg-slate-900/70">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-800 text-xs uppercase text-slate-400">
                <tr>
                  <th className="px-4 py-3">Learner</th>
                  <th className="px-4 py-3">Subject</th>
                  <th className="px-4 py-3">Term / Type</th>
                  <th className="px-4 py-3">Score</th>
                  <th className="px-4 py-3">Faculty Remark</th>
                  {canEdit && <th className="px-4 py-3 text-right">Actions</th>}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {grades.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="px-4 py-6 text-center text-slate-400">
                      No grades recorded yet.
                    </td>
                  </tr>
                ) : (
                  grades.map((g) => (
                    <tr key={g.id} className="hover:bg-slate-800/40">
                      <td className="px-4 py-3 font-medium text-white">{g.student_name}</td>
                      <td className="px-4 py-3 text-cyan-300">{g.subject}</td>
                      <td className="px-4 py-3 text-slate-300">
                        {g.term} · <span className="uppercase text-xs">{g.exam_type}</span>
                      </td>
                      <td className="px-4 py-3 text-emerald-300">
                        {g.score} / {g.max_score}
                      </td>
                      <td className="px-4 py-3 text-slate-300">{g.teacher_comment || '—'}</td>
                      {canEdit && (
                        <td className="px-4 py-3 text-right space-x-2">
                          <button
                            type="button"
                            onClick={() => setEditingGrade({ ...g })}
                            className="inline-flex items-center gap-1 rounded-lg border border-slate-700 px-2 py-1 text-xs text-slate-200"
                          >
                            <Edit3 className="h-3.5 w-3.5" />
                            Edit
                          </button>
                          {canSetup && (
                            <button
                              type="button"
                              onClick={() => handleDeleteGrade(g.id)}
                              className="inline-flex items-center gap-1 rounded-lg border border-rose-500/30 px-2 py-1 text-xs text-rose-300"
                            >
                              <Trash2 className="h-3.5 w-3.5" />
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
        </>
      )}

      {tab === 'programs' && (
        <div className="space-y-6">
          {canSetup && (
            <form
              onSubmit={handleCreateProgram}
              className="grid gap-3 rounded-2xl border border-slate-800 bg-slate-900/70 p-4 md:grid-cols-6"
            >
              <input
                type="text"
                required
                placeholder="Code (e.g. BTECH-CS)"
                value={progCode}
                onChange={(e) => setProgCode(e.target.value)}
                className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
              />
              <input
                type="text"
                required
                placeholder="Program / Grade Name"
                value={progName}
                onChange={(e) => setProgName(e.target.value)}
                className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white md:col-span-2"
              />
              <input
                type="text"
                required
                placeholder="Department"
                value={progDept}
                onChange={(e) => setProgDept(e.target.value)}
                className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
              />
              <select
                value={progLevel}
                onChange={(e) =>
                  setProgLevel(e.target.value as 'school_grade' | 'diploma' | 'undergraduate' | 'postgraduate')
                }
                className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
              >
                <option value="school_grade">School Grade</option>
                <option value="diploma">Diploma</option>
                <option value="undergraduate">Undergraduate</option>
                <option value="postgraduate">Postgraduate</option>
              </select>
              <div className="flex gap-2">
                <input
                  type="number"
                  min={1}
                  max={20}
                  value={progTerms}
                  onChange={(e) => setProgTerms(e.target.value)}
                  className="w-20 rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
                />
                <button
                  type="submit"
                  className="flex-1 rounded-xl bg-cyan-500 px-3 py-2 text-xs font-semibold text-slate-950"
                >
                  Add Program
                </button>
              </div>
            </form>
          )}
          <div className="grid gap-3 md:grid-cols-3">
            {programs.map((p) => (
              <div key={p.uid} className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4 text-sm">
                <p className="font-mono text-xs text-cyan-300">{p.code}</p>
                <p className="mt-1 font-semibold text-white">{p.name}</p>
                <p className="mt-1 text-xs text-slate-400">
                  {p.department} · {p.level} · {p.total_terms} terms
                </p>
              </div>
            ))}
          </div>
        </div>
      )}

      {tab === 'subjects' && (
        <div className="space-y-6">
          {canSetup && (
            <form
              onSubmit={handleCreateSubject}
              className="grid gap-3 rounded-2xl border border-slate-800 bg-slate-900/70 p-4 md:grid-cols-5"
            >
              <input
                type="text"
                required
                placeholder="Course Code (CS101)"
                value={subjCode}
                onChange={(e) => setSubjCode(e.target.value)}
                className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
              />
              <input
                type="text"
                required
                placeholder="Subject / Course Title"
                value={subjName}
                onChange={(e) => setSubjName(e.target.value)}
                className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white md:col-span-2"
              />
              <input
                type="text"
                required
                placeholder="Term / Sem"
                value={subjTerm}
                onChange={(e) => setSubjTerm(e.target.value)}
                className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
              />
              <div className="flex gap-2">
                <input
                  type="number"
                  min={0}
                  step="0.5"
                  value={subjCredits}
                  onChange={(e) => setSubjCredits(e.target.value)}
                  className="w-20 rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
                />
                <button
                  type="submit"
                  className="flex-1 rounded-xl bg-cyan-500 px-3 py-2 text-xs font-semibold text-slate-950"
                >
                  Add Course
                </button>
              </div>
            </form>
          )}
          <div className="grid gap-3 md:grid-cols-3">
            {subjects.map((sub) => (
              <div key={sub.uid} className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4 text-sm">
                <p className="font-mono text-xs text-cyan-300">{sub.code}</p>
                <p className="mt-1 font-semibold text-white">{sub.name}</p>
                <p className="mt-1 text-xs text-slate-400">
                  {sub.term_label} · {sub.credits} credits
                </p>
              </div>
            ))}
          </div>
        </div>
      )}

      {editingGrade && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
          <form
            onSubmit={handleSaveGradeEdit}
            className="w-full max-w-md space-y-3 rounded-2xl border border-slate-800 bg-slate-900 p-6"
          >
            <div className="flex items-center justify-between">
              <h3 className="text-base font-semibold text-white">
                Update Score ({editingGrade.subject} · {editingGrade.term})
              </h3>
              <button type="button" onClick={() => setEditingGrade(null)} className="text-slate-400 hover:text-white">
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="grid grid-cols-2 gap-2">
              <input
                type="number"
                min={0}
                step="0.01"
                required
                value={editingGrade.score}
                onChange={(e) => setEditingGrade({ ...editingGrade, score: e.target.value })}
                className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
              />
              <input
                type="number"
                min={1}
                step="0.01"
                required
                value={editingGrade.max_score}
                onChange={(e) => setEditingGrade({ ...editingGrade, max_score: e.target.value })}
                className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
              />
            </div>
            <textarea
              rows={3}
              placeholder="Faculty remark"
              value={editingGrade.teacher_comment || ''}
              onChange={(e) => setEditingGrade({ ...editingGrade, teacher_comment: e.target.value })}
              className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
            />
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setEditingGrade(null)}
                className="rounded-xl border border-slate-700 px-4 py-2 text-xs text-slate-300"
              >
                Cancel
              </button>
              <button type="submit" className="rounded-xl bg-cyan-500 px-4 py-2 text-xs font-semibold text-slate-950">
                Save Grade
              </button>
            </div>
          </form>
        </div>
      )}
    </>
  );
}

export default function AcademicsPage() {
  return (
    <ModuleShell title="Academics" activeKey="academics">
      <FeatureGuard feature="academics">
        <AcademicsContent />
      </FeatureGuard>
    </ModuleShell>
  );
}
