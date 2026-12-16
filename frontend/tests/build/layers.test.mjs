import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { test } from 'node:test'

test('生产入口在首个样式表之前确定层级，基础重置不能覆盖 Vuetify 控件', async () => {
  const html = await readFile(new URL('../../dist/index.html', import.meta.url), 'utf8')
  const firstStyle = html.match(/<style\b[^>]*>|<link\b[^>]*\brel=["']stylesheet["'][^>]*>/i)
  assert.ok(
    firstStyle && firstStyle[0].startsWith('<style'),
    '样式分包提前加载会导致开关和下拉框重叠',
  )
  const css = html.slice(firstStyle.index + firstStyle[0].length).split('</style>')[0]
  const order = css
    .match(/^\s*@layer\s+([^;{]+);/)?.[1]
    .split(',')
    .map((name) => name.trim())
  assert.ok(order, '缺少 CSS 层级声明')
  const required = ['base', 'vuetify-core', 'vuetify-components', 'components', 'utilities']
  assert.deepEqual(
    order.filter((name) => required.includes(name)),
    required,
  )
})
