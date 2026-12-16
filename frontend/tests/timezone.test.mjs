import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  bindAccountZone,
  dateBoundary,
  displayZone,
  ianaZone,
  scheduleTime,
} from '../src/lib/timezone.ts'

test('默认北京时间可跨日，旧任务保留 UTC 或固定偏移', () => {
  const source = new EventTarget()
  const unbind = bindAccountZone(source)
  assert.equal(displayZone.value, 'Asia/Shanghai')
  assert.equal(ianaZone('UTC+08:00'), 'Asia/Shanghai')
  assert.equal(ianaZone('UTC'), 'UTC')
  for (const [utc, clock] of [
    ['2026-12-15T16:33:30Z', '00:33:30'],
    ['2026-12-15T16:19:05Z', '00:19:05'],
  ]) {
    const shown = scheduleTime(utc, true)
    assert.match(shown, /12\/16/)
    assert.ok(shown.endsWith(clock))
  }
  unbind()
})

test('读取已有偏好，响应账号切换，忽略解绑后的事件', () => {
  const source = new EventTarget()
  source.StarDreamAuth = { timezone: 'UTC' }
  const change = (detail) =>
    source.dispatchEvent(new CustomEvent('sdt:timezone-changed', { detail }))
  const unbind = bindAccountZone(source)
  const instant = '2026-12-16T01:00:00Z'
  assert.ok(scheduleTime(instant).endsWith('01:00'))
  change('Asia/Kathmandu')
  assert.ok(scheduleTime(instant).endsWith('06:45'))
  change('Invalid/Zone')
  assert.ok(scheduleTime(instant).endsWith('09:00'))
  change('UTC')
  change(null)
  assert.equal(displayZone.value, 'Asia/Shanghai')
  unbind()
  change('UTC')
  assert.equal(displayZone.value, 'Asia/Shanghai')
})

test('日志筛选以账号时区的两个日历日零点为界', () => {
  const source = new EventTarget()
  source.StarDreamAuth = { timezone: 'America/New_York' }
  const unbind = bindAccountZone(source)
  const hours = (date) =>
    (Date.parse(dateBoundary(date, true)) - Date.parse(dateBoundary(date))) / 3600000
  assert.equal(dateBoundary(''), undefined)
  assert.equal(dateBoundary('2026-03-08'), '2026-03-08T05:00:00.000Z')
  assert.equal(hours('2026-03-08'), 23)
  assert.equal(hours('2026-11-01'), 25)
  unbind()
})
