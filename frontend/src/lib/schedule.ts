import cronstrue from 'cronstrue'
import 'cronstrue/locales/zh_CN'
import type { Schedule } from '@/types/api'

export const modes = {
  interval: '固定间隔',
  hourly: '每小时',
  daily: '每天',
  weekly: '每周',
  monthly: '每月',
  cron: 'Cron',
}
export const days = ['周日', '周一', '周二', '周三', '周四', '周五', '周六']
export const units = { s: '秒', m: '分钟', h: '小时' }
export const pad = (n: number) => String(n).padStart(2, '0')

export interface Plan {
  mode: keyof typeof modes
  amount: string
  unit: keyof typeof units
  hour: string
  minute: string
  week: number[]
  date: string
  custom: string
}

export function readPlan(expression: string): Plan {
  const text = expression.trim()
  const base: Plan = {
    mode: 'cron',
    hour: '09',
    minute: '00',
    date: '1',
    week: [1],
    amount: '30',
    unit: 'm',
    custom: text,
  }
  const interval =
    /^(?:(?:@?every\s+)|每\s*)?(\d+)\s*(s|secs?|seconds?|m|mins?|minutes?|h|hrs?|hours?|秒|分(?:钟)?|小时|时)$/i.exec(
      text,
    )
  if (interval) {
    const u = interval[2]
    return {
      ...base,
      mode: 'interval',
      amount: interval[1],
      unit: /^(s|秒)/i.test(u) ? 's' : /^(m|分)/i.test(u) ? 'm' : 'h',
    }
  }
  const parts = text.split(/\s+/)
  const [minute, hour, date, month, weekday] = parts
  if (parts.length !== 5 || month !== '*' || !/^\d{1,2}$/.test(minute) || +minute > 59) return base
  base.minute = pad(+minute)
  if (hour === '*' && date === '*' && weekday === '*') return { ...base, mode: 'hourly' }
  if (!/^\d{1,2}$/.test(hour) || +hour > 23) return base
  base.hour = pad(+hour)
  if (date === '*' && weekday === '*') return { ...base, mode: 'daily' }
  if (weekday === '*' && /^\d{1,2}$/.test(date) && +date >= 1 && +date <= 31)
    return { ...base, mode: 'monthly', date: String(+date) }
  if (date === '*' && (weekday === '1-5' || /^[0-7](,[0-7])*$/.test(weekday))) {
    const selected =
      weekday === '1-5' ? [1, 2, 3, 4, 5] : weekday.split(',').map((n) => Number(n) % 7)
    return {
      ...base,
      mode: 'weekly',
      week: [1, 2, 3, 4, 5, 6, 0].filter((d) => selected.includes(d)),
    }
  }
  return base
}

export function writePlan(p: Plan) {
  const clock = Number(p.minute) + ' ' + Number(p.hour)
  switch (p.mode) {
    case 'interval':
      return /^\d+$/.test(p.amount) ? 'every ' + p.amount + p.unit : ''
    case 'hourly':
      return Number(p.minute) + ' * * * *'
    case 'daily':
      return clock + ' * * *'
    case 'weekly':
      return p.week.length ? clock + ' * * ' + p.week.join(',') : ''
    case 'monthly':
      return clock + ' ' + p.date + ' * *'
    case 'cron':
      return p.custom
  }
}

export function describeSchedule(expression: string) {
  const plan = readPlan(expression)
  const time = plan.hour + ':' + plan.minute
  switch (plan.mode) {
    case 'interval':
      return '每 ' + plan.amount + ' ' + units[plan.unit] + '一次'
    case 'hourly':
      return plan.minute === '00' ? '每小时整点' : '每小时第 ' + Number(plan.minute) + ' 分钟'
    case 'daily':
      return '每天 ' + time
    case 'weekly':
      return (
        (plan.week.join(',') === '1,2,3,4,5'
          ? '周一至周五'
          : plan.week.map((d) => days[d]).join('、')) +
        ' ' +
        time
      )
    case 'monthly':
      return '每月 ' + plan.date + ' 日 ' + time
    case 'cron':
      try {
        return cronstrue.toString(expression, {
          locale: 'zh_CN',
          use24HourTimeFormat: true,
          logicalAndDayFields: false,
        })
      } catch {
        return '自定义 Cron'
      }
  }
}

export function scheduleTime(value: string, zone: Schedule['timezone'], seconds = false) {
  return new Intl.DateTimeFormat('zh-CN', {
    timeZone: zone === 'UTC+08:00' ? 'Asia/Shanghai' : 'UTC',
    hourCycle: 'h23',
    month: '2-digit',
    day: '2-digit',
    weekday: 'short',
    hour: '2-digit',
    minute: '2-digit',
    second: seconds ? '2-digit' : undefined,
  }).format(new Date(value))
}
