export const TASK_NAME_LIMIT = 80

export function taskNameError(input: string) {
  const name = input.trim()
  if (!name) return '请填写任务名称'
  if (Array.from(name).length > TASK_NAME_LIMIT) return '任务名称最多 80 个字符'
  return ''
}

export function suggestedName(input: string, previous: string, suggestion: string) {
  if (input.trim() && input !== previous) return input
  return Array.from(suggestion).slice(0, TASK_NAME_LIMIT).join('')
}
