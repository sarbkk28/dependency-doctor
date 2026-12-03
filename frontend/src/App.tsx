import { useRef, useState } from 'react'
import * as api from './api'
import DependencyGraph, { GraphLegend } from './components/DependencyGraph'
import { ConflictList, ParseIssues, RecommendationList, VulnerabilityTable } from './components/Findings'
import type { Report, Scan } from './types'

const SAMPLE = `# Demo manifest with intentional problems
requests==2.19.0
urllib3>=2.0
pandas==2.2.0
numpy<1.22
fastapi==0.115.0
`

type Phase =
  | { kind: 'idle' }
  | { kind: 'working'; step: string }
  | { kind: 'done'; scan: Scan; report: Report }
  | { kind: 'error'; message: string }

type Tab = 'graph' | 'conflicts' | 'vulnerabilities' | 'upgrades'

export default function App() {
  const [phase, setPhase] = useState<Phase>({ kind: 'idle' })
  const [tab, setTab] = useState<Tab>('graph')
  const [dragging, setDragging] = useState(false)
  const projectId = useRef<number | null>(null)
  const input = useRef<HTMLInputElement>(null)

  async function analyse(file: File) {
    try {
      setPhase({ kind: 'working', step: 'Uploading' })
      projectId.current ??= (await api.createProject('web')).id
      const created = await api.uploadManifest(projectId.current, file)
      await api.startScan(created.id)
      setPhase({ kind: 'working', step: 'Resolving dependencies and checking advisories' })
      const scan = await api.waitForScan(created.id)
      if (scan.status === 'failed') throw new Error(scan.error_message ?? 'Scan failed')
      const report = await api.getReport(scan.id)
      setTab(report.conflicts.length ? 'conflicts' : report.vulnerabilities.length ? 'vulnerabilities' : 'graph')
      setPhase({ kind: 'done', scan, report })
    } catch (e) {
      setPhase({ kind: 'error', message: e instanceof Error ? e.message : String(e) })
    }
  }

  const busy = phase.kind === 'working'

  return (
    <div className="mx-auto max-w-6xl px-6 py-10">
      <header className="mb-8">
        <h1 className="text-2xl font-semibold tracking-tight">DependencyDoctor</h1>
        <p className="mt-1 text-stone-600">
          Upload a <code className="text-sm">requirements.txt</code> or <code className="text-sm">pyproject.toml</code> to see
          its full dependency tree, version conflicts, known vulnerabilities and safe upgrades.
        </p>
      </header>

      {/* ---------- upload ---------- */}
      <section
        onDragOver={(e) => { e.preventDefault(); setDragging(true) }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault()
          setDragging(false)
          const f = e.dataTransfer.files[0]
          if (f && !busy) analyse(f)
        }}
        className={`flex flex-col items-center gap-3 rounded-xl border-2 border-dashed px-6 py-10 text-center transition ${
          dragging ? 'border-stone-900 bg-white' : 'border-stone-300'
        }`}
      >
        <p className="text-stone-700">Drop a manifest here</p>
        <div className="flex gap-2">
          <button
            disabled={busy}
            onClick={() => input.current?.click()}
            className="rounded-md bg-stone-900 px-4 py-2 text-sm font-medium text-white hover:bg-stone-700 disabled:opacity-40"
          >
            Choose file
          </button>
          <button
            disabled={busy}
            onClick={() => analyse(new File([SAMPLE], 'requirements.txt', { type: 'text/plain' }))}
            className="rounded-md border border-stone-300 bg-white px-4 py-2 text-sm font-medium hover:bg-stone-100 disabled:opacity-40"
          >
            Try a sample
          </button>
        </div>
        <input
          ref={input}
          type="file"
          accept=".txt,.toml"
          className="hidden"
          onChange={(e) => {
            const f = e.target.files?.[0]
            if (f) analyse(f)
            e.target.value = ''
          }}
        />
        <p className="text-xs text-stone-400">Files are parsed as text only. Nothing is installed or executed.</p>
      </section>

      {/* ---------- status ---------- */}
      {phase.kind === 'working' && (
        <p className="mt-6 flex items-center gap-2 text-sm text-stone-600">
          <span className="h-3 w-3 animate-spin rounded-full border-2 border-stone-300 border-t-stone-900" />
          {phase.step}…
        </p>
      )}
      {phase.kind === 'error' && (
        <p className="mt-6 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-800">{phase.message}</p>
      )}

      {/* ---------- results ---------- */}
      {phase.kind === 'done' && <Results scan={phase.scan} report={phase.report} tab={tab} setTab={setTab} />}
    </div>
  )
}

function Results({ scan, report, tab, setTab }: { scan: Scan; report: Report; tab: Tab; setTab: (t: Tab) => void }) {
  const s = report.summary
  const upgrades = report.recommendations.filter((r) => r.status !== 'up_to_date').length
  const stats: [string, number, string][] = [
    ['Packages', s.resolved_packages, `${s.declared} declared · ${s.transitive} transitive`],
    ['Conflicts', s.conflicts, s.cycles ? `${s.cycles} cycle(s)` : 'incompatible constraints'],
    ['Vulnerabilities', s.vulnerabilities, 'from OSV advisories'],
    ['Actions', upgrades, 'upgrades or fixes'],
  ]
  const tabs: [Tab, string, number?][] = [
    ['graph', 'Graph'],
    ['conflicts', 'Conflicts', s.conflicts + s.cycles],
    ['vulnerabilities', 'Vulnerabilities', s.vulnerabilities],
    ['upgrades', 'Upgrades', upgrades],
  ]

  return (
    <section className="mt-10 space-y-6">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="text-lg font-semibold">
          Report for <code className="text-base">{scan.manifest_filename}</code>
        </h2>
        <a href={api.reportUrl(scan.id)} className="text-sm font-medium text-sky-700 hover:underline">
          Download JSON report
        </a>
      </div>

      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        {stats.map(([label, value, hint]) => (
          <div key={label} className="rounded-lg border border-stone-200 bg-white p-4">
            <p className="text-xs uppercase tracking-wide text-stone-500">{label}</p>
            <p className={`mt-1 text-3xl font-semibold tabular-nums ${value && label !== 'Packages' ? 'text-red-700' : ''}`}>
              {value}
            </p>
            <p className="mt-1 text-xs text-stone-500">{hint}</p>
          </div>
        ))}
      </div>

      <ParseIssues report={report} />

      <nav className="flex gap-1 border-b border-stone-200">
        {tabs.map(([id, label, count]) => (
          <button
            key={id}
            onClick={() => setTab(id)}
            className={`-mb-px border-b-2 px-4 py-2 text-sm font-medium ${
              tab === id ? 'border-stone-900 text-stone-900' : 'border-transparent text-stone-500 hover:text-stone-800'
            }`}
          >
            {label}
            {count ? <span className="ml-1.5 rounded-full bg-stone-200 px-1.5 text-xs">{count}</span> : null}
          </button>
        ))}
      </nav>

      {tab === 'graph' && (
        <div className="space-y-3">
          <GraphLegend />
          <DependencyGraph report={report} />
          <p className="text-xs text-stone-500">
            Resolved for CPython 3.12 on Linux, picking the newest version that satisfies every constraint. Edge labels show what
            each parent asked for.
          </p>
        </div>
      )}
      {tab === 'conflicts' && <ConflictList conflicts={report.conflicts} cycles={report.cycles} />}
      {tab === 'vulnerabilities' && <VulnerabilityTable vulns={report.vulnerabilities} />}
      {tab === 'upgrades' && <RecommendationList recs={report.recommendations} />}
    </section>
  )
}
