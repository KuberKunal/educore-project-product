import Link from 'next/link';
import {
  ArrowRight,
  BookOpen,
  Building2,
  CheckCircle2,
  CreditCard,
  FileText,
  Lock,
  ShieldCheck,
  Users,
} from 'lucide-react';

const modules = [
  { title: 'Learner Directory', icon: Users, description: 'School grades & college semesters, programs, and cohort tracking.' },
  { title: 'Academics & Transcripts', icon: BookOpen, description: 'Courses, credits, assessments, faculty comments, and PDF report cards.' },
  { title: 'Fees & Payroll', icon: CreditCard, description: 'Decimal billing ledgers, payment receipts, and monthly staff payroll runs.' },
  { title: 'Governance Reports', icon: FileText, description: 'Role-scoped analytics, sanitized exports, and institutional audit trails.' },
];

const guarantees = [
  'Strictly staff & vendor access — zero parent or student logins',
  'Pay-per-function licensing with custom module toggles and swaps',
  'Hard UI hiding and backend API blocking for turned-off modules',
  'Dedicated support for both K-12 schools and degree colleges',
];

export default function HomePage() {
  return (
    <main className="min-h-screen bg-slate-950 text-slate-100">
      <header className="border-b border-slate-800 bg-slate-900/70 backdrop-blur-md">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-cyan-500/15 text-sm font-bold text-cyan-300 ring-1 ring-cyan-500/20">
              EC
            </div>
            <div>
              <p className="text-sm font-semibold text-white">EduCore ERP</p>
              <p className="text-[11px] uppercase tracking-[0.2em] text-slate-400">Schools &amp; Colleges</p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <Link
              href="/login"
              className="rounded-lg bg-cyan-500 px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-cyan-400"
            >
              Staff &amp; Vendor Sign In
            </Link>
          </div>
        </div>
      </header>

      <section className="mx-auto max-w-6xl px-6 py-16 sm:py-20">
        <div className="grid items-center gap-10 lg:grid-cols-[1.2fr_0.8fr]">
          <div>
            <p className="mb-4 inline-flex rounded-full border border-cyan-500/30 bg-cyan-500/10 px-3 py-1 text-xs uppercase tracking-[0.2em] text-cyan-300">
              B2B Institutional ERP
            </p>
            <h1 className="max-w-xl text-4xl font-semibold tracking-tight text-white sm:text-5xl">
              Modular school &amp; college operations, licensed by capability.
            </h1>
            <p className="mt-5 max-w-xl text-base text-slate-300">
              Built exclusively for institution staff and platform administration. Each school or college pays only for the exact modules it uses, with real-time feature toggles and isolated data governance.
            </p>

            <div className="mt-8 flex flex-wrap items-center gap-4">
              <Link
                href="/login"
                className="inline-flex items-center gap-2 rounded-xl bg-cyan-500 px-5 py-3 text-sm font-semibold text-slate-950 hover:bg-cyan-400"
              >
                Sign in to workspace
                <ArrowRight className="h-4 w-4" />
              </Link>
              <Link
                href="/dashboard"
                className="rounded-xl border border-slate-700 px-5 py-3 text-sm font-medium text-slate-100 hover:border-slate-500 hover:bg-slate-800"
              >
                Open operations
              </Link>
            </div>
          </div>

          <div className="rounded-3xl border border-slate-800 bg-slate-900/70 p-6 shadow-2xl shadow-cyan-950/20">
            <div className="mb-6 flex items-center justify-between">
              <div>
                <p className="text-xs uppercase tracking-[0.2em] text-cyan-400">Commercial Model</p>
                <h2 className="mt-2 text-xl font-semibold text-white">Staff-Only Governance</h2>
              </div>
              <div className="inline-flex items-center gap-1.5 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-1 text-[10px] uppercase tracking-[0.2em] text-emerald-300">
                <Lock className="h-3 w-3" />
                Private
              </div>
            </div>

            <div className="space-y-3">
              {guarantees.map((item) => (
                <div
                  key={item}
                  className="flex items-center gap-3 rounded-xl border border-slate-800 bg-slate-950/60 px-3 py-3 text-sm text-slate-200"
                >
                  <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" />
                  {item}
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>

      <section className="border-y border-slate-800 bg-slate-900/50">
        <div className="mx-auto max-w-6xl px-6 py-14">
          <div className="mb-8 text-center">
            <p className="text-xs uppercase tracking-[0.2em] text-cyan-400">Available Modules</p>
            <h2 className="mt-2 text-3xl font-semibold text-white">Enable only what you pay for</h2>
          </div>

          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
            {modules.map(({ title, icon: Icon, description }) => (
              <div key={title} className="rounded-2xl border border-slate-800 bg-slate-950/60 p-5">
                <div className="mb-4 inline-flex rounded-xl bg-cyan-500/10 p-2 text-cyan-300 ring-1 ring-cyan-500/20">
                  <Icon className="h-5 w-5" />
                </div>
                <h3 className="text-lg font-semibold text-white">{title}</h3>
                <p className="mt-2 text-sm text-slate-400">{description}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-6 py-14">
        <div className="grid gap-6 lg:grid-cols-2">
          <div className="rounded-3xl border border-slate-800 bg-slate-900/60 p-6">
            <div className="mb-4 flex items-center gap-3">
              <div className="rounded-xl bg-cyan-500/10 p-2 text-cyan-300 ring-1 ring-cyan-500/20">
                <ShieldCheck className="h-5 w-5" />
              </div>
              <h3 className="text-xl font-semibold text-white">Provisioned Access Only</h3>
            </div>
            <p className="text-sm text-slate-300">
              Public self-signup is disabled. Only vendor-provisioned institution administrators and staff members can sign in, ensuring complete institutional data confidentiality.
            </p>
          </div>

          <div className="rounded-3xl border border-slate-800 bg-gradient-to-br from-cyan-500/10 to-slate-900 p-6">
            <div className="mb-4 flex items-center gap-3">
              <div className="rounded-xl bg-cyan-500/10 p-2 text-cyan-300 ring-1 ring-cyan-500/20">
                <Building2 className="h-5 w-5" />
              </div>
              <h3 className="text-xl font-semibold text-white">Ready to sign in?</h3>
            </div>
            <p className="text-sm text-slate-300">
              Enter your assigned Institution ID and staff email—or leave Institution ID blank if signing in as the platform vendor.
            </p>
            <div className="mt-6 flex gap-3">
              <Link
                href="/login"
                className="rounded-lg bg-cyan-500 px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-cyan-400"
              >
                Go to login
              </Link>
            </div>
          </div>
        </div>
      </section>
    </main>
  );
}
