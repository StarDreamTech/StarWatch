import assert from 'node:assert/strict'
import { test } from 'node:test'
import { suggestedName, taskNameError } from '../src/lib/taskName.ts'

test('名称按 Unicode 字符计数，去除两端空白后须为 1 至 80 字', () => {
  assert.ok(taskNameError('　 '))
  assert.equal(taskNameError('  ' + '🌟'.repeat(80) + '  '), '')
  assert.ok(taskNameError('星'.repeat(81)))
})

test('重新试跑模板跟随参数更新建议名称，保留已手动填写的名称', () => {
  const initial = suggestedName('', '', '粉丝 · 42')
  assert.equal(suggestedName(initial, initial, '粉丝 · 43'), '粉丝 · 43')
  assert.equal(suggestedName('我的频道', initial, '粉丝 · 43'), '我的频道')
  assert.equal(suggestedName('', '', '🌟'.repeat(81)), '🌟'.repeat(80))
})
