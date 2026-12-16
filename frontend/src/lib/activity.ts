import type { Outcome, RunPoint, Task } from '@/types/api'
import type { Sample } from './metricSeries'

export const historyLimit = 36

export function metricNames(task: Pick<Task, 'extract_rules'>) {
  return task.extract_rules.filter((rule) => rule.value_type === 'integer').map((rule) => rule.name)
}

export function resultGroup(outcome: Outcome) {
  switch (outcome) {
    case 'baseline':
    case 'success':
    case 'unchanged':
      return 'normal'
    case 'changed':
      return 'changed'
    default:
      return 'problem'
  }
}

export function summarizeHistory(newestFirst: RunPoint[]) {
  const counts = { normal: 0, changed: 0, problem: 0 }
  const latency: Sample[] = []
  const runs = [...newestFirst].reverse()
  for (const run of runs) {
    counts[resultGroup(run.outcome)]++
    const ms = run.latency_ms
    if (ms !== null && Number.isFinite(ms)) {
      latency.push({ started_at: run.started_at, metrics: { ms: Math.round(ms) } })
    }
  }
  return { runs, counts, latency }
}

// Only display the endpoint. Parameters belong in the request editor.
export function endpoint(url: string) {
  try {
    const { host, pathname } = new URL(url)
    return host + (pathname === '/' ? '' : pathname)
  } catch {
    return '—'
  }
}

export function previewMetrics(task: Pick<Task, 'extract_rules'>) {
  const metrics = metricNames(task).slice(0, 2)
  return metrics.length ? metrics : ['']
}
