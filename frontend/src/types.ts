// Mirrors the JSON report built by backend/app/analyzers/report.py

export type ScanStatus = 'pending' | 'running' | 'completed' | 'failed'

export interface Scan {
  id: number
  project_id: number
  status: ScanStatus
  manifest_filename: string
  error_message: string | null
  summary: Summary | null
}

export interface Summary {
  declared: number
  resolved_packages: number
  transitive: number
  parse_errors: number
  conflicts: number
  cycles: number
  vulnerabilities: number
  upgrades_suggested: number
}

export interface GraphNode {
  name: string
  version: string
  direct: boolean
  depth: number
}

export interface GraphEdge {
  parent: string
  child: string
  specifier: string
}

export interface Demand {
  parent: string
  parent_version: string | null
  specifier: string
}

export interface Conflict {
  package: string
  demands: Demand[]
  message: string
}

export interface Vulnerability {
  id: string
  aliases: string[]
  package: string
  version: string
  summary: string
  severity: string
  affected_ranges: string[]
  fixed_versions: string[]
  source: string
  fetched_at: string
}

export interface Recommendation {
  package: string
  current: string
  latest: string
  suggested: string | null
  status: 'upgrade' | 'blocked' | 'conflict' | 'vulnerable_no_safe_version' | 'up_to_date'
  direct: boolean
  reason: string
}

export interface ParseError {
  line: number
  text: string
  message: string
}

export interface Report {
  manifest: string
  generated_at: string
  summary: Summary
  parse: { errors: ParseError[]; unsupported: ParseError[]; duplicates: Record<string, number[]> }
  graph: {
    nodes: GraphNode[]
    edges: GraphEdge[]
    not_found: string[]
    missing_metadata: string[]
    truncated: boolean
  }
  conflicts: Conflict[]
  cycles: string[][]
  vulnerabilities: Vulnerability[]
  recommendations: Recommendation[]
  warnings: string[]
}

export const ROOT = '<root>'
