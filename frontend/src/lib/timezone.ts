import { computed, ref } from 'vue'
import { parseDate } from '@internationalized/date'

const fallback = 'Asia/Shanghai'
export const displayZone = ref(fallback)

// The original API stored the fixed +08 offset under this spelling.
export function ianaZone(zone: string) {
  return zone === 'UTC+08:00' ? fallback : zone
}

export function zoneLabel(zone: string) {
  if (ianaZone(zone) === fallback) return '北京时间 (UTC+8)'
  if (zone === 'UTC') return 'UTC'
  return zone.replaceAll('_', ' ')
}

export const displayLabel = computed(() => zoneLabel(displayZone.value))

function scheduleFormatter(seconds: boolean) {
  return computed(
    () =>
      new Intl.DateTimeFormat('zh-CN', {
        timeZone: displayZone.value,
        hourCycle: 'h23',
        month: '2-digit',
        day: '2-digit',
        weekday: 'short',
        hour: '2-digit',
        minute: '2-digit',
        second: seconds ? '2-digit' : undefined,
      }),
  )
}
const byMinute = scheduleFormatter(false)
const bySecond = scheduleFormatter(true)

export function scheduleTime(value: string, seconds = false) {
  const formatter = seconds ? bySecond : byMinute
  return formatter.value.format(new Date(value)).replace(/(\d)周/, '$1 周')
}

function applyPreference(zone: unknown) {
  if (typeof zone === 'string' && (zone === 'UTC' || zone.includes('/'))) {
    try {
      new Intl.DateTimeFormat('en', { timeZone: zone })
      displayZone.value = zone
      return
    } catch {
      /* Unrecognized by this browser. */
    }
  }
  displayZone.value = fallback
}

export function bindAccountZone(
  source: EventTarget & { StarDreamAuth?: { timezone?: string } } = window,
) {
  applyPreference(source.StarDreamAuth?.timezone)
  const changed = (event: Event) => applyPreference((event as CustomEvent).detail)
  source.addEventListener('sdt:timezone-changed', changed)
  return () => source.removeEventListener('sdt:timezone-changed', changed)
}

// Advance the calendar date before converting to UTC. A day can last 23 or 25 hours.
export function dateBoundary(value: string, nextDay = false) {
  if (!value) return undefined
  return parseDate(value)
    .add({ days: nextDay ? 1 : 0 })
    .toDate(displayZone.value)
    .toISOString()
}
