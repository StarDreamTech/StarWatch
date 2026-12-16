import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  endpoint,
  metricNames,
  previewMetrics,
  resultGroup,
  summarizeHistory,
} from '../src/lib/activity.ts'
import { taskDetailPath, taskEditorPath } from '../src/lib/constants.ts'

test('趋势按规则顺序展示整数，纯文本任务显示运行动态', () => {
  const text = { name: '简介', value_type: 'text' }
  const rules = [
    text,
    { name: '粉丝', value_type: 'integer' },
    { name: '关注', value_type: 'integer' },
  ]
  assert.deepEqual(metricNames({ extract_rules: rules }), ['粉丝', '关注'])
  assert.deepEqual(metricNames({ extract_rules: [text] }), [])
})

test('列表仅预览前两个整数，非数值任务改用耗时', () => {
  const rules = [
    { name: '标题', value_type: 'text' },
    ...['访问', '关注', '回复'].map((name) => ({ name, value_type: 'integer' })),
  ]
  assert.deepEqual(previewMetrics({ extract_rules: rules }), ['访问', '关注'])
  assert.deepEqual(previewMetrics({ extract_rules: rules.slice(0, 1) }), [''])
  assert.deepEqual(previewMetrics({ extract_rules: [] }), [''])
})

test('任务详情、编辑配置和新建任务使用独立地址', () => {
  for (const [type, base] of Object.entries({
    page_change: '/pages',
    api_check: '/checks',
    load_test: '/load',
  })) {
    assert.equal(taskDetailPath(type, 'a/b'), base + '/a%2Fb')
    assert.equal(taskEditorPath(type, 'a/b'), base + '/a%2Fb/edit')
    assert.equal(taskEditorPath(type), base + '/new')
  }
})

test('运行条从旧到新，变化、正常与四种异常分开统计', () => {
  const outcomes = [
    'unchanged',
    'success',
    'failure',
    'blocked',
    'empty',
    'timeout',
    'changed',
    'baseline',
  ]
  const rows = outcomes.map((outcome, i) => ({
    outcome,
    started_at: String(8 - i),
    latency_ms: null,
  }))
  const { runs, counts, latency } = summarizeHistory(rows)
  assert.deepEqual(counts, { normal: 3, changed: 1, problem: 4 })
  assert.equal(runs[0].outcome, 'baseline')
  assert.equal(rows[0].outcome, 'unchanged')
  assert.equal(latency.length, 0)
  for (const name of ['failure', 'blocked', 'empty', 'timeout'])
    assert.equal(resultGroup(name), 'problem')
})

test('不填充未留存的记录，缺失耗时不能当作零毫秒', () => {
  const { latency, runs } = summarizeHistory([
    { outcome: 'timeout', started_at: 'c', latency_ms: null },
    { outcome: 'success', started_at: 'b', latency_ms: 0 },
    { outcome: 'changed', started_at: 'a', latency_ms: 15.8 },
  ])
  assert.equal(runs.length, 3)
  assert.deepEqual(latency, [
    { started_at: 'a', metrics: { ms: 16 } },
    { started_at: 'b', metrics: { ms: 0 } },
  ])
  assert.equal(summarizeHistory([]).runs.length, 0)
})

test('总览地址仅显示主机与路径', () => {
  assert.equal(endpoint('https://example.org:8080/metrics?a=1#section'), 'example.org:8080/metrics')
  assert.equal(endpoint('https://example.org'), 'example.org')
  assert.equal(endpoint('invalid'), '—')
})
