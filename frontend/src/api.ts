import type { Report, Scan } from './types'

const BASE = '/api/v1'

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(BASE + path, init)
  if (!res.ok) {
    let detail = res.statusText
    try {
      const body = await res.json()
      detail = typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail)
    } catch {
      /* non-JSON error body */
    }
    throw new Error(`${res.status}: ${detail}`)
  }
  return res.json() as Promise<T>
}

export function createProject(name: string) {
  return request<{ id: number }>('/projects', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name }),
  })
}

export function uploadManifest(projectId: number, file: File) {
  const form = new FormData()
  form.append('file', file)
  return request<Scan>(`/projects/${projectId}/upload`, { method: 'POST', body: form })
}

export function startScan(scanId: number) {
  return request<Scan>(`/scans/${scanId}/start`, { method: 'POST' })
}

export function getScan(scanId: number) {
  return request<Scan>(`/scans/${scanId}`)
}

export function listScans(projectId: number) {
  return request<Scan[]>(`/projects/${projectId}/scans`)
}

export async function getReport(scanId: number): Promise<Report> {
  return request<Report>(`/scans/${scanId}/report`)
}

export const reportUrl = (scanId: number) => `${BASE}/scans/${scanId}/report`

/** Poll until the scan finishes. Backend runs scans as background tasks. */
export async function waitForScan(scanId: number, onTick?: (s: Scan) => void): Promise<Scan> {
  for (let i = 0; i < 120; i++) {
    const scan = await getScan(scanId)
    onTick?.(scan)
    if (scan.status === 'completed' || scan.status === 'failed') return scan
    await new Promise((r) => setTimeout(r, 1500))
  }
  throw new Error('Scan is taking too long (over 3 minutes)')
}
