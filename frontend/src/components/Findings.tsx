import { ROOT, type Conflict, type Recommendation, type Report, type Vulnerability } from '../types'

const SEVERITY_ORDER = ['CRITICAL', 'HIGH', 'MODERATE', 'MEDIUM', 'LOW', 'UNKNOWN']
const SEVERITY_STYLE: Record<string, string> = {
  CRITICAL: 'bg-red-700 text-white',
  HIGH: 'bg-red-100 text-red-800',
  MODERATE: 'bg-amber-100 text-amber-800',
  MEDIUM: 'bg-amber-100 text-amber-800',
  LOW: 'bg-sky-100 text-sky-800',
  UNKNOWN: 'bg-stone-200 text-stone-700',
}

function Empty({ children }: { children: React.ReactNode }) {
  return <p className="rounded-lg border border-dashed border-stone-300 p-8 text-center text-sm text-stone-500">{children}</p>
}

const who = (parent: string, version: string | null) => (parent === ROOT ? 'your project' : `${parent} ${version ?? ''}`)

export function ConflictList({ conflicts, cycles }: { conflicts: Conflict[]; cycles: string[][] }) {
  if (!conflicts.length && !cycles.length) return <Empty>No version conflicts or cycles found.</Empty>
  return (
    <div className="space-y-3">
      {conflicts.map((c) => (
        <div key={c.package} className="rounded-lg border border-red-200 bg-white p-4">
          <h3 className="font-mono text-sm font-semibold text-red-800">{c.package}</h3>
          <p className="mt-1 text-sm text-stone-600">No single version satisfies all of these:</p>
          <ul className="mt-2 space-y-1">
            {c.demands.map((d, i) => (
              <li key={i} className="flex items-baseline gap-2 text-sm">
                <span className="text-stone-700">{who(d.parent, d.parent_version)}</span>
                <span className="text-stone-400">wants</span>
                <code className="rounded bg-stone-100 px-1.5 py-0.5 text-xs">{d.specifier}</code>
              </li>
            ))}
          </ul>
        </div>
      ))}
      {cycles.map((cyc, i) => (
        <div key={i} className="rounded-lg border border-stone-200 bg-white p-4 text-sm">
          Cycle: <code className="text-xs">{cyc.join(' → ')}</code>
        </div>
      ))}
    </div>
  )
}

export function VulnerabilityTable({ vulns }: { vulns: Vulnerability[] }) {
  if (!vulns.length) return <Empty>No known vulnerabilities in the resolved versions.</Empty>
  const sorted = [...vulns].sort(
    (a, b) => SEVERITY_ORDER.indexOf(a.severity) - SEVERITY_ORDER.indexOf(b.severity) || a.package.localeCompare(b.package),
  )
  return (
    <div className="overflow-x-auto rounded-lg border border-stone-200 bg-white">
      <table className="w-full text-left text-sm">
        <thead className="border-b border-stone-200 text-xs uppercase tracking-wide text-stone-500">
          <tr>
            <th className="px-4 py-2.5 font-medium">Severity</th>
            <th className="px-4 py-2.5 font-medium">Package</th>
            <th className="px-4 py-2.5 font-medium">Advisory</th>
            <th className="px-4 py-2.5 font-medium">Fixed in</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-stone-100">
          {sorted.map((v) => {
            const cve = v.aliases.find((a) => a.startsWith('CVE-'))
            return (
              <tr key={`${v.package}-${v.id}`} className="align-top">
                <td className="px-4 py-3">
                  <span className={`rounded px-2 py-0.5 text-[11px] font-semibold ${SEVERITY_STYLE[v.severity] ?? SEVERITY_STYLE.UNKNOWN}`}>
                    {v.severity}
                  </span>
                </td>
                <td className="whitespace-nowrap px-4 py-3 font-mono text-xs">
                  {v.package} <span className="text-stone-400">{v.version}</span>
                </td>
                <td className="px-4 py-3">
                  <a
                    href={`https://osv.dev/vulnerability/${v.id}`}
                    target="_blank"
                    rel="noreferrer"
                    className="font-mono text-xs text-sky-700 hover:underline"
                  >
                    {v.id}
                  </a>
                  {cve && <span className="ml-2 font-mono text-xs text-stone-400">{cve}</span>}
                  <p className="mt-0.5 text-stone-700">{v.summary}</p>
                </td>
                <td className="whitespace-nowrap px-4 py-3 font-mono text-xs">{v.fixed_versions.join(', ') || '—'}</td>
              </tr>
            )
          })}
        </tbody>
      </table>
      <p className="border-t border-stone-100 px-4 py-2 text-xs text-stone-400">
        Source: {sorted[0].source} · fetched {new Date(sorted[0].fetched_at).toLocaleString()}
      </p>
    </div>
  )
}

const STATUS: Record<Recommendation['status'], { label: string; style: string }> = {
  upgrade: { label: 'Upgrade', style: 'bg-emerald-100 text-emerald-800' },
  conflict: { label: 'Fix conflict', style: 'bg-red-100 text-red-800' },
  vulnerable_no_safe_version: { label: 'Vulnerable, no safe version', style: 'bg-red-100 text-red-800' },
  blocked: { label: 'Held back', style: 'bg-stone-200 text-stone-700' },
  up_to_date: { label: 'Up to date', style: 'bg-stone-100 text-stone-500' },
}

export function RecommendationList({ recs }: { recs: Recommendation[] }) {
  const actionable = recs.filter((r) => r.status !== 'up_to_date')
  const upToDate = recs.length - actionable.length
  if (!actionable.length) return <Empty>Everything is on its latest stable release.</Empty>
  return (
    <div className="space-y-2">
      {actionable.map((r) => (
        <div key={r.package} className="rounded-lg border border-stone-200 bg-white p-4">
          <div className="flex flex-wrap items-center gap-2">
            <span className={`rounded px-2 py-0.5 text-[11px] font-semibold ${STATUS[r.status].style}`}>{STATUS[r.status].label}</span>
            <span className="font-mono text-sm font-medium">{r.package}</span>
            <span className="font-mono text-sm text-stone-500">
              {r.current}
              {r.suggested && <span className="text-emerald-700"> → {r.suggested}</span>}
            </span>
            <span className="text-xs text-stone-400">latest {r.latest}</span>
            {!r.direct && <span className="text-xs text-stone-400">· transitive</span>}
          </div>
          <p className="mt-1.5 text-sm text-stone-600">{r.reason}</p>
        </div>
      ))}
      {upToDate > 0 && <p className="pt-1 text-sm text-stone-500">{upToDate} other package(s) already up to date.</p>}
    </div>
  )
}

export function ParseIssues({ report }: { report: Report }) {
  const { errors, unsupported, duplicates } = report.parse
  const dupes = Object.entries(duplicates)
  if (!errors.length && !unsupported.length && !dupes.length && !report.warnings.length) return null
  return (
    <div className="space-y-1 rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
      {report.warnings.map((w, i) => <p key={`w${i}`}>⚠ {w}</p>)}
      {errors.map((e) => (
        <p key={`e${e.line}`}>
          Line {e.line} could not be parsed: <code className="text-xs">{e.text.trim()}</code>
        </p>
      ))}
      {unsupported.map((e) => (
        <p key={`u${e.line}`}>
          Line {e.line} skipped ({e.message}): <code className="text-xs">{e.text.trim()}</code>
        </p>
      ))}
      {dupes.map(([name, lines]) => (
        <p key={name}>
          <code className="text-xs">{name}</code> is declared more than once (lines {lines.join(', ')})
        </p>
      ))}
    </div>
  )
}
