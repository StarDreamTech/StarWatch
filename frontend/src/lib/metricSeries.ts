import { computed } from 'vue'
import { fromDate, toCalendarDate } from '@internationalized/date'
import { displayZone } from './timezone'
export interface Sample {
  started_at: string
  metrics: Record<string, number>
}

// Same local calendar day, clamped to the end of shorter months (e.g. March 31 → February 28).
export function metricWindow(months: number, now = new Date()) {
  const until = now.toISOString()
  if (!months) return { until, since: undefined }
  const start = toCalendarDate(fromDate(now, displayZone.value)).subtract({ months })
  return { since: start.toDate(displayZone.value).toISOString(), until }
}

const formatter = computed(
  () =>
    new Intl.DateTimeFormat('zh-CN', {
      timeZone: displayZone.value,
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
      hourCycle: 'h23',
    }),
)

export function metricDate(time: number) {
  return formatter.value.format(time)
}

export function metricSeries(samples: Sample[], name: string) {
  const points = []
  let min = Infinity
  let max = -Infinity
  for (const row of samples) {
    const value = row.metrics[name]
    if (!Number.isSafeInteger(value)) continue
    min = Math.min(min, value)
    max = Math.max(max, value)
    points.push({ time: Date.parse(row.started_at), value, x: 0, y: 0 })
  }
  const first = points[0]
  const last = points.at(-1)
  const previous = points.at(-2)
  let path = ''
  let startLabel = ''
  let endLabel = ''
  if (first && last) {
    const start = metricDate(first.time).split(' ')
    const end = metricDate(last.time).split(' ')
    const part = start[0] === end[0] ? 1 : 0
    startLabel = start[part]
    endLabel = end[part]
    for (const point of points) {
      point.x =
        last.time === first.time
          ? 200
          : 8 + (384 * (point.time - first.time)) / (last.time - first.time)
      point.y = min === max ? 61 : 111 - (100 * (point.value - min)) / (max - min)
      path += point.x.toFixed(2) + ',' + point.y.toFixed(2) + ' '
    }
  }
  return {
    name,
    points,
    min,
    max,
    path,
    startLabel,
    endLabel,
    delta: last && previous ? last.value - previous.value : null,
  }
}

export function nearestPoint(points: { x: number }[], x: number) {
  let lo = 0
  let hi = points.length - 1
  while (lo < hi) {
    const middle = Math.floor((lo + hi) / 2)
    if (points[middle].x < x) lo = middle + 1
    else hi = middle
  }
  return lo > 0 && x - points[lo - 1].x < points[lo].x - x ? lo - 1 : lo
}
